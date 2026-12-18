import sqlite3
from datetime import date

import pytest

from mainerp.core.exceptions import ErroERP
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.domain.utils.pedido_utils import PedidoUtils


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "pedido-utils.db"))
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO fornecedores (id, nome) VALUES (1, 'Fornecedor')")
        cursor.execute(
            "INSERT INTO pedidos (id, fornecedor_id, data_pedido) "
            "VALUES (1, 1, '2026-03-01')"
        )
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_custo_centavos, preco_venda_centavos) "
            "VALUES (1, 'Produto', 100, 200)"
        )
    yield database
    database.close_connection()


def test_salvar_itens_e_calcular_totais_usa_centavos(database):
    itens = [
        {
            "id": 1,
            "quantidade": 2,
            "valor_compra": 3.34,
            "subtotal": 6.68,
        },
        {
            "id": 1,
            "quantidade": 1,
            "valor_compra": 1.01,
            "subtotal": 1.01,
        },
    ]

    assert PedidoUtils.calcular_totais_pedido(itens, frete=0.1) == (7.69, 7.79)
    assert PedidoUtils.salvar_itens_pedido(1, itens)

    linhas = (
        database.get_connection()
        .execute(
            """
        SELECT preco_custo_centavos, preco_venda_centavos, subtotal_centavos
        FROM itens_pedido ORDER BY id
        """
        )
        .fetchall()
    )
    assert linhas == [(334, 0, 668), (101, 0, 101)]


@pytest.mark.parametrize(
    "item",
    [
        {"id": 1, "quantidade": 0, "valor_compra": 10, "subtotal": 0},
        {"id": 1, "quantidade": -1, "valor_compra": 10, "subtotal": -10},
        {"id": 1, "quantidade": 1.5, "valor_compra": 10, "subtotal": 15},
        {"id": 1, "quantidade": 1, "valor_compra": 0, "subtotal": 0},
        {"id": 1, "quantidade": 1, "valor_compra": -1, "subtotal": -1},
        {"id": 1, "quantidade": 2, "valor_compra": 10, "subtotal": 19},
    ],
)
def test_salvar_itens_rejeita_quantidades_e_valores_invalidos(database, item):
    with pytest.raises(ValueError):
        PedidoUtils.salvar_itens_pedido(1, [item])

    assert (
        database.get_connection()
        .execute("SELECT COUNT(*) FROM itens_pedido WHERE pedido_id = 1")
        .fetchone()[0]
        == 0
    )


def test_edicao_falha_reverte_cabecalho_e_preserva_itens(database):
    _inserir_item(database)
    item_inexistente = {
        "id": 999,
        "quantidade": 1,
        "valor_compra": 10,
        "subtotal": 10,
    }

    with pytest.raises(sqlite3.IntegrityError):
        PedidoUtils.atualizar_pedido(
            1, 1, [item_inexistente], 5, "nova observação", desconto=1
        )

    assert database.get_connection().execute(
        "SELECT valor_total_centavos, valor_frete_centavos, desconto_centavos, observacao "
        "FROM pedidos WHERE id = 1"
    ).fetchone() == (0, 0, 0, None)
    assert database.get_connection().execute(
        "SELECT produto_id, quantidade, preco_custo_centavos, subtotal_centavos "
        "FROM itens_pedido WHERE pedido_id = 1"
    ).fetchone() == (1, 2, 100, 200)


def test_criacao_falha_reverte_cabecalho_do_pedido(database):
    item_inexistente = {
        "id": 999,
        "quantidade": 1,
        "valor_compra": 10,
        "subtotal": 10,
    }

    with pytest.raises(sqlite3.IntegrityError):
        PedidoUtils.criar_pedido(1, [item_inexistente], 0)

    assert (
        database.get_connection().execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]
        == 1
    )


