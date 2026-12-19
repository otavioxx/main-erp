"""Diálogo para entrada do preço de venda de um produto."""

from PyQt6.QtCore import QLocale, QTimer
from PyQt6.QtGui import QShortcut
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QInputDialog,
    QLineEdit,
)

from mainerp.domain.utils.helpers import formatar_moeda
from mainerp.ui.dialogs.quantidade_dialog import digitar_valor_no_dialogo
from mainerp.ui.theme_tokens import DIMENSOES


def solicitar_preco_venda(
    valor_inicial: float,
    parent=None,
    ajustar_recuo_campo: bool = False,
    preco_promocional: float | None = None,
) -> float | None:
    """Pede o preço de venda; com promoção, o botão (F7) usa o promocional."""

    dialog = QInputDialog(parent)

    dialog.setWindowTitle("Preço de Venda")
    dialog.setLabelText("Digite o preço de venda:")

    # Configurar entrada numérica decimal
    dialog.setInputMode(QInputDialog.InputMode.DoubleInput)

    # Configuração regional brasileira
    dialog.setLocale(
        QLocale(
            QLocale.Language.Portuguese,
            QLocale.Country.Brazil,
        )
    )

    # Configurar valores
    dialog.setDoubleMinimum(0.01)
    dialog.setDoubleMaximum(9999999.99)
    dialog.setDoubleDecimals(2)
    dialog.setDoubleValue(float(valor_inicial))
    digitar_valor_no_dialogo(dialog)

    dialog.setMinimumWidth(420)

    spinbox = dialog.findChild(QDoubleSpinBox)
    if ajustar_recuo_campo:
        if spinbox is None:
            raise RuntimeError("Diálogo de preço sem campo numérico.")
        editor = spinbox.findChild(QLineEdit)
        if editor is None:
            raise RuntimeError("Campo numérico de preço sem editor de texto.")
        editor.setTextMargins(DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0)

    if preco_promocional is not None:
        promocional = preco_promocional
        dialog.sizeHint()  # O Qt só cria os botões ao montar o layout.
        botoes = dialog.findChild(QDialogButtonBox)
        if botoes is None:
            raise RuntimeError("Diálogo de preço sem botões.")
        botao = botoes.addButton(
            f"Promoção: {formatar_moeda(promocional)} (F7)",
            QDialogButtonBox.ButtonRole.ActionRole,
        )
        atalho = QShortcut("F7", dialog)
        atalho.activated.connect(lambda: dialog.setDoubleValue(promocional))
        if botao is not None:
            botao.setAutoDefault(False)
            # Sem largura própria, o Qt corta o texto pela largura dos demais.
            botao.ensurePolished()
            botao.setMinimumWidth(botao.sizeHint().width())
            botao.clicked.connect(lambda: dialog.setDoubleValue(promocional))

    # Selecionar automaticamente todo o valor ao abrir
    if spinbox is not None:
        QTimer.singleShot(100, spinbox.selectAll)

    # Executar diálogo
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None

    return dialog.doubleValue()
