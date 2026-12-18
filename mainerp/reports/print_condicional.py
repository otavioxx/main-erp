"""Comprovante de condicional.

Dados e desenho ficam separados: ``buscar_dados_comprovante_condicional`` reúne e
calcula em centavos; ``desenhar_comprovante_condicional`` só monta o PDF no padrão de
``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from reportlab.lib.units import mm

from mainerp.data.models.condicional import Condicional
from mainerp.data.models.empresa import Empresa
from mainerp.data.money import moeda_centavos, para_centavos
from mainerp.domain.utils.helpers import data_br
from mainerp.reports.padrao_pdf import ModeloPdf, nome_para_arquivo
from mainerp.reports.print_relat_condicional import ROTULOS_SITUACAO, SEM_CLIENTE

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ItemComprovanteCondicional:
    codigo: int
    descricao: str
    tamanho: str
    cor: str
    quantidade: int
    preco_centavos: int

    @property
    def total_centavos(self) -> int:
        return self.preco_centavos * self.quantidade


@dataclass(frozen=True)
class DadosComprovanteCondicional:
    numero: int
    data: str
    cliente: str
    devolucao_prevista: str
    situacao: str
    observacao: str
    itens: tuple[ItemComprovanteCondicional, ...]
    desconto_centavos: int

    @property
    def quantidade(self) -> int:
        return sum(item.quantidade for item in self.itens)

    @property
    def subtotal_centavos(self) -> int:
        return sum(item.total_centavos for item in self.itens)

    @property
    def total_centavos(self) -> int:
        """Total com o desconto, como em ``Condicional.calcular_total``."""
        return max(0, self.subtotal_centavos - self.desconto_centavos)


def buscar_dados_comprovante_condicional(
    condicional_id: int,
) -> DadosComprovanteCondicional | None:
    """Dados do comprovante da condicional, ou ``None`` se ela não existe."""
    condicional = Condicional.buscar_por_id(condicional_id)
    if not condicional or condicional.id is None:
        return None
    cliente = (
        Condicional.buscar_nome_cliente(condicional.cliente_id)
        if condicional.cliente_id
        else None
    )
    itens = sorted(
        condicional.itens, key=lambda item: (item["produto_nome"] or "", item["id"])
    )
    situacao = str(condicional.status or "ativa")
    return DadosComprovanteCondicional(
        numero=condicional.id,
        data=data_br(condicional.data_condicional),
        cliente=cliente or SEM_CLIENTE,
        devolucao_prevista=data_br(condicional.data_prevista_devolucao)
        if condicional.data_prevista_devolucao
        else "",
        situacao=ROTULOS_SITUACAO.get(situacao, situacao.capitalize()),
        observacao=(condicional.observacao or "").strip(),
        itens=tuple(
            ItemComprovanteCondicional(
                codigo=item["produto_id"],
                descricao=item["produto_nome"] or "",
                tamanho=item.get("tamanho", ""),
                cor=item.get("cor", ""),
                quantidade=int(item["quantidade"] or 0),
                preco_centavos=para_centavos(item["preco_unitario"]),
            )
            for item in itens
        ),
        desconto_centavos=para_centavos(condicional.desconto),
    )


def _totais(dados: DadosComprovanteCondicional) -> list[tuple[str, str]]:
    pares = [
        ("Quantidade de peças", str(dados.quantidade)),
        ("Subtotal", moeda_centavos(dados.subtotal_centavos)),
    ]
    if dados.desconto_centavos:
        pares.append(("Desconto", moeda_centavos(-dados.desconto_centavos)))
    pares.append(("Total", moeda_centavos(dados.total_centavos)))
    return pares


def desenhar_comprovante_condicional(
    dados: DadosComprovanteCondicional,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do comprovante a partir dos dados já reunidos."""
    modelo = ModeloPdf(
        "Comprovante de condicional",
        f"Nº {dados.numero}",
        empresa=empresa,
        emitido_em=emitido_em,
    )
    secoes = [
        modelo.campos(
            "Dados da condicional",
            [
                ("Cliente", dados.cliente),
                ("Data", dados.data),
                ("Devolução prevista", dados.devolucao_prevista or "-"),
                ("Situação", dados.situacao),
            ],
            largura_rotulo=32 * mm,
        ),
        modelo.tabela(
            "Itens",
            [
                "Código",
                "Descrição",
                "Cor",
                "Tamanho",
                "Qtde",
                "Preço unit.",
                "Total",
            ],
            [
                [
                    str(item.codigo),
                    item.descricao,
                    item.cor,
                    item.tamanho,
                    str(item.quantidade),
                    moeda_centavos(item.preco_centavos),
                    moeda_centavos(item.total_centavos),
                ]
                for item in dados.itens
            ],
            [15, 66, 26, 17, 12, 24, 24],
            direita=(0, 4, 5, 6),
            centro=(3,),
            total=(
                [
                    "",
                    "Total",
                    "",
                    "",
                    str(dados.quantidade),
                    "",
                    moeda_centavos(dados.subtotal_centavos),
                ]
                if dados.itens
                else None
            ),
            vazio="Nenhum item nesta condicional.",
        ),  # fmt: skip
    ]
    if dados.observacao:
        secoes.append(modelo.texto("Observações", dados.observacao))
    secoes.append(modelo.totais("Totais", _totais(dados)))
    return modelo.gerar(destino, *secoes)


class PrintCondicional:
    @staticmethod
    def gerar_comprovante(condicional_id, pasta_destino="relatorios"):
        """Gera o comprovante e devolve o caminho do PDF, ou ``None`` em caso de erro.

        O nome do arquivo leva o número da condicional: reimprimir substitui o
        arquivo, e condicionais diferentes do mesmo cliente não se sobrescrevem.
        """
        try:
            dados = buscar_dados_comprovante_condicional(condicional_id)
            if dados is None:
                logger.warning("Condicional %s não encontrada", condicional_id)
                return None
            cliente = nome_para_arquivo(dados.cliente)
            nome = f"condicional_{dados.numero}_{cliente}.pdf"
            caminho = desenhar_comprovante_condicional(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Comprovante de condicional gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar comprovante de condicional PDF")
            return None
