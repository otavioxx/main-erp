"""Campos numéricos preenchidos só pela digitação, sem girar o valor."""

from collections.abc import Callable, Iterator

import pytest
from PyQt6.QtCore import QObject, QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QDoubleSpinBox,
    QInputDialog,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from mainerp.domain.utils.helpers import (
    SelectAllDoubleSpinBox,
    SelectAllSpinBox,
    configurar_digitacao_numerica,
)
from mainerp.ui.dialogs.quantidade_dialog import digitar_valor_no_dialogo


@pytest.fixture
def app() -> Iterator[QApplication]:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    yield app


@pytest.fixture
def janela(app: QApplication) -> Iterator[QWidget]:
    janela = QWidget()
    QVBoxLayout(janela).addWidget(QLineEdit())
    yield janela
    janela.close()


def _mostrar(janela: QWidget, campo: QAbstractSpinBox) -> QLineEdit:
    layout = janela.layout()
    assert layout is not None
    layout.addWidget(campo)
    janela.show()
    # O foco só chega a janelas ativas. Outra janela de teste ainda aberta
    # pode tomar a ativação; por isso a janela é reativada algumas vezes.
    ativa = False
    for _ in range(5):
        janela.raise_()
        janela.activateWindow()
        ativa = QTest.qWaitForWindowActive(janela, 1000)  # type: ignore[reportCallIssue]
        if ativa:
            break
    assert ativa
    editor = campo.findChild(QLineEdit)
    assert editor is not None
    return editor


def _girar_roda(campo: QWidget) -> None:
    evento = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(campo, evento)


def _campo_inteiro() -> QAbstractSpinBox:
    campo = SelectAllSpinBox()
    campo.setRange(0, 1000)
    campo.setValue(42)
    return campo


def _campo_decimal() -> QAbstractSpinBox:
    campo = SelectAllDoubleSpinBox()
    campo.setRange(0, 1000)
    campo.setValue(42)
    return campo


def _campo_configurado() -> QAbstractSpinBox:
    campo = QSpinBox()
    campo.setRange(0, 1000)
    campo.setValue(42)
    configurar_digitacao_numerica(campo)
    return campo


Fabrica = Callable[[], QAbstractSpinBox]
FABRICAS: list[Fabrica] = [_campo_inteiro, _campo_decimal, _campo_configurado]


@pytest.mark.parametrize("fabrica", FABRICAS)
def test_setas_roda_e_paginas_nao_alteram_o_valor(
    janela: QWidget, fabrica: Fabrica
) -> None:
    campo = fabrica()
    _mostrar(janela, campo)
    texto = campo.text()
    campo.setFocus()

    for tecla in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp):
        QTest.keyClick(campo, tecla)  # type: ignore[reportCallIssue]
    _girar_roda(campo)
    campo.stepBy(5)  # o mesmo caminho do menu de contexto "Step up"

    assert campo.text() == texto


@pytest.mark.parametrize("fabrica", FABRICAS)
def test_clique_seleciona_tudo_e_digitar_substitui(
    janela: QWidget, fabrica: Fabrica
) -> None:
    campo = fabrica()
    editor = _mostrar(janela, campo)

    QTest.mouseClick(editor, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    assert editor.selectedText() == campo.text()

    QTest.keyClicks(campo, "77")  # type: ignore[reportCallIssue]
    assert campo.text().startswith("77")


@pytest.mark.parametrize("fabrica", FABRICAS)
def test_segundo_clique_posiciona_o_cursor(janela: QWidget, fabrica: Fabrica) -> None:
    campo = fabrica()
    editor = _mostrar(janela, campo)

    QTest.mouseClick(editor, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    QTest.mouseClick(editor, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]

    assert editor.selectedText() == ""


@pytest.mark.parametrize("fabrica", FABRICAS)
def test_entrar_com_tab_seleciona_tudo(janela: QWidget, fabrica: Fabrica) -> None:
    campo = fabrica()
    editor = _mostrar(janela, campo)
    campo.setFocus(Qt.FocusReason.TabFocusReason)

    assert editor.selectedText() == campo.text()


def test_dialogo_de_valor_nao_gira_mesmo_com_passo_definido(app: QApplication) -> None:
    dialogo = QInputDialog()
    dialogo.setDoubleRange(0, 1000)
    dialogo.setDoubleValue(42)
    dialogo.setDoubleStep(1.0)
    digitar_valor_no_dialogo(dialogo)
    campo = dialogo.findChild(QDoubleSpinBox)
    assert campo is not None

    campo.stepBy(3)
    _girar_roda(campo)

    assert dialogo.doubleValue() == 42


def test_configurar_duas_vezes_nao_duplica_o_filtro(app: QApplication) -> None:
    campo = QSpinBox()
    configurar_digitacao_numerica(campo)
    configurar_digitacao_numerica(campo)

    filtros = [
        filho
        for filho in campo.findChildren(QObject)
        if type(filho).__name__ == "_DigitacaoNumerica"
    ]
    assert len(filtros) == 1
    assert campo.singleStep() == 0
