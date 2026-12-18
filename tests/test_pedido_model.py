import sqlite3

import pytest
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QApplication, QDialog, QInputDialog, QMessageBox

from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import pedido as pedido_model
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.produto import Produto
from mainerp.data.money import para_centavos
from mainerp.domain.utils.helpers import formatar_moeda
from mainerp.domain.utils.pedido_utils import PedidoUtils
from mainerp.reports.print_relat_pedido import buscar_dados_relatorio_pedidos
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.views import pedido_view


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


def test_buscar_pedido_converte_centavos_em_reais(database):
    with database.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO pedidos (id, fornecedor_id, data_pedido, valor_total_centavos,
                valor_frete_centavos, desconto_centavos, status)
            VALUES (6, 1, '2026-05-01', 1002, 103, 34, 'pendente')
            """
        )

    carregado = pedido_model.Pedido.buscar_por_id(6)

    assert carregado is not None
    assert carregado.valor_total == 10.02
    assert carregado.valor_frete == 1.03
    assert carregado.desconto == 0.34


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


def test_dialogo_de_pedido_usa_valor_de_compra_sem_preco_de_venda(
    database, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO produtos (id, nome) VALUES (10, 'Produto')")

    dialogo = PedidoDialog()
    dialogo.adicionar_produto(Produto(id=10, nome="Produto"), 12.5, 2)

    assert dialogo.tabela_produtos.columnCount() == 8
    cabecalho = dialogo.tabela_produtos.horizontalHeaderItem(6)
    assert cabecalho is not None
    assert cabecalho.text() == "Custo unit."
    for coluna, texto in ((5, "2"), (6, "R$ 12,50"), (7, "R$ 25,00")):
        item = dialogo.tabela_produtos.item(0, coluna)
        assert item is not None
        assert item.text() == texto
    assert dialogo.produtos_selecionados == [
        {
            "id": 10,
            "nome": "Produto",
            "valor_compra": 12.5,
            "quantidade": 2,
            "subtotal": 25.0,
        }
    ]

    dialogo.hide()
    dialogo.deleteLater()
    app.processEvents()


def test_adicionar_item_solicita_quantidade_e_valor_de_compra_sem_preco_venda(
    monkeypatch,
):
    app = QApplication.instance() or QApplication([])
    dialogo = PedidoDialog()
    titulos = []
    adicionados = []

    def aceitar_dialogo(entrada):
        titulos.append(entrada.windowTitle())
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QInputDialog, "exec", aceitar_dialogo)
    monkeypatch.setattr(QInputDialog, "intValue", lambda _entrada: 2)
    monkeypatch.setattr(QInputDialog, "doubleValue", lambda _entrada: 12.5)
    monkeypatch.setattr(QTimer, "singleShot", lambda *_args: None)
    monkeypatch.setattr(
        dialogo,
        "_adicionar_produto",
        lambda produto, valor, quantidade: adicionados.append(
            (produto, valor, quantidade)
        ),
    )

    produto = Produto(id=10, nome="Produto", preco_custo=10, preco_venda=20)
    dialogo._processar_produto(produto)

    assert titulos == ["Quantidade", "Valor de Compra"]
    assert adicionados == [(produto, 12.5, 2)]
    dialogo.hide()
    dialogo.deleteLater()
    app.processEvents()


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
        "mainerp.data.models.pedido",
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
            "valor_compra": subtotal,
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
        for linha in buscar_dados_relatorio_pedidos(None, None).pedidos
        if linha.numero == pedido_id
    )
    assert relatorio.total_centavos == para_centavos(total_esperado)
    dialogo.deleteLater()
    app.processEvents()


def test_obter_itens_com_erro_de_leitura_levanta_o_erro(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Erro de leitura não vira lista vazia: a edição abriria sem os itens."""

    def falhar() -> Database:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(pedido_model, "obter_database", falhar)
    with pytest.raises(sqlite3.OperationalError):
        pedido_model.Pedido(id=1).obter_itens()


def test_editar_pedido_com_erro_de_leitura_avisa_e_nao_abre(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar(_self: pedido_model.Pedido) -> list[tuple]:
        raise sqlite3.OperationalError("disk I/O error")

    erros: list[str] = []
    monkeypatch.setattr(pedido_view.Pedido, "buscar_para_listagem", lambda *_a: [])
    monkeypatch.setattr(pedido_model.Pedido, "obter_itens", falhar)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: erros.append(args[2]))
    monkeypatch.setattr(
        PedidoDialog, "exec", lambda _self: pytest.fail("não deve abrir a edição")
    )
    view = pedido_view.PedidoView()
    pedido = pedido_model.Pedido(id=7, fornecedor_id=1, status="pendente")
    monkeypatch.setattr(view, "_get_pedido_selecionado", lambda: pedido)

    view._editar_pedido()

    assert len(erros) == 1
    assert "pedido #7" in erros[0]
    view.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("acao", ["finalizar", "cancelar", "fechar"])
def test_desconto_acima_do_subtotal_avisa_e_mantem_o_pedido_aberto(
    database, monkeypatch, acao
):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO produtos (id, nome) VALUES (10, 'Produto')")
        cursor.execute("INSERT INTO produtos (id, nome) VALUES (11, 'Outro')")
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Save
    )
    dialogo = PedidoDialog()
    monkeypatch.setattr(
        dialogo, "fornecedor_selecionado", Fornecedor(id=1, nome="Fornecedor A")
    )
    dialogo.adicionar_produto(Produto(id=10, nome="Produto"), 50, 1)
    dialogo.adicionar_produto(Produto(id=11, nome="Outro"), 50, 1)
    dialogo.valor_frete = 20.0
    dialogo.valor_desconto = 80.0
    dialogo.produtos_selecionados.pop()
    rejeicoes = []
    monkeypatch.setattr(dialogo, "reject", lambda: rejeicoes.append(True))

    if acao == "finalizar":
        assert not dialogo._finalizar_pedido()
    elif acao == "cancelar":
        dialogo._cancelar_pedido()
    else:
        evento = QCloseEvent()
        dialogo.closeEvent(evento)
        assert not evento.isAccepted()

    assert len(avisos) == 1
    assert "R$ 80,00" in avisos[0] and "R$ 50,00" in avisos[0]
    assert not rejeicoes
    assert dialogo.produtos_selecionados
    assert database.get_connection().execute(
        "SELECT COUNT(*) FROM pedidos"
    ).fetchone() == (5,)
    dialogo.deleteLater()
    app.processEvents()
