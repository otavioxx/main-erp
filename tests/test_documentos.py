"""CPF e CNPJ: validação, formatação e regras de clientes, fornecedores e empresa."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import cliente as cliente_model
from mainerp.data.models import empresa as empresa_model
from mainerp.data.models.cliente import Cliente
from mainerp.data.models.empresa import Empresa
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.domain.utils.documentos import (
    cnpj_valido,
    cpf_valido,
    formatar_documento,
    normalizar_documento,
    validar_cpf_cnpj,
)
from mainerp.ui.views.cliente_view import ClienteDialog

CPF = "529.982.247-25"
CPF_2 = "111.444.777-35"
CNPJ = "11.222.333/0001-81"
CNPJ_ALFANUMERICO = "12.ABC.345/01DE-35"


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "documentos.db"))
    monkeypatch.setattr(cliente_model, "obter_database", lambda: database)
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(empresa_model, "obter_database", lambda: database)
    yield database
    database.close_connection()


def _gravar_direto(banco: Database, tabela: str, coluna: str, valor: str) -> int:
    """Simula um cadastro antigo, gravado antes da validação."""
    with banco.transacao() as cursor:
        cursor.execute(
            f"INSERT INTO {tabela} (nome, {coluna}) VALUES ('ANTIGO', ?)", (valor,)
        )
        id_ = cursor.lastrowid
    assert id_ is not None
    return id_


def _documento_gravado(banco: Database, tabela: str, coluna: str, id_: int) -> str:
    with banco.transacao() as cursor:
        cursor.execute(f"SELECT {coluna} FROM {tabela} WHERE id = ?", (id_,))
        return cursor.fetchone()[0]


# ---------- Validação e formatação ----------


@pytest.mark.parametrize(
    ("texto", "cpf", "cnpj"),
    [
        (CPF, True, False),
        (CPF_2, True, False),
        ("123.456.789-00", False, False),
        ("111.111.111-11", False, False),
        (CNPJ, False, True),
        (CNPJ_ALFANUMERICO, False, True),
        ("12.abc.345/01de-35", False, True),
        ("11.222.333/0001-80", False, False),
        ("00.000.000/0000-00", False, False),
        ("12.ABC.345/01DE-3X", False, False),
    ],
)
def test_digitos_verificadores(texto: str, cpf: bool, cnpj: bool) -> None:
    documento = normalizar_documento(texto)
    assert cpf_valido(documento) is cpf
    assert cnpj_valido(documento) is cnpj


def test_normaliza_e_formata() -> None:
    assert normalizar_documento(" 529.982.247-25 ") == "52998224725"
    assert normalizar_documento("12.abc.345/01de-35") == "12ABC34501DE35"
    assert formatar_documento("52998224725") == CPF
    assert formatar_documento("11222333000181") == CNPJ
    assert formatar_documento("12abc34501de35") == CNPJ_ALFANUMERICO
    assert formatar_documento(" 123 ") == "123"
    assert formatar_documento(None) == ""


def test_validar_aceita_vazio_e_recusa_invalidos() -> None:
    assert validar_cpf_cnpj("  ") == ""
    assert validar_cpf_cnpj(CPF) == "52998224725"
    assert validar_cpf_cnpj(CNPJ_ALFANUMERICO, aceita_cpf=False) == "12ABC34501DE35"
    with pytest.raises(ValueError, match="CPF inválido"):
        validar_cpf_cnpj("123.456.789-00")
    with pytest.raises(ValueError, match="CNPJ inválido. Confira"):
        validar_cpf_cnpj("11.222.333/0001-80")
    with pytest.raises(ValueError, match="o CPF tem 11 números"):
        validar_cpf_cnpj("123")
    with pytest.raises(ValueError, match="o CNPJ tem 14 caracteres"):
        validar_cpf_cnpj(CPF, aceita_cpf=False)


# ---------- Clientes ----------


def test_cliente_grava_sem_pontuacao_e_aceita_em_branco(banco: Database) -> None:
    cliente = Cliente(nome="MARIA", cpf_cnpj=CPF)
    cliente.salvar()
    assert cliente.id is not None
    assert cliente.cpf_cnpj == "52998224725"
    assert _documento_gravado(banco, "clientes", "cpf_cnpj", cliente.id) == (
        "52998224725"
    )

    sem_documento = Cliente(nome="JOÃO", cpf_cnpj=" ")
    sem_documento.salvar()
    assert sem_documento.id is not None
    assert _documento_gravado(banco, "clientes", "cpf_cnpj", sem_documento.id) is None

    empresa = Cliente(nome="LOJA", cpf_cnpj=CNPJ_ALFANUMERICO)
    empresa.salvar()
    assert empresa.cpf_cnpj == "12ABC34501DE35"


@pytest.mark.usefixtures("banco")
def test_cliente_com_documento_invalido_nao_e_gravado() -> None:
    cliente = Cliente(nome="MARIA", cpf_cnpj="123.456.789-00")
    with pytest.raises(ValueError, match="CPF inválido"):
        cliente.salvar()
    assert cliente.id is None
    assert Cliente.buscar_todos() == []


def test_cliente_repetido_e_recusado_mesmo_com_outra_pontuacao(
    banco: Database,
) -> None:
    antigo = _gravar_direto(banco, "clientes", "cpf_cnpj", CPF)
    with banco.transacao() as cursor:
        cursor.execute("UPDATE clientes SET ativo = 0 WHERE id = ?", (antigo,))

    with pytest.raises(ValueError, match=r"CPF/CNPJ: ANTIGO \(inativo\)"):
        Cliente(nome="MARIA", cpf_cnpj="52998224725").salvar()

    # O próprio cliente pode ser salvo de novo, e o documento perde a pontuação.
    proprio = Cliente.buscar_por_id(antigo)
    assert proprio is not None
    proprio.salvar()
    assert _documento_gravado(banco, "clientes", "cpf_cnpj", antigo) == "52998224725"


def test_cliente_antigo_com_documento_invalido(banco: Database) -> None:
    antigo = _gravar_direto(banco, "clientes", "cpf_cnpj", "123.456.789-00")
    cliente = Cliente.buscar_por_id(antigo)
    assert cliente is not None

    # Fica como está, e inativar ou reativar não exige corrigir.
    cliente.inativar()
    cliente.reativar()
    recarregado = Cliente.buscar_por_id(antigo)
    assert recarregado is not None and recarregado.ativo
    assert recarregado.cpf_cnpj == "123.456.789-00"

    # Editar só salva com o documento corrigido ou apagado.
    cliente.telefone = "11999998888"
    with pytest.raises(ValueError, match="CPF inválido"):
        cliente.salvar()
    assert _documento_gravado(banco, "clientes", "cpf_cnpj", antigo) == (
        "123.456.789-00"
    )
    cliente.cpf_cnpj = ""
    cliente.salvar()
    assert _documento_gravado(banco, "clientes", "cpf_cnpj", antigo) is None


@pytest.mark.usefixtures("banco")
def test_cliente_erro_de_integridade_que_nao_e_documento(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Sem a conferência, o nome vazio chega ao NOT NULL do banco.
    monkeypatch.setattr(Cliente, "conferir", lambda _self: "52998224725")
    cliente = Cliente(nome="MARIA", cpf_cnpj=CPF)
    cliente.nome = cast(Any, None)
    with pytest.raises(ValueError, match="Não foi possível salvar o cliente"):
        cliente.salvar()


@pytest.mark.usefixtures("banco")
def test_dialogo_do_cliente_so_fecha_com_documento_valido(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    avisos: list[tuple[str, str]] = []

    def aviso(*args: object) -> QMessageBox.StandardButton:
        avisos.append((str(args[1]), str(args[2])))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", aviso)
    Cliente(nome="ANA", cpf_cnpj=CPF_2).salvar()
    dialogo = ClienteDialog(cliente=Cliente(nome="MARIA"))

    dialogo.cpf_cnpj_edit.setText("123.456.789-00")
    dialogo.accept()
    assert dialogo.result() != ClienteDialog.DialogCode.Accepted
    assert avisos[-1] == (
        "Dados do cliente",
        "CPF inválido. Confira os números digitados.",
    )

    dialogo.cpf_cnpj_edit.setText("11144477735")
    dialogo.accept()
    assert dialogo.result() != ClienteDialog.DialogCode.Accepted
    assert "Já existe um cliente com este CPF/CNPJ: ANA." in avisos[-1][1]

    dialogo.cpf_cnpj_edit.setText("52998224725")
    dialogo.cpf_cnpj_edit.editingFinished.emit()
    assert dialogo.cpf_cnpj_edit.text() == CPF
    dialogo.accept()
    assert dialogo.result() == ClienteDialog.DialogCode.Accepted
    assert len(avisos) == 2
    dialogo.deleteLater()
    app.processEvents()


# ---------- Fornecedores ----------


def test_fornecedor_valida_cnpj_e_repeticao(banco: Database) -> None:
    fornecedor = Fornecedor(nome="TECIDOS", cnpj=CNPJ)
    fornecedor.salvar()
    assert fornecedor.id is not None
    assert _documento_gravado(banco, "fornecedores", "cnpj", fornecedor.id) == (
        "11222333000181"
    )

    with pytest.raises(ValueError, match="o CNPJ tem 14 caracteres"):
        Fornecedor(nome="PESSOA", cnpj=CPF).salvar()
    with pytest.raises(ValueError, match="CNPJ inválido"):
        Fornecedor(nome="ERRADO", cnpj="11.222.333/0001-80").salvar()
    with pytest.raises(ValueError, match="fornecedor com este CNPJ: TECIDOS."):
        Fornecedor(nome="OUTRO", cnpj="11222333000181").salvar()
    Fornecedor(nome="SEM CNPJ").salvar()


def test_fornecedor_antigo_com_cnpj_invalido(banco: Database) -> None:
    antigo = _gravar_direto(banco, "fornecedores", "cnpj", "11.222.333/0001-80")
    fornecedor = Fornecedor.buscar_por_id(antigo)
    assert fornecedor is not None

    fornecedor.inativar()
    fornecedor.reativar()
    assert _documento_gravado(banco, "fornecedores", "cnpj", antigo) == (
        "11.222.333/0001-80"
    )
    with pytest.raises(ValueError, match="CNPJ inválido"):
        fornecedor.salvar()
    fornecedor.cnpj = CNPJ
    fornecedor.salvar()
    assert _documento_gravado(banco, "fornecedores", "cnpj", antigo) == (
        "11222333000181"
    )


# ---------- Empresa ----------


@pytest.mark.usefixtures("banco")
def test_empresa_valida_o_cnpj_ao_salvar() -> None:
    empresa = Empresa(nome="LOJA", cnpj=CNPJ_ALFANUMERICO)
    empresa.salvar()
    assert Empresa.buscar().cnpj == "12ABC34501DE35"

    for invalido, mensagem in (
        ("12.ABC.345/01DE-36", "CNPJ inválido"),
        (CPF, "o CNPJ tem 14 caracteres"),
    ):
        lida = Empresa.buscar()
        lida.cnpj = invalido
        with pytest.raises(ValueError, match=mensagem):
            lida.salvar()
        assert Empresa.buscar().cnpj == "12ABC34501DE35"

    lida = Empresa.buscar()
    lida.cnpj = ""
    lida.salvar()
    assert Empresa.buscar().cnpj == ""
