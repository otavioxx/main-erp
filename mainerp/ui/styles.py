"""Tema central da interface Qt."""

from pathlib import Path

from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication, QWidget

from mainerp.ui.theme_tokens import CLARO, DIMENSOES, ESCURO, CoresTema

# Visto da caixa de marcação. O traço do SVG deve ser igual a
# button_semantic_text (conferido em teste), pois o QSS não recolore imagens.
ICONE_VISTO_CHECKBOX = Path(__file__).parent / "icons" / "check-indicador.svg"
# Seta das listas suspensas, uma por tema: o traço de cada SVG deve ser igual ao
# text_secondary do tema (conferido em teste).
ICONES_SETA_LISTA = {
    "light": Path(__file__).parent / "icons" / "seta-lista-claro.svg",
    "dark": Path(__file__).parent / "icons" / "seta-lista-escuro.svg",
}


class CoresPaleta:
    """Adapta os tokens aos seletores existentes durante a migração."""

    def __init__(self, tokens: CoresTema = CLARO):
        self.tokens = tokens
        self.background_primary = tokens.background_window
        self.background_secondary = tokens.surface
        self.background_tertiary = tokens.surface_alt
        self.text_primary = tokens.text_primary
        self.text_secondary = tokens.text_secondary
        self.text_muted = tokens.text_muted
        self.text_disabled = tokens.text_disabled
        self.accent_primary = tokens.accent
        self.accent_hover = tokens.accent_hover
        self.accent_pressed = tokens.accent_hover
        self.border_primary = tokens.border
        self.border_secondary = tokens.border_input
        self.border_focus = tokens.focus
        self.danger = tokens.button_danger_bg
        self.danger_border = tokens.button_danger_bg
        self.selection_bg = tokens.selection_bg
        self.selection_text = tokens.selection_text
        self.hover_bg = tokens.hover_bg


class ConfiguracaoFonte:
    """Configurações de fonte"""

    def __init__(
        self,
        familia: str = DIMENSOES.fonte_familia,
        tamanho_base: int = DIMENSOES.fonte_tamanho_pt,
    ):
        self.familia = familia
        self.tamanho_base = tamanho_base
        self.tamanho_pequeno = tamanho_base - 1
        self.tamanho_medio = tamanho_base + 2
        self.tamanho_grande = tamanho_base + 7
        self.tamanho_titulo = tamanho_base + 11


