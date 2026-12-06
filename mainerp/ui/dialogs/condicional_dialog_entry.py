"""Entrada rápida e atalhos de CondicionalDialog."""

from PyQt6.QtGui import QKeySequence, QShortcut

from mainerp.ui.dialogs.entrada_rapida import EntradaRapidaSaidaMixin

__all__ = ["_CondicionalDialogQuickEntry"]


class _CondicionalDialogQuickEntry(EntradaRapidaSaidaMixin):
    def _configurar_atalhos(self):
        """F2 cliente, F3 produto, F4 observação, F5 salvar, F10 desconto."""
        self.shortcut_f2 = QShortcut("F2", self)
        self.shortcut_f2.activated.connect(self._selecionar_cliente)

        self.shortcut_f3 = QShortcut("F3", self)
        self.shortcut_f3.activated.connect(self._selecionar_produto)

        self.shortcut_f4 = QShortcut("F4", self)
        self.shortcut_f4.activated.connect(self._abrir_observacao)

        self.shortcut_f5 = QShortcut("F5", self)
        self.shortcut_f5.activated.connect(self._salvar_condicional)

        self.shortcut_f10 = QShortcut("F10", self)
        self.shortcut_f10.activated.connect(self._aplicar_desconto)

        self.shortcut_delete = QShortcut(
            QKeySequence(QKeySequence.StandardKey.Delete), self
        )
        self.shortcut_delete.activated.connect(self._remover_produto)
