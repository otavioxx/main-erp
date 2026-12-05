# \erp\model\cliente.py
import sqlite3
from datetime import datetime

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.config import Config, obter_config
from mainerp.core.exceptions import DadoInvalido
from mainerp.data.database import obter_database
from mainerp.data.models.vale_troca import ValeTroca
from mainerp.domain.utils.contatos import validar_email, validar_telefone
from mainerp.domain.utils.documentos import normalizar_documento, validar_cpf_cnpj

NOMES_CAMPOS = {"cpf_cnpj": "CPF/CNPJ", "email": "e-mail", "telefone": "telefone"}


class Cliente:
    def __init__(
        self,
        id=None,
        nome="",
        cpf_cnpj="",
        endereco="",
        telefone="",
        email="",
        observacao="",
        data_cadastro=None,
        ativo=True,
    ):
        self.id = id
        self.nome = nome
        self.cpf_cnpj = cpf_cnpj
        self.endereco = endereco
        self.telefone = telefone
        self.email = email
        self.observacao = observacao
        self.data_cadastro = data_cadastro or datetime.now().date()
        self.ativo = ativo

    @staticmethod
    def campos_obrigatorios() -> tuple[str, ...]:
        """Campos opcionais exigidos em Configurações, na ordem do cadastro."""
        exigidos = obter_config().obter_campos_obrigatorios_cliente()
        return tuple(c for c in Config.CAMPOS_OBRIGATORIOS_CLIENTE if c in exigidos)

    def conferir(self) -> str:
        """Confere os dados antes de gravar e devolve o CPF/CNPJ normalizado.

        O nome é sempre obrigatório; CPF/CNPJ, e-mail e telefone, só quando
        marcados em Configurações. E-mail e telefone informados precisam ter
        formato válido. Vale para cadastro novo e edição: um cadastro antigo
        sem esses dados, ou com dados inválidos, só precisa corrigi-los quando
        for editado. Lança ``DadoInvalido``.
        """
        if not (self.nome or "").strip():
            raise DadoInvalido("nome", "O nome do cliente é obrigatório.")
        for campo in self.campos_obrigatorios():
            if not (getattr(self, campo) or "").strip():
                raise DadoInvalido(
                    campo,
                    f"Informe o {NOMES_CAMPOS[campo]} do cliente: "
                    "ele é obrigatório pelas Configurações.",
                )
        for campo, validar in (
            ("telefone", validar_telefone),
            ("email", validar_email),
        ):
            try:
                validar(getattr(self, campo))
            except ValueError as erro:
                raise DadoInvalido(campo, str(erro)) from erro
        if self.id and not self.ativo and self._ativo_gravado():
            self.conferir_inativacao()
        return self.conferir_cpf_cnpj()

    def _ativo_gravado(self) -> bool:
        """Situação gravada no banco (o cadastro pode ter sido desmarcado na tela)."""
        with obter_database().transacao() as cursor:
            cursor.execute("SELECT ativo FROM clientes WHERE id = ?", (self.id,))
            linha = cursor.fetchone()
        return bool(linha and linha[0])

    def motivos_para_nao_inativar(self) -> list[str]:
        """Pendências que impedem inativar: parcelas em aberto, condicionais em
        aberto e vales-troca com saldo. Se a verificação falhar, também impede."""
        try:
            with obter_database().transacao() as cursor:
                cursor.execute(
                    "SELECT COUNT(*) FROM duplicatas "
                    "WHERE cliente_id = ? AND status = 'aberto'",
                    (self.id,),
                )
                parcelas = cursor.fetchone()[0]
                cursor.execute(
                    "SELECT COUNT(*) FROM condicionais "
                    "WHERE cliente_id = ? AND status = 'ativa'",
                    (self.id,),
                )
                condicionais = cursor.fetchone()[0]
            vales = len(ValeTroca.vales_em_aberto(self.id))
        except sqlite3.Error:
            registrar_excecao(__name__, "Erro ao verificar pendências do cliente")
            return ["Não foi possível verificar as pendências do cliente"]
        motivos = []
        if parcelas:
            motivos.append(f"{parcelas} parcela(s) em aberto")
        if condicionais:
            motivos.append(f"{condicionais} condicional(is) em aberto")
        if vales:
            motivos.append(f"{vales} vale(s)-troca com saldo disponível")
        return motivos

    def conferir_inativacao(self) -> None:
        """Lança ``DadoInvalido`` (campo "ativo") se houver pendências."""
        motivos = self.motivos_para_nao_inativar()
        if motivos:
            raise DadoInvalido(
                "ativo",
                f"O cliente {self.nome} não pode ser inativado:\n\n• "
                + "\n• ".join(motivos)
                + "\n\nReceba as parcelas, finalize as condicionais e use os "
                "vales-troca antes de inativar.",
            )

    def conferir_cpf_cnpj(self) -> str:
        """Devolve o CPF/CNPJ sem pontuação ("" se vazio) ou lança ValueError.

        Recusa documento inválido ou já usado por outro cliente, inclusive
        quando o outro foi gravado com pontuação.
        """
        try:
            documento = validar_cpf_cnpj(self.cpf_cnpj)
        except ValueError as erro:
            raise DadoInvalido("cpf_cnpj", str(erro)) from erro
        if not documento:
            return ""
        with obter_database().transacao() as cursor:
            cursor.execute(
                "SELECT nome, ativo, cpf_cnpj FROM clientes "
                "WHERE cpf_cnpj IS NOT NULL AND cpf_cnpj != '' AND id IS NOT ?",
                (self.id,),
            )
            for nome, ativo, outro in cursor.fetchall():
                if normalizar_documento(outro) == documento:
                    situacao = "" if ativo else " (inativo)"
                    raise DadoInvalido(
                        "cpf_cnpj",
                        f"Já existe um cliente com este CPF/CNPJ: {nome}{situacao}.",
                    )
        return documento

    def salvar(self):
        db = obter_database()
        documento = self.conferir()
        cpf_cnpj = documento or None
        telefone = validar_telefone(self.telefone)
        email = validar_email(self.email)

        try:
            with db.transacao() as cursor:
                if self.id:
                    cursor.execute(
                        """
                        UPDATE clientes SET nome=?, cpf_cnpj=?, endereco=?, telefone=?, email=?, observacao=?, ativo=?
                        WHERE id=?
                    """,
                        (
                            self.nome,
                            cpf_cnpj,
                            self.endereco,
                            telefone,
                            email,
                            self.observacao,
                            self.ativo,
                            self.id,
                        ),
                    )
                else:
                    cursor.execute(
                        """
                        INSERT INTO clientes (nome, cpf_cnpj, endereco, telefone, email, observacao, data_cadastro, ativo)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                        (
                            self.nome,
                            cpf_cnpj,
                            self.endereco,
                            telefone,
                            email,
                            self.observacao,
                            self.data_cadastro,
                            self.ativo,
                        ),
                    )
                    self.id = cursor.lastrowid
        except sqlite3.IntegrityError as e:
            if "cpf_cnpj" in str(e):
                raise ValueError(
                    "Já existe um cliente cadastrado com este CPF/CNPJ"
                ) from e
            raise ValueError(f"Não foi possível salvar o cliente: {e}") from e
        self.cpf_cnpj, self.telefone, self.email = documento, telefone, email

    def _gravar_ativo(self, ativo: bool) -> None:
        """Muda só a situação, sem conferir nem regravar os demais dados."""
        with obter_database().transacao() as cursor:
            cursor.execute("UPDATE clientes SET ativo=? WHERE id=?", (ativo, self.id))
        self.ativo = ativo

    def inativar(self):
        """Marca o cliente como inativo, se não houver pendências."""
        self.conferir_inativacao()
        self._gravar_ativo(False)

    def reativar(self):
        """Reativa o cliente"""
        self._gravar_ativo(True)

    @staticmethod
    def buscar_todos(apenas_ativos=True):
        db = obter_database()
        query = (
            "SELECT * FROM clientes WHERE ativo = 1 ORDER BY nome"
            if apenas_ativos
            else "SELECT * FROM clientes ORDER BY nome"
        )
        with db.transacao() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()

        clientes = []
        for row in rows:
            cpf_cnpj = row[2] if row[2] is not None else ""
            ativo = bool(row[8]) if len(row) > 8 else True
            cliente = Cliente(
                row[0], row[1], cpf_cnpj, row[3], row[4], row[5], row[6], row[7], ativo
            )
            clientes.append(cliente)
        return clientes

    @staticmethod
    def buscar_por_id(cliente_id):
        db = obter_database()
        with db.transacao() as cursor:
            cursor.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,))
            row = cursor.fetchone()

        if row:
            cpf_cnpj = row[2] if row[2] is not None else ""
            ativo = bool(row[8]) if len(row) > 8 else True
            return Cliente(
                row[0], row[1], cpf_cnpj, row[3], row[4], row[5], row[6], row[7], ativo
            )
        return None

    @staticmethod
    def buscar_inativos():
        db = obter_database()
        with db.transacao() as cursor:
            cursor.execute("SELECT * FROM clientes WHERE ativo = 0 ORDER BY nome")
            rows = cursor.fetchall()
        clientes = []
        for row in rows:
            cpf_cnpj = row[2] if row[2] is not None else ""
            cliente = Cliente(
                row[0], row[1], cpf_cnpj, row[3], row[4], row[5], row[6], row[7], False
            )
            clientes.append(cliente)

        return clientes