class ConstrutorEstilos:
    """Construtor de estilos CSS baseado em template"""

    def __init__(self, cores: CoresPaleta, fonte: ConfiguracaoFonte):
        self.cores = cores
        self.fonte = fonte
        self.dimensoes = DIMENSOES

    def _estilo_widget_base(self) -> str:
        """Estilo base para todos os widgets"""
        return f"""
        QWidget {{
            background-color: {self.cores.background_primary};
            color: {self.cores.text_primary};
            font-family: '{self.fonte.familia}', -apple-system, BlinkMacSystemFont, sans-serif;
            border: none;
            outline: none;
        }}
        QDialog {{
            border-radius: {self.dimensoes.raio}px;
        }}
        """

    def _estilo_botoes(self) -> str:
        """Estilos para botões"""
        return f"""
        QPushButton, QPushButton[class="secondary"] {{
            background-color: {self.cores.tokens.info_bg};
            color: {self.cores.text_primary};
            border: {self.dimensoes.borda}px solid {self.cores.tokens.info_border};
            padding: 4px 12px;
            border-radius: {self.dimensoes.raio}px;
            font-weight: 400;
            font-size: {self.fonte.tamanho_pequeno}px;
            min-width: 70px;
            min-height: {self.dimensoes.altura_controle_minima}px;
        }}

        QPushButton:hover, QPushButton[class="secondary"]:hover {{
            background-color: {self.cores.selection_bg};
            border-color: {self.cores.border_focus};
        }}

        QPushButton:pressed, QPushButton[class="secondary"]:pressed {{
            background-color: {self.cores.background_secondary};
        }}

        QPushButton:disabled {{
            background-color: {self.cores.tokens.surface_disabled};
            color: {self.cores.text_disabled};
            border-color: {self.cores.border_primary};
        }}

        /* Botão só com ícone (barra do visualizador de PDF): quadrado com a altura
           dos botões com texto, que somam ao mínimo o preenchimento de 4 px em
           cima e embaixo. */
        QPushButton[class="icone"] {{
            min-width: {self.dimensoes.altura_controle_minima + 8}px;
            max-width: {self.dimensoes.altura_controle_minima + 8}px;
            min-height: {self.dimensoes.altura_controle_minima + 8}px;
            padding: 0px;
        }}

        /* Botão quadrado ao lado de um campo de formulário, como o "+" de Cor
           e Tamanho no cadastro de produtos: a altura acompanha a do campo e a
           largura, a altura (BotaoCampo). */
        QPushButton[class="icone_campo"] {{
            min-width: 0px;
            min-height: 0px;
            padding: 0px;
        }}

        QPushButton[class="danger"] {{
            background-color: {self.cores.tokens.danger_bg};
            border-color: {self.cores.tokens.danger_border};
            color: {self.cores.tokens.danger_text};
        }}

        QPushButton[class="danger"]:hover, QPushButton[class="danger"]:pressed {{
            background-color: {self.cores.tokens.danger_bg};
            border-color: {self.cores.tokens.danger_text};
        }}
        QPushButton[class="primary"] {{
            background-color: {self.cores.accent_primary};
            border-color: {self.cores.accent_hover};
            color: {self.cores.tokens.button_semantic_text};
        }}

        QPushButton[class="primary"]:hover {{
            background-color: {self.cores.accent_hover};
        }}

        QPushButton:disabled, QPushButton[class="danger"]:disabled,
        QPushButton[class="primary"]:disabled, QPushButton[class="secondary"]:disabled, QPushButton[class="nav-button"]:disabled {{
            background-color: {self.cores.tokens.surface_disabled};
            color: {self.cores.text_disabled};
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
        }}

        /* Foco do teclado: anel de 2 px no azul de foco. O preenchimento perde
           1 px para o botão não mudar de tamanho. No primário, que já é azul, o
           anel usa a cor do texto principal. */
        QPushButton:focus, QPushButton[class="secondary"]:focus,
        QPushButton[class="danger"]:focus {{
            border: 2px solid {self.cores.border_focus};
            padding: 3px 11px;
        }}
        QPushButton[class="primary"]:focus {{
            border: 2px solid {self.cores.text_primary};
            padding: 3px 11px;
        }}
        QPushButton[class="icone"]:focus, QPushButton[class="icone_campo"]:focus {{
            border: 2px solid {self.cores.border_focus};
            padding: 0px;
        }}
        """

    def _seta_lista(self) -> Path:
        return ICONES_SETA_LISTA["dark" if self.cores.tokens is ESCURO else "light"]

    def _estilo_combobox(self) -> str:
        """Estilos para listas suspensas."""
        return f"""
        QComboBox {{
            background-color: {self.cores.background_tertiary};
            color: {self.cores.text_primary};
            border: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            border-radius: {self.dimensoes.raio}px;
            padding: 4px {self.dimensoes.espacamento}px;
            font-size: {self.fonte.tamanho_pequeno}px;
            min-height: {self.dimensoes.altura_controle_minima}px;
            selection-background-color: {self.cores.selection_bg};
            /* Lista em rolagem limitada a maxVisibleItems (o Fusion mostra tudo) */
            combobox-popup: 0;
        }}

        QComboBox:hover {{
            background-color: {self.cores.hover_bg};
            border-color: {self.cores.border_primary};
        }}

        QComboBox:focus {{
            border: {self.dimensoes.borda}px solid {self.cores.border_focus};
            background-color: {self.cores.hover_bg};
        }}

        /* Botão da seta plano, sem o relevo do Fusion */
        QComboBox::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: center right;
            width: 20px;
            border: none;
        }}

        QComboBox::down-arrow {{
            image: url("{self._seta_lista().as_posix()}");
            width: 12px;
            height: 12px;
        }}

        QComboBox QAbstractItemView {{
            background-color: {self.cores.background_tertiary};
            border: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            border-radius: {self.dimensoes.raio}px;
            padding: 2px;
            selection-background-color: {self.cores.selection_bg};
            selection-color: {self.cores.selection_text};
            outline: none;
        }}

        QComboBox QAbstractItemView::item {{
            height: {self.dimensoes.altura_linha}px;
            padding: 2px 8px;
            border-radius: {self.dimensoes.raio}px;
            margin: 0px;
        }}

        QComboBox QAbstractItemView::item:hover {{
            background-color: {self.cores.hover_bg};
        }}

        QComboBox QAbstractItemView::item:selected {{
            background-color: {self.cores.selection_bg};
            color: {self.cores.selection_text};
        }}
        """

    def _estilo_tabelas(self) -> str:
        """Estilos para tabelas com hover melhorado"""
        return f"""
        QTableWidget {{
            background-color: {self.cores.tokens.surface};
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
            border-radius: {self.dimensoes.raio}px;
            gridline-color: {self.cores.border_primary};
            alternate-background-color: {self.cores.tokens.surface_alt};
            selection-background-color: {self.cores.selection_bg};
            selection-color: {self.cores.selection_text};
            font-size: {self.fonte.tamanho_pequeno}px;
            outline: 0;
        }}

        QTableWidget::item {{
            padding: 4px 6px;
            border-bottom: {self.dimensoes.borda}px solid {self.cores.border_primary};
            border-right: none;
        }}

        QTableWidget[linhaCompacta="true"]::item {{
            min-height: {self.dimensoes.altura_linha}px;
            max-height: {self.dimensoes.altura_linha}px;
            height: {self.dimensoes.altura_linha}px;
            padding: 1px 2px;
            font-size: 11px;
        }}

        QTableWidget::item:selected {{
            background-color: {self.cores.selection_bg};
            color: {self.cores.selection_text};
            /* O fundo da seleção tem pouco contraste com a linha comum; a borda
               no azul de foco marca a linha (5:1 a 7:1). */
            border-top: {self.dimensoes.borda}px solid {self.cores.border_focus};
            border-bottom: {self.dimensoes.borda}px solid {self.cores.border_focus};
        }}

        /* HOVER: Destaca toda a linha quando o mouse passa sobre qualquer célula */
        QTableWidget::item:hover {{
            background-color: {self.cores.hover_bg};
        }}

        /* Hover mais suave para linhas alternadas */
        QTableWidget::item:alternate:hover {{
            background-color: {self.cores.hover_bg};
        }}

        /* Quando a linha está selecionada E tem hover */
        QTableWidget::item:selected:hover {{
            background-color: {self.cores.selection_bg};
        }}

        QHeaderView::section {{
            background-color: {self.cores.tokens.table_header};
            color: {self.cores.text_secondary};
            padding: 6px 8px;
            border: none;
            border-right: {self.dimensoes.borda}px solid {self.cores.border_primary};
            border-bottom: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            font-weight: 500;
            font-size: {self.fonte.tamanho_pequeno}px;
        }}

        QHeaderView::section:hover {{
            background-color: {self.cores.hover_bg};
        }}

        /* Melhorar a visualização da barra de scroll da tabela */
        QTableWidget QScrollBar:vertical {{
            background-color: {self.cores.background_primary};
            border: none;
            width: 12px;
            border-radius: {self.dimensoes.raio}px;
        }}

        QTableWidget QScrollBar::handle:vertical {{
            background-color: {self.cores.border_secondary};
            border-radius: {self.dimensoes.raio}px;
            min-height: {self.dimensoes.altura_controle_minima}px;
        }}

        QTableWidget QScrollBar::handle:vertical:hover {{
            background-color: {self.cores.text_disabled};
        }}
        """

    def _estilo_inputs(self) -> str:
        """Estilos para campos de entrada"""
        return f"""
        QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox {{
            background-color: {self.cores.background_tertiary};
            color: {self.cores.text_primary};
            border: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            border-radius: {self.dimensoes.raio}px;
            padding: 4px 8px;
            font-size: {self.fonte.tamanho_pequeno}px;
            selection-background-color: {self.cores.selection_bg};
            selection-color: {self.cores.selection_text};
            min-height: {self.dimensoes.altura_controle_minima}px;
        }}

        QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
            border: {self.dimensoes.borda}px solid {self.cores.border_focus};
            background-color: {self.cores.hover_bg};
        }}

        /* Desativado: mesmo visual do botão desativado */
        QLineEdit:disabled, QTextEdit:disabled, QSpinBox:disabled,
        QDoubleSpinBox:disabled, QComboBox:disabled {{
            background-color: {self.cores.tokens.surface_disabled};
            color: {self.cores.text_disabled};
            border-color: {self.cores.border_primary};
        }}

        QSpinBox::up-button, QSpinBox::down-button,
        QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
            width: 0px;
            border: none;
        }}
        """

    def _estilo_tabs(self) -> str:
        """Abas em ficha: a ativa se liga ao quadro do conteúdo, a inativa fica atrás.

        A barra e as páginas são transparentes para seguir o fundo de quem contém
        as abas (um quadro ou a janela), sem a faixa do fundo da janela.
        """
        return f"""
        QTabWidget::pane {{
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
            border-radius: {self.dimensoes.raio}px;
            background-color: {self.cores.background_secondary};
            top: -{self.dimensoes.borda}px;
        }}

        QTabBar,
        QTabWidget > QStackedWidget,
        QTabWidget > QStackedWidget > QWidget {{
            background-color: transparent;
        }}

        QTabBar::tab {{
            background-color: {self.cores.background_tertiary};
            color: {self.cores.text_secondary};
            padding: 6px 14px;
            margin-right: 2px;
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
            border-radius: 0;
            font-weight: 400;
            font-size: {self.fonte.tamanho_base}px;
        }}

        QTabBar::tab:selected {{
            background-color: {self.cores.background_secondary};
            color: {self.cores.text_primary};
            border-top: 2px solid {self.cores.border_focus};
            border-bottom: {self.dimensoes.borda}px solid {self.cores.background_secondary};
            font-weight: 600;
        }}

        QTabBar::tab:hover:!selected {{
            color: {self.cores.text_primary};
        }}
        """

    def _anel_marcado(self) -> str:
        """Borda de foco da caixa ou opção marcada, que já é preenchida de azul."""
        foco = self.cores.border_focus
        if foco.lower() != self.cores.accent_primary.lower():
            return foco
        return self.cores.text_primary

    def _estilo_controles(self) -> str:
        """Estilos para checkboxes, radiobuttons, etc."""
        return f"""
        QCheckBox, QRadioButton {{
            spacing: 6px;
            color: {self.cores.text_secondary};
            font-size: {self.fonte.tamanho_pequeno}px;
            background-color: transparent;
        }}

        QCheckBox::indicator, QRadioButton::indicator {{
            width: 16px;
            height: 16px;
            border: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            background-color: {self.cores.tokens.surface};
        }}

        QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
            border-color: {self.cores.border_focus};
        }}

        QCheckBox::indicator {{
            border-radius: {self.dimensoes.raio}px;
        }}

        /* Opção única redonda (exceção ao raio zero), com ponto central branco
           (button_semantic_text) quando marcada, para não parecer caixa de marcação */
        QRadioButton::indicator {{
            border-radius: 8px;
        }}

        QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
            background-color: {self.cores.accent_primary};
            border: {self.dimensoes.borda}px solid {self.cores.border_focus};
        }}

        /* Visto branco (button_semantic_text) para distinguir da opção única */
        QCheckBox::indicator:checked {{
            image: url("{ICONE_VISTO_CHECKBOX.as_posix()}");
        }}

        QRadioButton::indicator:checked {{
            background-color: qradialgradient(
                cx: 0.5, cy: 0.5, radius: 0.5, fx: 0.5, fy: 0.5,
                stop: 0 {self.cores.tokens.button_semantic_text},
                stop: 0.38 {self.cores.tokens.button_semantic_text},
                stop: 0.45 {self.cores.accent_primary},
                stop: 1 {self.cores.accent_primary}
            );
        }}

        QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
            background-color: {self.cores.tokens.surface_disabled};
            border-color: {self.cores.border_primary};
        }}

        QRadioButton::indicator:checked:disabled {{
            background-color: qradialgradient(
                cx: 0.5, cy: 0.5, radius: 0.5, fx: 0.5, fy: 0.5,
                stop: 0 {self.cores.text_disabled},
                stop: 0.38 {self.cores.text_disabled},
                stop: 0.45 {self.cores.tokens.surface_disabled},
                stop: 1 {self.cores.tokens.surface_disabled}
            );
        }}

        /* Foco do teclado: borda de 2 px no azul de foco. Marcada, também no
           azul de foco quando ele difere do preenchimento (tema escuro); se for
           igual (tema claro), na cor do texto principal. O miolo perde 2 px
           para o indicador manter 18 px e não empurrar o texto. */
        QCheckBox::indicator:focus, QRadioButton::indicator:focus {{
            width: 14px;
            height: 14px;
            border: 2px solid {self.cores.border_focus};
        }}
        QCheckBox::indicator:checked:focus, QRadioButton::indicator:checked:focus {{
            border: 2px solid {self._anel_marcado()};
        }}
        """

    def _estilo_scrollbars(self) -> str:
        """Estilos para barras de rolagem - versão melhorada"""
        return f"""
        /* Estilo geral para todas as barras de rolagem */
        QScrollBar {{
            background-color: {self.cores.background_secondary};
            border: none;
            margin: 0px;
            padding: 0px;
        }}

        /* Barras horizontais */
        QScrollBar:horizontal {{
            height: 8px;
            border-radius: {self.dimensoes.raio}px;
        }}

        /* Barras verticais */
        QScrollBar:vertical {{
            width: 8px;
            border-radius: {self.dimensoes.raio}px;
        }}

        /* Handle (a parte que arrastamos) */
        QScrollBar::handle:horizontal, QScrollBar::handle:vertical {{
            background-color: {self.cores.border_primary};
            border-radius: {self.dimensoes.raio}px;
            min-height: {self.dimensoes.altura_controle_minima}px;
            min-width: 20px;
        }}

        QScrollBar::handle:horizontal:hover, QScrollBar::handle:vertical:hover {{
            background-color: {self.cores.text_disabled};
        }}

        QScrollBar::handle:horizontal:pressed, QScrollBar::handle:vertical:pressed {{
            background-color: {self.cores.accent_primary};
        }}

        /* Botões de seta (normalmente escondidos em designs modernos) */
        QScrollBar::add-line, QScrollBar::sub-line {{
            background: none;
            border: none;
            height: 0px;
            width: 0px;
        }}

        QScrollBar::add-page, QScrollBar::sub-page {{
            background: none;
        }}

        /* Estilo específico para áreas de texto */
        QTextEdit QScrollBar:vertical, QTextEdit QScrollBar:horizontal,
        QPlainTextEdit QScrollBar:vertical, QPlainTextEdit QScrollBar:horizontal {{
            background-color: {self.cores.background_primary};
        }}

        /* Estilo para tabelas */
        QTableWidget QScrollBar:vertical, QTableWidget QScrollBar:horizontal {{
            background-color: {self.cores.background_secondary};
        }}

        /* Estilo para listas */
        QListWidget QScrollBar:vertical, QListWidget QScrollBar:horizontal {{
            background-color: {self.cores.background_secondary};
        }}

        /* Estilo para tree views */
        QTreeWidget QScrollBar:vertical, QTreeWidget QScrollBar:horizontal {{
            background-color: {self.cores.background_secondary};
        }}
        """

    def _estilo_status_bar(self) -> str:
        """Estilos específicos para status bar"""
        return f"""
        QStatusBar {{
            background-color: {self.cores.background_primary};
            border-top: {self.dimensoes.borda}px solid {self.cores.border_primary};
            font-size: {self.fonte.tamanho_pequeno}px;
            color: {self.cores.text_secondary};
            padding: 2px 5px;
        }}

        QStatusBar::item {{
            border: none;
        }}

        /* Estilos para indicadores de teclas na status bar */
        QLabel[class="key-indicator"] {{
            font-size: 10px;
            font-weight: bold;
            padding: 3px 6px;
            border-radius: {self.dimensoes.raio}px;
            min-width: 25px;
            text-align: center;
        }}

        QLabel[class="key-indicator-active"] {{
            color: {self.cores.tokens.button_semantic_text};
            font-weight: bold;
            border: 2px solid;
            padding: 3px 6px;
            border-radius: {self.dimensoes.raio}px;
            min-width: 25px;
            text-align: center;
        }}

        QLabel[class="key-indicator-inactive"] {{
            color: {self.cores.text_disabled};
            background: {self.cores.background_tertiary};
            border: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            padding: 3px 6px;
            border-radius: {self.dimensoes.raio}px;
            min-width: 25px;
            text-align: center;
        }}
        """

    def _estilo_sidebar(self) -> str:
        """Estilos específicos para barra lateral (sidebar)"""
        return f"""
        /* Estilos para a barra lateral principal */
        QFrame[class="sidebar"],
        QWidget[class="sidebar"] {{
            background-color: {self.cores.tokens.nav_bg};
            border-right: {self.dimensoes.borda}px solid {self.cores.border_primary};
        }}

        /* Cabeçalho: símbolo e marca Pluma */
        QLabel[class="sidebar-marca"] {{
            font-size: 19px;
            font-weight: 600;
            color: {self.cores.tokens.nav_text};
            background-color: transparent;
        }}
        QLabel[class="sidebar-simbolo"] {{
            background-color: transparent;
        }}
        QFrame[class="sidebar-divisor"] {{
            background-color: {self.cores.tokens.nav_hover};
            border: none;
        }}

        /* Rótulos das seções (Movimento, Cadastros, Sistema) e versão */
        QLabel[class="sidebar-secao"] {{
            color: {self.cores.tokens.nav_section};
            font-size: 10px;
            font-weight: 600;
            padding: 14px 16px 4px 16px;
            background-color: transparent;
        }}
        QLabel[class="sidebar-versao"] {{
            color: {self.cores.tokens.nav_section};
            font-size: 10px;
            padding: 2px 16px 0px 16px;
            background-color: transparent;
        }}

        /* Botões de navegação na sidebar */
        QPushButton[class="nav-button"] {{
            background-color: transparent;
            color: {self.cores.tokens.nav_text};
            border: {self.dimensoes.borda}px solid transparent;
            border-left: 3px solid transparent;
            padding: 5px 12px;
            text-align: left;
            font-size: 13px;
            font-weight: 400;
            border-radius: {self.dimensoes.raio}px;
            margin: 0;
        }}

        QPushButton[class="nav-button"]:hover {{
            background-color: {self.cores.tokens.nav_hover};
            color: {self.cores.tokens.nav_text};
        }}

        QPushButton[class="nav-button"]:checked {{
            background-color: {self.cores.tokens.nav_active};
            border-left-color: {self.cores.tokens.nav_indicator};
            color: {self.cores.tokens.button_semantic_text};
            font-weight: 600;
        }}

        QPushButton[class="nav-button"]:focus {{
            border-top: {self.dimensoes.borda}px solid {self.cores.tokens.nav_indicator};
            border-right: {self.dimensoes.borda}px solid {self.cores.tokens.nav_indicator};
            border-bottom: {self.dimensoes.borda}px solid {self.cores.tokens.nav_indicator};
            /* O foco genérico dos botões vem depois no QSS: repor os valores da
               navegação. */
            border-left: 3px solid transparent;
            padding: 5px 12px;
        }}

        QPushButton[class="nav-button"]:checked:focus {{
            border-left: 3px solid {self.cores.tokens.nav_indicator};
        }}

        QPushButton[class="nav-button"]:pressed {{
            background-color: {self.cores.accent_pressed};
        }}

        /* Status bar */
        QStatusBar[class="main-statusbar"] {{
            background-color: {self.cores.background_primary};
            border-top: {self.dimensoes.borda}px solid {self.cores.border_primary};
            font-size: 11px;
            color: {self.cores.text_secondary};
            padding: 2px 5px;
        }}

        /* Widget da status bar */
        QWidget[class="statusbar-widget"] {{
            background-color: transparent;
        }}

        QLabel[class="version-label"] {{
            color: {self.cores.text_muted};
            font-size: 11px;
            background-color: transparent;
        }}
        """

    def _estilo_extras(self) -> str:
        """Estilos extras (tooltips, menus, etc.)"""
        return f"""
        QGroupBox {{
            font-weight: 500;
            font-size: {self.fonte.tamanho_base}px;
            color: {self.cores.text_secondary};
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
            border-radius: {self.dimensoes.raio}px;
            margin-top: 12px;
            padding-top: 5px;
            background-color: {self.cores.background_secondary};
            padding-bottom: 8px;
        }}

        QGroupBox::title {{
            subcontrol-origin: margin;
            subcontrol-position: top left;
            padding: 1px 2px;
            color: {self.cores.text_primary};
            border-radius: {self.dimensoes.raio}px;
            margin-left: 5px;
            font-weight: 500;
        }}

        QMenu {{
            background-color: {self.cores.background_tertiary};
            border: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            border-radius: {self.dimensoes.raio}px;
            padding: 4px;
        }}

        QMenu::item {{
            padding: 6px 16px;
            border-radius: {self.dimensoes.raio}px;
            font-size: {self.fonte.tamanho_pequeno}px;
        }}

        QMenu::item:selected {{
            background-color: {self.cores.accent_primary};
            color: {self.cores.tokens.button_semantic_text};
        }}

        QToolTip {{
            background-color: {self.cores.background_tertiary};
            color: {self.cores.text_primary};
            border: {self.dimensoes.borda}px solid {self.cores.border_secondary};
            border-radius: {self.dimensoes.raio}px;
            padding: 6px;
            font-size: {self.fonte.tamanho_pequeno}px;
        }}

        QLabel {{
            font-size: {self.fonte.tamanho_pequeno}px;
            color: {self.cores.text_secondary};
            font-weight: 400;
            background-color: transparent;
        }}

        QLabel[class="title"] {{
            font-size: {self.fonte.tamanho_titulo}px;
            font-weight: 500;
            color: {self.cores.text_primary};
            padding: 2px 0px;
        }}

        QLabel[class="highlight"] {{
            font-weight: bold;
            color: {self.cores.tokens.accent_text};
        }}

        QLabel[class="muted"] {{
            font-size: {self.fonte.tamanho_pequeno}px;
            color: {self.cores.text_muted};
            font-style: italic;
            font-weight: 400;
            background-color: transparent;
        }}

        QLabel[estiloVisual="ajuda"] {{
            color: {self.cores.text_muted};
            font-style: italic;
        }}
        QLabel[estiloVisual="destaque"] {{
            color: {self.cores.text_primary};
            font-weight: bold;
        }}
        QLabel[estiloVisual="backup-titulo"] {{
            font-size: 18px;
            font-weight: bold;
            color: {self.cores.text_primary};
        }}
        QLabel[estiloVisual="caminho"] {{
            padding: 8px;
            background-color: {self.cores.tokens.surface_alt};
            color: {self.cores.text_primary};
        }}
        QLabel[estadoVisual="acento"] {{
            color: {self.cores.tokens.accent_text};
            font-weight: bold;
        }}
        QLabel[estadoVisual="sucesso"] {{
            color: {self.cores.tokens.success_text};
            font-weight: bold;
        }}
        QLabel[estadoVisual="erro"] {{
            color: {self.cores.tokens.danger_text};
            font-weight: bold;
        }}
        QLabel[class="subtitle"] {{
            color: {self.cores.text_primary};
            font-size: {self.fonte.tamanho_medio}px;
            font-weight: 500;
        }}
        QLabel[class="valor-total"] {{
            color: {self.cores.text_primary};
            font-size: {self.fonte.tamanho_medio}px;
            font-weight: bold;
        }}

        /* Tela Sobre: cabeçalho com símbolo, nome, lema e selo da versão */
        QFrame[class="sobre-cabecalho"] {{
            background-color: {self.cores.tokens.surface_alt};
            border: none;
            border-bottom: {self.dimensoes.borda}px solid {self.cores.border_primary};
        }}
        QFrame[class="novidades-faixa"] {{
            background-color: {self.cores.tokens.nav_bg};
            border: none;
            border-bottom: 3px solid {self.cores.tokens.nav_indicator};
        }}
        QLabel[class="novidades-simbolo"] {{
            background-color: transparent;
        }}
        QLabel[class="novidades-titulo"] {{
            font-size: {self.fonte.tamanho_grande}px;
            font-weight: 700;
            color: {self.cores.tokens.button_semantic_text};
            background-color: transparent;
        }}
        QLabel[class="novidades-texto"] {{
            color: {self.cores.tokens.nav_text};
            background-color: transparent;
        }}
        QLabel[class="novidades-versao"] {{
            background-color: {self.cores.tokens.nav_indicator};
            color: {self.cores.tokens.nav_bg};
            padding: 2px 8px;
            font-weight: 700;
        }}
        QLabel[class="novidades-etiqueta"] {{
            background-color: {self.cores.tokens.nav_hover};
            color: {self.cores.tokens.nav_text};
            padding: 2px 8px;
            font-weight: 600;
        }}
        QLabel[class="sobre-nome"] {{
            font-size: {self.fonte.tamanho_titulo + 6}px;
            font-weight: 700;
            color: {self.cores.text_primary};
            background-color: transparent;
        }}
        QLabel[class="sobre-lema"] {{
            font-size: {self.fonte.tamanho_medio}px;
            color: {self.cores.text_secondary};
            background-color: transparent;
        }}
        QLabel[class="sobre-selo"] {{
            background-color: {self.cores.accent_primary};
            color: {self.cores.tokens.button_semantic_text};
            border-radius: {self.dimensoes.raio}px;
            padding: 2px 8px;
            font-weight: 600;
        }}
        QLabel[class="sobre-secundario"] {{
            color: {self.cores.text_muted};
            background-color: transparent;
        }}
        QLabel[class="sobre-secao"] {{
            font-size: {self.fonte.tamanho_medio}px;
            font-weight: 700;
            color: {self.cores.text_primary};
        }}
        QLabel[class="sobre-texto"] {{
            color: {self.cores.text_secondary};
        }}
        QFrame[class="barra-listagem"] {{
            background-color: {self.cores.background_secondary};
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
        }}
        QFrame[class="separador-acoes"] {{
            background-color: {self.cores.border_secondary};
            border: none;
        }}
        /* Alternador Incluir | Retirar da condicional; no Retirar, a linha de
           entrada ganha a borda vermelha */
        QFrame[class="barra-listagem"][modo="retirar"] {{
            border-color: {self.cores.tokens.danger_border};
        }}
        QPushButton[class="segmento"] {{
            background-color: {self.cores.background_tertiary};
            color: {self.cores.text_secondary};
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
            border-radius: 0px;
            padding: 4px 12px;
        }}
        QPushButton[class="segmento"]:checked {{
            background-color: {self.cores.accent_primary};
            color: {self.cores.tokens.button_semantic_text};
            border-color: {self.cores.accent_primary};
            font-weight: 600;
        }}
        QPushButton[class="segmento"][modo="retirar"]:checked {{
            background-color: {self.cores.tokens.danger_bg};
            color: {self.cores.tokens.danger_text};
            border-color: {self.cores.tokens.danger_border};
        }}
        QLineEdit[class="error"], QLineEdit[class="error"]:focus {{
            border: {self.dimensoes.borda}px solid {self.cores.tokens.danger_text};
            background-color: {self.cores.tokens.danger_bg};
            color: {self.cores.text_primary};
        }}
        QLabel[estiloVisual="backup-status"] {{
            font-size: {self.fonte.tamanho_pequeno}px;
        }}
        QLabel[estiloVisual="faixa"], QLabel[estiloVisual="faixa-aviso"] {{
            padding: 8px 10px;
            border: {self.dimensoes.borda}px solid {self.cores.tokens.info_border};
            background-color: {self.cores.tokens.info_bg};
            color: {self.cores.tokens.info_text};
            font-weight: 400;
        }}
        QLabel[estiloVisual="faixa"][estadoVisual="sucesso"] {{
            border-color: {self.cores.tokens.success_border};
            background-color: {self.cores.tokens.success_bg};
            color: {self.cores.tokens.success_text};
        }}
        QLabel[estiloVisual="faixa"][estadoVisual="erro"] {{
            border-color: {self.cores.tokens.danger_border};
            background-color: {self.cores.tokens.danger_bg};
            color: {self.cores.tokens.danger_text};
        }}
        /* Aviso de "Modificações não salvas" nos diálogos de venda, condicional e pedido */
        QLabel[class="warning"] {{
            color: {self.cores.tokens.warning_text};
        }}
        QLabel[estiloVisual="faixa-aviso"] {{
            border-color: {self.cores.tokens.warning_border};
            background-color: {self.cores.tokens.warning_bg};
            color: {self.cores.tokens.warning_text};
        }}
        QScrollArea[estiloVisual="config-page-scroll"] {{
            border: none;
            background-color: transparent;
        }}
        QScrollArea[estiloVisual="config-page-scroll"]::viewport {{
            background-color: {self.cores.background_primary};
        }}
        QLabel[class="config-section-title"] {{
            color: {self.cores.text_primary};
            font-size: {self.fonte.tamanho_base}px;
            font-weight: 500;
            padding-bottom: 4px;
            border-bottom: {self.dimensoes.borda}px solid {self.cores.border_primary};
        }}
        QLabel[class="config-field-label"] {{
            color: {self.cores.text_secondary};
            font-size: 12px;
            font-weight: 400;
        }}
        QFrame[class="config-cartao"] {{
            background-color: {self.cores.tokens.surface};
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
        }}
        QLabel[class="config-cartao-titulo"] {{
            color: {self.cores.text_primary};
            font-size: {self.fonte.tamanho_base}px;
            font-weight: 600;
        }}
        QFrame[class="config-barra-salvar"] {{
            background-color: {self.cores.tokens.info_bg};
            border: {self.dimensoes.borda}px solid {self.cores.tokens.info_border};
        }}
        QLabel[class="config-barra-texto"] {{
            color: {self.cores.tokens.info_text};
            font-weight: 600;
        }}
        QLabel[estiloVisual="configuracao-logo"] {{
            background-color: {self.cores.tokens.surface_alt};
            border: {self.dimensoes.borda}px solid {self.cores.border_primary};
            color: {self.cores.text_muted};
        }}
        QTextEdit[estiloVisual="backup-detalhes"] {{
            font-family: Consolas, monospace;
            font-size: 10pt;
        }}
        QFrame[estiloVisual="separador"] {{
            color: {self.cores.border_primary};
        }}
        """

    def construir_stylesheet(self) -> str:
        """Constrói o stylesheet completo"""
        return "".join(
            [
                self._estilo_widget_base(),
                self._estilo_sidebar(),  # INCLUA O ESTILO DA SIDEBAR
                self._estilo_botoes(),
                self._estilo_tabelas(),
                self._estilo_inputs(),
                self._estilo_combobox(),
                self._estilo_tabs(),
                self._estilo_controles(),
                self._estilo_scrollbars(),
                self._estilo_status_bar(),
                self._estilo_extras(),
            ]
        )


