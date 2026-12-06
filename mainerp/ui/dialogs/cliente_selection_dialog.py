# dialogs/cliente_selection_dialog.py - VERSÃO MELHORADA COM DIMENSIONAMENTO INTELIGENTE
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent, QKeySequence
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from mainerp.data.models.cliente import Cliente
from mainerp.domain.utils.contatos import formatar_telefone
from mainerp.domain.utils.documentos import formatar_documento
from mainerp.domain.utils.helpers import aplicar_maiuscula_formulario
from mainerp.ui.formulario import configurar_botoes_formulario
from mainerp.ui.listagem_modelo import (
    EstadoFiltros,
    acompanhar_selecao,
    adicionar_busca_especifica,
    atualizar_limpar_filtros,
    criar_barra_filtros,
    filtrar_por_codigo,
    filtrar_por_digitos,
    filtrar_por_nome,
    ligar_setas_a_tabela,
)

# IMPORTAR O MIXIN DE DIMENSIONAMENTO
from mainerp.ui.mixins.dialog_size_mixin import DialogSizeMixin
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.tabela import fixar_altura_linhas
from mainerp.ui.table_items import chave_alfabetica
from mainerp.ui.views.cliente_view import ClienteDialog


# ADICIONAR MIXIN COMO PRIMEIRA CLASSE BASE
class ClienteSelectionDialog(DialogSizeMixin, TableScrollNavigationMixin, QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.cliente_selecionado = None
        self.clientes: list[Cliente] = []
        self._busca_especifica_ativa = False
        self.init_ui()
        aplicar_maiuscula_formulario(self)
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "Código",
            "F3",
            "Buscar cliente por código",
            "Digite o código do cliente...",
            self._buscar_por_codigo,
        )
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "CPF/CNPJ",
            "F4",
            "Buscar por CPF/CNPJ",
            "Digite o CPF ou CNPJ (com ou sem pontuação)...",
            self._buscar_por_documento,
        )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [self.busca_edit],
            lambda: self._busca_especifica_ativa,
        )
        acompanhar_selecao(self.tabela, lambda: None)
        self.carregar_clientes()

        # CONFIGURAR TAMANHO INTELIGENTE
        self.setup_dialog_size_medium()  # type: ignore[reportAttributeAccessIssue]

    def init_ui(self):
        self.setWindowTitle("Selecionar Cliente")

        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        header_frame = QFrame()
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        titulo = QLabel("Selecionar Cliente")
        titulo.setProperty("class", "title")
        header_layout.addWidget(titulo)
        header_layout.addStretch()

        ajuda_label = QLabel("Ctrl+N ou F1 - Novo cliente")
        ajuda_label.setProperty("estiloVisual", "ajuda")
        header_layout.addWidget(ajuda_label)

        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)

        # Filtros: os mesmos da tela Clientes, exceto "Mostrar inativos"
        self.busca_edit = QLineEdit()
        self.busca_edit.textChanged.connect(self.filtrar_clientes)
        self.btn_limpar = QPushButton("Limpar filtros")
        self.btn_limpar.clicked.connect(self._limpar_filtros)
        barra_filtros, _ = criar_barra_filtros(self.busca_edit, self.btn_limpar)
        layout.addWidget(barra_filtros)

        # Configurar tabela
        self.tabela = QTableWidget()
        # Tab passa ao próximo controle (as setas movem a seleção)
        self.tabela.setTabKeyNavigation(False)
        self.tabela.setColumnCount(4)
        self.tabela.setHorizontalHeaderLabels(
            ["Código", "Nome", "CPF/CNPJ", "Telefone"]
        )

        header = self.tabela.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)

        self.tabela.setColumnWidth(0, 50)
        self.tabela.setColumnWidth(2, 130)
        self.tabela.setColumnWidth(3, 110)

        # ========== CONFIGURAÇÃO DE ALTURA ==========
        # Configurar VERTICAL HEADER para altura fixa
        fixar_altura_linhas(self.tabela, 22)
        # ========== FIM DA CONFIGURAÇÃO ==========

        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setAlternatingRowColors(True)

        self.tabela.doubleClicked.connect(self.selecionar_cliente)

        layout.addWidget(self.tabela)

        # ATIVAR O SCROLL NAVIGATION MIXIN
        self.setup_scroll_navigation(
            tabela=self.tabela, scroll_sensibilidade=1, auto_select_first=True
        )
        ligar_setas_a_tabela(self.busca_edit, self.tabela)

        buttons_frame = QFrame()
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(0, 0, 0, 0)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(buttons, "Selecionar")
        buttons.accepted.connect(self.accept_selection)
        buttons.rejected.connect(self.reject)

        buttons_layout.addStretch()
        buttons_layout.addWidget(buttons)

        buttons_frame.setLayout(buttons_layout)
        layout.addWidget(buttons_frame)

        self.setLayout(layout)

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        """Captura o evento de tecla pressionada"""
        if event is not None and (
            event.key() == Qt.Key.Key_F1 or event.matches(QKeySequence.StandardKey.New)
        ):
            self.cadastrar_novo_cliente()
        else:
            super().keyPressEvent(event)

    def cadastrar_novo_cliente(self):
        """Abre a dialog de cadastro de novo cliente"""
        dialog = ClienteDialog()
        if dialog.exec():
            try:
                cliente = dialog.get_data()
                cliente.salvar()
                QMessageBox.information(
                    self, "Sucesso", "Cliente cadastrado com sucesso!"
                )
                self.carregar_clientes()
                self.selecionar_novo_cliente(cliente.id)
            except ValueError as e:
                QMessageBox.warning(self, "Erro", str(e))
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Erro ao cadastrar cliente: {e!s}")

    def selecionar_novo_cliente(self, cliente_id):
        """Seleciona o cliente recém-cadastrado na tabela"""
        for row in range(self.tabela.rowCount()):
            item = self.tabela.item(row, 0)
            if item is not None and int(item.text()) == cliente_id:
                self.tabela.selectRow(row)
                self.tabela.setFocus()
                break

    def carregar_clientes(self):
        self.clientes = sorted(
            Cliente.buscar_todos(apenas_ativos=True),
            key=lambda cliente: chave_alfabetica(cliente.nome),
        )
        self.filtrar_clientes()

    def filtrar_clientes(self):
        """Mostra os clientes cujo nome contém o texto da busca."""
        self._busca_especifica_ativa = False
        atualizar_limpar_filtros(self)
        self._exibir_clientes(filtrar_por_nome(self.clientes, self.busca_edit.text()))

    def _limpar_filtros(self):
        self.busca_edit.clear()
        self.filtrar_clientes()

    def _buscar_por_codigo(self, valor: str) -> None:
        """Mostra o cliente com o código informado (F3)."""
        encontrados = filtrar_por_codigo(self.clientes, valor)
        if encontrados is None:
            QMessageBox.warning(
                self, "Aviso", "Código inválido. Digite apenas números."
            )
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum cliente encontrado com o código {valor}."
        )

    def _buscar_por_documento(self, valor: str) -> None:
        """Mostra os clientes cujo CPF/CNPJ contém os dígitos informados (F4)."""
        encontrados = filtrar_por_digitos(self.clientes, valor, "cpf_cnpj")
        if encontrados is None:
            QMessageBox.warning(self, "Aviso", "Digite os números do CPF/CNPJ.")
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum cliente encontrado com o CPF/CNPJ {valor}."
        )

    def _exibir_busca_especifica(self, encontrados: list[Cliente], aviso: str) -> None:
        if not encontrados:
            QMessageBox.warning(self, "Aviso", aviso)
            return
        self.busca_edit.clear()
        self._exibir_clientes(encontrados)
        self._busca_especifica_ativa = True
        self.estado_filtros.atualizar()
        self.tabela.setFocus()

    def _exibir_clientes(self, clientes_filtrados: list[Cliente]) -> None:
        self.tabela.setRowCount(len(clientes_filtrados))

        for row, cliente in enumerate(clientes_filtrados):
            id_item = QTableWidgetItem(str(cliente.id))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela.setItem(row, 0, id_item)

            nome_item = QTableWidgetItem(cliente.nome or "")
            self.tabela.setItem(row, 1, nome_item)

            cpf_item = QTableWidgetItem(formatar_documento(cliente.cpf_cnpj))
            self.tabela.setItem(row, 2, cpf_item)

            telefone_item = QTableWidgetItem(formatar_telefone(cliente.telefone))
            self.tabela.setItem(row, 3, telefone_item)

    def selecionar_cliente(self, index):
        row = index.row()
        if row >= 0 and row < self.tabela.rowCount():
            item = self.tabela.item(row, 0)
            if item is not None:
                cliente_id = int(item.text())
                self.cliente_selecionado = next(
                    (c for c in self.clientes if c.id == cliente_id), None
                )
                self.accept()

    def accept_selection(self):
        row = self.tabela.currentRow()
        if row != -1 and row < self.tabela.rowCount():
            item = self.tabela.item(row, 0)
            if item is not None:
                cliente_id = int(item.text())
                self.cliente_selecionado = next(
                    (c for c in self.clientes if c.id == cliente_id), None
                )
        self.accept()

    def get_cliente_selecionado(self):
        return self.cliente_selecionado
