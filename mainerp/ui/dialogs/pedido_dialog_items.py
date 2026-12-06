"""Componentes de PedidoDialog."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFocusEvent
from PyQt6.QtWidgets import (
    QDialog,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTableWidgetItem,
    QVBoxLayout,
)

from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.produto import Produto
from mainerp.data.money import de_centavos, para_centavos
from mainerp.domain.utils.helpers import (
    calcular_subtotal,
    formatar_moeda,
)
from mainerp.domain.utils.pedido_utils import PedidoUtils
from mainerp.ui.dialogs.entrada_rapida import EntradaRapidaMixin
from mainerp.ui.dialogs.movimento_comum import (
    buscar_por_codigo,
    marcar_observacao,
    mostrar_aviso_pessoa,
    mostrar_pessoa,
    texto_contagem,
)
from mainerp.ui.dialogs.observacao_dialog import ObservacaoDialog
from mainerp.ui.dialogs.quantidade_dialog import (
    JANELA_FIXA,
    ajustar_recuo_campo_numerico,
    digitar_valor_no_dialogo,
    nome_com_variacao,
    solicitar_quantidade,
)
from mainerp.ui.formulario import configurar_botoes_formulario

__all__ = ["_PedidoDialogItems"]


class _PedidoDialogItems(EntradaRapidaMixin):
    ROTULO_CAMPO = "Custo unit."
    ROTULO_VALOR = "custo unitário"

    def _valor_sugerido(self, produto: Produto) -> float:
        return produto.preco_custo

    def _complemento_produto(self, produto: Produto) -> str:
        return (
            f"custo {formatar_moeda(produto.preco_custo)} · estoque: {produto.estoque}"
        )

    def _incluir_item_rapido(
        self, produto: Produto, quantidade: int, valor: float
    ) -> bool:
        self._adicionar_produto(produto, valor, quantidade)
        return True

    def _selecionar_fornecedor(self):
        """F2 - Selecionar fornecedor"""
        from .fornecedor_selection_dialog import FornecedorSelectionDialog

        dialog = FornecedorSelectionDialog(self)
        if dialog.exec():
            fornecedor = dialog.get_fornecedor_selecionado()
            if fornecedor:
                self._definir_fornecedor(fornecedor)

    def _buscar_fornecedor_pelo_codigo(self):
        """Enter no código: seleciona o fornecedor ativo com o código."""
        texto = self.linha_fornecedor.codigo.text()
        atual = self.fornecedor_selecionado
        if not texto.strip():
            return
        fornecedor, aviso = buscar_por_codigo(
            texto, Fornecedor.buscar_por_id, "Fornecedor"
        )
        if fornecedor is None:
            mostrar_aviso_pessoa(
                self.linha_fornecedor, aviso, atual.id if atual is not None else None
            )
            return
        self._definir_fornecedor(fornecedor)
        self.entry_codigo.setFocus()

    def _definir_fornecedor(self, fornecedor: Fornecedor, modificado: bool = True):
        """Fornecedor do pedido: código, nome e CNPJ na linha do fornecedor."""
        self.fornecedor_selecionado = fornecedor
        mostrar_pessoa(
            self.linha_fornecedor, fornecedor.id, fornecedor.nome, fornecedor.cnpj
        )
        if modificado:
            self._marcar_como_modificado()
        self._verificar_habilitar_finalizacao()

    def _selecionar_produto(self):
        """F3 - Adicionar produto"""
        from .produto_selection_dialog import ProdutoSelectionDialog

        dialog = ProdutoSelectionDialog(self)
        if dialog.exec():
            produto = dialog.get_produto_selecionado()
            if produto:
                self._processar_produto(produto)

    def _abrir_observacao(self):
        """F4 - Abrir dialog de observação"""
        dialog = ObservacaoDialog(self.observacao, self)
        if dialog.exec():
            nova_observacao = dialog.get_observacao()
            if nova_observacao != self.observacao:
                self.observacao = nova_observacao
                marcar_observacao(self.btn_observacao, self.observacao)
                self._marcar_como_modificado()

    def _processar_produto(self, produto):
        """Solicita quantidade e valor unitário de compra do produto."""
        if not hasattr(produto, "nome"):
            QMessageBox.warning(
                self, "Produto inválido", "Produto selecionado é inválido."
            )
            return

        quantidade = solicitar_quantidade(
            self,
            nome_com_variacao(
                produto.nome,
                getattr(produto, "cor", None),
                getattr(produto, "tamanho", None),
            ),
            10000,
        )
        if quantidade is None:
            return
        if quantidade <= 0:
            QMessageBox.warning(self, "Aviso", "A quantidade deve ser maior que zero.")
            return

        valor_sugerido = getattr(produto, "preco_custo", 0) or 10.0
        if valor_sugerido <= 0:
            valor_sugerido = 10.0
        valor_compra_dialog = QInputDialog(self)
        valor_compra_dialog.setWindowTitle("Valor de Compra")
        valor_compra_dialog.setLabelText("Digite o valor unitário de compra:")
        valor_compra_dialog.setDoubleValue(valor_sugerido)
        valor_compra_dialog.setDoubleMinimum(0.01)
        valor_compra_dialog.setDoubleMaximum(9999999.99)
        valor_compra_dialog.setDoubleDecimals(2)
        ajustar_recuo_campo_numerico(valor_compra_dialog)
        digitar_valor_no_dialogo(valor_compra_dialog)
        valor_compra_dialog.setWindowFlags(JANELA_FIXA)
        valor_compra_dialog.setFixedSize(450, 220)

        from PyQt6.QtCore import QTimer
        from PyQt6.QtWidgets import QDoubleSpinBox

        def configurar_spinbox_valor_compra():
            spinboxes = valor_compra_dialog.findChildren(QDoubleSpinBox)
            for spinbox in spinboxes:
                spinbox.setRange(0.01, 9999999.99)
                spinbox.setFixedWidth(220)
                spinbox.setGroupSeparatorShown(True)
                spinbox.setValue(valor_sugerido)
                spinbox.selectAll()
                QTimer.singleShot(100, spinbox.selectAll)

                def selecionar_tudo_ao_focar(
                    event: QFocusEvent | None, sb: QDoubleSpinBox = spinbox
                ) -> None:
                    QDoubleSpinBox.focusInEvent(sb, event)
                    sb.selectAll()

                spinbox.focusInEvent = selecionar_tudo_ao_focar
                break

        QTimer.singleShot(50, configurar_spinbox_valor_compra)
        if valor_compra_dialog.exec() != QDialog.DialogCode.Accepted:
            return

        valor_compra = valor_compra_dialog.doubleValue()
        if valor_compra <= 0:
            QMessageBox.warning(
                self, "Aviso", "O valor de compra deve ser maior que zero."
            )
            return
        self._adicionar_produto(produto, valor_compra, quantidade)

    def _adicionar_produto(self, produto, valor_compra, quantidade):
        """Adiciona um item com quantidade e valor unitário de compra."""
        subtotal = calcular_subtotal(valor_compra, quantidade)

        # Verificar se produto já existe
        for i, prod in enumerate(self.produtos_selecionados):
            if prod["id"] == produto.id:
                nova_quantidade = prod["quantidade"] + quantidade
                self.produtos_selecionados[i]["quantidade"] = nova_quantidade
                self.produtos_selecionados[i]["valor_compra"] = valor_compra
                self.produtos_selecionados[i]["subtotal"] = calcular_subtotal(
                    valor_compra, nova_quantidade
                )
                self._atualizar_tabela()
                self._marcar_como_modificado()  # NOVO: Marca como modificado
                return

        # Adicionar novo produto
        self.produtos_selecionados.append(
            {
                "id": produto.id,
                "nome": produto.nome,
                "valor_compra": valor_compra,
                "quantidade": quantidade,
                "subtotal": subtotal,
            }
        )

        self._atualizar_tabela()
        self._marcar_como_modificado()  # NOVO: Marca como modificado

    def _remover_produto(self):
        """Delete - Remove produto selecionado"""
        current_row = self.tabela_produtos.currentRow()
        if current_row >= 0 and current_row < len(self.produtos_selecionados):
            reply = QMessageBox.question(
                self,
                "Confirmar Remoção",
                f"Remover {self.produtos_selecionados[current_row]['nome']} do pedido?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )

            if reply == QMessageBox.StandardButton.Yes:
                self.produtos_selecionados.pop(current_row)
                self._atualizar_tabela()
                self._marcar_como_modificado()  # NOVO: Marca como modificado
        else:
            QMessageBox.warning(self, "Seleção", "Selecione um produto para remover.")

    def _definir_frete_desconto(self):
        """F10 - Definir frete e desconto - ATUALIZADO PARA DIÁLOGO MAIS CONSISTENTE"""
        if not self.produtos_selecionados:
            QMessageBox.warning(
                self, "Aviso", "Adicione produtos antes de definir frete e desconto."
            )
            return

        subtotal_centavos = sum(
            para_centavos(prod["subtotal"]) for prod in self.produtos_selecionados
        )
        subtotal_produtos = float(de_centavos(subtotal_centavos))

        # Criar um diálogo personalizado mais consistente
        from PyQt6.QtWidgets import (
            QDialog,
            QDialogButtonBox,
            QFormLayout,
        )

        dialog = QDialog(self)
        dialog.setWindowTitle("Frete e Desconto")
        dialog.setMinimumWidth(400)

        layout = QVBoxLayout(dialog)

        # Informações do subtotal
        subtotal_label = QLabel(
            f"Subtotal dos produtos: {formatar_moeda(subtotal_produtos)}"
        )
        subtotal_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtotal_label)

        # Formulário
        form_layout = QFormLayout()

        # Campo Frete
        frete_input = QLineEdit()
        frete_input.setText(str(self.valor_frete) if self.valor_frete > 0 else "0.00")
        frete_input.setPlaceholderText("0.00")
        form_layout.addRow("Frete (R$):", frete_input)

        # Campo Desconto
        desconto_input = QLineEdit()
        desconto_input.setText(
            str(self.valor_desconto) if self.valor_desconto > 0 else "0.00"
        )
        desconto_input.setPlaceholderText("0.00")
        form_layout.addRow("Desconto (R$):", desconto_input)

        layout.addLayout(form_layout)

        # Botões
        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(botoes, "Aplicar")
        botoes.accepted.connect(dialog.accept)
        botoes.rejected.connect(dialog.reject)
        layout.addWidget(botoes)

        # Configurar como diálogo modal
        dialog.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.CustomizeWindowHint
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowCloseButtonHint
        )

        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                # Converter valores
                novo_frete = float(frete_input.text().replace(",", ".") or 0)
                novo_desconto = float(desconto_input.text().replace(",", ".") or 0)

                # Validar valores
                if novo_frete < 0:
                    QMessageBox.warning(self, "Aviso", "O frete não pode ser negativo.")
                    return

                if novo_desconto < 0:
                    QMessageBox.warning(
                        self, "Aviso", "O desconto não pode ser negativo."
                    )
                    return

                if novo_desconto > subtotal_produtos:
                    QMessageBox.warning(
                        self,
                        "Aviso",
                        f"Desconto (R$ {novo_desconto:.2f}) não pode ser maior que o subtotal (R$ {subtotal_produtos:.2f}).",
                    )
                    return

                self.valor_frete = novo_frete
                self.valor_desconto = novo_desconto
                self._calcular_total()
                self._marcar_como_modificado()

            except ValueError:
                QMessageBox.warning(
                    self,
                    "Erro",
                    "Digite valores numéricos válidos para frete e desconto.",
                )

    def _calcular_total(self):
        """Calcula total do pedido - ATUALIZADO com desconto"""
        subtotal, total = PedidoUtils.calcular_totais_pedido(
            self.produtos_selecionados,
            frete=self.valor_frete,
            desconto=self.valor_desconto,
        )

        self.label_subtotal.setText(formatar_moeda(subtotal))
        self.label_desconto.setText(formatar_moeda(self.valor_desconto))
        self.label_frete.setText(formatar_moeda(self.valor_frete))
        self.label_total.setText(formatar_moeda(total))
        self.label_contagem.setText(texto_contagem(self.produtos_selecionados))

        # NOVO: Atualiza indicador visual de modificações
        self._atualizar_indicador_modificacoes()

    def _atualizar_indicador_modificacoes(self):
        """Atualiza indicador visual de modificações não salvas"""
        if self._modificacoes_nao_salvas:
            self.label_modificacoes.setText("Modificações não salvas")
            self.label_modificacoes.setVisible(True)
        else:
            self.label_modificacoes.setVisible(False)

    def _atualizar_tabela(self):
        """Atualiza tabela de produtos - MODIFICADO para incluir Cor, Tamanho, Referência e scroll automático"""
        self.tabela_produtos.setRowCount(len(self.produtos_selecionados))

        for row, produto in enumerate(self.produtos_selecionados):
            # Buscar dados completos do produto para cor, tamanho e referência
            from mainerp.data.models.produto import Produto

            produto_obj = Produto.buscar_por_id(produto["id"])

            # ID
            id_item = QTableWidgetItem(str(produto["id"]))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 0, id_item)

            # Nome
            self.tabela_produtos.setItem(row, 1, QTableWidgetItem(produto["nome"]))

            # Cor
            cor_item = QTableWidgetItem(
                produto_obj.cor if produto_obj and produto_obj.cor else ""
            )
            cor_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 2, cor_item)

            # Tamanho
            tamanho_item = QTableWidgetItem(
                produto_obj.tamanho if produto_obj and produto_obj.tamanho else ""
            )
            tamanho_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 3, tamanho_item)

            # Referência
            ref_item = QTableWidgetItem(
                produto_obj.referencia if produto_obj and produto_obj.referencia else ""
            )
            ref_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 4, ref_item)

            valor_compra_item = QTableWidgetItem(
                formatar_moeda(produto["valor_compra"])
            )
            valor_compra_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_produtos.setItem(row, 6, valor_compra_item)

            # Quantidade
            qtde_item = QTableWidgetItem(str(produto["quantidade"]))
            qtde_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 5, qtde_item)

            # Subtotal
            subtotal_item = QTableWidgetItem(formatar_moeda(produto["subtotal"]))
            subtotal_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_produtos.setItem(row, 7, subtotal_item)

        # Rolar para o final da tabela para mostrar o produto recém-adicionado
        if self.produtos_selecionados:
            self.tabela_produtos.scrollToBottom()
            # Também selecionar a última linha para destacar o produto adicionado
            ultima_linha = len(self.produtos_selecionados) - 1
            self.tabela_produtos.selectRow(ultima_linha)

        self._calcular_total()
        self._verificar_habilitar_finalizacao()

    def _verificar_habilitar_finalizacao(self):
        """Verifica se pode habilitar finalização"""
        pode_finalizar = (
            len(self.produtos_selecionados) > 0
            and self.fornecedor_selecionado is not None
        )
        self.btn_finalizar.setEnabled(pode_finalizar)
