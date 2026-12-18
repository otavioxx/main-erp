import sqlite3

import pytest
from PyQt6.QtWidgets import QApplication, QGroupBox

from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.produto_utils import ProdutoUtils
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "produtos.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO fornecedores (id, nome) VALUES (1, 'Fornecedor')")
    yield database
    database.close_connection()


def test_salvar_e_buscar_produto_preserva_precos_em_centavos(database):
    produto = Produto(
        nome="Camisa",
        preco_custo=10.015,
        preco_venda=20.025,
        fornecedor_id=1,
        fornecedor_nome="Fornecedor",
    )

    produto.salvar()
    carregado = Produto.buscar_por_id(produto.id)
    produtos = Produto.buscar_todos()

    assert carregado is not None
    assert carregado.preco_custo == 10.02
    assert carregado.preco_venda == 20.03
    assert carregado.fornecedor_nome == "Fornecedor"
    assert produtos[0].preco_custo == 10.02
    assert produtos[0].preco_venda == 20.03
    assert produtos[0].fornecedor_nome == "Fornecedor"
    with database.transacao() as cursor:
        cursor.execute(
            "SELECT preco_custo_centavos, preco_venda_centavos FROM produtos WHERE id = ?",
            (produto.id,),
        )
        assert cursor.fetchone() == (1002, 2003)


