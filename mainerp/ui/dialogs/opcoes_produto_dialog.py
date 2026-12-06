"""Janela para incluir, renomear e excluir itens das listas dos produtos."""

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.exceptions import DadoInvalido
from mainerp.data.models.opcao_produto import OpcaoProduto
from mainerp.domain.utils.helpers import aplicar_maiuscula_widget
from mainerp.ui.icones import icone
from mainerp.ui.listagem_modelo import linha_selecionada
from mainerp.ui.styles import cores_ativas
from mainerp.ui.tabela import configurar_interacao_listagem, fixar_altura_linhas


def _botao(texto: str, nome_icone: str, classe: str) -> QPushButton:
    botao = QPushButton(texto)
    botao.setProperty("class", classe)
    cores = cores_ativas()
    cor = {
        "primary": cores.button_semantic_text,
        "danger": cores.danger_text,
    }.get(classe, cores.text_primary)
    botao.setIcon(icone(nome_icone, cor))
    # A troca de tema com a janela aberta recolore o ícone como nas listagens.
    botao.setProperty("icone_listagem", nome_icone)
    botao.setIconSize(QSize(16, 16))
    return botao


class OpcoesProdutoDialog(QDialog):
    """Lista de cores (tamanhos, grupos...) com Renomear e Excluir no topo e Nova cor embaixo.

    ``adicionada`` guarda o último nome incluído, para o cadastro de produto
    já selecioná-lo ao fechar a janela. ``renomeadas`` guarda as trocas de nome
    (antigo, novo), na ordem, para o cadastro aberto não regravar o nome antigo.
    """

    def __init__(self, modelo: type[OpcaoProduto], parent: QWidget | None = None):
        super().__init__(parent)
        self._modelo = modelo
        self.adicionada: str | None = None
        self.renomeadas: list[tuple[str, str]] = []
        nome = modelo.NOME
        self.setWindowTitle(modelo.PLURAL.capitalize())
        self.setModal(True)
        self.setFixedWidth(320)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        topo = QHBoxLayout()
        self.btn_renomear = _botao("Renomear", "pencil", "secondary")
        self.btn_renomear.setToolTip(
            f"Renomear {modelo.ARTIGO} {nome} na lista e nos produtos"
        )
        self.btn_renomear.setAutoDefault(False)
        self.btn_renomear.clicked.connect(self._renomear)
        topo.addWidget(self.btn_renomear)
        self.btn_excluir = _botao("Excluir", "trash-2", "danger")
        self.btn_excluir.setToolTip(
            f"Excluir {modelo.ARTIGO} {nome} selecionad{modelo.ARTIGO}"
        )
        self.btn_excluir.clicked.connect(self._excluir)
        topo.addWidget(self.btn_excluir)
        topo.addStretch()
        layout.addLayout(topo)

        # Tabela de uma coluna, com a aparência das listagens do sistema.
        self.tabela = QTableWidget(0, 1)
        self.tabela.setHorizontalHeaderLabels([nome.capitalize()])
        configurar_interacao_listagem(self.tabela, ordenar=False)
        fixar_altura_linhas(self.tabela)
        cabecalho = self.tabela.horizontalHeader()
        if cabecalho is not None:
            cabecalho.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabela.setMinimumHeight(260)
        self.tabela.itemSelectionChanged.connect(self._atualizar_botoes)
        layout.addWidget(self.tabela)

        rodape = QHBoxLayout()
        self.btn_novo = _botao(f"Nov{modelo.ARTIGO} {nome}", "plus", "primary")
        self.btn_novo.clicked.connect(self._novo)
        self.btn_novo.setAutoDefault(False)
        btn_fechar = QPushButton("Fechar")
        btn_fechar.setProperty("class", "secondary")
        btn_fechar.setAutoDefault(False)
        btn_fechar.clicked.connect(self.accept)
        rodape.addWidget(self.btn_novo)
        rodape.addStretch()
        rodape.addWidget(btn_fechar)
        layout.addLayout(rodape)

        self._carregar()

    def _carregar(self, selecionar: str | None = None) -> None:
        nomes = self._modelo.listar()
        self.tabela.clearSelection()
        self.tabela.setRowCount(len(nomes))
        for linha, nome in enumerate(nomes):
            self.tabela.setItem(linha, 0, QTableWidgetItem(nome))
        if selecionar in nomes:
            self.tabela.selectRow(nomes.index(selecionar))
        self._atualizar_botoes()

    def selecionado(self) -> str | None:
        """Nome da linha selecionada, ou ``None``."""
        linha = linha_selecionada(self.tabela)
        item = self.tabela.item(linha, 0) if linha is not None else None
        return item.text() if item is not None else None

    def _atualizar_botoes(self) -> None:
        for botao in (self.btn_renomear, self.btn_excluir):
            botao.setEnabled(self.selecionado() is not None)

    def _pedir_nome(self, atual: str | None = None) -> str | None:
        """Pergunta o nome em uma caixa de texto; ``None`` se cancelar.

        ``atual`` é o nome a renomear; sem ele, a caixa pede um item novo.
        """
        artigo, nome = self._modelo.ARTIGO, self._modelo.NOME
        caixa = QInputDialog(self)
        caixa.setInputMode(QInputDialog.InputMode.TextInput)
        if atual is None:
            caixa.setWindowTitle(self.btn_novo.text())
            caixa.setLabelText(f"Nome d{artigo} {self.btn_novo.text().lower()}:")
            caixa.setOkButtonText("Adicionar")
        else:
            caixa.setWindowTitle(f"Renomear {nome}")
            caixa.setLabelText(
                f"Novo nome d{artigo} {nome} {atual}\n"
                "(os produtos que usam este nome também mudam):"
            )
            caixa.setTextValue(atual)
            caixa.setOkButtonText("Renomear")
        caixa.setCancelButtonText("Cancelar")
        campo = caixa.findChild(QLineEdit)
        if campo is not None:
            aplicar_maiuscula_widget(campo)
        if caixa.exec() != QDialog.DialogCode.Accepted:
            return None
        # A conversão para maiúsculas bloqueia os sinais do campo, e o
        # textValue() da caixa ficaria com o texto anterior a ela.
        return campo.text() if campo is not None else caixa.textValue()

    def _novo(self) -> None:
        nome = self._pedir_nome()
        if nome is None:
            return
        try:
            gravado = self._modelo.adicionar(nome)
        except DadoInvalido as erro:
            QMessageBox.warning(self, self.btn_novo.text(), str(erro))
            return
        self.adicionada = gravado
        self._carregar(gravado)

    def _renomear(self) -> None:
        atual = self.selecionado()
        if atual is None:
            return
        nome = self._pedir_nome(atual)
        if nome is None:
            return
        try:
            gravado = self._modelo.renomear(atual, nome)
        except DadoInvalido as erro:
            QMessageBox.warning(self, f"Renomear {self._modelo.NOME}", str(erro))
            return
        if gravado != atual:
            self.renomeadas.append((atual, gravado))
            if self.adicionada == atual:
                self.adicionada = gravado
        self._carregar(gravado)

    def _excluir(self) -> None:
        nome = self.selecionado()
        if nome is None:
            return
        titulo = f"Excluir {self._modelo.NOME}"
        resposta = QMessageBox.question(
            self,
            titulo,
            f"Excluir {self._modelo.ARTIGO} {self._modelo.NOME} {nome} da lista?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return
        try:
            self._modelo.excluir_nome(nome)
        except DadoInvalido as erro:
            QMessageBox.warning(self, titulo, str(erro))
            return
        if self.adicionada == nome:
            self.adicionada = None
        self._carregar()
