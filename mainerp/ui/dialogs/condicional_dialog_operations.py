"""Componentes de CondicionalDialog."""

from datetime import datetime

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
from mainerp.data.models.condicional import Condicional
from mainerp.data.money import de_centavos, para_centavos
from mainerp.domain.utils.helpers import (
    aplicar_desconto_total,
    calcular_subtotal,
    formatar_moeda,
)
from mainerp.ui.dialogs.cliente_selection_dialog import ClienteSelectionDialog
from mainerp.ui.dialogs.movimento_comum import (
    buscar_por_codigo,
    marcar_observacao,
    mostrar_aviso_pessoa,
    mostrar_pessoa,
    texto_contagem,
)
from mainerp.ui.dialogs.observacao_dialog import ObservacaoDialog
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

__all__ = ["_CondicionalDialogOperations"]


class _CondicionalDialogOperations(ComponentMixin):
    def _cancelar_condicional(self):
        """Método próprio para cancelar - verifica modificações"""
        if not self._modificacoes_nao_salvas:
            self.reject()
            return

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
                try:
                    self._salvar_condicional()
                    self.reject()
                except Exception as e:
                    registrar_excecao(
                        __name__,
                        "Exception handled in CondicionalDialog._cancelar_condicional in dialogs/condicional_dialog.py",
                    )
                    QMessageBox.warning(
                        self, "Erro ao salvar", f"Não foi possível salvar: {e!s}"
                    )
                    return
            elif reply == QMessageBox.StandardButton.Discard:
                self.reject()
        else:
            self.reject()

    def _selecionar_cliente(self):
        """F2 - Selecionar cliente"""
        dialog = ClienteSelectionDialog(self)
        if dialog.exec():
            cliente = dialog.get_cliente_selecionado()
            if cliente:
                self._definir_cliente(cliente)
                self.date_devolucao.setFocus()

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
        self.date_devolucao.setFocus()

    def _definir_cliente(self, cliente: Cliente, modificado: bool = True) -> None:
        """Cliente da condicional: código, nome e documento na linha do cliente."""
        self.cliente_selecionado = cliente
        mostrar_pessoa(self.linha_cliente, cliente.id, cliente.nome, cliente.cpf_cnpj)
        if modificado:
            self._marcar_como_modificado()
        self._verificar_habilitar_salvamento()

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
        """Na edição, a própria reserva não conta contra a condicional."""
        return getattr(self.condicional_id, "id", self.condicional_id)

    def _calcular_estoque_disponivel(self, produto) -> int:
        """Estoque livre de outras condicionais; na edição, ignora a própria reserva."""
        condicional_id = getattr(self.condicional_id, "id", self.condicional_id)
        return produto.calcular_estoque_disponivel(condicional_id)

    def _avisar_sem_estoque(self, produto) -> None:
        """Informa que o produto não tem unidades livres e o motivo."""
        condicional_id = getattr(self.condicional_id, "id", self.condicional_id)
        QMessageBox.warning(
            self,
            "Produto sem estoque",
            mensagem_sem_estoque(produto, "incluído na condicional", condicional_id),
        )

    def _processar_produto(self, produto):
        """Processa produto selecionado com validações"""
        if produto.preco_venda <= 0:
            QMessageBox.warning(
                self,
                "Produto inválido",
                f"O produto '{produto.nome}' possui preço de venda 0 e não pode ser vendido.",
            )
            return

        maximo = maximo_quantidade(self._calcular_estoque_disponivel(produto))
        if maximo <= 0:
            self._avisar_sem_estoque(produto)
            return

        quantidade = solicitar_quantidade(
            self,
            nome_com_variacao(produto.nome, produto.cor, produto.tamanho),
            maximo,
        )
        if quantidade is None:
            return
        if quantidade <= 0 or quantidade > maximo:
            QMessageBox.warning(
                self,
                "Quantidade inválida",
                f"Quantidade deve estar entre 1 e {maximo}.",
            )
            return

        preco_venda = solicitar_preco_venda(
            produto.preco_venda, self, ajustar_recuo_campo=True
        )
        if preco_venda is not None:
            from mainerp.data.models.produto import Produto

            produto_condicional = Produto(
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

            self._adicionar_produto(produto_condicional, quantidade)

    def _adicionar_produto(self, produto, quantidade):
        """Adiciona produto à condicional"""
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
            ignorar_condicional_id=getattr(
                self.condicional_id, "id", self.condicional_id
            ),
        ):
            return

        subtotal = calcular_subtotal(produto.preco_venda, quantidade)

        # Verificar se produto já existe
        for i, prod in enumerate(self.produtos_selecionados):
            if prod["id"] == produto.id:
                nova_quantidade = prod["quantidade"] + quantidade
                self.produtos_selecionados[i]["quantidade"] = nova_quantidade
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
                f"Remover {self.produtos_selecionados[current_row]['nome']} da condicional?",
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
        total_sem_desconto = float(de_centavos(total_sem_desconto_centavos))

        desconto_dialog = QInputDialog(self)
        desconto_dialog.setWindowTitle("Desconto na Condicional")
        desconto_dialog.setLabelText(
            f"Valor total: R$ {total_sem_desconto:.2f}\n\nDigite o valor do desconto:"
        )
        desconto_dialog.setDoubleValue(self.desconto_total)
        desconto_dialog.setDoubleMinimum(0.0)
        desconto_dialog.setDoubleMaximum(total_sem_desconto)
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

        desconto_dialog.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.CustomizeWindowHint
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )

        desconto_dialog.setFixedSize(450, 200)

        if desconto_dialog.exec() == QDialog.DialogCode.Accepted:
            desconto = desconto_dialog.doubleValue()
            self.desconto_total = desconto
            self._calcular_total()
            self._marcar_como_modificado()

    def _calcular_total(self):
        """Calcula total da condicional com desconto"""
        total_produtos_centavos = sum(
            para_centavos(prod["subtotal"]) for prod in self.produtos_selecionados
        )
        total_produtos = float(de_centavos(total_produtos_centavos))
        total_condicional = aplicar_desconto_total(total_produtos, self.desconto_total)

        self.label_subtotal.setText(formatar_moeda(total_produtos))
        self.label_desconto_aplicado.setText(formatar_moeda(self.desconto_total))
        self.label_total_final.setText(formatar_moeda(total_condicional))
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
            from mainerp.data.models.produto import Produto

            produto_obj = Produto.buscar_por_id(produto["id"])

            id_item = QTableWidgetItem(str(produto["id"]))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 0, id_item)

            self.tabela_produtos.setItem(row, 1, QTableWidgetItem(produto["nome"]))

            cor_item = QTableWidgetItem(
                produto_obj.cor if produto_obj and produto_obj.cor else ""
            )
            cor_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 2, cor_item)

            tamanho_item = QTableWidgetItem(
                produto_obj.tamanho if produto_obj and produto_obj.tamanho else ""
            )
            tamanho_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 3, tamanho_item)

            ref_item = QTableWidgetItem(
                produto_obj.referencia if produto_obj and produto_obj.referencia else ""
            )
            ref_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 4, ref_item)

            preco_item = QTableWidgetItem(formatar_moeda(produto["preco"]))
            preco_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_produtos.setItem(row, 6, preco_item)

            qtde_item = QTableWidgetItem(str(produto["quantidade"]))
            qtde_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 5, qtde_item)

            subtotal_item = QTableWidgetItem(formatar_moeda(produto["subtotal"]))
            subtotal_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_produtos.setItem(row, 7, subtotal_item)

        if self.produtos_selecionados:
            self.tabela_produtos.scrollToBottom()
            ultima_linha = len(self.produtos_selecionados) - 1
            self.tabela_produtos.selectRow(ultima_linha)

        self._calcular_total()
        self._verificar_habilitar_salvamento()

    def _verificar_habilitar_salvamento(self):
        """Verifica se pode habilitar salvamento"""
        pode_salvar = (
            len(self.produtos_selecionados) > 0 and self.cliente_selecionado is not None
        )
        self.btn_salvar.setEnabled(pode_salvar)

    def _carregar_dados(self):
        """Carrega dados da condicional para edição"""
        if self.condicional_id:
            try:
                condicional_id = getattr(self.condicional_id, "id", self.condicional_id)

                condicional = Condicional.buscar_por_id(condicional_id)
                if condicional:
                    self.data_condicional = condicional.data_condicional
                    cliente = Cliente.buscar_por_id(condicional.cliente_id)
                    if cliente:
                        self._definir_cliente(cliente, modificado=False)

                    if condicional.data_prevista_devolucao:
                        data_str = condicional.data_prevista_devolucao.strftime(
                            "%d/%m/%Y"
                        )
                        self.date_devolucao.setText(data_str)
                    else:
                        data_padrao = Condicional.calcular_data_padrao_devolucao(
                            condicional.data_condicional
                        )
                        self.date_devolucao.setText(data_padrao.strftime("%d/%m/%Y"))

                    self.observacao = condicional.observacao or ""
                    marcar_observacao(self.btn_observacao, self.observacao)
                    self.desconto_total = condicional.desconto or 0.0

                    for item in condicional.itens:
                        self.produtos_selecionados.append(
                            {
                                "id": item["produto_id"],
                                "nome": item["produto_nome"],
                                "preco": item["preco_unitario"],
                                "quantidade": item["quantidade"],
                                "subtotal": item["quantidade"] * item["preco_unitario"],
                            }
                        )

                    self._atualizar_tabela()
                    self._modificacoes_nao_salvas = False
                    self._atualizar_indicador_modificacoes()
            except Exception as e:
                registrar_excecao(
                    __name__,
                    "Exception handled in CondicionalDialog._carregar_dados in dialogs/condicional_dialog.py",
                )
                QMessageBox.warning(
                    self, "Erro", f"Erro ao carregar condicional: {e!s}"
                )

    def _obter_data_prevista_devolucao(self):
        data_texto = self.date_devolucao.text().strip()
        if data_texto:
            try:
                data_devolucao = datetime.strptime(data_texto, "%d/%m/%Y").date()
            except ValueError as erro:
                raise ValueError("Formato de data deve ser DD/MM/AAAA.") from erro
        else:
            data_devolucao = Condicional.calcular_data_padrao_devolucao(
                self.data_condicional
            )

        if data_devolucao < self.data_condicional:
            raise ValueError(
                "A data prevista de devolução não pode ser anterior à data da condicional."
            )
        return data_devolucao

    def _salvar_condicional(self):
        """F5 - Salvar condicional"""
        if self.cliente_selecionado is None:
            QMessageBox.warning(
                self, "Aviso", "Selecione um cliente para a condicional."
            )
            return False

        if not self.produtos_selecionados:
            QMessageBox.warning(
                self, "Aviso", "Adicione pelo menos um produto à condicional."
            )
            return False

        try:
            data_devolucao = self._obter_data_prevista_devolucao()
        except ValueError as erro:
            QMessageBox.warning(self, "Data Inválida", str(erro))
            return False

        try:
            cliente_id = (
                self.cliente_selecionado.id
                if hasattr(self.cliente_selecionado, "id")
                else self.cliente_selecionado
            )

            condicional = Condicional(
                id=self.condicional_id,
                cliente_id=cliente_id,
                data_condicional=self.data_condicional,
                data_prevista_devolucao=data_devolucao,
                observacao=self.observacao,
                status="ativa",
                desconto=self.desconto_total,
            )

            for produto in self.produtos_selecionados:
                condicional.itens.append(
                    {
                        "produto_id": produto["id"],
                        "quantidade": produto["quantidade"],
                        "preco_unitario": float(produto["preco"]),
                    }
                )

            condicional_id = condicional.salvar()

            QMessageBox.information(
                self,
                "Sucesso",
                (
                    "Condicional atualizada com sucesso!"
                    if self.condicional_id
                    else "Condicional criada com sucesso!"
                ),
            )

            self.condicional_id = condicional_id
            self._modificacoes_nao_salvas = False
            self._atualizar_indicador_modificacoes()
            self.condicional_salva.emit()
            return True

        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Erro ao salvar condicional: {e!s}")
            return False

    def get_dados_condicional(self):
        """Retorna os dados da condicional para conversão em venda"""
        return {
            "cliente": self.cliente_selecionado,
            "produtos": self.produtos_selecionados.copy(),
            "data_devolucao": self._obter_data_prevista_devolucao(),
            "observacao": self.observacao,
            "desconto": self.desconto_total,
        }
