"""Listas de cores e tamanhos oferecidas no cadastro de produtos."""

from typing import ClassVar

from mainerp.core.exceptions import DadoInvalido
from mainerp.data.database import normalizar_opcao, obter_database
from mainerp.data.models.base_model import BaseModel
from mainerp.domain.utils.helpers import chave_alfabetica


class OpcaoProduto(BaseModel):
    """Lista de nomes (cores ou tamanhos) em ordem alfabética.

    Os produtos guardam o texto, e não o ID: incluir ou excluir da lista não
    altera produtos. Um nome em uso em produto ativo não pode ser excluído.
    """

    COLUNA_PRODUTO: ClassVar[str] = ""
    NOME: ClassVar[str] = ""  # "cor", "tamanho"
    ARTIGO: ClassVar[str] = ""  # "a", "o"

    @classmethod
    def rotulo(cls, nome: str) -> str:
        """Nome com artigo e tipo, como em "A cor AZUL" ou "O tamanho M"."""
        return f"{cls.ARTIGO.upper()} {cls.NOME} {nome}"

    @classmethod
    def listar(cls) -> list[str]:
        linhas = cls.executar_query(f"SELECT nome FROM {cls.TABLE_NAME}")
        if not isinstance(linhas, list):
            raise TypeError(f"A consulta de {cls.TABLE_NAME} não retornou uma lista.")
        return sorted((nome for (nome,) in linhas), key=chave_alfabetica)

    @classmethod
    def adicionar(cls, nome: str) -> str:
        """Inclui o nome na lista e devolve como foi gravado."""
        nome = normalizar_opcao(nome)
        if not nome:
            raise DadoInvalido("nome", f"Informe {cls.ARTIGO} {cls.NOME}.")
        if any(nome.casefold() == existente.casefold() for existente in cls.listar()):
            raise DadoInvalido("nome", f"{cls.rotulo(nome)} já está na lista.")
        cls.executar_query(f"INSERT INTO {cls.TABLE_NAME} (nome) VALUES (?)", (nome,))
        return nome

    @classmethod
    def excluir_nome(cls, nome: str) -> None:
        """Exclui da lista; recusa se algum produto ativo usa o nome."""
        procurado = normalizar_opcao(nome).casefold()
        with obter_database().transacao() as cursor:
            cursor.execute(f"SELECT {cls.COLUNA_PRODUTO} FROM produtos WHERE ativo = 1")
            em_uso = sum(
                1
                for (valor,) in cursor.fetchall()
                if normalizar_opcao(valor).casefold() == procurado
            )
            if em_uso:
                produtos = (
                    "1 produto ativo" if em_uso == 1 else f"{em_uso} produtos ativos"
                )
                raise DadoInvalido(
                    "nome",
                    f"{cls.rotulo(nome)} está em uso em {produtos} e não pode ser "
                    f"excluíd{cls.ARTIGO}.",
                )
            cursor.execute(f"DELETE FROM {cls.TABLE_NAME} WHERE nome = ?", (nome,))


class Cor(OpcaoProduto):
    TABLE_NAME = "cores"
    COLUNA_PRODUTO = "cor"
    NOME = "cor"
    ARTIGO = "a"


class Tamanho(OpcaoProduto):
    TABLE_NAME = "tamanhos"
    COLUNA_PRODUTO = "tamanho"
    NOME = "tamanho"
    ARTIGO = "o"
