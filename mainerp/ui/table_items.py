from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QTableWidgetItem

# Definida em helpers para ser usada também fora da interface (relatórios).
from mainerp.domain.utils.helpers import chave_alfabetica as chave_alfabetica


class NumericTableWidgetItem(QTableWidgetItem):
    """Item de tabela que ordena numericamente ao invés de alfabeticamente."""

    def __init__(self, text: str = "") -> None:
        super().__init__(text)

    def __lt__(self, other: QTableWidgetItem) -> bool:
        try:
            self_value = self.data(Qt.ItemDataRole.UserRole)
            other_value = other.data(Qt.ItemDataRole.UserRole)

            if self_value is not None and other_value is not None:
                return float(self_value) < float(other_value)

            return float(self.text()) < float(other.text())
        except (ValueError, TypeError):
            return self.text() < other.text()


class TextoTableWidgetItem(QTableWidgetItem):
    """Item de tabela que ordena pela ordem alfabética (sem acentos e caixa)."""

    def __lt__(self, other: QTableWidgetItem) -> bool:
        return chave_alfabetica(self.text()) < chave_alfabetica(other.text())
