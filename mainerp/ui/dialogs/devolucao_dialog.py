"""Diálogo para registrar a devolução de itens de uma venda."""

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut, QTextCursor
from PyQt6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
)

from mainerp.core.config import obter_config
from mainerp.core.exceptions import ErroERP
from mainerp.data.models.devolucao import (
    Devolucao,
    ItemDevolvivel,
    SimulacaoDevolucao,
)
from mainerp.data.money import de_centavos
from mainerp.domain.utils.devolucao_utils import dias_desde_venda
from mainerp.domain.utils.helpers import (
    aplicar_maiuscula_widget,
    formatar_data,
    formatar_moeda,
)
from mainerp.ui.dialogs.quantidade_dialog import (
    nome_com_variacao,
    solicitar_quantidade,
)
from mainerp.ui.formulario import configurar_botoes_formulario
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.styles import definir_estado_visual
from mainerp.ui.tabela import (
    LARGURA_COLUNA_CODIGO,
    LARGURA_COLUNA_COR,
    configurar_interacao_listagem,
    fixar_altura_linhas,
)

LINHAS_OBSERVACAO = 2
LIMITE_OBSERVACAO = 200

# (título, largura; 0 = ocupa o espaço restante)
COLUNAS = (
    ("Código", LARGURA_COLUNA_CODIGO),
    ("Descrição", 0),
    ("Cor", LARGURA_COLUNA_COR),
    ("Tamanho", 70),
    ("Vendida", 70),
    ("Disponível", 80),
    ("Devolver", 70),
    ("Valor", 100),
)
(
    COLUNA_CODIGO,
    COLUNA_PRODUTO,
    COLUNA_COR,
    COLUNA_TAMANHO,
    COLUNA_VENDIDA,
    COLUNA_DISPONIVEL,
    COLUNA_DEVOLVER,
    COLUNA_VALOR,
) = range(len(COLUNAS))


def _moeda(centavos: int) -> str:
    return formatar_moeda(float(de_centavos(centavos)))


def _celula(texto: str, alinhamento: Qt.AlignmentFlag) -> QTableWidgetItem:
    celula = QTableWidgetItem(texto)
    celula.setTextAlignment(alinhamento | Qt.AlignmentFlag.AlignVCenter)
    return celula


