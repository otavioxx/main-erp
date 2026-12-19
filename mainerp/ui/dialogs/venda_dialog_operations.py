"""Componentes de ProdutoVendaDialog."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QTableWidgetItem,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.data.models.cliente import Cliente
from mainerp.data.models.produto import Produto
from mainerp.data.money import de_centavos, para_centavos
from mainerp.domain.utils.helpers import (
    aplicar_desconto_total,
    calcular_subtotal,
    formatar_moeda,
    validar_quantidade,
)
from mainerp.domain.utils.venda_utils import VendaUtils, VendaValidator
from mainerp.ui.dialogs.cliente_selection_dialog import ClienteSelectionDialog
from mainerp.ui.dialogs.movimento_comum import (
    buscar_por_codigo,
    marcar_observacao,
    mostrar_aviso_pessoa,
    mostrar_pessoa,
    texto_contagem,
)
from mainerp.ui.dialogs.observacao_dialog import ObservacaoDialog
from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog
from mainerp.ui.dialogs.preco_venda_dialog import solicitar_preco_venda
from mainerp.ui.dialogs.produto_selection_dialog import ProdutoSelectionDialog
from mainerp.ui.dialogs.quantidade_dialog import (
    confirmar_estoque,
    digitar_valor_no_dialogo,
    maximo_quantidade,
    mensagem_sem_estoque,
    nome_com_variacao,
    solicitar_quantidade,
)
from mainerp.ui.mixins.component_mixin import ComponentMixin
from mainerp.ui.theme_tokens import DIMENSOES

__all__ = ["_VendaDialogOperations"]


class _VendaDialogOperations(ComponentMixin):
    def _cancelar_venda(self):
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
                    self._finalizar_venda()
                except Exception as e:
                    # Se houver erro ao salvar, não fecha
                    registrar_excecao(
                        __name__,
                        "Exception handled in ProdutoVendaDialog._cancelar_venda in dialogs/venda_dialog.py",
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

    def _selecionar_cliente(self):
        """F2 - Selecionar cliente"""
        dialog = ClienteSelectionDialog(self)
        if dialog.exec():
            cliente = dialog.get_cliente_selecionado()
            if cliente:
                self._definir_cliente(cliente)
                self.entry_codigo.setFocus()

    def _buscar_cliente_pelo_codigo(self):
        """Enter no código do cliente: seleciona o cliente ativo com o código."""
        texto = self.linha_cliente.codigo.text()
        atual = self.cliente_selecionado
        if not texto.strip():
            return
        cliente, aviso = buscar_por_codigo(texto, Cliente.buscar_por_id, "Cliente")
        if cliente is None:
            mostrar_aviso_pessoa(
                self.linha_cliente, aviso, atual.id if atual is not None else None
            )
            return
        self._definir_cliente(cliente)
        self.entry_codigo.setFocus()

    def _definir_cliente(self, cliente: Cliente, modificado: bool = True) -> None:
        """Cliente da venda: código, nome e documento na linha do cliente."""
        self.cliente_selecionado = cliente
        mostrar_pessoa(self.linha_cliente, cliente.id, cliente.nome, cliente.cpf_cnpj)
        if modificado:
            self._marcar_como_modificado()
        self._verificar_habilitar_finalizacao()

    def _selecionar_produto(self):
        """F3 - Adicionar produto"""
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

    def _reserva_ignorada(self) -> int | None:
        """Condicional sendo convertida, cuja reserva não conta contra a venda."""
        return self.condicional_origem_id

    def _calcular_estoque_disponivel(self, produto) -> int:
        """Estoque livre, sem contar a reserva da condicional sendo convertida."""
        return produto.calcular_estoque_disponivel(self.condicional_origem_id)

    def _avisar_sem_estoque(self, produto) -> None:
        """Informa que o produto não tem unidades livres e o motivo."""
        QMessageBox.warning(
            self,
            "Produto sem estoque",
            mensagem_sem_estoque(produto, "vendido", self.condicional_origem_id),
        )

    def _processar_produto(self, produto):
        """Processa produto selecionado com validações"""
        # Validações
        if produto.preco_venda <= 0:
            QMessageBox.warning(
                self,
                "Produto inválido",
                f"O produto '{produto.nome}' possui preço de venda 0 e não pode ser vendido.",
            )
            return

        estoque_disponivel = self._calcular_estoque_disponivel(produto)
        maximo = maximo_quantidade(estoque_disponivel)
        if maximo <= 0:
            self._avisar_sem_estoque(produto)
            return

        quantidade = solicitar_quantidade(
            self,
            nome_com_variacao(
                produto.nome,
                getattr(produto, "cor", None),
                getattr(produto, "tamanho", None),
            ),
            maximo,
        )
        if quantidade is None or not validar_quantidade(quantidade, maximo):
            return
        preco_venda = solicitar_preco_venda(
            produto.preco_venda,
            self,
            ajustar_recuo_campo=True,
            preco_promocional=(
                produto.preco_promocional if produto.promocao_vigente() else None
            ),
        )
        if preco_venda is not None:
            produto_venda = Produto(
                id=produto.id,
                nome=produto.nome,
                preco_custo=produto.preco_custo,
                preco_venda=preco_venda,
                estoque=produto.estoque,
                fornecedor_id=produto.fornecedor_id,
                ativo=produto.ativo,
                tamanho=produto.tamanho,
                cor=produto.cor,
                ea=produto.ea,
                referencia=produto.referencia,
            )

            self._adicionar_produto(produto_venda, quantidade)

    def _adicionar_produto(self, produto, quantidade):
        """Adiciona produto à venda"""
        # Validações finais
        if produto.preco_venda <= 0:
            return

        ja_selecionada = sum(
            prod["quantidade"]
            for prod in self.produtos_selecionados
            if prod["id"] == produto.id
        )
        if not confirmar_estoque(
            self,
            produto,
            quantidade,
            ja_selecionada=ja_selecionada,
            ignorar_condicional_id=self.condicional_origem_id,
        ):
            return

        subtotal = calcular_subtotal(produto.preco_venda, quantidade)

        # Verificar se produto já existe
        for i, prod in enumerate(self.produtos_selecionados):
            if prod["id"] == produto.id:
                nova_quantidade = prod["quantidade"] + quantidade
                self.produtos_selecionados[i]["quantidade"] = nova_quantidade
                self.produtos_selecionados[i]["preco"] = produto.preco_venda
                self.produtos_selecionados[i]["subtotal"] = calcular_subtotal(
                    produto.preco_venda, nova_quantidade
                )
                self._atualizar_tabela()
                self._marcar_como_modificado()
                return

        # Adicionar novo produto
        self.produtos_selecionados.append(
            {
                "id": produto.id,
                "nome": produto.nome,
                "preco": produto.preco_venda,
                "quantidade": quantidade,
                "subtotal": subtotal,
            }
        )

        self._atualizar_tabela()
        self._marcar_como_modificado()

    def _remover_produto(self):
        """Delete - Remove produto selecionado"""
        current_row = self.tabela_produtos.currentRow()
        if current_row >= 0 and current_row < len(self.produtos_selecionados):
            reply = QMessageBox.question(
                self,
                "Confirmar Remoção",
                f"Remover {self.produtos_selecionados[current_row]['nome']} da venda?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )

            if reply == QMessageBox.StandardButton.Yes:
                self.produtos_selecionados.pop(current_row)
                self._atualizar_tabela()
                self._marcar_como_modificado()
        else:
            QMessageBox.warning(self, "Seleção", "Selecione um produto para remover.")

    def _aplicar_desconto(self):
        """F10 - Aplicar desconto"""
        if not self.produtos_selecionados:
            QMessageBox.warning(
                self, "Aviso", "Adicione produtos antes de aplicar desconto."
            )
            return

        total_sem_desconto_centavos = sum(
            para_centavos(prod["subtotal"]) for prod in self.produtos_selecionados
        )
        valido, erro = VendaValidator.validar_total_centavos(
            total_sem_desconto_centavos
        )
        if not valido:
            QMessageBox.warning(self, "Total inválido", erro)
            return

        total_sem_desconto = float(de_centavos(total_sem_desconto_centavos))

        desconto_dialog = QInputDialog(self)
        desconto_dialog.setWindowTitle("Desconto na Nota")
        desconto_dialog.setLabelText(
            f"Valor total: R$ {total_sem_desconto:.2f}\n\nDigite o valor do desconto:"
        )
        desconto_dialog.setInputMode(QInputDialog.InputMode.DoubleInput)
        desconto_dialog.setDoubleMinimum(0.0)
        desconto_dialog.setDoubleMaximum(
            float(de_centavos(total_sem_desconto_centavos - 1))
        )
        desconto_dialog.setDoubleValue(self.desconto_total)
        desconto_dialog.setDoubleDecimals(2)
        digitar_valor_no_dialogo(desconto_dialog)

        spinbox_desconto = desconto_dialog.findChild(QDoubleSpinBox)
        if spinbox_desconto is None:
            raise RuntimeError("Diálogo de desconto sem campo numérico.")
        editor_desconto = spinbox_desconto.findChild(QLineEdit)
        if editor_desconto is None:
            raise RuntimeError("Campo numérico de desconto sem editor de texto.")
        editor_desconto.setTextMargins(
            DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0
        )

        if desconto_dialog.exec() == QDialog.DialogCode.Accepted:
            self.desconto_total = desconto_dialog.doubleValue()
            self._calcular_total()
            self._marcar_como_modificado()

    def _calcular_total(self):
        """Calcula total da venda com desconto"""
        total_produtos_centavos = sum(
            para_centavos(prod["subtotal"]) for prod in self.produtos_selecionados
        )
        total_produtos = float(de_centavos(total_produtos_centavos))
        total_venda = aplicar_desconto_total(total_produtos, self.desconto_total)

        self.label_subtotal.setText(formatar_moeda(total_produtos))
        self.label_desconto_aplicado.setText(formatar_moeda(self.desconto_total))
        self.label_total_final.setText(formatar_moeda(total_venda))
        self.label_contagem.setText(texto_contagem(self.produtos_selecionados))

        self._atualizar_indicador_modificacoes()

    def _atualizar_indicador_modificacoes(self):
        """Atualiza indicador visual de modificações não salvas"""
        if self._modificacoes_nao_salvas:
            self.label_modificacoes.setText("Modificações não salvas")
            self.label_modificacoes.setVisible(True)
        else:
            self.label_modificacoes.setVisible(False)

    def _atualizar_tabela(self):
        """Atualiza tabela de produtos"""
        self.tabela_produtos.setRowCount(len(self.produtos_selecionados))

        for row, produto in enumerate(self.produtos_selecionados):
            # Buscar dados completos do produto para cor, tamanho e referência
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

            # Preço
            preco_item = QTableWidgetItem(formatar_moeda(produto["preco"]))
            preco_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_produtos.setItem(row, 6, preco_item)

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
            len(self.produtos_selecionados) > 0 and self.cliente_selecionado is not None
        )
        self.btn_finalizar.setEnabled(pode_finalizar)

    def _finalizar_venda(self) -> bool:
        """F5 - Finalizar venda"""
        if self.cliente_selecionado is None:
            QMessageBox.warning(self, "Aviso", "Selecione um cliente para a venda.")
            return False

        if not self.produtos_selecionados:
            QMessageBox.warning(
                self, "Aviso", "Adicione pelo menos um produto à venda."
            )
            return False

        try:
            valido, erro = VendaUtils.validar_finalizacao(
                self.cliente_selecionado,
                self.produtos_selecionados,
                self.desconto_total,
                self.condicional_origem_id,
            )
            if not valido:
                QMessageBox.warning(self, "Venda não finalizada", erro)
                return False

            _, total_venda = VendaUtils.calcular_totais_venda(
                self.produtos_selecionados, self.desconto_total
            )
            pagamento_dialog = PagamentoDialog(
                total_venda, self.cliente_selecionado.id, self
            )
            if not pagamento_dialog.exec():
                return False

            valido, erro = VendaUtils.validar_finalizacao(
                self.cliente_selecionado,
                self.produtos_selecionados,
                self.desconto_total,
                self.condicional_origem_id,
            )
            if not valido:
                QMessageBox.warning(self, "Venda não finalizada", erro)
                return False

            _, total_revalidado = VendaUtils.calcular_totais_venda(
                self.produtos_selecionados, self.desconto_total
            )
            if para_centavos(total_revalidado) != para_centavos(total_venda):
                QMessageBox.warning(
                    self,
                    "Venda não finalizada",
                    "O total da venda foi alterado durante o pagamento. "
                    "Revise os itens e o desconto antes de continuar.",
                )
                return False

            dados_pagamento = pagamento_dialog.get_dados()
            forma_pagamento = dados_pagamento["forma_pagamento"]
            parcelas = dados_pagamento["parcelas"]
            data_primeiro_vencimento = dados_pagamento["data_primeiro_vencimento"]
            valor_entrada = dados_pagamento["valor_entrada"]
            valor_financiado = dados_pagamento["valor_financiado"]
            valor_vale = dados_pagamento.get("valor_vale", 0.0)

            from mainerp.data.models.venda import Venda

            observacao = self.observacao

            venda = Venda(
                cliente_id=self.cliente_selecionado.id,
                total=total_venda,
                forma_pagamento=forma_pagamento,
                status=("concluida" if forma_pagamento != "Crediario" else "parcelada"),
                parcelas=parcelas,
                desconto=self.desconto_total,
                observacao=observacao,
                valor_entrada=valor_entrada,
                valor_financiado=valor_financiado,
                valor_vale=valor_vale,
            )
            # Venda, itens, estoque, parcelas e conversão da condicional de
            # origem são gravados juntos: se algo falhar, nada fica gravado.
            venda.registrar(
                self.produtos_selecionados,
                data_primeiro_vencimento=data_primeiro_vencimento,
                condicional_origem_id=self.condicional_origem_id,
            )

            if forma_pagamento == "Crediario":
                self.venda_crediario_realizada.emit(self.cliente_selecionado.id)

            QMessageBox.information(self, "Sucesso", "Venda realizada com sucesso!")
            self.venda_realizada.emit()

            # Limpar flag de modificações após salvar com sucesso
            self._modificacoes_nao_salvas = False
            self._atualizar_indicador_modificacoes()

            self.accept()
            return True

        except Exception as e:
            registrar_excecao(__name__, "Erro ao finalizar venda")
            QMessageBox.critical(self, "Erro", f"Erro ao processar venda: {e!s}")

        return False
