"""Componentes compartilhados pelos diálogos de backup e restauração."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from mainerp.ui.styles import definir_estado_visual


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


class CartaoBackup(QFrame):
    """Cartão visual plano com título integrado."""

    def __init__(self, titulo: str, parent=None):
        super().__init__(parent)
        self.setProperty("estiloVisual", "backup-card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        titulo_label = QLabel(titulo)
        titulo_label.setProperty("class", "backup-card-title")
        layout.addWidget(titulo_label)
        self.conteudo = QVBoxLayout()
        self.conteudo.setSpacing(8)
        self.conteudo.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.conteudo)


class IndicadorPassos(QFrame):
    """Mostra o fluxo e destaca a etapa atual."""

    def __init__(self, passos: list[str], parent=None):
        super().__init__(parent)
        self.rotulos: list[QLabel] = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addStretch()
        for indice, texto in enumerate(passos, start=1):
            rotulo = QLabel(f"{indice}  {texto}")
            rotulo.setProperty("estiloVisual", "backup-step")
            self.rotulos.append(rotulo)
            layout.addWidget(rotulo)
        layout.addStretch()
        self.definir_atual(0)

    def definir_atual(self, indice: int) -> None:
        for posicao, rotulo in enumerate(self.rotulos):
            estado = (
                "concluido"
                if posicao < indice
                else "atual"
                if posicao == indice
                else "pendente"
            )
            rotulo.setProperty("estadoPasso", estado)
            estilo = rotulo.style()
            if estilo is not None:
                estilo.unpolish(rotulo)
                estilo.polish(rotulo)
            rotulo.update()


class BannerStatus(QFrame):
    """Banner semântico com mensagem de estado."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("estiloVisual", "backup-banner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self.rotulo = QLabel()
        self.rotulo.setProperty("estiloVisual", "backup-status")
        self.rotulo.setWordWrap(True)
        layout.addWidget(self.rotulo)
        self.definir("Selecione um arquivo e clique em Verificar.", "acento")

    def definir(self, mensagem: str, estado: str) -> None:
        self.rotulo.setText(mensagem)
        self.setProperty("estadoVisual", estado)
        definir_estado_visual(self, estado)
