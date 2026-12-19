"""Movimentações de estoque: toda mudança do estoque passa por aqui.

``registrar`` muda o estoque e grava a movimentação na mesma transação, com o
saldo resultante. A condicional só reserva e não gera movimentação.
"""

import sqlite3
from datetime import date, timedelta
from typing import NamedTuple

from mainerp.core.exceptions import DadoInvalido, ErroERP
from mainerp.data.models import base_model
from mainerp.data.models.produto import ESTOQUE_NEGATIVO_RECUSADO, Produto

ENTRADA_PEDIDO = "EP"
SAIDA_VENDA = "SV"
ESTORNO_VENDA = "EV"
ENTRADA_DEVOLUCAO = "ED"
ENTRADA_MANUAL = "EM"
SAIDA_MANUAL = "SM"
ENTRADA_CONTAGEM = "EC"
SAIDA_CONTAGEM = "SC"

TIPOS = {
    ENTRADA_PEDIDO: "Entrada de pedido",
    SAIDA_VENDA: "Saída por venda",
    ESTORNO_VENDA: "Estorno de venda",
    ENTRADA_DEVOLUCAO: "Entrada por devolução",
    ENTRADA_MANUAL: "Entrada manual",
    SAIDA_MANUAL: "Saída manual",
    ENTRADA_CONTAGEM: "Entrada por contagem",
    SAIDA_CONTAGEM: "Saída por contagem",
}

# Tipos de ajuste feitos pelo usuário no cadastro do produto.
AJUSTE_ENTRADA = "entrada"
AJUSTE_SAIDA = "saida"
AJUSTE_CONTAGEM = "contagem"


class Movimentacao(NamedTuple):
    data_hora: str
    tipo: str
    quantidade: int
    saldo: int
    origem: str


class MovimentacaoProduto(NamedTuple):
    """Movimentação com os dados do produto, para a tela Estoque."""

    data_hora: str
    tipo: str
    quantidade: int
    saldo: int
    origem: str
    produto_id: int
    nome: str
    cor: str
    tamanho: str


def calcular_ajuste(ajuste: str, estoque: int, quantidade: int) -> tuple[str, int]:
    """Tipo da movimentação e diferença (com sinal) de um ajuste do usuário.

    Na contagem, ``quantidade`` é o total contado; a diferença pode ser zero.
    """
    if ajuste == AJUSTE_ENTRADA:
        return ENTRADA_MANUAL, quantidade
    if ajuste == AJUSTE_SAIDA:
        return SAIDA_MANUAL, -quantidade
    if ajuste == AJUSTE_CONTAGEM:
        diferenca = quantidade - estoque
        return (SAIDA_CONTAGEM if diferenca < 0 else ENTRADA_CONTAGEM), diferenca
    raise ValueError(f"Tipo de ajuste inválido: {ajuste!r}")


class MovimentacaoEstoque:
    @staticmethod
    def registrar(
        cursor: sqlite3.Cursor,
        produto_id: int,
        tipo: str,
        quantidade: int,
        origem: str,
    ) -> int | None:
        """Soma ``quantidade`` (negativa na saída) ao estoque e devolve o saldo.

        ``None``: o produto não existe (itens de bancos antigos); quem chama
        decide se isso é um erro. Usa o cursor da transação de quem chama. Sem a opção "Permitir estoque
        negativo", recusa uma saída que deixe o saldo negativo.
        """
        if tipo not in TIPOS:
            raise ValueError(f"Tipo de movimentação inválido: {tipo!r}")
        cursor.execute("SELECT estoque FROM produtos WHERE id = ?", (produto_id,))
        linha = cursor.fetchone()
        if linha is None:
            return None
        saldo = int(linha[0] or 0) + quantidade
        if quantidade == 0:
            return saldo
        if quantidade < 0 and saldo < 0 and not Produto.estoque_negativo_permitido():
            raise DadoInvalido("quantidade", ESTOQUE_NEGATIVO_RECUSADO)
        cursor.execute(
            "UPDATE produtos SET estoque = ? WHERE id = ?", (saldo, produto_id)
        )
        cursor.execute(
            "INSERT INTO movimentacoes_estoque "
            "(produto_id, tipo, quantidade, saldo, origem) VALUES (?, ?, ?, ?, ?)",
            (produto_id, tipo, quantidade, saldo, origem),
        )
        return saldo

    @staticmethod
    def ajustar(produto_id: int, ajuste: str, quantidade: int, motivo: str) -> int:
        """Ajuste feito pelo usuário (entrada, saída ou contagem), com motivo.

        Devolve o novo estoque. Contagem igual ao estoque não é registrada.
        """
        motivo = " ".join(motivo.split())
        if quantidade < 0 or (quantidade == 0 and ajuste != AJUSTE_CONTAGEM):
            raise DadoInvalido("quantidade", "Informe uma quantidade maior que zero.")
        with base_model.obter_database().transacao() as cursor:
            cursor.execute("SELECT estoque FROM produtos WHERE id = ?", (produto_id,))
            linha = cursor.fetchone()
            if linha is None:
                raise ErroERP(f"Produto ID {produto_id} não encontrado.")
            estoque = int(linha[0] or 0)
            tipo, diferenca = calcular_ajuste(ajuste, estoque, quantidade)
            if diferenca == 0:
                raise DadoInvalido(
                    "quantidade",
                    f"O estoque já é {estoque}: não há diferença para registrar.",
                )
            if not motivo:
                raise DadoInvalido("motivo", "Informe o motivo do ajuste.")
            prefixo = "Contagem" if ajuste == AJUSTE_CONTAGEM else "Ajuste"
            MovimentacaoEstoque.registrar(
                cursor, produto_id, tipo, diferenca, f"{prefixo}: {motivo}"
            )
            return estoque + diferenca

    @staticmethod
    def listar(produto_id: int | None) -> list[Movimentacao]:
        """Movimentações do produto, da mais recente para a mais antiga."""
        if produto_id is None:
            return []
        with base_model.obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT data_hora, tipo, quantidade, saldo, origem "
                "FROM movimentacoes_estoque WHERE produto_id = ? ORDER BY id DESC",
                (produto_id,),
            )
            return [Movimentacao(*linha) for linha in cursor.fetchall()]

    @staticmethod
    def listar_periodo(
        inicio: date | None, fim: date | None
    ) -> list[MovimentacaoProduto]:
        """Movimentações de todos os produtos, da mais recente para a mais antiga.

        Inclui os dias de início e fim; ``None`` deixa o período aberto.
        """
        condicoes, parametros = [], []
        if inicio is not None:
            condicoes.append("m.data_hora >= ?")
            parametros.append(inicio.isoformat())
        if fim is not None:
            condicoes.append("m.data_hora < ?")
            parametros.append((fim + timedelta(days=1)).isoformat())
        filtro = f"WHERE {' AND '.join(condicoes)} " if condicoes else ""
        with base_model.obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT m.data_hora, m.tipo, m.quantidade, m.saldo, m.origem, "
                "p.id, p.nome, COALESCE(p.cor, ''), COALESCE(p.tamanho, '') "
                "FROM movimentacoes_estoque m JOIN produtos p ON p.id = m.produto_id "
                f"{filtro}ORDER BY m.id DESC",
                parametros,
            )
            return [MovimentacaoProduto(*linha) for linha in cursor.fetchall()]
