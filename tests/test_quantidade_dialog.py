import pytest
from PyQt6.QtWidgets import QApplication, QDialog, QInputDialog, QLineEdit, QSpinBox

from mainerp.ui.dialogs.quantidade_dialog import (
    nome_com_variacao,
    solicitar_quantidade,
)
from mainerp.ui.theme_tokens import DIMENSOES


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize(
    ("cor", "tamanho", "esperado"),
    [
        ("AZUL", "M", "CAMISA AZUL M"),
        (None, "M", "CAMISA M"),
        ("", None, "CAMISA"),
    ],
)
def test_nome_com_variacao(cor, tamanho, esperado):
    assert nome_com_variacao("CAMISA", cor, tamanho) == esperado


def test_solicitar_quantidade_configura_limites_e_retorna_valor(app, monkeypatch):
    configurados = []

    def aceitar(dialogo):
        campo = dialogo.findChild(QSpinBox)
        assert campo is not None
        editor = campo.findChild(QLineEdit)
        assert editor is not None
        configurados.append(
            (
                dialogo.windowTitle(),
                dialogo.labelText(),
                campo.minimum(),
                campo.maximum(),
                campo.value(),
                editor.textMargins().left(),
                dialogo.size().width(),
                dialogo.size().height(),
            )
        )
        dialogo.setIntValue(3)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QInputDialog, "exec", aceitar)

    assert solicitar_quantidade(None, "CAMISA AZUL M", 5, minimo=0, valor=9) == 3
    assert configurados == [
        ("Quantidade", "CAMISA AZUL M", 0, 5, 5, DIMENSOES.espacamento, 400, 150)
    ]


def test_solicitar_quantidade_cancelado_retorna_none(app, monkeypatch):
    monkeypatch.setattr(QInputDialog, "exec", lambda _d: QDialog.DialogCode.Rejected)

    assert solicitar_quantidade(None, "CAMISA", 5) is None
