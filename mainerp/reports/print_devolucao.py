"""Comprovante de devolução em PDF."""

import io
import logging
import os
from datetime import datetime
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from mainerp.core.exceptions import ErroERP
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.empresa import Empresa
from mainerp.data.money import de_centavos
from mainerp.domain.utils.helpers import formatar_data, formatar_moeda

logger = logging.getLogger(__name__)

AZUL = colors.HexColor("#366092")
CINZA_CLARO = colors.HexColor("#F8F8F8")


def _moeda(centavos) -> str:
    return formatar_moeda(float(de_centavos(centavos or 0)))


def _data(valor) -> str:
    return formatar_data(str(valor or "")[:10], "%Y-%m-%d", "%d/%m/%Y")


class PrintDevolucao:
    @staticmethod
    def gerar_comprovante(devolucao_id, pasta_destino="relatorios"):
        try:
            dados = Devolucao.dados_comprovante(devolucao_id)
            empresa = Empresa.buscar()
            os.makedirs(pasta_destino, exist_ok=True)
            carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(
                pasta_destino, f"comprovante_devolucao_{dados['id']}_{carimbo}.pdf"
            )
            doc = SimpleDocTemplate(
                filename,
                pagesize=A4,
                rightMargin=15 * mm,
                leftMargin=15 * mm,
                topMargin=15 * mm,
                bottomMargin=15 * mm,
            )
            styles = getSampleStyleSheet()
            estilo_empresa = ParagraphStyle(
                "Empresa",
                parent=styles["Heading1"],
                fontSize=16,
                spaceAfter=6,
                alignment=TA_CENTER,
            )
            estilo_titulo = ParagraphStyle(
                "Titulo",
                parent=styles["Heading2"],
                fontSize=14,
                spaceAfter=12,
                alignment=TA_CENTER,
                textColor=AZUL,
            )
            estilo_subtitulo = ParagraphStyle(
                "Subtitulo",
                parent=styles["Heading3"],
                fontSize=12,
                spaceAfter=6,
                alignment=TA_LEFT,
            )
            estilo_normal = ParagraphStyle(
                "Normal", parent=styles["Normal"], fontSize=10, spaceAfter=6
            )
            estilo_rodape = ParagraphStyle(
                "Rodape",
                parent=styles["Normal"],
                fontSize=8,
                alignment=TA_CENTER,
                textColor=colors.grey,
            )

            elements = []
            logo_bytes = getattr(empresa, "logo", None)
            if logo_bytes:
                try:
                    imagem = PILImage.open(io.BytesIO(logo_bytes))
                    imagem.thumbnail((80, 80))
                    logo_png = io.BytesIO()
                    imagem.save(logo_png, format="PNG")
                    logo_png.seek(0)
                    logo = Image(logo_png, width=60, height=60)
                    logo.hAlign = "CENTER"
                    elements.extend([logo, Spacer(1, 5 * mm)])
                except Exception:
                    logger.exception("Erro ao processar logo do comprovante")
            if getattr(empresa, "nome", ""):
                elements.append(Paragraph(escape(empresa.nome.upper()), estilo_empresa))
            if getattr(empresa, "cnpj", ""):
                elements.append(
                    Paragraph(f"CNPJ: {escape(empresa.cnpj)}", estilo_normal)
                )
            contato = [
                valor
                for valor in (
                    getattr(empresa, "endereco", ""),
                    f"Tel: {empresa.telefone}"
                    if getattr(empresa, "telefone", "")
                    else "",
                    getattr(empresa, "email", ""),
                )
                if valor
            ]
            if contato:
                elements.append(Paragraph(escape(" | ".join(contato)), estilo_normal))
            elements.append(Spacer(1, 8 * mm))
            elements.append(
                Paragraph(f"COMPROVANTE DE DEVOLUÇÃO - Nº {dados['id']}", estilo_titulo)
            )

            cabecalho = Table(
                [
                    ["Devolução Nº:", str(dados["id"])],
                    ["Data da devolução:", _data(dados["data_devolucao"])],
                    ["Venda Nº:", str(dados["venda_id"])],
                    ["Data da venda:", _data(dados["data_venda"])],
                    ["Cliente:", dados["cliente_nome"] or "Não informado"],
                    ["CPF/CNPJ:", dados["cpf_cnpj"] or "Não informado"],
                ],
                colWidths=[50 * mm, 130 * mm],
            )
            cabecalho.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 10),
                        ("PADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            elements.extend([cabecalho, Spacer(1, 8 * mm)])

            elements.append(Paragraph("ITENS DEVOLVIDOS", estilo_subtitulo))
            linhas_itens = [["Produto", "Quantidade", "Valor"]] + [
                [Paragraph(escape(nome), estilo_normal), str(quantidade), _moeda(valor)]
                for nome, quantidade, valor in dados["itens"]
            ]
            tabela_itens = Table(linhas_itens, colWidths=[110 * mm, 30 * mm, 40 * mm])
            tabela_itens.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("FONTSIZE", (0, 0), (-1, -1), 10),
                        ("PADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.white, CINZA_CLARO],
                        ),
                    ]
                )
            )
            elements.extend([tabela_itens, Spacer(1, 8 * mm)])

            elements.append(Paragraph("RESSARCIMENTO", estilo_subtitulo))
            resumo = [
                ["Valor devolvido", _moeda(dados["valor_total_centavos"])],
                ["Abatido de parcelas", _moeda(dados["valor_abatido_centavos"])],
                ["Valor ressarcido", _moeda(dados["valor_ressarcido_centavos"])],
                ["Forma de ressarcimento", dados["forma_ressarcimento"] or "-"],
            ]
            vale_id = dados.get("vale_id")
            if vale_id:
                resumo.append(["Vale-troca", f"Nº {vale_id}"])
                valor_vale = dados.get("valor_vale_centavos") or 0
                forma = dados["forma_ressarcimento"]
                if forma and forma != "Vale-troca":
                    resumo[3] = ["Forma de ressarcimento", f"Vale-troca + {forma}"]
                    resumo.extend(
                        [
                            ["Em vale-troca", _moeda(valor_vale)],
                            [
                                f"Em {forma}",
                                _moeda(dados["valor_ressarcido_centavos"] - valor_vale),
                            ],
                        ]
                    )
            tabela_resumo = Table(resumo, colWidths=[90 * mm, 90 * mm])
            tabela_resumo.setStyle(
                TableStyle(
                    [
                        ("FONTSIZE", (0, 0), (-1, -1), 10),
                        ("PADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                        ("BACKGROUND", (0, 0), (0, -1), CINZA_CLARO),
                    ]
                )
            )
            elements.append(tabela_resumo)
            if dados["parcelas"]:
                elements.extend(
                    [
                        Spacer(1, 6 * mm),
                        Paragraph("PARCELAS AJUSTADAS", estilo_subtitulo),
                    ]
                )
                tabela_parcelas = Table(
                    [["Parcela", "Valor anterior", "Novo valor"]]
                    + [
                        [
                            str(numero),
                            _moeda(anterior),
                            _moeda(novo) if novo else "Cancelada",
                        ]
                        for numero, anterior, novo in dados["parcelas"]
                    ],
                    colWidths=[40 * mm, 70 * mm, 70 * mm],
                )
                tabela_parcelas.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), AZUL),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                            ("FONTSIZE", (0, 0), (-1, -1), 10),
                            ("PADDING", (0, 0), (-1, -1), 6),
                            ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                        ]
                    )
                )
                elements.append(tabela_parcelas)
            if vale_id:
                elements.extend(
                    [
                        Spacer(1, 6 * mm),
                        Paragraph(
                            "Vale-troca de uso exclusivo do titular, sem validade, "
                            "para compras na loja. Pode ser usado em partes e não "
                            "é convertido em dinheiro.",
                            estilo_normal,
                        ),
                    ]
                )
            if dados["observacao"]:
                elements.extend(
                    [
                        Spacer(1, 6 * mm),
                        Paragraph(
                            f"<b>Observação:</b> {escape(dados['observacao'])}",
                            estilo_normal,
                        ),
                    ]
                )

            elements.extend(
                [
                    Spacer(1, 20 * mm),
                    Paragraph(
                        "_________________________________________", estilo_rodape
                    ),
                    Paragraph("Assinatura do cliente", estilo_rodape),
                    Spacer(1, 10 * mm),
                    Paragraph(
                        "Comprovante gerado automaticamente pelo sistema",
                        estilo_rodape,
                    ),
                    Paragraph(
                        f"Emitido em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
                        estilo_rodape,
                    ),
                ]
            )
            doc.build(elements)
            return filename
        except ErroERP:
            raise
        except Exception as e:
            raise ErroERP(f"Erro ao gerar comprovante de devolução: {e!s}") from e
