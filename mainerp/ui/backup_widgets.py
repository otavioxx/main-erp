"""Componentes compartilhados pelos diálogos de backup e restauração."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QLabel, QProgressBar

from mainerp.ui.styles import cores_ativas


class BarraProgressoBackup(QProgressBar):
    """Barra fina usada nos fluxos de backup e restauração."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextVisible(False)
        self.setFixedSize(260, 4)

    def paintEvent(self, _event):
        painter = QPainter(self)
        cores = cores_ativas()
        painter.fillRect(
            QRectF(0, 0, self.width(), self.height()),
            QColor(cores.border),
        )
        intervalo = self.maximum() - self.minimum()
        percentual = (
            0 if intervalo <= 0 else (self.value() - self.minimum()) / intervalo
        )
        if percentual > 0:
            painter.fillRect(
                QRectF(0, 0, self.width() * percentual, self.height()),
                QColor(cores.accent_text),
            )
        painter.end()


class CaminhoElididoLabel(QLabel):
    """Exibe um caminho em uma linha, mantendo o texto completo no tooltip."""

    def __init__(self, texto: str = "", parent=None):
        super().__init__(parent)
        self._texto_completo = ""
        self.setProperty("estiloVisual", "caminho")
        self.setMinimumHeight(34)
        self.definir_caminho(texto)

    def definir_caminho(self, texto: str) -> None:
        self._texto_completo = texto
        self.setToolTip(texto)
        self._atualizar_texto()

    def caminho_completo(self) -> str:
        return self._texto_completo

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._atualizar_texto()

    def _atualizar_texto(self) -> None:
        largura = max(0, self.contentsRect().width() - 16)
        texto = self.fontMetrics().elidedText(
            self._texto_completo,
            Qt.TextElideMode.ElideMiddle,
            largura,
        )
        super().setText(texto)
