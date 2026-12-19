"""Inventário de estoque: contagem salva, conferida e lançada de uma vez.

Cada contagem guarda o estoque do sistema e as peças em condicional daquele
momento. A diferença é ``contado + em condicional - estoque``: as peças com
clientes continuam no estoque, mas não estão na loja para contar. Ao finalizar,
lança-se a diferença (EC ou SC), e as vendas feitas depois da contagem seguem
valendo. Produto do inventário sem contagem vale como nenhuma peça na loja.
Só um inventário fica aberto por vez, para não lançar em dobro.
"""

import sqlite3
from collections.abc import Iterable
from typing import NamedTuple

from mainerp.core.exceptions import DadoInvalido, ErroERP
from mainerp.data.models import base_model
from mainerp.data.models.movimentacao_estoque import (
    ENTRADA_CONTAGEM,
    ENTRADA_MANUAL,
    SAIDA_CONTAGEM,
    SAIDA_MANUAL,
    MovimentacaoEstoque,
)

ABERTO = "aberto"
FINALIZADO = "finalizado"
CANCELADO = "cancelado"
SITUACOES = {ABERTO: "Aberto", FINALIZADO: "Finalizado", CANCELADO: "Cancelado"}

AJUSTES_DO_USUARIO = (ENTRADA_MANUAL, SAIDA_MANUAL, ENTRADA_CONTAGEM, SAIDA_CONTAGEM)

_EM_CONDICIONAL = (
    "(SELECT COALESCE(SUM(ic.quantidade), 0) FROM itens_condicional ic "
    "JOIN condicionais c ON c.id = ic.condicional_id "
    "WHERE ic.produto_id = p.id AND c.status = 'ativa')"
)
# Sem estoque gravado (não contado, em inventário não finalizado), é NULL.
_DIFERENCA = "(COALESCE(i.contado, 0) + i.em_condicional - i.estoque)"


class InventarioResumo(NamedTuple):
    id: int
    escopo: str
    status: str
    aberto_em: str
    encerrado_em: str | None
    produtos: int
    contados: int
    sobras: int
    faltas: int


class ItemInventario(NamedTuple):
    """Produto do inventário; sem contagem, o estoque e o reservado são os atuais.

    ``zerado``: não foi contado e o inventário foi finalizado; o estoque e o
    reservado são os do encerramento.
    """

    produto_id: int
    nome: str
    cor: str
    tamanho: str
    contado: int | None
    em_condicional: int
    estoque: int
    zerado: bool = False

    @property
    def diferenca(self) -> int | None:
        if self.contado is None and not self.zerado:
            return None
        return (self.contado or 0) + self.em_condicional - self.estoque


