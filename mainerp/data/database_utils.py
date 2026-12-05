import sqlite3
import time
from collections.abc import Sequence
from typing import Any

from mainerp.data.database import obter_database
from mainerp.data.money import de_centavos


class DatabaseUtils:
    @staticmethod
    def executar_query(query: str, params: Sequence[Any] | None = None) -> Any:
        """Executa query genérica"""
        with obter_database().transacao() as cursor:
            cursor.execute(query, params or ())
            if query.strip().upper().startswith("SELECT"):
                return cursor.fetchall()
            return cursor.lastrowid

    @staticmethod
    def executar_com_retry(
        query: str,
        params: Sequence[Any] | None = None,
        max_tentativas: int = 3,
    ) -> Any:
        """Executa uma query com retry em caso de database locked"""
        tentativa = 0
        while tentativa < max_tentativas:
            try:
                with obter_database().transacao() as cursor:
                    cursor.execute(query, params or ())
                    if query.strip().upper().startswith("SELECT"):
                        return cursor.fetchall()
                    return cursor.lastrowid

            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and tentativa < max_tentativas - 1:
                    tentativa += 1
                    time.sleep(0.1 * tentativa)
                    continue
                else:
                    raise

    @staticmethod
    def buscar_itens_pedido(pedido_id) -> list[tuple]:
        """Itens do pedido, por nome do produto.

        Cada linha: id, produto, nome, quantidade, valor de compra e subtotal (em
        reais), cor, tamanho e referência.
        """
        query = """
            SELECT pi.id, pi.produto_id, p.nome as produto_nome, pi.quantidade,
                   pi.preco_custo_centavos as preco_unitario_centavos,
                   pi.subtotal_centavos, p.cor, p.tamanho, p.referencia
            FROM itens_pedido pi
            INNER JOIN produtos p ON pi.produto_id = p.id
            WHERE pi.pedido_id = ?
            ORDER BY p.nome
        """
        with obter_database().transacao() as cursor:
            cursor.execute(query, (pedido_id,))
            return [
                (
                    *item[:4],
                    float(de_centavos(item[4])),
                    float(de_centavos(item[5])),
                    *item[6:],
                )
                for item in cursor.fetchall()
            ]
