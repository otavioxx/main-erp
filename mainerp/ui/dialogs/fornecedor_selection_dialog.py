"""
Dialog de Seleção de Fornecedores - Padronizado com sistema de estilos
"""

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

from mainerp.data.models.fornecedor import Fornecedor
from mainerp.domain.utils.contatos import formatar_telefone
from mainerp.domain.utils.documentos import formatar_documento
from mainerp.domain.utils.helpers import aplicar_maiuscula_formulario
from mainerp.ui.dialogs.fornecedor_dialog import FornecedorDialog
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
from mainerp.ui.mixins.dialog_size_mixin import DialogSizeMixin
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.tabela import fixar_altura_linhas
from mainerp.ui.table_items import chave_alfabetica
from mainerp.ui.theme_tokens import DIMENSOES


class FornecedorSelectionDialog(
    DialogSizeMixin, TableScrollNavigationMixin, QDialog
):
    """Dialog para seleção de fornecedores com F1 para novo cadastro"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.fornecedor_selecionado = None
        self.fornecedores: list[Fornecedor] = []
        self._busca_especifica_ativa = False
        self._init_ui()
        aplicar_maiuscula_formulario(self)
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "Código",
            "F3",
            "Buscar fornecedor por código",
            "Digite o código do fornecedor...",
            self._buscar_por_codigo,
        )
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "CNPJ",
            "F4",
            "Buscar por CNPJ",
            "Digite o CNPJ (com ou sem pontuação)...",
            self._buscar_por_documento,
        )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [self.busca_edit],
            lambda: self._busca_especifica_ativa,
        )
        acompanhar_selecao(self.tabela_fornecedores, lambda: None)
        self._carregar_fornecedores()
        self.setup_dialog_size_medium()  # type: ignore[reportAttributeAccessIssue]

    def _init_ui(self):
        """Inicializa interface otimizada"""
        self.setWindowTitle("Selecionar Fornecedor")

        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        # Header
        self._criar_header(layout)

        # Busca
        self._criar_busca(layout)

        # Tabela
        self._criar_tabela(layout)

        # Botões
        self._criar_botoes(layout)

        self.setLayout(layout)

    def _criar_header(self, layout):
        """Cria cabeçalho com ajuda F1"""
        header_frame = QFrame()
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        titulo = QLabel("Selecionar Fornecedor")
        titulo.setProperty("class", "title")
        header_layout.addWidget(titulo)
        header_layout.addStretch()

        ajuda_label = QLabel("Ctrl+N ou F1 - Novo fornecedor")
        ajuda_label.setProperty("class", "muted")
        header_layout.addWidget(ajuda_label)

        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)

    def _criar_busca(self, layout):
        """Cria a barra de filtros (a da tela Fornecedores, sem inativos)"""
        self.busca_edit = QLineEdit()
        self.busca_edit.textChanged.connect(self._filtrar_fornecedores)
        self.btn_limpar = QPushButton("Limpar filtros")
        self.btn_limpar.clicked.connect(self._limpar_filtros)
        barra_filtros, _ = criar_barra_filtros(self.busca_edit, self.btn_limpar)
        layout.addWidget(barra_filtros)

    def _criar_tabela(self, layout):
        """Cria tabela de fornecedores"""
        self.tabela_fornecedores = QTableWidget()
        # Tab passa ao próximo controle (as setas movem a seleção)
        self.tabela_fornecedores.setTabKeyNavigation(False)
        self.tabela_fornecedores.setColumnCount(4)
        self.tabela_fornecedores.setHorizontalHeaderLabels(
            ["Código", "Nome", "CNPJ", "Telefone"]
        )

        # Configurar colunas
        header = self.tabela_fornecedores.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)

        larguras = [50, None, 130, 110]
        for i, largura in enumerate(larguras):
            if largura:
                self.tabela_fornecedores.setColumnWidth(i, largura)

        # Configurações gerais
        self.tabela_fornecedores.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.tabela_fornecedores.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.tabela_fornecedores.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.tabela_fornecedores.setAlternatingRowColors(True)
        # Mesma altura de linha das telas e dos outros diálogos (também oculta
        # o cabeçalho vertical)
        fixar_altura_linhas(self.tabela_fornecedores, DIMENSOES.altura_linha)

        self.tabela_fornecedores.doubleClicked.connect(self._selecionar_e_fechar)

        self.setup_scroll_navigation(
            tabela=self.tabela_fornecedores,
            scroll_sensibilidade=1,  # 1 linha por scroll (padrão)
            auto_select_first=True,  # Seleciona primeira linha automaticamente
        )
        ligar_setas_a_tabela(self.busca_edit, self.tabela_fornecedores)

        layout.addWidget(self.tabela_fornecedores)

    def _criar_botoes(self, layout):
        """Cria botões do dialog"""
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(buttons, "Selecionar")
        buttons.accepted.connect(self._selecionar_fornecedor)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        """Captura F1 para novo fornecedor"""
        if event is not None and (
            event.key() == Qt.Key.Key_F1
            or event.matches(QKeySequence.StandardKey.New)
        ):
            self._cadastrar_novo_fornecedor()
        else:
            super().keyPressEvent(event)

    def _cadastrar_novo_fornecedor(self):
        """Abre dialog para novo fornecedor"""
        dialog = FornecedorDialog()
        if dialog.exec():
            try:
                fornecedor = dialog.get_data()
                fornecedor.salvar()
                QMessageBox.information(self, "Sucesso", "Fornecedor cadastrado!")
                self._carregar_fornecedores()
                self._selecionar_novo_fornecedor(fornecedor.id)
            except ValueError as e:
                QMessageBox.warning(self, "Erro", str(e))
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Erro ao cadastrar: {e!s}")

    def _selecionar_novo_fornecedor(self, fornecedor_id):
        """Seleciona fornecedor recém-cadastrado"""
        for row in range(self.tabela_fornecedores.rowCount()):
            item = self.tabela_fornecedores.item(row, 0)
            if item is not None and int(item.text()) == fornecedor_id:
                self.tabela_fornecedores.selectRow(row)
                self.tabela_fornecedores.setFocus()
                break

    def _carregar_fornecedores(self):
        """Carrega fornecedores ativos"""
        self.fornecedores = sorted(
            Fornecedor.buscar_todos(apenas_ativos=True),
            key=lambda fornecedor: chave_alfabetica(fornecedor.nome),
        )
        self._mostrar_fornecedores(self.fornecedores)

    def _mostrar_fornecedores(self, fornecedores):
        """Exibe fornecedores na tabela"""
        self.tabela_fornecedores.setRowCount(len(fornecedores))

        for row, fornecedor in enumerate(fornecedores):
            # ID
            item_id = QTableWidgetItem(str(fornecedor.id))
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_fornecedores.setItem(row, 0, item_id)

            # Nome
            self.tabela_fornecedores.setItem(
                row, 1, QTableWidgetItem(fornecedor.nome or "")
            )

            # CNPJ
            self.tabela_fornecedores.setItem(
                row, 2, QTableWidgetItem(formatar_documento(fornecedor.cnpj))
            )

            # Telefone
            self.tabela_fornecedores.setItem(
                row, 3, QTableWidgetItem(formatar_telefone(fornecedor.telefone))
            )

    def _filtrar_fornecedores(self):
        """Mostra os fornecedores cujo nome contém o texto da busca"""
        self._busca_especifica_ativa = False
        atualizar_limpar_filtros(self)
        self._mostrar_fornecedores(
            filtrar_por_nome(self.fornecedores, self.busca_edit.text())
        )

    def _limpar_filtros(self):
        self.busca_edit.clear()
        self._filtrar_fornecedores()

    def _buscar_por_codigo(self, valor: str) -> None:
        """Mostra o fornecedor com o código informado (F3)."""
        encontrados = filtrar_por_codigo(self.fornecedores, valor)
        if encontrados is None:
            QMessageBox.warning(
                self, "Aviso", "Código inválido. Digite apenas números."
            )
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum fornecedor encontrado com o código {valor}."
        )

    def _buscar_por_documento(self, valor: str) -> None:
        """Mostra os fornecedores cujo CNPJ contém os dígitos informados (F4)."""
        encontrados = filtrar_por_digitos(self.fornecedores, valor, "cnpj")
        if encontrados is None:
            QMessageBox.warning(self, "Aviso", "Digite os números do CNPJ.")
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum fornecedor encontrado com o CNPJ {valor}."
        )

    def _exibir_busca_especifica(
        self, encontrados: list[Fornecedor], aviso: str
    ) -> None:
        if not encontrados:
            QMessageBox.warning(self, "Aviso", aviso)
            return
        self.busca_edit.clear()
        self._mostrar_fornecedores(encontrados)
        self._busca_especifica_ativa = True
        self.estado_filtros.atualizar()
        self.tabela_fornecedores.setFocus()

    def _selecionar_fornecedor(self):
        """Seleciona fornecedor atual"""
        row = self.tabela_fornecedores.currentRow()
        if row == -1:
            QMessageBox.warning(self, "Seleção", "Selecione um fornecedor")
            return

        item = self.tabela_fornecedores.item(row, 0)
        if item is None:
            QMessageBox.warning(
                self, "Seleção", "Não foi possível identificar o fornecedor."
            )
            return
        fornecedor_id = int(item.text())
        self.fornecedor_selecionado = next(
            (f for f in self.fornecedores if f.id == fornecedor_id), None
        )

        if self.fornecedor_selecionado:
            self.accept()

    def _selecionar_e_fechar(self, index):
        """Seleciona ao duplo clique"""
        row = index.row()
        item = self.tabela_fornecedores.item(row, 0)
        if item is None:
            return
        fornecedor_id = int(item.text())
        self.fornecedor_selecionado = next(
            (f for f in self.fornecedores if f.id == fornecedor_id), None
        )

        if self.fornecedor_selecionado:
            self.accept()

    def get_fornecedor_selecionado(self):
        """Retorna fornecedor selecionado"""
        return self.fornecedor_selecionado

    # ========== MÉTODOS PÚBLICOS PARA COMPATIBILIDADE ==========

    def init_ui(self):
        """Método público para compatibilidade"""
        self._init_ui()

    def cadastrar_novo_fornecedor(self):
        """Método público para compatibilidade"""
        self._cadastrar_novo_fornecedor()

    def selecionar_novo_fornecedor(self, fornecedor_id):
        """Método público para compatibilidade"""
        self._selecionar_novo_fornecedor(fornecedor_id)

    def carregar_fornecedores(self):
        """Método público para compatibilidade"""
        self._carregar_fornecedores()

    def mostrar_fornecedores(self, fornecedores):
        """Método público para compatibilidade"""
        self._mostrar_fornecedores(fornecedores)

    def filtrar_fornecedores(self):
        """Método público para compatibilidade"""
        self._filtrar_fornecedores()

    def selecionar_fornecedor(self):
        """Método público para compatibilidade"""
        self._selecionar_fornecedor()

    def selecionar_e_fechar(self, index):
        """Método público para compatibilidade"""
        self._selecionar_e_fechar(index)
