# \erp\config.py
import json
import logging
import os
import re
import tempfile
from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from mainerp.core.paths import caminho_dados

logger = logging.getLogger(__name__)


_ACESSO_WEB_VALIDO = {
    "endereco": re.compile(r"([a-z0-9-]+\.)+[a-z]{2,}"),
    "equipe": re.compile(r"[a-z0-9-]+"),
    "codigo": re.compile(r"[0-9a-f]{64}"),
}


@dataclass(frozen=True)
class AcessoWeb:
    """Consultas pelo navegador. Sem os dados do login, só neste computador."""

    ligado: bool = False
    endereco: str = ""  # site, ex.: pluma.exemplo.com.br
    equipe: str = ""  # nome antes de .cloudflareaccess.com
    codigo: str = ""  # Application Audience (AUD) do Cloudflare Access

    def campo_invalido(self) -> str | None:
        """Primeiro campo do login errado ou em branco; todos vazios é válido."""
        if not (self.endereco or self.equipe or self.codigo):
            return None
        for campo, formato in _ACESSO_WEB_VALIDO.items():
            if not formato.fullmatch(getattr(self, campo)):
                return campo
        return None


class Config:
    """Classe para gerenciar configurações do sistema"""

    # Constantes da aplicação
    APP_NAME = "PLUMA"
    APP_VERSION = "0.18.0"
    DEBUG_MODE = False
    PRAZO_DEVOLUCAO_PADRAO = 30
    PRAZO_DEVOLUCAO_MINIMO = 1
    PRAZO_DEVOLUCAO_MAXIMO = 365
    # Campos do cliente que podem ser exigidos em Configurações (o nome sempre é).
    CAMPOS_OBRIGATORIOS_CLIENTE = ("cpf_cnpj", "email", "telefone")
    # Campos do produto que podem ser exigidos em Configurações (o nome sempre é).
    CAMPOS_OBRIGATORIOS_PRODUTO = ("cor", "tamanho")
    MARKUP_MINIMO_MAXIMO = 9999.99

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

    def obter_acesso_web(self) -> AcessoWeb:
        """Acesso pelo navegador (padrão: desligado). Valor inválido desliga."""
        valor = self.get("web.access", None)
        if valor is None:
            return AcessoWeb()
        if isinstance(valor, dict) and isinstance(valor.get("enabled"), bool):
            textos = [valor.get(c, "") for c in ("hostname", "team", "audience")]
            if all(isinstance(texto, str) for texto in textos):
                acesso = AcessoWeb(valor["enabled"], *textos)
                if acesso.campo_invalido() is None:
                    return acesso
        logger.warning("Acesso pelo navegador inválido na configuração; desligado.")
        return AcessoWeb()

    def salvar_acesso_web(self, acesso: AcessoWeb) -> bool:
        if acesso.campo_invalido() is not None:
            raise ValueError(f"Acesso pelo navegador inválido: {acesso!r}")
        return self._salvar_preferencia(
            "web",
            "access",
            {
                "enabled": acesso.ligado,
                "hostname": acesso.endereco,
                "team": acesso.equipe,
                "audience": acesso.codigo,
            },
            "acesso pelo navegador",
        )

    @classmethod
    def _markup_valido(cls, valor: object) -> bool:
        return (
            isinstance(valor, (int, float))
            and not isinstance(valor, bool)
            and 0 <= valor <= cls.MARKUP_MINIMO_MAXIMO
        )

    def obter_markup_minimo(self) -> float | None:
        """Markup mínimo, em % sobre o custo, do preço de venda (padrão: nenhum)."""
        valor = self.get("pricing.minimum_markup", None)
        if valor is None:
            return None
        if not self._markup_valido(valor):
            logger.warning("Markup mínimo inválido %r; nenhum mínimo exigido.", valor)
            return None
        return float(valor)

    def salvar_markup_minimo(self, markup: float | None) -> bool:
        """Grava o markup mínimo; ``None`` desativa a exigência."""
        if markup is not None and not self._markup_valido(markup):
            raise ValueError(f"Markup mínimo inválido: {markup!r}")
        valor = None if markup is None else round(float(markup), 2)
        return self._salvar_preferencia(
            "pricing", "minimum_markup", valor, "markup mínimo"
        )

    def _obter_campos_obrigatorios(
        self,
        secao: str,
        permitidos: tuple[str, ...],
        padrao: tuple[str, ...],
        nome: str,
    ) -> frozenset[str]:
        """Campos marcados como obrigatórios; valor inválido volta ao padrão."""
        valor = self.get(f"{secao}.required_fields", list(padrao))
        if not isinstance(valor, list) or not all(
            campo in permitidos for campo in valor
        ):
            logger.warning(
                "Campos obrigatórios de %s inválidos %r; usando o padrão %r.",
                nome,
                valor,
                padrao,
            )
            return frozenset(padrao)
        return frozenset(valor)

    def _salvar_campos_obrigatorios(
        self,
        secao: str,
        permitidos: tuple[str, ...],
        campos: Iterable[str],
        nome: str,
    ) -> bool:
        escolhidos = set(campos)
        if not escolhidos <= set(permitidos):
            raise ValueError(f"Campos obrigatórios inválidos: {sorted(escolhidos)!r}")
        lista = [c for c in permitidos if c in escolhidos]
        return self._salvar_preferencia(
            secao, "required_fields", lista, f"campos obrigatórios de {nome}"
        )

    def obter_campos_obrigatorios_cliente(self) -> frozenset[str]:
        """Campos opcionais do cliente marcados como obrigatórios (padrão: nenhum)."""
        return self._obter_campos_obrigatorios(
            "customers", self.CAMPOS_OBRIGATORIOS_CLIENTE, (), "cliente"
        )

    def salvar_campos_obrigatorios_cliente(self, campos: Iterable[str]) -> bool:
        return self._salvar_campos_obrigatorios(
            "customers", self.CAMPOS_OBRIGATORIOS_CLIENTE, campos, "cliente"
        )

    def obter_campos_obrigatorios_produto(self) -> frozenset[str]:
        """Campos do produto exigidos no cadastro (padrão: cor e tamanho)."""
        return self._obter_campos_obrigatorios(
            "products",
            self.CAMPOS_OBRIGATORIOS_PRODUTO,
            self.CAMPOS_OBRIGATORIOS_PRODUTO,
            "produto",
        )

    def salvar_campos_obrigatorios_produto(self, campos: Iterable[str]) -> bool:
        return self._salvar_campos_obrigatorios(
            "products", self.CAMPOS_OBRIGATORIOS_PRODUTO, campos, "produto"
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
