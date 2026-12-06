"""
View de Recebimentos - Otimizada para performance
"""

import logging

from PyQt6.QtWidgets import (
    QWidget,
)

from mainerp.domain.utils.helpers import (
    criar_pasta_se_nao_existir,
)
from mainerp.ui.dialogs.cliente_selection_dialog import ClienteSelectionDialog
from mainerp.ui.listagem_modelo import (
    Acao,
    EstadoFiltros,
    acompanhar_selecao,
    configurar_modelo,
    habilitar,
    registro_selecionado,
)
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin

from .recebimento_view_actions import _RecebimentoViewActions
from .recebimento_view_filters import _RecebimentoViewFilters
from .recebimento_view_layout import _RecebimentoViewLayout

logger = logging.getLogger(__name__)


class RecebimentoView(
    _RecebimentoViewLayout,
    _RecebimentoViewFilters,
    _RecebimentoViewActions,
    TableScrollNavigationMixin,
    QWidget,
):
    """View de gestão de recebimentos otimizada para performance"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cliente_filtro = None
        self.duplicatas_filtradas = []
        self.ultima_duplicata_paga = None
        self.todas_duplicatas = []
        self._parcelas_cache = {}  # Cache para total de parcelas
        self._loaded = False  # Flag para carregamento lazy
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela_duplicatas,
            self.busca_cliente,
            acoes=[Acao(self.btn_receber, "hand-coins")],
            saidas=[
                Acao(
                    self.btn_imprimir_relatorio,
                    "file-text",
                    "Ctrl+P",
                    "Relatório de recebimentos",
                )
            ],
            acao_padrao=self.btn_receber,
        )
        acompanhar_selecao(self.tabela_duplicatas, self._atualizar_acoes)
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [
                self.busca_cliente,
                self.combo_status,
                self.data_inicio,
                self.data_fim,
            ],
            lambda: self.cliente_filtro is not None,
        )
        criar_pasta_se_nao_existir("relatorios")

    def _atualizar_acoes(self):
        """Habilita o recebimento somente para duplicata em aberto selecionada."""
        duplicata = registro_selecionado(
            self.tabela_duplicatas,
            self.duplicatas_filtradas,
            lambda registro: registro[0],
        )
        habilitar(duplicata is not None and duplicata[7] != "pago", self.btn_receber)

    def showEvent(self, event):
        """Carrega dados apenas quando a view é exibida (lazy loading)"""
        if not self._loaded:
            self._carregar_duplicatas()
            self._loaded = True
        super().showEvent(event)

    # ========== MÉTODOS PÚBLICOS PARA COMPATIBILIDADE ==========

    def get_status_selecionado(self):
        """Método público para compatibilidade"""
        return self._get_status_selecionado()

    def selecionar_cliente(self):
        """Método público para compatibilidade"""
        dialog = ClienteSelectionDialog(self)
        if dialog.exec():
            cliente_selecionado = dialog.get_cliente_selecionado()
            if cliente_selecionado:
                self.busca_cliente.setText(cliente_selecionado.nome)

    def carregar_duplicatas(self):
        """Método público para compatibilidade"""
        self._carregar_duplicatas()

    def filtrar_duplicatas(self):
        """Método público para compatibilidade"""
        self._filtrar_duplicatas_otimizado()

    def exibir_duplicatas(self, duplicatas):
        """Método público para compatibilidade"""
        self._exibir_duplicatas_otimizado(duplicatas)

    def limpar_filtros(self):
        """Método público para compatibilidade"""
        self._limpar_filtros()

    def get_duplicata_selecionada(self):
        """Método público para compatibilidade"""
        return self._get_duplicata_selecionada()

    def receber_duplicata(self):
        """Método público para compatibilidade"""
        self._receber_duplicata()

    def processar_recebimento(
        self, duplicata, valor_recebido, data_recebimento, forma_pagamento
    ):
        """Método público para compatibilidade"""
        self._processar_recebimento_com_retorno(
            duplicata, valor_recebido, data_recebimento, forma_pagamento
        )

    def imprimir_relatorio(self):
        """Método público para compatibilidade"""
        self._imprimir_relatorio()

    def atualizar_apos_venda(self, cliente_id):
        """Atualiza após venda no crediário"""
        self._carregar_duplicatas()

    def atualizar_tabela_apos_recebimento(self, duplicata_id):
        """Atualiza tabela após recebimento"""
        self._carregar_duplicatas()

    def atualizar_tabela(self):
        """Método público para atualizar a tabela"""
        self._carregar_duplicatas()
