"""Campos de texto que selecionam tudo ao entrar e campo de data com barras."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLineEdit, QVBoxLayout, QWidget

from mainerp.domain.utils.helpers import SelectAllLineEdit, UpperCaseSelectAllLineEdit
from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog
from mainerp.ui.dialogs.relatorio_condicional_dialog import RelatorioCondicionalDialog
from mainerp.ui.dialogs.relatorio_venda_dialog import RelatorioVendaDialog
from mainerp.ui.formulario import (
    DICA_DATA_INVALIDA,
    CampoData,
    formatar_data_digitada,
)


@pytest.fixture
def app() -> Iterator[QApplication]:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    yield app


def _mostrar_em_janela(campo: QLineEdit) -> QWidget:
    """Põe o campo, depois de outro campo, em uma janela ativa."""
    janela = QWidget()
    layout = QVBoxLayout(janela)
    layout.addWidget(QLineEdit())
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
    return janela


@pytest.fixture
def campo(app: QApplication) -> Iterator[CampoData]:
    campo = CampoData()
    janela = _mostrar_em_janela(campo)
    yield campo
    janela.close()


@pytest.mark.parametrize("classe", [SelectAllLineEdit, UpperCaseSelectAllLineEdit])
def test_campos_de_texto_selecionam_tudo_ao_clicar(
    app: QApplication, classe: type[SelectAllLineEdit]
) -> None:
    campo = classe()
    campo.setText("VESTIDO LONGO")
    janela = _mostrar_em_janela(campo)

    QTest.mouseClick(campo, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    assert campo.selectedText() == "VESTIDO LONGO"

    QTest.mouseClick(campo, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    assert campo.selectedText() == ""  # o segundo clique posiciona o cursor
    janela.close()


@pytest.mark.parametrize(
    ("digitado", "esperado"),
    [
        ("", ""),
        ("1", "1"),
        ("12", "12"),
        ("121", "12/1"),
        ("1211", "12/11"),
        ("12112026", "12/11/2026"),
        ("121120261", "12/11/2026"),
        ("12/11/2026", "12/11/2026"),
        ("12-11-2026", "12/11/2026"),
        ("12.11.2026", "12/11/2026"),
        ("12a11b2026", "12/11/2026"),
        ("12/", "12/"),
        ("12/11/", "12/11/"),
        ("1/", "01/"),
        ("01/5/", "01/05/"),
        ("2026-11-12", "12/11/2026"),
    ],
)
def test_formatar_data_digitada(digitado: str, esperado: str) -> None:
    assert formatar_data_digitada(digitado) == esperado


def test_digitar_somente_numeros_insere_as_barras(campo: CampoData) -> None:
    campo.setFocus()
    QTest.keyClicks(campo, "12112026")  # type: ignore[reportCallIssue]

    assert campo.text() == "12/11/2026"
    assert campo.cursorPosition() == len("12/11/2026")


def test_digitar_com_barras_e_dia_de_um_digito(campo: CampoData) -> None:
    campo.setFocus()
    QTest.keyClicks(campo, "1/5/2026")  # type: ignore[reportCallIssue]

    assert campo.text() == "01/05/2026"


def test_apagar_do_fim_remove_digitos_e_barras(campo: CampoData) -> None:
    campo.setText("12/11/2026")
    campo.setFocus()
    campo.end(False)
    for _ in range(5):
        QTest.keyClick(campo, Qt.Key.Key_Backspace)  # type: ignore[reportCallIssue]

    assert campo.text() == "12/11"


def test_corrigir_digito_no_meio_mantem_o_cursor(campo: CampoData) -> None:
    campo.setText("12/11/2026")
    campo.setFocus()
    campo.setCursorPosition(len("12/11"))
    QTest.keyClick(campo, Qt.Key.Key_Backspace)  # type: ignore[reportCallIssue]
    QTest.keyClicks(campo, "0")  # type: ignore[reportCallIssue]

    assert campo.text() == "12/10/2026"
    assert campo.cursorPosition() == len("12/10")


def test_campo_cheio_nao_aceita_mais_digitos(campo: CampoData) -> None:
    campo.setText("12/11/2026")
    campo.setFocus()
    campo.end(False)
    QTest.keyClicks(campo, "5")  # type: ignore[reportCallIssue]

    assert campo.text() == "12/11/2026"


def test_ano_com_dois_digitos_e_completado_ao_sair(campo: CampoData) -> None:
    campo.setFocus()
    QTest.keyClicks(campo, "121126")  # type: ignore[reportCallIssue]
    campo.editingFinished.emit()

    assert campo.text() == "12/11/2026"


def test_entrar_pelo_teclado_seleciona_tudo(campo: CampoData) -> None:
    campo.setText("12/11/2026")
    campo.setFocus(Qt.FocusReason.TabFocusReason)

    assert campo.selectedText() == "12/11/2026"


def test_clicar_no_campo_seleciona_tudo(campo: CampoData) -> None:
    campo.setText("12/11/2026")
    QTest.mouseClick(campo, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]

    assert campo.hasFocus()
    assert campo.selectedText() == "12/11/2026"


def test_digitar_apos_clicar_substitui_a_data(campo: CampoData) -> None:
    campo.setText("01/01/2025")
    QTest.mouseClick(campo, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    QTest.keyClicks(campo, "12112026")  # type: ignore[reportCallIssue]

    assert campo.text() == "12/11/2026"


def test_segundo_clique_posiciona_o_cursor(campo: CampoData) -> None:
    campo.setText("12/11/2026")
    QTest.mouseClick(campo, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    QTest.mouseClick(campo, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]

    assert campo.selectedText() == ""


def test_texto_definido_pelo_programa_nao_e_alterado(campo: CampoData) -> None:
    campo.setText("2026-11-12")

    assert campo.text() == "2026-11-12"


def _invalido(campo: QLineEdit) -> bool:
    return campo.property("class") == "error"


@pytest.mark.parametrize(
    ("texto", "invalido"),
    [
        ("", False),
        ("12/11/2026", False),
        ("29/02/2028", False),
        ("12/11", True),
        ("31/02/2026", True),
        ("29/02/2027", True),
        ("00/11/2026", True),
        ("12/13/2026", True),
    ],
)
def test_data_invalida_deixa_o_campo_vermelho(
    campo: CampoData, texto: str, invalido: bool
) -> None:
    campo.setText(texto)

    assert _invalido(campo) is invalido
    assert (campo.toolTip() == DICA_DATA_INVALIDA) is invalido


def test_corrigir_a_data_remove_o_destaque(campo: CampoData) -> None:
    campo.setFocus()
    QTest.keyClicks(campo, "31022026")  # type: ignore[reportCallIssue]
    assert _invalido(campo)

    campo.selectAll()
    QTest.keyClicks(campo, "28022026")  # type: ignore[reportCallIssue]
    assert not _invalido(campo)


def test_texto_inicial_invalido_ja_aparece_vermelho(app: QApplication) -> None:
    assert _invalido(CampoData("99/99/9999"))
    assert not _invalido(CampoData("01/01/2026"))


def test_dialogos_sem_validacao_propria_marcam_data_invalida(
    app: QApplication,
) -> None:
    # Os diálogos ficam em variáveis para não serem destruídos durante o teste.
    venda = RelatorioVendaDialog()
    condicional = RelatorioCondicionalDialog()
    pagamento = PagamentoDialog(100.0, None)
    campos = [
        ("relatório de vendas, início", venda.data_inicio),
        ("relatório de vendas, fim", venda.data_fim),
        ("relatório de condicionais, início", condicional.data_inicio),
        ("relatório de condicionais, fim", condicional.data_fim),
        ("primeiro vencimento", pagamento.data_vencimento),
    ]
    for nome, campo in campos:
        campo.setText("31/02/2026")
        assert _invalido(campo), nome
        campo.setText("28/02/2026")
        assert not _invalido(campo), nome


def test_todo_campo_de_data_usa_campo_data() -> None:
    """Campos novos com "DD/MM/AAAA" devem usar CampoData, que já valida."""
    raiz = Path(__file__).resolve().parent.parent / "mainerp"
    fora_do_padrao = [
        str(arquivo.relative_to(raiz))
        for arquivo in raiz.rglob("*.py")
        if arquivo.name != "formulario.py"
        and 'setPlaceholderText("DD/MM/AAAA")' in arquivo.read_text(encoding="utf-8")
    ]

    assert fora_do_padrao == []
