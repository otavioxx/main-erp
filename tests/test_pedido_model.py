import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.data.database import Database
from mainerp.data.models import pedido as pedido_model
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.domain.utils.helpers import formatar_moeda
from mainerp.domain.utils.pedido_utils import PedidoUtils
from mainerp.reports.print_relat_pedido import PrintRelatPedido
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "pedidos.db"))
    monkeypatch.setattr(pedido_model, "obter_database", lambda: database)

    with database.transacao() as cursor:
        cursor.executemany(
            "INSERT INTO fornecedores (id, nome) VALUES (?, ?)",
            [(1, "Fornecedor A"), (2, "Fornecedor B")],
        )
        cursor.executemany(
            """
            INSERT INTO pedidos
                (id, fornecedor_id, data_pedido, valor_total_centavos, status, desconto_centavos)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (1, 1, "2026-03-05", 10000, "pendente", 0),
                (2, 1, "2026-03-20", 20000, "pendente", 500),
                (3, 1, "2026-04-02", 30000, "pendente", 0),
                (4, 2, "2026-03-15", 40000, "pendente", 0),
                (5, 1, "2026-03-18", 50000, "recebido", 0),
            ],
        )

    yield database
    database.close_connection()


def test_buscar_para_listagem_aplica_filtros_e_preserva_formato_dos_dados(database):
    pedidos = pedido_model.Pedido.buscar_para_listagem(
        data_inicio="2026-03-01",
        data_fim="2026-03-31",
        fornecedor_id=1,
        status="pendente",
    )

    assert [pedido[0] for pedido in pedidos] == [2, 1]
    assert pedidos[0][8] == 5
    assert pedidos[0][9] == "Fornecedor A"
    assert pedidos[1][8] == 0
    assert pedidos[1][9] == "Fornecedor A"


def test_buscar_para_listagem_omite_filtros_opcionais(database):
    pedidos = pedido_model.Pedido.buscar_para_listagem()

    assert [pedido[0] for pedido in pedidos] == [3, 2, 5, 4, 1]


def test_salvar_e_carregar_pedido_usa_valores_em_centavos(database):
    pedido = pedido_model.Pedido(
        fornecedor_id=1,
        valor_total=10.015,
        valor_frete=1.025,
        desconto=0.335,
    )

    pedido.salvar()
    carregado = pedido_model.Pedido.buscar_por_id(pedido.id)

    assert carregado is not None
    assert carregado.valor_total == 10.02
    assert carregado.valor_frete == 1.03
    assert carregado.desconto == 0.34
    with database.transacao() as cursor:
        cursor.execute(
            """
            SELECT valor_total_centavos, valor_frete_centavos, desconto_centavos
            FROM pedidos WHERE id = ?
            """,
            (pedido.id,),
        )
        assert cursor.fetchone() == (1002, 103, 34)


def test_obter_itens_e_calcular_totais_usa_centavos(database):
    with database.transacao() as cursor:
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_custo_centavos, preco_venda_centavos) VALUES (10, 'Produto', 100, 200)"
        )
        cursor.execute(
            """
            INSERT INTO itens_pedido
                (pedido_id, produto_id, quantidade, preco_custo_centavos, preco_venda_centavos, subtotal_centavos)
            VALUES (1, 10, 3, 10, 20, 30)
            """
        )

    pedido = pedido_model.Pedido(id=1, valor_frete=0.1, desconto=0.05)

    assert pedido.obter_itens()[0][5] == 0.3
    assert pedido.calcular_subtotal_produtos() == 0.3
    assert pedido.calcular_total_com_desconto_frete() == 0.35


@pytest.mark.parametrize("editar", [False, True])
@pytest.mark.parametrize(
    ("subtotal", "frete", "desconto", "total_esperado"),
    [(100, 5, 10, 95), (0.32, 0.105, 0.055, 0.37)],
)
def test_modelo_tela_finalizacao_e_relatorio_preservam_total(
    database, monkeypatch, editar, subtotal, frete, desconto, total_esperado
):
    app = QApplication.instance() or QApplication([])
    for modulo in (
        "mainerp.data.database_utils",
        "mainerp.data.models.base_model",
        "mainerp.reports.print_relat_pedido",
    ):
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO produtos (id, nome) VALUES (10, 'Produto')")
    pedido = pedido_model.Pedido.buscar_por_id(1) if editar else None
    dialogo = PedidoDialog(pedido=pedido)
    monkeypatch.setattr(
        dialogo, "fornecedor_selecionado", Fornecedor(id=1, nome="Fornecedor A")
    )
    dialogo.produtos_selecionados = [
        {
            "id": 10,
            "quantidade": 1,
            "preco_custo": subtotal,
            "preco_venda": subtotal,
            "subtotal": subtotal,
        }
    ]
    dialogo.valor_frete = frete
    dialogo.valor_desconto = desconto
    confirmacoes = []
    monkeypatch.setattr(
        dialogo,
        "_confirmar_pedido",
        lambda subtotal, total: confirmacoes.append((subtotal, total)) or True,
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    erros = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: erros.append(args[2]))

    dialogo._calcular_total()
    assert dialogo.label_total.text() == formatar_moeda(total_esperado)
    dialogo._finalizar_pedido()

    assert not erros
    assert confirmacoes == [(subtotal, total_esperado)]
    pedido_id = (
        database.get_connection().execute("SELECT MAX(id) FROM pedidos").fetchone()[0]
        if not editar
        else 1
    )
    salvo = pedido_model.Pedido.buscar_por_id(pedido_id)
    assert salvo is not None
    assert salvo.valor_total == total_esperado
    assert salvo.recalcular_total() == total_esperado
    assert PedidoUtils.calcular_totais_pedido(
        dialogo.produtos_selecionados, frete, desconto
    ) == (subtotal, total_esperado)
    relatorio = next(
        linha
        for linha in PrintRelatPedido._buscar_pedidos_completos()
        if linha[0] == pedido_id
    )
    assert relatorio[4] == total_esperado
    dialogo.deleteLater()
    app.processEvents()