class DevolucaoDialog(TableScrollNavigationMixin, QDialog):
    """Seleciona itens e quantidades, mostra os valores e registra a devolução."""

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
        self.quantidades: list[int] = [0] * len(self.itens)
        self._init_ui()
        self._atualizar_total()

    # ------------------------------------------------------------------
    # Interface
    # ------------------------------------------------------------------

    def _init_ui(self):
        self.setWindowTitle(f"Devolução da venda #{self.venda.id}")
        self.setMinimumSize(720, 480)
        self.resize(820, 560)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        info = QGroupBox("Venda")
        info_layout = QHBoxLayout(info)
        info_layout.setContentsMargins(8, 12, 8, 12)
        info_layout.setSpacing(24)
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
        itens_layout = QVBoxLayout(itens)
        itens_layout.setContentsMargins(8, 12, 8, 12)
        itens_layout.addLayout(self._criar_acoes_itens())
        self._criar_tabela()
        itens_layout.addWidget(self.tabela)
        self.total_label = QLabel()
        self.total_label.setProperty("class", "subtitle")
        self.total_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        itens_layout.addWidget(self.total_label)
        self.resumo_label = QLabel()
        self.resumo_label.setProperty("class", "muted")
        self.resumo_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        itens_layout.addWidget(self.resumo_label)
        layout.addWidget(itens, 1)

        ressarcimento = QGroupBox("Ressarcimento")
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
        self.observacao = self._criar_campo_observacao()
        ressarcimento_layout.addWidget(self.observacao)
        layout.addWidget(ressarcimento)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(botoes)
        confirmar = botoes.button(QDialogButtonBox.StandardButton.Ok)
        if confirmar is not None:
            confirmar.setText("Registrar devolução")
        cancelar = botoes.button(QDialogButtonBox.StandardButton.Cancel)
        if cancelar is not None:
            cancelar.setText("Cancelar")
        botoes.accepted.connect(self._confirmar)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

    def _criar_campo_observacao(self) -> QTextEdit:
        """Campo de duas linhas: o texto quebra sozinho, sem aceitar Enter."""
        campo = QTextEdit()
        campo.setAcceptRichText(False)
        campo.setTabChangesFocus(True)
        campo.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        # Maiúsculas e quebras de linha viram espaço, como nas outras observações.
        aplicar_maiuscula_widget(campo)
        campo.textChanged.connect(lambda: self._limitar_observacao(campo))
        campo.ensurePolished()
        documento = campo.document()
        margem_texto = round(documento.documentMargin()) if documento else 0
        margens = campo.contentsMargins()
        campo.setFixedHeight(
            LINHAS_OBSERVACAO * campo.fontMetrics().lineSpacing()
            + 2 * margem_texto
            + margens.top()
            + margens.bottom()
        )
        return campo

    @staticmethod
    def _limitar_observacao(campo: QTextEdit) -> None:
        texto = campo.toPlainText()
        if len(texto) <= LIMITE_OBSERVACAO:
            return
        campo.blockSignals(True)
        campo.setPlainText(texto[:LIMITE_OBSERVACAO])
        campo.moveCursor(QTextCursor.MoveOperation.End)
        campo.blockSignals(False)

    def _criar_acoes_itens(self) -> QHBoxLayout:
        acoes = QHBoxLayout()
        acoes.setSpacing(8)
        ajuda = QLabel("Enter ou duplo clique na linha para informar a quantidade.")
        ajuda.setProperty("class", "muted")
        acoes.addWidget(ajuda)
        acoes.addStretch()
        self.btn_quantidade = QPushButton("Alterar quantidade")
        self.btn_quantidade.setProperty("class", "secondary")
        self.btn_quantidade.clicked.connect(self._alterar_quantidade)
        self.btn_devolver_tudo = QPushButton("Devolver tudo")
        self.btn_devolver_tudo.setProperty("class", "secondary")
        self.btn_devolver_tudo.clicked.connect(self._devolver_tudo)
        self.btn_limpar = QPushButton("Limpar")
        self.btn_limpar.setProperty("class", "secondary")
        self.btn_limpar.clicked.connect(self._limpar)
        for botao in (self.btn_quantidade, self.btn_devolver_tudo, self.btn_limpar):
            botao.setAutoDefault(False)
            acoes.addWidget(botao)
        return acoes

    def _criar_tabela(self):
        self.tabela = QTableWidget(len(self.itens), len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels([titulo for titulo, _ in COLUNAS])
        cabecalho = self.tabela.horizontalHeader()
        assert cabecalho is not None
        for coluna, (_titulo, largura) in enumerate(COLUNAS):
            if largura:
                cabecalho.setSectionResizeMode(coluna, QHeaderView.ResizeMode.Fixed)
                self.tabela.setColumnWidth(coluna, largura)
            else:
                cabecalho.setSectionResizeMode(coluna, QHeaderView.ResizeMode.Stretch)
        fixar_altura_linhas(self.tabela)
        configurar_interacao_listagem(self.tabela, ordenar=False)

        centro = Qt.AlignmentFlag.AlignCenter
        direita = Qt.AlignmentFlag.AlignRight
        esquerda = Qt.AlignmentFlag.AlignLeft
        for linha, item in enumerate(self.itens):
            for coluna, texto, alinhamento in (
                (COLUNA_CODIGO, str(item.produto_id), centro),
                (COLUNA_PRODUTO, item.nome_produto, esquerda),
                (COLUNA_COR, item.cor, esquerda),
                (COLUNA_TAMANHO, item.tamanho, centro),
                (COLUNA_VENDIDA, str(item.quantidade_vendida), centro),
                (COLUNA_DISPONIVEL, str(item.quantidade_disponivel), centro),
                (COLUNA_DEVOLVER, "0", centro),
                (COLUNA_VALOR, _moeda(0), direita),
            ):
                self.tabela.setItem(linha, coluna, _celula(texto, alinhamento))

        self.tabela.cellDoubleClicked.connect(
            lambda linha, _coluna: self._alterar_quantidade(linha)
        )
        for tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            atalho = QShortcut(QKeySequence(tecla), self.tabela)
            atalho.setContext(Qt.ShortcutContext.WidgetShortcut)
            atalho.activated.connect(self._alterar_quantidade)
        self.setup_scroll_navigation(
            tabela=self.tabela, scroll_sensibilidade=1, auto_select_first=True
        )
        if self.itens:
            self.tabela.selectRow(0)

    # ------------------------------------------------------------------
    # Quantidades
    # ------------------------------------------------------------------

    def definir_quantidade(self, linha: int, quantidade: int) -> None:
        item = self.itens[linha]
        quantidade = max(0, min(quantidade, item.quantidade_disponivel))
        self.quantidades[linha] = quantidade
        celula = self.tabela.item(linha, COLUNA_DEVOLVER)
        if celula is not None:
            celula.setText(str(quantidade))
            fonte = celula.font()
            fonte.setBold(quantidade > 0)
            celula.setFont(fonte)
        self._atualizar_total()

    def _alterar_quantidade(self, linha: int | None = None):
        if linha is None or isinstance(linha, bool):
            linha = self.tabela.currentRow()
        if not 0 <= linha < len(self.itens):
            QMessageBox.warning(self, "Aviso", "Selecione um item da venda.")
            return
        item = self.itens[linha]
        quantidade = solicitar_quantidade(
            self,
            nome_com_variacao(item.nome_produto, item.cor, item.tamanho),
            item.quantidade_disponivel,
            minimo=0,
            valor=self.quantidades[linha] or item.quantidade_disponivel,
        )
        if quantidade is not None:
            self.definir_quantidade(linha, quantidade)

    def _devolver_tudo(self):
        for linha, item in enumerate(self.itens):
            self.definir_quantidade(linha, item.quantidade_disponivel)

    def _limpar(self):
        for linha in range(len(self.itens)):
            self.definir_quantidade(linha, 0)

    def quantidades_selecionadas(self) -> dict[int, int]:
        return {
            item.item_venda_id: quantidade
            for item, quantidade in zip(self.itens, self.quantidades, strict=True)
            if quantidade > 0
        }

    def forma_ressarcimento(self) -> str:
        botao = self.formas.checkedButton()
        return botao.text() if botao is not None else ""

    def _atualizar_total(self) -> SimulacaoDevolucao | None:
        """Recalcula valores, abatimento e ressarcimento pela regra do modelo."""
        quantidades = self.quantidades_selecionadas()
        simulacao = None
        aviso = ""
        if quantidades:
            try:
                simulacao = Devolucao.simular(self.venda.id, quantidades)
            except ErroERP as erro:
                aviso = str(erro)
        valores = (
            {item.item_venda_id: item.valor_centavos for item in simulacao.itens}
            if simulacao
            else {}
        )
        for linha, item in enumerate(self.itens):
            celula = self.tabela.item(linha, COLUNA_VALOR)
            if celula is not None:
                celula.setText(_moeda(valores.get(item.item_venda_id, 0)))
        total = simulacao.valor_total_centavos if simulacao else 0
        abatido = simulacao.valor_abatido_centavos if simulacao else 0
        ressarcir = simulacao.valor_ressarcir_centavos if simulacao else 0
        vale = simulacao.valor_vale_obrigatorio_centavos if simulacao else 0
        livre = ressarcir - vale
        self.total_label.setText(f"Total a devolver: {_moeda(total)}")
        resumo = (
            f"Abatido das parcelas: {_moeda(abatido)} · "
            f"A ressarcir: {_moeda(ressarcir)}"
        )
        if vale:
            resumo += f" ({_moeda(vale)} em vale-troca, pago com vale)"
        self.resumo_label.setText(aviso or resumo)
        definir_estado_visual(self.resumo_label, "erro" if aviso else None)
        for botao in self.formas.buttons():
            botao.setEnabled(livre > 0)
        if ressarcir > 0 and livre == 0:
            for botao in self.formas.buttons():
                if botao.text() == Devolucao.FORMA_VALE:
                    botao.setChecked(True)
        return simulacao

    # ------------------------------------------------------------------
    # Confirmação
    # ------------------------------------------------------------------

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

        simulacao = self._atualizar_total()
        if simulacao is None:
            QMessageBox.warning(self, "Aviso", self.resumo_label.text())
            return
        forma = self.forma_ressarcimento()
        vale = simulacao.valor_vale_obrigatorio_centavos
        livre = simulacao.valor_livre_centavos
        linhas = [f"Valor devolvido: {_moeda(simulacao.valor_total_centavos)}"]
        if simulacao.valor_abatido_centavos:
            linhas.append(
                "Abatido das parcelas em aberto: "
                f"{_moeda(simulacao.valor_abatido_centavos)}"
            )
        if vale and livre and forma != Devolucao.FORMA_VALE:
            linhas.append(
                f"A ressarcir: {_moeda(vale)} em {Devolucao.FORMA_VALE} "
                f"(parte paga com vale) e {_moeda(livre)} em {forma}"
            )
        elif simulacao.valor_ressarcir_centavos:
            linhas.append(
                f"A ressarcir: {_moeda(simulacao.valor_ressarcir_centavos)} em "
                f"{Devolucao.FORMA_VALE if not livre else forma}"
            )
        if simulacao.valor_ressarcir_centavos:
            if vale or forma == Devolucao.FORMA_VALE:
                linhas.append(
                    "O vale é de uso exclusivo do cliente, sem validade, "
                    "e não é convertido em dinheiro."
                )
        else:
            linhas.append("Sem valor a ressarcir.")
        resposta = QMessageBox.question(
            self,
            "Confirmar devolução",
            "Registrar a devolução?\n\n"
            + "\n".join(linhas)
            + "\n\nOs itens voltam ao estoque. A devolução não pode ser cancelada.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return

        try:
            self.devolucao_id = Devolucao.registrar(
                self.venda.id, quantidades, forma, self.observacao.toPlainText().strip()
            )
        except ErroERP as erro:
            QMessageBox.warning(self, "Devolução não registrada", str(erro))
            return
        self.accept()
