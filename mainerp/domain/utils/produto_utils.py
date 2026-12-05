# \erp\utils\produto_utils.py
from decimal import ROUND_HALF_UP, Decimal

from mainerp.data.money import de_centavos, para_centavos
from mainerp.domain.utils.helpers import formatar_moeda


def calcular_markup(preco_custo: float, preco_venda: float) -> float | None:
    """Markup em % sobre o custo: (venda − custo) / custo × 100.

    ``None`` quando não há custo, porque o markup não se aplica.
    """
    custo = para_centavos(preco_custo)
    if custo <= 0:
        return None
    venda = para_centavos(preco_venda)
    return float(
        (Decimal(venda - custo) * 100 / custo).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )


def centavos_por_markup(custo_centavos: int, markup: float) -> int:
    """Preço de venda, em centavos, para o markup informado (arredondamento comercial)."""
    valor = Decimal(custo_centavos) * (100 + Decimal(str(markup))) / 100
    return int(valor.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def preco_por_markup(preco_custo: float, markup: float) -> float:
    """Preço de venda para o markup informado, em reais."""
    return float(de_centavos(centavos_por_markup(para_centavos(preco_custo), markup)))


def formatar_percentual(valor: float) -> str:
    """80 → "80%"; 82.5 → "82,5%"."""
    texto = f"{valor:.2f}".rstrip("0").rstrip(".")
    return f"{texto.replace('.', ',')}%"


class ProdutoUtils:
    @staticmethod
    def formatar_item_produto(produto, incluir_fornecedor=True):
        """Formata os dados do produto para exibição"""
        dados = {
            "id": str(produto.id),
            "nome": produto.nome or "",
            "preco_custo": formatar_moeda(produto.preco_custo),
            "preco_venda": formatar_moeda(produto.preco_venda),
            "estoque": str(produto.estoque),
            "fornecedor": getattr(produto, "fornecedor_nome", "Nenhum")
            if incluir_fornecedor
            else "",
        }

        return dados

    @staticmethod
    def validar_produto(nome, preco_custo, preco_venda):
        erros = []
        if not nome.strip():
            erros.append("O nome do produto é obrigatório")
        if preco_custo < 0:
            erros.append("Preço de custo não pode ser negativo")
        if preco_venda < 0:
            erros.append("Preço de venda não pode ser negativo")

        # Comentado ou removido para permitir venda zero
        # if preco_venda < preco_custo:
        #     erros.append("Preço de venda não pode ser menor que preço de custo")

        return erros