@pytest.mark.parametrize(
    ("subtotais", "frete", "desconto", "esperado"),
    [
        ([100], 5, 10, (100, 95)),
        ([100], 5, 0, (100, 105)),
        ([0.105, 0.205], 0.105, 0.055, (0.32, 0.37)),
        ([10], 2, 20, (10, 0)),
    ],
)
def test_calcular_totais_aplica_desconto_frete_e_arredondamento(
    subtotais, frete, desconto, esperado
):
    itens = [{"subtotal": subtotal} for subtotal in subtotais]

    assert PedidoUtils.calcular_totais_pedido(itens, frete, desconto) == esperado


@pytest.mark.parametrize(
    ("frete", "desconto", "mensagem"),
    [(20, 80, "desconto"), (20, -1, "desconto"), (-1, 0, "frete")],
)
def test_pedido_recusa_desconto_acima_do_subtotal_e_valores_negativos(
    database, frete, desconto, mensagem
):
    itens = [{"id": 1, "quantidade": 1, "valor_compra": 50, "subtotal": 50}]
    antes = list(database.get_connection().iterdump())

    with pytest.raises(ValueError, match=mensagem):
        PedidoUtils.criar_pedido(1, itens, frete, desconto=desconto)
    with pytest.raises(ValueError, match=mensagem):
        PedidoUtils.atualizar_pedido(1, 1, itens, frete, desconto=desconto)

    assert list(database.get_connection().iterdump()) == antes


def test_desconto_preservado_acima_do_novo_subtotal_e_recusado(database):
    with database.transacao() as cursor:
        cursor.execute("UPDATE pedidos SET desconto_centavos = 8000 WHERE id = 1")
    itens = [{"id": 1, "quantidade": 1, "valor_compra": 50, "subtotal": 50}]

    with pytest.raises(ValueError, match="desconto"):
        PedidoUtils.atualizar_pedido(1, 1, itens, 20)


def test_desconto_igual_ao_subtotal_mantem_o_frete(database):
    itens = [{"id": 1, "quantidade": 1, "valor_compra": 50, "subtotal": 50}]

    pedido_id = PedidoUtils.criar_pedido(1, itens, 20, desconto=50)

    assert database.get_connection().execute(
        "SELECT valor_total_centavos FROM pedidos WHERE id = ?", (pedido_id,)
    ).fetchone() == (2000,)


@pytest.mark.parametrize(
    ("desconto", "total_esperado"), [(None, 9500), (20, 8500), (0, 10500)]
)
def test_atualizar_pedido_preserva_ou_substitui_desconto(
    database, desconto, total_esperado
):
    with database.transacao() as cursor:
        cursor.execute("UPDATE pedidos SET desconto_centavos = 1000 WHERE id = 1")
    itens = [
        {
            "id": 1,
            "quantidade": 2,
            "valor_compra": 50,
            "subtotal": 100,
        }
    ]
    argumentos = {} if desconto is None else {"desconto": desconto}

    assert PedidoUtils.atualizar_pedido(1, 1, itens, 5, **argumentos)

    assert database.get_connection().execute(
        "SELECT valor_total_centavos, valor_frete_centavos, desconto_centavos "
        "FROM pedidos WHERE id = 1"
    ).fetchone() == (total_esperado, 500, 1000 if desconto is None else desconto * 100)


def test_recebimento_atualiza_somente_estoque(database):
    with database.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO itens_pedido
                (pedido_id, produto_id, quantidade, preco_custo_centavos, preco_venda_centavos, subtotal_centavos)
            VALUES (1, 1, 2, 1002, 1503, 2004)
            """
        )

    resumo = PedidoUtils.obter_resumo_recebimento(1)
    assert resumo["total_investimento"] == 20.04
    assert resumo["produtos"][0]["valor_compra"] == 10.02
    assert PedidoUtils.receber_pedido(1)

    assert database.get_connection().execute(
        "SELECT preco_custo_centavos, preco_venda_centavos, estoque "
        "FROM produtos WHERE id = 1"
    ).fetchone() == (100, 200, 2)


def _inserir_item(database, quantidade=2):
    with database.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO itens_pedido
                (pedido_id, produto_id, quantidade, preco_custo_centavos, subtotal_centavos)
            VALUES (1, 1, ?, 100, 200)
            """,
            (quantidade,),
        )


