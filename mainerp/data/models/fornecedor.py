# \erp\model\fornecedor.py
import sqlite3

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.exceptions import DadoInvalido
from mainerp.data.models.base_model import BaseModel
from mainerp.domain.utils.contatos import validar_email, validar_telefone
from mainerp.domain.utils.documentos import normalizar_documento, validar_cpf_cnpj


class Fornecedor(BaseModel):
    TABLE_NAME = "fornecedores"

    def __init__(
        self,
        id=None,
        nome="",
        cnpj="",
        endereco="",
        telefone="",
        email="",
        observacao="",
        ativo=True,
    ):
        self.id = id
        self.nome = nome
        self.cnpj = cnpj
        self.endereco = endereco
        self.telefone = telefone
        self.email = email
        self.observacao = observacao
        self.ativo = ativo

    def conferir_cnpj(self) -> str:
        """Devolve o CNPJ sem pontuação ("" se vazio) ou lança ValueError.

        Recusa CNPJ inválido ou já usado por outro fornecedor, inclusive
        quando o outro foi gravado com pontuação.
        """
        documento = validar_cpf_cnpj(self.cnpj, aceita_cpf=False)
        if not documento:
            return ""
        outros = self.executar_query(
            "SELECT nome, ativo, cnpj FROM fornecedores "
            "WHERE cnpj IS NOT NULL AND cnpj != '' AND id IS NOT ?",
            (self.id,),
        )
        if not isinstance(outros, list):
            raise TypeError("A consulta de CNPJ não retornou uma lista.")
        for nome, ativo, outro in outros:
            if normalizar_documento(outro) == documento:
                situacao = "" if ativo else " (inativo)"
                raise ValueError(
                    f"Já existe um fornecedor com este CNPJ: {nome}{situacao}."
                )
        return documento

    def salvar(self):
        if not (self.nome or "").strip():
            raise ValueError("O nome do fornecedor é obrigatório.")
        telefone = validar_telefone(self.telefone)
        email = validar_email(self.email)
        documento = self.conferir_cnpj()
        cnpj = documento or None
        if self.id and not self.ativo and self._ativo_gravado():
            self.conferir_inativacao()

        try:
            if self.id:
                query = """
                    UPDATE fornecedores SET nome=?, cnpj=?, endereco=?, telefone=?, email=?, observacao=?, ativo=?
                    WHERE id=?
                """
                params = (
                    self.nome,
                    cnpj,
                    self.endereco,
                    telefone,
                    email,
                    self.observacao,
                    self.ativo,
                    self.id,
                )
            else:
                query = """
                    INSERT INTO fornecedores (nome, cnpj, endereco, telefone, email, observacao, ativo)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """
                params = (
                    self.nome,
                    cnpj,
                    self.endereco,
                    telefone,
                    email,
                    self.observacao,
                    self.ativo,
                )

            result = self.executar_query(query, params)
            if not self.id:
                if not isinstance(result, int):
                    raise RuntimeError("A inserção do fornecedor não retornou um ID.")
                self.id = result

        except sqlite3.IntegrityError as e:
            if "cnpj" in str(e):
                raise ValueError(
                    "Já existe um fornecedor cadastrado com este CNPJ"
                ) from e
            raise ValueError(f"Não foi possível salvar o fornecedor: {e}") from e
        self.cnpj, self.telefone, self.email = documento, telefone, email

    def _gravar_ativo(self, ativo: bool) -> None:
        """Muda só a situação, sem conferir nem regravar os demais dados."""
        self.executar_query(
            "UPDATE fornecedores SET ativo=? WHERE id=?", (ativo, self.id)
        )
        self.ativo = ativo

    def _ativo_gravado(self) -> bool:
        """Situação gravada no banco (o cadastro pode ter sido desmarcado na tela)."""
        linhas = self.executar_query(
            "SELECT ativo FROM fornecedores WHERE id = ?", (self.id,)
        )
        return bool(isinstance(linhas, list) and linhas and linhas[0][0])

    def motivos_para_nao_inativar(self) -> list[str]:
        """Pendências que impedem inativar: produtos ativos do fornecedor e
        pedidos pendentes. Se a verificação falhar, também impede."""
        try:
            produtos = self.executar_query(
                "SELECT COUNT(*) FROM produtos WHERE fornecedor_id = ? AND ativo = 1",
                (self.id,),
            )
            pedidos = self.executar_query(
                "SELECT COUNT(*) FROM pedidos "
                "WHERE fornecedor_id = ? AND status = 'pendente'",
                (self.id,),
            )
        except sqlite3.Error:
            registrar_excecao(__name__, "Erro ao verificar pendências do fornecedor")
            return ["Não foi possível verificar as pendências do fornecedor"]
        if not isinstance(produtos, list) or not isinstance(pedidos, list):
            raise TypeError("A consulta de pendências não retornou uma lista.")
        motivos = []
        if produtos[0][0]:
            motivos.append(f"{produtos[0][0]} produto(s) ativo(s) cadastrado(s)")
        if pedidos[0][0]:
            motivos.append(f"{pedidos[0][0]} pedido(s) pendente(s)")
        return motivos

    def conferir_inativacao(self) -> None:
        """Lança ``DadoInvalido`` (campo "ativo") se houver pendências."""
        motivos = self.motivos_para_nao_inativar()
        if motivos:
            raise DadoInvalido(
                "ativo",
                f"O fornecedor {self.nome} não pode ser inativado:\n\n• "
                + "\n• ".join(motivos)
                + "\n\nInative os produtos e receba ou cancele os pedidos "
                "pendentes antes de inativar.",
            )

    def inativar(self):
        """Marca o fornecedor como inativo, se não houver pendências."""
        self.conferir_inativacao()
        self._gravar_ativo(False)

    def reativar(self):
        self._gravar_ativo(True)

    @classmethod
    def buscar_todos(cls, apenas_ativos=True):
        if apenas_ativos:
            query = "SELECT * FROM fornecedores WHERE ativo = 1 ORDER BY nome"
        else:
            query = "SELECT * FROM fornecedores ORDER BY nome"

        resultados = cls.executar_query(query)
        if not isinstance(resultados, list):
            raise TypeError("A consulta de fornecedores não retornou uma lista.")
        fornecedores = []
        for row in resultados:
            cnpj = row[2] if row[2] is not None else ""
            ativo = bool(row[7]) if len(row) > 7 else True
            fornecedor = Fornecedor(
                row[0], row[1], cnpj, row[3], row[4], row[5], row[6], ativo
            )
            fornecedores.append(fornecedor)

        return fornecedores

    @classmethod
    def buscar_por_id(cls, fornecedor_id):
        query = "SELECT * FROM fornecedores WHERE id = ?"
        resultado = cls.executar_query(query, (fornecedor_id,))

        if not isinstance(resultado, list):
            raise TypeError("A consulta por fornecedor não retornou uma lista.")
        if resultado:
            row = resultado[0]
            cnpj = row[2] if row[2] is not None else ""
            ativo = bool(row[7]) if len(row) > 7 else True
            return Fornecedor(
                row[0], row[1], cnpj, row[3], row[4], row[5], row[6], ativo
            )
        return None

    @classmethod
    def buscar_inativos(cls):
        query = "SELECT * FROM fornecedores WHERE ativo = 0 ORDER BY nome"
        resultados = cls.executar_query(query)
        if not isinstance(resultados, list):
            raise TypeError(
                "A consulta de fornecedores inativos não retornou uma lista."
            )
        fornecedores = []
        for row in resultados:
            cnpj = row[2] if row[2] is not None else ""
            fornecedor = Fornecedor(
                row[0], row[1], cnpj, row[3], row[4], row[5], row[6], False
            )
            fornecedores.append(fornecedor)

        return fornecedores

    @classmethod
    def buscar_por_cnpj(cls, cnpj):
        query = "SELECT * FROM fornecedores WHERE cnpj = ?"
        resultado = cls.executar_query(query, (cnpj,))

        if not isinstance(resultado, list):
            raise TypeError("A consulta por CNPJ não retornou uma lista.")
        if resultado:
            row = resultado[0]
            cnpj_val = row[2] if row[2] is not None else ""
            ativo = bool(row[7]) if len(row) > 7 else True
            return Fornecedor(
                row[0], row[1], cnpj_val, row[3], row[4], row[5], row[6], ativo
            )
        return None
