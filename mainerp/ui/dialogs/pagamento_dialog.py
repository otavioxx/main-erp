"""Diálogo para seleção da forma de pagamento."""

from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication, QMouseEvent
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
)

from mainerp.data.models.duplicata import PRAZO_ENTRE_PARCELAS
from mainerp.data.models.vale_troca import FORMA_VALE, ValeTroca
from mainerp.data.money import de_centavos, para_centavos
from mainerp.domain.utils.helpers import formatar_moeda
from mainerp.domain.utils.venda_utils import VendaCalculator, VendaValidator
from mainerp.ui.formulario import (
    CampoData,
    SelectAllDoubleSpinBox,
    configurar_botoes_formulario,
    configurar_digitacao_numerica,
)
from mainerp.ui.theme_tokens import DIMENSOES


class _EntradaManual(SelectAllDoubleSpinBox):
    def stepEnabled(self) -> QAbstractSpinBox.StepEnabledFlag:
        return QAbstractSpinBox.StepEnabledFlag.StepNone


class _EditorEntrada(QLineEdit):
    def __init__(self, campo: SelectAllDoubleSpinBox):
        super().__init__(campo)
        self._campo = campo

    def mousePressEvent(self, event: QMouseEvent | None) -> None:
        super().mousePressEvent(event)
        if event is not None and event.button() == Qt.MouseButton.LeftButton:
            self._campo.selectAll()


