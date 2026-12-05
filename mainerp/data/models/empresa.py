# \erp\model\empresa.py
import re
from typing import Any

from mainerp.core.exceptions import DadoInvalido
from mainerp.data.database import COLUNAS_ENDERECO_EMPRESA, obter_database
from mainerp.domain.utils.contatos import validar_email, validar_telefone
from mainerp.domain.utils.documentos import validar_cpf_cnpj

COLUNAS = (
    "id",
    "nome",
    "cnpj",
    "endereco",
    "telefone",
    "email",
    "logo",
    *COLUNAS_ENDERECO_EMPRESA,
)


def formatar_cep(cep: str) -> str:
    """00000-000 quando há 8 dígitos; caso contrário, o texto como veio."""
    digitos = re.sub(r"\D", "", cep or "")
    if len(digitos) != 8:
        return (cep or "").strip()
    return f"{digitos[:5]}-{digitos[5:]}"


class Empresa:
    def __init__(
        self,
        id=None,
        nome="",
        cnpj="",
        endereco="",
        telefone="",
        email="",
        logo=None,
        logradouro="",
        numero="",
        complemento="",
        bairro="",
        cidade="",
        uf="",
        cep="",
    ):
        self.id = id
        self.nome = nome
        self.cnpj = cnpj
        # Endereço completo, montado a partir das partes; é o que os PDFs usam.
        self.endereco = endereco
        self.telefone = telefone
        self.email = email
        self.logo = logo
        self.logradouro = logradouro
        self.numero = numero
        self.complemento = complemento
        self.bairro = bairro
        self.cidade = cidade
        self.uf = uf
        self.cep = cep

    @classmethod
    def buscar(cls):
        db = obter_database()
        with db.transacao() as cursor:
            # Só as colunas existentes: bancos de esquema anterior (lidos antes
            # de migrar, como nos testes de relatórios) não têm as partes.
            cursor.execute("PRAGMA table_info(empresa)")
            existentes = {linha[1] for linha in cursor.fetchall()}
            colunas = [coluna for coluna in COLUNAS if coluna in existentes]
            cursor.execute(f"SELECT {', '.join(colunas)} FROM empresa LIMIT 1")
            row = cursor.fetchone()

        if row:
            # Colunas novas valem NULL em linhas antigas; o padrão é "".
            valores: dict[str, Any] = {
                coluna: ("" if valor is None and coluna != "logo" else valor)
                for coluna, valor in zip(colunas, row, strict=True)
            }
            return cls(**valores)
        else:
            return cls()

    def endereco_em_partes(self) -> bool:
        """Indica se alguma parte do endereço foi preenchida."""
        return any(
            (getattr(self, coluna) or "").strip() for coluna in COLUNAS_ENDERECO_EMPRESA
        )

    def endereco_montado(self) -> str:
        """Ex.: RUA DAS FLORES, 123, SALA 2 - CENTRO - SÃO PAULO/SP - CEP 01234-567."""

        def limpo(valor) -> str:
            return (valor or "").strip()

        rua = ", ".join(
            parte
            for parte in (
                limpo(self.logradouro),
                limpo(self.numero),
                limpo(self.complemento),
            )
            if parte
        )
        cidade = "/".join(
            parte for parte in (limpo(self.cidade), limpo(self.uf)) if parte
        )
        cep = formatar_cep(self.cep)
        partes = [rua, limpo(self.bairro), cidade, f"CEP {cep}" if cep else ""]
        return " - ".join(parte for parte in partes if parte)

    def conferir_contatos(self) -> tuple[str, str, str]:
        """CNPJ e telefone sem pontuação e e-mail, conferidos quando informados.

        Lança ``DadoInvalido`` com o campo recusado; vazio é aceito.
        """
        conferidos = []
        for campo, validar in (
            ("cnpj", lambda valor: validar_cpf_cnpj(valor, aceita_cpf=False)),
            ("telefone", validar_telefone),
            ("email", validar_email),
        ):
            try:
                conferidos.append(validar(getattr(self, campo)))
            except ValueError as erro:
                raise DadoInvalido(campo, str(erro)) from erro
        cnpj, telefone, email = conferidos
        return cnpj, telefone, email

    def salvar(self):
        # Inválido não é salvo; um cadastro antigo só é conferido ao ser salvo.
        self.cnpj, self.telefone, self.email = self.conferir_contatos()
        db = obter_database()
        colunas = COLUNAS[1:]
        valores = tuple(getattr(self, coluna) for coluna in colunas)
        with db.transacao() as cursor:
            if self.id:
                atribuicoes = ", ".join(f"{coluna}=?" for coluna in colunas)
                cursor.execute(
                    f"UPDATE empresa SET {atribuicoes} WHERE id=?",
                    (*valores, self.id),
                )
            else:
                marcadores = ", ".join("?" for _ in colunas)
                cursor.execute(
                    f"INSERT INTO empresa ({', '.join(colunas)}) VALUES ({marcadores})",
                    valores,
                )
                self.id = cursor.lastrowid
