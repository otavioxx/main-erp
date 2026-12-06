import logging

from PyQt6.QtWidgets import (
    QWidget,
)

from mainerp.data.models.condicional import Condicional
from mainerp.domain.utils.helpers import (
    criar_pasta_se_nao_existir,
    validar_data,
)
from mainerp.ui.listagem_modelo import (
    ATALHO_DESTRUTIVO,
    Acao,
    EstadoFiltros,
    acompanhar_selecao,
    adicionar_busca_especifica,
    configurar_modelo,
    habilitar,
    registro_selecionado,
)
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin

from .condicional_view_actions import _CondicionalViewActions
from .condicional_view_filters import _CondicionalViewFilters
from .condicional_view_layout import _CondicionalViewLayout
from .condicional_view_reports import _CondicionalViewReports

logger = logging.getLogger(__name__)


class CondicionalView(
    _CondicionalViewLayout,
    _CondicionalViewFilters,
    _CondicionalViewActions,
    _CondicionalViewReports,
    TableScrollNavigationMixin,
    QWidget,
):
    """Interface de gestão de condicionais otimizada para o novo sistema de estilos"""

    def __init__(self):
        super().__init__()
        self.cliente_filtro = None
        self._busca_especifica_ativa = False
        self.dados = []
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela_condicionais,
            self.busca_cliente,
            acoes=[
                Acao(self.btn_nova_condicional, "plus", "Ctrl+N"),
                Acao(
                    self.btn_editar_condicional,
                    "pencil",
                    "Ctrl+E",
                    "Editar condicional",
                ),
                Acao(self.btn_converter_venda, "arrow-right-left"),
                Acao(self.btn_marcar_devolvida, "check"),
            ],
            destrutivas=[
                Acao(
                    self.btn_excluir,
                    "trash-2",
                    ATALHO_DESTRUTIVO,
                    "Excluir condicional",
                )
            ],
            saidas=[
                Acao(self.btn_imprimir, "printer", "Ctrl+P", "Imprimir condicional"),
                Acao(self.btn_exportar, "file-text", dica="Relatório de condicionais"),
            ],
            acao_padrao=self.btn_editar_condicional,
        )
        acompanhar_selecao(self.tabela_condicionais, self._atualizar_acoes)
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "Nº da condicional",
            "F3",
            "Buscar condicional pelo número",
            "Digite o número da condicional...",
            self._buscar_por_numero,
        )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [
                self.busca_cliente,
                self.combo_status,
                self.data_inicio,
                self.data_fim,
            ],
            lambda: self.cliente_filtro is not None or self._busca_especifica_ativa,
        )
        self._carregar_condicionais()
        criar_pasta_se_nao_existir("relatorios")

    def _buscar_por_numero(self, valor: str):
        """Mostra a condicional com o número informado (F3), de qualquer período."""
        try:
            numero = int(valor)
        except ValueError:
            self._mostrar_aviso("Número inválido. Digite apenas números.")
            return
        # self.dados já contém todas as condicionais (Condicional.buscar_todas).
        if not any(c[0] == numero for c in self.dados):
            self._mostrar_aviso(f"Nenhuma condicional encontrada com o número {valor}.")
            return
        self.busca_cliente.clear()
        self.combo_status.setCurrentText("Todos")
        self.data_inicio.clear()
        self.data_fim.clear()
        encontrados = [c for c in self.dados if c[0] == numero]
        self.tabela_condicionais.setRowCount(len(encontrados))
        self._preencher_tabela_condicionais(encontrados)
        self._busca_especifica_ativa = True
        self.estado_filtros.atualizar()
        self.tabela_condicionais.setFocus()

    def _atualizar_acoes(self):
        """Habilita as ações conforme a condicional selecionada e sua situação."""
        # self.dados vem de Condicional.buscar_todas(): tuplas (id, ..., status em [4]).
        condicional = registro_selecionado(
            self.tabela_condicionais, self.dados, lambda registro: registro[0]
        )
        habilitar(condicional is not None, self.btn_imprimir)
        habilitar(
            condicional is not None and condicional[4] == "ativa",
            self.btn_editar_condicional,
            self.btn_converter_venda,
            self.btn_marcar_devolvida,
            self.btn_excluir,
        )

    # ========== MÉTODOS PÚBLICOS PARA COMPATIBILIDADE ==========

    def carregar_condicionais(self):
        """Método público para compatibilidade com código existente"""
        self._carregar_condicionais()

    def filtrar_condicionais(self):
        """Método público para compatibilidade com código existente"""
        self._filtrar_condicionais()

    def limpar_filtros(self):
        """Método público para compatibilidade com código existente"""
        self._limpar_filtros()

    def selecionar_cliente(self):
        """Método público para compatibilidade com código existente"""
        self._selecionar_cliente()

    def abrir_nova_condicional(self):
        """Método público para compatibilidade com código existente"""
        self._abrir_nova_condicional()

    def get_condicional_selecionada(self):
        """Método público para compatibilidade com código existente"""
        return self._get_condicional_selecionada()

    def editar_condicional(self):
        """Método público para compatibilidade com código existente"""
        self._editar_condicional()

    def converter_em_venda(self):
        """Método público para compatibilidade com código existente"""
        self._converter_em_venda()

    def marcar_como_devolvida(self):
        """Método público para compatibilidade com código existente"""
        self._marcar_como_devolvida()

    def excluir_condicional(self):
        """Método público para compatibilidade com código existente"""
        self._excluir_condicional()

    def exportar_condicionais(self):
        """Método público para compatibilidade com código existente"""
        self._exportar_condicionais()

    def imprimir_condicional(self):
        """Método público para compatibilidade com código existente"""
        self._imprimir_condicional()

    def atualizar_tabela(self):
        """Método público para atualizar a tabela de condicionais"""
        self._carregar_condicionais()

    def get_condicional_by_row(self, row):
        """Obtém a condicional pelo índice da linha na tabela"""
        try:
            condicional_id_item = self.tabela_condicionais.item(row, 0)
            if condicional_id_item is None:
                return None

            condicional_id = int(condicional_id_item.text())
            return Condicional.buscar_por_id(condicional_id)
        except (ValueError, AttributeError):
            return None

    # ========== MÉTODOS UTILITÁRIOS LEGADOS ==========

    def validar_data(self, data_str):
        """Método de compatibilidade - usa a função utilitária"""
        return validar_data(data_str)

    def converter_data(self, data_str):
        """Método de compatibilidade"""
        return self._converter_data(data_str)

    def aplicar_estilo_linha(self, row, condicional):
        """Método de compatibilidade"""
        self._aplicar_estilo_linha(row, condicional)

    def get_nome_cliente(self, cliente_id):
        """Método público para compatibilidade"""
        return self._get_nome_cliente(cliente_id)

    def criar_pasta_relatorios(self):
        """Método de compatibilidade - usa helper"""
        criar_pasta_se_nao_existir("relatorios")

    def limpar_pasta_relatorios(self):
        """Limpa todos os arquivos da pasta de relatórios"""
        try:
            import os

            if os.path.exists("relatorios"):
                for arquivo in os.listdir("relatorios"):
                    caminho_arquivo = os.path.join("relatorios", arquivo)
                    try:
                        if os.path.isfile(caminho_arquivo):
                            os.unlink(caminho_arquivo)
                        logger.debug(
                            "Arquivo de relatório removido: %s", caminho_arquivo
                        )
                    except Exception:
                        logger.exception(
                            "Erro ao remover arquivo de relatório %s", caminho_arquivo
                        )
        except Exception:
            logger.exception("Erro ao limpar pasta de relatórios")

    # ========== PROPRIEDADES PARA COMPATIBILIDADE ==========

    @property
    def init_ui(self):
        """Método legado - redirecionado para _init_ui"""
        return self._init_ui