def test_historico_de_entradas_mostra_compras_recebidas_no_dialogo(database):
    with database.transacao() as cursor:
        cursor.executemany(
            "INSERT INTO produtos (id, nome) VALUES (?, ?)",
            [(1, "Camisa"), (2, "Outro produto")],
        )
        cursor.executemany(
            """
            INSERT INTO pedidos
                (id, fornecedor_id, data_pedido, data_recebimento, status)
            VALUES (?, 1, ?, ?, ?)
            """,
            [
                (1, "2026-01-01", "2026-01-05", "recebido"),
                (2, "2026-03-01", "2026-03-20", "recebido"),
                (3, "2026-04-01", None, "pendente"),
                (4, "2026-04-02", None, "cancelado"),
            ],
        )
        cursor.executemany(
            """
            INSERT INTO itens_pedido
                (pedido_id, produto_id, quantidade, preco_custo_centavos,
                 preco_venda_centavos, subtotal_centavos)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (1, 1, 3, 1000, 1300, 3000),
                (2, 1, 2, 1250, 1625, 2500),
                (3, 1, 9, 900, 1170, 8100),
                (4, 1, 9, 900, 1170, 8100),
                (2, 2, 1, 500, 650, 500),
            ],
        )

    produto = Produto(id=1)
    assert produto.buscar_entradas() == [
        {"data": "2026-03-20", "quantidade": 2, "valor_unitario": 12.5},
        {"data": "2026-01-05", "quantidade": 3, "valor_unitario": 10.0},
    ]

    app = QApplication.instance() or QApplication([])
    dialogo = ProdutoDialog(produto)
    tabela = dialogo.tabela_entradas
    assert tabela.columnCount() == 3
    cabecalho_valor = tabela.horizontalHeaderItem(2)
    data_item = tabela.item(0, 0)
    quantidade_item = tabela.item(0, 1)
    valor_item = tabela.item(0, 2)
    assert cabecalho_valor is not None and data_item is not None
    assert quantidade_item is not None and valor_item is not None
    cabecalho_quantidade = tabela.horizontalHeaderItem(1)
    assert cabecalho_quantidade is not None
    assert cabecalho_quantidade.text() == "Qtde"
    assert cabecalho_valor.text() == "Custo unit."
    assert data_item.text() == "05/01/2026"
    assert quantidade_item.text() == "3"
    assert valor_item.text() == "R$ 10,00"
    data_recente = tabela.item(1, 0)
    assert data_recente is not None
    assert data_recente.text() == "20/03/2026"

    dialogo.show()
    app.processEvents()
    grupo_valores = next(
        grupo
        for grupo in dialogo.findChildren(QGroupBox)
        if grupo.title() == "Valores e Estoque"
    )
    # Fixo à esquerda; à direita, as abas Produto (cadastro) e Movimentações.
    abas = dialogo.abas
    entradas = dialogo.grupo_entradas
    assert entradas.width() == 280
    assert entradas.geometry().right() < abas.geometry().left()
    assert [abas.tabText(i) for i in range(abas.count())] == [
        "Produto",
        "Movimentações",
    ]
    assert abas.currentIndex() == 0 and grupo_valores.isVisible()
    abas.setCurrentIndex(1)
    assert entradas.isVisible() and not grupo_valores.isVisible()
    dialogo.close()
    app.processEvents()


@pytest.mark.parametrize(
    ("nome", "preco_custo", "preco_venda", "erros_esperados"),
    [
        ("Camisa", 10, 15, []),
        (" ", 10, 15, ["O nome do produto é obrigatório"]),
        ("Camisa", -1, 15, ["Preço de custo não pode ser negativo"]),
        ("Camisa", 10, -1, ["Preço de venda não pode ser negativo"]),
    ],
)
def test_validar_produto(nome, preco_custo, preco_venda, erros_esperados):
    assert (
        ProdutoUtils.validar_produto(nome, preco_custo, preco_venda) == erros_esperados
    )


@pytest.mark.parametrize(
    ("estoque", "pedidos_ativos", "condicionais_ativas", "pode"),
    [
        (0, 0, 0, True),
        (2, 0, 0, False),
        (0, 1, 0, False),
        (0, 0, 1, False),
    ],
)
def test_pode_ser_inativado_considera_estoque_e_vinculos(
    monkeypatch, estoque, pedidos_ativos, condicionais_ativas, pode
):
    produto = Produto(estoque=estoque)
    monkeypatch.setattr(produto, "_contar_pedidos_ativos", lambda: pedidos_ativos)
    monkeypatch.setattr(
        produto, "_contar_condicionais_ativas", lambda: condicionais_ativas
    )

    resultado = produto.pode_ser_inativado()

    assert resultado["pode"] is pode
    assert bool(resultado["motivos"]) is (not pode)


def test_inativar_salva_produto_quando_regras_permitem(monkeypatch):
    produto = Produto(estoque=0)
    monkeypatch.setattr(produto, "_contar_pedidos_ativos", lambda: 0)
    monkeypatch.setattr(produto, "_contar_condicionais_ativas", lambda: 0)
    salvamentos = []
    monkeypatch.setattr(produto, "salvar", lambda: salvamentos.append(produto.ativo))

    produto.inativar()

    assert produto.ativo is False
    assert salvamentos == [False]


def test_inativacao_e_recusada_quando_a_verificacao_falha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def falhar(*_args: object) -> list[tuple[int]]:
        raise sqlite3.OperationalError("no such table: itens_pedido")

    produto = Produto(id=1, estoque=0)
    monkeypatch.setattr(
        database_utils.DatabaseUtils, "executar_query", staticmethod(falhar)
    )
    monkeypatch.setattr(produto, "salvar", lambda: pytest.fail("não deve salvar"))

    assert produto._contar_pedidos_ativos() is None
    assert produto._contar_condicionais_ativas() is None
    assert produto.pode_ser_inativado() == {
        "pode": False,
        "motivos": [
            "Não foi possível verificar os pedidos que contêm o produto",
            "Não foi possível verificar as condicionais que contêm o produto",
        ],
    }
    with pytest.raises(ValueError, match="Não foi possível verificar os pedidos"):
        produto.inativar()
    assert produto.ativo is True


def test_inativar_rejeita_produto_com_estoque(monkeypatch):
    produto = Produto(estoque=1)
    monkeypatch.setattr(produto, "_contar_pedidos_ativos", lambda: 0)
    monkeypatch.setattr(produto, "_contar_condicionais_ativas", lambda: 0)
    monkeypatch.setattr(produto, "salvar", lambda: pytest.fail("não deve salvar"))

    with pytest.raises(ValueError, match="Produto possui estoque: 1 unidades"):
        produto.inativar()

    assert produto.ativo is True
