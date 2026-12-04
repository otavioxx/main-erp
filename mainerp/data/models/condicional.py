# \erp\model\condicional.py
import logging
from datetime import date, datetime, timedelta

from mainerp.data.database import obter_database
from mainerp.data.models.produto import Produto
from mainerp.data.money import de_centavos, para_centavos

logger = logging.getLogger(__name__)


class Condicional:
    STATUS_ATIVA = "ativa"
    STATUS_ENCERRADOS = frozenset({"devolvida", "convertida"})
    PRAZO_PADRAO_DEVOLUCAO_DIAS = 2

    def __init__(
        self,
        id=None,
        cliente_id=None,
        data_condicional=None,
        data_prevista_devolucao=None,
        status="ativa",
        observacao="",
        desconto=0.0,
    ):
        self.id = id
        self.cliente_id = cliente_id
        self.data_condicional = (
            data_condicional if data_condicional is not None else datetime.now().date()
        )
        if data_prevista_devolucao is None and id is None:
            data_prevista_devolucao = self.calcular_data_padrao_devolucao(
                self.data_condicional
            )
        self.data_prevista_devolucao = data_prevista_devolucao
        self.status = status
        self.observacao = observacao
        self.desconto = desconto
        self.itens = []

    @classmethod
    def calcular_data_padrao_devolucao(
        cls, data_condicional: date | None = None
    ) -> date:
        data_saida = (
            data_condicional if data_condicional is not None else datetime.now().date()
        )
        if not isinstance(data_saida, date) or isinstance(data_saida, datetime):
            raise ValueError("A data da condicional deve ser uma data válida.")
        return data_saida + timedelta(days=cls.PRAZO_PADRAO_DEVOLUCAO_DIAS)

    def salvar(self):
        with obter_database().transacao() as cursor:
            self._validar_datas()
            self._validar_para_salvar(cursor)
            self._validar_estoque_disponivel(cursor)
            cliente_id = self.cliente_id
            data_condicional = self.data_condicional
            data_prevista_devolucao = self.data_prevista_devolucao
            status = self.status
            observacao = self.observacao
            desconto = self.desconto
            desconto_centavos = para_centavos(desconto)

            if self.id:
                cursor.execute(
                    """
                    UPDATE condicionais
                    SET cliente_id=?, data_condicional=?, data_prevista_devolucao=?,
                        status=?, observacao=?, desconto_centavos=?
                    WHERE id=?
                """,
                    (
                        cliente_id,
                        data_condicional,
                        data_prevista_devolucao,
                        status,
                        observacao,
                        desconto_centavos,
                        self.id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO condicionais
                    (cliente_id, data_condicional, data_prevista_devolucao, status,
                     observacao, desconto_centavos)
                    VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (
                        cliente_id,
                        data_condicional,
                        data_prevista_devolucao,
                        status,
                        observacao,
                        desconto_centavos,
                    ),
                )
                self.id = cursor.lastrowid

            self.salvar_itens(cursor)
            return self.id

    def _validar_datas(self):
        if not isinstance(self.data_condicional, date) or isinstance(
            self.data_condicional, datetime
        ):
            raise ValueError("A data da condicional deve ser uma data válida.")
        if not isinstance(self.data_prevista_devolucao, date) or isinstance(
            self.data_prevista_devolucao, datetime
        ):
            raise ValueError("A data prevista de devolução deve ser uma data válida.")
        if self.data_prevista_devolucao < self.data_condicional:
            raise ValueError(
                "A data prevista de devolução não pode ser anterior à data da condicional."
            )

    def _validar_para_salvar(self, cursor):
        if self.status != self.STATUS_ATIVA:
            raise ValueError("Apenas condicionais ativas podem ser salvas.")

        if self.id:
            cursor.execute("SELECT status FROM condicionais WHERE id = ?", (self.id,))
            resultado = cursor.fetchone()
            if resultado is None:
                raise ValueError("Condicional não encontrada.")
            if resultado[0] != self.STATUS_ATIVA:
                raise ValueError("Apenas condicionais ativas podem ser editadas.")

        subtotal_centavos = 0
        for indice, item in enumerate(self.itens, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"Item {indice} da condicional é inválido.")

            produto_id = item.get("produto_id")
            if (
                not isinstance(produto_id, int)
                or isinstance(produto_id, bool)
                or produto_id <= 0
            ):
                raise ValueError(f"Produto inválido no item {indice} da condicional.")

            quantidade = item.get("quantidade")
            if (
                not isinstance(quantidade, int)
                or isinstance(quantidade, bool)
                or quantidade <= 0
            ):
                raise ValueError(
                    f"A quantidade do item {indice} deve ser um inteiro positivo."
                )

            try:
                preco_centavos = para_centavos(item["preco_unitario"])
            except (KeyError, TypeError, ValueError, OverflowError) as erro:
                raise ValueError(f"O preço do item {indice} é inválido.") from erro
            if preco_centavos < 0:
                raise ValueError(f"O preço do item {indice} não pode ser negativo.")

            subtotal_centavos += preco_centavos * quantidade

        try:
            desconto_centavos = para_centavos(self.desconto)
        except (TypeError, ValueError, OverflowError) as erro:
            raise ValueError("O desconto da condicional é inválido.") from erro
        if desconto_centavos < 0:
            raise ValueError("O desconto da condicional não pode ser negativo.")
        if desconto_centavos > subtotal_centavos:
            raise ValueError("O desconto não pode superar o subtotal da condicional.")

    def _validar_estoque_disponivel(self, cursor):
        """Impede reservar mais unidades do que o estoque livre de outras condicionais.

        Quantidades que não aumentam em relação ao que já estava reservado nesta
        condicional são aceitas, para não bloquear condicionais antigas.
        """
        if self.status != "ativa":
            return

        quantidades: dict[int, int] = {}
        for item in self.itens:
            produto_id = item["produto_id"]
            quantidades[produto_id] = quantidades.get(produto_id, 0) + int(
                item["quantidade"]
            )

        reservadas_antes: dict[int, int] = {}
        if self.id:
            cursor.execute(
                """
                SELECT ic.produto_id, SUM(ic.quantidade)
                FROM itens_condicional ic
                INNER JOIN condicionais c ON c.id = ic.condicional_id
                WHERE ic.condicional_id = ? AND c.status = 'ativa'
                GROUP BY ic.produto_id
            """,
                (self.id,),
            )
            reservadas_antes = {
                produto_id: int(quantidade)
                for produto_id, quantidade in cursor.fetchall()
            }

        for produto_id, quantidade in quantidades.items():
            if quantidade <= reservadas_antes.get(produto_id, 0):
                continue

            cursor.execute(
                "SELECT nome, estoque FROM produtos WHERE id = ?", (produto_id,)
            )
            produto = cursor.fetchone()
            if produto is None:
                # A chave estrangeira de itens_condicional rejeita o produto inexistente.
                continue

            nome, estoque = produto
            reservado = Produto.buscar_quantidade_em_condicionais(
                produto_id, self.id, cursor=cursor
            )
            disponivel = max(0, int(estoque or 0) - reservado)
            if quantidade > disponivel:
                raise ValueError(
                    f"Estoque disponível insuficiente para '{nome}': "
                    f"{disponivel} unidade(s) livre(s), {quantidade} solicitada(s)."
                )

    def salvar_itens(self, cursor):
        cursor.execute(
            "DELETE FROM itens_condicional WHERE condicional_id = ?", (self.id,)
        )

        for item in self.itens:
            cursor.execute(
                """
                INSERT INTO itens_condicional
                (condicional_id, produto_id, quantidade, preco_unitario_centavos)
                VALUES (?, ?, ?, ?)
            """,
                (
                    self.id,
                    item["produto_id"],
                    item["quantidade"],
                    para_centavos(item["preco_unitario"]),
                ),
            )

    @staticmethod
    def excluir_por_id(condicional_id):
        with obter_database().transacao() as cursor:
            cursor.execute(
                "DELETE FROM condicionais WHERE id = ? AND status = 'ativa'",
                (condicional_id,),
            )
            if cursor.rowcount != 1:
                raise ValueError("Apenas condicionais ativas podem ser excluídas.")

    @staticmethod
    def buscar_nome_cliente(cliente_id):
        with obter_database().transacao() as cursor:
            cursor.execute("SELECT nome FROM clientes WHERE id = ?", (cliente_id,))
            resultado = cursor.fetchone()
        return resultado[0] if resultado else None

    @staticmethod
    def buscar_por_id(condicional_id):
        if not isinstance(condicional_id, int):
            try:
                condicional_id = int(condicional_id)
            except (ValueError, TypeError):
                return None

        try:
            with obter_database().transacao() as cursor:
                cursor.execute(
                    """
                SELECT c.id, c.cliente_id, c.data_condicional,
                    c.data_prevista_devolucao, c.status, c.observacao,
                    c.desconto_centavos,
                    cli.nome as cliente_nome
                FROM condicionais c
                LEFT JOIN clientes cli ON c.cliente_id = cli.id
                WHERE c.id = ?
            """,
                    (condicional_id,),
                )
                condicional_data = cursor.fetchone()

                if not condicional_data:
                    return None

                condicional = Condicional(
                    id=condicional_data[0],
                    cliente_id=condicional_data[1],
                    data_condicional=datetime.strptime(
                        condicional_data[2], "%Y-%m-%d"
                    ).date()
                    if condicional_data[2]
                    else None,
                    data_prevista_devolucao=datetime.strptime(
                        condicional_data[3], "%Y-%m-%d"
                    ).date()
                    if condicional_data[3]
                    else None,
                    status=condicional_data[4],
                    observacao=condicional_data[5],
                    desconto=float(de_centavos(condicional_data[6])),
                )

                cursor.execute(
                    """
                SELECT ic.id, ic.condicional_id, ic.produto_id, ic.quantidade,
                    ic.preco_unitario_centavos, p.nome as produto_nome, p.estoque,
                    p.cor, p.tamanho
                FROM itens_condicional ic
                JOIN produtos p ON ic.produto_id = p.id
                WHERE ic.condicional_id = ?
            """,
                    (condicional_id,),
                )

                itens = cursor.fetchall()
            for item in itens:
                condicional.itens.append(
                    {
                        "id": item[0],
                        "produto_id": item[2],
                        "produto_nome": item[5],
                        "quantidade": item[3],
                        "preco_unitario": float(de_centavos(item[4])),
                        "estoque_atual": item[6],
                        "cor": item[7] or "",
                        "tamanho": item[8] or "",
                    }
                )

            return condicional

        except Exception:
            logger.exception("Erro ao buscar condicional")
            return None

    @staticmethod
    def buscar_todas():
        try:
            with obter_database().transacao() as cursor:
                cursor.execute("""
                SELECT c.id, c.cliente_id, c.data_condicional,
                    c.data_prevista_devolucao, c.status, c.observacao,
                    c.desconto_centavos,
                    cli.nome as cliente_nome,
                    (SELECT COUNT(*) FROM itens_condicional WHERE condicional_id = c.id) as total_itens
                FROM condicionais c
                LEFT JOIN clientes cli ON c.cliente_id = cli.id
                ORDER BY c.data_condicional DESC
            """)

                condicionais = cursor.fetchall()
            return [
                (*dados[:6], float(de_centavos(dados[6])), *dados[7:])
                for dados in condicionais
            ]

        except Exception:
            logger.exception("Erro ao buscar todas as condicionais")
            return []

    def _marcar_como_encerrada(self, novo_status):
        if novo_status not in self.STATUS_ENCERRADOS:
            raise ValueError("Status final da condicional inválido.")
        if not self.id:
            raise ValueError("Condicional precisa estar salva para ser encerrada.")
        if self.status != self.STATUS_ATIVA:
            raise ValueError("Apenas condicionais ativas podem ser encerradas.")

        with obter_database().transacao() as cursor:
            cursor.execute(
                """
                UPDATE condicionais
                SET status = ?
                WHERE id = ? AND status = 'ativa'
                """,
                (novo_status, self.id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Apenas condicionais ativas podem ser encerradas.")

        self.status = novo_status

    def marcar_como_devolvida(self):
        self._marcar_como_encerrada("devolvida")

    def marcar_como_convertida(self):
        self._marcar_como_encerrada("convertida")

    def esta_vencida(self):
        if not self.data_prevista_devolucao or self.status != "ativa":
            return False
        hoje = datetime.now().date()
        return self.data_prevista_devolucao < hoje

    def calcular_subtotal(self):
        """Calcula o subtotal (sem desconto)"""
        return float(de_centavos(self.calcular_subtotal_centavos()))

    def calcular_subtotal_centavos(self) -> int:
        """Calcula o subtotal dos itens em centavos inteiros."""
        return sum(
            para_centavos(item["preco_unitario"]) * int(item["quantidade"])
            for item in self.itens
        )

    def calcular_total(self):
        """Calcula o total final (com desconto aplicado)"""
        total_centavos = max(
            0, self.calcular_subtotal_centavos() - para_centavos(self.desconto)
        )
        return float(de_centavos(total_centavos))

    @staticmethod
    def criar_tabelas():
        """Cria as tabelas necessárias para o sistema de condicionais"""
        try:
            with obter_database().transacao() as cursor:
                cursor.execute("""
                CREATE TABLE IF NOT EXISTS condicionais (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cliente_id INTEGER NOT NULL,
                    data_saida DATE NOT NULL,
                    data_retorno_prevista DATE,
                    observacoes TEXT,
                    status TEXT DEFAULT 'aberto',
                    desconto REAL DEFAULT 0,
                    FOREIGN KEY (cliente_id) REFERENCES clientes (id)
                )
            """)

                cursor.execute("""
                CREATE TABLE IF NOT EXISTS itens_condicional (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    condicional_id INTEGER NOT NULL,
                    produto_id INTEGER NOT NULL,
                    quantidade INTEGER NOT NULL,
                    preco_unitario REAL NOT NULL,
                    devolvido INTEGER DEFAULT 0,
                    FOREIGN KEY (condicional_id) REFERENCES condicionais (id) ON DELETE CASCADE,
                    FOREIGN KEY (produto_id) REFERENCES produtos (id)
                )
            """)

            logger.debug("Tabelas de condicionais criadas/verificadas com sucesso")

        except Exception:
            logger.exception("Erro ao criar tabelas de condicionais")
            raise
