"""
Dialog de Venda - Versão Final com Frame de Entrada Rápida - LAYOUT AJUSTADO
Com suporte a redimensionamento inteligente via DialogSizeMixin
E verificação de modificações não salvas
"""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QMessageBox,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.data.models.cliente import Cliente
from mainerp.ui.dialogs.movimento_comum import maximizar
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin

from .venda_dialog_entry import _VendaDialogQuickEntry
from .venda_dialog_layout import _VendaDialogLayout
from .venda_dialog_operations import _VendaDialogOperations


class ProdutoVendaDialog(
    _VendaDialogLayout,
    _VendaDialogQuickEntry,
    _VendaDialogOperations,
    TableScrollNavigationMixin,
    QDialog,
):
    """Venda com entrada rápida; abre maximizada sobre o sistema."""

    venda_realizada = pyqtSignal()
    venda_crediario_realizada = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.produtos_selecionados = []
        self.cliente_selecionado: Cliente | None = None
        self.condicional_origem_id: int | None = None
        self.desconto_total = 0.0
        self.observacao = ""
        self._modificacoes_nao_salvas = False
        self._init_ui()
        self._configurar_comportamento_enter()
        maximizar(self)
        # Abre no código do cliente; o Enter seleciona e passa ao produto.
        self.linha_cliente.codigo.setFocus()

    def closeEvent(self, event):
        """NOVIDADE: Pergunta se deseja salvar antes de fechar"""
        # Se há modificações não salvas, perguntar ao usuário
        if self._modificacoes_nao_salvas and self._tem_dados_para_salvar():
            reply = QMessageBox.question(
                self,
                "Modificações não salvas",
                "Você tem modificações não salvas. Deseja salvar antes de sair?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )

            if reply == QMessageBox.StandardButton.Save:
                # Tenta finalizar a venda
                try:
                    if not self._finalizar_venda():
                        event.ignore()
                        return
                    event.accept()  # Fecha após salvar
                except Exception as e:
                    registrar_excecao(
                        __name__,
                        "Exception handled in ProdutoVendaDialog.closeEvent in dialogs/venda_dialog.py",
                    )
                    QMessageBox.warning(
                        self, "Erro ao salvar", f"Não foi possível salvar: {e!s}"
                    )
                    event.ignore()  # Não fecha se houver erro
                    return

            elif reply == QMessageBox.StandardButton.Discard:
                event.accept()  # Descarta modificações e fecha

            elif reply == QMessageBox.StandardButton.Cancel:
                event.ignore()  # Cancela o fechamento
                return

        super().closeEvent(event)

    def _tem_dados_para_salvar(self):
        """Verifica se há dados que podem ser salvos"""
        return (
            self.cliente_selecionado is not None and len(self.produtos_selecionados) > 0
        )

    def _marcar_como_modificado(self):
        """Marca que houve modificações não salvas"""
        self._modificacoes_nao_salvas = True
        self._atualizar_indicador_modificacoes()

    # ========== MÉTODOS PÚBLICOS PARA COMPATIBILIDADE ==========

    def definir_cliente(self, cliente: Cliente) -> None:
        """Cliente da venda definido de fora (conversão de condicional)."""
        self._definir_cliente(cliente, modificado=False)

    def selecionar_cliente(self):
        """Método público para compatibilidade"""
        self._selecionar_cliente()

    def selecionar_produto(self):
        """Método público para compatibilidade"""
        self._selecionar_produto()

    def processar_produto(self, produto):
        """Método público para compatibilidade"""
        self._processar_produto(produto)

    def adicionar_produto(self, produto, quantidade):
        """Método público para compatibilidade"""
        self._adicionar_produto(produto, quantidade)

    def remover_produto(self):
        """Método público para compatibilidade"""
        self._remover_produto()

    def aplicar_desconto(self):
        """Método público para compatibilidade"""
        self._aplicar_desconto()

    def calcular_total(self):
        """Método público para compatibilidade"""
        self._calcular_total()

    def atualizar_tabela(self):
        """Método público para compatibilidade"""
        self._atualizar_tabela()

    def verificar_habilitar_finalizacao(self):
        """Método público para compatibilidade"""
        self._verificar_habilitar_finalizacao()

    def finalizar_venda(self):
        """Método público para compatibilidade"""
        self._finalizar_venda()
