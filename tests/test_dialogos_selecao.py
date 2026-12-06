"""Diálogos de seleção com os mesmos filtros das telas (sem inativos)."""

from types import ModuleType

import pytest
from auxiliares import texto_celula
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QWidget,
)

from mainerp.data.models.cliente import Cliente
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs import (
    cliente_selection_dialog,
    fornecedor_selection_dialog,
    produto_selection_dialog,
)
from mainerp.ui.listagem_modelo import NOME_BARRA_FILTROS, linha_selecionada
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.theme_tokens import DIMENSOES


@pytest.fixture
def app(app: QApplication) -> QApplication:
    aplicar_tema(app, "light")
    return app


@pytest.fixture
def avisos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    mensagens: list[str] = []

    def registrar(*args: object) -> QMessageBox.StandardButton:
        mensagens.append(str(args[2]))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", registrar)
    return mensagens


def _coluna(tabela: QTableWidget, coluna: int) -> list[str]:
    return [texto_celula(tabela, linha, coluna) for linha in range(tabela.rowCount())]


def _alturas(tabela: QTableWidget) -> set[int]:
    return {tabela.rowHeight(linha) for linha in range(tabela.rowCount())}


def _rotulos(dialogo: QWidget) -> set[str]:
    return {botao.text() for botao in dialogo.findChildren(QPushButton)}


def test_selecionar_cliente_tem_filtros_da_tela(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, avisos: list[str]
) -> None:
    clientes = [
        Cliente(id=7, nome="JOSÉ SILVA", cpf_cnpj="123.456.789-00"),
        Cliente(id=8, nome="MARIA", cpf_cnpj="987.654.321-00", telefone="1234"),
    ]
    monkeypatch.setattr(
        cliente_selection_dialog.Cliente,
        "buscar_todos",
        lambda apenas_ativos=True: clientes,
    )
    dialogo = cliente_selection_dialog.ClienteSelectionDialog()
    app.processEvents()
    tabela = dialogo.tabela
    assert dialogo.findChild(QFrame, NOME_BARRA_FILTROS) is not None
    assert {"Código (F3)", "CPF/CNPJ (F4)", "Limpar filtros"} <= _rotulos(dialogo)
    assert not any("inativos" in texto for texto in _rotulos(dialogo))
    assert not dialogo.btn_limpar.isEnabled()
    assert linha_selecionada(tabela) == 0

    dialogo.busca_edit.setText("jose")
    assert _coluna(tabela, 1) == ["JOSÉ SILVA"]
    assert dialogo.btn_limpar.isEnabled()
    dialogo.busca_edit.setText("1234")
    assert _coluna(tabela, 1) == []

    dialogo._buscar_por_codigo("8")
    assert _coluna(tabela, 1) == ["MARIA"]
    assert dialogo.btn_limpar.isEnabled()
    dialogo._buscar_por_documento("12345678900")
    assert _coluna(tabela, 1) == ["JOSÉ SILVA"]
    dialogo._buscar_por_codigo("99")
    assert avisos == ["Nenhum cliente encontrado com o código 99."]

    dialogo.btn_limpar.click()
    assert _coluna(tabela, 1) == ["JOSÉ SILVA", "MARIA"]
    assert not dialogo.btn_limpar.isEnabled()
    assert _alturas(tabela) == {DIMENSOES.altura_linha}

    app.processEvents()
    dialogo.accept_selection()
    assert dialogo.get_cliente_selecionado() is clientes[0]
    dialogo.deleteLater()


def test_selecionar_fornecedor_tem_filtros_da_tela(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, avisos: list[str]
) -> None:
    fornecedores = [
        Fornecedor(id=3, nome="ÁGUA LIMPA", cnpj="11.222.333/0001-44"),
        Fornecedor(id=4, nome="BETA", cnpj="55.666.777/0001-88", email="agua@x"),
    ]
    monkeypatch.setattr(
        fornecedor_selection_dialog.Fornecedor,
        "buscar_todos",
        lambda apenas_ativos=True: fornecedores,
    )
    dialogo = fornecedor_selection_dialog.FornecedorSelectionDialog()
    tabela = dialogo.tabela_fornecedores
    assert {"Código (F3)", "CNPJ (F4)", "Limpar filtros"} <= _rotulos(dialogo)

    dialogo.busca_edit.setText("agua")
    assert _coluna(tabela, 1) == ["ÁGUA LIMPA"]
    dialogo._buscar_por_documento("55666777")
    assert _coluna(tabela, 1) == ["BETA"]
    dialogo._buscar_por_codigo("x")
    assert avisos == ["Código inválido. Digite apenas números."]

    dialogo.btn_limpar.click()
    assert _coluna(tabela, 1) == ["ÁGUA LIMPA", "BETA"]
    assert not dialogo.btn_limpar.isEnabled()
    assert _alturas(tabela) == {DIMENSOES.altura_linha}
    dialogo.deleteLater()


