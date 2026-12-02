"""Elementos comuns das listagens de gestão."""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import TypeVar

from PyQt6.QtCore import QObject, QSize, Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from mainerp.ui.dialogs.busca_especifica_dialog import BuscaEspecificaDialog
from mainerp.ui.icones import icone
from mainerp.ui.styles import cores_ativas

ATALHO_DESTRUTIVO = "Delete"
NOME_BARRA_FILTROS = "barra_filtros"
NOME_BARRA_ACOES = "barra_acoes"
T = TypeVar("T")


class TotalRegistros(QLabel):
    def __init__(self, tabela: QTableWidget, parent: QWidget):
        super().__init__(parent)
        self.tabela = tabela
        self.setObjectName("total_registros")
        self.setProperty("class", "muted")
        modelo = tabela.model()
        if modelo is None:
            raise RuntimeError("Tabela sem modelo de dados.")
        # Conta pelo modelo: ao destruir a grade, o modelo ainda avisa a limpeza
        # quando a tabela já não pode ser consultada.
        self._modelo = modelo
        modelo.rowsInserted.connect(self.atualizar)
        modelo.rowsRemoved.connect(self.atualizar)
        modelo.modelReset.connect(self.atualizar)
        app = QApplication.instance()
        if app is None:
            raise RuntimeError("Aplicação Qt não inicializada.")
        app.aboutToQuit.connect(self.desconectar)
        self.atualizar()

    @pyqtSlot()
    def atualizar(self) -> None:
        self.setText(f"Registros exibidos: {self._modelo.rowCount()}")

    @pyqtSlot()
    def desconectar(self) -> None:
        self._modelo.rowsInserted.disconnect(self.atualizar)
        self._modelo.rowsRemoved.disconnect(self.atualizar)
        self._modelo.modelReset.disconnect(self.atualizar)


def _atualizar_icone_botao(widget: QPushButton, nome: str) -> None:
    cores = cores_ativas()
    cor = {
        "success": cores.button_semantic_text,
        "danger": cores.danger_text,
        "primary": cores.button_semantic_text,
        "warning": cores.warning_text,
    }.get(widget.property("class"), cores.text_primary)
    widget.setIcon(icone(nome, cor))


def atualizar_icones_listagens() -> None:
    cores = cores_ativas()
    for widget in QApplication.allWidgets():
        if isinstance(widget, QLineEdit):
            pesquisa = widget.findChild(QAction, "icone_pesquisa_listagem")
            if pesquisa is not None:
                pesquisa.setIcon(icone("search", cores.text_primary))
        nome = widget.property("icone_listagem")
        if not isinstance(widget, QPushButton) or not isinstance(nome, str):
            continue
        _atualizar_icone_botao(widget, nome)


@dataclass(frozen=True)
class Acao:
    """Botão da barra Ações com ícone Lucide, atalho e dica opcionais."""

    botao: QPushButton
    icone: str
    atalho: str | None = None
    dica: str | None = None


def criar_barra(nome: str) -> QFrame:
    """Barra da listagem (filtros ou ações): painel simples, sem título."""
    barra = QFrame()
    barra.setObjectName(nome)
    barra.setProperty("class", "barra-listagem")
    return barra


class EstadoFiltros(QObject):
    """Habilita "Limpar filtros" só quando algum filtro difere do padrão.

    O padrão é o valor dos campos no momento do registro (a abertura da tela).
    ``extra`` informa filtros que não são campos, como uma busca específica.
    """

    def __init__(
        self,
        botao: QPushButton,
        campos: Sequence[QWidget],
        extra: Callable[[], bool] | None = None,
    ):
        super().__init__(botao)
        self._botao = botao
        self._campos = list(campos)
        self._extra = extra or (lambda: False)
        for campo in self._campos:
            if isinstance(campo, QLineEdit):
                campo.textChanged.connect(self.atualizar)
            elif isinstance(campo, QComboBox):
                campo.currentTextChanged.connect(self.atualizar)
            elif isinstance(campo, QAbstractButton):
                campo.toggled.connect(self.atualizar)
            else:
                raise TypeError(f"Campo de filtro não suportado: {campo!r}")
        self.registrar_padrao()

    @staticmethod
    def _valor(campo: QWidget) -> object:
        if isinstance(campo, QLineEdit):
            return campo.text().strip()
        if isinstance(campo, QComboBox):
            return campo.currentText()
        if isinstance(campo, QAbstractButton):
            return campo.isChecked()
        raise TypeError(f"Campo de filtro não suportado: {campo!r}")

    def registrar_padrao(self) -> None:
        self._padrao = [self._valor(campo) for campo in self._campos]
        self.atualizar()

    def alterado(self) -> bool:
        atuais = [self._valor(campo) for campo in self._campos]
        return atuais != self._padrao or self._extra()

    @pyqtSlot()
    def atualizar(self) -> None:
        self._botao.setEnabled(self.alterado())


