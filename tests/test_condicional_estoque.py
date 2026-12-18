from datetime import date
from types import SimpleNamespace
from typing import cast

import pytest

from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import condicional as condicional_model
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs.condicional_dialog_operations import (
    _CondicionalDialogOperations,
)
from mainerp.ui.dialogs.quantidade_dialog import mensagem_sem_estoque
from mainerp.ui.dialogs.venda_dialog_operations import _VendaDialogOperations


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "condicional_estoque.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(condicional_model, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (1, 'Camisa', 1000, 2000, 5)
            """
        )
    yield database
    database.close_connection()


def _criar_condicional(quantidade, status="ativa"):
    condicional = condicional_model.Condicional(cliente_id=1, status=status)
    condicional.itens = [
        {"produto_id": 1, "quantidade": quantidade, "preco_unitario": 20}
    ]
    condicional.salvar()
    return condicional


def _produto():
    produto = Produto.buscar_por_id(1)
    assert produto is not None
    return produto


@pytest.mark.usefixtures("database")
def test_disponivel_desconta_apenas_condicionais_ativas():
    ativa = _criar_condicional(2)
    _criar_condicional(1).marcar_como_convertida()
    _criar_condicional(1).marcar_como_devolvida()

    produto = _produto()

    assert produto.estoque == 5
    assert produto.calcular_estoque_disponivel() == 3
    assert produto.calcular_estoque_disponivel(ativa.id) == 5


@pytest.mark.usefixtures("database")
def test_devolucao_libera_reserva_sem_alterar_estoque():
    condicional = _criar_condicional(5)
    assert _produto().calcular_estoque_disponivel() == 0

    condicional.marcar_como_devolvida()

    produto = _produto()
    assert produto.estoque == 5
    assert produto.calcular_estoque_disponivel() == 5


def test_condicional_nao_reserva_unidade_ja_reservada(database):
    _criar_condicional(4)

    with pytest.raises(ValueError, match="1 unidade"):
        _criar_condicional(2)

    assert database.get_connection().execute(
        "SELECT COUNT(*) FROM condicionais"
    ).fetchone() == (1,)


def test_edicao_ignora_propria_reserva_e_aceita_reducao_legada(database):
    condicional = _criar_condicional(4)

    condicional.itens[0]["quantidade"] = 5
    condicional.salvar()

    with database.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 2 WHERE id = 1")
    assert _produto().calcular_estoque_disponivel() == 0

    condicional.itens[0]["quantidade"] = 3
    condicional.salvar()

    condicional.itens[0]["quantidade"] = 4
    with pytest.raises(ValueError, match="Estoque disponível insuficiente"):
        condicional.salvar()


@pytest.mark.usefixtures("database")
def test_telas_ignoram_a_reserva_da_propria_condicional():
    condicional = _criar_condicional(5)
    produto = _produto()

    def venda(origem_id):
        return cast(
            _VendaDialogOperations, SimpleNamespace(condicional_origem_id=origem_id)
        )

    def tela_condicional(condicional_id):
        return cast(
            _CondicionalDialogOperations,
            SimpleNamespace(condicional_id=condicional_id),
        )

    calcular_venda = _VendaDialogOperations._calcular_estoque_disponivel
    calcular_condicional = _CondicionalDialogOperations._calcular_estoque_disponivel
    assert calcular_venda(venda(None), produto) == 0
    assert calcular_venda(venda(condicional.id), produto) == 5
    assert calcular_condicional(tela_condicional(None), produto) == 0
    assert calcular_condicional(tela_condicional(condicional.id), produto) == 5


def _reservar(quantidade: int, saida: date, prevista: date) -> int:
    condicional = condicional_model.Condicional(
        cliente_id=1, data_condicional=saida, data_prevista_devolucao=prevista
    )
    condicional.itens = [
        {"produto_id": 1, "quantidade": quantidade, "preco_unitario": 20}
    ]
    condicional.salvar()
    assert condicional.id is not None
    return condicional.id


@pytest.mark.usefixtures("database")
def test_aviso_sem_estoque_lista_as_condicionais_que_reservam():
    antiga = _reservar(1, date(2026, 6, 30), date(2026, 7, 3))
    futura = _reservar(4, date(2099, 1, 1), date(2099, 1, 8))

    mensagem = mensagem_sem_estoque(_produto(), "incluído na condicional")

    assert "não pode ser incluído na condicional" in mensagem
    assert "vendido" not in mensagem
    assert (
        f"• 1 unidade na condicional #{antiga} (cliente Cliente, "
        "devolução prevista em 03/07/2026, atrasada)"
    ) in mensagem
    assert (
        f"• 4 unidades na condicional #{futura} (cliente Cliente, "
        "devolução prevista em 08/01/2099)"
    ) in mensagem
    assert mensagem.index(f"#{antiga}") < mensagem.index(f"#{futura}")
    assert "Marcar Devolvida" in mensagem


@pytest.mark.usefixtures("database")
def test_aviso_sem_estoque_ignora_a_condicional_em_conversao():
    convertida = _reservar(2, date(2026, 6, 30), date(2026, 7, 3))
    outra = _reservar(3, date(2026, 6, 30), date(2026, 7, 3))

    mensagem = mensagem_sem_estoque(_produto(), "vendido", convertida)

    assert f"#{outra}" in mensagem
    assert f"#{convertida}" not in mensagem


def test_aviso_sem_estoque_fisico_nao_cita_condicionais(database):
    _reservar(1, date(2026, 6, 30), date(2026, 7, 3))
    with database.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 0 WHERE id = 1")

    assert mensagem_sem_estoque(_produto(), "vendido") == (
        "O produto 'Camisa' está sem estoque e não pode ser vendido."
    )


def test_aviso_sem_estoque_resume_muitas_condicionais(database):
    with database.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 7 WHERE id = 1")
    for _ in range(7):
        _reservar(1, date(2026, 6, 30), date(2026, 7, 3))

    mensagem = mensagem_sem_estoque(_produto(), "vendido")

    assert mensagem.count("• 1 unidade") == 5
    assert "• e mais 2 condicional(is)" in mensagem
