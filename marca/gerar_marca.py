"""Gera o kit de identidade do Pluma: ícone, símbolo, logotipos, banners e papelaria.

Uso, na raiz do projeto:

    python marca/gerar_marca.py

Os arquivos são recriados nas subpastas de ``marca/``. As cores vêm dos tokens do
aplicativo (``ABERTURA`` e ``CLARO``) e o desenho da pluma, de
``mainerp/ui/splash_pluma.py``; ao mudar um deles, rode o gerador de novo. O texto
dos logotipos vira contorno na fonte Source Sans 3 (licença OFL, já usada nos PDFs),
para os SVGs não dependerem de fonte instalada.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from PIL import Image  # noqa: E402
from PyQt6.QtCore import QByteArray, QPointF, QRectF, Qt  # noqa: E402
from PyQt6.QtGui import (  # noqa: E402
    QColor,
    QFont,
    QFontDatabase,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
)
from PyQt6.QtSvg import QSvgRenderer  # noqa: E402

from mainerp.ui.splash_pluma import SIMBOLO_SVG  # noqa: E402
from mainerp.ui.theme_tokens import ABERTURA, CLARO  # noqa: E402

PASTA = RAIZ / "marca"
FONTES = RAIZ / "mainerp" / "reports" / "fontes"

NOME = "Pluma"
LEMA = "Gestão simples para lojas e pequenos comércios"
RECURSOS = "Vendas · Condicionais · Pedidos · Estoque · Relatórios"
EMPRESA = "OTC Technology"
EMAIL_SUPORTE = "otaviox@proton.me"
PLATAFORMA = "Para Windows 10 e 11"

# Cores da marca (iguais às da tela de abertura e ao acento do tema claro)
FUNDO_INICIO = ABERTURA.fundo_inicio
FUNDO_MEIO = ABERTURA.fundo_meio
FUNDO_FIM = ABERTURA.fundo_fim
AZUL_CLARO = ABERTURA.simbolo_inicio
AZUL_MEIO = ABERTURA.simbolo_meio
AZUL = ABERTURA.simbolo_fim
TEXTO_ESCURO = CLARO.text_primary
TEXTO_SECUNDARIO = CLARO.text_secondary
TEXTO_CLARO_SECUNDARIO = ABERTURA.texto
BRANCO = "#FFFFFF"

TAMANHOS_ICO = (16, 20, 24, 32, 40, 48, 64, 128, 256)
TAMANHOS_PNG = (16, 24, 32, 48, 64, 128, 256, 512, 1024)

# Caixa ocupada pela pluma no canvas de 256 do SIMBOLO_SVG
CAIXA_SIMBOLO = QRectF(38, 25, 188, 197)


# ---------- SVG


def _miolo_simbolo(inicio: str, meio: str, fim: str, traco: str, ident: str) -> str:
    """Conteúdo do SIMBOLO_SVG (sem a tag <svg>), com as cores e o id informados."""
    svg = SIMBOLO_SVG.format(
        cor_inicio=inicio, cor_meio=meio, cor_fim=fim, cor_traco=traco
    )
    miolo = svg[svg.index(">", svg.index("<svg")) + 1 : svg.rindex("</svg>")]
    return miolo.replace("plumaBlue", ident)


def _svg(corpo: str, largura: float = 256, altura: float = 256) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{largura:g}" height="{altura:g}" '
        f'viewBox="0 0 {largura:g} {altura:g}">\n{corpo}\n</svg>\n'
    )


def _gradiente_fundo(ident: str = "fundo") -> str:
    return (
        f'<defs><linearGradient id="{ident}" x1="0" y1="1" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{FUNDO_INICIO}"/>'
        f'<stop offset=".55" stop-color="{FUNDO_MEIO}"/>'
        f'<stop offset="1" stop-color="{FUNDO_FIM}"/>'
        "</linearGradient></defs>"
    )


def simbolo_cores() -> str:
    """Pluma em gradiente azul, fundo transparente (a da tela de abertura)."""
    return _svg(_miolo_simbolo(AZUL_CLARO, AZUL_MEIO, AZUL, BRANCO, "plumaAzul"))


def simbolo_branco() -> str:
    """Pluma branca, para fundos escuros ou fotos."""
    return _svg(_miolo_simbolo(BRANCO, "#E3F0FD", "#BFDDFB", AZUL, "plumaBranca"))


def simbolo_mono(cor: str, traco: str) -> str:
    """Pluma em uma cor só, para carimbos, gravação e impressão em uma cor."""
    return _svg(_miolo_simbolo(cor, cor, cor, traco, "plumaMono"))


def icone() -> str:
    """Ícone oficial: pluma clara no ladrilho azul-escuro, cantos retos."""
    escala = 0.78
    # Centraliza a caixa da pluma no ladrilho depois da escala.
    tx = 128 - CAIXA_SIMBOLO.center().x() * escala
    ty = 128 - CAIXA_SIMBOLO.center().y() * escala
    pluma = _miolo_simbolo(BRANCO, "#E3F0FD", "#BFDDFB", AZUL, "plumaIcone")
    return _svg(
        _gradiente_fundo()
        + '<rect width="256" height="256" fill="url(#fundo)"/>'
        + f'<g transform="translate({tx:.2f} {ty:.2f}) scale({escala})">{pluma}</g>'
    )


# ---------- Texto em contorno


_FAMILIAS: list[str] = []


def _fonte(peso: QFont.Weight, tamanho: float) -> QFont:
    if not _FAMILIAS:
        for arquivo in ("SourceSans3-Bold.ttf", "SourceSans3-Regular.ttf"):
            ident = QFontDatabase.addApplicationFont(str(FONTES / arquivo))
            _FAMILIAS.extend(QFontDatabase.applicationFontFamilies(ident))
    fonte = QFont(_FAMILIAS[0] if _FAMILIAS else "Source Sans 3")
    fonte.setPixelSize(round(tamanho))
    fonte.setWeight(peso)
    return fonte


def _contorno(texto: str, fonte: QFont) -> QPainterPath:
    caminho = QPainterPath()
    caminho.addText(QPointF(0, 0), fonte, texto)
    return caminho


def _caminho_svg(caminho: QPainterPath, dx: float, dy: float) -> str:
    """Atributo d de um QPainterPath deslocado (curvas cúbicas preservadas)."""
    partes: list[str] = []
    i = 0
    total = caminho.elementCount()
    while i < total:
        e = caminho.elementAt(i)
        x, y = e.x + dx, e.y + dy
        if e.type == QPainterPath.ElementType.MoveToElement:
            partes.append(f"M{x:.2f} {y:.2f}")
        elif e.type == QPainterPath.ElementType.LineToElement:
            partes.append(f"L{x:.2f} {y:.2f}")
        elif e.type == QPainterPath.ElementType.CurveToElement:
            c2 = caminho.elementAt(i + 1)
            fim = caminho.elementAt(i + 2)
            partes.append(
                f"C{x:.2f} {y:.2f} {c2.x + dx:.2f} {c2.y + dy:.2f} "
                f"{fim.x + dx:.2f} {fim.y + dy:.2f}"
            )
            i += 2
        i += 1
    return " ".join(partes) + " Z"


@dataclass
class Logotipo:
    svg: str
    largura: float
    altura: float


def logotipo(horizontal: bool, cor_nome: str, simbolo: str) -> Logotipo:
    """Símbolo e o nome "Pluma"; ``simbolo`` é o miolo da pluma já colorido."""
    nome = _contorno(NOME, _fonte(QFont.Weight.Bold, 200))
    caixa = nome.boundingRect()
    margem = 24.0
    if horizontal:
        lado = caixa.height() * 1.2  # símbolo um pouco maior que a altura do nome
        escala = lado / CAIXA_SIMBOLO.height()
        largura_simbolo = CAIXA_SIMBOLO.width() * escala
        altura = lado + 2 * margem
        x_nome = margem + largura_simbolo + caixa.height() * 0.28
        largura = x_nome + caixa.width() + margem
        sx = margem - CAIXA_SIMBOLO.left() * escala
        sy = margem - CAIXA_SIMBOLO.top() * escala
        dx = x_nome - caixa.left()
        dy = altura / 2 - caixa.center().y()
    else:
        lado = caixa.height() * 1.6
        escala = lado / CAIXA_SIMBOLO.height()
        largura_simbolo = CAIXA_SIMBOLO.width() * escala
        espaco = caixa.height() * 0.25
        largura = max(largura_simbolo, caixa.width()) + 2 * margem
        altura = margem + lado + espaco + caixa.height() + margem
        sx = largura / 2 - CAIXA_SIMBOLO.center().x() * escala
        sy = margem - CAIXA_SIMBOLO.top() * escala
        dx = largura / 2 - caixa.center().x()
        dy = margem + lado + espaco - caixa.top()
    corpo = (
        f'<g transform="translate({sx:.2f} {sy:.2f}) scale({escala:.4f})">'
        f"{simbolo}</g>"
        f'<path fill="{cor_nome}" d="{_caminho_svg(nome, dx, dy)}"/>'
    )
    return Logotipo(_svg(corpo, round(largura), round(altura)), largura, altura)


# ---------- Rasterização


def renderizar(svg: str, largura: int, altura: int | None = None) -> QImage:
    imagem = QImage(largura, altura or largura, QImage.Format.Format_ARGB32)
    imagem.fill(Qt.GlobalColor.transparent)
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(p)
    p.end()
    return imagem


def _para_pil(imagem: QImage) -> Image.Image:
    rgba = imagem.convertToFormat(QImage.Format.Format_RGBA8888)
    dados = rgba.constBits()
    if dados is None:
        raise RuntimeError("Imagem sem dados.")
    conteudo = dados.asstring(rgba.sizeInBytes())
    return Image.frombuffer(
        "RGBA", (rgba.width(), rgba.height()), conteudo, "raw", "RGBA", 0, 1
    )


def _gravar_svg(caminho: Path, svg: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(svg, encoding="utf-8")


def _gravar_png(caminho: Path, imagem: QImage) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if not imagem.save(str(caminho)):
        raise RuntimeError(f"Falha ao gravar {caminho}")


# ---------- Composições (banners e papelaria)


def _fundo_marca(p: QPainter, largura: int, altura: int) -> None:
    gradiente = QLinearGradient(0, altura, largura, 0)
    gradiente.setColorAt(0, QColor(FUNDO_INICIO))
    gradiente.setColorAt(0.55, QColor(FUNDO_MEIO))
    gradiente.setColorAt(1, QColor(FUNDO_FIM))
    p.fillRect(0, 0, largura, altura, gradiente)


def _texto(
    p: QPainter,
    x: float,
    y: float,
    texto: str,
    tamanho: float,
    cor: str,
    peso: QFont.Weight = QFont.Weight.Normal,
    alinhar: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft,
) -> None:
    """Texto com a linha de base em ``y``; ``x`` é a esquerda, o centro ou a direita."""
    caminho = _contorno(texto, _fonte(peso, tamanho))
    largura = caminho.boundingRect().right()
    if alinhar == Qt.AlignmentFlag.AlignHCenter:
        x -= largura / 2
    elif alinhar == Qt.AlignmentFlag.AlignRight:
        x -= largura
    p.save()
    p.translate(x, y)
    p.fillPath(caminho, QColor(cor))
    p.restore()


def _desenhar_svg(p: QPainter, svg: str, rect: QRectF) -> None:
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(p, rect)


def _logo_em(
    p: QPainter, logo: Logotipo, x: float, y: float, altura: float, centro: bool = False
) -> float:
    """Desenha o logotipo com a altura pedida; devolve a largura usada."""
    largura = logo.largura * altura / logo.altura
    if centro:
        x -= largura / 2
    _desenhar_svg(p, logo.svg, QRectF(x, y, largura, altura))
    return largura


def composicao(
    largura: int, altura: int, desenhar: Callable[[QPainter, int, int], None]
) -> QImage:
    imagem = QImage(largura, altura, QImage.Format.Format_ARGB32)
    imagem.fill(QColor(BRANCO))
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    desenhar(p, largura, altura)
    p.end()
    return imagem


def _faixa_acento(p: QPainter, y: float, largura: float, x: float = 0) -> None:
    gradiente = QLinearGradient(x, 0, x + largura, 0)
    gradiente.setColorAt(0, QColor(AZUL))
    gradiente.setColorAt(1, QColor(AZUL_CLARO))
    p.fillRect(QRectF(x, y, largura, 4), gradiente)


def gerar_banners(logo_fundo_escuro: Logotipo, icone_svg: str) -> list[Path]:
    pasta = PASTA / "banners"
    gerados: list[Path] = []

    def social(p: QPainter, w: int, h: int) -> None:
        _fundo_marca(p, w, h)
        _logo_em(p, logo_fundo_escuro, w / 2, h * 0.22, h * 0.36, centro=True)
        _texto(p, w / 2, h * 0.70, LEMA, h * 0.055, BRANCO, alinhar=_CENTRO)
        _texto(
            p,
            w / 2,
            h * 0.80,
            RECURSOS,
            h * 0.036,
            TEXTO_CLARO_SECUNDARIO,
            alinhar=_CENTRO,
        )
        _faixa_acento(p, h - 4, w)

    def cabecalho_readme(p: QPainter, w: int, h: int) -> None:
        _fundo_marca(p, w, h)
        usado = _logo_em(p, logo_fundo_escuro, 64, h * 0.25, h * 0.50)
        x = 64 + usado + 48
        _texto(p, x, h * 0.48, LEMA, h * 0.08, BRANCO)
        _texto(p, x, h * 0.65, RECURSOS, h * 0.055, TEXTO_CLARO_SECUNDARIO)
        _faixa_acento(p, h - 4, w)

    def instalador(p: QPainter, w: int, h: int) -> None:
        _fundo_marca(p, w, h)
        usado = _logo_em(p, logo_fundo_escuro, 28, h * 0.2, h * 0.6)
        _texto(
            p,
            w - 28,
            h * 0.58,
            PLATAFORMA,
            h * 0.13,
            TEXTO_CLARO_SECUNDARIO,
            alinhar=_DIREITA,
        )
        del usado

    def perfil(p: QPainter, w: int, h: int) -> None:
        _desenhar_svg(p, icone_svg, QRectF(0, 0, w, h))

    def post(p: QPainter, w: int, h: int) -> None:
        _fundo_marca(p, w, h)
        _logo_em(p, logo_fundo_escuro, w / 2, h * 0.30, h * 0.24, centro=True)
        _texto(
            p, w / 2, h * 0.66, "Gestão simples para", h * 0.05, BRANCO, alinhar=_CENTRO
        )
        _texto(
            p,
            w / 2,
            h * 0.725,
            "lojas e pequenos comércios",
            h * 0.05,
            BRANCO,
            alinhar=_CENTRO,
        )
        _texto(
            p,
            w / 2,
            h * 0.86,
            RECURSOS,
            h * 0.026,
            TEXTO_CLARO_SECUNDARIO,
            alinhar=_CENTRO,
        )
        _faixa_acento(p, h - 6, w)

    def capa(p: QPainter, w: int, h: int) -> None:
        _fundo_marca(p, w, h)
        # O canto esquerdo fica livre para a foto de perfil das redes.
        x = w * 0.30
        usado = _logo_em(p, logo_fundo_escuro, x, h * 0.24, h * 0.40)
        del usado
        _texto(p, x, h * 0.80, LEMA, h * 0.075, TEXTO_CLARO_SECUNDARIO)
        _faixa_acento(p, h - 4, w)

    for nome, w, h, desenhar in (
        ("github-social-1280x640.png", 1280, 640, social),
        ("readme-cabecalho-1280x320.png", 1280, 320, cabecalho_readme),
        ("instalador-topo-640x120.png", 640, 120, instalador),
        ("redes-perfil-400x400.png", 400, 400, perfil),
        ("redes-post-1080x1080.png", 1080, 1080, post),
        ("redes-capa-1584x396.png", 1584, 396, capa),
    ):
        caminho = pasta / nome
        _gravar_png(caminho, composicao(w, h, desenhar))
        gerados.append(caminho)
    return gerados


_CENTRO = Qt.AlignmentFlag.AlignHCenter
_DIREITA = Qt.AlignmentFlag.AlignRight


def gerar_papelaria(
    logo_fundo_escuro: Logotipo, logo_fundo_claro: Logotipo
) -> list[Path]:
    """Modelos com campos a preencher (nome, cargo, telefone) entre colchetes."""
    pasta = PASTA / "papelaria"
    gerados: list[Path] = []

    def assinatura(p: QPainter, w: int, h: int) -> None:
        usado = _logo_em(p, logo_fundo_claro, 8, h * 0.18, h * 0.64)
        x = 8 + usado + 28
        p.fillRect(QRectF(x - 16, h * 0.18, 2, h * 0.64), QColor(AZUL_CLARO))
        _texto(p, x, h * 0.36, "[Seu nome]", h * 0.15, TEXTO_ESCURO, QFont.Weight.Bold)
        _texto(p, x, h * 0.54, f"[Cargo] · {EMPRESA}", h * 0.11, TEXTO_SECUNDARIO)
        _texto(p, x, h * 0.72, f"{EMAIL_SUPORTE} · [telefone]", h * 0.11, AZUL)

    def cabecalho(p: QPainter, w: int, h: int) -> None:
        # A4 a 300 dpi: 2480 px de largura; a faixa ocupa cerca de 3 cm.
        _logo_em(p, logo_fundo_claro, 177, h * 0.22, h * 0.50)
        _texto(
            p,
            w - 177,
            h * 0.45,
            EMPRESA,
            h * 0.13,
            TEXTO_ESCURO,
            QFont.Weight.Bold,
            _DIREITA,
        )
        _texto(
            p,
            w - 177,
            h * 0.64,
            EMAIL_SUPORTE,
            h * 0.10,
            TEXTO_SECUNDARIO,
            alinhar=_DIREITA,
        )
        _faixa_acento(p, h - 14, w - 354, 177)

    def rodape(p: QPainter, w: int, h: int) -> None:
        p.fillRect(QRectF(177, 10, w - 354, 2), QColor("#C9D3DE"))
        _texto(
            p,
            w / 2,
            h * 0.62,
            f"{NOME} · {LEMA} · {EMPRESA}",
            h * 0.22,
            TEXTO_SECUNDARIO,
            alinhar=_CENTRO,
        )

    def cartao_frente(p: QPainter, w: int, h: int) -> None:
        _fundo_marca(p, w, h)
        _logo_em(p, logo_fundo_escuro, w / 2, h * 0.28, h * 0.32, centro=True)
        _texto(
            p, w / 2, h * 0.76, LEMA, h * 0.05, TEXTO_CLARO_SECUNDARIO, alinhar=_CENTRO
        )

    def cartao_verso(p: QPainter, w: int, h: int) -> None:
        _texto(
            p, 80, h * 0.30, "[Seu nome]", h * 0.085, TEXTO_ESCURO, QFont.Weight.Bold
        )
        _texto(p, 80, h * 0.40, f"[Cargo] · {EMPRESA}", h * 0.055, TEXTO_SECUNDARIO)
        _faixa_acento(p, h * 0.48, 220, 80)
        _texto(p, 80, h * 0.64, "[telefone]", h * 0.055, TEXTO_ESCURO)
        _texto(p, 80, h * 0.74, EMAIL_SUPORTE, h * 0.055, AZUL)
        _logo_em(
            p,
            logo_fundo_claro,
            w - 80 - h * 0.22 * logo_fundo_claro.largura / logo_fundo_claro.altura,
            h * 0.70,
            h * 0.22,
        )

    for nome, w, h, desenhar in (
        ("assinatura-email-600x150.png", 600, 150, assinatura),
        ("documento-cabecalho-a4-2480x354.png", 2480, 354, cabecalho),
        ("documento-rodape-a4-2480x120.png", 2480, 120, rodape),
        ("cartao-frente-1050x600.png", 1050, 600, cartao_frente),
        ("cartao-verso-1050x600.png", 1050, 600, cartao_verso),
    ):
        caminho = pasta / nome
        _gravar_png(caminho, composicao(w, h, desenhar))
        gerados.append(caminho)

    html = PASTA / "papelaria" / "assinatura-email.html"
    html.write_text(_ASSINATURA_HTML, encoding="utf-8")
    gerados.append(html)
    return gerados


_ASSINATURA_HTML = f"""<!-- Assinatura de e-mail do {NOME}: troque os campos entre colchetes.
     A imagem precisa estar publicada (por exemplo, no repositório) para aparecer
     no e-mail; ajuste o endereço em src. -->
