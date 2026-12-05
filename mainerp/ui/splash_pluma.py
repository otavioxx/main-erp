"""Splash de inicialização com a identidade Pluma e barra de progresso.

Segue docs/identidade_visual.md: é uma das duas telas de abertura (com a janela de
atualização do launcher) que usam gradiente, iguais nos dois temas, com as cores de
`ABERTURA` (theme_tokens.py). O símbolo é o pluma-simbolo.svg embutido neste módulo
e desenhado com QSvgRenderer; assim ele não depende de arquivos extras no pacote da
release.

O percentual exibido é sempre informado por quem chama (etapas realmente
concluídas): a splash não simula avanço.
"""

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication, QSplashScreen

from mainerp.ui.theme_tokens import ABERTURA, DIMENSOES, CoresAbertura, CoresTema

# pluma-simbolo.svg (canvas 256x256; símbolo ocupa x 38..226 e y 25..222)
# As cores são preenchidas dinamicamente pelos tokens do tema ativo.
SIMBOLO_SVG = """\
<svg xmlns="http://www.w3.org/2000/svg"
     width="256" height="256" viewBox="0 0 256 256">
    <g transform="translate(22 18) scale(1.35)">
        <defs>
            <linearGradient id="plumaBlue" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stop-color="{cor_inicio}"/>
                <stop offset="52%" stop-color="{cor_meio}"/>
                <stop offset="100%" stop-color="{cor_fim}"/>
            </linearGradient>
        </defs>
        <g fill="url(#plumaBlue)">
            <path d="M16 105 C31 52 78 18 151 5 C143 36 126 58 101 73 C76 89 47 99 16 105 Z"/>
            <path d="M16 105 C47 91 82 77 111 56 C103 88 77 112 42 126 C30 132 20 140 12 151 C12 135 13 119 16 105 Z"/>
        </g>
        <path
            d="M17 105 C52 91 92 72 133 31"
            fill="none"
            stroke="{cor_traco}"
            stroke-width="3.5"
            stroke-linecap="round"
            opacity=".9"
        />
    </g>
</svg>
"""

SVG_CANVAS = 256.0
SVG_CAIXA_X = (38.0, 226.0)
SVG_CAIXA_Y = (25.0, 222.0)

LARGURA, ALTURA = 450, 300
LARGURA_SIMBOLO = 56.0
TOPO_SIMBOLO = 92.0
TAMANHO_MARCA = 44
LARGURA_BARRA = 280
ALTURA_BARRA = 2
TOPO_BARRA = 196
PARADA_MEIO_FUNDO = 0.55


def _criar_svg(cores: CoresTema) -> bytes:
    """Gera o SVG utilizando exclusivamente as cores do tema ativo."""
    svg = SIMBOLO_SVG.format(
        cor_inicio=cores.accent_text,
        cor_meio=cores.accent,
        cor_fim=cores.accent_hover,
        cor_traco=cores.text_primary,
    )
    return svg.encode("utf-8")


def pixmap_simbolo_navegacao(cores: CoresTema, tamanho: int, escala: float) -> QPixmap:
    """Símbolo Pluma para a barra lateral, que é escura nos dois temas.

    Usa as cores da navegação e recorta o desenho à área do símbolo.
    """
    svg = SIMBOLO_SVG.format(
        cor_inicio=cores.nav_indicator,
        cor_meio=cores.nav_indicator,
        cor_fim=cores.nav_text,
        cor_traco=cores.nav_bg,
    )
    return _pixmap_recortado(svg.encode("utf-8"), tamanho, escala)


def pixmap_simbolo(cores: CoresTema, tamanho: int, escala: float) -> QPixmap:
    """Símbolo Pluma nas cores da splash, recortado à área do desenho.

    Para superfícies do tema (claras no tema claro, escuras no escuro), como o
    cabeçalho da tela Sobre.
    """
    return _pixmap_recortado(_criar_svg(cores), tamanho, escala)


def _svg_abertura(cores: CoresAbertura) -> bytes:
    """Símbolo em azul sobre o fundo escuro das telas de abertura."""
    svg = SIMBOLO_SVG.format(
        cor_inicio=cores.simbolo_inicio,
        cor_meio=cores.simbolo_meio,
        cor_fim=cores.simbolo_fim,
        cor_traco=cores.fundo_inicio,
    )
    return svg.encode("utf-8")


def gradiente_fundo(
    largura: float, altura: float, cores: CoresAbertura
) -> QLinearGradient:
    """Fundo das telas de abertura: do canto inferior esquerdo ao superior direito."""
    gradiente = QLinearGradient(0, altura, largura, 0)
    gradiente.setColorAt(0, QColor(cores.fundo_inicio))
    gradiente.setColorAt(PARADA_MEIO_FUNDO, QColor(cores.fundo_meio))
    gradiente.setColorAt(1, QColor(cores.fundo_fim))
    return gradiente


def _pixmap_recortado(svg: bytes, tamanho: int, escala: float) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg))
    largura = SVG_CAIXA_X[1] - SVG_CAIXA_X[0]
    altura = SVG_CAIXA_Y[1] - SVG_CAIXA_Y[0]
    renderer.setViewBox(QRectF(SVG_CAIXA_X[0], SVG_CAIXA_Y[0], largura, altura))
    renderer.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
    pixmap = QPixmap(round(tamanho * escala), round(tamanho * escala))
    pixmap.setDevicePixelRatio(escala)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, tamanho, tamanho))
    painter.end()
    return pixmap


