"""Janela padrão para informar quantidades inteiras."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QAbstractSpinBox, QDialog, QInputDialog, QLineEdit

from mainerp.domain.utils.helpers import configurar_digitacao_numerica
from mainerp.ui.theme_tokens import DIMENSOES

JANELA_FIXA = (
    Qt.WindowType.Dialog
    | Qt.WindowType.CustomizeWindowHint
    | Qt.WindowType.WindowTitleHint
    | Qt.WindowType.WindowCloseButtonHint
    | Qt.WindowType.MSWindowsFixedSizeDialogHint
)


def nome_com_variacao(nome: str, cor: str | None = None, tamanho: str | None = None):
    """Nome do produto seguido da cor e do tamanho, quando informados."""
    return " ".join(parte for parte in (nome, cor, tamanho) if parte)


def ajustar_recuo_campo_numerico(dialogo: QInputDialog) -> None:
    """Aplica ao campo numérico do diálogo o recuo interno padrão."""
    campo = dialogo.findChild(QAbstractSpinBox)
    editor = campo.findChild(QLineEdit) if campo is not None else None
    if editor is None:
        raise RuntimeError("Campo numérico sem editor de texto.")
    editor.setTextMargins(DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0)


def digitar_valor_no_dialogo(dialogo: QInputDialog) -> None:
    """Faz o campo numérico do diálogo aceitar o valor só pela digitação.

    Chame depois de configurar o diálogo: ``setIntStep``/``setDoubleStep``
    redefinem o passo.
    """
    for campo in dialogo.findChildren(QAbstractSpinBox):
        configurar_digitacao_numerica(campo)


def solicitar_quantidade(
    parent, rotulo: str, maximo: int, *, minimo: int = 1, valor: int = 1
) -> int | None:
    """Pede uma quantidade entre ``minimo`` e ``maximo``.

    Retorna ``None`` se o usuário cancelar.
    """
    dialogo = QInputDialog(parent)
    dialogo.setWindowTitle("Quantidade")
    dialogo.setLabelText(rotulo)
    dialogo.setIntRange(minimo, maximo)
    dialogo.setIntValue(min(max(valor, minimo), maximo))
    ajustar_recuo_campo_numerico(dialogo)
    digitar_valor_no_dialogo(dialogo)
    dialogo.setWindowFlags(JANELA_FIXA)
    dialogo.setFixedSize(400, 150)
    if dialogo.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialogo.intValue()
