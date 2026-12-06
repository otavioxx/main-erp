"""Navegação por teclado nos diálogos principais: o Tab não fica preso."""

from collections.abc import Callable

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QTableWidget, QTextEdit

from mainerp.ui.dialogs.cliente_selection_dialog import ClienteSelectionDialog
from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.fornecedor_dialog import FornecedorDialog
from mainerp.ui.dialogs.fornecedor_selection_dialog import FornecedorSelectionDialog
from mainerp.ui.dialogs.observacao_dialog import ObservacaoDialog
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.produto_selection_dialog import ProdutoSelectionDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.views.cliente_view import ClienteDialog

DIALOGOS: list[tuple[str, Callable[[], QDialog]]] = [
    ("venda", ProdutoVendaDialog),
    ("condicional", CondicionalDialog),
    ("pedido", PedidoDialog),
    ("selecionar_cliente", ClienteSelectionDialog),
    ("selecionar_fornecedor", FornecedorSelectionDialog),
    ("selecionar_produto", ProdutoSelectionDialog),
    ("cadastro_cliente", ClienteDialog),
    ("cadastro_fornecedor", FornecedorDialog),
    ("observacao", ObservacaoDialog),
]


@pytest.fixture
def app(app: QApplication) -> QApplication:
    aplicar_tema(app, "light")
    return app


@pytest.mark.parametrize(
    "fabrica", [fabrica for _, fabrica in DIALOGOS], ids=[n for n, _ in DIALOGOS]
)
def test_tab_sai_das_grades_e_dos_campos_de_texto(
    app: QApplication, fabrica: Callable[[], QDialog]
) -> None:
    dialogo = fabrica()
    tabelas = dialogo.findChildren(QTableWidget)
    textos = dialogo.findChildren(QTextEdit)
    assert tabelas or textos
    assert all(not tabela.tabKeyNavigation() for tabela in tabelas)
    assert all(texto.tabChangesFocus() for texto in textos)
    dialogo.deleteLater()


def test_tab_na_observacao_passa_ao_proximo_campo(app: QApplication) -> None:
    dialogo = ClienteDialog()
    dialogo.show()
    dialogo.activateWindow()
    app.processEvents()
    observacao = dialogo.observacao_edit
    observacao.setFocus()
    app.processEvents()

    QTest.keyClick(observacao, Qt.Key.Key_Tab)  # type: ignore[reportCallIssue]
    app.processEvents()

    assert not observacao.hasFocus()
    assert observacao.toPlainText() == ""
    dialogo.close()
    dialogo.deleteLater()
