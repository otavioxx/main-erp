# \erp\model\duplicata.py
import logging
from datetime import date, datetime, timedelta

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import obter_database
from mainerp.data.money import de_centavos, para_centavos

logger = logging.getLogger(__name__)

# Intervalo entre os vencimentos das parcelas criadas na venda.
PRAZO_ENTRE_PARCELAS = timedelta(days=30)


def _converter_valores_duplicatas(linhas, aberta):
    if aberta:
        return [
            (*linha[:4], float(de_centavos(linha[4])), *linha[5:]) for linha in linhas
        ]
    return [
        (
            *linha[:4],
            float(de_centavos(linha[4])),
            float(de_centavos(linha[5])),
            *linha[6:],
        )
        for linha in linhas
    ]


class Duplicata:
    @staticmethod
    def _criar_parcela_pendente(
        cursor, venda_id, cliente_id, numero_parcela, data_vencimento, valor_centavos
    ):
        """Cria a próxima parcela para um saldo que não pôde ser redistribuído."""
        cursor.execute(
            """
            SELECT COALESCE(MAX(numero_parcela), 0) + 1
            FROM (
                SELECT numero_parcela FROM duplicatas WHERE venda_id = ?
                UNION ALL
                SELECT numero_parcela FROM duplicatas_pagas WHERE venda_id = ?
            )
            """,
            (venda_id, venda_id),
        )
        proximo_numero = max(numero_parcela + 1, cursor.fetchone()[0])
        cursor.execute(
            """
            INSERT INTO duplicatas
            (venda_id, cliente_id, numero_parcela, valor_parcela_centavos,
             data_vencimento, status)
            VALUES (?, ?, ?, ?, ?, 'aberto')
            """,
            (
                venda_id,
                cliente_id,
                proximo_numero,
                valor_centavos,
                (
                    date.fromisoformat(str(data_vencimento)[:10]) + PRAZO_ENTRE_PARCELAS
                ).isoformat(),
            ),
        )

    def __init__(
        self,
        id=None,
        venda_id=None,
        cliente_id=None,
        numero_parcela=1,
        valor_parcela=0.0,
        data_vencimento=None,
        data_pagamento=None,
        status="aberto",
    ):
        self.id = id
        self.venda_id = venda_id
        self.cliente_id = cliente_id
        self.numero_parcela = numero_parcela
        self.valor_parcela = valor_parcela
        self.data_vencimento = data_vencimento
        self.data_pagamento = data_pagamento
        self.status = status

    def salvar(self):
        with obter_database().transacao() as cursor:
            if self.id:
                cursor.execute(
                    """
                    UPDATE duplicatas SET venda_id=?, cliente_id=?, numero_parcela=?,
                    valor_parcela_centavos=?,
                    data_vencimento=?, data_pagamento=?, status=?
                    WHERE id=?
                """,
                    (
                        self.venda_id,
                        self.cliente_id,
                        self.numero_parcela,
                        para_centavos(self.valor_parcela),
                        self.data_vencimento,
                        self.data_pagamento,
                        self.status,
                        self.id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO duplicatas (venda_id, cliente_id, numero_parcela,
                    valor_parcela_centavos, data_vencimento,
                    data_pagamento, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.venda_id,
                        self.cliente_id,
                        self.numero_parcela,
                        para_centavos(self.valor_parcela),
                        self.data_vencimento,
                        self.data_pagamento,
                        self.status,
                    ),
                )
                self.id = cursor.lastrowid

            return self.id

    @staticmethod
    def criar_parcelas(
        venda_id, cliente_id, valor_financiado, parcelas, data_primeiro_vencimento
    ):
        """Cria parcelas em centavos baseadas no valor financiado."""
        valores = Duplicata.dividir_em_parcelas(
            para_centavos(valor_financiado), parcelas
        )
        duplicatas = []

        with obter_database().transacao() as cursor:
            for i, valor_parcela_centavos in enumerate(valores):
                valor_parcela = float(de_centavos(valor_parcela_centavos))
                data_vencimento = data_primeiro_vencimento + PRAZO_ENTRE_PARCELAS * i

                cursor.execute(
                    """
                INSERT INTO duplicatas
                (venda_id, cliente_id, numero_parcela, valor_parcela_centavos,
                 data_vencimento, status)
                VALUES (?, ?, ?, ?, ?, 'aberto')
                """,
                    (
                        venda_id,
                        cliente_id,
                        i + 1,
                        valor_parcela_centavos,
                        data_vencimento,
                    ),
                )

                duplicata = Duplicata(
                    id=cursor.lastrowid,
                    venda_id=venda_id,
                    cliente_id=cliente_id,
                    numero_parcela=i + 1,
                    valor_parcela=valor_parcela,
                    data_vencimento=data_vencimento,
                    status="aberto",
                )
                duplicatas.append(duplicata)

        return duplicatas

    @staticmethod
    def buscar_por_venda(venda_id):
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT id, venda_id, cliente_id, numero_parcela,
                       valor_parcela_centavos, data_vencimento, data_pagamento, status
                FROM duplicatas
                WHERE venda_id = ?
                ORDER BY numero_parcela
                """,
                (venda_id,),
            )
            return [
                (*row[:4], float(de_centavos(row[4])), *row[5:])
                for row in cursor.fetchall()
            ]

    @staticmethod
    def dividir_em_parcelas(valor_centavos: int, parcelas: int) -> list[int]:
        """Valores das parcelas criadas na venda: iguais, com o resto na última."""
        base = valor_centavos // parcelas
        return [base] * (parcelas - 1) + [valor_centavos - base * (parcelas - 1)]

    @staticmethod
    def vencimentos_por_parcela(venda_id) -> dict[int, str]:
        """Vencimento (data ISO) de cada número de parcela da venda, aberta ou paga.

        Recebimentos e devoluções não mudam os vencimentos; vale o primeiro
        encontrado para cada número.
        """
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT numero_parcela, MIN(data_vencimento) FROM (
                    SELECT numero_parcela, data_vencimento
                    FROM duplicatas WHERE venda_id = ?
                    UNION ALL
                    SELECT numero_parcela, data_vencimento
                    FROM duplicatas_pagas WHERE venda_id = ?
                )
                WHERE data_vencimento IS NOT NULL
                GROUP BY numero_parcela
                """,
                (venda_id, venda_id),
            )
            return {numero: str(data)[:10] for numero, data in cursor.fetchall()}

    @staticmethod
    def _registrar_pagamento(
        cursor,
        venda_id,
        cliente_id,
        numero_parcela,
        valor_original_centavos,
        valor_recebido_centavos,
        data_vencimento,
        data_pagamento,
        forma_pagamento,
        recebido_por=None,
    ) -> int:
        """Grava o pagamento em ``duplicatas_pagas`` e devolve o id do registro."""
        cursor.execute(
            """
            INSERT INTO duplicatas_pagas
            (venda_id, cliente_id, numero_parcela,
             valor_original_centavos, valor_recebido_centavos, data_vencimento,
             data_pagamento, forma_pagamento, recebido_por)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                venda_id,
                cliente_id,
                numero_parcela,
                valor_original_centavos,
                valor_recebido_centavos,
                data_vencimento,
                data_pagamento,
                forma_pagamento,
                recebido_por,
            ),
        )
        return cursor.lastrowid or 0

    @staticmethod
    def quem_recebeu(venda_id) -> dict[int, str]:
        """Quem recebeu pelo navegador, pelo id do pagamento da venda."""
        with obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT id, recebido_por FROM duplicatas_pagas "
                "WHERE venda_id = ? AND recebido_por IS NOT NULL",
                (venda_id,),
            )
            return dict(cursor.fetchall())

    @staticmethod
    def buscar_para_recebimento():
        """Busca parcelas abertas e pagas no formato consumido pela tela de recebimentos.

        O último campo é o valor recebido (``None`` nas parcelas em aberto).
        """
        query = """
            SELECT
                d.id,
                d.cliente_id,
                d.venda_id,
                d.numero_parcela,
                d.valor_parcela_centavos as valor,
                d.data_vencimento,
                NULL as data_pagamento,
                'aberto' as status,
                c.nome as cliente_nome,
                v.total_centavos as venda_total,
                v.data_venda,
                NULL as forma_pagamento,
                0 as is_paga,
                NULL as valor_recebido
            FROM duplicatas d
            LEFT JOIN clientes c ON d.cliente_id = c.id
            LEFT JOIN vendas v ON d.venda_id = v.id
            WHERE d.status = 'aberto'

            UNION ALL

            SELECT
                dp.id,
                dp.cliente_id,
                dp.venda_id,
                dp.numero_parcela,
                dp.valor_original_centavos as valor,
                dp.data_vencimento,
                dp.data_pagamento,
                'pago' as status,
                c.nome as cliente_nome,
                v.total_centavos as venda_total,
                v.data_venda,
                dp.forma_pagamento,
                1 as is_paga,
                dp.valor_recebido_centavos as valor_recebido
            FROM duplicatas_pagas dp
            LEFT JOIN clientes c ON dp.cliente_id = c.id
            LEFT JOIN vendas v ON dp.venda_id = v.id
            ORDER BY status, data_vencimento
        """
        with obter_database().transacao() as cursor:
            cursor.execute(query)
            return [
                (
                    *dados[:4],
                    float(de_centavos(dados[4])),
                    *dados[5:9],
                    float(de_centavos(dados[9])) if dados[9] is not None else 0.0,
                    *dados[10:13],
                    float(de_centavos(dados[13])) if dados[13] is not None else None,
                )
                for dados in cursor.fetchall()
            ]

    @staticmethod
    def contar_parcelas_por_venda(venda_id):
        with obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM duplicatas "
                "WHERE venda_id = ? AND status = 'aberto'",
                (venda_id,),
            )
            abertas = cursor.fetchone()[0] or 0
            cursor.execute(
                "SELECT COUNT(*) FROM duplicatas_pagas WHERE venda_id = ?",
                (venda_id,),
            )
            pagas = cursor.fetchone()[0] or 0
        return abertas + pagas

    @staticmethod
    def buscar_por_status(status):
        """Busca duplicatas por status"""
        with obter_database().transacao() as cursor:
            if status == "aberto":
                cursor.execute("""
                    SELECT d.id, d.venda_id, d.cliente_id, d.numero_parcela,
                           d.valor_parcela_centavos, d.data_vencimento, d.data_pagamento,
                           d.status, c.nome as cliente_nome
                    FROM duplicatas d
                    LEFT JOIN clientes c ON d.cliente_id = c.id
                    WHERE d.status = 'aberto'
                    ORDER BY d.data_vencimento
                """)
            else:
                cursor.execute("""
                    SELECT dp.id, dp.venda_id, dp.cliente_id, dp.numero_parcela,
                           dp.valor_original_centavos, dp.valor_recebido_centavos,
                           dp.data_vencimento, dp.data_pagamento, dp.forma_pagamento,
                           dp.created_at, c.nome as cliente_nome
                    FROM duplicatas_pagas dp
                    LEFT JOIN clientes c ON dp.cliente_id = c.id
                    ORDER BY dp.data_pagamento DESC
                """)
            return _converter_valores_duplicatas(cursor.fetchall(), status == "aberto")

    @staticmethod
    def buscar_por_cliente(cliente_id):
        """Busca duplicatas por cliente"""
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT d.id, d.venda_id, d.cliente_id, d.numero_parcela,
                       d.valor_parcela_centavos, d.data_vencimento, d.data_pagamento,
                       d.status, c.nome as cliente_nome
                FROM duplicatas d
                LEFT JOIN clientes c ON d.cliente_id = c.id
                WHERE d.cliente_id = ? AND d.status = 'aberto'
                ORDER BY d.data_vencimento
            """,
                (cliente_id,),
            )

            abertas = cursor.fetchall()

            cursor.execute(
                """
                SELECT dp.id, dp.venda_id, dp.cliente_id, dp.numero_parcela,
                       dp.valor_original_centavos, dp.valor_recebido_centavos,
                       dp.data_vencimento, dp.data_pagamento, dp.forma_pagamento,
                       dp.created_at, c.nome as cliente_nome
                FROM duplicatas_pagas dp
                LEFT JOIN clientes c ON dp.cliente_id = c.id
                WHERE dp.cliente_id = ?
                ORDER BY dp.data_pagamento DESC
            """,
                (cliente_id,),
            )

            pagas = cursor.fetchall()

            return _converter_valores_duplicatas(
                abertas, aberta=True
            ) + _converter_valores_duplicatas(pagas, aberta=False)

    @staticmethod
    def _buscar_parcelas_restantes(cursor, venda_id, duplicata_id):
        cursor.execute(
            """
            SELECT id, numero_parcela, valor_parcela_centavos, cliente_id,
                   data_vencimento
            FROM duplicatas
            WHERE venda_id = ? AND id != ? AND status = 'aberto'
            ORDER BY data_vencimento, numero_parcela
            """,
            (venda_id, duplicata_id),
        )
        return cursor.fetchall()

    @staticmethod
    def _validar_valor_recebido(valor_recebido_centavos, saldo_centavos):
        if valor_recebido_centavos <= 0:
            raise ErroERP("O valor recebido deve ser maior que zero.")
        if valor_recebido_centavos > saldo_centavos:
            saldo = f"{de_centavos(saldo_centavos):.2f}".replace(".", ",")
            raise ErroERP(
                "O valor recebido excede o saldo devedor da venda. "
                f"Valor máximo: R$ {saldo}"
            )

    @staticmethod
    def _normalizar_forma_pagamento(forma_pagamento):
        from mainerp.data.models.venda import FormaPagamento

        formas = (FormaPagamento.DINHEIRO, FormaPagamento.PIX, FormaPagamento.CARTAO)
        if forma_pagamento not in formas:
            raise ErroERP(
                "Forma de pagamento inválida para recebimento. Use Dinheiro, Pix ou Cartão."
            )
        return forma_pagamento

    @staticmethod
    def _normalizar_data_pagamento(cursor, venda_id, data_pagamento):
        """Converte a data recebida e valida contra hoje e a data da venda.

        Aceita `date` ou texto em DD/MM/AAAA, DD-MM-AAAA ou AAAA-MM-DD; o retorno é
        `date`, gravado pelo banco no padrão AAAA-MM-DD usado nos filtros.
        """
        if isinstance(data_pagamento, datetime):
            data = data_pagamento.date()
        elif isinstance(data_pagamento, date):
            data = data_pagamento
        else:
            data = None
            texto = str(data_pagamento or "").strip()
            for formato in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
                try:
                    data = datetime.strptime(texto, formato).date()
                    break
                except ValueError:
                    continue
            if data is None:
                raise ErroERP("Data de recebimento inválida. Use DD/MM/AAAA.")

        if data > date.today():
            raise ErroERP("A data de recebimento não pode ser futura.")

        cursor.execute("SELECT date(data_venda) FROM vendas WHERE id = ?", (venda_id,))
        linha = cursor.fetchone()
        if linha and linha[0] and data.isoformat() < linha[0]:
            data_venda = datetime.strptime(linha[0], "%Y-%m-%d").strftime("%d/%m/%Y")
            raise ErroERP(
                f"A data de recebimento não pode ser anterior à venda ({data_venda})."
            )
        return data

    @staticmethod
    def validar_data_recebimento(venda_id, data_pagamento):
        """Valida a data de recebimento; lança ErroERP com o motivo."""
        with obter_database().transacao() as cursor:
            return Duplicata._normalizar_data_pagamento(
                cursor, venda_id, data_pagamento
            )

    @staticmethod
    def _aplicar_diferenca(
        cursor,
        venda_id,
        parcela,
        restantes,
        diferenca_centavos,
        data_pagamento,
        forma_pagamento,
        recebido_por=None,
    ):
        """Aplica nas parcelas restantes a diferença do recebimento.

        A falta é dividida entre as restantes; o excedente quita parcelas por ordem
        de vencimento e reduz a seguinte. Retorna, em centavos, o valor registrado
        nas parcelas quitadas pelo excedente.
        """
        cliente_id, numero_parcela, data_vencimento = parcela
        if diferenca_centavos < 0:
            falta = -diferenca_centavos
            if not restantes:
                Duplicata._criar_parcela_pendente(
                    cursor, venda_id, cliente_id, numero_parcela, data_vencimento, falta
                )
                return 0
            base, resto = divmod(falta, len(restantes))
            for indice, (parcela_id, _numero, valor, _cliente, _venc) in enumerate(
                restantes
            ):
                acrescimo = base + (1 if indice >= len(restantes) - resto else 0)
                cursor.execute(
                    "UPDATE duplicatas SET valor_parcela_centavos = ? WHERE id = ?",
                    (valor + acrescimo, parcela_id),
                )
            return 0

        excedente = diferenca_centavos
        quitado = 0
        for parcela_id, numero, valor, cliente, vencimento in restantes:
            if excedente <= 0:
                break
            if excedente >= valor:
                Duplicata._registrar_pagamento(
                    cursor,
                    venda_id,
                    cliente if cliente is not None else cliente_id,
                    numero,
                    valor,
                    valor,
                    vencimento,
                    data_pagamento,
                    forma_pagamento,
                    recebido_por,
                )
                cursor.execute("DELETE FROM duplicatas WHERE id = ?", (parcela_id,))
                excedente -= valor
                quitado += valor
            else:
                cursor.execute(
                    "UPDATE duplicatas SET valor_parcela_centavos = ? WHERE id = ?",
                    (valor - excedente, parcela_id),
                )
                excedente = 0
        return quitado

    @staticmethod
    def saldo_devedor_venda(venda_id):
        """Soma, em reais, as parcelas em aberto da venda."""
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT COALESCE(SUM(valor_parcela_centavos), 0) FROM duplicatas
                WHERE venda_id = ? AND status = 'aberto'
                """,
                (venda_id,),
            )
            return float(de_centavos(cursor.fetchone()[0]))

    @staticmethod
    def dados_pagamento(pagamento_id) -> dict | None:
        """Dados do comprovante de um pagamento de ``duplicatas_pagas``, em centavos.

        ``saldo_aberto_centavos`` é a soma das parcelas da venda em aberto no momento
        da consulta. Retorna ``None`` se o pagamento não existe.
        """
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT dp.id, dp.venda_id, v.data_venda, c.nome, c.cpf_cnpj,
                       c.endereco, dp.numero_parcela, dp.data_vencimento,
                       dp.data_pagamento, dp.forma_pagamento,
                       dp.valor_original_centavos, dp.valor_recebido_centavos,
                       (SELECT COALESCE(SUM(d.valor_parcela_centavos), 0)
                        FROM duplicatas d
                        WHERE d.venda_id = dp.venda_id AND d.status = 'aberto')
                FROM duplicatas_pagas dp
                LEFT JOIN vendas v ON v.id = dp.venda_id
                LEFT JOIN clientes c ON c.id = dp.cliente_id
                WHERE dp.id = ?
                """,
                (pagamento_id,),
            )
            linha = cursor.fetchone()
        if not linha:
            return None
        chaves = (
            "id", "venda_id", "data_venda", "cliente_nome", "cpf_cnpj", "endereco",
            "numero_parcela", "data_vencimento", "data_pagamento", "forma_pagamento",
            "valor_original_centavos", "valor_recebido_centavos",
            "saldo_aberto_centavos",
        )  # fmt: skip
        return dict(zip(chaves, linha, strict=True))

    @staticmethod
    def marcar_como_paga(
        duplicata_id,
        valor_recebido,
        data_pagamento,
        forma_pagamento,
        *,
        valor_esperado=None,
        recebido_por=None,
    ):
        """Recebe a parcela e devolve o id do registro do pagamento dela.

        ``valor_esperado`` é o valor mostrado a quem recebe: se outro recebimento
        mudou a parcela nesse meio-tempo, recusa em vez de dividir a diferença.
        """
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT venda_id, cliente_id, numero_parcela,
                       valor_parcela_centavos, data_vencimento, status
                FROM duplicatas WHERE id = ?
                """,
                (duplicata_id,),
            )
            duplicata = cursor.fetchone()
            if not duplicata:
                raise ErroERP("Duplicata não encontrada")
            (
                venda_id,
                cliente_id,
                numero_parcela,
                valor_original_centavos,
                data_vencimento,
                status,
            ) = duplicata
            if status != "aberto":
                raise ErroERP("Apenas parcelas em aberto podem ser recebidas.")
            if (
                valor_esperado is not None
                and para_centavos(valor_esperado) != valor_original_centavos
            ):
                raise ErroERP(
                    "O valor desta parcela mudou por outro recebimento. "
                    "Nada foi registrado: confira o valor atual e receba de novo."
                )

            forma_pagamento = Duplicata._normalizar_forma_pagamento(forma_pagamento)
            data_pagamento = Duplicata._normalizar_data_pagamento(
                cursor, venda_id, data_pagamento
            )
            valor_recebido_centavos = para_centavos(valor_recebido)
            restantes = Duplicata._buscar_parcelas_restantes(
                cursor, venda_id, duplicata_id
            )
            Duplicata._validar_valor_recebido(
                valor_recebido_centavos,
                valor_original_centavos + sum(p[2] for p in restantes),
            )

            quitado = Duplicata._aplicar_diferenca(
                cursor,
                venda_id,
                (cliente_id, numero_parcela, data_vencimento),
                restantes,
                valor_recebido_centavos - valor_original_centavos,
                data_pagamento,
                forma_pagamento,
                recebido_por,
            )

            pagamento_id = Duplicata._registrar_pagamento(
                cursor,
                venda_id,
                cliente_id,
                numero_parcela,
                valor_original_centavos,
                valor_recebido_centavos - quitado,
                data_vencimento,
                data_pagamento,
                forma_pagamento,
                recebido_por,
            )
            cursor.execute("DELETE FROM duplicatas WHERE id = ?", (duplicata_id,))

            return pagamento_id

    @staticmethod
    def ajustar_parcelas_restantes(
        venda_id,
        duplicata_id,
        valor_pago,
        valor_original=None,
        data_pagamento=None,
        forma_pagamento=None,
    ):
        try:
            return Duplicata._ajustar_parcelas_restantes(
                venda_id,
                duplicata_id,
                valor_pago,
                valor_original,
                data_pagamento,
                forma_pagamento,
            )
        except Exception:
            logger.exception("Erro ao redistribuir diferença de pagamento")
            raise

    @staticmethod
    def _ajustar_parcelas_restantes(
        venda_id,
        duplicata_id,
        valor_pago,
        valor_original=None,
        data_pagamento=None,
        forma_pagamento=None,
    ):
        """Ajusta as parcelas restantes pela mesma regra do recebimento.

        Parcelas quitadas pelo excedente recebem a data e a forma informadas.
        """
        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                SELECT valor_parcela_centavos, cliente_id, numero_parcela,
                       data_vencimento
                FROM duplicatas WHERE id = ? AND venda_id = ?
                """,
                (duplicata_id, venda_id),
            )
            row = cursor.fetchone()
            if valor_original is None and not row:
                raise ErroERP(
                    "Não foi possível obter o valor da duplicata original para ajuste."
                )
            valor_original_centavos = (
                row[0] if valor_original is None else para_centavos(valor_original)
            )
            parcela = tuple(row[1:]) if row else (None, None, None)

            valor_pago_centavos = para_centavos(valor_pago)
            diferenca_centavos = valor_pago_centavos - valor_original_centavos
            if diferenca_centavos == 0:
                return

            restantes = Duplicata._buscar_parcelas_restantes(
                cursor, venda_id, duplicata_id
            )
            Duplicata._validar_valor_recebido(
                valor_pago_centavos,
                valor_original_centavos + sum(p[2] for p in restantes),
            )
            if not restantes and parcela[0] is None:
                logger.debug("Nenhuma parcela restante para redistribuir")
                return

            if diferenca_centavos > 0:
                forma_pagamento = Duplicata._normalizar_forma_pagamento(forma_pagamento)
                data_pagamento = Duplicata._normalizar_data_pagamento(
                    cursor, venda_id, data_pagamento or date.today()
                )

            Duplicata._aplicar_diferenca(
                cursor,
                venda_id,
                parcela,
                restantes,
                diferenca_centavos,
                data_pagamento,
                forma_pagamento,
            )
