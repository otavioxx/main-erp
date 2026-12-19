"""Aba Inventário da tela Estoque: lista dos inventários e suas ações."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.exceptions import DadoInvalido, ErroERP
from mainerp.data.models.inventario import (
    ABERTO,
    SITUACOES,
    Inventario,
    InventarioResumo,
)
from mainerp.domain.utils.helpers import data_hora_br
from mainerp.reports.print_estoque import PrintEstoque
from mainerp.ui.dialogs.inventario_dialog import InventarioDialog, NovoInventarioDialog
from mainerp.ui.dialogs.visualizador_pdf import mostrar_pdf
from mainerp.ui.listagem_modelo import (
    NOME_BARRA_ACOES,
    Acao,
    acompanhar_selecao,
    configurar_modelo,
    criar_barra,
    habilitar,
    registro_selecionado,
)
from mainerp.ui.tabela import configurar_interacao_listagem, fixar_altura_linhas

COLUNAS = (
    ("Nº", 60),
    ("Abertura", 120),
    ("Produtos do inventário", 0),
    ("Situação", 100),
    ("Encerramento", 120),
    ("Contados", 110),
    ("Sobras", 70),
    ("Faltas", 70),
)


class InventarioView(QWidget):
    """Um inventário aberto por vez; os encerrados ficam para consulta."""

    def __init__(self) -> None:
        super().__init__()
        self.dados: list[InventarioResumo] = []
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela,
            None,
            acoes=[
                Acao(self.btn_novo, "plus", "Ctrl+N"),
                Acao(self.btn_abrir, "folder-open", "Ctrl+E", "Abrir inventário"),
            ],
            destrutivas=[
                Acao(
                    self.btn_cancelar,
                    "circle-x",
                    "Delete",
                    "Cancelar inventário sem mudar o estoque",
                )
            ],
            saidas=[
                Acao(
                    self.btn_folha,
                    "printer",
                    "Ctrl+P",
                    "Folha para anotar a contagem, sem o estoque do sistema",
                ),
                Acao(
                    self.btn_diferencas,
                    "file-text",
                    dica="Relatório das sobras e faltas do inventário",
                ),
            ],
            acao_padrao=self.btn_abrir,
        )
        acompanhar_selecao(self.tabela, self._atualizar_acoes)
        self.carregar_dados()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(8, 8, 8, 8)
        acoes = criar_barra(NOME_BARRA_ACOES)
        acoes_layout = QHBoxLayout(acoes)
        acoes_layout.setContentsMargins(8, 8, 8, 8)
        acoes_layout.setSpacing(8)
        self.btn_novo = QPushButton("Novo Inventário")
        self.btn_novo.clicked.connect(self._novo)
        self.btn_abrir = QPushButton("Abrir")
        self.btn_abrir.clicked.connect(self._abrir_selecionado)
        self.btn_folha = QPushButton("Folha de contagem")
        self.btn_folha.clicked.connect(self._imprimir_folha)
        self.btn_diferencas = QPushButton("Diferenças")
        self.btn_diferencas.clicked.connect(self._imprimir_diferencas)
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.clicked.connect(self._cancelar)
        layout.addWidget(acoes)

        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels([nome for nome, _ in COLUNAS])
        fixar_altura_linhas(self.tabela)
        configurar_interacao_listagem(self.tabela, ordenar=False)
        self.tabela.setTabKeyNavigation(False)
        cabecalho = self.tabela.horizontalHeader()
        if cabecalho is not None:
            cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            cabecalho.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for coluna, (_, largura) in enumerate(COLUNAS):
            if largura:
                self.tabela.setColumnWidth(coluna, largura)
        layout.addWidget(self.tabela)

    def carregar_dados(self) -> None:
        try:
            self.dados = Inventario.listar()
        except Exception as erro:
            registrar_excecao(__name__, "Erro ao carregar inventários")
            QMessageBox.critical(self, "Erro ao carregar inventários", str(erro))
            return
        self.tabela.setRowCount(len(self.dados))
        for linha, inventario in enumerate(self.dados):
            celulas = (
                str(inventario.id),
                data_hora_br(inventario.aberto_em),
                inventario.escopo,
                SITUACOES.get(inventario.status, inventario.status),
                data_hora_br(inventario.encerrado_em),
                f"{inventario.contados} de {inventario.produtos}",
                str(inventario.sobras),
                str(inventario.faltas),
            )
            for coluna, texto in enumerate(celulas):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                if coluna != 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabela.setItem(linha, coluna, item)
        self._atualizar_acoes()

    def _selecionado(self) -> InventarioResumo | None:
        return registro_selecionado(self.tabela, self.dados)

    def _atualizar_acoes(self) -> None:
        inventario = self._selecionado()
        habilitar(inventario is not None, self.btn_abrir)
        habilitar(
            inventario is not None and inventario.status == ABERTO,
            self.btn_folha,
            self.btn_cancelar,
        )
        habilitar(
            inventario is not None and inventario.contados > 0, self.btn_diferencas
        )

    def _novo(self) -> None:
        aberto = next((i for i in self.dados if i.status == ABERTO), None)
        if aberto is not None:
            resposta = QMessageBox.question(
                self,
                "Novo inventário",
                f"O inventário nº {aberto.id} ainda está aberto, e só um pode ficar "
                "aberto por vez.\n\nDeseja continuar a contagem dele?",
            )
            if resposta == QMessageBox.StandardButton.Yes:
                self._abrir(aberto)
            return
        janela = NovoInventarioDialog(self)
        if not janela.exec():
            return
        try:
            numero = Inventario.abrir(janela.escopo(), janela.produto_ids())
        except (DadoInvalido, ErroERP) as erro:
            QMessageBox.warning(self, "Novo inventário", str(erro))
            return
        self.carregar_dados()
        novo = next((i for i in self.dados if i.id == numero), None)
        if novo is not None:
            self._abrir(novo)

    def _abrir_selecionado(self) -> None:
        inventario = self._selecionado()
        if inventario is not None:
            self._abrir(inventario)

    def _abrir(self, inventario: InventarioResumo) -> None:
        """Abre a contagem; a lista é atualizada ao fechar."""
        InventarioDialog(inventario, self).exec()
        self.carregar_dados()

    def _imprimir_folha(self) -> None:
        inventario = self._selecionado()
        if inventario is not None:
            caminho = PrintEstoque.folha_contagem(inventario)
            mostrar_pdf(self, caminho, "Folha de contagem")

    def _imprimir_diferencas(self) -> None:
        inventario = self._selecionado()
        if inventario is not None:
            caminho = PrintEstoque.diferencas(inventario)
            mostrar_pdf(self, caminho, "Diferenças do inventário")

    def _cancelar(self) -> None:
        inventario = self._selecionado()
        if inventario is None:
            return
        resposta = QMessageBox.question(
            self,
            "Cancelar inventário",
            f"Cancelar o inventário nº {inventario.id}?\n\nO estoque não muda e a "
            "contagem não poderá ser retomada.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return
        try:
            Inventario.cancelar(inventario.id)
        except ErroERP as erro:
            QMessageBox.warning(self, "Cancelar inventário", str(erro))
        self.carregar_dados()
