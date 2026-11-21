# \erp\utils\pedido_utils.py
import logging
from typing import Any

from mainerp.core.exceptions import ErroERP
from mainerp.data import database_utils
from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.money import de_centavos, para_centavos
from mainerp.domain.utils.helpers import converter_data_string

logger = logging.getLogger(__name__)


class PedidoUtils:
    @staticmethod
    def salvar_itens_pedido(pedido_id: int, itens: list[dict[str, Any]]) -> bool:
        """Salva quantidade e valores de compra dos itens do pedido."""
        with database_utils.obter_database().transacao() as cursor:
            PedidoUtils._inserir_itens(cursor, pedido_id, itens)
        return True

    @staticmethod
    def _inserir_itens(cursor, pedido_id: int, itens: list[dict[str, Any]]) -> None:
        cursor.executemany(
            """
            INSERT INTO itens_pedido
                (pedido_id, produto_id, quantidade, preco_custo_centavos,
                 subtotal_centavos)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    pedido_id,
                    item["id"],
                    item["quantidade"],
                    para_centavos(item["valor_compra"]),
                    para_centavos(item["subtotal"]),
                )
                for item in itens
            ],
        )

    @staticmethod
    def filtrar_pedidos(
        data_inicio_str: str | None = None,
        data_fim_str: str | None = None,
        fornecedor_id: int | None = None,
        status: str | None = None,
    ) -> list[tuple]:
        """Filtra pedidos com os parâmetros fornecidos"""
        query = """
            SELECT p.id, p.fornecedor_id, p.data_pedido, p.data_recebimento,
                   p.valor_total_centavos, p.valor_frete_centavos,
                   p.desconto_centavos, p.observacao, p.status, f.nome
            FROM pedidos p
            JOIN fornecedores f ON p.fornecedor_id = f.id
            WHERE 1=1
        """
        params = []

        # Converter datas
        data_inicio = (
            converter_data_string(data_inicio_str, "%d/%m/%Y")
            if data_inicio_str
            else None
        )
        data_fim = (
            converter_data_string(data_fim_str, "%d/%m/%Y") if data_fim_str else None
        )

        if data_inicio:
            query += " AND p.data_pedido >= ?"
            params.append(data_inicio.strftime("%Y-%m-%d"))

        if data_fim:
            query += " AND p.data_pedido <= ?"
            params.append(data_fim.strftime("%Y-%m-%d"))

        if fornecedor_id:
            query += " AND p.fornecedor_id = ?"
            params.append(fornecedor_id)

        if status:
            query += " AND p.status = ?"
            params.append(status)

        query += " ORDER BY p.data_pedido DESC"

        resultados = DatabaseUtils.executar_query(query, tuple(params))
        return [
            (
                *pedido[:4],
                float(de_centavos(pedido[4])),
                float(de_centavos(pedido[5])),
                float(de_centavos(pedido[6])),
                *pedido[7:],
            )
            for pedido in resultados
        ]

    @staticmethod
    def receber_pedido(pedido_id: int) -> bool:
        """
        Marca pedido pendente como recebido e atualiza somente o estoque.

        Tudo ocorre em uma única transação; o status só muda se o pedido ainda
        estiver pendente, evitando somar o estoque mais de uma vez.
        """
        try:
            with database_utils.obter_database().transacao() as cursor:
                cursor.execute(
                    """
                    UPDATE pedidos
                    SET status = 'recebido', data_recebimento = date('now')
                    WHERE id = ? AND status = 'pendente'
                    """,
                    (pedido_id,),
                )
                if cursor.rowcount != 1:
                    raise ErroERP(PedidoUtils._mensagem_status_invalido(pedido_id))

                cursor.execute(
                    """
                    SELECT produto_id, quantidade
                    FROM itens_pedido
                    WHERE pedido_id = ?
                    """,
                    (pedido_id,),
                )
                itens = cursor.fetchall()

                if not itens:
                    raise ErroERP("O pedido não possui itens para receber.")

                produtos_atualizados = 0
                for produto_id, quantidade in itens:
                    cursor.execute(
                        """
                        UPDATE produtos
                        SET estoque = estoque + ?
                        WHERE id = ?
                        """,
                        (quantidade, produto_id),
                    )

                    produtos_atualizados += 1
                    logger.debug(
                        "Produto %s recebeu +%s unidades no estoque",
                        produto_id,
                        quantidade,
                    )

            logger.info(
                "Pedido %s marcado como recebido; %s produtos atualizados",
                pedido_id,
                produtos_atualizados,
            )
            return True

        except Exception:
            logger.exception("Erro ao receber pedido %s", pedido_id)
            raise

    @staticmethod
    def cancelar_pedido(pedido_id: int) -> bool:
        """Cancela o pedido somente se ele ainda estiver pendente."""
        with database_utils.obter_database().transacao() as cursor:
            cursor.execute(
                "UPDATE pedidos SET status = 'cancelado' "
                "WHERE id = ? AND status = 'pendente'",
                (pedido_id,),
            )
            if cursor.rowcount != 1:
                raise ErroERP(PedidoUtils._mensagem_status_invalido(pedido_id))
        return True

    @staticmethod
    def _mensagem_status_invalido(pedido_id: int) -> str:
        resultado = DatabaseUtils.executar_query(
            "SELECT status FROM pedidos WHERE id = ?", (pedido_id,)
        )
        if not resultado:
            return "Pedido não encontrado."
        status = resultado[0][0]
        if status == "recebido":
            return "Este pedido já foi recebido."
        if status == "cancelado":
            return "Este pedido está cancelado."
        return f"Pedido com status '{status}' não pode ser alterado."

    @staticmethod
    def calcular_total_pedido_centavos(
        subtotal: int, frete: int = 0, desconto: int = 0
    ) -> int:
        """Calcula o total líquido em centavos, preservando o limite mínimo zero."""
        return max(0, subtotal - desconto + frete)

    @staticmethod
    def calcular_totais_pedido(
        itens: list[dict[str, Any]], frete: float = 0, desconto: float = 0
    ) -> tuple[float, float]:
        """Calcula totais do pedido"""
        subtotal_centavos = sum(para_centavos(item["subtotal"]) for item in itens)
        total_centavos = PedidoUtils.calcular_total_pedido_centavos(
            subtotal_centavos, para_centavos(frete), para_centavos(desconto)
        )
        return (
            float(de_centavos(subtotal_centavos)),
            float(de_centavos(total_centavos)),
        )

    @staticmethod
    def atualizar_pedido(
        pedido_id: int,
        fornecedor_id: int,
        itens: list[dict[str, Any]],
        valor_frete: float,
        observacao: str | None = None,
        desconto: float | None = None,
    ) -> bool:
        """Atualiza somente um pedido pendente; desconto omitido é preservado."""
        with database_utils.obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT status, COALESCE(desconto_centavos, 0)
                FROM pedidos WHERE id = ?
                """,
                (pedido_id,),
            )
            pedido = cursor.fetchone()
            if pedido is None:
                raise ErroERP("Pedido não encontrado.")
            if pedido[0] != "pendente":
                raise ErroERP(PedidoUtils._mensagem_status_invalido(pedido_id))
            desconto_centavos = (
                pedido[1] if desconto is None else para_centavos(desconto)
            )

            subtotal_centavos = sum(para_centavos(item["subtotal"]) for item in itens)
            frete_centavos = para_centavos(valor_frete)
            total_centavos = PedidoUtils.calcular_total_pedido_centavos(
                subtotal_centavos, frete_centavos, desconto_centavos
            )
            cursor.execute(
                """
                UPDATE pedidos
                SET fornecedor_id = ?, valor_total_centavos = ?,
                    valor_frete_centavos = ?, desconto_centavos = ?, observacao = ?
                WHERE id = ? AND status = 'pendente'
                """,
                (
                    fornecedor_id,
                    total_centavos,
                    frete_centavos,
                    desconto_centavos,
                    observacao,
                    pedido_id,
                ),
            )
            if cursor.rowcount != 1:
                raise ErroERP(PedidoUtils._mensagem_status_invalido(pedido_id))

            cursor.execute("DELETE FROM itens_pedido WHERE pedido_id = ?", (pedido_id,))
            PedidoUtils._inserir_itens(cursor, pedido_id, itens)

        return True

    @staticmethod
    def obter_resumo_recebimento(pedido_id: int) -> dict[str, Any]:
        """
        Obtém resumo do que será atualizado ao receber o pedido
        Útil para confirmação antes do recebimento
        """
        try:
            query = """
                SELECT
                    ip.produto_id,
                    p.nome as produto_nome,
                    p.estoque as estoque_atual,
                    ip.preco_custo_centavos as valor_compra_centavos,
                    ip.quantidade
                FROM itens_pedido ip
                JOIN produtos p ON ip.produto_id = p.id
                WHERE ip.pedido_id = ?
            """
            itens = DatabaseUtils.executar_query(query, (pedido_id,))

            resumo = {
                "total_produtos": len(itens),
                "produtos": [],
                "total_investimento": 0,
            }
            total_investimento_centavos = 0

            for item in itens:
                valor_compra = float(de_centavos(item[3]))
                produto_info = {
                    "id": item[0],
                    "nome": item[1],
                    "estoque_atual": item[2],
                    "valor_compra": valor_compra,
                    "quantidade": item[4],
                    "investimento": float(de_centavos(item[3] * item[4])),
                }
                resumo["produtos"].append(produto_info)
                total_investimento_centavos += item[3] * item[4]

            resumo["total_investimento"] = float(
                de_centavos(total_investimento_centavos)
            )

            return resumo

        except Exception as e:
            logger.exception("Erro ao obter resumo do pedido")
            return {"error": str(e)}
