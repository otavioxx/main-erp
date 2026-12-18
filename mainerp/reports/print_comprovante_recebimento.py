"""Comprovante de recebimento de parcela.

Dados e desenho ficam separados: ``buscar_dados_comprovante_recebimento`` reúne os dados
do pagamento registrado (em centavos); ``desenhar_comprovante_recebimento`` só monta o
PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from reportlab.lib.units import mm

from mainerp.core.exceptions import ErroERP
from mainerp.data.models.duplicata import Duplicata
from mainerp.data.models.empresa import Empresa
from mainerp.data.money import moeda_centavos
from mainerp.domain.utils.documentos import formatar_documento
from mainerp.domain.utils.helpers import data_br
from mainerp.reports.padrao_pdf import ModeloPdf

logger = logging.getLogger(__name__)

NAO_INFORMADO = "Não informado"


@dataclass(frozen=True)
class DadosComprovanteRecebimento:
    numero: int
    venda: int
    data_venda: str
    cliente: str
    cpf_cnpj: str
    endereco: str
    parcela: int
    vencimento: str
    pagamento: str
    forma: str
    valor_parcela_centavos: int
    recebido_centavos: int
    saldo_aberto_centavos: int


def buscar_dados_comprovante_recebimento(
    pagamento_id: int, recebido_centavos: int | None = None
) -> DadosComprovanteRecebimento | None:
    """Dados do comprovante do pagamento, ou ``None`` se ele não existe.

    ``recebido_centavos`` é o valor informado no recebimento. Quando ele quita outras
    parcelas, o excedente fica registrado nelas; sem esse valor, vale o registrado
    nesta parcela.
    """
    dados = Duplicata.dados_pagamento(pagamento_id)
    if dados is None:
        return None
    if recebido_centavos is None:
        recebido_centavos = dados["valor_recebido_centavos"] or 0
    return DadosComprovanteRecebimento(
        numero=dados["id"],
        venda=dados["venda_id"],
        data_venda=data_br(dados["data_venda"]),
        cliente=dados["cliente_nome"] or NAO_INFORMADO,
        cpf_cnpj=formatar_documento(dados["cpf_cnpj"]) or NAO_INFORMADO,
        endereco=dados["endereco"] or NAO_INFORMADO,
        parcela=dados["numero_parcela"],
        vencimento=data_br(dados["data_vencimento"]),
        pagamento=data_br(dados["data_pagamento"]),
        forma=dados["forma_pagamento"] or "Não informada",
        valor_parcela_centavos=dados["valor_original_centavos"] or 0,
        recebido_centavos=recebido_centavos,
        saldo_aberto_centavos=dados["saldo_aberto_centavos"] or 0,
    )


def desenhar_comprovante_recebimento(
    dados: DadosComprovanteRecebimento,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do comprovante a partir dos dados já reunidos."""
    modelo = ModeloPdf(
        "Comprovante de recebimento",
        f"Nº {dados.numero}",
        empresa=empresa,
        emitido_em=emitido_em,
    )
    return modelo.gerar(
        destino,
        modelo.campos(
            "Cliente",
            [
                ("Cliente", dados.cliente),
                ("CPF/CNPJ", dados.cpf_cnpj),
                ("Endereço", dados.endereco),
            ],
            colunas=1,
        ),
        modelo.campos(
            "Dados do recebimento",
            [
                ("Venda", f"Nº {dados.venda}"),
                ("Data da venda", dados.data_venda or "-"),
                ("Parcela", str(dados.parcela)),
                ("Vencimento", dados.vencimento or "-"),
                ("Data do pagamento", dados.pagamento or "-"),
                ("Forma de pagamento", dados.forma),
            ],
            largura_rotulo=34 * mm,
        ),
        modelo.totais(
            "Valores",
            [
                ("Valor da parcela", moeda_centavos(dados.valor_parcela_centavos)),
                ("Valor recebido", moeda_centavos(dados.recebido_centavos)),
                (
                    "Saldo em aberto da venda",
                    moeda_centavos(dados.saldo_aberto_centavos),
                ),
            ],
            destacar_ultimo=False,
        ),
    )


class PrintComprovanteRecebimento:
    @staticmethod
    def gerar_comprovante(
        pagamento_id, recebido_centavos=None, pasta_destino="relatorios"
    ):
        """Gera o comprovante do pagamento e devolve o caminho do PDF.

        As falhas sobem como ``ErroERP``, com a mensagem que a tela mostra.
        """
        try:
            dados = buscar_dados_comprovante_recebimento(
                pagamento_id, recebido_centavos
            )
            if dados is None:
                raise ErroERP("Pagamento não encontrado.")
            nome = (
                f"comprovante_recebimento_{dados.numero}_"
                f"{datetime.now():%Y%m%d_%H%M%S}.pdf"
            )
            caminho = desenhar_comprovante_recebimento(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Comprovante de recebimento gerado: {caminho}")
            return str(caminho)
        except ErroERP:
            raise
        except Exception as e:
            logger.exception("Erro ao gerar comprovante de recebimento")
            raise ErroERP(f"Erro ao gerar comprovante: {e!s}") from e