class PagamentoDialog(QDialog):
    """Dialog para seleção de forma de pagamento."""

    def __init__(self, valor_total, cliente_id, parent=None):
        super().__init__(parent)
        self.valor_total = float(de_centavos(para_centavos(valor_total)))
        self.cliente_id = cliente_id
        self.saldo_vale_centavos = (
            ValeTroca.saldo_cliente(cliente_id) if cliente_id else 0
        )
        self._init_ui()

    def _init_ui(self):
        """Inicializa interface do dialog"""
        self.setWindowTitle("Forma de Pagamento")
        self.setMinimumSize(400, 200)  # Tamanho inicial menor

        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # Valor total
        valor_label = QLabel(f"Valor Total: {formatar_moeda(self.valor_total)}")
        valor_label.setProperty("class", "title")
        valor_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(valor_label)

        # Vale-troca (só aparece quando o cliente tem saldo)
        self.vale_group = QGroupBox("Vale-troca")
        vale_layout = QVBoxLayout(self.vale_group)
        vale_layout.addWidget(
            QLabel(
                "Saldo disponível: "
                f"{formatar_moeda(float(de_centavos(self.saldo_vale_centavos)))}"
            )
        )
        vale_h_layout = QHBoxLayout()
        vale_h_layout.addWidget(QLabel("Usar do vale:"))
        self.vale_input = _EntradaManual()
        editor_vale = _EditorEntrada(self.vale_input)
        self.vale_input.setLineEdit(editor_vale)
        self.vale_input.setDecimals(2)
        limite_vale = min(self.saldo_vale_centavos, para_centavos(self.valor_total))
        self.vale_input.setRange(0, float(de_centavos(max(0, limite_vale))))
        self.vale_input.setValue(float(de_centavos(max(0, limite_vale))))
        self.vale_input.setPrefix("R$ ")
        editor_vale.setTextMargins(DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0)
        vale_h_layout.addWidget(self.vale_input)
        vale_layout.addLayout(vale_h_layout)
        self.label_restante = QLabel()
        vale_layout.addWidget(self.label_restante)
        self.vale_group.setVisible(self.saldo_vale_centavos > 0)
        layout.addWidget(self.vale_group)

        # Forma de pagamento - MUDANÇA AQUI: Layout horizontal
        pagamento_group = QGroupBox("Forma de Pagamento")
        pagamento_layout = QHBoxLayout()  # Mudado de QVBoxLayout para QHBoxLayout

        self.forma_group = QButtonGroup(self)
        self.rb_dinheiro = QRadioButton("Dinheiro")
        self.rb_pix = QRadioButton("Pix")
        self.rb_cartao = QRadioButton("Cartão")
        self.rb_crediario = QRadioButton("Crediário")

        for rb in [self.rb_dinheiro, self.rb_pix, self.rb_cartao, self.rb_crediario]:
            self.forma_group.addButton(rb)
            pagamento_layout.addWidget(rb)

        self.rb_dinheiro.setChecked(True)
        pagamento_group.setLayout(pagamento_layout)
        self.pagamento_group = pagamento_group
        layout.addWidget(pagamento_group)

        self.entrada_group = QGroupBox("Valor de Entrada")
        entrada_layout = QVBoxLayout(self.entrada_group)
        self.entrada_input = _EntradaManual()
        editor_entrada = _EditorEntrada(self.entrada_input)
        self.entrada_input.setLineEdit(editor_entrada)
        self.entrada_input.setDecimals(2)
        self.entrada_input.setRange(0, max(0, self.valor_total))
        self.entrada_input.setPrefix("R$ ")
        editor_entrada.setTextMargins(
            DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0
        )
        entrada_layout.addWidget(self.entrada_input)
        self.label_financiado = QLabel()
        entrada_layout.addWidget(self.label_financiado)
        layout.addWidget(self.entrada_group)

        # Parcelas (só aparece no crediário)
        self.parcelas_group = QGroupBox("Parcelamento")
        parcelas_layout = QVBoxLayout()

        parcelas_h_layout = QHBoxLayout()
        parcelas_h_layout.addWidget(QLabel("Número de parcelas:"))

        self.parcelas_spinner = QSpinBox()
        self.parcelas_spinner.setMinimum(1)
        self.parcelas_spinner.setMaximum(24)
        self.parcelas_spinner.setValue(1)
        configurar_digitacao_numerica(self.parcelas_spinner)
        self.parcelas_spinner.setMaximumWidth(80)  # Metade do tamanho
        editor = self.parcelas_spinner.findChild(QLineEdit)
        if editor is None:
            raise RuntimeError("Campo numérico de parcelas sem editor de texto.")
        editor.setTextMargins(DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0)
        parcelas_h_layout.addWidget(self.parcelas_spinner)
        parcelas_h_layout.addStretch()

        parcelas_layout.addLayout(parcelas_h_layout)

        self.label_valor_parcela = QLabel("Valor da parcela: R$ 0,00")
        self.label_valor_parcela.setProperty("estadoVisual", "acento")
        parcelas_layout.addWidget(self.label_valor_parcela)

        self.parcelas_group.setLayout(parcelas_layout)
        layout.addWidget(self.parcelas_group)

        # Data vencimento (só aparece no crediário) - CAMPO NA MESMA LINHA
        self.vencimento_group = QGroupBox("Primeiro Vencimento")
        vencimento_layout = QVBoxLayout()

        # Layout horizontal para colocar label e campo na mesma linha
        vencimento_h_layout = QHBoxLayout()
        vencimento_h_layout.addWidget(QLabel("Data do primeiro vencimento:"))

        self.data_vencimento = CampoData()
        self.data_vencimento.setMaximumWidth(120)  # Metade do tamanho

        # Calcular data padrão (hoje + 30 dias)
        data_padrao = datetime.now() + PRAZO_ENTRE_PARCELAS
        self.data_vencimento.setText(data_padrao.strftime("%d/%m/%Y"))

        vencimento_h_layout.addWidget(self.data_vencimento)
        vencimento_h_layout.addStretch()  # Adiciona espaço à direita
        vencimento_layout.addLayout(vencimento_h_layout)

        self.vencimento_group.setLayout(vencimento_layout)
        layout.addWidget(self.vencimento_group)

        # Botões
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(button_box, "Confirmar")
        button_box.accepted.connect(self._validar_e_aceitar)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        self.setLayout(layout)

        # CONECTAR EVENTOS DEPOIS DE CRIAR TUDO
        for rb in [self.rb_dinheiro, self.rb_pix, self.rb_cartao, self.rb_crediario]:
            rb.toggled.connect(self._atualizar_campos)

        self.parcelas_spinner.valueChanged.connect(self._calcular_parcela)
        self.entrada_input.valueChanged.connect(self._calcular_parcela)
        self.vale_input.valueChanged.connect(self._atualizar_campos)

        # AGORA SIM PODE CHAMAR O MÉTODO
        self._atualizar_campos()

        # Centralizar a janela ao abrir
        self._centralizar_janela()

    def _centralizar_janela(self):
        """Centraliza a janela na tela"""
        parent = self.parentWidget()
        if parent is not None:
            # Se tem parent, centraliza em relação ao parent
            parent_geometry = parent.geometry()
            x = parent_geometry.x() + (parent_geometry.width() - self.width()) // 2
            y = parent_geometry.y() + (parent_geometry.height() - self.height()) // 2
            self.move(x, y)
        else:
            # Se não tem parent, centraliza na tela
            primary_screen = QGuiApplication.primaryScreen()
            if primary_screen is None:
                raise RuntimeError("Não foi possível localizar a tela principal.")
            screen = primary_screen.geometry()
            x = (screen.width() - self.width()) // 2
            y = (screen.height() - self.height()) // 2
            self.move(x, y)

    def _vale_centavos(self) -> int:
        return para_centavos(self.vale_input.value()) if self.saldo_vale_centavos else 0

    def _restante_centavos(self) -> int:
        """Valor a pagar pela forma de pagamento, depois do vale."""
        return para_centavos(self.valor_total) - self._vale_centavos()

    def _pago_so_com_vale(self) -> bool:
        return self._vale_centavos() > 0 and self._restante_centavos() == 0

    def _atualizar_campos(self):
        """Mostra/oculta campos baseado na forma de pagamento"""
        restante = self._restante_centavos()
        self.label_restante.setText(
            f"Restante a pagar: {formatar_moeda(float(de_centavos(restante)))}"
        )
        so_vale = self._pago_so_com_vale()
        self.pagamento_group.setEnabled(not so_vale)
        self.entrada_input.setMaximum(float(de_centavos(max(0, restante))))
        is_crediario = self.rb_crediario.isChecked() and not so_vale

        self.entrada_group.setVisible(is_crediario)
        # Verificar se os grupos existem antes de tentar modificá-los
        if hasattr(self, "parcelas_group"):
            self.parcelas_group.setVisible(is_crediario)
        if hasattr(self, "vencimento_group"):
            self.vencimento_group.setVisible(is_crediario)

        # Redimensionar a janela automaticamente após mostrar/ocultar campos
        self.adjustSize()

        # Recentralizar a janela após redimensionar
        self._centralizar_janela()

        self._calcular_parcela()

    def _calcular_parcela(self):
        """Calcula valor da parcela"""
        if not hasattr(self, "label_valor_parcela") or not hasattr(
            self, "rb_crediario"
        ):
            return

        if self.rb_crediario.isChecked():
            valor_financiado_centavos = self._restante_centavos() - para_centavos(
                self.entrada_input.value()
            )
            self.label_financiado.setText(
                f"Valor financiado: {formatar_moeda(float(de_centavos(valor_financiado_centavos)))}"
            )
            if (
                valor_financiado_centavos > 0
                and hasattr(self, "parcelas_spinner")
                and self.parcelas_spinner.value() > 0
            ):
                parcelas = self.parcelas_spinner.value()
                valor_parcela_centavos = valor_financiado_centavos // parcelas
                valor_parcela = float(de_centavos(valor_parcela_centavos))
                texto = f"Valor da parcela: {formatar_moeda(valor_parcela)}"
                ultima = valor_financiado_centavos - valor_parcela_centavos * (
                    parcelas - 1
                )
                if ultima != valor_parcela_centavos:
                    texto += f" (última: {formatar_moeda(float(de_centavos(ultima)))})"
                self.label_valor_parcela.setText(texto)
            else:
                self.label_valor_parcela.setText("Valor da parcela: R$ 0,00")
        else:
            self.label_valor_parcela.setText("Valor da parcela: R$ 0,00")

    def _validar_data(self, data_str):
        """Valida se a data está no formato correto"""
        try:
            datetime.strptime(data_str, "%d/%m/%Y")
            return True
        except ValueError:
            return False

    def _validar_e_aceitar(self):
        """Valida dados antes de aceitar"""
        valido, erro = VendaValidator.validar_total_centavos(
            para_centavos(self.valor_total)
        )
        if not valido:
            QMessageBox.warning(self, "Erro", erro)
            return

        if self.rb_crediario.isChecked() and not self._pago_so_com_vale():
            try:
                financiado = VendaCalculator.calcular_financiado_centavos(
                    self._restante_centavos(),
                    para_centavos(self.entrada_input.value()),
                )
            except ValueError as erro:
                QMessageBox.warning(self, "Erro", str(erro))
                return

            if financiado < self.parcelas_spinner.value():
                QMessageBox.warning(
                    self,
                    "Erro",
                    "O valor financiado deve permitir parcelas de pelo menos R$ 0,01.",
                )
                return

            # Validar formato da data
            data_texto = self.data_vencimento.text().strip()
            if not self._validar_data(data_texto):
                QMessageBox.warning(
                    self, "Erro", "Data deve estar no formato DD/MM/AAAA."
                )
                return

        self.accept()

    def get_dados(self):
        """Retorna dados do pagamento - COMPATÍVEL COM CÓDIGO ORIGINAL"""
        so_vale = self._pago_so_com_vale()
        crediario = self.rb_crediario.isChecked() and not so_vale
        if so_vale:
            forma = FORMA_VALE
        elif self.rb_dinheiro.isChecked():
            forma = "Dinheiro"
        elif self.rb_pix.isChecked():
            forma = "Pix"
        elif self.rb_cartao.isChecked():
            forma = "Cartão"
        else:
            forma = "Crediario"

        parcelas = self.parcelas_spinner.value() if crediario else 1

        # MODIFICADO: Converter string de data para objeto date
        data_vencimento = None
        if crediario:
            data_texto = self.data_vencimento.text().strip()
            try:
                data_vencimento = datetime.strptime(data_texto, "%d/%m/%Y").date()
            except ValueError:
                # Se houver erro na conversão, usar data padrão
                data_vencimento = (datetime.now() + PRAZO_ENTRE_PARCELAS).date()

        entrada_centavos = para_centavos(self.entrada_input.value()) if crediario else 0
        valor_financiado = (
            float(
                de_centavos(
                    VendaCalculator.calcular_financiado_centavos(
                        self._restante_centavos(), entrada_centavos
                    )
                )
            )
            if crediario
            else self.valor_total
        )

        # Retorna no formato esperado pelo código original
        return {
            "forma_pagamento": forma,
            "parcelas": parcelas,
            "data_primeiro_vencimento": data_vencimento,
            "valor_entrada": float(de_centavos(entrada_centavos)),
            "valor_financiado": valor_financiado,
            "valor_vale": float(de_centavos(self._vale_centavos())),
        }