def atualizar_limpar_filtros(view: QWidget) -> None:
    """Recalcula "Limpar filtros" da tela, se o estado dos filtros já existir.

    Usado quando a lista volta ao filtro normal sem que um campo mude (por
    exemplo, depois de uma busca específica).
    """
    estado = getattr(view, "estado_filtros", None)
    if isinstance(estado, EstadoFiltros):
        estado.atualizar()


def adicionar_busca_especifica(
    view: QWidget,
    botao_limpar: QPushButton,
    texto: str,
    atalho: str,
    titulo: str,
    placeholder: str,
    executar: Callable[[str], None],
) -> QPushButton:
    """Cria, antes de "Limpar filtros", um botão de busca por um campo exato.

    O botão e o atalho abrem a janela de busca; ``executar`` recebe o valor
    digitado (sem espaços nas pontas) quando ele não está vazio.
    """
    barra = botao_limpar.parentWidget()
    layout = barra.layout() if barra is not None else None
    if not isinstance(layout, QHBoxLayout):
        raise RuntimeError("Botão Limpar filtros fora da barra de filtros.")

    def abrir() -> None:
        dialogo = BuscaEspecificaDialog(titulo, placeholder, view)
        if dialogo.exec() and (valor := dialogo.get_valor()):
            executar(valor)

    botao = QPushButton(f"{texto} ({atalho})")
    botao.setProperty("class", "secondary")
    botao.setToolTip(f"{titulo} ({atalho})")
    botao.clicked.connect(abrir)
    layout.insertWidget(layout.indexOf(botao_limpar), botao)
    shortcut = QShortcut(QKeySequence(atalho), view)
    shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    shortcut.activated.connect(abrir)
    return botao


def apenas_digitos(texto: str | None) -> str:
    return "".join(caractere for caractere in texto or "" if caractere.isdigit())


def _separador(parent: QWidget) -> QFrame:
    separador = QFrame(parent)
    separador.setProperty("class", "separador-acoes")
    separador.setFixedSize(1, 22)
    return separador


def _preparar_acao(
    view: QWidget, tabela: QTableWidget, acao: Acao, classe: str
) -> None:
    botao = acao.botao
    botao.setProperty("class", classe)
    botao.setProperty("icone_listagem", acao.icone)
    _atualizar_icone_botao(botao, acao.icone)
    botao.setIconSize(QSize(16, 16))
    dica = acao.dica or botao.text()
    if not acao.atalho:
        botao.setToolTip(dica)
        return
    if acao.atalho == ATALHO_DESTRUTIVO:
        # Só com a grade em foco, para não agir ao apagar texto nos filtros.
        # Age apenas enquanto o botão está no modo destrutivo (não reativa).
        shortcut = QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), tabela)
        shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        shortcut.activated.connect(
            lambda: botao.click() if botao.property("class") == "danger" else None
        )
    else:
        shortcut = QShortcut(QKeySequence(acao.atalho), view)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(botao.click)
    botao.setToolTip(f"{dica} ({acao.atalho})")


class _AgendadorSelecao(QObject):
    """Agrupa as mudanças da grade em uma única atualização dos botões."""

    def __init__(self, tabela: QTableWidget, atualizar: Callable[[], None]):
        super().__init__(tabela)
        self._tabela = tabela
        self._atualizar = atualizar
        self._ir_ao_topo = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self.executar)

    @pyqtSlot()
    def agendar(self) -> None:
        self._timer.start()

    def agendar_topo(self) -> None:
        """Na próxima atualização, seleciona a primeira linha visível."""
        self._ir_ao_topo = True
        self._timer.start()

    @pyqtSlot()
    def executar(self) -> None:
        if self._tabela.rowCount() and (
            self._ir_ao_topo or linha_selecionada(self._tabela) is None
        ):
            self._tabela.selectRow(0)
            self._tabela.scrollToTop()
        self._ir_ao_topo = False
        self._atualizar()


def acompanhar_selecao(tabela: QTableWidget, atualizar: Callable[[], None]) -> None:
    """Mantém uma linha selecionada e chama ``atualizar`` quando a grade muda.

    Com linhas e nada selecionado (ao abrir, filtrar ou recarregar), a primeira
    linha é selecionada. As chamadas são agrupadas e executadas quando o Qt volta
    ao laço de eventos, depois que a tabela termina de ser preenchida.
    """
    agendador = _AgendadorSelecao(tabela, atualizar)
    tabela.itemSelectionChanged.connect(agendador.agendar)
    modelo = tabela.model()
    if modelo is None:
        raise RuntimeError("Tabela sem modelo de dados.")
    for sinal in (
        modelo.modelReset,
        modelo.rowsInserted,
        modelo.rowsRemoved,
        modelo.dataChanged,
    ):
        sinal.connect(agendador.agendar)
    agendador.executar()


