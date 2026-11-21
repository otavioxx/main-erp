import pytest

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
            "preco_custo": 3.335,
            "preco_venda": 5.005,
            "subtotal": 6.67,
        },
        {
            "id": 1,
            "quantidade": 1,
            "preco_custo": 1.01,
            "preco_venda": 2.03,
            "subtotal": 1.01,
        },
    ]

    assert PedidoUtils.calcular_totais_pedido(itens, frete=0.1) == (7.68, 7.78)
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
    assert linhas == [(334, 501, 667), (101, 203, 101)]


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
            "preco_custo": 50,
            "preco_venda": 75,
            "subtotal": 100,
        }
    ]
    argumentos = {} if desconto is None else {"desconto": desconto}

    assert PedidoUtils.atualizar_pedido(1, 1, itens, 5, **argumentos)

    assert database.get_connection().execute(
        "SELECT valor_total_centavos, valor_frete_centavos, desconto_centavos "
        "FROM pedidos WHERE id = 1"
    ).fetchone() == (total_esperado, 500, 1000 if desconto is None else desconto * 100)


def test_recebimento_atualiza_produtos_com_precos_em_centavos(database):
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
    assert resumo["produtos"][0]["novo_custo"] == 10.02
    assert PedidoUtils.receber_pedido(1)

    cursor = database.get_connection().cursor()
    cursor.execute(
        "SELECT preco_custo_centavos, preco_venda_centavos, estoque "
        "FROM produtos WHERE id = 1"
    )
    assert cursor.fetchone() == (1002, 1503, 2)
