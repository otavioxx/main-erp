"""Janela para ajustar o estoque de um produto: entrada, saída ou contagem."""

from PyQt6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.exceptions import DadoInvalido, ErroERP
from mainerp.data.models.movimentacao_estoque import (
    AJUSTE_CONTAGEM,
    AJUSTE_ENTRADA,
    AJUSTE_SAIDA,
    TIPOS,
    MovimentacaoEstoque,
    calcular_ajuste,
)
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.helpers import (
    SelectAllLineEdit,
    SelectAllSpinBox,
    aplicar_maiuscula_widget,
)
from mainerp.ui.formulario import (
    NavegacaoEnter,
    ajustar_recuo_campo_numerico,
    configurar_botoes_formulario,
)

AJUSTES = (
    (AJUSTE_ENTRADA, "Entrada", "Quantidade que entra*:"),
    (AJUSTE_SAIDA, "Saída", "Quantidade que sai*:"),
    (AJUSTE_CONTAGEM, "Contagem", "Quantidade contada*:"),
)


class AjusteEstoqueDialog(QDialog):
    """O ajuste é gravado ao confirmar; ``novo_estoque`` guarda o resultado."""

    def __init__(self, produto: Produto, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if produto.id is None:
            raise ValueError("O produto ainda não foi gravado.")
        self._produto_id: int = produto.id
        self._estoque = int(produto.estoque or 0)
        self.novo_estoque: int | None = None
        self.setWindowTitle("Ajustar estoque")
        self.setModal(True)
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(15, 15, 15, 15)
        descricao = " · ".join(
            parte
            for parte in (
                f"{produto.id} - {produto.nome}",
                produto.cor,
                produto.tamanho,
            )
            if parte
        )
        rotulo_produto = QLabel(descricao)
        rotulo_produto.setWordWrap(True)
        layout.addWidget(rotulo_produto)

        grupo = QGroupBox("Tipo de ajuste")
        linha = QHBoxLayout(grupo)
        self._grupo_ajuste = QButtonGroup(self)
        self.opcoes: dict[str, QRadioButton] = {}
        for ajuste, texto, _ in AJUSTES:
            opcao = QRadioButton(texto)
            self._grupo_ajuste.addButton(opcao)
            self.opcoes[ajuste] = opcao
            linha.addWidget(opcao)
        linha.addStretch()
        self.opcoes[AJUSTE_ENTRADA].setChecked(True)
        layout.addWidget(grupo)

        self.rotulo_quantidade = QLabel()
        layout.addWidget(self.rotulo_quantidade)
        self.quantidade_spin = SelectAllSpinBox()
        self.quantidade_spin.setRange(0, 999999)
        ajustar_recuo_campo_numerico(self.quantidade_spin)
        self.quantidade_spin.setMinimumHeight(35)
        layout.addWidget(self.quantidade_spin)

        layout.addWidget(QLabel("Motivo*:"))
        self.motivo_edit = SelectAllLineEdit()
        self.motivo_edit.setMaxLength(100)
        self.motivo_edit.setMinimumHeight(35)
        aplicar_maiuscula_widget(self.motivo_edit)
        layout.addWidget(self.motivo_edit)

        self.resultado_label = QLabel()
        layout.addWidget(self.resultado_label)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.btn_ajustar = configurar_botoes_formulario(botoes, "Ajustar")
        botoes.accepted.connect(self._ajustar)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

        for opcao in self.opcoes.values():
            opcao.toggled.connect(self._atualizar)
        self.quantidade_spin.valueChanged.connect(self._atualizar)
        self.navegacao = NavegacaoEnter(
            self,
            [*self.opcoes.values(), self.quantidade_spin, self.motivo_edit],
            self.btn_ajustar,
        )
        self._atualizar()
        self.quantidade_spin.setFocus()

    def ajuste(self) -> str:
        """Tipo de ajuste marcado."""
        return next(a for a, opcao in self.opcoes.items() if opcao.isChecked())

    def _atualizar(self, *_args: object) -> None:
        """Rótulo da quantidade e resultado do ajuste, antes de confirmar."""
        # Ao trocar a opção, o sinal da desmarcada chega antes da nova marcação.
        if self._grupo_ajuste.checkedButton() is None:
            return
        ajuste = self.ajuste()
        self.rotulo_quantidade.setText(
            next(rotulo for nome, _, rotulo in AJUSTES if nome == ajuste)
        )
        tipo, diferenca = calcular_ajuste(
            ajuste, self._estoque, self.quantidade_spin.value()
        )
        texto = f"Estoque: {self._estoque} → {self._estoque + diferenca}"
        if diferenca:
            texto += f"   ({tipo}, {TIPOS[tipo].lower()}: {diferenca:+d})"
        self.resultado_label.setText(texto)

    def _ajustar(self) -> None:
        try:
            self.novo_estoque = MovimentacaoEstoque.ajustar(
                self._produto_id,
                self.ajuste(),
                self.quantidade_spin.value(),
                self.motivo_edit.text(),
            )
        except DadoInvalido as erro:
            QMessageBox.warning(self, self.windowTitle(), str(erro))
            campo = self.motivo_edit if erro.campo == "motivo" else self.quantidade_spin
            campo.setFocus()
            return
        except ErroERP as erro:
            QMessageBox.critical(self, self.windowTitle(), str(erro))
            return
        self.accept()
