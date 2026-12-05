"""Padrão visual dos PDFs do PLUMA.

Fonte, cores, cabeçalho e rodapé de página e as seções usadas pelos comprovantes e
relatórios: grade de campos, tabela, totais e texto livre. O padrão está descrito em
``docs/relatorios.md``.
"""

from __future__ import annotations

import functools
import io
import logging
import re
from collections.abc import Callable, Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from mainerp.data.money import para_centavos
from mainerp.domain.utils.contatos import formatar_telefone
from mainerp.domain.utils.documentos import formatar_documento

logger = logging.getLogger(__name__)

PASTA_FONTES = Path(__file__).resolve().parent / "fontes"
FONTE = "SourceSans3"
FONTE_NEGRITO = "SourceSans3-Bold"
FONTES_RESERVA = ("Helvetica", "Helvetica-Bold")

# Cores para impressão: texto preto, linhas cinza e um único fundo claro, usado só nas
# barras de título das seções e no cabeçalho das colunas.
COR_TEXTO = colors.black
COR_ROTULO = colors.HexColor("#333333")
COR_CONTORNO = colors.HexColor("#1F2933")
COR_GRADE = colors.HexColor("#8795A3")
COR_FUNDO_TITULO = colors.HexColor("#E6E9ED")

ESPESSURA_CONTORNO = 0.8
ESPESSURA_GRADE = 0.5
MARGEM = 10 * mm
ALTURA_CABECALHO = 22 * mm
ESPACO_SECOES = 2.5 * mm
RODAPE_LINHA = 10 * mm
RODAPE_TEXTO = 6.5 * mm

TAMANHO_TEXTO = 8
TAMANHO_TITULO_SECAO = 8.5


@functools.cache
def fontes() -> tuple[str, str]:
    """Registra a Source Sans 3 no ReportLab e devolve (normal, negrito).

    Se os arquivos faltarem ou estiverem corrompidos, os PDFs continuam sendo gerados
    com a Helvetica, e o problema fica no log.
    """
    try:
        for nome in (FONTE, FONTE_NEGRITO):
            arquivo = "SourceSans3-Regular.ttf" if nome == FONTE else f"{nome}.ttf"
            pdfmetrics.registerFont(TTFont(nome, str(PASTA_FONTES / arquivo)))
        pdfmetrics.registerFontFamily(
            FONTE,
            normal=FONTE,
            bold=FONTE_NEGRITO,
            italic=FONTE,
            boldItalic=FONTE_NEGRITO,
        )
    except Exception:
        logger.exception("Fonte dos relatórios indisponível; usando Helvetica")
        return FONTES_RESERVA
    return FONTE, FONTE_NEGRITO


def moeda_centavos(centavos: int) -> str:
    """Formato brasileiro: 123456 → "R$ 1.234,56"; negativos com sinal antes."""
    sinal = "-" if centavos < 0 else ""
    reais, resto = divmod(abs(int(centavos)), 100)
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{resto:02d}"


def moeda(valor: Decimal | float | int | str | None) -> str:
    """Formata um valor em reais (Decimal, float ou texto numérico)."""
    return moeda_centavos(para_centavos(valor))


def nome_para_arquivo(nome: str) -> str:
    """Trecho de nome de arquivo: sem caracteres inválidos, espaços como "_", até 50."""
    nome_limpo = re.sub(r'[<>:"/\\|?*]', "", nome)
    return re.sub(r"\s+", "_", nome_limpo.strip())[:50]


