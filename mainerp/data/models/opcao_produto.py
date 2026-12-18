"""Listas do cadastro de produtos: cor, tamanho, grupo, subgrupo e coleção."""

from typing import ClassVar

from mainerp.core.exceptions import DadoInvalido
from mainerp.data.database import normalizar_opcao, obter_database
from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models.base_model import BaseModel
from mainerp.domain.utils.helpers import chave_alfabetica


class OpcaoProduto(BaseModel):
    """Lista de nomes (cores, tamanhos, grupos...) em ordem alfabética.

    Os produtos guardam o texto, e não o ID: incluir ou excluir da lista não
    altera produtos; renomear atualiza os que usam o nome. Um nome em uso em
    produto ativo não pode ser excluído. Não há nomes iguais na mesma lista,
    nem mudando só maiúsculas, acentos ou espaços.
    """

    COLUNA_PRODUTO: ClassVar[str] = ""
    NOME: ClassVar[str] = ""  # "cor", "tamanho"
    PLURAL: ClassVar[str] = ""  # "cores", "tamanhos"
    ARTIGO: ClassVar[str] = ""  # "a", "o"

    @classmethod
    def rotulo(cls, nome: str) -> str:
        """Nome com artigo e tipo, como em "A cor AZUL" ou "O tamanho M"."""
        return f"{cls.ARTIGO.upper()} {cls.NOME} {nome}"

    @classmethod
    def listar(cls) -> list[str]:
        linhas = DatabaseUtils.executar_query(f"SELECT nome FROM {cls.TABLE_NAME}")
        if not isinstance(linhas, list):
            raise TypeError(f"A consulta de {cls.TABLE_NAME} não retornou uma lista.")
        return sorted((nome for (nome,) in linhas), key=chave_alfabetica)

    @classmethod
    def _conferir_nome(cls, nome: str, ignorar: str | None = None) -> str:
        """Nome normalizado, ou ``DadoInvalido`` se vazio ou já existente.

        ``ignorar`` é o item que está sendo renomeado. Os filtros também não
        diferenciam acentos: "VERAO" e "VERÃO" seriam a mesma opção.
        """
        nome = normalizar_opcao(nome)
        if not nome:
            raise DadoInvalido("nome", f"Informe {cls.ARTIGO} {cls.NOME}.")
        for existente in cls.listar():
            if existente != ignorar and (
                chave_alfabetica(existente) == chave_alfabetica(nome)
            ):
                raise DadoInvalido("nome", f"{cls.rotulo(existente)} já está na lista.")
        return nome

    @classmethod
    def adicionar(cls, nome: str) -> str:
        """Inclui o nome na lista e devolve como foi gravado."""
        nome = cls._conferir_nome(nome)
        DatabaseUtils.executar_query(
            f"INSERT INTO {cls.TABLE_NAME} (nome) VALUES (?)", (nome,)
        )
        return nome

    @classmethod
    def renomear(cls, atual: str, novo: str) -> str:
        """Troca o nome na lista e nos produtos, ativos ou não, que o usam.

        Tudo na mesma transação. Recusa um nome que já está na lista.
        """
        with obter_database().transacao() as cursor:
            novo = cls._conferir_nome(novo, ignorar=atual)
            if novo == atual:
                return novo
            cursor.execute(
                f"UPDATE {cls.TABLE_NAME} SET nome = ? WHERE nome = ?", (novo, atual)
            )
            if cursor.rowcount != 1:
                raise DadoInvalido("nome", f"{cls.rotulo(atual)} não está na lista.")
            procurado = normalizar_opcao(atual).casefold()
            cursor.execute(f"SELECT id, {cls.COLUNA_PRODUTO} FROM produtos")
            cursor.executemany(
                f"UPDATE produtos SET {cls.COLUNA_PRODUTO} = ? WHERE id = ?",
                [
                    (novo, produto_id)
                    for produto_id, valor in cursor.fetchall()
                    if normalizar_opcao(valor).casefold() == procurado
                ],
            )
        return novo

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
    PLURAL = "cores"
    ARTIGO = "a"


class Tamanho(OpcaoProduto):
    TABLE_NAME = "tamanhos"
    COLUNA_PRODUTO = "tamanho"
    NOME = "tamanho"
    PLURAL = "tamanhos"
    ARTIGO = "o"


class Grupo(OpcaoProduto):
    TABLE_NAME = "grupos"
    COLUNA_PRODUTO = "grupo"
    NOME = "grupo"
    PLURAL = "grupos"
    ARTIGO = "o"


class Subgrupo(OpcaoProduto):
    TABLE_NAME = "subgrupos"
    COLUNA_PRODUTO = "subgrupo"
    NOME = "subgrupo"
    PLURAL = "subgrupos"
    ARTIGO = "o"


class Colecao(OpcaoProduto):
    TABLE_NAME = "colecoes"
    COLUNA_PRODUTO = "colecao"
    NOME = "coleção"
    PLURAL = "coleções"
    ARTIGO = "a"


# Opcionais e independentes entre si, na ordem das telas e dos filtros.
CLASSIFICACOES: tuple[type[OpcaoProduto], ...] = (Grupo, Subgrupo, Colecao)
