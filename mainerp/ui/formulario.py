"""Convenções visuais dos formulários."""

import re
from collections.abc import Sequence

from PyQt6.QtCore import QEvent, QObject, QSize, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from mainerp.domain.utils.helpers import SelectAllLineEdit, validar_data
from mainerp.ui.theme_tokens import DIMENSOES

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
