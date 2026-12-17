"""Convenções visuais dos formulários."""

import re
from collections.abc import Sequence

from PyQt6.QtCore import QEvent, QObject, QSize, Qt
from PyQt6.QtGui import QFocusEvent, QKeyEvent, QMouseEvent
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTextEdit,
    QWidget,
)

from mainerp.domain.utils.helpers import validar_data
from mainerp.ui.theme_tokens import DIMENSOES

# ============================================================================
# WIDGETS BÁSICOS (sem conversão para maiúscula)
# ============================================================================


class _DigitacaoNumerica(QObject):
    """Filtro de eventos que seleciona todo o valor ao entrar no campo numérico.

    O clique que dá o foco posiciona o cursor depois do evento de foco e
    desfaria a seleção; por isso o valor é selecionado de novo ao soltar o botão
    desse clique. Os cliques seguintes posicionam o cursor normalmente.
    """

    def __init__(self, campo: QAbstractSpinBox) -> None:
        super().__init__(campo)
        self._campo = campo
        self._selecionar_no_clique = False

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if isinstance(a1, QFocusEvent) and a1.type() == QEvent.Type.FocusIn:
            self._campo.selectAll()
            self._selecionar_no_clique = a1.reason() == Qt.FocusReason.MouseFocusReason
        elif (
            a1 is not None
            and a1.type() == QEvent.Type.MouseButtonRelease
            and self._selecionar_no_clique
        ):
            self._selecionar_no_clique = False
            self._campo.selectAll()
        return False


def configurar_digitacao_numerica(campo: QAbstractSpinBox) -> None:
    """Faz o campo numérico aceitar o valor somente pela digitação.

    Passo zero: a roda do mouse, as setas, PgUp/PgDn e o menu de contexto não
    alteram mais o valor (as setas do controle já ficam ocultas pelo tema). O
    valor inteiro é selecionado ao entrar no campo, por teclado ou clique.
    Serve também para os campos criados pelo ``QInputDialog``; nesses, chame
    depois de configurar o diálogo, porque ``setIntStep``/``setDoubleStep``
    redefinem o passo.
    """
    if isinstance(campo, (QSpinBox, QDoubleSpinBox)):
        campo.setSingleStep(0)
    if campo.property("digitacaoNumerica"):
        return
    campo.setProperty("digitacaoNumerica", True)
    filtro = _DigitacaoNumerica(campo)
    campo.installEventFilter(filtro)
    # lineEdit() é protegido: o PyQt recusa a chamada nos campos criados pelo
    # Qt, como os do QInputDialog.
    editor = campo.findChild(QLineEdit)
    if editor is not None:
        editor.installEventFilter(filtro)


class SelectAllDoubleSpinBox(QDoubleSpinBox):
    """QDoubleSpinBox preenchido só pela digitação, que seleciona tudo ao entrar"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        configurar_digitacao_numerica(self)


class SelectAllLineEdit(QLineEdit):
    """QLineEdit que seleciona todo o conteúdo ao receber foco (teclado ou clique)"""

    _selecionar_no_clique = False

    def focusInEvent(self, a0: QFocusEvent | None) -> None:
        super().focusInEvent(a0)
        self.selectAll()
        # O clique que deu o foco posiciona o cursor depois deste evento e
        # desfaria a seleção; mousePressEvent seleciona de novo.
        self._selecionar_no_clique = (
            a0 is not None and a0.reason() == Qt.FocusReason.MouseFocusReason
        )

    def mousePressEvent(self, a0: QMouseEvent | None) -> None:
        super().mousePressEvent(a0)
        if self._selecionar_no_clique:
            self._selecionar_no_clique = False
            self.selectAll()


class SelectAllSpinBox(QSpinBox):
    """QSpinBox preenchido só pela digitação, que seleciona tudo ao entrar"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        configurar_digitacao_numerica(self)


# ============================================================================
# WIDGETS COM CONVERSÃO AUTOMÁTICA PARA MAIÚSCULA
# ============================================================================


