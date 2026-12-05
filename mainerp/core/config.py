# \erp\config.py
import json
import logging
import os
import tempfile
from copy import deepcopy
from typing import Any

from mainerp.core.paths import caminho_dados

logger = logging.getLogger(__name__)


class Config:
    """Classe para gerenciar configurações do sistema"""

    # Constantes da aplicação
    APP_NAME = "PLUMA"
    APP_VERSION = "0.15.1"
    DEBUG_MODE = False
    PRAZO_DEVOLUCAO_PADRAO = 30
    PRAZO_DEVOLUCAO_MINIMO = 1
    PRAZO_DEVOLUCAO_MAXIMO = 365

    def __init__(self, config_file: str | None = None):
        # config.json fica na pasta de dados, fora do código das releases
        self.config_file = config_file or caminho_dados("config.json")
        self.config_preexistente = os.path.exists(self.config_file)
        self._carregamento_falhou = False
        # Somente as opções que o PLUMA usa. Chaves antigas que um config.json
        # ainda tenha são preservadas ao salvar e simplesmente ignoradas.
        self.default_config = {
            "database": {"name": "erp.db"},
            "appearance": {"theme": "light"},
            "reports": {"default_report_path": "relatorios"},
        }
        self.config = self.load_config()

    # ------------------------------------------------------------------
    # Métodos de caminho
    # ------------------------------------------------------------------

    def obter_caminho_banco(self) -> str:
        """Retorna o caminho completo do banco de dados"""
        return caminho_dados(self.get("database.name", "erp.db"))

    def obter_caminho_relatorios(self) -> str:
        """Retorna o caminho da pasta de relatórios"""
        return caminho_dados(self.get("reports.default_report_path", "relatorios"))

    def criar_pastas_necessarias(self):
        """Cria as pastas necessárias para o funcionamento do sistema"""
        pastas = [
            self.obter_caminho_relatorios(),
        ]
        for pasta in pastas:
            try:
                os.makedirs(pasta, exist_ok=True)
            except OSError:
                logger.exception("Erro ao criar pasta %s", pasta)

    # ------------------------------------------------------------------
    # Métodos de persistência
    # ------------------------------------------------------------------

    def load_config(self) -> dict[str, Any]:
        """Carrega as configurações do arquivo JSON"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            else:
                return deepcopy(self.default_config)
        except (OSError, json.JSONDecodeError):
            logger.exception("Erro ao carregar configurações")
            self._carregamento_falhou = True
            return deepcopy(self.default_config)

    def obter_tema(self) -> str:
        """Preserva o escuro em configurações antigas sem preferência explícita."""
        tema = self.get("appearance.theme", None)
        if tema is None:
            return "dark" if self.config_preexistente else "light"
        if tema not in ("light", "dark"):
            logger.warning(
                "Tema inválido %r; usando escuro sem alterar configuração.", tema
            )
            return "dark"
        return tema

    def salvar_tema(self, tema: str) -> bool:
        if tema not in ("light", "dark"):
            raise ValueError(f"Tema desconhecido: {tema!r}")
        return self._salvar_preferencia("appearance", "theme", tema, "tema")

    def obter_prazo_devolucao(self) -> int:
        """Prazo, em dias, após o qual a devolução pede confirmação."""
        prazo = self.get("returns.deadline_days", self.PRAZO_DEVOLUCAO_PADRAO)
        if (
            not isinstance(prazo, int)
            or isinstance(prazo, bool)
            or not self.PRAZO_DEVOLUCAO_MINIMO <= prazo <= self.PRAZO_DEVOLUCAO_MAXIMO
        ):
            logger.warning(
                "Prazo de devolução inválido %r; usando %s dias.",
                prazo,
                self.PRAZO_DEVOLUCAO_PADRAO,
            )
            return self.PRAZO_DEVOLUCAO_PADRAO
        return prazo

    def salvar_prazo_devolucao(self, dias: int) -> bool:
        if (
            not isinstance(dias, int)
            or isinstance(dias, bool)
            or not self.PRAZO_DEVOLUCAO_MINIMO <= dias <= self.PRAZO_DEVOLUCAO_MAXIMO
        ):
            raise ValueError(f"Prazo de devolução inválido: {dias!r}")
        return self._salvar_preferencia(
            "returns", "deadline_days", dias, "prazo de devolução"
        )

    def obter_permitir_estoque_negativo(self) -> bool:
        """Se vendas e condicionais podem deixar o estoque negativo (padrão: não)."""
        valor = self.get("stock.allow_negative", False)
        if not isinstance(valor, bool):
            logger.warning(
                "Opção de estoque negativo inválida %r; estoque negativo bloqueado.",
                valor,
            )
            return False
        return valor

    def salvar_permitir_estoque_negativo(self, permitir: bool) -> bool:
        if not isinstance(permitir, bool):
            raise ValueError(f"Opção de estoque negativo inválida: {permitir!r}")
        return self._salvar_preferencia(
            "stock", "allow_negative", permitir, "opção de estoque negativo"
        )

    def _salvar_preferencia(
        self, secao: str, chave: str, valor: Any, nome: str
    ) -> bool:
        """Grava uma preferência por arquivo temporário e substituição atômica.

        Não grava se a configuração original não pôde ser lida, para não
        sobrescrever o arquivo do usuário com valores padrão.
        """
        nova = deepcopy(self.config)
        if self._carregamento_falhou or not isinstance(nova, dict):
            logger.error(
                "Não é possível salvar %s: configuração original inválida.", nome
            )
            return False
        grupo = nova.setdefault(secao, {})
        if not isinstance(grupo, dict):
            logger.error("Não é possível salvar %s: %s não é um objeto.", nome, secao)
            return False
        grupo[chave] = valor
        diretorio = os.path.dirname(os.path.abspath(self.config_file))
        temporario = None
        try:
            os.makedirs(diretorio, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=diretorio, delete=False
            ) as arquivo:
                temporario = arquivo.name
                json.dump(nova, arquivo, indent=4, ensure_ascii=False)
            os.replace(temporario, self.config_file)
        except OSError:
            logger.exception("Erro ao salvar preferência de %s", nome)
            return False
        finally:
            if temporario and os.path.exists(temporario):
                try:
                    os.unlink(temporario)
                except OSError:
                    logger.exception(
                        "Não foi possível remover arquivo temporário %s", temporario
                    )
        self.config = nova
        self.config_preexistente = True
        return True

    # ------------------------------------------------------------------
    # Acesso genérico por chave
    # ------------------------------------------------------------------

    def get(self, key: str, default: Any = None) -> Any:
        """Obtém um valor de configuração usando notação de ponto"""
        keys = key.split(".")
        value = self.config
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default


# Instância global
config = Config()


# ------------------------------------------------------------------
# Funções de conveniência
# ------------------------------------------------------------------


def obter_config() -> Config:
    """Retorna a instância global de configuração"""
    return config