class Inventario:
    @staticmethod
    def abrir(escopo: str, produto_ids: Iterable[int]) -> int:
        """Abre o inventário com os produtos a contar e devolve o número."""
        ids = list(dict.fromkeys(produto_ids))
        if not ids:
            raise DadoInvalido("produtos", "Nenhum produto para contar.")
        with base_model.obter_database().transacao() as cursor:
            cursor.execute("SELECT id FROM inventarios WHERE status = ?", (ABERTO,))
            aberto = cursor.fetchone()
            if aberto is not None:
                raise ErroERP(
                    f"O inventário nº {aberto[0]} está aberto. Finalize-o ou "
                    "cancele-o antes de abrir outro."
                )
            cursor.execute("INSERT INTO inventarios (escopo) VALUES (?)", (escopo,))
            inventario_id = int(cursor.lastrowid or 0)
            cursor.executemany(
                "INSERT INTO inventario_itens (inventario_id, produto_id) "
                "VALUES (?, ?)",
                [(inventario_id, produto_id) for produto_id in ids],
            )
            return inventario_id

    @staticmethod
    def listar() -> list[InventarioResumo]:
        """Inventários, do mais recente para o mais antigo."""
        with base_model.obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT v.id, v.escopo, v.status, v.aberto_em, v.encerrado_em, "
                "COUNT(i.id), COUNT(i.contado), "
                f"COALESCE(SUM(MAX({_DIFERENCA}, 0)), 0), "
                f"COALESCE(SUM(MAX(-{_DIFERENCA}, 0)), 0) "
                "FROM inventarios v "
                "LEFT JOIN inventario_itens i ON i.inventario_id = v.id "
                "GROUP BY v.id ORDER BY v.id DESC"
            )
            return [InventarioResumo(*linha) for linha in cursor.fetchall()]

    @staticmethod
    def itens(inventario_id: int) -> list[ItemInventario]:
        """Produtos do inventário, por código."""
        with base_model.obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT p.id, p.nome, COALESCE(p.cor, ''), COALESCE(p.tamanho, ''), "
                f"i.contado, COALESCE(i.em_condicional, {_EM_CONDICIONAL}), "
                "COALESCE(i.estoque, p.estoque, 0), "
                "i.contado IS NULL AND i.estoque IS NOT NULL "
                "FROM inventario_itens i JOIN produtos p ON p.id = i.produto_id "
                "WHERE i.inventario_id = ? ORDER BY p.id",
                (inventario_id,),
            )
            return [
                ItemInventario(*linha[:-1], zerado=bool(linha[-1]))
                for linha in cursor.fetchall()
            ]

    @staticmethod
    def _exigir_aberto(cursor: sqlite3.Cursor, inventario_id: int) -> None:
        cursor.execute("SELECT status FROM inventarios WHERE id = ?", (inventario_id,))
        linha = cursor.fetchone()
        if linha is None:
            raise ErroERP(f"Inventário nº {inventario_id} não encontrado.")
        if linha[0] != ABERTO:
            raise ErroERP(f"O inventário nº {inventario_id} já foi encerrado.")

    @staticmethod
    def contar(
        inventario_id: int, produto_id: int, quantidade: int, *, somar: bool = False
    ) -> int:
        """Grava o que há na loja e devolve o total contado do produto.

        ``somar`` acrescenta à contagem anterior (leitura da etiqueta). Um
        produto de fora do inventário passa a fazer parte dele.
        """
        if quantidade < 0:
            raise DadoInvalido("quantidade", "A quantidade não pode ser negativa.")
        with base_model.obter_database().transacao() as cursor:
            Inventario._exigir_aberto(cursor, inventario_id)
            cursor.execute(
                f"SELECT COALESCE(p.estoque, 0), {_EM_CONDICIONAL}, "
                "(SELECT COALESCE(MAX(id), 0) FROM movimentacoes_estoque) "
                "FROM produtos p WHERE p.id = ?",
                (produto_id,),
            )
            atual = cursor.fetchone()
            if atual is None:
                raise ErroERP(f"Produto ID {produto_id} não encontrado.")
            estoque, em_condicional, movimentacao_id = atual
            if somar:
                cursor.execute(
                    "SELECT contado, estoque, em_condicional FROM inventario_itens "
                    "WHERE inventario_id = ? AND produto_id = ? "
                    "AND contado IS NOT NULL",
                    (inventario_id, produto_id),
                )
                anterior = cursor.fetchone()
                if anterior is not None:
                    # Não dá para saber se as peças que saíram já estavam contadas.
                    if anterior[1:] != (estoque, em_condicional):
                        raise DadoInvalido(
                            "quantidade",
                            f"O estoque do produto {produto_id} mudou depois de "
                            f"{anterior[0]} peça(s) contada(s). Conte de novo e "
                            "informe o total que está na loja em Alterar contagem.",
                        )
                    quantidade += anterior[0]
            cursor.execute(
                "INSERT INTO inventario_itens (inventario_id, produto_id, contado, "
                "estoque, em_condicional, movimentacao_id) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (inventario_id, produto_id) DO UPDATE SET "
                "contado = excluded.contado, estoque = excluded.estoque, "
                "em_condicional = excluded.em_condicional, "
                "movimentacao_id = excluded.movimentacao_id",
                (
                    inventario_id,
                    produto_id,
                    quantidade,
                    estoque,
                    em_condicional,
                    movimentacao_id,
                ),
            )
            return quantidade

    @staticmethod
    def limpar_contagem(inventario_id: int, produto_id: int) -> None:
        """O produto volta a "não contado"."""
        with base_model.obter_database().transacao() as cursor:
            Inventario._exigir_aberto(cursor, inventario_id)
            cursor.execute(
                "UPDATE inventario_itens SET contado = NULL, estoque = NULL, "
                "em_condicional = NULL, movimentacao_id = NULL "
                "WHERE inventario_id = ? AND produto_id = ?",
                (inventario_id, produto_id),
            )

    @staticmethod
    def finalizar(inventario_id: int) -> int:
        """Lança as diferenças e encerra; devolve quantos produtos mudaram.

        Os não contados ficam só com as peças em condicional (zero, se não houver).
        Qualquer recusa desfaz tudo.
        """
        with base_model.obter_database().transacao() as cursor:
            Inventario._exigir_aberto(cursor, inventario_id)
            cursor.execute(
                "SELECT COUNT(contado) FROM inventario_itens WHERE inventario_id = ?",
                (inventario_id,),
            )
            if not cursor.fetchone()[0]:
                raise DadoInvalido("contado", "Nenhum produto foi contado.")
            # "contado" continua NULL, para distinguir do que foi contado como zero.
            cursor.execute(
                "UPDATE inventario_itens SET (estoque, em_condicional, "
                f"movimentacao_id) = (SELECT COALESCE(p.estoque, 0), {_EM_CONDICIONAL}, "
                "(SELECT COALESCE(MAX(id), 0) FROM movimentacoes_estoque) "
                "FROM produtos p WHERE p.id = inventario_itens.produto_id) "
                "WHERE inventario_id = ? AND contado IS NULL",
                (inventario_id,),
            )
            cursor.execute(
                f"SELECT i.produto_id, p.nome, {_DIFERENCA}, EXISTS ("
                "SELECT 1 FROM movimentacoes_estoque m "
                "WHERE m.produto_id = i.produto_id AND m.id > i.movimentacao_id "
                f"AND m.tipo IN ({', '.join('?' * len(AJUSTES_DO_USUARIO))})) "
                "FROM inventario_itens i JOIN produtos p ON p.id = i.produto_id "
                "WHERE i.inventario_id = ? ORDER BY i.produto_id",
                (*AJUSTES_DO_USUARIO, inventario_id),
            )
            alterados = 0
            for produto_id, nome, diferenca, ajustado in cursor.fetchall():
                if diferenca == 0:
                    continue
                produto = f"{produto_id} - {nome}"
                if ajustado:
                    raise DadoInvalido(
                        "contado",
                        f"O estoque do produto {produto} foi ajustado depois da "
                        "contagem. Conte-o de novo antes de finalizar.",
                    )
                try:
                    MovimentacaoEstoque.registrar(
                        cursor,
                        produto_id,
                        SAIDA_CONTAGEM if diferenca < 0 else ENTRADA_CONTAGEM,
                        diferenca,
                        f"Inventário nº {inventario_id}",
                    )
                except DadoInvalido as erro:
                    raise DadoInvalido(
                        "contado", f"Produto {produto}: {erro} Conte-o de novo."
                    ) from erro
                alterados += 1
            Inventario._encerrar(cursor, inventario_id, FINALIZADO)
            return alterados

    @staticmethod
    def cancelar(inventario_id: int) -> None:
        """Encerra sem mudar o estoque; as contagens ficam para consulta."""
        with base_model.obter_database().transacao() as cursor:
            Inventario._exigir_aberto(cursor, inventario_id)
            Inventario._encerrar(cursor, inventario_id, CANCELADO)

    @staticmethod
    def _encerrar(cursor: sqlite3.Cursor, inventario_id: int, status: str) -> None:
        cursor.execute(
            "UPDATE inventarios SET status = ?, "
            "encerrado_em = datetime('now', 'localtime') WHERE id = ?",
            (status, inventario_id),
        )
