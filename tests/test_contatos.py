"""E-mail e telefone: formato conferido quando informados."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import cliente as cliente_model
from mainerp.data.models.cliente import Cliente, DadoInvalido
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.domain.utils.contatos import (
    formatar_telefone,
    validar_email,
    validar_telefone,
)
from mainerp.ui.views.cliente_view import ClienteDialog


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "contatos.db"))
    monkeypatch.setattr(cliente_model, "obter_database", lambda: database)
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    yield database
    database.close_connection()


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("", ""),
        ("  ", ""),
        ("(11) 99999-8888", "11999998888"),
        ("11 3333-4444", "1133334444"),
        ("+55 (11) 99999-8888", "11999998888"),
        ("1133334444", "1133334444"),
    ],
)
def test_telefone_valido(texto: str, esperado: str) -> None:
    assert validar_telefone(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "mensagem"),
    [
        ("99999-8888", "com 10 ou 11 dígitos"),
        ("(01) 3333-4444", "com 10 ou 11 dígitos"),
        ("11 99999-88889", "com 10 ou 11 dígitos"),
        ("11 9999-ABCD", "com 10 ou 11 dígitos"),
        ("(11) 89999-8888", "começa com 9 depois do DDD"),
    ],
)
def test_telefone_invalido(texto: str, mensagem: str) -> None:
    with pytest.raises(ValueError, match=mensagem):
        validar_telefone(texto)


def test_formatar_telefone() -> None:
    assert formatar_telefone("11999998888") == "(11) 99999-8888"
    assert formatar_telefone("1133334444") == "(11) 3333-4444"
    assert formatar_telefone(" 1234 ") == "1234"
    assert formatar_telefone(None) == ""


@pytest.mark.parametrize("email", ["maria@email.com", " MARIA@LOJA.COM.BR ", ""])
def test_email_valido(email: str) -> None:
    assert validar_email(email) == email.strip()


@pytest.mark.parametrize(
    "email",
    ["maria", "maria@", "maria@email", "@email.com", "ma ria@email.com", "a@b."],
)
def test_email_invalido(email: str) -> None:
    with pytest.raises(ValueError, match="E-mail inválido"):
        validar_email(email)


def test_cliente_grava_telefone_so_com_digitos(banco: Database) -> None:
    cliente = Cliente(nome="MARIA", telefone="(11) 99999-8888", email=" m@x.com ")
    cliente.salvar()
    assert (cliente.telefone, cliente.email) == ("11999998888", "m@x.com")
    with banco.transacao() as cursor:
        cursor.execute("SELECT telefone, email FROM clientes")
        assert cursor.fetchone() == ("11999998888", "m@x.com")


@pytest.mark.usefixtures("banco")
@pytest.mark.parametrize(
    ("campo", "valor"), [("telefone", "1234"), ("email", "maria@email")]
)
def test_cliente_com_contato_invalido_nao_e_gravado(campo: str, valor: str) -> None:
    cliente = Cliente(nome="MARIA")
    setattr(cliente, campo, valor)
    with pytest.raises(DadoInvalido) as erro:
        cliente.salvar()
    assert erro.value.campo == campo
    assert Cliente.buscar_todos() == []


def test_cliente_antigo_com_telefone_invalido_so_corrige_ao_editar(
    banco: Database,
) -> None:
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (nome, telefone) VALUES ('ANTIGO', '123')")
    cliente = Cliente.buscar_todos()[0]
    cliente.inativar()
    cliente.reativar()
    with pytest.raises(DadoInvalido, match="Telefone inválido"):
        cliente.salvar()
    cliente.telefone = "11 3333-4444"
    cliente.salvar()
    with banco.transacao() as cursor:
        cursor.execute("SELECT telefone FROM clientes")
        assert cursor.fetchone() == ("1133334444",)


def test_fornecedor_confere_contatos(banco: Database) -> None:
    with pytest.raises(ValueError, match="Telefone inválido"):
        Fornecedor(nome="TECIDOS", telefone="123").salvar()
    with pytest.raises(ValueError, match="E-mail inválido"):
        Fornecedor(nome="TECIDOS", email="vendas").salvar()
    fornecedor = Fornecedor(nome="TECIDOS", telefone="(11) 3333-4444")
    fornecedor.salvar()
    assert fornecedor.telefone == "1133334444"
    with banco.transacao() as cursor:
        cursor.execute("SELECT telefone FROM fornecedores")
        assert cursor.fetchone() == ("1133334444",)


@pytest.mark.usefixtures("banco")
def test_dialogo_foca_o_contato_invalido_e_formata_o_telefone(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    avisos: list[str] = []

    def aviso(*args: object) -> QMessageBox.StandardButton:
        avisos.append(str(args[2]))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", aviso)
    dialogo = ClienteDialog(cliente=Cliente(nome="MARIA", telefone="11999998888"))
    dialogo.show()
    assert dialogo.telefone_edit.text() == "(11) 99999-8888"

    dialogo.email_edit.setText("maria@email")
    dialogo.accept()
    assert avisos == ["E-mail inválido. Use o formato nome@dominio.com."]
    assert dialogo.focusWidget() is dialogo.email_edit

    dialogo.email_edit.setText("maria@email.com")
    dialogo.telefone_edit.setText("1133334444")
    dialogo.telefone_edit.editingFinished.emit()
    assert dialogo.telefone_edit.text() == "(11) 3333-4444"
    dialogo.accept()
    assert dialogo.result() == ClienteDialog.DialogCode.Accepted
    dialogo.close()
    dialogo.deleteLater()
    app.processEvents()
