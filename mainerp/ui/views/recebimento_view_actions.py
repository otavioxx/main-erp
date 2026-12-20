"""Componentes de RecebimentoView."""

import logging
from typing import cast

from PyQt6.QtWidgets import (
    QMessageBox,
    QWidget,
)

from mainerp.core.exceptions import ErroERP
from mainerp.data.models.duplicata import Duplicata
from mainerp.data.money import para_centavos
from mainerp.domain.utils.helpers import (
    validar_data,
)
from mainerp.reports.print_comprovante_recebimento import PrintComprovanteRecebimento
from mainerp.reports.print_relat_recebimento import PrintRelatRecebimento
from mainerp.ui.dialogs.recebimento_dialog import RecebimentoDialog
from mainerp.ui.dialogs.visualizador_pdf import mostrar_pdf
from mainerp.ui.mixins.component_mixin import ComponentMixin

logger = logging.getLogger(__name__)


__all__ = ["_RecebimentoViewActions"]


class _RecebimentoViewActions(ComponentMixin):
    def _receber_duplicata(self):
        """Processa recebimento de duplicata"""
        duplicata = self._get_duplicata_selecionada()
        if not duplicata:
            QMessageBox.warning(
                cast(QWidget, self), "Aviso", "Selecione uma duplicata para receber"
            )
            return

        # Verificar se já está paga
        if duplicata[7] == "pago":  # status na posição 7
            QMessageBox.warning(
                cast(QWidget, self), "Aviso", "Esta duplicata já está paga"
            )
            return

        dialog = RecebimentoDialog(duplicata, self)
        if dialog.exec():
            valor_recebido, data_recebimento, forma_pagamento = dialog.get_dados()
            try:
                # Processar recebimento
                pagamento_id = self._processar_recebimento_com_retorno(
                    duplicata, valor_recebido, data_recebimento, forma_pagamento
                )

                QMessageBox.information(
                    cast(QWidget, self),
                    "Sucesso",
                    "Recebimento processado com sucesso!",
                )

                # Perguntar sobre impressão
                if self._confirmar_impressao():
                    self._imprimir_comprovante_direto(
                        pagamento_id, para_centavos(valor_recebido)
                    )

                # Recarregar dados
                self._recarregar_dados_apos_recebimento()

            except Exception as e:
                QMessageBox.critical(
                    cast(QWidget, self), "Erro", f"Erro ao processar recebimento: {e!s}"
                )
                # A parcela pode ter sido recebida pelo navegador: mostra a atual.
                self._carregar_duplicatas()

    def _processar_recebimento_com_retorno(
        self, duplicata, valor_recebido, data_recebimento, forma_pagamento
    ):
        """Processa o recebimento e retorna o número do pagamento registrado."""
        pagamento_id = Duplicata.marcar_como_paga(
            duplicata[0],
            valor_recebido,
            data_recebimento,
            forma_pagamento,
            valor_esperado=duplicata[4],
        )
        if not pagamento_id:
            raise ErroERP("Falha ao processar recebimento")
        return pagamento_id

    def _recarregar_dados_apos_recebimento(self):
        """Recarrega dados após recebimento - otimizado"""
        # Atualizar cache localmente primeiro
        duplicata_selecionada = self._get_duplicata_selecionada()
        venda_id = (
            duplicata_selecionada[2] if duplicata_selecionada is not None else None
        )

        if venda_id and venda_id in self._parcelas_cache:
            # Atualizar contagem no cache
            self._parcelas_cache[venda_id] += 1

        # Recarregar apenas se necessário
        self._carregar_duplicatas()

    def _imprimir_comprovante_direto(self, pagamento_id, recebido_centavos):
        """Gera e mostra o comprovante do pagamento registrado."""
        try:
            filename = PrintComprovanteRecebimento.gerar_comprovante(
                pagamento_id, recebido_centavos, "relatorios"
            )
            mostrar_pdf(cast(QWidget, self), filename, "Comprovante de recebimento")

        except Exception as e:
            QMessageBox.critical(
                cast(QWidget, self), "Erro", f"Erro ao gerar comprovante: {e!s}"
            )

    def _confirmar_impressao(self):
        """Confirma se usuário quer imprimir comprovante"""
        resposta = QMessageBox.question(
            cast(QWidget, self),
            "Imprimir Comprovante",
            "Deseja imprimir o comprovante de pagamento?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return resposta == QMessageBox.StandardButton.Yes

    def _imprimir_relatorio(self):
        """Imprime relatório de recebimentos"""
        try:
            status_filtro = self._get_status_selecionado()
            data_inicio_str = self.data_inicio.text().strip()
            data_fim_str = self.data_fim.text().strip()

            if data_inicio_str and not validar_data(data_inicio_str):
                QMessageBox.warning(
                    cast(QWidget, self), "Aviso", "Data inicial inválida"
                )
                return
            if data_fim_str and not validar_data(data_fim_str):
                QMessageBox.warning(cast(QWidget, self), "Aviso", "Data final inválida")
                return

            filename = PrintRelatRecebimento.gerar_relatorio(
                data_inicio_str,
                data_fim_str,
                status_filtro,
                self.busca_cliente.text(),
                "relatorios",
            )

            mostrar_pdf(cast(QWidget, self), filename, "Relatório de recebimentos")
        except Exception as e:
            QMessageBox.critical(
                cast(QWidget, self),
                "Erro na Exportação",
                f"Erro ao exportar relatório:\n{e!s}",
            )