def definir_estado_visual(widget: QWidget, estado: str | None) -> None:
    """Aplica um estado visual ao widget; ``None`` volta ao estilo normal."""
    if estado is not None and estado not in ("acento", "sucesso", "erro"):
        raise ValueError(f"Estado visual desconhecido: {estado!r}")
    valor = estado or ""
    if (widget.property("estadoVisual") or "") == valor:
        return
    widget.setProperty("estadoVisual", valor)
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


def configurar_paleta_qt(app, cores: CoresPaleta):
    """Configura a paleta nativa do Qt"""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(cores.background_primary))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(cores.text_primary))
    palette.setColor(QPalette.ColorRole.Base, QColor(cores.background_tertiary))
    palette.setColor(
        QPalette.ColorRole.AlternateBase, QColor(cores.background_secondary)
    )
    palette.setColor(QPalette.ColorRole.Text, QColor(cores.text_primary))
    palette.setColor(QPalette.ColorRole.Button, QColor(cores.background_tertiary))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(cores.text_primary))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(cores.selection_bg))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(cores.selection_text))
    app.setPalette(palette)


def aplicar_tema(app, tema: str, fonte_customizada: ConfiguracaoFonte | None = None):
    """Aplica o tema selecionado à paleta e ao stylesheet da aplicação."""
    if tema not in ("light", "dark"):
        raise ValueError(f"Tema desconhecido: {tema!r}")
    if app.setStyle("Fusion") is None:
        raise RuntimeError("Não foi possível aplicar o estilo Qt Fusion.")
    # Configuração da fonte - CORRIGIR VALIDAÇÃO
    if fonte_customizada is None:
        fonte_customizada = ConfiguracaoFonte()

    # VALIDAR tamanho da fonte
    if fonte_customizada.tamanho_base <= 0:
        fonte_customizada.tamanho_base = 12  # Valor padrão seguro
        fonte_customizada.tamanho_pequeno = 11
        fonte_customizada.tamanho_medio = 14
        fonte_customizada.tamanho_grande = 19
        fonte_customizada.tamanho_titulo = 23

    fonte = QFont(fonte_customizada.familia, fonte_customizada.tamanho_base)

    # VALIDAR tamanho da fonte Qt
    if fonte.pointSize() <= 0:
        fonte.setPointSize(12)  # Tamanho seguro

    app.setFont(fonte)

    cores = CoresPaleta(CLARO if tema == "light" else ESCURO)

    # Configurar paleta nativa
    configurar_paleta_qt(app, cores)

    # Construir e aplicar stylesheet
    construtor = ConstrutorEstilos(cores, fonte_customizada)
    stylesheet = construtor.construir_stylesheet()
    app.setStyleSheet(stylesheet)
    app.setProperty("mainerp_tema", tema)
    from mainerp.ui.listagem_modelo import atualizar_icones_listagens

    atualizar_icones_listagens()


def aplicar_tema_dark(app, fonte_customizada: ConfiguracaoFonte | None = None):
    """Compatibilidade para chamadores que solicitam explicitamente o tema escuro."""
    aplicar_tema(app, "dark", fonte_customizada)


def cores_ativas() -> CoresTema:
    app = QApplication.instance()
    return (
        ESCURO if app is not None and app.property("mainerp_tema") == "dark" else CLARO
    )


def aplicar_estilos(app, fonte_customizada: ConfiguracaoFonte | None = None):
    """
    Função principal para aplicar estilos (mantida para compatibilidade)
    """
    aplicar_tema_dark(app, fonte_customizada)
