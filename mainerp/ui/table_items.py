import unicodedata

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QTableWidgetItem


def chave_alfabetica(texto: str | None) -> str:
    """Chave de ordem alfabética que ignora acentos e maiúsculas/minúsculas.

    A comparação padrão (Qt e SQLite) usa o código do caractere: "ÁGUA" ficaria
    depois de "ZEBRA". Aqui "Á" é comparado como "A".
    """
    decomposto = unicodedata.normalize("NFKD", texto or "")
    sem_acentos = "".join(c for c in decomposto if not unicodedata.combining(c))
    return sem_acentos.casefold()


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
