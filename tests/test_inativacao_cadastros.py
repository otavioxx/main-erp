"""Inativação de clientes e fornecedores com pendências."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QCheckBox

from mainerp.core.exceptions import DadoInvalido
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import cliente as cliente_model
from mainerp.data.models import vale_troca as vale_model
from mainerp.data.models.cliente import Cliente
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.ui.dialogs.fornecedor_dialog import FornecedorDialog
from mainerp.ui.views.cliente_view import ClienteDialog


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "inativacao.db"))
    for modulo in (cliente_model, base_model, database_utils, vale_model):
        monkeypatch.setattr(modulo, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'MARIA')")
        cursor.execute("INSERT INTO fornecedores (id, nome) VALUES (1, 'TECIDOS')")
    yield database
    database.close_connection()


def _executar(banco: Database, *comandos: str) -> None:
    with banco.transacao() as cursor:
        for comando in comandos:
            cursor.execute(comando)


def _cliente() -> Cliente:
    cliente = Cliente.buscar_por_id(1)
    assert cliente is not None
    return cliente


def _fornecedor() -> Fornecedor:
    fornecedor = Fornecedor.buscar_por_id(1)
    assert fornecedor is not None
    return fornecedor


def _ativo(banco: Database, tabela: str) -> bool:
    with banco.transacao() as cursor:
        cursor.execute(f"SELECT ativo FROM {tabela} WHERE id = 1")
        return bool(cursor.fetchone()[0])


# ---------- Clientes ----------

PENDENCIAS_CLIENTE = {
    "parcela": (
        [
            "INSERT INTO vendas (id, cliente_id, data_venda) "
            "VALUES (1, 1, '2026-12-01')",
            "INSERT INTO duplicatas (venda_id, cliente_id, numero_parcela, "
            "data_vencimento, status, valor_parcela_centavos) "
            "VALUES (1, 1, 1, '2027-01-01', 'aberto', 5000)",
        ],
        "1 parcela(s) em aberto",
    ),
    "condicional": (
        [
            "INSERT INTO condicionais (cliente_id, data_condicional, status) "
            "VALUES (1, '2026-12-01', 'ativa')",
        ],
        "1 condicional(is) em aberto",
    ),
    "vale": (
        [
            "INSERT INTO vendas (id, cliente_id, data_venda) "
            "VALUES (1, 1, '2026-12-01')",
            "INSERT INTO devolucoes (id, venda_id, cliente_id, data_devolucao) "
            "VALUES (1, 1, 1, '2026-12-02')",
            "INSERT INTO vales_troca (id, cliente_id, devolucao_id, data_emissao) "
            "VALUES (1, 1, 1, '2026-12-02')",
            "INSERT INTO movimentos_vale (vale_id, tipo, valor_centavos) "
            "VALUES (1, 'emissao', 3000)",
        ],
        "1 vale(s)-troca com saldo disponível",
    ),
}


@pytest.mark.parametrize("pendencia", list(PENDENCIAS_CLIENTE))
def test_cliente_com_pendencia_nao_e_inativado(banco: Database, pendencia: str) -> None:
    comandos, motivo = PENDENCIAS_CLIENTE[pendencia]
    _executar(banco, *comandos)
    cliente = _cliente()
    assert cliente.motivos_para_nao_inativar() == [motivo]

    with pytest.raises(DadoInvalido, match="não pode ser inativado") as erro:
        cliente.inativar()
    assert erro.value.campo == "ativo"
    assert motivo in str(erro.value)
    assert _ativo(banco, "clientes")

    # Desmarcar "Cliente ativo" no cadastro também é recusado.
    cliente.ativo = False
    with pytest.raises(DadoInvalido, match="não pode ser inativado"):
        cliente.salvar()
    assert _ativo(banco, "clientes")


def test_cliente_sem_pendencia_e_inativado_e_parcela_paga_nao_conta(
    banco: Database,
) -> None:
    _executar(
        banco,
        "INSERT INTO vendas (id, cliente_id, data_venda) VALUES (1, 1, '2026-12-01')",
        "INSERT INTO duplicatas (venda_id, cliente_id, numero_parcela, "
        "data_vencimento, status, valor_parcela_centavos) "
        "VALUES (1, 1, 1, '2027-01-01', 'pago', 5000)",
        "INSERT INTO condicionais (cliente_id, data_condicional, status) "
        "VALUES (1, '2026-12-01', 'finalizada')",
    )
    cliente = _cliente()
    assert cliente.motivos_para_nao_inativar() == []
    cliente.inativar()
    assert not _ativo(banco, "clientes")
    cliente.reativar()
    cliente.ativo = False
    cliente.salvar()
    assert not _ativo(banco, "clientes")


def test_cliente_ja_inativo_com_pendencia_pode_ser_editado(banco: Database) -> None:
    _executar(banco, *PENDENCIAS_CLIENTE["parcela"][0])
    _executar(banco, "UPDATE clientes SET ativo = 0 WHERE id = 1")
    cliente = _cliente()
    cliente.telefone = "11999998888"
    cliente.salvar()
    cliente.reativar()
    assert _ativo(banco, "clientes")


def test_falha_na_verificacao_impede_inativar(
    banco: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar(_cliente_id: object) -> list[tuple[int, str, int, int]]:
        raise sqlite3.OperationalError("no such table: vales_troca")

    monkeypatch.setattr(vale_model.ValeTroca, "vales_em_aberto", staticmethod(falhar))
    cliente = _cliente()
    with pytest.raises(DadoInvalido, match="Não foi possível verificar"):
        cliente.inativar()
    assert _ativo(banco, "clientes")


@pytest.mark.parametrize("ativo", [True, False])
def test_dialogo_do_cliente_preserva_a_situacao(
    banco: Database, app: QApplication, ativo: bool
) -> None:
    """Sem a caixa de situação, salvar o cadastro mantém ativo ou inativo."""
    # Com pendência, o cliente ativo continua podendo ser editado.
    _executar(banco, *PENDENCIAS_CLIENTE["condicional"][0])
    _executar(banco, f"UPDATE clientes SET ativo = {int(ativo)} WHERE id = 1")
    dialogo = ClienteDialog(cliente=_cliente())
    assert not dialogo.findChildren(QCheckBox)
    dialogo.show()
    dialogo.observacao_edit.setPlainText("Alterado")
    dialogo.accept()
    assert dialogo.result() == ClienteDialog.DialogCode.Accepted
    cliente = dialogo.get_data()
    assert cliente.ativo is ativo
    cliente.salvar()
    assert _ativo(banco, "clientes") is ativo
    dialogo.close()
    dialogo.deleteLater()
    app.processEvents()


# ---------- Fornecedores ----------


def test_fornecedor_com_produto_ativo_ou_pedido_pendente_nao_e_inativado(
    banco: Database,
) -> None:
    _executar(
        banco,
        "INSERT INTO produtos (id, nome, fornecedor_id, ativo) "
        "VALUES (1, 'CAMISA', 1, 1)",
        "INSERT INTO pedidos (fornecedor_id, data_pedido, status) "
        "VALUES (1, '2026-12-01', 'pendente')",
    )
    fornecedor = _fornecedor()
    assert fornecedor.motivos_para_nao_inativar() == [
        "1 produto(s) ativo(s) cadastrado(s)",
        "1 pedido(s) pendente(s)",
    ]
    with pytest.raises(DadoInvalido, match="não pode ser inativado"):
        fornecedor.inativar()
    fornecedor.ativo = False
    with pytest.raises(DadoInvalido, match="não pode ser inativado"):
        fornecedor.salvar()
    assert _ativo(banco, "fornecedores")

    # Produto inativo e pedido recebido ou cancelado não impedem.
    _executar(
        banco,
        "UPDATE produtos SET ativo = 0",
        "UPDATE pedidos SET status = 'recebido'",
        "INSERT INTO pedidos (fornecedor_id, data_pedido, status) "
        "VALUES (1, '2026-12-01', 'cancelado')",
    )
    fornecedor = _fornecedor()
    assert fornecedor.motivos_para_nao_inativar() == []
    fornecedor.inativar()
    assert not _ativo(banco, "fornecedores")


@pytest.mark.parametrize("ativo", [True, False])
def test_dialogo_do_fornecedor_preserva_a_situacao(
    banco: Database, app: QApplication, ativo: bool
) -> None:
    """Sem a caixa de situação, salvar o cadastro mantém ativo ou inativo."""
    _executar(banco, f"UPDATE fornecedores SET ativo = {int(ativo)} WHERE id = 1")
    dialogo = FornecedorDialog(fornecedor=_fornecedor())
    assert not dialogo.findChildren(QCheckBox)
    dialogo.show()
    dialogo.observacao_edit.setPlainText("Alterado")
    dialogo.accept()
    assert dialogo.result() == FornecedorDialog.DialogCode.Accepted
    assert _ativo(banco, "fornecedores") is ativo
    dialogo.close()
    dialogo.deleteLater()
    app.processEvents()
