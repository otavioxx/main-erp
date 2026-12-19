"""PDFs da tela Estoque: movimentações, folha de contagem e diferenças do inventário.

As funções ``desenhar_*`` só montam o PDF no padrão de ``padrao_pdf`` a partir dos
registros recebidos; ``PrintEstoque`` busca os dados e escolhe o nome do arquivo.
"""

import logging
import os
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from mainerp.data.models.empresa import Empresa
from mainerp.data.models.inventario import (
    SITUACOES,
    Inventario,
    InventarioResumo,
    ItemInventario,
)
from mainerp.data.models.movimentacao_estoque import TIPOS, MovimentacaoProduto
from mainerp.domain.utils.helpers import chave_alfabetica, data_hora_br
from mainerp.reports.padrao_pdf import ModeloPdf

logger = logging.getLogger(__name__)


def desenhar_movimentacoes(
    movimentacoes: Sequence[MovimentacaoProduto],
    periodo: str,
    filtros: Sequence[tuple[str, str]],
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Movimentações na ordem recebida; ``filtros`` são os demais, rótulo e valor."""
    modelo = ModeloPdf(
        "Movimentações de estoque",
        "Todo o período" if periodo == "Todos" else periodo,
        empresa=empresa,
        emitido_em=emitido_em,
    )
    entradas = sum(m.quantidade for m in movimentacoes if m.quantidade > 0)
    saidas = -sum(m.quantidade for m in movimentacoes if m.quantidade < 0)
    return modelo.gerar(
        destino,
        modelo.campos("Filtros", [("Período", periodo), *filtros]),
        modelo.tabela(
            "Movimentações",
            [
                "Data",
                "Código",
                "Descrição",
                "Cor",
                "Tamanho",
                "Tipo",
                "Qtde",
                "Saldo",
                "Origem",
            ],
            [
                [
                    data_hora_br(m.data_hora),
                    str(m.produto_id),
                    m.nome,
                    m.cor,
                    m.tamanho,
                    TIPOS.get(m.tipo, m.tipo),
                    f"{m.quantidade:+d}",
                    str(m.saldo),
                    m.origem,
                ]
                for m in movimentacoes
            ],
            [25, 13, 40, 18, 16, 26, 11, 11, 30],
            direita=(1, 6, 7),
            centro=(0,),
            vazio="Nenhuma movimentação encontrada para os filtros aplicados.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Movimentações", str(len(movimentacoes))),
                ("Entradas (peças)", str(entradas)),
                ("Saídas (peças)", str(saidas)),
                ("Entradas - saídas", str(entradas - saidas)),
            ],
            destacar_ultimo=False,
        ),
    )


def desenhar_folha_contagem(
    inventario: InventarioResumo,
    itens: Sequence[ItemInventario],
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Folha para anotar a contagem, por descrição.

    Não mostra o estoque do sistema, para não influenciar quem conta. Produto já
    contado sai com a quantidade preenchida.
    """
    modelo = ModeloPdf(
        "Folha de contagem",
        f"Inventário Nº {inventario.id}",
        empresa=empresa,
        emitido_em=emitido_em,
    )
    em_ordem = sorted(itens, key=lambda i: (chave_alfabetica(i.nome), i.produto_id))
    return modelo.gerar(
        destino,
        modelo.campos(
            "Inventário",
            [
                ("Produtos", inventario.escopo),
                ("Abertura", data_hora_br(inventario.aberto_em)),
            ],
        ),
        modelo.tabela(
            "Produtos a contar (só as peças que estão na loja)",
            ["Código", "Descrição", "Cor", "Tamanho", "Na loja"],
            [
                [
                    str(i.produto_id),
                    i.nome,
                    i.cor,
                    i.tamanho,
                    "" if i.contado is None else str(i.contado),
                ]
                for i in em_ordem
            ],
            [16, 90, 34, 22, 28],
            direita=(0,),
            centro=(3, 4),
        ),
    )


def desenhar_diferencas(
    inventario: InventarioResumo,
    itens: Sequence[ItemInventario],
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Produtos com sobra ou falta e o resumo do inventário.

    Os não contados entram depois de finalizar, com "-" em "Na loja".
    """
    modelo = ModeloPdf(
        "Diferenças do inventário",
        f"Nº {inventario.id}",
        empresa=empresa,
        emitido_em=emitido_em,
    )
    com_diferenca = [(i, i.diferenca) for i in itens if i.diferenca]
    contados = sum(i.contado is not None for i in itens)
    sobras = sum(d for _, d in com_diferenca if d > 0)
    faltas = -sum(d for _, d in com_diferenca if d < 0)
    return modelo.gerar(
        destino,
        modelo.campos(
            "Inventário",
            [
                ("Produtos", inventario.escopo),
                ("Situação", SITUACOES.get(inventario.status, inventario.status)),
                ("Abertura", data_hora_br(inventario.aberto_em)),
                ("Encerramento", data_hora_br(inventario.encerrado_em) or "-"),
            ],
        ),
        modelo.tabela(
            "Produtos com diferença",
            [
                "Código",
                "Descrição",
                "Cor",
                "Tamanho",
                "Na loja",
                "Em condicional",
                "Estoque",
                "Diferença",
            ],
            [
                [
                    str(i.produto_id),
                    i.nome,
                    i.cor,
                    i.tamanho,
                    "-" if i.contado is None else str(i.contado),
                    str(i.em_condicional),
                    str(i.estoque),
                    f"{diferenca:+d}",
                ]
                for i, diferenca in com_diferenca
            ],
            [14, 62, 26, 18, 16, 22, 16, 18],
            direita=(0, 4, 5, 6, 7),
            centro=(3,),
            vazio="Nenhuma diferença encontrada.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Produtos contados", f"{contados} de {len(itens)}"),
                ("Produtos não contados", str(len(itens) - contados)),
                ("Sobras (peças)", str(sobras)),
                ("Faltas (peças)", str(faltas)),
                ("Produtos com diferença", str(len(com_diferenca))),
            ],
            destacar_ultimo=False,
        ),
    )


class PrintEstoque:
    """Cada método devolve o caminho do PDF, ou ``None`` em caso de erro."""

    @staticmethod
    def movimentacoes(
        movimentacoes: Sequence[MovimentacaoProduto],
        periodo: str,
        filtros: Sequence[tuple[str, str]],
        pasta_destino: str = "relatorios",
    ) -> str | None:
        return _gerar(
            "movimentacoes_estoque",
            pasta_destino,
            lambda caminho: desenhar_movimentacoes(
                movimentacoes, periodo, filtros, caminho, Empresa.buscar()
            ),
        )

    @staticmethod
    def folha_contagem(
        inventario: InventarioResumo, pasta_destino: str = "relatorios"
    ) -> str | None:
        return _gerar(
            f"folha_contagem_{inventario.id}",
            pasta_destino,
            lambda caminho: desenhar_folha_contagem(
                inventario, Inventario.itens(inventario.id), caminho, Empresa.buscar()
            ),
        )

    @staticmethod
    def diferencas(
        inventario: InventarioResumo, pasta_destino: str = "relatorios"
    ) -> str | None:
        return _gerar(
            f"diferencas_inventario_{inventario.id}",
            pasta_destino,
            lambda caminho: desenhar_diferencas(
                inventario, Inventario.itens(inventario.id), caminho, Empresa.buscar()
            ),
        )


def _gerar(nome: str, pasta: str, desenhar: Callable[[str], Path]) -> str | None:
    try:
        arquivo = f"{nome}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
        caminho = desenhar(os.path.join(pasta, arquivo))
        logger.info(f"PDF de estoque gerado: {caminho}")
        return str(caminho)
    except Exception:
        logger.exception("Erro ao gerar PDF de estoque")
        return None