def _estado(database):
    conexao = database.get_connection()
    status = conexao.execute("SELECT status FROM pedidos WHERE id = 1").fetchone()[0]
    estoque = conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone()[0]
    return status, estoque


def test_recebimento_grava_a_data_local(database):
    """Antes a data era a de UTC: depois das 21h (UTC-3), saía o dia seguinte."""
    _inserir_item(database)
    assert PedidoUtils.receber_pedido(1)

    assert (
        database.get_connection()
        .execute("SELECT data_recebimento FROM pedidos WHERE id = 1")
        .fetchone()[0]
        == date.today().isoformat()
    )


def test_recebimento_duplicado_nao_soma_estoque_novamente(database):
    _inserir_item(database)
    assert PedidoUtils.receber_pedido(1)

    with pytest.raises(ErroERP, match="já foi recebido"):
        PedidoUtils.receber_pedido(1)

    assert _estado(database) == ("recebido", 2)


def test_pedido_recebido_nao_pode_ser_cancelado(database):
    _inserir_item(database)
    PedidoUtils.receber_pedido(1)

    with pytest.raises(ErroERP, match="já foi recebido"):
        PedidoUtils.cancelar_pedido(1)

    assert _estado(database) == ("recebido", 2)


def test_pedido_cancelado_nao_pode_ser_recebido_nem_cancelado(database):
    _inserir_item(database)
    assert PedidoUtils.cancelar_pedido(1)

    with pytest.raises(ErroERP, match="cancelado"):
        PedidoUtils.receber_pedido(1)
    with pytest.raises(ErroERP, match="cancelado"):
        PedidoUtils.cancelar_pedido(1)

    assert _estado(database) == ("cancelado", 0)


def test_recebimento_sem_itens_mantem_pedido_pendente(database):
    with pytest.raises(ErroERP, match="não possui itens"):
        PedidoUtils.receber_pedido(1)

    assert _estado(database) == ("pendente", 0)


def test_falha_no_recebimento_reverte_estoque_e_status(database):
    _inserir_item(database)
    with database.transacao() as cursor:
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_custo_centavos, preco_venda_centavos) "
            "VALUES (2, 'Outro', 100, 200)"
        )
        cursor.execute(
            """
            INSERT INTO itens_pedido
                (pedido_id, produto_id, quantidade, preco_custo_centavos, subtotal_centavos)
            VALUES (1, 2, 1, 100, 100)
            """
        )
        cursor.execute(
            """
            CREATE TRIGGER falhar_atualizacao_estoque
            BEFORE UPDATE OF estoque ON produtos
            WHEN NEW.id = 2
            BEGIN
                SELECT RAISE(ABORT, 'falha simulada');
            END
            """
        )

    with pytest.raises(sqlite3.IntegrityError, match="falha simulada"):
        PedidoUtils.receber_pedido(1)

    assert _estado(database) == ("pendente", 0)


def test_nao_permite_editar_pedido_recebido(database):
    _inserir_item(database)
    PedidoUtils.receber_pedido(1)

    with pytest.raises(ErroERP, match="já foi recebido"):
        PedidoUtils.atualizar_pedido(
            1,
            1,
            [{"id": 1, "quantidade": 1, "valor_compra": 50, "subtotal": 50}],
            0,
        )

    assert _estado(database) == ("recebido", 2)
    assert database.get_connection().execute(
        "SELECT quantidade, preco_custo_centavos FROM itens_pedido WHERE pedido_id = 1"
    ).fetchone() == (2, 100)


def test_nao_permite_adicionar_itens_a_pedido_recebido(database):
    _inserir_item(database)
    PedidoUtils.receber_pedido(1)

    with pytest.raises(ErroERP, match="já foi recebido"):
        PedidoUtils.salvar_itens_pedido(
            1, [{"id": 1, "quantidade": 1, "valor_compra": 10, "subtotal": 10}]
        )

    assert (
        database.get_connection()
        .execute("SELECT COUNT(*) FROM itens_pedido WHERE pedido_id = 1")
        .fetchone()[0]
        == 1
    )
