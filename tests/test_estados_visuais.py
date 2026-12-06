"""Estados visíveis desenhados pelo tema: foco, desativado e seleção."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QStyle,
    QStyleOptionButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QWidget,
)

from mainerp.ui.styles import aplicar_tema
from mainerp.ui.theme_tokens import CLARO, ESCURO, CoresTema

TEMAS = [("light", CLARO), ("dark", ESCURO)]


def _cor(widget: QWidget, x: int, y: int) -> str:
    imagem = widget.grab().toImage()
    return QColor(imagem.pixel(x, y)).name().upper()


def _mostrar(app: QApplication, widget: QWidget) -> None:
    widget.show()
    widget.activateWindow()
    app.processEvents()


@pytest.mark.parametrize("tema,cores", TEMAS)
@pytest.mark.parametrize(
    "classe,token",
    [("secondary", "focus"), ("danger", "focus"), ("primary", "text_primary")],
)
def test_botao_com_foco_mostra_anel_sem_mudar_de_tamanho(
    app: QApplication, tema: str, cores: CoresTema, classe: str, token: str
) -> None:
    aplicar_tema(app, tema)
    janela = QWidget()
    outro = QLineEdit(janela)
    botao = QPushButton("Salvar", janela)
    botao.setProperty("class", classe)
    botao.move(0, 40)
    _mostrar(app, janela)
    outro.setFocus()
    app.processEvents()
    tamanho = botao.sizeHint()
    borda_sem_foco = _cor(botao, 1, botao.height() // 2)

    botao.setFocus(Qt.FocusReason.TabFocusReason)
    app.processEvents()

    assert botao.hasFocus()
    assert botao.sizeHint() == tamanho
    # O anel tem 2 px: o segundo pixel da borda já é a cor do foco.
    assert _cor(botao, 1, botao.height() // 2) == getattr(cores, token)
    assert borda_sem_foco != getattr(cores, token)
    janela.close()


@pytest.mark.parametrize("tema,cores", TEMAS)
def test_caixa_com_foco_mantem_o_tamanho_do_indicador(
    app: QApplication, tema: str, cores: CoresTema
) -> None:
    aplicar_tema(app, tema)
    janela = QWidget()
    outro = QLineEdit(janela)
    caixa = QCheckBox("Caixa", janela)
    caixa.move(0, 40)
    _mostrar(app, janela)
    outro.setFocus()
    app.processEvents()
    tamanho = caixa.sizeHint()

    caixa.setFocus(Qt.FocusReason.TabFocusReason)
    app.processEvents()

    assert caixa.hasFocus()
    assert caixa.sizeHint() == tamanho
    janela.close()


@pytest.mark.parametrize("tema,cores", TEMAS)
@pytest.mark.parametrize("tipo", [QLineEdit, QComboBox])
def test_campo_desativado_muda_borda_e_fundo(
    app: QApplication, tema: str, cores: CoresTema, tipo: type[QWidget]
) -> None:
    # O fundo comum do campo (surface_alt) e o desativado têm a mesma cor nos
    # dois temas: o que distingue o desativado é a borda e o texto.
    aplicar_tema(app, tema)
    janela = QWidget()
    botao = QPushButton("Foco", janela)
    campo = tipo(janela)
    campo.resize(160, 30)
    campo.move(0, 40)
    _mostrar(app, janela)
    botao.setFocus()
    app.processEvents()
    assert _cor(campo, 0, campo.height() // 2) == cores.border_input

    campo.setEnabled(False)
    app.processEvents()

    assert _cor(campo, 0, campo.height() // 2) == cores.border
    assert _cor(campo, 8, campo.height() // 2) == cores.surface_disabled
    janela.close()


@pytest.mark.parametrize("tema,cores", TEMAS)
def test_aba_ativa_em_ficha_se_liga_ao_conteudo(
    app: QApplication, tema: str, cores: CoresTema
) -> None:
    aplicar_tema(app, tema)
    abas = QTabWidget()
    abas.addTab(QWidget(), "Parcelas")
    abas.addTab(QWidget(), "Vales")
    abas.resize(300, 200)
    _mostrar(app, abas)
    barra = abas.tabBar()
    assert barra is not None
    ativa = barra.tabRect(0)
    inativa = barra.tabRect(1)
    imagem = abas.grab().toImage()

    def cor(x: int, y: int) -> str:
        return QColor(imagem.pixel(x, y)).name().upper()

    meio = ativa.center().x()
    # A ativa tem o topo azul e o fundo do conteúdo, sem linha entre as duas.
    assert cor(meio, ativa.top()) == cores.focus
    assert cor(meio, ativa.bottom()) == cores.surface
    assert cor(meio, ativa.bottom() + 1) == cores.surface
    assert cor(meio, ativa.bottom() + 20) == cores.surface
    # A inativa fica atrás, com fundo próprio e a borda do quadro embaixo.
    assert cor(inativa.left() + 4, inativa.center().y()) == cores.surface_alt
    assert cor(inativa.center().x(), inativa.bottom()) == cores.border
    abas.close()


@pytest.mark.parametrize("tema,cores", TEMAS)
def test_linha_selecionada_tem_borda_de_foco(
    app: QApplication, tema: str, cores: CoresTema
) -> None:
    aplicar_tema(app, tema)
    tabela = QTableWidget(3, 2)
    for linha in range(3):
        for coluna in range(2):
            tabela.setItem(linha, coluna, QTableWidgetItem(f"{linha}-{coluna}"))
    tabela.resize(300, 150)
    _mostrar(app, tabela)
    tabela.selectRow(1)
    app.processEvents()
    viewport = tabela.viewport()
    assert viewport is not None
    topo = tabela.rowViewportPosition(1)
    altura = tabela.rowHeight(1)
    imagem = viewport.grab().toImage()

    def cor(y: int) -> str:
        return QColor(imagem.pixel(30, y)).name().upper()

    assert cor(topo) == cores.focus
    assert cor(topo + altura // 2) == cores.selection_bg
    tabela.close()


@pytest.mark.parametrize("tema,cores", TEMAS)
def test_opcao_marcada_com_foco_nao_tem_anel_branco(
    app: QApplication, tema: str, cores: CoresTema
) -> None:
    """Anel da opção marcada: azul de foco no escuro; texto principal no claro."""
    aplicar_tema(app, tema)
    janela = QWidget()
    opcao = QRadioButton("Dinheiro", janela)
    opcao.setChecked(True)
    _mostrar(app, janela)
    opcao.setFocus(Qt.FocusReason.TabFocusReason)
    app.processEvents()
    assert opcao.hasFocus()
    estilo = opcao.style()
    assert estilo is not None
    opcao_estilo = QStyleOptionButton()
    opcao.initStyleOption(opcao_estilo)
    indicador = estilo.subElementRect(
        QStyle.SubElement.SE_RadioButtonIndicator, opcao_estilo, opcao
    )
    # Pixel da borda na ponta esquerda, na altura do centro do círculo.
    anel = _cor(opcao, indicador.left() + 1, indicador.center().y())
    esperado = cores.focus if cores.focus != cores.accent else cores.text_primary
    assert anel == esperado.upper()
    assert anel != "#FFFFFF"