def test_selecionar_produto_tem_filtros_da_tela(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, avisos: list[str]
) -> None:
    produtos = [
        Produto(id=1, nome="CAMISA AZUL", cor="VERDE", tamanho="M", ea="789000111"),
        Produto(id=2, nome="CALÇA", cor="AZUL", tamanho="GG", referencia="REF-10"),
        Produto(id=3, nome="CAMISA", cor="Azul", tamanho="P"),
    ]
    monkeypatch.setattr(
        produto_selection_dialog.Produto,
        "buscar_todos",
        lambda apenas_ativos=True: produtos,
    )
    dialogo = produto_selection_dialog.ProdutoSelectionDialog()
    tabela = dialogo.tabela_produtos

    def ids() -> list[int]:
        return sorted(int(texto) for texto in _coluna(tabela, 0))

    assert {"Código (F3)", "EAN (F4)", "Referência (F5)", "Limpar filtros"} <= _rotulos(
        dialogo
    )
    cores = [dialogo.combo_cor.itemText(i) for i in range(dialogo.combo_cor.count())]
    assert cores == ["Todas", "AZUL", "VERDE"]
    tamanhos = [
        dialogo.combo_tamanho.itemText(i) for i in range(dialogo.combo_tamanho.count())
    ]
    assert tamanhos == ["Todos", "P", "M", "GG"]

    dialogo.busca_edit.setText("azul")
    assert ids() == [1]
    dialogo.busca_edit.clear()
    dialogo.combo_cor.setCurrentText("AZUL")
    assert ids() == [2, 3]
    dialogo.combo_tamanho.setCurrentText("P")
    assert ids() == [3]

    dialogo._buscar_por_ean("789.000")
    assert ids() == [1]
    assert dialogo.combo_cor.currentText() == "Todas"
    assert dialogo.btn_limpar.isEnabled()
    dialogo._buscar_por_referencia("ref-1")
    assert ids() == [2]
    dialogo._buscar_por_id("abc")
    assert avisos == ["ID inválido. Digite apenas números."]

    dialogo.btn_limpar.click()
    assert ids() == [1, 2, 3]
    assert not dialogo.btn_limpar.isEnabled()
    assert _alturas(tabela) == {DIMENSOES.altura_linha}
    dialogo.deleteLater()


@pytest.mark.parametrize(
    ("modulo", "classe", "modelo", "cadastrar"),
    [
        (
            cliente_selection_dialog,
            "ClienteSelectionDialog",
            "Cliente",
            "cadastrar_novo_cliente",
        ),
        (
            fornecedor_selection_dialog,
            "FornecedorSelectionDialog",
            "Fornecedor",
            "_cadastrar_novo_fornecedor",
        ),
        (
            produto_selection_dialog,
            "ProdutoSelectionDialog",
            "Produto",
            "_cadastrar_novo_produto",
        ),
    ],
    ids=["cliente", "fornecedor", "produto"],
)
def test_ctrl_n_e_f1_cadastram_e_outras_teclas_seguem_para_o_dialogo(
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    modulo: ModuleType,
    classe: str,
    modelo: str,
    cadastrar: str,
) -> None:
    tipo = getattr(modulo, classe)
    chamadas: list[str] = []
    monkeypatch.setattr(
        getattr(modulo, modelo), "buscar_todos", lambda apenas_ativos=True: []
    )
    monkeypatch.setattr(tipo, cadastrar, lambda self: chamadas.append("cadastrar"))
    monkeypatch.setattr(tipo, "reject", lambda self: chamadas.append("fechar"))
    dialogo = tipo()

    def tecla(
        codigo: Qt.Key,
        modificador: Qt.KeyboardModifier = Qt.KeyboardModifier.NoModifier,
    ) -> QKeyEvent:
        return QKeyEvent(QEvent.Type.KeyPress, codigo, modificador)

    dialogo.keyPressEvent(tecla(Qt.Key.Key_N, Qt.KeyboardModifier.ControlModifier))
    assert chamadas == ["cadastrar"]
    dialogo.keyPressEvent(tecla(Qt.Key.Key_F1))
    assert chamadas == ["cadastrar", "cadastrar"]
    dialogo.keyPressEvent(tecla(Qt.Key.Key_Escape))
    assert chamadas == ["cadastrar", "cadastrar", "fechar"]
    assert any("Ctrl+N" in rotulo.text() for rotulo in dialogo.findChildren(QLabel))
    dialogo.deleteLater()


def test_setas_na_busca_movem_a_selecao_da_tabela(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O diálogo abre na busca; ↑/↓ movem a linha e o cursor segue na busca."""
    clientes = [Cliente(id=i, nome=f"CLIENTE {i:02}") for i in range(1, 31)]
    monkeypatch.setattr(
        cliente_selection_dialog.Cliente,
        "buscar_todos",
        lambda apenas_ativos=True: clientes,
    )
    dialogo = cliente_selection_dialog.ClienteSelectionDialog()
    dialogo.show()
    dialogo.activateWindow()
    dialogo.busca_edit.setFocus()
    app.processEvents()
    tabela = dialogo.tabela
    busca = dialogo.busca_edit
    assert linha_selecionada(tabela) == 0

    for tecla in (Qt.Key.Key_Down, Qt.Key.Key_Down, Qt.Key.Key_Up):
        QTest.keyClick(busca, tecla)  # type: ignore[reportCallIssue]
    assert linha_selecionada(tabela) == 1
    QTest.keyClick(busca, Qt.Key.Key_PageDown)  # type: ignore[reportCallIssue]
    assert (linha_selecionada(tabela) or 0) > 2

    # Letras e ←/→ continuam no texto da busca.
    QTest.keyClicks(busca, "cli")  # type: ignore[reportCallIssue]
    QTest.keyClick(busca, Qt.Key.Key_Left)  # type: ignore[reportCallIssue]
    assert busca.text().lower() == "cli"
    assert busca.cursorPosition() == 2
    assert app.focusWidget() is busca
    dialogo.close()
    dialogo.deleteLater()
