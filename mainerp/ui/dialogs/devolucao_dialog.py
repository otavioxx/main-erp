"""Diálogo para registrar a devolução de itens de uma venda."""

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from mainerp.core.config import obter_config
from mainerp.core.exceptions import ErroERP
from mainerp.data.models.devolucao import Devolucao, ItemDevolvivel
from mainerp.data.money import de_centavos
from mainerp.domain.utils.devolucao_utils import dias_desde_venda, valor_devolucao
from mainerp.domain.utils.helpers import (
    SelectAllSpinBox,
    UpperCaseSelectAllLineEdit,
    formatar_data,
    formatar_moeda,
)
from mainerp.ui.formulario import configurar_botoes_formulario

COLUNA_PRODUTO, COLUNA_VENDIDA, COLUNA_DISPONIVEL, COLUNA_DEVOLVER, COLUNA_VALOR = (
    range(5)
)


def _moeda(centavos: int) -> str:
    return formatar_moeda(float(de_centavos(centavos)))


class DevolucaoDialog(QDialog):
    """Seleciona itens e quantidades, mostra o valor e registra a devolução."""

    def __init__(self, venda, nome_cliente: str = "", parent=None):
        super().__init__(parent)
        self.venda = venda
        self.nome_cliente = nome_cliente
        self.devolucao_id: int | None = None
        self.itens: list[ItemDevolvivel] = [
            item
            for item in Devolucao.itens_devolviveis(venda.id)
            if item.quantidade_disponivel > 0
        ]
        self.quantidades: list[SelectAllSpinBox] = []
        self._init_ui()
        self._atualizar_total()

    def _init_ui(self):
        self.setWindowTitle(f"Devolução da venda #{self.venda.id}")
        self.setMinimumWidth(640)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        info = QGroupBox("Venda")
        info.setProperty("class", "clean-group")
        info_layout = QHBoxLayout(info)
        info_layout.setContentsMargins(8, 12, 8, 12)
        for texto in (
            f"Cliente: {self.nome_cliente or 'Não informado'}",
            f"Data: {formatar_data(str(self.venda.data_venda)[:10])}",
            f"Pagamento: {self.venda.forma_pagamento}",
            f"Total: {formatar_moeda(self.venda.total)}",
        ):
            info_layout.addWidget(QLabel(texto))
        info_layout.addStretch()
        layout.addWidget(info)

        itens = QGroupBox("Itens a devolver")
        itens.setProperty("class", "clean-group")
        itens_layout = QVBoxLayout(itens)
        itens_layout.setContentsMargins(8, 12, 8, 12)
        self.tabela = QTableWidget(len(self.itens), 5)
        self.tabela.setHorizontalHeaderLabels(
            ["Produto", "Vendida", "Disponível", "Devolver", "Valor"]
        )
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        vertical = self.tabela.verticalHeader()
        if vertical is not None:
            vertical.setVisible(False)
        cabecalho = self.tabela.horizontalHeader()
        if cabecalho is not None:
            cabecalho.setSectionResizeMode(
                COLUNA_PRODUTO, QHeaderView.ResizeMode.Stretch
            )
            for coluna in range(1, 5):
                cabecalho.setSectionResizeMode(
                    coluna, QHeaderView.ResizeMode.ResizeToContents
                )
        for linha, item in enumerate(self.itens):
            self.tabela.setItem(
                linha, COLUNA_PRODUTO, QTableWidgetItem(item.nome_produto)
            )
            for coluna, valor in (
                (COLUNA_VENDIDA, item.quantidade_vendida),
                (COLUNA_DISPONIVEL, item.quantidade_disponivel),
            ):
                celula = QTableWidgetItem(str(valor))
                celula.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabela.setItem(linha, coluna, celula)
            quantidade = SelectAllSpinBox()
            quantidade.setRange(0, item.quantidade_disponivel)
            quantidade.valueChanged.connect(self._atualizar_total)
            self.quantidades.append(quantidade)
            self.tabela.setCellWidget(linha, COLUNA_DEVOLVER, quantidade)
            valor = QTableWidgetItem(_moeda(0))
            valor.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela.setItem(linha, COLUNA_VALOR, valor)
        itens_layout.addWidget(self.tabela)
        self.total_label = QLabel()
        self.total_label.setProperty("class", "subtitle")
        self.total_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        itens_layout.addWidget(self.total_label)
        layout.addWidget(itens, 1)

        ressarcimento = QGroupBox("Ressarcimento")
        ressarcimento.setProperty("class", "clean-group")
        ressarcimento_layout = QVBoxLayout(ressarcimento)
        ressarcimento_layout.setContentsMargins(8, 12, 8, 12)
        formas_layout = QHBoxLayout()
        self.formas = QButtonGroup(self)
        for indice, forma in enumerate(Devolucao.FORMAS_RESSARCIMENTO):
            botao = QRadioButton(forma)
            botao.setChecked(indice == 0)
            self.formas.addButton(botao)
            formas_layout.addWidget(botao)
        formas_layout.addStretch()
        ressarcimento_layout.addLayout(formas_layout)
        ressarcimento_layout.addWidget(QLabel("Observação:"))
        self.observacao = UpperCaseSelectAllLineEdit()
        self.observacao.setMaxLength(200)
        ressarcimento_layout.addWidget(self.observacao)
        layout.addWidget(ressarcimento)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(botoes)
        confirmar = botoes.button(QDialogButtonBox.StandardButton.Ok)
        if confirmar is not None:
            confirmar.setText("Registrar devolução")
        botoes.accepted.connect(self._confirmar)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

    def quantidades_selecionadas(self) -> dict[int, int]:
        return {
            item.item_venda_id: campo.value()
            for item, campo in zip(self.itens, self.quantidades, strict=True)
            if campo.value() > 0
        }

    def forma_ressarcimento(self) -> str:
        botao = self.formas.checkedButton()
        return botao.text() if botao is not None else ""

    def _atualizar_total(self) -> int:
        total = 0
        for linha, (item, campo) in enumerate(
            zip(self.itens, self.quantidades, strict=True)
        ):
            valor = (
                valor_devolucao(
                    item.valor_liquido_centavos,
                    item.quantidade_vendida,
                    item.quantidade_devolvida,
                    campo.value(),
                )
                if campo.value() > 0
                else 0
            )
            total += valor
            celula = self.tabela.item(linha, COLUNA_VALOR)
            if celula is not None:
                celula.setText(_moeda(valor))
        self.total_label.setText(f"Total a devolver: {_moeda(total)}")
        return total

    def _confirmar(self):
        quantidades = self.quantidades_selecionadas()
        if not quantidades:
            QMessageBox.warning(self, "Aviso", "Informe a quantidade a devolver.")
            return

        prazo = obter_config().obter_prazo_devolucao()
        dias = dias_desde_venda(self.venda.data_venda, date.today())
        if dias > prazo:
            resposta = QMessageBox.question(
                self,
                "Fora do prazo",
                f"A venda foi feita há {dias} dias, acima do prazo de devolução "
                f"de {prazo} dias.\n\nDeseja registrar a devolução mesmo assim?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if resposta != QMessageBox.StandardButton.Yes:
                return

        total = self._atualizar_total()
        forma = self.forma_ressarcimento()
        resposta = QMessageBox.question(
            self,
            "Confirmar devolução",
            f"Registrar a devolução de {_moeda(total)} com ressarcimento em {forma}?"
            "\n\nOs itens voltam ao estoque. A devolução não pode ser cancelada.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return

        try:
            self.devolucao_id = Devolucao.registrar(
                self.venda.id, quantidades, forma, self.observacao.text()
            )
        except ErroERP as erro:
            QMessageBox.warning(self, "Devolução não registrada", str(erro))
            return
        self.accept()
