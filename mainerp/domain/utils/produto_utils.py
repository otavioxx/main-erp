# \erp\utils\produto_utils.py
from mainerp.domain.utils.helpers import formatar_moeda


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
