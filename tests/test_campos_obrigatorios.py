"""Nome obrigatório e campos de cliente exigidos por Configurações."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox

from mainerp.core.config import Config
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import cliente as cliente_model
from mainerp.data.models.cliente import Cliente, DadoInvalido
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.ui.views.cliente_view import ClienteDialog


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "obrigatorios.db"))
    monkeypatch.setattr(cliente_model, "obter_database", lambda: database)
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    yield database
    database.close_connection()


def _exigir(monkeypatch: pytest.MonkeyPatch, *campos: str) -> None:
    monkeypatch.setattr(Cliente, "campos_obrigatorios", staticmethod(lambda: campos))


# ---------- Configuração ----------


@pytest.mark.parametrize(
    "salvo", [None, "cpf_cnpj", ["cpf_cnpj", "nome"], [1], {"email": True}]
)
def test_nenhum_campo_exigido_por_padrao_ou_com_valor_invalido(
    tmp_path: Path, salvo: object
) -> None:
    arquivo = tmp_path / "config.json"
    if salvo is not None:
        arquivo.write_text(
            json.dumps({"customers": {"required_fields": salvo}}), encoding="utf-8"
        )
    assert Config(str(arquivo)).obter_campos_obrigatorios_cliente() == frozenset()


def test_salvar_campos_obrigatorios(tmp_path: Path) -> None:
    arquivo = tmp_path / "config.json"
    config = Config(str(arquivo))
    assert config.salvar_campos_obrigatorios_cliente(["telefone", "cpf_cnpj"])
    with pytest.raises(ValueError, match="Campos obrigatórios inválidos"):
        config.salvar_campos_obrigatorios_cliente(["nome"])

    salvo = json.loads(arquivo.read_text(encoding="utf-8"))
    assert salvo["customers"] == {"required_fields": ["cpf_cnpj", "telefone"]}
    assert Config(str(arquivo)).obter_campos_obrigatorios_cliente() == {
        "cpf_cnpj",
        "telefone",
    }


# ---------- Modelo ----------


@pytest.mark.usefixtures("banco")
def test_nome_sempre_obrigatorio_e_demais_opcionais(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _exigir(monkeypatch)
    with pytest.raises(DadoInvalido, match="O nome do cliente é obrigatório.") as erro:
        Cliente(nome="  ").salvar()
    assert erro.value.campo == "nome"
    Cliente(nome="MARIA").salvar()

    with pytest.raises(ValueError, match="O nome do fornecedor é obrigatório."):
        Fornecedor(nome=" ").salvar()


@pytest.mark.usefixtures("banco")
@pytest.mark.parametrize(
    ("campo", "nome"),
    [("cpf_cnpj", "CPF/CNPJ"), ("email", "e-mail"), ("telefone", "telefone")],
)
def test_campo_marcado_e_exigido(
    monkeypatch: pytest.MonkeyPatch, campo: str, nome: str
) -> None:
    _exigir(monkeypatch, campo)
    with pytest.raises(DadoInvalido, match=f"Informe o {nome} do cliente") as erro:
        Cliente(nome="MARIA").salvar()
    assert erro.value.campo == campo

    valores = {
        "cpf_cnpj": "529.982.247-25",
        "email": "maria@email.com",
        "telefone": "11999998888",
    }
    cliente = Cliente(nome="MARIA")
    setattr(cliente, campo, valores[campo])
    cliente.salvar()


def test_cadastro_antigo_sem_o_campo_so_completa_ao_editar(
    banco: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    Cliente(nome="ANTIGO").salvar()
    _exigir(monkeypatch, "telefone")
    cliente = Cliente.buscar_todos()[0]

    cliente.inativar()
    cliente.reativar()
    cliente.observacao = "NOVA"
    with pytest.raises(DadoInvalido, match="Informe o telefone"):
        cliente.salvar()
    cliente.telefone = "11999998888"
    cliente.salvar()
    with banco.transacao() as cursor:
        cursor.execute("SELECT telefone, observacao FROM clientes")
        assert cursor.fetchone() == ("11999998888", "NOVA")


# ---------- Tela ----------


@pytest.mark.usefixtures("banco")
def test_dialogo_marca_os_obrigatorios_e_foca_o_campo(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    avisos: list[str] = []

    def aviso(*args: object) -> QMessageBox.StandardButton:
        avisos.append(str(args[2]))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", aviso)
    _exigir(monkeypatch, "email")
    dialogo = ClienteDialog()
    dialogo.show()
    rotulos = [rotulo.text() for rotulo in dialogo.findChildren(QLabel)]
    assert "Email (obrigatório):" in rotulos
    assert "CPF/CNPJ:" in rotulos and "Telefone:" in rotulos

    dialogo.accept()
    assert avisos[-1] == "O nome do cliente é obrigatório."
    assert dialogo.focusWidget() is dialogo.nome_edit

    dialogo.nome_edit.setText("MARIA")
    dialogo.accept()
    assert "Informe o e-mail do cliente" in avisos[-1]
    assert dialogo.focusWidget() is dialogo.email_edit
    assert dialogo.result() != ClienteDialog.DialogCode.Accepted

    dialogo.email_edit.setText("maria@email.com")
    dialogo.accept()
    assert dialogo.result() == ClienteDialog.DialogCode.Accepted
    dialogo.close()
    dialogo.deleteLater()
    app.processEvents()
