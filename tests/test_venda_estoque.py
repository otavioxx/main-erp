import pytest

from mainerp.data.database import Database
from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models import base_model
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.venda_utils import VendaEstoqueManager


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "venda_estoque.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (3, 'Produto A', 100, 200, 5)
            """
        )
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (8, 'Produto B', 100, 200, 2)
            """
        )
    yield database
    database.close_connection()


def test_atualizar_estoque_venda_subtrai_quantidade_de_cada_produto(monkeypatch):
    chamadas = []
    monkeypatch.setattr(
        DatabaseUtils, "executar_query", lambda query, params: chamadas.append(params)
    )

    resultado = VendaEstoqueManager.atualizar_estoque_venda(
        [{"id": 3, "quantidade": 2}, {"id": 8, "quantidade": 1}]
    )

    assert resultado is True
    assert chamadas == [(2, 3), (1, 8)]


def test_devolver_estoque_soma_quantidades_dos_itens_da_venda(monkeypatch):
    chamadas = []

    def executar_query(query, params):
        if query.startswith("SELECT"):
            return [(3, 2), (8, 1)]
        chamadas.append(params)

    monkeypatch.setattr(DatabaseUtils, "executar_query", executar_query)

    resultado = VendaEstoqueManager.devolver_estoque_venda(venda_id=14)

    assert resultado is True
    assert chamadas == [(2, 3), (1, 8)]


@pytest.mark.usefixtures("database")
def test_verificar_disponibilidade_confirma_estoque_suficiente():
    resultado = VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 3, "quantidade": 2}, {"id": 8, "quantidade": 2}]
    )

    assert resultado == (True, "")


def test_verificar_disponibilidade_rejeita_produto_sem_estoque_suficiente(database):
    with database.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 1 WHERE id = 3")

    resultado = VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 3, "quantidade": 2}]
    )

    assert resultado == (
        False,
        "Estoque insuficiente para produto ID 3: 1 disponível(is), 2 solicitado(s)",
    )


@pytest.mark.usefixtures("database")
def test_verificar_disponibilidade_rejeita_produto_inexistente():
    resultado = VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 99, "quantidade": 1}]
    )

    assert resultado == (False, "Produto ID 99 não encontrado")


@pytest.mark.usefixtures("database")
def test_verificar_disponibilidade_soma_linhas_repetidas():
    resultado = VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 3, "quantidade": 3}, {"id": 3, "quantidade": 3}]
    )

    assert resultado == (
        False,
        "Estoque insuficiente para produto ID 3: 5 disponível(is), 6 solicitado(s)",
    )


@pytest.mark.parametrize("ignorar_condicional", [None, 7])
def test_verificar_disponibilidade_desconta_reservas_ativas(
    database, ignorar_condicional
):
    with database.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO condicionais
            (id, cliente_id, data_condicional, status)
            VALUES (7, 1, '2026-11-22', 'ativa')
            """
        )
        cursor.execute(
            """
            INSERT INTO itens_condicional
            (condicional_id, produto_id, quantidade, preco_unitario_centavos)
            VALUES (7, 3, 4, 200)
            """
        )

    resultado = VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 3, "quantidade": 2}], ignorar_condicional
    )

    if ignorar_condicional is None:
        assert resultado == (
            False,
            "Estoque insuficiente para produto ID 3: 1 disponível(is), 2 solicitado(s)",
        )
    else:
        assert resultado == (True, "")

    produto = Produto.buscar_por_id(3)
    assert produto is not None
    assert produto.estoque == 5


def test_conversao_exclui_propria_reserva_mas_respeita_outras(database):
    with database.transacao() as cursor:
        for condicional_id, quantidade in [(7, 3), (8, 2)]:
            cursor.execute(
                """
                INSERT INTO condicionais (id, cliente_id, data_condicional, status)
                VALUES (?, 1, '2026-11-22', 'ativa')
                """,
                (condicional_id,),
            )
            cursor.execute(
                """
                INSERT INTO itens_condicional
                (condicional_id, produto_id, quantidade, preco_unitario_centavos)
                VALUES (?, 3, ?, 200)
                """,
                (condicional_id, quantidade),
            )

    assert VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 3, "quantidade": 3}], 7
    ) == (True, "")
    valido, mensagem = VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 3, "quantidade": 4}], 7
    )
    assert not valido
    assert "3 disponível" in mensagem
