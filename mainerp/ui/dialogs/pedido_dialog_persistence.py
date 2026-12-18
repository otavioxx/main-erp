"""Componentes de PedidoDialog."""

from PyQt6.QtWidgets import (
    QMessageBox,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.data.money import para_centavos
from mainerp.domain.utils.helpers import (
    formatar_moeda,
)
from mainerp.domain.utils.pedido_utils import PedidoUtils
from mainerp.ui.dialogs.movimento_comum import marcar_observacao
from mainerp.ui.mixins.component_mixin import ComponentMixin

__all__ = ["_PedidoDialogPersistence"]


class _PedidoDialogPersistence(ComponentMixin):
    def _cancelar_pedido(self):
        """Método próprio para cancelar - verifica modificações"""
        # Se não há modificações, apenas fecha
        if not self._modificacoes_nao_salvas:
            self.reject()
            return

        # Se há modificações, pergunta ao usuário
        if self._tem_dados_para_salvar():
            reply = QMessageBox.question(
                self,
                "Modificações não salvas",
                "Você tem modificações não salvas. Deseja salvar antes de cancelar?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )

            if reply == QMessageBox.StandardButton.Save:
                # Tenta finalizar
                try:
                    # Se salvou, a própria finalização fecha a janela; se não,
                    # o pedido continua aberto para correção.
                    self._finalizar_pedido()
                except Exception as e:
                    # Se houver erro ao salvar, não fecha
                    registrar_excecao(
                        __name__,
                        "Exception handled in PedidoDialog._cancelar_pedido in dialogs/pedido_dialog.py",
                    )
                    QMessageBox.warning(
                        self, "Erro ao salvar", f"Não foi possível salvar: {e!s}"
                    )
                    return

            elif reply == QMessageBox.StandardButton.Discard:
                self.reject()  # Descarta modificações e fecha

            # Se escolheu Cancelar, não faz nada (permanece na tela)
        else:
            self.reject()

    def _finalizar_pedido(self) -> bool:
        """F5 - Finalizar pedido; devolve se o pedido foi gravado."""
        if not self.fornecedor_selecionado:
            QMessageBox.warning(self, "Aviso", "Selecione um fornecedor.")
            return False

        if not self.produtos_selecionados:
            QMessageBox.warning(self, "Aviso", "Adicione pelo menos um produto.")
            return False

        subtotal, total = PedidoUtils.calcular_totais_pedido(
            self.produtos_selecionados,
            frete=self.valor_frete,
            desconto=self.valor_desconto,
        )

        # Remover ou alterar itens depois de aplicar o desconto muda o subtotal.
        try:
            PedidoUtils.conferir_frete_desconto(
                para_centavos(subtotal),
                para_centavos(self.valor_frete),
                para_centavos(self.valor_desconto),
            )
        except ValueError as erro:
            QMessageBox.warning(
                self, "Aviso", f"{erro}\n\nAjuste em F10 - Frete e Desconto."
            )
            return False

        if self._confirmar_pedido(subtotal, total):
            try:
                observacao: str | None = self.observacao

                if self.pedido_editando:
                    self._atualizar_pedido_existente(observacao)
                    mensagem = "Pedido atualizado com sucesso!"
                else:
                    self._criar_novo_pedido(observacao)
                    mensagem = "Pedido realizado com sucesso!"

                QMessageBox.information(self, "Sucesso", mensagem)

                # Limpar flag de modificações após salvar com sucesso
                self._modificacoes_nao_salvas = False
                self._atualizar_indicador_modificacoes()

                self.pedido_realizado.emit()
                self.accept()
                return True

            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Erro ao processar pedido: {e!s}")
        return False

    def _confirmar_pedido(self, subtotal, total):
        """Confirma finalização do pedido"""
        pedido_editando = self.pedido_editando
        fornecedor = self.fornecedor_selecionado
        if fornecedor is None:
            raise RuntimeError("Não é possível confirmar o pedido sem fornecedor.")

        if pedido_editando is not None:
            titulo = "Confirmar Edição"
            mensagem = f"EDITAR Pedido #{pedido_editando.id}\n\n"
        else:
            titulo = "Confirmar Pedido"
            mensagem = "NOVO Pedido\n\n"

        mensagem += (
            f"Fornecedor: {fornecedor.nome}\nSubtotal: {formatar_moeda(subtotal)}\n"
        )

        # Incluir desconto apenas se houver
        if self.valor_desconto > 0:
            mensagem += f"Desconto: {formatar_moeda(self.valor_desconto)}\n"

        # Incluir frete apenas se houver
        if self.valor_frete > 0:
            mensagem += f"Frete: {formatar_moeda(self.valor_frete)}\n"

        mensagem += (
            f"Total: {formatar_moeda(total)}\n\n"
            f"Confirmar {'edição' if pedido_editando is not None else 'pedido'}?"
        )

        resposta = QMessageBox.question(
            self,
            titulo,
            mensagem,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return resposta == QMessageBox.StandardButton.Yes

    def _atualizar_pedido_existente(self, observacao: str | None) -> None:
        """Atualiza o cabeçalho e os itens do pedido na mesma transação."""
        pedido = self.pedido_editando
        fornecedor = self.fornecedor_selecionado
        if pedido is None:
            raise RuntimeError("Não há pedido em edição para atualizar.")
        if fornecedor is None:
            raise RuntimeError("Não é possível atualizar o pedido sem fornecedor.")
        if pedido.id is None:
            raise RuntimeError("Não é possível atualizar um pedido sem identificação.")
        if fornecedor.id is None:
            raise RuntimeError(
                "Não é possível atualizar o pedido sem identificação do fornecedor."
            )

        PedidoUtils.atualizar_pedido(
            pedido.id,
            fornecedor.id,
            self.produtos_selecionados,
            self.valor_frete,
            observacao,
            self.valor_desconto,
        )

    def _criar_novo_pedido(self, observacao: str | None) -> None:
        """Cria o cabeçalho e os itens do pedido na mesma transação."""
        fornecedor = self.fornecedor_selecionado
        if fornecedor is None:
            raise RuntimeError("Não é possível criar o pedido sem fornecedor.")

        if fornecedor.id is None:
            raise RuntimeError(
                "Não é possível criar o pedido sem identificação do fornecedor."
            )
        PedidoUtils.criar_pedido(
            fornecedor.id,
            self.produtos_selecionados,
            self.valor_frete,
            observacao,
            self.valor_desconto,
        )

    def _carregar_dados_existentes(self):
        """Carrega dados do pedido para edição"""
        if not self.pedido_editando:
            return

        self.setWindowTitle(f"Editar Pedido #{self.pedido_editando.id}")

        # Carregar fornecedor
        from mainerp.data.models.fornecedor import Fornecedor

        fornecedor = Fornecedor.buscar_por_id(self.pedido_editando.fornecedor_id)
        if fornecedor:
            self._definir_fornecedor(fornecedor, modificado=False)

        # Carregar dados
        if self.pedido_editando.observacao:
            self.observacao = self.pedido_editando.observacao
            marcar_observacao(self.btn_observacao, self.observacao)

        self.valor_frete = self.pedido_editando.valor_frete or 0.0
        self.valor_desconto = self.pedido_editando.desconto or 0.0

        # Carregar produtos
        itens = self.pedido_editando.obter_itens()
        for item in itens:
            self.produtos_selecionados.append(
                {
                    "id": item[2],  # produto_id
                    "nome": item[6],  # produto_nome
                    "valor_compra": item[4],
                    "quantidade": item[3],  # quantidade
                    "subtotal": item[5],  # subtotal
                }
            )

        self._atualizar_tabela()
        self._verificar_habilitar_finalizacao()

        # Após carregar dados, não há modificações não salvas inicialmente
        self._modificacoes_nao_salvas = False
        self._atualizar_indicador_modificacoes()