class PlumaSplash(QSplashScreen):
    """Splash com símbolo, nome, barra de progresso, etapa, percentual e versão."""

    def __init__(
        self,
        *,
        fonte_familia: str = DIMENSOES.fonte_familia,
        rodape: str = "",
    ):
        self._cores = ABERTURA
        self._fonte = fonte_familia
        self._rodape = rodape
        self._percentual = 0.0
        self._mensagem = ""
        self._svg = QSvgRenderer(QByteArray(_svg_abertura(self._cores)))

        tela = QApplication.primaryScreen()
        self._escala = tela.devicePixelRatio() if tela is not None else 1.0
        super().__init__(self._montar_pixmap())

    @property
    def percentual(self) -> float:
        return self._percentual

    def atualizar(self, mensagem: str, percentual: float | None = None):
        """Atualiza a mensagem e, se informado, o percentual concluído (0 a 100).

        Sem percentual, a barra permanece onde está. Ela nunca retrocede.
        """
        if percentual is not None:
            self._percentual = max(
                self._percentual,
                min(100.0, float(percentual)),
            )

        self._mensagem = mensagem
        self.setPixmap(self._montar_pixmap())

    def _fonte_px(
        self,
        tamanho: int,
        peso=QFont.Weight.Normal,
        espaco: float = 0.0,
    ):
        fonte = QFont(self._fonte)
        fonte.setPixelSize(tamanho)
        fonte.setWeight(peso)

        if espaco:
            fonte.setLetterSpacing(
                QFont.SpacingType.AbsoluteSpacing,
                espaco,
            )

        return fonte

    def _desenhar_marca(self, p: QPainter):
        """Símbolo e nome lado a lado, centralizados juntos na largura."""
        largura_svg = SVG_CAIXA_X[1] - SVG_CAIXA_X[0]
        altura_simbolo = (
            LARGURA_SIMBOLO * (SVG_CAIXA_Y[1] - SVG_CAIXA_Y[0]) / largura_svg
        )

        fonte = self._fonte_px(TAMANHO_MARCA, QFont.Weight.DemiBold)
        p.setFont(fonte)
        largura_nome = p.fontMetrics().horizontalAdvance("Pluma")
        intervalo = LARGURA_SIMBOLO / 4
        x = (LARGURA - (LARGURA_SIMBOLO + intervalo + largura_nome)) / 2

        escala = LARGURA_SIMBOLO / largura_svg
        alvo = QRectF(
            x - SVG_CAIXA_X[0] * escala,
            TOPO_SIMBOLO - SVG_CAIXA_Y[0] * escala,
            SVG_CANVAS * escala,
            SVG_CANVAS * escala,
        )
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._svg.render(p, alvo)
        # Formas retas do restante da splash ficam nítidas, sem suavização.
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        p.setPen(QColor(self._cores.marca))
        p.drawText(
            QRectF(
                x + LARGURA_SIMBOLO + intervalo,
                TOPO_SIMBOLO,
                largura_nome + 4,
                altura_simbolo,
            ),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Pluma",
        )

    def _montar_pixmap(self) -> QPixmap:
        cores = self._cores

        pixmap = QPixmap(
            round(LARGURA * self._escala),
            round(ALTURA * self._escala),
        )
        pixmap.setDevicePixelRatio(self._escala)

        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.fillRect(
            QRectF(0, 0, LARGURA, ALTURA), gradiente_fundo(LARGURA, ALTURA, cores)
        )

        self._desenhar_marca(p)

        # Barra fina: trilho sólido e preenchimento em gradiente (escuro → claro).
        x = (LARGURA - LARGURA_BARRA) / 2
        p.fillRect(
            QRectF(x, TOPO_BARRA, LARGURA_BARRA, ALTURA_BARRA),
            QColor(cores.trilho),
        )
        preenchido = LARGURA_BARRA * self._percentual / 100.0
        if preenchido > 0:
            gradiente = QLinearGradient(x, 0, x + LARGURA_BARRA, 0)
            gradiente.setColorAt(0, QColor(cores.barra_inicio))
            gradiente.setColorAt(1, QColor(cores.barra_fim))
            p.fillRect(QRectF(x, TOPO_BARRA, preenchido, ALTURA_BARRA), gradiente)

        # Mensagem da etapa (esquerda) e percentual (direita).
        largura_pct = 44
        largura_msg = LARGURA_BARRA - largura_pct
        p.setPen(QColor(cores.texto))
        p.setFont(self._fonte_px(10))
        texto = p.fontMetrics().elidedText(
            self._mensagem,
            Qt.TextElideMode.ElideRight,
            largura_msg,
        )
        p.drawText(
            QRectF(x, TOPO_BARRA + 10, largura_msg, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            texto,
        )

        p.setPen(QColor(cores.percentual))
        p.setFont(self._fonte_px(10, QFont.Weight.DemiBold))
        p.drawText(
            QRectF(x + largura_msg, TOPO_BARRA + 10, largura_pct, 18),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"{round(self._percentual)}%",
        )

        if self._rodape:
            p.setPen(QColor(cores.versao))
            p.setFont(self._fonte_px(9))
            p.drawText(
                QRectF(0, ALTURA - 26, LARGURA, 16),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                self._rodape,
            )

        p.end()
        return pixmap