<table cellpadding="0" cellspacing="0" style="font-family: Arial, sans-serif;">
  <tr>
    <td style="padding-right: 14px; border-right: 2px solid {AZUL_CLARO};">
      <img src="logotipo-horizontal-claro.png" alt="{NOME}" height="44">
    </td>
    <td style="padding-left: 14px;">
      <div style="font-size: 15px; font-weight: bold; color: {TEXTO_ESCURO};">[Seu nome]</div>
      <div style="font-size: 12px; color: {TEXTO_SECUNDARIO};">[Cargo] · {EMPRESA}</div>
      <div style="font-size: 12px;">
        <a href="mailto:{EMAIL_SUPORTE}" style="color: {AZUL};">{EMAIL_SUPORTE}</a>
        · [telefone]
      </div>
    </td>
  </tr>
</table>
"""


# ---------- Principal


def gerar_icone() -> list[Path]:
    pasta = PASTA / "icone"
    svg = icone()
    gerados = [pasta / "icone.svg"]
    _gravar_svg(gerados[0], svg)
    for tamanho in TAMANHOS_PNG:
        caminho = pasta / f"icone-{tamanho}.png"
        _gravar_png(caminho, renderizar(svg, tamanho))
        gerados.append(caminho)
    # Cada tamanho do .ico é desenhado no próprio tamanho (nítido em 16 e 32 px).
    imagens = [_para_pil(renderizar(svg, t)) for t in TAMANHOS_ICO]
    ico = pasta / "icon.ico"
    imagens[-1].save(
        ico,
        format="ICO",
        sizes=[(t, t) for t in TAMANHOS_ICO],
        append_images=imagens[:-1],
    )
    gerados.append(ico)
    return gerados


def gerar_simbolo() -> list[Path]:
    pasta = PASTA / "simbolo"
    gerados: list[Path] = []
    for nome, svg in (
        ("simbolo-cores", simbolo_cores()),
        ("simbolo-branco", simbolo_branco()),
        ("simbolo-mono-escuro", simbolo_mono(TEXTO_ESCURO, BRANCO)),
        ("simbolo-mono-branco", simbolo_mono(BRANCO, FUNDO_MEIO)),
    ):
        _gravar_svg(pasta / f"{nome}.svg", svg)
        _gravar_png(pasta / f"{nome}-512.png", renderizar(svg, 512))
        gerados += [pasta / f"{nome}.svg", pasta / f"{nome}-512.png"]
    return gerados


def gerar_logotipos() -> tuple[list[Path], Logotipo, Logotipo]:
    pasta = PASTA / "logotipo"
    cores = _miolo_simbolo(AZUL_CLARO, AZUL_MEIO, AZUL, BRANCO, "plumaAzul")
    branco = _miolo_simbolo(BRANCO, "#E3F0FD", "#BFDDFB", AZUL, "plumaBranca")
    mono_escuro = _miolo_simbolo(TEXTO_ESCURO, TEXTO_ESCURO, TEXTO_ESCURO, BRANCO, "m1")
    mono_branco = _miolo_simbolo(BRANCO, BRANCO, BRANCO, FUNDO_MEIO, "m2")
    variacoes: Sequence[tuple[str, bool, str, str]] = (
        # "claro": para fundo claro (nome escuro); "escuro": para fundo escuro.
        ("logotipo-horizontal-claro", True, TEXTO_ESCURO, cores),
        ("logotipo-horizontal-escuro", True, BRANCO, branco),
        ("logotipo-vertical-claro", False, TEXTO_ESCURO, cores),
        ("logotipo-vertical-escuro", False, BRANCO, branco),
        ("logotipo-horizontal-mono-escuro", True, TEXTO_ESCURO, mono_escuro),
        ("logotipo-horizontal-mono-branco", True, BRANCO, mono_branco),
    )
    gerados: list[Path] = []
    logos: dict[str, Logotipo] = {}
    for nome, horizontal, cor, simbolo in variacoes:
        logo = logotipo(horizontal, cor, simbolo)
        logos[nome] = logo
        _gravar_svg(pasta / f"{nome}.svg", logo.svg)
        altura = 240
        largura = round(logo.largura * altura / logo.altura)
        _gravar_png(pasta / f"{nome}.png", renderizar(logo.svg, largura, altura))
        gerados += [pasta / f"{nome}.svg", pasta / f"{nome}.png"]
    return (
        gerados,
        logos["logotipo-horizontal-escuro"],
        logos["logotipo-horizontal-claro"],
    )


def main() -> None:
    gerados = gerar_icone() + gerar_simbolo()
    logos, logo_para_escuro, logo_para_claro = gerar_logotipos()
    gerados += logos
    gerados += gerar_banners(logo_para_escuro, icone())
    gerados += gerar_papelaria(logo_para_escuro, logo_para_claro)
    # A assinatura em HTML usa o logotipo horizontal claro ao lado dela.
    origem = PASTA / "logotipo" / "logotipo-horizontal-claro.png"
    destino = PASTA / "papelaria" / "logotipo-horizontal-claro.png"
    destino.write_bytes(origem.read_bytes())
    gerados.append(destino)
    for caminho in gerados:
        print(caminho.relative_to(RAIZ).as_posix())
    print(f"{len(gerados)} arquivos gerados.")


if __name__ == "__main__":
    # A aplicação precisa viver até o fim (fontes e renderização do Qt).
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    main()
