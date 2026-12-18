import pytest

from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.money import para_centavos
from mainerp.domain.utils.venda_utils import (
    VendaCalculator,
    VendaRepository,
    VendaUtils,
    VendaValidator,
)


@pytest.fixture
def database_para_validacao(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "venda_validacao.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (1, 'Produto', 500, 1000, 5)
            """
        )
    yield database
    database.close_connection()


@pytest.mark.parametrize(
    ("produto", "desconto", "mensagem"),
    [
        ({"id": True, "preco": 10, "quantidade": 1, "subtotal": 10}, 0, "Produto"),
        ({"id": 1, "preco": 10, "quantidade": 0, "subtotal": 0}, 0, "quantidade"),
        ({"id": 1, "preco": 10, "quantidade": 1.5, "subtotal": 15}, 0, "quantidade"),
        ({"id": 1, "preco": 0, "quantidade": 1, "subtotal": 0}, 0, "preço"),
        ({"id": 1, "preco": 10, "quantidade": 1}, 0, "Subtotal"),
        ({"id": 1, "preco": 10, "quantidade": 1, "subtotal": 9}, 0, "Subtotal"),
        ({"id": 1, "preco": 10, "quantidade": 1, "subtotal": 10}, -1, "negativo"),
        ({"id": 1, "preco": 10, "quantidade": 1, "subtotal": 10}, 10, "0,01"),
        ({"id": 1, "preco": 10, "quantidade": 1, "subtotal": 10}, 11, "superar"),
    ],
)
def test_validar_venda_para_finalizacao_recusa_dados_invalidos(
    produto, desconto, mensagem
):
    valido, erro = VendaValidator.validar_venda_para_finalizacao(
        {"id": 1}, [produto], desconto
    )

    assert not valido
    assert mensagem.casefold() in erro.casefold()


@pytest.mark.parametrize("cliente", [{"id": 0}, {"id": True}, {"id": None}])
def test_validar_venda_recusa_cliente_com_identificador_invalido(cliente):
    produtos = [{"id": 1, "preco": 10, "quantidade": 1, "subtotal": 10}]

    valido, erro = VendaValidator.validar_venda_para_finalizacao(cliente, produtos)

    assert not valido
    assert "Cliente inválido" in erro


def test_validar_finalizacao_reune_dados_desconto_e_estoque(
    database_para_validacao,
):
    produtos = [{"id": 1, "preco": 10, "quantidade": 1, "subtotal": 10}]

    assert VendaUtils.validar_finalizacao({"id": 1}, produtos, desconto=9.99) == (
        True,
        "",
    )
    assert VendaUtils.validar_finalizacao({"id": 1}, produtos, desconto=10) == (
        False,
        "O total da venda deve ser de pelo menos R$ 0,01.",
    )
    with database_para_validacao.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 0 WHERE id = 1")
    assert VendaUtils.validar_finalizacao({"id": 1}, produtos) == (
        False,
        "Estoque insuficiente para produto ID 1: 0 disponível(is), 1 solicitado(s)",
    )


@pytest.mark.parametrize(
    ("preco", "quantidade", "esperado"),
    [
        (12.50, 3, 37.50),
        (1.005, 1, 1.01),
        (0, 4, 0.0),
    ],
)
def test_calcular_subtotal_produto(preco, quantidade, esperado):
    assert VendaCalculator.calcular_subtotal_produto(preco, quantidade) == esperado


def test_calcular_total_produtos_arredonda_soma():
    produtos = [{"subtotal": 10.105}, {"subtotal": 2.205}]

    assert VendaCalculator.calcular_total_produtos(produtos) == 12.32


def test_calculos_de_venda_usam_centavos_inteiros():
    assert VendaCalculator.calcular_subtotal_produto_centavos(1.005, 2) == 202
    assert (
        VendaCalculator.calcular_total_produtos_centavos(
            [{"subtotal": 10.105}, {"subtotal": 2.205}]
        )
        == 1232
    )
    assert VendaCalculator.aplicar_desconto_centavos(1000, 125) == 875
    assert VendaCalculator.calcular_valor_parcela_centavos(1000, 3) == 333


@pytest.mark.parametrize(
    ("total", "entrada", "esperado"), [(10000, 0, 10000), (10001, 2500, 7501)]
)
def test_calcular_financiado_centavos(total, entrada, esperado):
    assert VendaCalculator.calcular_financiado_centavos(total, entrada) == esperado


@pytest.mark.parametrize(
    ("total", "entrada"), [(10000, -1), (10000, 10000), (10000, 10001), (0, 0)]
)
def test_calcular_financiado_rejeita_entrada_invalida(total, entrada):
    with pytest.raises(ValueError):
        VendaCalculator.calcular_financiado_centavos(total, entrada)


@pytest.mark.parametrize(
    ("subtotal", "desconto", "esperado"),
    [
        (100, 15, 85.0),
        (10, 12, 0.0),
        (10.555, 0.555, 10.0),
    ],
)
def test_aplicar_desconto_limita_total_a_zero(subtotal, desconto, esperado):
    assert VendaCalculator.aplicar_desconto(subtotal, desconto) == esperado


@pytest.mark.parametrize(
    ("total", "parcelas", "esperado"),
    [
        (100, 4, 25.0),
        (10, 3, 3.33),
        (100, 0, 100),
        (100, -1, 100),
    ],
)
def test_calcular_valor_parcela(total, parcelas, esperado):
    assert VendaCalculator.calcular_valor_parcela(total, parcelas) == esperado


def test_distribuir_desconto_proporcional_preserva_itens_de_entrada():
    produtos = [
        {"id": 1, "subtotal": 60},
        {"id": 2, "subtotal": 40},
    ]

    resultado = VendaCalculator.distribuir_desconto_proporcional(produtos, 10)

    assert resultado == [
        {"id": 1, "subtotal": 60, "desconto": 6.0, "subtotal_com_desconto": 54.0},
        {"id": 2, "subtotal": 40, "desconto": 4.0, "subtotal_com_desconto": 36.0},
    ]
    assert produtos == [{"id": 1, "subtotal": 60}, {"id": 2, "subtotal": 40}]


def test_distribuir_desconto_preserva_total_em_centavos():
    produtos = [{"subtotal": 10.00}, {"subtotal": 10.00}, {"subtotal": 10.00}]

    resultado = VendaCalculator.distribuir_desconto_proporcional(produtos, 1.00)

    assert sum(para_centavos(item["desconto"]) for item in resultado) == 100
    assert [item["desconto"] for item in resultado] == [0.33, 0.33, 0.34]


@pytest.mark.parametrize(
    ("quantidade", "estoque", "ja_selecionada", "valido"),
    [
        (2, 5, 1, True),
        (0, 5, 0, False),
        (5, 5, 1, False),
        (-1, 5, 0, False),
    ],
)
def test_validar_quantidade_disponivel(quantidade, estoque, ja_selecionada, valido):
    resultado, mensagem = VendaValidator.validar_quantidade_disponivel(
        quantidade, estoque, ja_selecionada
    )

    assert resultado is valido
    assert (mensagem == "") is valido


def test_repository_itens_venda_grava_centavos_e_retorna_reais(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "itens_venda_centavos.db"))
    monkeypatch.setattr("mainerp.data.database_utils.obter_database", lambda: database)

    try:
        with database.transacao() as cursor:
            cursor.execute(
                """
                INSERT INTO produtos (id, nome, preco_custo_centavos, preco_venda_centavos)
                VALUES (1, 'Produto', 0, 0)
                """
            )
            cursor.execute("PRAGMA table_info(produtos)")
            colunas_produto = {coluna[1] for coluna in cursor.fetchall()}
            for coluna in ("referencia", "cor", "tamanho"):
                if coluna not in colunas_produto:
                    cursor.execute(f"ALTER TABLE produtos ADD COLUMN {coluna} TEXT")
            cursor.execute("INSERT INTO vendas (id, total_centavos) VALUES (1, 1001)")

        assert VendaRepository.salvar_itens_venda(
            1,
            [
                {
                    "id": 1,
                    "quantidade": 2,
                    "preco": 5.005,
                    "desconto": 0.015,
                }
            ],
        )

        assert database.get_connection().execute(
            """
            SELECT preco_unitario_centavos, desconto_centavos
            FROM itens_venda WHERE venda_id = 1
            """
        ).fetchone() == (501, 2)

        item = VendaRepository.buscar_itens_venda_detalhados(1)[0]
        assert item[:6] == (1, 1, 1, 2, 5.01, 0.02)
        assert item[6] == "Produto"
    finally:
        database.close_connection()
