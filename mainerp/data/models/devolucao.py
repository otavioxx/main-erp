"""Consultas e simulação de devoluções e saldo de vales-troca.

Esta etapa apenas calcula; o registro da devolução fica para as próximas.
"""

from typing import NamedTuple

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import obter_database
from mainerp.domain.utils.devolucao_utils import (
    AjusteParcela,
    planejar_abatimento,
    ratear_desconto,
    valor_devolucao,
)


class ItemDevolvivel(NamedTuple):
    """Item de uma venda com o que ainda pode ser devolvido."""

    item_venda_id: int
    produto_id: int
    nome_produto: str
    quantidade_vendida: int
    quantidade_devolvida: int
    valor_liquido_centavos: int

    @property
    def quantidade_disponivel(self) -> int:
        return self.quantidade_vendida - self.quantidade_devolvida


class ItemSimulado(NamedTuple):
    item_venda_id: int
    produto_id: int
    quantidade: int
    valor_centavos: int


class SimulacaoDevolucao(NamedTuple):
    """Resultado do cálculo de uma devolução, sem alterar o banco."""

    venda_id: int
    cliente_id: int
    itens: list[ItemSimulado]
    valor_total_centavos: int
    ajustes_parcelas: list[AjusteParcela]
    valor_abatido_centavos: int
    valor_ressarcir_centavos: int


class Devolucao:
    @staticmethod
    def _buscar_venda(cursor, venda_id):
        cursor.execute(
            "SELECT cliente_id, status, desconto_centavos FROM vendas WHERE id = ?",
            (venda_id,),
        )
        venda = cursor.fetchone()
        if not venda:
            raise ErroERP("Venda não encontrada.")
        cliente_id, status, desconto_centavos = venda
        if status == "cancelada":
            raise ErroERP("Vendas canceladas não podem ter devolução.")
        return cliente_id, desconto_centavos or 0

    @staticmethod
    def _itens_devolviveis(cursor, venda_id) -> list[ItemDevolvivel]:
        _cliente_id, desconto_venda = Devolucao._buscar_venda(cursor, venda_id)
        cursor.execute(
            """
            SELECT iv.id, iv.produto_id, COALESCE(p.nome, ''),
                   COALESCE(iv.quantidade, 0), iv.preco_unitario_centavos,
                   iv.desconto_centavos,
                   (SELECT COALESCE(SUM(idv.quantidade), 0)
                    FROM itens_devolucao idv WHERE idv.item_venda_id = iv.id)
            FROM itens_venda iv
            LEFT JOIN produtos p ON p.id = iv.produto_id
            WHERE iv.venda_id = ?
            ORDER BY iv.id
            """,
            (venda_id,),
        )
        linhas = cursor.fetchall()
        subtotais = [
            quantidade * preco for _i, _p, _n, quantidade, preco, _d, _dv in linhas
        ]
        descontos_gravados = [linha[5] for linha in linhas]
        if desconto_venda > 0 and sum(descontos_gravados) == desconto_venda:
            descontos = descontos_gravados
        else:
            descontos = ratear_desconto(subtotais, min(desconto_venda, sum(subtotais)))

        return [
            ItemDevolvivel(
                item_venda_id=item_id,
                produto_id=produto_id,
                nome_produto=nome,
                quantidade_vendida=quantidade,
                quantidade_devolvida=devolvida,
                valor_liquido_centavos=subtotal - desconto,
            )
            for (
                item_id,
                produto_id,
                nome,
                quantidade,
                _preco,
                _d,
                devolvida,
            ), subtotal, desconto in zip(linhas, subtotais, descontos, strict=True)
        ]

    @staticmethod
    def itens_devolviveis(venda_id) -> list[ItemDevolvivel]:
        """Lista os itens da venda com quantidades e valores líquidos."""
        with obter_database().transacao() as cursor:
            return Devolucao._itens_devolviveis(cursor, venda_id)

    @staticmethod
    def _simular(cursor, venda_id, quantidades: dict[int, int]) -> SimulacaoDevolucao:
        cliente_id, _desconto = Devolucao._buscar_venda(cursor, venda_id)
        itens = {
            item.item_venda_id: item
            for item in Devolucao._itens_devolviveis(cursor, venda_id)
        }
        if not quantidades:
            raise ErroERP("Informe ao menos um item para devolver.")

        simulados = []
        for item_venda_id, quantidade in quantidades.items():
            item = itens.get(item_venda_id)
            if item is None:
                raise ErroERP("O item informado não pertence a esta venda.")
            if (
                not isinstance(quantidade, int)
                or isinstance(quantidade, bool)
                or quantidade <= 0
            ):
                raise ErroERP(
                    "A quantidade devolvida deve ser um número inteiro positivo."
                )
            if quantidade > item.quantidade_disponivel:
                raise ErroERP(
                    f"Quantidade acima do disponível para devolução de "
                    f"{item.nome_produto or 'produto'}: {item.quantidade_disponivel}."
                )
            simulados.append(
                ItemSimulado(
                    item_venda_id,
                    item.produto_id,
                    quantidade,
                    valor_devolucao(
                        item.valor_liquido_centavos,
                        item.quantidade_vendida,
                        item.quantidade_devolvida,
                        quantidade,
                    ),
                )
            )

        valor_total = sum(item.valor_centavos for item in simulados)
        cursor.execute(
            """
            SELECT id, numero_parcela, data_vencimento, valor_parcela_centavos
            FROM duplicatas WHERE venda_id = ? AND status = 'aberto'
            """,
            (venda_id,),
        )
        ajustes, ressarcir = planejar_abatimento(cursor.fetchall(), valor_total)
        return SimulacaoDevolucao(
            venda_id=venda_id,
            cliente_id=cliente_id,
            itens=sorted(simulados),
            valor_total_centavos=valor_total,
            ajustes_parcelas=ajustes,
            valor_abatido_centavos=valor_total - ressarcir,
            valor_ressarcir_centavos=ressarcir,
        )

    @staticmethod
    def simular(venda_id, quantidades: dict[int, int]) -> SimulacaoDevolucao:
        """Calcula valores, abatimento de parcelas e ressarcimento da devolução.

        ``quantidades`` relaciona o id do item da venda à quantidade devolvida.
        """
        with obter_database().transacao() as cursor:
            return Devolucao._simular(cursor, venda_id, quantidades)

    @staticmethod
    def saldo_vale(vale_id) -> int:
        """Saldo do vale-troca em centavos, pela soma dos movimentos."""
        with obter_database().transacao() as cursor:
            cursor.execute("SELECT 1 FROM vales_troca WHERE id = ?", (vale_id,))
            if not cursor.fetchone():
                raise ErroERP("Vale-troca não encontrado.")
            cursor.execute(
                "SELECT COALESCE(SUM(valor_centavos), 0) FROM movimentos_vale WHERE vale_id = ?",
                (vale_id,),
            )
            return cursor.fetchone()[0]

    @staticmethod
    def saldo_vales_cliente(cliente_id) -> int:
        """Soma, em centavos, o saldo de todos os vales-troca do cliente."""
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT COALESCE(SUM(m.valor_centavos), 0)
                FROM movimentos_vale m
                JOIN vales_troca v ON v.id = m.vale_id
                WHERE v.cliente_id = ?
                """,
                (cliente_id,),
            )
            return cursor.fetchone()[0]