def data_br(valor: object) -> str:
    """Data no formato dd/mm/aaaa a partir de date, datetime ou texto ISO.

    Texto em outro formato volta como veio; ``None`` vira texto vazio.
    """
    if valor is None:
        return ""
    if isinstance(valor, date | datetime):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor).strip()
    try:
        return datetime.strptime(texto[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return texto


def descrever_periodo(data_inicio: str | None, data_fim: str | None) -> str:
    """Período de um filtro de datas (dd/mm/aaaa); datas vazias deixam o período aberto."""
    if data_inicio and data_fim:
        return f"{data_inicio} a {data_fim}"
    if data_inicio:
        return f"A partir de {data_inicio}"
    if data_fim:
        return f"Até {data_fim}"
    return "Todos"


def _texto(valor: object) -> str:
    """Texto de usuário pronto para um Paragraph (sem marcação)."""
    if valor is None:
        return ""
    return escape(str(valor)).replace("\n", "<br/>")


def _tamanho_que_cabe(
    texto: str, fonte: str, tamanho: float, largura: float, minimo: float
) -> float:
    while tamanho > minimo and pdfmetrics.stringWidth(texto, fonte, tamanho) > largura:
        tamanho -= 0.5
    return tamanho


def _cortar(texto: str, fonte: str, tamanho: float, largura: float) -> str:
    if pdfmetrics.stringWidth(texto, fonte, tamanho) <= largura:
        return texto
    while texto and pdfmetrics.stringWidth(texto + "…", fonte, tamanho) > largura:
        texto = texto[:-1]
    return texto.rstrip() + "…"


def _logo(dados: bytes | None) -> ImageReader | None:
    if not dados:
        return None
    try:
        leitor = ImageReader(io.BytesIO(dados))
        leitor.getSize()
    except Exception:
        logger.exception("Logo da empresa inválido; o PDF sai sem logo")
        return None
    return leitor


def _canvas_numerado(desenhar: Callable[[Canvas, int], None]) -> type[Canvas]:
    """Canvas que guarda as páginas e só as desenha no fim, para saber o total."""

    class CanvasNumerado(Canvas):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self._paginas: list[dict[str, Any]] = []

        def showPage(self) -> None:
            self._paginas.append(dict(self.__dict__))
            # Método interno do Canvas, ausente dos stubs: começa a página seguinte sem
            # gravar a atual, que só é desenhada em save(), quando o total é conhecido.
            getattr(self, "_startPage")()  # noqa: B009

        def save(self) -> None:
            total = len(self._paginas)
            for estado in self._paginas:
                self.__dict__.update(estado)
                desenhar(self, total)
                super().showPage()
            super().save()

    return CanvasNumerado


class ModeloPdf:
    """Documento A4 no padrão do PLUMA.

    Uso::

        modelo = ModeloPdf("Comprovante de venda", "Nº 12", empresa=Empresa.buscar())
        modelo.gerar(caminho, modelo.campos("Dados da venda", [...]), modelo.tabela(...))

    Cada método de seção devolve uma lista de flowables; ``gerar`` as junta na ordem.
    """

    def __init__(
        self,
        titulo: str,
        subtitulo: str = "",
        *,
        empresa: Any = None,
        paisagem: bool = False,
        emitido_em: datetime | None = None,
    ) -> None:
        self.titulo = titulo
        self.subtitulo = subtitulo
        self.empresa = empresa
        self.tamanho_pagina = landscape(A4) if paisagem else A4
        self.emitido_em = emitido_em or datetime.now()
        self.fonte, self.fonte_negrito = fontes()
        self.largura = self.tamanho_pagina[0] - 2 * MARGEM

        def estilo(nome: str, negrito: bool = False, **extra: Any) -> ParagraphStyle:
            atributos: dict[str, Any] = {
                "fontName": self.fonte_negrito if negrito else self.fonte,
                "fontSize": TAMANHO_TEXTO,
                "leading": TAMANHO_TEXTO + 2,
                "textColor": COR_TEXTO,
            }
            atributos.update(extra)
            return ParagraphStyle(nome, **atributos)

        self._rotulo = estilo("rotulo", textColor=COR_ROTULO)
        self._valor = estilo("valor", negrito=True, fontSize=8.5, leading=10.5)
        self._celula = estilo("celula", alignment=TA_LEFT)
        self._celula_centro = estilo("celula_centro", alignment=TA_CENTER)
        self._cabecalho = estilo("cabecalho", negrito=True, alignment=TA_CENTER)

    # Seções ---------------------------------------------------------------------------

    def _estilo(self, comandos: Iterable[tuple[Any, ...]]) -> TableStyle:
        return TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), self.fonte, TAMANHO_TEXTO),
                ("TEXTCOLOR", (0, 0), (-1, -1), COR_TEXTO),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                *comandos,
            ]
        )

    def _barra(self, titulo: str) -> Table:
        barra = Table([[titulo.upper()]], colWidths=[self.largura])
        barra.setStyle(
            self._estilo(
                [
                    (
                        "FONT",
                        (0, 0),
                        (-1, -1),
                        self.fonte_negrito,
                        TAMANHO_TITULO_SECAO,
                    ),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("BACKGROUND", (0, 0), (-1, -1), COR_FUNDO_TITULO),
                    ("BOX", (0, 0), (-1, -1), ESPESSURA_CONTORNO, COR_CONTORNO),
                ]
            )
        )
        return barra

    def _secao(self, titulo: str, conteudo: Flowable) -> list[Flowable]:
        return [KeepTogether([self._barra(titulo), conteudo]), Spacer(1, ESPACO_SECOES)]

    def campos(
        self,
        titulo: str,
        pares: Sequence[tuple[str, object]],
        *,
        colunas: int = 2,
        largura_rotulo: float = 26 * mm,
    ) -> list[Flowable]:
        """Grade de rótulo e valor (em negrito), com ``colunas`` pares por linha."""
        linhas: list[list[Any]] = []
        for inicio in range(0, len(pares), colunas):
            linha: list[Any] = []
            for rotulo, valor in pares[inicio : inicio + colunas]:
                linha += [Paragraph(_texto(rotulo), self._rotulo)]
                linha += [Paragraph(_texto(valor), self._valor)]
            linha += [""] * (2 * colunas - len(linha))
            linhas.append(linha)
        largura_valor = self.largura / colunas - largura_rotulo
        grade = Table(
            linhas or [[""] * 2 * colunas],
            colWidths=[largura_rotulo, largura_valor] * colunas,
        )
        grade.setStyle(
            self._estilo(
                [
                    ("BOX", (0, 0), (-1, -1), ESPESSURA_CONTORNO, COR_CONTORNO),
                    ("LINEBELOW", (0, 0), (-1, -2), ESPESSURA_GRADE, COR_GRADE),
                    *[
                        (
                            "LINEAFTER",
                            (2 * c + 1, 0),
                            (2 * c + 1, -1),
                            ESPESSURA_GRADE,
                            COR_GRADE,
                        )
                        for c in range(colunas - 1)
                    ],
                ]
            )
        )
        return self._secao(titulo, grade)

    def tabela(
        self,
        titulo: str,
        cabecalho: Sequence[str],
        linhas: Sequence[Sequence[object]],
        larguras: Sequence[float],
        *,
        direita: Iterable[int] = (),
        centro: Iterable[int] = (),
        total: Sequence[object] | None = None,
        vazio: str = "Nenhum registro.",
    ) -> list[Flowable]:
        """Tabela com grade; título e cabeçalho das colunas se repetem a cada página.

        ``larguras`` são proporções (por exemplo, em mm) ajustadas à largura útil.
        Colunas em ``direita`` e ``centro`` não quebram linha; as demais quebram.
        """
        direita, centro = set(direita), set(centro)
        escala = self.largura / sum(larguras)
        colunas = len(cabecalho)

        def celula(indice: int, valor: object) -> object:
            if indice in direita or indice in centro:
                return "" if valor is None else str(valor)
            return Paragraph(_texto(valor), self._celula)

        dados: list[list[Any]] = [
            [titulo.upper()] + [""] * (colunas - 1),
            [Paragraph(_texto(nome), self._cabecalho) for nome in cabecalho],
        ]
        dados += [[celula(i, v) for i, v in enumerate(linha)] for linha in linhas]
        comandos: list[tuple[Any, ...]] = [
            ("SPAN", (0, 0), (-1, 0)),
            ("FONT", (0, 0), (-1, 0), self.fonte_negrito, TAMANHO_TITULO_SECAO),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("BACKGROUND", (0, 0), (-1, 1), COR_FUNDO_TITULO),
            ("BOX", (0, 0), (-1, -1), ESPESSURA_CONTORNO, COR_CONTORNO),
            ("INNERGRID", (0, 1), (-1, -1), ESPESSURA_GRADE, COR_GRADE),
            ("LINEBELOW", (0, 0), (-1, 1), ESPESSURA_CONTORNO, COR_CONTORNO),
            *[("ALIGN", (c, 2), (c, -1), "RIGHT") for c in direita],
            *[("ALIGN", (c, 2), (c, -1), "CENTER") for c in centro],
        ]
        if not linhas:
            dados.append(
                [Paragraph(_texto(vazio), self._celula_centro)] + [""] * (colunas - 1)
            )
            comandos.append(("SPAN", (0, 2), (-1, 2)))
        if total is not None:
            dados.append(["" if v is None else str(v) for v in total])
            comandos += [
                ("FONT", (0, -1), (-1, -1), self.fonte_negrito, TAMANHO_TITULO_SECAO),
                ("LINEABOVE", (0, -1), (-1, -1), ESPESSURA_CONTORNO, COR_CONTORNO),
            ]
        grade = Table(dados, colWidths=[w * escala for w in larguras], repeatRows=2)
        grade.setStyle(self._estilo(comandos))
        return [grade, Spacer(1, ESPACO_SECOES)]

    def totais(
        self,
        titulo: str,
        pares: Sequence[tuple[str, object]],
        *,
        destacar_ultimo: bool = True,
    ) -> list[Flowable]:
        """Dois pares por linha: rótulo à esquerda e valor em negrito à direita."""
        linhas: list[list[Any]] = []
        for inicio in range(0, len(pares), 2):
            linha: list[Any] = []
            for rotulo, valor in pares[inicio : inicio + 2]:
                linha += [str(rotulo), "" if valor is None else str(valor)]
            linha += [""] * (4 - len(linha))
            linhas.append(linha)
        metade = self.largura / 2
        grade = Table(
            linhas or [[""] * 4], colWidths=[metade * 0.55, metade * 0.45] * 2
        )
        comandos: list[tuple[Any, ...]] = [
            ("BOX", (0, 0), (-1, -1), ESPESSURA_CONTORNO, COR_CONTORNO),
            ("LINEBELOW", (0, 0), (-1, -2), ESPESSURA_GRADE, COR_GRADE),
            ("LINEAFTER", (1, 0), (1, -1), ESPESSURA_GRADE, COR_GRADE),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("ALIGN", (3, 0), (3, -1), "RIGHT"),
            ("FONT", (1, 0), (1, -1), self.fonte_negrito, TAMANHO_TITULO_SECAO),
            ("FONT", (3, 0), (3, -1), self.fonte_negrito, TAMANHO_TITULO_SECAO),
        ]
        if destacar_ultimo and pares:
            linha_final, coluna = divmod(len(pares) - 1, 2)
            comandos.append(
                (
                    "FONT",
                    (2 * coluna, linha_final),
                    (2 * coluna + 1, linha_final),
                    self.fonte_negrito,
                    10,
                )
            )
        grade.setStyle(self._estilo(comandos))
        return self._secao(titulo, grade)

    def texto(self, titulo: str, conteudo: str) -> list[Flowable]:
        """Texto livre (observações) em uma caixa."""
        caixa = Table(
            [[Paragraph(_texto(conteudo), self._celula)]], colWidths=[self.largura]
        )
        caixa.setStyle(
            self._estilo(
                [
                    ("BOX", (0, 0), (-1, -1), ESPESSURA_CONTORNO, COR_CONTORNO),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return self._secao(titulo, caixa)

    def assinatura(self, rotulo: str) -> list[Flowable]:
        """Linha de assinatura centralizada, com o rótulo embaixo."""
        largura = 80 * mm
        linha = Table(
            [[""], [Paragraph(_texto(rotulo), self._celula_centro)]],
            colWidths=[largura],
            rowHeights=[14 * mm, None],
        )
        linha.setStyle(
            self._estilo(
                [("LINEBELOW", (0, 0), (0, 0), ESPESSURA_CONTORNO, COR_CONTORNO)]
            )
        )
        return [KeepTogether([Spacer(1, 4 * mm), linha])]

    # Página ---------------------------------------------------------------------------

    def _desenhar_pagina(self, c: Canvas, total: int) -> None:
        largura, altura = self.tamanho_pagina
        esquerda, direita = MARGEM, largura - MARGEM
        topo = altura - MARGEM
        base = topo - ALTURA_CABECALHO
        divisa = esquerda + (direita - esquerda) * 0.42

        c.saveState()
        c.setStrokeColor(COR_CONTORNO)
        c.setLineWidth(ESPESSURA_CONTORNO)
        c.rect(esquerda, base, direita - esquerda, ALTURA_CABECALHO)
        c.line(divisa, base, divisa, topo)
        self._desenhar_empresa(c, esquerda + 3 * mm, divisa - 2 * mm, topo, base)

        meio = (divisa + direita) / 2
        largura_titulo = direita - divisa - 4 * mm
        tamanho = _tamanho_que_cabe(
            self.titulo, self.fonte_negrito, 15, largura_titulo, 10
        )
        c.setFillColor(COR_TEXTO)
        c.setFont(self.fonte_negrito, tamanho)
        c.drawCentredString(
            meio,
            topo - 9 * mm,
            _cortar(self.titulo, self.fonte_negrito, tamanho, largura_titulo),
        )
        c.line(divisa, topo - 12.5 * mm, direita, topo - 12.5 * mm)
        if self.subtitulo:
            c.setFont(self.fonte_negrito, 10.5)
            c.drawCentredString(
                meio,
                base + 3.6 * mm,
                _cortar(self.subtitulo, self.fonte_negrito, 10.5, largura_titulo),
            )

        c.setLineWidth(ESPESSURA_GRADE)
        c.line(esquerda, RODAPE_LINHA, direita, RODAPE_LINHA)
        c.setFont(self.fonte, 7)
        c.setFillColor(COR_ROTULO)
        c.drawString(
            esquerda, RODAPE_TEXTO, f"Emitido em {self.emitido_em:%d/%m/%Y, %H:%M}"
        )
        c.drawCentredString(
            largura / 2, RODAPE_TEXTO, f"Página {c.getPageNumber()} de {total}"
        )
        c.drawRightString(direita, RODAPE_TEXTO, "PLUMA")
        c.restoreState()

    def _desenhar_empresa(
        self, c: Canvas, x: float, limite: float, topo: float, base: float
    ) -> None:
        empresa = self.empresa
        logo = _logo(getattr(empresa, "logo", None))
        if logo is not None:
            largura_logo, altura_logo = logo.getSize()
            escala = min(24 * mm / largura_logo, 14 * mm / altura_logo)
            w, h = largura_logo * escala, altura_logo * escala
            c.drawImage(logo, x, base + (ALTURA_CABECALHO - h) / 2, w, h, mask="auto")
            x += w + 3 * mm
        largura = limite - x

        nome = (getattr(empresa, "nome", "") or "").strip().upper()
        if nome:
            tamanho = _tamanho_que_cabe(nome, self.fonte_negrito, 9, largura, 7)
            c.setFillColor(COR_TEXTO)
            c.setFont(self.fonte_negrito, tamanho)
            c.drawString(
                x, topo - 6 * mm, _cortar(nome, self.fonte_negrito, tamanho, largura)
            )

        linhas: list[str] = []
        cnpj = formatar_documento(getattr(empresa, "cnpj", "") or "")
        if cnpj:
            linhas.append(f"CNPJ {cnpj}")
        endereco = (getattr(empresa, "endereco", "") or "").strip()
        if endereco:
            linhas += simpleSplit(endereco, self.fonte, 6.8, largura)[:2]
        contato = " · ".join(
            parte
            for parte in (
                formatar_telefone(getattr(empresa, "telefone", "") or ""),
                (getattr(empresa, "email", "") or "").strip(),
            )
            if parte
        )
        if contato:
            linhas.append(contato)
        c.setFillColor(COR_ROTULO)
        c.setFont(self.fonte, 6.8)
        y = topo - 10 * mm
        for linha in linhas[:4]:
            c.drawString(x, y, _cortar(linha, self.fonte, 6.8, largura))
            y -= 3 * mm

    # Geração --------------------------------------------------------------------------

    def gerar(self, destino: str | Path, *secoes: Sequence[Flowable]) -> Path:
        """Gera o PDF em ``destino`` e devolve o caminho."""
        caminho = Path(destino)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        doc = BaseDocTemplate(
            str(caminho),
            pagesize=self.tamanho_pagina,
            leftMargin=MARGEM,
            rightMargin=MARGEM,
            topMargin=MARGEM + ALTURA_CABECALHO + 3 * mm,
            bottomMargin=RODAPE_LINHA + 4 * mm,
            title=f"{self.titulo} {self.subtitulo}".strip(),
            author=(getattr(self.empresa, "nome", "") or "").strip(),
            creator="PLUMA",
        )
        quadro = Frame(
            doc.leftMargin, doc.bottomMargin, doc.width, doc.height, 0, 0, 0, 0
        )
        doc.addPageTemplates([PageTemplate("pagina", [quadro])])
        elementos: list[Flowable] = [item for secao in secoes for item in secao]
        # O espaço depois da última seção não pode abrir uma página em branco
        # quando o conteúdo termina no pé da página.
        while elementos and isinstance(elementos[-1], Spacer):
            elementos.pop()
        doc.build(elementos, canvasmaker=_canvas_numerado(self._desenhar_pagina))
        return caminho
