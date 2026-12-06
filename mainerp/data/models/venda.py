"""
Modelo de Venda - Versão Refatorada
Simplificado e integrado com VendaUtils refatorado
"""

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any, Optional

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import obter_database
from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models.base_model import BaseModel
from mainerp.data.models.condicional import Condicional
from mainerp.data.models.duplicata import Duplicata
from mainerp.data.models.movimentacao_estoque import SAIDA_VENDA, MovimentacaoEstoque
from mainerp.data.models.vale_troca import FORMA_VALE, ValeTroca
from mainerp.data.money import de_centavos, para_centavos


class VendaStatus:
    """Enum para status de venda"""

    PENDENTE = "pendente"
    CONCLUIDA = "concluida"
    PARCELADA = "parcelada"
    CANCELADA = "cancelada"


class FormaPagamento:
    """Enum para formas de pagamento"""

    DINHEIRO = "Dinheiro"
    CARTAO = "Cartão"
    PIX = "Pix"
    CREDIARIO = "Crediario"
    VALE_TROCA = FORMA_VALE


class Venda(BaseModel):
    """Modelo de Venda com lógica simplificada"""

    TABLE_NAME = "vendas"

    def __init__(
        self,
        id=None,
        cliente_id=None,
        data_venda=None,
        total=0.0,
        forma_pagamento="",
        status=VendaStatus.PENDENTE,
        parcelas=1,
        desconto=0.0,
        observacao="",
        valor_entrada=0.0,
        valor_financiado=None,
        valor_vale=0.0,
    ):
        self.id = id
        self.cliente_id = cliente_id
        self.data_venda = data_venda or datetime.now().date()
        self.total = float(total) if total else 0.0
        self.forma_pagamento = forma_pagamento
        self.status = status
        self.parcelas = int(parcelas) if parcelas else 1
        self.desconto = float(desconto) if desconto else 0.0
        self.observacao = observacao or ""
        self.valor_entrada = float(valor_entrada) if valor_entrada else 0.0
        self.valor_financiado = (
            float(valor_financiado) if valor_financiado is not None else self.total
        )
        # Valor pago com vale-troca; usado apenas ao inserir a venda.
        self.valor_vale = float(valor_vale) if valor_vale else 0.0

    def salvar(self) -> int:
        """Salva venda no banco de dados"""
        try:
            self._validar_total()
            self._validar_vale()
            if self.id:
                return self._atualizar()
            else:
                return self._inserir()
        except Exception as e:
            raise ErroERP(f"Erro ao salvar venda: {e!s}") from e

    def _validar_total(self):
        from mainerp.domain.utils.venda_utils import VendaValidator

        total_centavos = para_centavos(self.total)
        valido, erro = VendaValidator.validar_total_centavos(total_centavos)
        if valido:
            return

        if self.id:
            resultado = DatabaseUtils.executar_query(
                "SELECT total_centavos FROM vendas WHERE id = ?", (self.id,)
            )
            if resultado and resultado[0][0] == total_centavos:
                return

        raise ValueError(erro)

    def _validar_vale(self):
        vale = para_centavos(self.valor_vale)
        total = para_centavos(self.total)
        if self.forma_pagamento == FormaPagamento.VALE_TROCA and vale != total:
            raise ValueError("Venda paga com vale-troca deve usar o vale no total.")
        if not vale:
            return
        if self.id:
            raise ValueError("O vale-troca só pode ser usado ao registrar a venda.")
        if vale < 0 or vale > total:
            raise ValueError(
                "O valor do vale-troca deve ser positivo e até o total da venda."
            )
        if not self.cliente_id:
            raise ValueError("Informe o cliente titular do vale-troca.")

    def _inserir(self) -> int:
        """Insere nova venda"""
        query = """
            INSERT INTO vendas
            (cliente_id, data_venda, forma_pagamento, status, parcelas,
             observacao, total_centavos, desconto_centavos,
             valor_entrada_centavos, valor_financiado_centavos)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            self.cliente_id,
            self.data_venda,
            self.forma_pagamento,
            self.status,
            self.parcelas,
            self.observacao,
            para_centavos(self.total),
            para_centavos(self.desconto),
            para_centavos(self.valor_entrada),
            para_centavos(self.valor_financiado),
        )

        vale = para_centavos(self.valor_vale)
        if vale:
            cliente_id = self.cliente_id
            if not cliente_id:
                raise ValueError("Informe o cliente titular do vale-troca.")
            # A venda e o uso do vale são gravados juntos: se o saldo não
            # bastar, nada é gravado.
            with obter_database().transacao() as cursor:
                cursor.execute(query, params)
                venda_id = cursor.lastrowid
                if not isinstance(venda_id, int):
                    raise RuntimeError("A inserção da venda não retornou um ID.")
                ValeTroca.usar(cursor, cliente_id, venda_id, vale)
        else:
            venda_id = DatabaseUtils.executar_query(query, params)
        if not isinstance(venda_id, int):
            raise RuntimeError("A inserção da venda não retornou um ID.")
        self.id = venda_id
        return venda_id

    def _atualizar(self) -> int:
        """Atualiza venda existente"""
        venda_id = self._obter_id()
        query = """
            UPDATE vendas
            SET cliente_id=?, data_venda=?, forma_pagamento=?, status=?,
                parcelas=?, observacao=?, total_centavos=?, desconto_centavos=?,
                valor_entrada_centavos=?, valor_financiado_centavos=?
            WHERE id=?
        """
        params = (
            self.cliente_id,
            self.data_venda,
            self.forma_pagamento,
            self.status,
            self.parcelas,
            self.observacao,
            para_centavos(self.total),
            para_centavos(self.desconto),
            para_centavos(self.valor_entrada),
            para_centavos(self.valor_financiado),
            venda_id,
        )

        with obter_database().transacao() as cursor:
            cursor.execute("SELECT status FROM vendas WHERE id = ?", (venda_id,))
            resultado = cursor.fetchone()
            if resultado is None:
                raise ValueError("Venda não encontrada")
            status_atual = resultado[0]
            if status_atual == VendaStatus.CANCELADA and self.status != status_atual:
                raise ValueError("Venda cancelada não pode ser reativada")
            if (
                status_atual != VendaStatus.CANCELADA
                and self.status == VendaStatus.CANCELADA
            ):
                raise ValueError("Use cancelar() para cancelar a venda")
            cursor.execute(
                "SELECT 1 FROM devolucoes WHERE venda_id = ? LIMIT 1", (venda_id,)
            )
            if cursor.fetchone():
                raise ValueError("Venda com devolução não pode ser alterada")
            if ValeTroca.venda_usou_vale(cursor, venda_id):
                raise ValueError("Venda paga com vale-troca não pode ser alterada")

            cursor.execute(query, params)
            if cursor.rowcount != 1:
                raise ValueError("Venda não encontrada")
        return venda_id

    def _obter_id(self) -> int:
        if self.id is None:
            raise ValueError("A venda ainda não possui ID.")
        return self.id

    def excluir(self) -> bool:
        """Exclui venda e relacionamentos"""
        if not self.id:
            raise ValueError("Não é possível excluir venda sem ID")

        try:
            from mainerp.domain.utils.venda_utils import VendaUtils

            with obter_database().transacao() as cursor:
                pode_excluir, motivo = self.pode_ser_excluida()
                if not pode_excluir:
                    raise ValueError(motivo)

                VendaUtils.devolver_estoque(
                    cursor, self.id, f"Venda {self.id} excluída"
                )
                cursor.execute("DELETE FROM itens_venda WHERE venda_id = ?", (self.id,))
                cursor.execute("DELETE FROM duplicatas WHERE venda_id = ?", (self.id,))
                cursor.execute("DELETE FROM vendas WHERE id = ?", (self.id,))
                if cursor.rowcount != 1:
                    raise ValueError("Venda não encontrada")

            return True

        except Exception as e:
            raise ErroERP(f"Erro ao excluir venda: {e!s}") from e

    def cancelar(self) -> bool:
        """Cancela venda e devolve estoque"""
        try:
            # Importar aqui para evitar import circular
            from mainerp.domain.utils.venda_utils import VendaUtils

            venda_id = self._obter_id()
            with obter_database().transacao() as cursor:
                self._validar_total()
                pode_cancelar, motivo = self._verificar_encerramento(cancelamento=True)
                if not pode_cancelar:
                    raise ValueError(motivo)

                cursor.execute(
                    """
                    UPDATE vendas SET status = ?
                    WHERE id = ? AND (status IS NULL OR status <> ?)
                    """,
                    (VendaStatus.CANCELADA, venda_id, VendaStatus.CANCELADA),
                )
                if cursor.rowcount != 1:
                    raise ValueError("Venda já está cancelada ou não foi encontrada")

                cursor.execute(
                    """
                    UPDATE duplicatas SET status = 'cancelado'
                    WHERE venda_id = ? AND status = 'aberto'
                    """,
                    (venda_id,),
                )
                ValeTroca.estornar_venda(cursor, venda_id)
                VendaUtils.devolver_estoque(
                    cursor, venda_id, f"Venda {venda_id} cancelada"
                )

            self.status = VendaStatus.CANCELADA
            return True

        except Exception as e:
            raise ErroERP(f"Erro ao cancelar venda: {e!s}") from e

    # ========== MÉTODOS DE CONSULTA ==========

    def get_itens(self) -> list[tuple]:
        """Obtém itens da venda"""
        from mainerp.domain.utils.venda_utils import VendaUtils

        return VendaUtils.buscar_itens_venda_completo(self._obter_id())

    def get_parcelas(self) -> list[tuple]:
        """Obtém parcelas da venda"""
        query = """
            SELECT id, venda_id, cliente_id, numero_parcela,
                   valor_parcela_centavos, data_vencimento, data_pagamento, status
            FROM duplicatas
            WHERE venda_id = ?
            ORDER BY numero_parcela
        """
        return [
            (*parcela[:4], float(de_centavos(parcela[4])), *parcela[5:])
            for parcela in DatabaseUtils.executar_query(query, (self._obter_id(),))
        ]

    def get_cliente(self):
        """Obtém cliente da venda"""
        if not self.cliente_id:
            return None

        try:
            from mainerp.data.models.cliente import Cliente

            return Cliente.buscar_por_id(self.cliente_id)
        except ImportError:
            # Fallback se modelo Cliente não estiver disponível
            query = "SELECT * FROM clientes WHERE id = ?"
            resultado = DatabaseUtils.executar_query(query, (self.cliente_id,))
            return resultado[0] if resultado else None

    def tem_parcelas_pagas(self) -> bool:
        """Verifica se tem parcelas pagas"""
        from mainerp.domain.utils.venda_utils import VendaUtils

        return VendaUtils.verificar_parcelas_pagas(self._obter_id())

    def tem_devolucao(self) -> bool:
        """Verifica se a venda tem devolução registrada."""
        return bool(
            DatabaseUtils.executar_query(
                "SELECT 1 FROM devolucoes WHERE venda_id = ? LIMIT 1",
                (self._obter_id(),),
            )
        )

    def usou_vale(self) -> bool:
        """Verifica se parte da venda foi paga com vale-troca."""
        return bool(
            DatabaseUtils.executar_query(
                "SELECT 1 FROM movimentos_vale "
                "WHERE venda_id = ? AND tipo = 'uso' LIMIT 1",
                (self._obter_id(),),
            )
        )

    def pode_ser_excluida(self) -> tuple[bool, str]:
        """Verifica se venda pode ser excluída"""
        return self._verificar_encerramento(cancelamento=False)

    def _verificar_encerramento(self, *, cancelamento: bool) -> tuple[bool, str]:
        venda_id = self._obter_id()
        resultado = DatabaseUtils.executar_query(
            "SELECT status FROM vendas WHERE id = ?", (venda_id,)
        )
        if not resultado:
            return False, "Venda não encontrada"

        operacao = "cancelada" if cancelamento else "excluída"
        if self.tem_parcelas_pagas():
            return False, f"Venda possui parcelas pagas e não pode ser {operacao}"

        if self.tem_devolucao():
            return False, f"Venda possui devolução e não pode ser {operacao}"

        if resultado[0][0] == VendaStatus.CANCELADA:
            return False, "Venda já está cancelada"

        if not cancelamento and self.usou_vale():
            return False, (
                "Venda paga com vale-troca não pode ser excluída. "
                "Para desfazê-la, registre a devolução dos itens."
            )

        return True, ""

    def calcular_total_com_desconto(self) -> float:
        """Calcula total considerando desconto"""
        from mainerp.domain.utils.venda_utils import VendaUtils

        return VendaUtils.aplicar_desconto_total(
            self.total + self.desconto, self.desconto
        )

    # ========== MÉTODOS DE CLASSE ==========

    @classmethod
    def buscar_por_id(cls, venda_id: int) -> Optional["Venda"]:
        """Busca venda por ID"""
        if not venda_id:
            return None

        query = f"{cls._SELECT_CAMPOS} WHERE id = ?"
        resultado = DatabaseUtils.executar_query(query, (venda_id,))

        if resultado:
            return cls._from_row(resultado[0])

        return None

    @classmethod
    def buscar_todas(
        cls, limite: int | None = None, apenas_ativas: bool = True
    ) -> list["Venda"]:
        """Busca todas as vendas"""
        query = cls._SELECT_CAMPOS
        params = []

        if apenas_ativas:
            query += " WHERE status != ?"
            params.append(VendaStatus.CANCELADA)

        query += " ORDER BY data_venda DESC, id DESC"

        if limite:
            query += " LIMIT ?"
            params.append(limite)

        resultados = DatabaseUtils.executar_query(query, params)

        vendas = []
        for dados in resultados:
            vendas.append(cls._from_row(dados))

        return vendas

    @classmethod
    def buscar_por_cliente(cls, cliente_id: int) -> list["Venda"]:
        """Busca vendas por cliente"""
        query = """
            {campos}
            WHERE cliente_id = ? AND status != ?
            ORDER BY data_venda DESC
        """.format(campos=cls._SELECT_CAMPOS)
        resultados = DatabaseUtils.executar_query(
            query, (cliente_id, VendaStatus.CANCELADA)
        )

        vendas = []
        for dados in resultados:
            vendas.append(cls._from_row(dados))

        return vendas

    _SELECT_CAMPOS = """
        SELECT id, cliente_id, data_venda, total_centavos, forma_pagamento,
               status, parcelas, desconto_centavos, observacao,
               valor_entrada_centavos, valor_financiado_centavos
        FROM vendas
    """

    @classmethod
    def _from_row(cls, dados) -> "Venda":
        return cls(
            id=dados[0],
            cliente_id=dados[1],
            data_venda=dados[2],
            total=float(de_centavos(dados[3])),
            forma_pagamento=dados[4],
            status=dados[5],
            parcelas=dados[6],
            desconto=float(de_centavos(dados[7])),
            observacao=dados[8],
            valor_entrada=float(de_centavos(dados[9])),
            valor_financiado=float(de_centavos(dados[10])),
        )

    @classmethod
    def buscar_por_periodo(
        cls, data_inicio: str, data_fim: str, cliente_id: int | None = None
    ) -> list[tuple]:
        """Busca vendas por período (retorna tuplas para compatibilidade)"""
        from mainerp.domain.utils.venda_utils import VendaUtils

        return VendaUtils.filtrar_vendas(data_inicio, data_fim, cliente_id)

    @classmethod
    def obter_estatisticas_periodo(
        cls, data_inicio: str, data_fim: str
    ) -> dict[str, Any]:
        """Obtém estatísticas de vendas por período"""
        from mainerp.domain.utils.venda_utils import VendaUtils

        return VendaUtils.obter_resumo_vendas_por_periodo(data_inicio, data_fim)

    def registrar(
        self,
        itens: Sequence[Mapping[str, Any]],
        *,
        data_primeiro_vencimento: date | None = None,
        condicional_origem_id: int | None = None,
    ) -> int:
        """Grava a venda nova inteira numa única transação.

        Venda (com o uso do vale-troca), itens, baixa de estoque, parcelas do
        crediário e a conversão da condicional de origem são gravados juntos:
        se qualquer etapa falhar, nada fica gravado.
        """
        from mainerp.domain.utils.venda_utils import VendaUtils

        if self.id:
            raise ValueError("A venda já foi registrada.")
        crediario = self.forma_pagamento == FormaPagamento.CREDIARIO
        if crediario and data_primeiro_vencimento is None:
            raise ValueError("Informe o primeiro vencimento do crediário.")

        try:
            with obter_database().transacao() as cursor:
                venda_id = self.salvar()
                VendaUtils.salvar_itens_venda(venda_id, itens)
                for item in itens:
                    saldo = MovimentacaoEstoque.registrar(
                        cursor,
                        item["id"],
                        SAIDA_VENDA,
                        -item["quantidade"],
                        f"Venda {venda_id}",
                    )
                    if saldo is None:
                        raise ValueError(f"Produto ID {item['id']} não encontrado.")
                if crediario and data_primeiro_vencimento is not None:
                    Duplicata.criar_parcelas(
                        venda_id,
                        self.cliente_id,
                        self.valor_financiado,
                        self.parcelas,
                        data_primeiro_vencimento,
                    )
                if condicional_origem_id:
                    Condicional.encerrar_por_id(condicional_origem_id, "convertida")
        except Exception:
            self.id = None
            raise
        return venda_id

    # ========== MÉTODOS AUXILIARES ==========

    def to_dict(self) -> dict[str, Any]:
        """Converte venda para dicionário"""
        return {
            "id": self.id,
            "cliente_id": self.cliente_id,
            "data_venda": self.data_venda.isoformat()
            if hasattr(self.data_venda, "isoformat")
            else str(self.data_venda),
            "total": self.total,
            "forma_pagamento": self.forma_pagamento,
            "status": self.status,
            "parcelas": self.parcelas,
            "desconto": self.desconto,
            "observacao": self.observacao,
        }

    def __str__(self) -> str:
        return f"Venda {self.id} - Cliente {self.cliente_id} - R$ {self.total:.2f}"

    def __repr__(self) -> str:
        return f"Venda(id={self.id}, cliente_id={self.cliente_id}, total={self.total}, status='{self.status}')"
