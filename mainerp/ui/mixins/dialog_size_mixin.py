"""
Mixin para dimensionamento inteligente de diálogos
Adaptado automaticamente ao tamanho da tela e conteúdo
"""

from typing import Protocol, overload

from PyQt6.QtCore import QPoint, QRect, QSize
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget


class _DialogWidget(Protocol):
    def parentWidget(self) -> QWidget | None: ...

    @overload
    def setMinimumSize(self, size: QSize, /) -> None: ...

    @overload
    def setMinimumSize(self, width: int, height: int, /) -> None: ...

    @overload
    def resize(self, size: QSize, /) -> None: ...

    @overload
    def resize(self, width: int, height: int, /) -> None: ...

    @overload
    def move(self, point: QPoint, /) -> None: ...

    @overload
    def move(self, x: int, y: int, /) -> None: ...

    def frameGeometry(self) -> QRect: ...

    def _get_screen_geometry(self) -> QRect: ...

    def _center_on_screen(self) -> None: ...

    def setup_dialog_size(
        self,
        min_width: int = 300,
        min_height: int = 200,
        default_width_percent: float = 0.6,
        default_height_percent: float = 0.7,
        max_width_percent: float = 0.95,
        max_height_percent: float = 0.95,
    ) -> None: ...


class DialogSizeMixin:
    """
    Mixin para gerenciar tamanho e posição de diálogos de forma inteligente.

    Características:
    - Redimensionamento responsivo baseado no tamanho da tela
    - Centralização automática na tela
    - Suporte a múltiplos monitores
    - Tamanho máximo/mínimo inteligente
    - Posicionamento relativo à janela pai

    Uso:
        class MinhaDialog(DialogSizeMixin):
            def __init__(self, parent=None):
                super().__init__(parent)
                # ... sua inicialização
                self.setup_dialog_size(
                    min_width=400,
                    min_height=300,
                    default_width_percent=0.5,  # 50% da tela
                    default_height_percent=0.6  # 60% da tela
                )
    """

    def setup_dialog_size(
        self: _DialogWidget,
        min_width=300,
        min_height=200,
        default_width_percent=0.6,
        default_height_percent=0.7,
        max_width_percent=0.95,
        max_height_percent=0.95,
    ):
        """
        Configura o tamanho inteligente do diálogo

        Args:
            min_width: Largura mínima em pixels
            min_height: Altura mínima em pixels
            default_width_percent: Percentual da tela para largura padrão (0.0-1.0)
            default_height_percent: Percentual da tela para altura padrão (0.0-1.0)
            max_width_percent: Percentual máximo da tela para largura
            max_height_percent: Percentual máximo da tela para altura
        """
        # Obter dimensões da tela
        screen = self._get_screen_geometry()

        # Calcular tamanho padrão baseado no percentual
        default_width = max(min_width, int(screen.width() * default_width_percent))
        default_height = max(min_height, int(screen.height() * default_height_percent))

        # Calcular tamanho máximo
        max_width = int(screen.width() * max_width_percent)
        max_height = int(screen.height() * max_height_percent)

        # Aplicar limites
        default_width = min(default_width, max_width)
        default_height = min(default_height, max_height)

        # Configurar tamanho mínimo
        self.setMinimumSize(min_width, min_height)

        # Configurar tamanho padrão
        self.resize(default_width, default_height)

        # Centralizar na tela
        self._center_on_screen()

    def setup_dialog_size_medium(self: _DialogWidget):
        """Configura tamanho médio (padrão para maioria dos diálogos)"""
        self.setup_dialog_size(
            min_width=400,
            min_height=300,
            default_width_percent=0.5,
            default_height_percent=0.6,
        )

    def setup_dialog_size_large(self: _DialogWidget):
        """Configura tamanho grande (para diálogos com muitas informações)"""
        self.setup_dialog_size(
            min_width=600,
            min_height=400,
            default_width_percent=0.75,
            default_height_percent=0.8,
        )

    def _get_screen_geometry(self: _DialogWidget) -> QRect:
        """Obtém a geometria da tela (considera múltiplos monitores)"""
        parent = self.parentWidget()
        if parent is not None:
            # Se tem parent, usa a tela onde o parent está
            screen = parent.screen()
            if screen is not None:
                return screen.availableGeometry()

        # Usa a tela primária
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            return screen.availableGeometry()

        # Fallback: retorna um tamanho padrão
        return QRect(0, 0, 1920, 1080)

    def _center_on_screen(self: _DialogWidget):
        """Centraliza o diálogo na tela (ou na janela pai se existir)"""
        screen = self._get_screen_geometry()

        # Calcular posição central
        frame = self.frameGeometry()
        x = screen.x() + (screen.width() - frame.width()) // 2
        y = screen.y() + (screen.height() - frame.height()) // 2

        self.move(x, y)