class UpperCaseSelectAllLineEdit(SelectAllLineEdit):
    """QLineEdit que seleciona tudo no foco E converte para maiúscula e remove quebras de linha"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.textChanged.connect(self._converter_maiuscula)

    def _converter_maiuscula(self):
        cursor_pos = self.cursorPosition()
        texto_atual = self.text()
        # Remove quebras de linha e converte para maiúscula
        texto_processado = texto_atual.replace("\n", " ").replace("\r", " ").upper()

        if texto_atual != texto_processado:
            self.blockSignals(True)
            self.setText(texto_processado)
            self.setCursorPosition(cursor_pos)
            self.blockSignals(False)


# ============================================================================
# FUNÇÕES DE CONVENIÊNCIA PARA APLICAR MAIÚSCULA EM WIDGETS EXISTENTES
# ============================================================================


def aplicar_maiuscula_widget(widget):
    """
    Aplica conversão automática para maiúscula e remoção de quebras de linha em um widget existente
    Útil para widgets que já estão criados e você não quer trocar o tipo
    """
    if isinstance(widget, QLineEdit):
        widget.textChanged.connect(lambda: _converter_texto_maiuscula(widget))
    elif isinstance(widget, QTextEdit):
        widget.textChanged.connect(lambda: _converter_texto_maiuscula_textedit(widget))
    elif isinstance(widget, QComboBox) and widget.isEditable():
        line_edit = widget.lineEdit()
        if line_edit is not None:
            line_edit.textChanged.connect(lambda: _converter_texto_maiuscula(line_edit))


def _converter_texto_maiuscula(line_edit):
    """Função auxiliar para converter texto em QLineEdit para maiúscula e remover quebras de linha"""
    cursor_pos = line_edit.cursorPosition()
    texto_atual = line_edit.text()
    # Remove quebras de linha e converte para maiúscula
    texto_processado = texto_atual.replace("\n", " ").replace("\r", " ").upper()

    if texto_atual != texto_processado:
        line_edit.blockSignals(True)
        line_edit.setText(texto_processado)
        line_edit.setCursorPosition(cursor_pos)
        line_edit.blockSignals(False)


def _converter_texto_maiuscula_textedit(text_edit):
    """Função auxiliar para converter texto em QTextEdit para maiúscula e remover quebras de linha"""
    cursor = text_edit.textCursor()
    posicao = cursor.position()
    texto_atual = text_edit.toPlainText()
    # Remove quebras de linha e converte para maiúscula
    texto_processado = texto_atual.replace("\n", " ").replace("\r", " ").upper()

    if texto_atual != texto_processado:
        text_edit.blockSignals(True)
        text_edit.setPlainText(texto_processado)
        cursor.setPosition(min(posicao, len(texto_processado)))
        text_edit.setTextCursor(cursor)
        text_edit.blockSignals(False)


def aplicar_maiuscula_formulario(form_widget):
    """
    Aplica conversão automática para maiúscula e remoção de quebras de linha
    em todos os campos de texto de um formulário
    """
    for child in form_widget.findChildren(QLineEdit):
        aplicar_maiuscula_widget(child)

    for child in form_widget.findChildren(QTextEdit):
        aplicar_maiuscula_widget(child)

    for child in form_widget.findChildren(QComboBox):
        if child.isEditable():
            aplicar_maiuscula_widget(child)


DICA_DATA_INVALIDA = "Data inválida. Use DD/MM/AAAA."
TECLAS_ENTER = (Qt.Key.Key_Return, Qt.Key.Key_Enter)


class NavegacaoEnter(QObject):
    """Enter leva ao campo seguinte; do último, ao ``destino_final``.

    Campos desabilitados ou ocultos são pulados. Fora dos campos da lista, o Enter
    só aciona botões: em outros controles (caixas de marcação, tabelas) ele é
    descartado e não salva o formulário.
    """

    def __init__(
        self, dialogo: QDialog, campos: Sequence[QWidget], destino_final: QWidget
    ) -> None:
        super().__init__(dialogo)
        self._dialogo = dialogo
        self._campos = list(campos)
        self._destino_final = destino_final
        dialogo.installEventFilter(self)
        for campo in self._campos:
            campo.installEventFilter(self)

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if (
            a0 is None
            or not isinstance(a1, QKeyEvent)
            or a1.type() != QEvent.Type.KeyPress
            or a1.key() not in TECLAS_ENTER
        ):
            return super().eventFilter(a0, a1)
        indice = next((i for i, c in enumerate(self._campos) if c is a0), None)
        if indice is not None:
            self.avancar(indice)
            return True
        if a0 is self._dialogo:
            return not isinstance(self._dialogo.focusWidget(), QPushButton)
        return super().eventFilter(a0, a1)

    def avancar(self, indice: int) -> None:
        """Põe o foco no próximo campo habilitado depois de ``indice``."""
        for campo in self._campos[indice + 1 :]:
            if campo.isEnabled() and not campo.isHidden():
                break
        else:
            campo = self._destino_final
        campo.setFocus(Qt.FocusReason.TabFocusReason)
        if isinstance(campo, QLineEdit):
            campo.selectAll()


SEPARADORES_DATA = "/-. "
_DATA_ISO = re.compile(r"\s*(\d{4})-(\d{2})-(\d{2})\s*")
_DATA_ANO_CURTO = re.compile(r"(\d{2}/\d{2}/)(\d{2})")


class BotaoCampo(QPushButton):
    """Botão quadrado com a altura do campo ao lado.

    A altura vem do layout (política vertical expansível, na linha do campo); a
    largura é a altura que o campo pede.
    """

    def __init__(self, campo: QWidget) -> None:
        super().__init__()
        self._campo = campo
        self.setProperty("class", "icone_campo")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:
        lado = max(self._campo.sizeHint().height(), self._campo.minimumHeight())
        return QSize(lado, super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:
        return QSize(self.sizeHint().width(), 0)


def configurar_botoes_formulario(
    botoes: QDialogButtonBox, texto: str | None = None
) -> QPushButton:
    """Aplica as classes dos botões e devolve o de confirmar.

    Padrão dos diálogos: confirmar azul (``primary``) à esquerda de Cancelar
    (``secondary``), como no Windows. ``texto`` troca o "OK" pelo verbo da ação
    (Salvar, Selecionar, Confirmar...).
    """
    confirmar = botoes.button(QDialogButtonBox.StandardButton.Ok)
    cancelar = botoes.button(QDialogButtonBox.StandardButton.Cancel)
    if confirmar is None or cancelar is None:
        raise RuntimeError("Não foi possível criar os botões do formulário.")
    confirmar.setProperty("class", "primary")
    cancelar.setProperty("class", "secondary")
    # Texto próprio: não depende da tradução do Qt estar carregada.
    cancelar.setText("Cancelar")
    if texto is not None:
        confirmar.setText(texto)
    return confirmar


def ajustar_recuo_campo_numerico(campo: QAbstractSpinBox) -> None:
    """Afasta o número das bordas do campo numérico.

    O padding do QSS não chega ao editor interno do spin box.
    """
    editor = campo.findChild(QLineEdit)
    if editor is None:
        raise RuntimeError("Campo numérico sem editor de texto.")
    editor.setTextMargins(DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0)


def marcar_campo_invalido(campo: QWidget, dica: str | None) -> None:
    """Destaca o campo como inválido e explica o motivo na dica; ``None`` limpa.

    A dica evita que o erro dependa apenas da cor. A dica anterior do campo é
    restaurada quando o erro é removido.
    """
    invalido = dica is not None
    marcado = campo.property("class") == "error"
    if not invalido and not marcado:
        return
    if invalido and not marcado:
        campo.setProperty("dicaOriginal", campo.toolTip())
    campo.setProperty("class", "error" if invalido else "")
    campo.setToolTip(dica if invalido else str(campo.property("dicaOriginal") or ""))
    style = campo.style()
    if style is not None:
        style.unpolish(campo)
        style.polish(campo)
    campo.update()


def formatar_data_digitada(texto: str) -> str:
    """Formata o que foi digitado em um campo de data como DD/MM/AAAA.

    Somente os números contam e as barras entram sozinhas: ``12112026`` vira
    ``12/11/2026``. Um separador digitado logo após um dia ou mês de um dígito
    completa o zero (``1/`` vira ``01/``), e uma data colada no formato
    AAAA-MM-DD é convertida. Letras e números além do oitavo são descartados.
    """
    iso = _DATA_ISO.fullmatch(texto)
    if iso:
        ano, mes, dia = iso.groups()
        return f"{dia}/{mes}/{ano}"

    digitos = ""
    grupo = 0  # dígitos digitados desde o último separador
    for caractere in texto:
        if caractere.isdigit():
            digitos += caractere
            grupo += 1
        elif caractere in SEPARADORES_DATA:
            grupo = 0
    digitos = digitos[:8]

    termina_com_separador = bool(texto) and texto[-1] in SEPARADORES_DATA
    if termina_com_separador and grupo == 0 and len(digitos) in (1, 3):
        # "1/" → "01/" e "12/5/" → "12/05/": só no fim, enquanto o usuário digita
        digitos = digitos[:-1] + "0" + digitos[-1]

    partes = [digitos[:2], digitos[2:4], digitos[4:]]
    formatado = "/".join(parte for parte in partes if parte)
    if termina_com_separador and len(digitos) in (2, 4):
        formatado += "/"
    return formatado


def _posicao_apos_digitos(texto: str, quantidade: int) -> int:
    """Posição do cursor logo depois do enésimo dígito do texto."""
    if quantidade <= 0:
        return 0
    contados = 0
    for posicao, caractere in enumerate(texto):
        if caractere.isdigit():
            contados += 1
            if contados == quantidade:
                return posicao + 1
    return len(texto)


class CampoData(SelectAllLineEdit):
    """Campo de data DD/MM/AAAA usado em todos os formulários e filtros.

    Seleciona todo o conteúdo ao receber o foco (por clique ou teclado, herdado
    de ``SelectAllLineEdit``), para que a nova data substitua a anterior, e
    insere as barras enquanto o usuário digita. Ao sair do campo, um ano de dois
    dígitos é completado (``26`` vira ``2026``). Enquanto o texto não for uma
    data válida (incompleta, 31/02 etc.), o campo fica vermelho com a dica
    ``DICA_DATA_INVALIDA``; vazio não é erro. Quem usa o campo continua
    decidindo se a data é obrigatória e se está no intervalo permitido.
    """

    def __init__(self, texto: str = "", parent: QWidget | None = None) -> None:
        super().__init__(texto, parent)
        self.setPlaceholderText("DD/MM/AAAA")
        self.setMaxLength(10)
        self.textEdited.connect(self._formatar)
        self.editingFinished.connect(self._completar_ano)
        self.textChanged.connect(self._validar)
        self._validar()

    def _formatar(self, texto: str) -> None:
        formatado = formatar_data_digitada(texto)
        if formatado == texto:
            return
        cursor = self.cursorPosition()
        no_fim = cursor >= len(texto)
        digitos_antes = sum(caractere.isdigit() for caractere in texto[:cursor])
        self.setText(formatado)
        self.setCursorPosition(
            len(formatado)
            if no_fim
            else _posicao_apos_digitos(formatado, digitos_antes)
        )

    def _validar(self) -> None:
        texto = self.text().strip()
        invalida = bool(texto) and not validar_data(texto)
        marcar_campo_invalido(self, DICA_DATA_INVALIDA if invalida else None)

    def _completar_ano(self) -> None:
        curto = _DATA_ANO_CURTO.fullmatch(self.text())
        if curto:
            self.setText(f"{curto.group(1)}20{curto.group(2)}")
