"""Relatório de produtos.

Dados e desenho ficam separados: ``buscar_dados_relatorio_produtos`` usa a lista de
produtos do modelo, aplica os filtros do diálogo e calcula em centavos;
``desenhar_relatorio_produtos`` só monta o PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from mainerp.data.models.empresa import Empresa
from mainerp.data.models.opcao_produto import CLASSIFICACOES
from mainerp.data.models.produto import Produto
from mainerp.data.money import para_centavos
from mainerp.domain.utils.helpers import chave_alfabetica
from mainerp.reports.padrao_pdf import ModeloPdf, moeda_centavos

logger = logging.getLogger(__name__)

ROTULOS_ESTOQUE = {
    "com_estoque": "Com estoque",
    "sem_estoque": "Sem estoque",
    "ambos": "Todos",
}
ROTULOS_SITUACAO = {"ativos": "Ativos", "inativos": "Inativos", "ambos": "Todos"}
ROTULOS_ORDEM = {
    "id": "Código",
    "nome": "Descrição",
    "estoque": "Estoque",
    "preco_venda": "Preço de venda",
    "preco_custo": "Preço de custo",
}
CHAVES_ORDEM: dict[str, Callable[[Produto], Any]] = {
    "id": lambda p: p.id,
    "nome": lambda p: chave_alfabetica(p.nome),
    "estoque": lambda p: p.estoque,
    "preco_venda": lambda p: p.preco_venda,
    "preco_custo": lambda p: p.preco_custo,
}


@dataclass(frozen=True)
class LinhaProduto:
    codigo: int
    nome: str
    cor: str
    tamanho: str
    custo_centavos: int
    venda_centavos: int
    estoque: int
    fornecedor: str
    situacao: str
    valor_estoque_centavos: int


@dataclass(frozen=True)
class DadosRelatorioProdutos:
    estoque: str
    situacao: str
    ordem: str
    produtos: tuple[LinhaProduto, ...]
    # Grupo, subgrupo e coleção escolhidos: (rótulo, valor).
    classificacao: tuple[tuple[str, str], ...] = ()

    @property
    def quantidade(self) -> int:
        return len(self.produtos)

    @property
    def pecas(self) -> int:
        return sum(produto.estoque for produto in self.produtos)

    @property
    def valor_estoque_centavos(self) -> int:
        return sum(produto.valor_estoque_centavos for produto in self.produtos)


def _passa_filtros(produto: Produto, estoque: str, situacao: str) -> bool:
    if estoque == "com_estoque" and not produto.estoque > 0:
        return False
    if estoque == "sem_estoque" and produto.estoque != 0:
        return False
    if situacao == "ativos" and not produto.ativo:
        return False
    return not (situacao == "inativos" and produto.ativo)


def buscar_dados_relatorio_produtos(
    filtros: Mapping[str, str] | None = None,
) -> DadosRelatorioProdutos:
    """Produtos com os filtros do diálogo de relatório.

    ``filtros``: ``filtro_estoque`` ("com_estoque", "sem_estoque", "ambos"),
    ``filtro_status`` ("ativos", "inativos", "ambos"), ``ordenar_por`` ("id", "nome",
    "estoque", "preco_venda", "preco_custo") e ``direcao`` ("asc", "desc");
    ``grupo``, ``subgrupo`` e ``colecao`` só quando escolhidos. Sem filtros: ativos,
    por código decrescente.
    """
    filtros = filtros or {}
    estoque = filtros.get("filtro_estoque", "ambos")
    situacao = filtros.get("filtro_status", "ativos")
    ordenar_por = filtros.get("ordenar_por", "id")
    decrescente = filtros.get("direcao", "desc") == "desc"
    if ordenar_por not in CHAVES_ORDEM:
        ordenar_por, decrescente = "id", True
    escolhidas = [
        (modelo, filtros[modelo.COLUNA_PRODUTO])
        for modelo in CLASSIFICACOES
        if filtros.get(modelo.COLUNA_PRODUTO)
    ]

    produtos = sorted(
        (
            produto
            for produto in Produto.buscar_todos(apenas_ativos=False)
            if _passa_filtros(produto, estoque, situacao)
            and all(
                chave_alfabetica(getattr(produto, modelo.COLUNA_PRODUTO))
                == chave_alfabetica(valor)
                for modelo, valor in escolhidas
            )
        ),
        key=CHAVES_ORDEM[ordenar_por],
        reverse=decrescente,
    )
    linhas = tuple(
        LinhaProduto(
            codigo=produto.id,
            nome=produto.nome,
            cor=produto.cor or "",
            tamanho=produto.tamanho or "",
            custo_centavos=para_centavos(produto.preco_custo),
            venda_centavos=para_centavos(produto.preco_venda),
            estoque=int(produto.estoque or 0),
            fornecedor=produto.fornecedor_nome or "Nenhum",
            situacao="Ativo" if produto.ativo else "Inativo",
            valor_estoque_centavos=para_centavos(produto.preco_custo)
            * int(produto.estoque or 0),
        )
        for produto in produtos
        # Produtos lidos do banco sempre têm id; a condição só estreita o tipo.
        if produto.id is not None
    )
    direcao = "decrescente" if decrescente else "crescente"
    return DadosRelatorioProdutos(
        estoque=ROTULOS_ESTOQUE.get(estoque, "Todos"),
        situacao=ROTULOS_SITUACAO.get(situacao, "Todos"),
        ordem=f"{ROTULOS_ORDEM[ordenar_por]} ({direcao})",
        produtos=linhas,
        classificacao=tuple(
            (modelo.NOME.capitalize(), valor) for modelo, valor in escolhidas
        ),
    )


def desenhar_relatorio_produtos(
    dados: DadosRelatorioProdutos,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do relatório a partir dos dados já calculados."""
    subtitulo = dados.situacao if dados.situacao != "Todos" else "Ativos e inativos"
    if dados.estoque != "Todos":
        subtitulo += f" · {dados.estoque.lower()}"
    # Paisagem: dez colunas, com nome e fornecedor longos, não cabem em retrato.
    modelo = ModeloPdf(
        "Relatório de produtos",
        subtitulo,
        empresa=empresa,
        paisagem=True,
        emitido_em=emitido_em,
    )
    linhas = [
        [
            str(produto.codigo),
            produto.nome,
            produto.cor,
            produto.tamanho,
            moeda_centavos(produto.custo_centavos),
            moeda_centavos(produto.venda_centavos),
            str(produto.estoque),
            produto.fornecedor,
            produto.situacao,
            moeda_centavos(produto.valor_estoque_centavos),
        ]
        for produto in dados.produtos
    ]
    total = (
        ["", "Total", "", "", "", "", str(dados.pecas), "", "",
         moeda_centavos(dados.valor_estoque_centavos)]
        if dados.produtos
        else None
    )  # fmt: skip
    return modelo.gerar(
        destino,
        modelo.campos(
            "Filtros",
            [
                ("Situação", dados.situacao),
                ("Estoque", dados.estoque),
                *dados.classificacao,
                ("Ordenação", dados.ordem),
            ],
        ),
        modelo.tabela(
            "Produtos",
            [
                "Código",
                "Descrição",
                "Cor",
                "Tamanho",
                "Preço de custo",
                "Preço de venda",
                "Estoque",
                "Fornecedor",
                "Situação",
                "Valor em estoque",
            ],
            linhas,
            [14, 55, 26, 14, 20, 20, 15, 52, 16, 25],
            direita=(0, 4, 5, 6, 9),
            centro=(3, 8),
            total=total,
            vazio="Nenhum produto encontrado para os filtros aplicados.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Quantidade de produtos", str(dados.quantidade)),
                ("Peças em estoque", str(dados.pecas)),
                (
                    "Valor em estoque (custo)",
                    moeda_centavos(dados.valor_estoque_centavos),
                ),
            ],
        ),
    )


class PrintProduto:
    @staticmethod
    def gerar_relatorio_com_filtros(filtros, pasta_destino="relatorios"):
        """Gera o relatório e devolve o caminho do PDF, ou ``None`` em caso de erro."""
        try:
            dados = buscar_dados_relatorio_produtos(filtros)
            nome = f"produtos_filtrados_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            caminho = desenhar_relatorio_produtos(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Relatório de produtos gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar relatório de produtos PDF")
            return None
