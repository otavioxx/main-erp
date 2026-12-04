"""Vales-troca: emissão, uso nas vendas e saldo.

O saldo de cada vale é a soma dos seus movimentos (``emissao`` positivo,
``uso`` negativo e ``estorno`` positivo). As funções que recebem ``cursor``
participam da transação de quem chama (devolução ou venda).
"""

from datetime import date

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import obter_database

FORMA_VALE = "Vale-troca"


class ValeTroca:
    @staticmethod
    def emitir(cursor, cliente_id: int, devolucao_id: int, valor_centavos: int) -> int:
        """Cria o vale-troca de uma devolução com o movimento de emissão."""
        if valor_centavos <= 0:
            raise ErroERP("O valor do vale-troca deve ser maior que zero.")
        cursor.execute(
            "INSERT INTO vales_troca (cliente_id, devolucao_id, data_emissao) "
            "VALUES (?, ?, ?)",
            (cliente_id, devolucao_id, date.today()),
        )
        vale_id = cursor.lastrowid
        if not isinstance(vale_id, int):
            raise ErroERP("Não foi possível emitir o vale-troca.")
        cursor.execute(
            "INSERT INTO movimentos_vale (vale_id, tipo, valor_centavos) "
            "VALUES (?, 'emissao', ?)",
            (vale_id, valor_centavos),
        )
        return vale_id

    @staticmethod
    def _saldos_por_vale(cursor, cliente_id: int) -> list[tuple[int, int]]:
        """Vales do cliente com saldo, do mais antigo ao mais novo: (id, saldo)."""
        cursor.execute(
            """
            SELECT v.id, COALESCE(SUM(m.valor_centavos), 0) AS saldo
            FROM vales_troca v
            LEFT JOIN movimentos_vale m ON m.vale_id = v.id
            WHERE v.cliente_id = ?
            GROUP BY v.id
            HAVING saldo > 0
            ORDER BY v.data_emissao, v.id
            """,
            (cliente_id,),
        )
        return [(vale_id, saldo) for vale_id, saldo in cursor.fetchall()]

    @staticmethod
    def usar(cursor, cliente_id: int, venda_id: int, valor_centavos: int) -> None:
        """Abate ``valor_centavos`` dos vales do cliente, do mais antigo primeiro."""
        if valor_centavos <= 0:
            raise ErroERP("O valor usado do vale-troca deve ser maior que zero.")
        vales = ValeTroca._saldos_por_vale(cursor, cliente_id)
        if sum(saldo for _, saldo in vales) < valor_centavos:
            raise ErroERP("Saldo de vale-troca insuficiente para o valor informado.")
        restante = valor_centavos
        for vale_id, saldo in vales:
            usado = min(saldo, restante)
            cursor.execute(
                "INSERT INTO movimentos_vale (vale_id, tipo, venda_id, valor_centavos) "
                "VALUES (?, 'uso', ?, ?)",
                (vale_id, venda_id, -usado),
            )
            restante -= usado
            if restante == 0:
                break

    @staticmethod
    def estornar_venda(cursor, venda_id: int) -> int:
        """Devolve a cada vale o que ele pagou da venda; retorna o total estornado."""
        cursor.execute(
            """
            SELECT vale_id, -SUM(valor_centavos) FROM movimentos_vale
            WHERE venda_id = ? AND tipo IN ('uso', 'estorno')
            GROUP BY vale_id
            HAVING -SUM(valor_centavos) > 0
            ORDER BY vale_id
            """,
            (venda_id,),
        )
        estornos = cursor.fetchall()
        for vale_id, valor in estornos:
            cursor.execute(
                "INSERT INTO movimentos_vale (vale_id, tipo, venda_id, valor_centavos) "
                "VALUES (?, 'estorno', ?, ?)",
                (vale_id, venda_id, valor),
            )
        return sum(valor for _, valor in estornos)

    @staticmethod
    def venda_usou_vale(cursor, venda_id: int) -> bool:
        """Indica se a venda tem uso de vale-troca registrado."""
        cursor.execute(
            "SELECT 1 FROM movimentos_vale WHERE venda_id = ? AND tipo = 'uso' LIMIT 1",
            (venda_id,),
        )
        return cursor.fetchone() is not None

    @staticmethod
    def valor_usado_na_venda(cursor, venda_id: int) -> int:
        """Valor líquido de vale usado na venda (usos menos estornos)."""
        cursor.execute(
            """
            SELECT COALESCE(-SUM(valor_centavos), 0) FROM movimentos_vale
            WHERE venda_id = ? AND tipo IN ('uso', 'estorno')
            """,
            (venda_id,),
        )
        return cursor.fetchone()[0]

    @staticmethod
    def emitido_em_devolucoes_da_venda(cursor, venda_id: int) -> int:
        """Valor dos vales emitidos nas devoluções da venda."""
        cursor.execute(
            """
            SELECT COALESCE(SUM(m.valor_centavos), 0)
            FROM movimentos_vale m
            JOIN vales_troca v ON v.id = m.vale_id
            JOIN devolucoes d ON d.id = v.devolucao_id
            WHERE d.venda_id = ? AND m.tipo = 'emissao'
            """,
            (venda_id,),
        )
        return cursor.fetchone()[0]

    @staticmethod
    def vales_em_aberto(cliente_id) -> list[tuple[int, str, int, int]]:
        """Vales do cliente com saldo, do mais antigo ao mais novo.

        Cada linha: id do vale, data de emissão, venda de origem e saldo em centavos.
        """
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT v.id, v.data_emissao, d.venda_id,
                       COALESCE(SUM(m.valor_centavos), 0) AS saldo
                FROM vales_troca v
                JOIN devolucoes d ON d.id = v.devolucao_id
                LEFT JOIN movimentos_vale m ON m.vale_id = v.id
                WHERE v.cliente_id = ?
                GROUP BY v.id
                HAVING saldo > 0
                ORDER BY v.data_emissao, v.id
                """,
                (cliente_id,),
            )
            return cursor.fetchall()

    @staticmethod
    def pago_ao_registrar_venda(venda_id) -> int:
        """Valor, em centavos, pago com vale-troca quando a venda foi registrada.

        Diferente de ``valor_usado_na_venda``, não desconta o estorno do cancelamento.
        """
        with obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT COALESCE(-SUM(valor_centavos), 0) FROM movimentos_vale "
                "WHERE venda_id = ? AND tipo = 'uso'",
                (venda_id,),
            )
            return cursor.fetchone()[0]

    @staticmethod
    def saldo_cliente(cliente_id) -> int:
        """Soma, em centavos, o saldo de todos os vales-troca do cliente."""
        with obter_database().transacao() as cursor:
            return sum(
                saldo for _, saldo in ValeTroca._saldos_por_vale(cursor, cliente_id)
            )
