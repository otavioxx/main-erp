"""Comprovante de devolução.

Dados e desenho ficam separados: ``buscar_dados_comprovante_devolucao`` reúne os dados
registrados na devolução (em centavos); ``desenhar_comprovante_devolucao`` só monta o
PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from reportlab.lib.units import mm

from mainerp.core.exceptions import ErroERP
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.empresa import Empresa
from mainerp.data.models.vale_troca import FORMA_VALE
from mainerp.data.money import moeda_centavos
from mainerp.domain.utils.documentos import formatar_documento
from mainerp.domain.utils.helpers import data_br
from mainerp.reports.padrao_pdf import ModeloPdf

logger = logging.getLogger(__name__)

NAO_INFORMADO = "Não informado"
AVISO_VALE = (
    "Vale-troca de uso exclusivo do titular, sem validade, para compras na loja. "
    "Pode ser usado em partes e não é convertido em dinheiro."
)


@dataclass(frozen=True)
class ItemDevolvido:
    codigo: int
    descricao: str
    cor: str
    tamanho: str
    quantidade: int
    valor_centavos: int


@dataclass(frozen=True)
class ParcelaAjustada:
    numero: int
    anterior_centavos: int
    novo_centavos: int


@dataclass(frozen=True)
class DadosComprovanteDevolucao:
    numero: int
    data: str
    venda: int
    data_venda: str
    cliente: str
    cpf_cnpj: str
    itens: tuple[ItemDevolvido, ...]
    valor_centavos: int
    abatido_centavos: int
    ressarcido_centavos: int
    forma: str
    vale: int | None
    vale_centavos: int
    parcelas: tuple[ParcelaAjustada, ...]
    observacao: str

    @property
    def quantidade(self) -> int:
        return sum(item.quantidade for item in self.itens)


def buscar_dados_comprovante_devolucao(devolucao_id: int) -> DadosComprovanteDevolucao:
    """Dados da devolução como foi registrada; ``ErroERP`` se ela não existe."""
    dados = Devolucao.dados_comprovante(devolucao_id)
    return DadosComprovanteDevolucao(
        numero=dados["id"],
        data=data_br(dados["data_devolucao"]),
        venda=dados["venda_id"],
        data_venda=data_br(dados["data_venda"]) if dados["data_venda"] else "",
        cliente=dados["cliente_nome"] or NAO_INFORMADO,
        cpf_cnpj=formatar_documento(dados["cpf_cnpj"]) or NAO_INFORMADO,
        itens=tuple(
            ItemDevolvido(
                codigo,
                nome or "",
                cor or "",
                tamanho or "",
                int(quantidade or 0),
                valor or 0,
            )
            for codigo, nome, cor, tamanho, quantidade, valor in dados["itens"]
        ),
        valor_centavos=dados["valor_total_centavos"] or 0,
        abatido_centavos=dados["valor_abatido_centavos"] or 0,
        ressarcido_centavos=dados["valor_ressarcido_centavos"] or 0,
        forma=dados["forma_ressarcimento"] or "",
        vale=dados["vale_id"],
        vale_centavos=dados["valor_vale_centavos"] or 0,
        parcelas=tuple(
            ParcelaAjustada(numero, anterior or 0, novo or 0)
            for numero, anterior, novo in dados["parcelas"]
        ),
        observacao=(dados["observacao"] or "").strip(),
    )


def _ressarcimento(dados: DadosComprovanteDevolucao) -> list[tuple[str, str]]:
    """Valores da devolução; com vale e outra forma, mostra as duas partes."""
    forma = dados.forma or "-"
    em_duas_formas = bool(dados.vale) and dados.forma not in ("", FORMA_VALE)
    if em_duas_formas:
        forma = f"{FORMA_VALE} + {dados.forma}"
    pares = [
        ("Valor devolvido", moeda_centavos(dados.valor_centavos)),
        ("Abatido nas parcelas", moeda_centavos(dados.abatido_centavos)),
        ("Forma de ressarcimento", forma),
    ]
    if dados.vale:
        pares.append(("Vale-troca", f"Nº {dados.vale}"))
    if em_duas_formas:
        pares += [
            ("Em vale-troca", moeda_centavos(dados.vale_centavos)),
            (
                f"Em {dados.forma}",
                moeda_centavos(dados.ressarcido_centavos - dados.vale_centavos),
            ),
        ]
    pares.append(("Valor ressarcido", moeda_centavos(dados.ressarcido_centavos)))
    return pares


def desenhar_comprovante_devolucao(
    dados: DadosComprovanteDevolucao,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do comprovante a partir dos dados já reunidos."""
    modelo = ModeloPdf(
        "Comprovante de devolução",
        f"Nº {dados.numero}",
        empresa=empresa,
        emitido_em=emitido_em,
    )
    secoes = [
        modelo.campos(
            "Dados da devolução",
            [
                ("Cliente", dados.cliente),
                ("CPF/CNPJ", dados.cpf_cnpj),
                ("Data da devolução", dados.data),
                ("Venda", f"Nº {dados.venda}"),
                ("Data da venda", dados.data_venda or "-"),
            ],
            largura_rotulo=30 * mm,
        ),
        modelo.tabela(
            "Itens devolvidos",
            ["Código", "Descrição", "Cor", "Tamanho", "Qtde", "Valor"],
            [
                [
                    str(item.codigo),
                    item.descricao,
                    item.cor,
                    item.tamanho,
                    str(item.quantidade),
                    moeda_centavos(item.valor_centavos),
                ]
                for item in dados.itens
            ],
            [16, 84, 28, 18, 14, 26],
            direita=(0, 4, 5),
            centro=(3,),
            total=(
                [
                    "",
                    "Total",
                    "",
                    "",
                    str(dados.quantidade),
                    moeda_centavos(dados.valor_centavos),
                ]
                if dados.itens
                else None
            ),
            vazio="Nenhum item registrado.",
        ),
    ]
    if dados.parcelas:
        secoes.append(
            modelo.tabela(
                "Parcelas ajustadas",
                ["Parcela", "Valor anterior", "Novo valor"],
                [
                    [
                        str(parcela.numero),
                        moeda_centavos(parcela.anterior_centavos),
                        moeda_centavos(parcela.novo_centavos)
                        if parcela.novo_centavos
                        else "Cancelada",
                    ]
                    for parcela in dados.parcelas
                ],
                [20, 30, 30],
                direita=(1, 2),
                centro=(0,),
            )
        )
    secoes.append(modelo.totais("Ressarcimento", _ressarcimento(dados)))
    if dados.vale:
        secoes.append(modelo.texto("Vale-troca", AVISO_VALE))
    if dados.observacao:
        secoes.append(modelo.texto("Observações", dados.observacao))
    secoes.append(modelo.assinatura("Assinatura do cliente"))
    return modelo.gerar(destino, *secoes)


class PrintDevolucao:
    @staticmethod
    def gerar_comprovante(devolucao_id, pasta_destino="relatorios"):
        """Gera o comprovante e devolve o caminho do PDF.

        Diferente dos demais comprovantes, as falhas sobem como ``ErroERP``, com a
        mensagem que as telas mostram (por exemplo, "Devolução não encontrada.").
        """
        try:
            dados = buscar_dados_comprovante_devolucao(devolucao_id)
            nome = (
                f"comprovante_devolucao_{dados.numero}_"
                f"{datetime.now():%Y%m%d_%H%M%S}.pdf"
            )
            caminho = desenhar_comprovante_devolucao(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Comprovante de devolução gerado: {caminho}")
            return str(caminho)
        except ErroERP:
            raise
        except Exception as e:
            logger.exception("Erro ao gerar comprovante de devolução")
            raise ErroERP(f"Erro ao gerar comprovante de devolução: {e!s}") from e
