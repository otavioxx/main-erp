"""Comprovante de pedido de compra.

Dados e desenho ficam separados: ``buscar_dados_comprovante_pedido`` reúne e calcula em
centavos; ``desenhar_comprovante_pedido`` só monta o PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models.empresa import Empresa
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.pedido import Pedido
from mainerp.data.money import moeda_centavos, para_centavos
from mainerp.domain.utils.helpers import data_br
from mainerp.reports.padrao_pdf import ModeloPdf
from mainerp.reports.print_relat_pedido import ROTULOS_SITUACAO, SEM_FORNECEDOR

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ItemComprovantePedido:
    codigo: int
    descricao: str
    cor: str
    tamanho: str
    referencia: str
    quantidade: int
    preco_centavos: int
    subtotal_centavos: int


@dataclass(frozen=True)
class DadosComprovantePedido:
    numero: int
    data: str
    fornecedor: str
    situacao: str
    recebimento: str
    observacao: str
    itens: tuple[ItemComprovantePedido, ...]
    desconto_centavos: int
    frete_centavos: int
    total_centavos: int

    @property
    def quantidade(self) -> int:
        return sum(item.quantidade for item in self.itens)

    @property
    def subtotal_centavos(self) -> int:
        return sum(item.subtotal_centavos for item in self.itens)


def buscar_dados_comprovante_pedido(pedido_id: int) -> DadosComprovantePedido | None:
    """Dados do comprovante do pedido, ou ``None`` se o pedido não existe."""
    pedido = Pedido.buscar_por_id(pedido_id)
    if not pedido or pedido.id is None:
        return None
    fornecedor = (
        Fornecedor.buscar_por_id(pedido.fornecedor_id) if pedido.fornecedor_id else None
    )
    itens = tuple(
        ItemComprovantePedido(
            codigo=item[1],
            descricao=item[2] or "",
            cor=item[6] or "",
            tamanho=item[7] or "",
            referencia=item[8] or "",
            quantidade=int(item[3] or 0),
            preco_centavos=para_centavos(item[4]),
            subtotal_centavos=para_centavos(item[5]),
        )
        for item in DatabaseUtils.buscar_itens_pedido(pedido.id)
    )
    situacao = str(pedido.status or "pendente")
    return DadosComprovantePedido(
        numero=pedido.id,
        data=data_br(pedido.data_pedido),
        fornecedor=fornecedor.nome if fornecedor else SEM_FORNECEDOR,
        situacao=ROTULOS_SITUACAO.get(situacao, situacao),
        recebimento=data_br(pedido.data_recebimento) if pedido.data_recebimento else "",
        observacao=(pedido.observacao or "").strip(),
        itens=itens,
        desconto_centavos=para_centavos(pedido.desconto),
        frete_centavos=para_centavos(pedido.valor_frete),
        total_centavos=para_centavos(pedido.valor_total),
    )


def _totais(dados: DadosComprovantePedido) -> list[tuple[str, str]]:
    pares = [("Valor dos produtos", moeda_centavos(dados.subtotal_centavos))]
    if dados.desconto_centavos > 0:
        pares.append(("Desconto", moeda_centavos(-dados.desconto_centavos)))
    if dados.frete_centavos > 0:
        pares.append(("Frete", moeda_centavos(dados.frete_centavos)))
    pares.append(("Total do pedido", moeda_centavos(dados.total_centavos)))
    return pares


def desenhar_comprovante_pedido(
    dados: DadosComprovantePedido,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do comprovante a partir dos dados já reunidos."""
    modelo = ModeloPdf(
        "Comprovante de pedido",
        f"Nº {dados.numero}",
        empresa=empresa,
        emitido_em=emitido_em,
    )
    campos = [
        ("Fornecedor", dados.fornecedor),
        ("Data do pedido", dados.data),
        ("Situação", dados.situacao),
    ]
    if dados.recebimento:
        campos.append(("Recebimento", dados.recebimento))
    secoes = [
        modelo.campos("Dados do pedido", campos),
        modelo.tabela(
            "Itens",
            [
                "Código",
                "Descrição",
                "Cor",
                "Tamanho",
                "Referência",
                "Qtde",
                "Custo unit.",
                "Total",
            ],
            [
                [
                    str(item.codigo),
                    item.descricao,
                    item.cor,
                    item.tamanho,
                    item.referencia,
                    str(item.quantidade),
                    moeda_centavos(item.preco_centavos),
                    moeda_centavos(item.subtotal_centavos),
                ]
                for item in dados.itens
            ],
            [15, 54, 24, 17, 18, 12, 24, 24],
            direita=(0, 5, 6, 7),
            centro=(3,),
            total=(
                [
                    "",
                    "Total",
                    "",
                    "",
                    "",
                    str(dados.quantidade),
                    "",
                    moeda_centavos(dados.subtotal_centavos),
                ]
                if dados.itens
                else None
            ),
            vazio="Nenhum item registrado.",
        ),  # fmt: skip
    ]
    if dados.observacao:
        secoes.append(modelo.texto("Observações", dados.observacao))
    secoes.append(modelo.totais("Totais", _totais(dados)))
    return modelo.gerar(destino, *secoes)


class PrintPedido:
    @staticmethod
    def gerar_comprovante(pedido_id, pasta_destino="relatorios"):
        """Gera o comprovante e devolve o caminho do PDF, ou ``None`` em caso de erro."""
        try:
            dados = buscar_dados_comprovante_pedido(pedido_id)
            if dados is None:
                logger.warning("Pedido %s não encontrado para o comprovante", pedido_id)
                return None
            nome = f"pedido_{dados.numero}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            caminho = desenhar_comprovante_pedido(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Comprovante de pedido gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar comprovante PDF do pedido")
            return None