def selecionar_topo(view: QWidget) -> None:
    """Seleciona a primeira linha das grades acompanhadas da tela.

    Usado ao abrir a tela: depois que a recarga termina (inclusive a ordenação),
    a seleção vai para o topo, em vez de ficar no registro selecionado antes.
    """
    for agendador in view.findChildren(_AgendadorSelecao):
        agendador.agendar_topo()


def linha_selecionada(tabela: QTableWidget) -> int | None:
    modelo = tabela.selectionModel()
    linhas = modelo.selectedRows() if modelo is not None else []
    return linhas[0].row() if linhas else None


def registro_selecionado(
    tabela: QTableWidget,
    registros: Iterable[T],
    chave: Callable[[T], object] = lambda registro: getattr(registro, "id", None),
) -> T | None:
    """Registro da linha selecionada, localizado pelo ID da primeira coluna."""
    linha = linha_selecionada(tabela)
    item = tabela.item(linha, 0) if linha is not None else None
    if item is None:
        return None
    try:
        identificador = int(item.text())
    except ValueError:
        return None
    return next((r for r in registros if chave(r) == identificador), None)


def habilitar(condicao: bool, *botoes: QPushButton) -> None:
    for botao in botoes:
        botao.setEnabled(condicao)


def definir_ativacao(botao: QPushButton, ativo: bool | None, nome: str) -> None:
    """Botão único: Inativar para registro ativo, Reativar para inativo.

    ``ativo=None`` (nada selecionado) mantém Inativar, desabilitado.
    """
    reativar = ativo is False
    texto, nome_icone, classe = (
        ("Reativar", "rotate-ccw", "secondary")
        if reativar
        else ("Inativar", "circle-minus", "danger")
    )
    botao.setText(texto)
    if botao.property("class") != classe:
        botao.setProperty("class", classe)
        style = botao.style()
        if style is not None:
            style.unpolish(botao)
            style.polish(botao)
    botao.setProperty("icone_listagem", nome_icone)
    _atualizar_icone_botao(botao, nome_icone)
    botao.setToolTip(
        f"Reativar {nome}" if reativar else f"Inativar {nome} ({ATALHO_DESTRUTIVO})"
    )
    botao.setEnabled(ativo is not None)


def configurar_modelo(
    view: QWidget,
    tabela: QTableWidget,
    busca: QLineEdit,
    acoes: Sequence[Acao] = (),
    destrutivas: Sequence[Acao] = (),
    saidas: Sequence[Acao] = (),
) -> None:
    """Monta a barra Ações no padrão e configura atalhos e contagem da tabela.

    Ordem: ``acoes`` (a primeira é a principal, em azul; as demais são neutras),
    separador, ``destrutivas`` (vermelhas), espaço e ``saidas`` (impressões e
    relatórios, neutras). A pesquisa fica no campo de busca, com Ctrl+F.
    """
    grupo_acoes = view.findChild(QFrame, NOME_BARRA_ACOES)
    if grupo_acoes is None:
        raise RuntimeError("Listagem sem barra de ações.")
    layout_acoes = grupo_acoes.layout()
    if not isinstance(layout_acoes, QHBoxLayout):
        raise RuntimeError("Listagem sem barra de ações.")
    informados = {acao.botao for acao in (*acoes, *destrutivas, *saidas)}
    while layout_acoes.count():
        item = layout_acoes.takeAt(0)
        widget = item.widget() if item is not None else None
        if widget is not None and widget not in informados:
            raise RuntimeError(f"Item fora do padrão na barra de ações: {widget!r}")

    for indice, acao in enumerate(acoes):
        _preparar_acao(view, tabela, acao, "primary" if indice == 0 else "secondary")
        layout_acoes.addWidget(acao.botao)
    if destrutivas:
        if acoes:
            layout_acoes.addWidget(_separador(grupo_acoes))
        for acao in destrutivas:
            _preparar_acao(view, tabela, acao, "danger")
            layout_acoes.addWidget(acao.botao)
    layout_acoes.addStretch()
    if saidas:
        for acao in saidas:
            _preparar_acao(view, tabela, acao, "secondary")
            layout_acoes.addWidget(acao.botao)

    shortcut_busca = QShortcut(QKeySequence("Ctrl+F"), view)
    shortcut_busca.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    shortcut_busca.activated.connect(busca.setFocus)
    busca.setToolTip("Pesquisar (Ctrl+F)")
    acao_busca = busca.addAction(
        icone("search", cores_ativas().text_primary),
        QLineEdit.ActionPosition.LeadingPosition,
    )
    if acao_busca is None:
        raise RuntimeError("Não foi possível criar o ícone de pesquisa.")
    acao_busca.setObjectName("icone_pesquisa_listagem")

    rodape = TotalRegistros(tabela, view)
    layout = view.layout()
    if not isinstance(layout, QVBoxLayout):
        raise RuntimeError("Listagem sem layout vertical.")
    layout.addWidget(rodape)
