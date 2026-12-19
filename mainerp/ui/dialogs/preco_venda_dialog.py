"""Escolha entre o preço normal e o promocional ao incluir um produto."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mainerp.data.models.produto import Produto
from mainerp.domain.utils.helpers import formatar_moeda
from mainerp.ui.dialogs.quantidade_dialog import nome_com_variacao
from mainerp.ui.formulario import configurar_botoes_formulario
from mainerp.ui.tabela import configurar_interacao_listagem, fixar_altura_linhas


class PrecoVendaDialog(QDialog):
    """Tabela com os dois preços; o normal vem selecionado."""

    def __init__(
        self,
        nome: str,
        preco_normal: float,
        preco_promocional: float,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._precos = (preco_normal, preco_promocional)
        self.setWindowTitle("Escolher preço")
        self.setFixedWidth(360)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        rotulo = QLabel(nome)
        rotulo.setWordWrap(True)
        layout.addWidget(rotulo)

        self.tabela = QTableWidget(0, 2)
        self.tabela.setHorizontalHeaderLabels(["Preço", "Valor"])
        configurar_interacao_listagem(self.tabela, ordenar=False)
        self.tabela.setTabKeyNavigation(False)
        fixar_altura_linhas(self.tabela, 28)
        self.tabela.setRowCount(2)
        for linha, descricao in enumerate(("Normal", "Promocional")):
            self.tabela.setItem(linha, 0, QTableWidgetItem(descricao))
            valor = QTableWidgetItem(formatar_moeda(self._precos[linha]))
            valor.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela.setItem(linha, 1, valor)
        cabecalho = self.tabela.horizontalHeader()
        if cabecalho is not None:
            cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.setFixedHeight(100)
        self.tabela.setCurrentCell(0, 0)
        self.tabela.doubleClicked.connect(self.accept)
        layout.addWidget(self.tabela)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(botoes, "Selecionar").setDefault(True)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)
        self.tabela.setFocus()

    def preco(self) -> float:
        return self._precos[max(0, self.tabela.currentRow())]


def escolher_preco_venda(
    produto: Produto, parent: QWidget | None = None
) -> float | None:
    """Preço do cadastro; com promoção no dia, pergunta qual dos dois usar.

    Retorna ``None`` se o usuário cancelar.
    """
    promocional = produto.preco_promocional
    if promocional is None or not produto.promocao_vigente():
        return produto.preco_venda
    dialogo = PrecoVendaDialog(
        nome_com_variacao(produto.nome, produto.cor, produto.tamanho),
        produto.preco_venda,
        promocional,
        parent,
    )
    if dialogo.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialogo.preco()
