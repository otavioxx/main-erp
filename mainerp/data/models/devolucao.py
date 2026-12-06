"""Devoluções de vendas e saldo de vales-troca.

Vendas à vista e no crediário; no crediário, a devolução abate as parcelas em
aberto pelo saldo real. O ressarcimento é registrado em dinheiro, Pix ou cartão,
ou emitido como vale-troca nominal ao cliente da venda.
"""

from datetime import date
from typing import Any, NamedTuple

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import obter_database
from mainerp.data.models.movimentacao_estoque import (
    ENTRADA_DEVOLUCAO,
    MovimentacaoEstoque,
)
from mainerp.data.models.vale_troca import FORMA_VALE, ValeTroca
from mainerp.domain.utils.devolucao_utils import (
    AjusteParcela,
    calcular_abatimento_e_ressarcimento,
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
    cor: str = ""
    tamanho: str = ""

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
    # Parte do ressarcimento que volta obrigatoriamente como vale-troca,
    # porque a venda foi paga com vale.
    valor_vale_obrigatorio_centavos: int = 0

    @property
    def valor_livre_centavos(self) -> int:
        """Parte do ressarcimento que pode ser paga na forma escolhida."""
        return self.valor_ressarcir_centavos - self.valor_vale_obrigatorio_centavos


class Devolucao:
    FORMA_VALE = FORMA_VALE
    FORMAS_RESSARCIMENTO = ("Dinheiro", "Pix", "Cartão", FORMA_VALE)

    @staticmethod
    def registrar(
        venda_id,
        quantidades: dict[int, int],
        forma_ressarcimento,
        observacao: str = "",
    ) -> int:
        """Registra a devolução, devolve os itens ao estoque e retorna o id.

        No crediário, reduz as parcelas em aberto das últimas para as primeiras;
        as zeradas passam a ``cancelado``. Com ressarcimento em vale-troca, emite
        o vale para o cliente da venda. Se a venda foi paga com vale, essa parte
        volta sempre como vale, e só o restante segue a forma escolhida. Tudo é
        gravado na mesma transação: se qualquer etapa falhar, nada é alterado.
        """
        with obter_database().transacao() as cursor:
            simulacao = Devolucao._simular(cursor, venda_id, quantidades)
            ressarcir = simulacao.valor_ressarcir_centavos
            if (
                simulacao.valor_livre_centavos > 0
                and forma_ressarcimento not in Devolucao.FORMAS_RESSARCIMENTO
            ):
                raise ErroERP(
                    "Forma de ressarcimento inválida. "
                    "Use Dinheiro, Pix, Cartão ou Vale-troca."
                )
            if ressarcir > 0 and simulacao.valor_livre_centavos == 0:
                forma_ressarcimento = Devolucao.FORMA_VALE
            valor_vale = (
                ressarcir
                if forma_ressarcimento == Devolucao.FORMA_VALE
                else simulacao.valor_vale_obrigatorio_centavos
            )

            cursor.execute(
                """
                INSERT INTO devolucoes
                (venda_id, cliente_id, data_devolucao, valor_total_centavos,
                 valor_abatido_centavos, valor_ressarcido_centavos,
                 forma_ressarcimento, observacao)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    venda_id,
                    simulacao.cliente_id,
                    date.today(),
                    simulacao.valor_total_centavos,
                    simulacao.valor_abatido_centavos,
                    ressarcir,
                    forma_ressarcimento if ressarcir > 0 else None,
                    (observacao or "").strip(),
                ),
            )
            devolucao_id = cursor.lastrowid
            if not isinstance(devolucao_id, int):
                raise ErroERP("Não foi possível registrar a devolução.")
            for ajuste in simulacao.ajustes_parcelas:
                cancelada = ajuste.valor_novo_centavos == 0
                cursor.execute(
                    """
                    UPDATE duplicatas
                    SET valor_parcela_centavos = ?, status = ?
                    WHERE id = ? AND status = 'aberto'
                      AND valor_parcela_centavos = ?
                    """,
                    (
                        ajuste.valor_anterior_centavos
                        if cancelada
                        else ajuste.valor_novo_centavos,
                        "cancelado" if cancelada else "aberto",
                        ajuste.duplicata_id,
                        ajuste.valor_anterior_centavos,
                    ),
                )
                if cursor.rowcount != 1:
                    raise ErroERP(
                        "As parcelas da venda foram alteradas durante a devolução. "
                        "Tente novamente."
                    )
                cursor.execute(
                    """
                    INSERT INTO devolucao_parcelas
                    (devolucao_id, duplicata_id, numero_parcela,
                     valor_anterior_centavos, valor_novo_centavos)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        devolucao_id,
                        ajuste.duplicata_id,
                        ajuste.numero_parcela,
                        ajuste.valor_anterior_centavos,
                        ajuste.valor_novo_centavos,
                    ),
                )
            for item in simulacao.itens:
                cursor.execute(
                    """
                    INSERT INTO itens_devolucao
                    (devolucao_id, item_venda_id, produto_id, quantidade,
                     valor_centavos)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        devolucao_id,
                        item.item_venda_id,
                        item.produto_id,
                        item.quantidade,
                        item.valor_centavos,
                    ),
                )
                saldo = MovimentacaoEstoque.registrar(
                    cursor,
                    item.produto_id,
                    ENTRADA_DEVOLUCAO,
                    item.quantidade,
                    f"Devolução {devolucao_id}",
                )
                if saldo is None:
                    raise ErroERP("Produto da devolução não encontrado.")
            if valor_vale > 0:
                ValeTroca.emitir(cursor, simulacao.cliente_id, devolucao_id, valor_vale)
            return devolucao_id

    @staticmethod
    def listar(data_inicio=None, data_fim=None) -> list[tuple]:
        """Lista devoluções no período (datas ``date``), da mais recente.

        Cada linha: id, data, venda, cliente, valor em centavos, ressarcimento.
        Quando parte do ressarcimento foi em vale-troca e o restante em outra
        forma, o ressarcimento aparece como "Vale-troca + <forma>".
        """
        filtro, parametros = Devolucao._filtro_periodo(data_inicio, data_fim)
        with obter_database().transacao() as cursor:
            cursor.execute(
                f"""
                SELECT d.id, d.data_devolucao, d.venda_id, COALESCE(c.nome, ''),
                       d.valor_total_centavos,
                       CASE WHEN vt.id IS NOT NULL
                                 AND d.forma_ressarcimento <> '{FORMA_VALE}'
                            THEN '{FORMA_VALE} + ' || d.forma_ressarcimento
                            ELSE d.forma_ressarcimento END
                FROM devolucoes d
                LEFT JOIN clientes c ON c.id = d.cliente_id
                LEFT JOIN vales_troca vt ON vt.devolucao_id = d.id
                {filtro}
                ORDER BY d.data_devolucao DESC, d.id DESC
                """,
                parametros,
            )
            return cursor.fetchall()

    @staticmethod
    def _filtro_periodo(data_inicio, data_fim) -> tuple[str, list]:
        """Cláusula WHERE e parâmetros do período (datas ``date`` ou ``None``)."""
        condicoes, parametros = [], []
        if data_inicio:
            condicoes.append("d.data_devolucao >= ?")
            parametros.append(data_inicio)
        if data_fim:
            condicoes.append("d.data_devolucao <= ?")
            parametros.append(data_fim)
        filtro = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
        return filtro, parametros

    @staticmethod
    def listar_para_relatorio(data_inicio=None, data_fim=None) -> list[tuple]:
        """Devoluções do período (datas ``date``), da mais recente, com os valores.

        Cada linha: id, data, venda, cliente, valor devolvido, abatido nas
        parcelas e ressarcido (centavos), forma gravada do ressarcimento e valor
        emitido em vale-troca (centavos; 0 sem vale).
        """
        filtro, parametros = Devolucao._filtro_periodo(data_inicio, data_fim)
        with obter_database().transacao() as cursor:
            cursor.execute(
                f"""
                SELECT d.id, d.data_devolucao, d.venda_id, COALESCE(c.nome, ''),
                       d.valor_total_centavos, d.valor_abatido_centavos,
                       d.valor_ressarcido_centavos, d.forma_ressarcimento,
                       (SELECT COALESCE(SUM(m.valor_centavos), 0)
                          FROM movimentos_vale m
                          JOIN vales_troca vt ON vt.id = m.vale_id
                         WHERE vt.devolucao_id = d.id AND m.tipo = 'emissao')
                FROM devolucoes d
                LEFT JOIN clientes c ON c.id = d.cliente_id
                {filtro}
                ORDER BY d.data_devolucao DESC, d.id DESC
                """,
                parametros,
            )
            return cursor.fetchall()

    @staticmethod
    def total_devolvido_por_venda() -> dict[int, int]:
        """Valor já devolvido de cada venda com devolução, em centavos."""
        with obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT venda_id, SUM(valor_total_centavos) FROM devolucoes "
                "GROUP BY venda_id"
            )
            return {venda_id: total or 0 for venda_id, total in cursor.fetchall()}

    @staticmethod
    def listar_da_venda(venda_id) -> list[tuple]:
        """Devoluções da venda, da mais antiga, como foram registradas.

        Cada linha: id, data, valor devolvido, abatido nas parcelas e ressarcido
        (centavos) e forma do ressarcimento (``None`` sem ressarcimento), como em
        ``listar``.
        """
        with obter_database().transacao() as cursor:
            cursor.execute(
                f"""
                SELECT d.id, d.data_devolucao, d.valor_total_centavos,
                       d.valor_abatido_centavos, d.valor_ressarcido_centavos,
                       CASE WHEN vt.id IS NOT NULL
                                 AND d.forma_ressarcimento <> '{FORMA_VALE}'
                            THEN '{FORMA_VALE} + ' || d.forma_ressarcimento
                            ELSE d.forma_ressarcimento END
                FROM devolucoes d
                LEFT JOIN vales_troca vt ON vt.devolucao_id = d.id
                WHERE d.venda_id = ?
                ORDER BY d.data_devolucao, d.id
                """,
                (venda_id,),
            )
            return cursor.fetchall()

    @staticmethod
    def dados_comprovante(devolucao_id) -> dict[str, Any]:
        """Reúne os dados do comprovante de uma devolução."""
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT d.id, d.data_devolucao, d.venda_id, v.data_venda,
                       COALESCE(c.nome, ''), c.cpf_cnpj, d.valor_total_centavos,
                       d.valor_abatido_centavos, d.valor_ressarcido_centavos,
                       d.forma_ressarcimento, d.observacao, vt.id,
                       (SELECT COALESCE(SUM(m.valor_centavos), 0)
                          FROM movimentos_vale m
                         WHERE m.vale_id = vt.id AND m.tipo = 'emissao')
                FROM devolucoes d
                LEFT JOIN vendas v ON v.id = d.venda_id
                LEFT JOIN clientes c ON c.id = d.cliente_id
                LEFT JOIN vales_troca vt ON vt.devolucao_id = d.id
                WHERE d.id = ?
                """,
                (devolucao_id,),
            )
            linha = cursor.fetchone()
            if not linha:
                raise ErroERP("Devolução não encontrada.")
            cursor.execute(
                """
                SELECT i.produto_id, COALESCE(p.nome, ''), COALESCE(p.cor, ''),
                       COALESCE(p.tamanho, ''), i.quantidade, i.valor_centavos
                FROM itens_devolucao i
                LEFT JOIN produtos p ON p.id = i.produto_id
                WHERE i.devolucao_id = ?
                ORDER BY i.id
                """,
                (devolucao_id,),
            )
            itens = cursor.fetchall()
            cursor.execute(
                """
                SELECT numero_parcela, valor_anterior_centavos, valor_novo_centavos
                FROM devolucao_parcelas
                WHERE devolucao_id = ?
                ORDER BY numero_parcela
                """,
                (devolucao_id,),
            )
            parcelas = cursor.fetchall()
        chaves = (
            "id",
            "data_devolucao",
            "venda_id",
            "data_venda",
            "cliente_nome",
            "cpf_cnpj",
            "valor_total_centavos",
            "valor_abatido_centavos",
            "valor_ressarcido_centavos",
            "forma_ressarcimento",
            "observacao",
            "vale_id",
            "valor_vale_centavos",
        )
        return dict(zip(chaves, linha, strict=True)) | {
            "itens": itens,
            "parcelas": parcelas,
        }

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
                    FROM itens_devolucao idv WHERE idv.item_venda_id = iv.id),
                   COALESCE(p.cor, ''), COALESCE(p.tamanho, '')
            FROM itens_venda iv
            LEFT JOIN produtos p ON p.id = iv.produto_id
            WHERE iv.venda_id = ?
            ORDER BY iv.id
            """,
            (venda_id,),
        )
        linhas = cursor.fetchall()
        subtotais = [linha[3] * linha[4] for linha in linhas]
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
                cor=cor,
                tamanho=tamanho,
            )
            for (
                item_id,
                produto_id,
                nome,
                quantidade,
                _preco,
                _d,
                devolvida,
                cor,
                tamanho,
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
        todos = Devolucao._itens_devolviveis(cursor, venda_id)
        itens = {item.item_venda_id: item for item in todos}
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
            SELECT COALESCE(SUM(valor_total_centavos), 0),
                   COALESCE(SUM(valor_ressarcido_centavos), 0)
            FROM devolucoes WHERE venda_id = ?
            """,
            (venda_id,),
        )
        devolvido_antes, ressarcido_antes = cursor.fetchone()
        valor_restante = max(
            0,
            sum(item.valor_liquido_centavos for item in todos)
            - devolvido_antes
            - valor_total,
        )
        cursor.execute(
            """
            SELECT id, numero_parcela, data_vencimento, valor_parcela_centavos
            FROM duplicatas WHERE venda_id = ? AND status = 'aberto'
            """,
            (venda_id,),
        )
        parcelas = cursor.fetchall()
        abatido, ressarcir = calcular_abatimento_e_ressarcimento(
            valor_total,
            valor_restante,
            Devolucao._valor_pago(cursor, venda_id) - ressarcido_antes,
            sum(parcela[3] for parcela in parcelas),
        )
        ajustes, _excedente = planejar_abatimento(parcelas, abatido)
        vale_pendente = max(
            0,
            ValeTroca.valor_usado_na_venda(cursor, venda_id)
            - ValeTroca.emitido_em_devolucoes_da_venda(cursor, venda_id),
        )
        return SimulacaoDevolucao(
            venda_id=venda_id,
            cliente_id=cliente_id,
            itens=sorted(simulados),
            valor_total_centavos=valor_total,
            ajustes_parcelas=ajustes,
            valor_abatido_centavos=abatido,
            valor_ressarcir_centavos=ressarcir,
            valor_vale_obrigatorio_centavos=min(ressarcir, vale_pendente),
        )

    @staticmethod
    def _valor_pago(cursor, venda_id) -> int:
        """Entrada, vale usado e recebimentos no crediário; o total à vista."""
        cursor.execute(
            """
            SELECT forma_pagamento, total_centavos, valor_entrada_centavos
            FROM vendas WHERE id = ?
            """,
            (venda_id,),
        )
        forma, total, entrada = cursor.fetchone()
        if forma != "Crediario":
            return total or 0
        cursor.execute(
            """
            SELECT COALESCE(SUM(valor_recebido_centavos), 0)
            FROM duplicatas_pagas WHERE venda_id = ?
            """,
            (venda_id,),
        )
        recebido = cursor.fetchone()[0]
        return (
            (entrada or 0) + recebido + ValeTroca.valor_usado_na_venda(cursor, venda_id)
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
        return ValeTroca.saldo_cliente(cliente_id)
