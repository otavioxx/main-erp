"""
Dialog de Seleção de Produtos - Otimizado com correções de ordenação e filtro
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

from mainerp.data.models.produto import Produto
from mainerp.domain.utils.helpers import aplicar_maiuscula_formulario
from mainerp.domain.utils.produto_utils import ProdutoUtils
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.formulario import configurar_botoes_formulario
from mainerp.ui.listagem_modelo import (
    TODAS_AS_CORES,
    TODOS_OS_TAMANHOS,
    EstadoFiltros,
    acompanhar_selecao,
    adicionar_busca_especifica,
    atualizar_limpar_filtros,
    chave_tamanho,
    criar_barra_filtros,
    criar_lista_filtro,
    filtrar_pela_lista,
    filtrar_por_codigo,
    filtrar_por_digitos,
    filtrar_por_nome,
    filtrar_por_texto,
    ligar_setas_a_tabela,
    preencher_lista_filtro,
)
from mainerp.ui.mixins.dialog_size_mixin import DialogSizeMixin
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.tabela import (
    LARGURA_COLUNA_CODIGO,
    LARGURA_COLUNA_COR,
    LARGURA_MINIMA_DESCRICAO,
    LARGURA_MINIMA_ENCOLHIVEL,
    ajustar_coluna_principal,
    fixar_altura_linhas,
)
from mainerp.ui.table_items import (
    NumericTableWidgetItem,
    TextoTableWidgetItem,
    chave_alfabetica,
)


class ProdutoSelectionDialog(DialogSizeMixin, TableScrollNavigationMixin, QDialog):
    """Dialog para seleção de produtos com F1 para novo cadastro"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.produto_selecionado = None
        self.produtos: list[Produto] = []
        self.produtos_atualmente_exibidos = []  # NOVO: guarda produtos exibidos atualmente
        self._busca_especifica_ativa = False
        self._init_ui()

        aplicar_maiuscula_formulario(self)
        for texto, atalho, titulo, placeholder, executar in (
            (
                "Código",
                "F3",
                "Buscar produto por código",
                "Digite o código do produto...",
                self._buscar_por_id,
            ),
            (
                "EAN",
                "F4",
                "Buscar por EAN",
                "Digite o código EAN...",
                self._buscar_por_ean,
            ),
            (
                "Referência",
                "F5",
                "Buscar por Referência",
                "Digite a referência do produto...",
                self._buscar_por_referencia,
            ),
        ):
            adicionar_busca_especifica(
                self, self.btn_limpar, texto, atalho, titulo, placeholder, executar
            )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [self.busca_edit, self.combo_cor, self.combo_tamanho],
            lambda: self._busca_especifica_ativa,
        )
        acompanhar_selecao(self.tabela_produtos, lambda: None)
        self._carregar_produtos()
        self.setup_dialog_size_large()  # type: ignore[reportAttributeAccessIssue]

    def _init_ui(self):
        """Inicializa interface otimizada"""
        self.setWindowTitle("Selecionar Produto")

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

        titulo = QLabel("Selecionar Produto")
        titulo.setProperty("class", "title")
        header_layout.addWidget(titulo)
        header_layout.addStretch()

        ajuda_label = QLabel("Ctrl+N ou F1 - Novo produto")
        ajuda_label.setProperty("class", "muted")
        header_layout.addWidget(ajuda_label)

        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)

    def _criar_busca(self, layout):
        """Cria a barra de filtros (a da tela Produtos, sem inativos)"""
        self.busca_edit = QLineEdit()
        self.busca_edit.textChanged.connect(self._filtrar_produtos)
        self.btn_limpar = QPushButton("Limpar filtros")
        self.btn_limpar.clicked.connect(self._limpar_filtros)
        barra_filtros, filtros = criar_barra_filtros(self.busca_edit, self.btn_limpar)

        self.combo_cor = criar_lista_filtro(TODAS_AS_CORES, 120)
        self.combo_cor.currentTextChanged.connect(self._filtrar_produtos)
        self.combo_tamanho = criar_lista_filtro(TODOS_OS_TAMANHOS, 70)
        self.combo_tamanho.currentTextChanged.connect(self._filtrar_produtos)
        # Depois da busca e antes do espaço flexível, como na tela Produtos
        for posicao, widget in enumerate(
            (QLabel("Cor:"), self.combo_cor, QLabel("Tamanho:"), self.combo_tamanho),
            start=1,
        ):
            filtros.insertWidget(posicao, widget)
        layout.addWidget(barra_filtros)

    def _criar_tabela(self, layout):
        """Cria tabela de produtos - VERSÃO COM ALTURA FIXA"""
        self.tabela_produtos = QTableWidget()
        # Tab passa ao próximo controle (as setas movem a seleção)
        self.tabela_produtos.setTabKeyNavigation(False)
        self.tabela_produtos.setColumnCount(8)  # Aumentado de 5 para 8
        self.tabela_produtos.setHorizontalHeaderLabels(
            [
                "Código",
                "Descrição",
                "Cor",
                "Tamanho",
                "Referência",
                "Preço de venda",
                "Estoque",
                "Fornecedor",
            ]
        )

        # Configurar colunas
        header = self.tabela_produtos.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # Código
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)  # Descrição

        # Outras colunas com largura fixa
        for i in range(2, 8):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Fixed)

        larguras = [
            LARGURA_COLUNA_CODIGO,
            None,
            LARGURA_COLUNA_COR,
            70,
            100,
            100,
            80,
            180,
        ]  # None para Descrição, que é Stretch
        for i, largura in enumerate(larguras):
            if largura:
                self.tabela_produtos.setColumnWidth(i, largura)
        # Descrição ocupa o espaço livre; sem espaço (150%), Cor e Fornecedor encolhem.
        ajustar_coluna_principal(
            self.tabela_produtos,
            1,
            minimo=LARGURA_MINIMA_DESCRICAO,
            minimos={2: LARGURA_MINIMA_ENCOLHIVEL, 7: LARGURA_MINIMA_ENCOLHIVEL},
        )

        # ========== CONFIGURAÇÃO DE ALTURA ==========
        # Configurar VERTICAL HEADER para altura fixa
        fixar_altura_linhas(self.tabela_produtos, 22)
        # ========== FIM DA CONFIGURAÇÃO ==========

        # Configurações gerais
        self.tabela_produtos.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.tabela_produtos.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.tabela_produtos.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_produtos.setAlternatingRowColors(True)
        self.tabela_produtos.setSortingEnabled(True)

        self.tabela_produtos.doubleClicked.connect(self._selecionar_e_fechar)

        self.setup_scroll_navigation(
            tabela=self.tabela_produtos,
            scroll_sensibilidade=1,  # 1 linha por scroll (padrão)
            auto_select_first=True,  # Seleciona primeira linha automaticamente
        )
        ligar_setas_a_tabela(self.busca_edit, self.tabela_produtos)

        layout.addWidget(self.tabela_produtos)

    def _criar_botoes(self, layout):
        """Cria botões do dialog"""
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        configurar_botoes_formulario(buttons, "Selecionar")
        buttons.accepted.connect(self._selecionar_produto)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        """Captura F1 para novo produto"""
        if event is not None and (
            event.key() == Qt.Key.Key_F1
            or event.matches(QKeySequence.StandardKey.New)
        ):
            self._cadastrar_novo_produto()
        else:
            super().keyPressEvent(event)

    def _cadastrar_novo_produto(self):
        """Abre dialog para novo produto"""
        dialog = ProdutoDialog()
        if dialog.exec():
            try:
                produto = dialog.get_data()
                produto.salvar()
                QMessageBox.information(self, "Sucesso", "Produto cadastrado!")
                self._carregar_produtos()
                self._selecionar_novo_produto(produto.id)
            except ValueError as e:
                QMessageBox.warning(self, "Erro", str(e))
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Erro ao cadastrar: {e!s}")

    def _selecionar_novo_produto(self, produto_id):
        """Seleciona produto recém-cadastrado"""
        for row in range(self.tabela_produtos.rowCount()):
            item = self.tabela_produtos.item(row, 0)
            if item is not None and int(item.text()) == produto_id:
                self.tabela_produtos.selectRow(row)
                self.tabela_produtos.setFocus()
                break

    def _carregar_produtos(self):
        """Carrega produtos ativos"""
        self.produtos = Produto.buscar_todos(apenas_ativos=True)
        preencher_lista_filtro(self.combo_cor, self.produtos, "cor", chave_alfabetica)
        preencher_lista_filtro(
            self.combo_tamanho, self.produtos, "tamanho", chave_tamanho
        )
        self._filtrar_produtos()

    def _mostrar_produtos(self, produtos):
        """CORREÇÃO: Exibe produtos na tabela com ordenação numérica correta"""

        # CORREÇÃO: Guarda os produtos atualmente exibidos
        self.produtos_atualmente_exibidos = produtos

        # CORREÇÃO: Desabilitar ordenação durante preenchimento
        self.tabela_produtos.setSortingEnabled(False)

        self.tabela_produtos.setRowCount(len(produtos))

        for row, produto in enumerate(produtos):
            dados = ProdutoUtils.formatar_item_produto(
                produto, incluir_fornecedor=True
            )

            # CORREÇÃO: ID usando NumericTableWidgetItem para ordenação numérica
            item_id = NumericTableWidgetItem(dados["id"])
            item_id.setData(
                Qt.ItemDataRole.UserRole, produto.id
            )  # Armazenar valor numérico
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 0, item_id)

            # Nome
            item_nome = TextoTableWidgetItem(dados["nome"])
            self.tabela_produtos.setItem(row, 1, item_nome)

            # Cor
            item_cor = QTableWidgetItem(produto.cor or "")
            item_cor.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 2, item_cor)

            # Tamanho
            item_tamanho = QTableWidgetItem(produto.tamanho or "")
            item_tamanho.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 3, item_tamanho)

            # Referência
            item_ref = QTableWidgetItem(produto.referencia or "")
            item_ref.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 4, item_ref)

            # CORREÇÃO: Preço Venda usando NumericTableWidgetItem para ordenação por valor
            item_preco = NumericTableWidgetItem(dados["preco_venda"])
            item_preco.setData(
                Qt.ItemDataRole.UserRole, produto.preco_venda
            )  # Valor numérico
            item_preco.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_produtos.setItem(row, 5, item_preco)

            # CORREÇÃO: Estoque usando NumericTableWidgetItem para ordenação numérica
            item_estoque = NumericTableWidgetItem(dados["estoque"])
            item_estoque.setData(
                Qt.ItemDataRole.UserRole, produto.estoque
            )  # Valor numérico
            item_estoque.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_produtos.setItem(row, 6, item_estoque)

            # Fornecedor
            item_fornecedor = QTableWidgetItem(dados["fornecedor"])
            self.tabela_produtos.setItem(row, 7, item_fornecedor)

        # CORREÇÃO: Reabilitar ordenação após preenchimento
        self.tabela_produtos.setSortingEnabled(True)

        # Ordem padrão: alfabética pelo nome
        self.tabela_produtos.sortItems(1, Qt.SortOrder.AscendingOrder)

    def _filtrar_produtos(self):
        """Filtra pelo nome, cor e tamanho, sempre a partir dos dados originais"""
        self._busca_especifica_ativa = False
        atualizar_limpar_filtros(self)
        produtos = filtrar_por_nome(self.produtos, self.busca_edit.text())
        produtos = filtrar_pela_lista(produtos, self.combo_cor, "cor")
        produtos = filtrar_pela_lista(produtos, self.combo_tamanho, "tamanho")
        self._mostrar_produtos(produtos)

    def _limpar_filtros(self):
        self.busca_edit.clear()
        self.combo_cor.setCurrentIndex(0)
        self.combo_tamanho.setCurrentIndex(0)
        self._filtrar_produtos()

    def _buscar_por_id(self, valor: str) -> None:
        """Mostra o produto com o ID informado (F3)."""
        encontrados = filtrar_por_codigo(self.produtos, valor)
        if encontrados is None:
            QMessageBox.warning(self, "Aviso", "ID inválido. Digite apenas números.")
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum produto encontrado com o ID {valor}."
        )

    def _buscar_por_ean(self, valor: str) -> None:
        """Mostra os produtos cujo EAN contém os dígitos informados (F4)."""
        encontrados = filtrar_por_digitos(self.produtos, valor, "ea")
        if encontrados is None:
            QMessageBox.warning(self, "Aviso", "Digite os números do EAN.")
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum produto encontrado com o EAN {valor}."
        )

    def _buscar_por_referencia(self, valor: str) -> None:
        """Mostra os produtos cuja referência contém o texto informado (F5)."""
        self._exibir_busca_especifica(
            filtrar_por_texto(self.produtos, valor, "referencia"),
            f"Nenhum produto encontrado com a referência {valor}.",
        )

    def _exibir_busca_especifica(self, encontrados: list[Produto], aviso: str) -> None:
        """Mostra o resultado de uma busca exata, ignorando nome, cor e tamanho."""
        if not encontrados:
            QMessageBox.warning(self, "Aviso", aviso)
            return
        for campo in (self.busca_edit, self.combo_cor, self.combo_tamanho):
            campo.blockSignals(True)
        self.busca_edit.clear()
        self.combo_cor.setCurrentIndex(0)
        self.combo_tamanho.setCurrentIndex(0)
        for campo in (self.busca_edit, self.combo_cor, self.combo_tamanho):
            campo.blockSignals(False)
        self._mostrar_produtos(encontrados)
        self._busca_especifica_ativa = True
        self.estado_filtros.atualizar()
        self.tabela_produtos.setFocus()

    def _selecionar_produto(self):
        """CORREÇÃO: Seleciona produto atual usando produtos_atualmente_exibidos"""
        row = self.tabela_produtos.currentRow()
        if row == -1:
            QMessageBox.warning(self, "Seleção", "Selecione um produto")
            return

        # CORREÇÃO: Verifica se a linha existe na tabela
        if row >= self.tabela_produtos.rowCount():
            QMessageBox.warning(self, "Erro", "Linha selecionada não é mais válida")
            return

        # CORREÇÃO: Agora pega o ID da célula na linha atual
        item_id = self.tabela_produtos.item(row, 0)
        if not item_id:
            QMessageBox.warning(self, "Erro", "Não foi possível obter o ID do produto")
            return

        try:
            produto_id = int(item_id.text())
        except ValueError:
            QMessageBox.warning(self, "Erro", "ID do produto inválido")
            return

        # CORREÇÃO: Procura nos produtos atualmente exibidos, não na lista original
        # Isso garante que o produto correto seja encontrado mesmo após filtro/ordenação
        self.produto_selecionado = next(
            (p for p in self.produtos_atualmente_exibidos if p.id == produto_id), None
        )

        if not self.produto_selecionado:
            # Fallback: tenta encontrar na lista original
            self.produto_selecionado = next(
                (p for p in self.produtos if p.id == produto_id), None
            )

        if self.produto_selecionado:
            self.accept()
        else:
            QMessageBox.warning(self, "Erro", f"Produto ID {produto_id} não encontrado")

    def _selecionar_e_fechar(self, index):
        """CORREÇÃO: Seleciona ao duplo clique usando produtos_atualmente_exibidos"""
        row = index.row()

        # CORREÇÃO: Verifica se a linha é válida
        if row >= self.tabela_produtos.rowCount():
            return

        item_id = self.tabela_produtos.item(row, 0)
        if not item_id:
            return

        try:
            produto_id = int(item_id.text())
        except ValueError:
            return

        # CORREÇÃO: Procura nos produtos atualmente exibidos
        self.produto_selecionado = next(
            (p for p in self.produtos_atualmente_exibidos if p.id == produto_id), None
        )

        if not self.produto_selecionado:
            # Fallback
            self.produto_selecionado = next(
                (p for p in self.produtos if p.id == produto_id), None
            )

        if self.produto_selecionado:
            self.accept()

    def get_produto_selecionado(self):
        """Retorna produto selecionado"""
        return self.produto_selecionado

    # ========== MÉTODOS PÚBLICOS PARA COMPATIBILIDADE ==========

    def init_ui(self):
        """Método público para compatibilidade"""
        self._init_ui()

    def cadastrar_novo_produto(self):
        """Método público para compatibilidade"""
        self._cadastrar_novo_produto()

    def selecionar_novo_produto(self, produto_id):
        """Método público para compatibilidade"""
        self._selecionar_novo_produto(produto_id)

    def carregar_produtos(self):
        """Método público para compatibilidade"""
        self._carregar_produtos()

    def mostrar_produtos(self, produtos):
        """Método público para compatibilidade"""
        self._mostrar_produtos(produtos)

    def filtrar_produtos(self):
        """Método público para compatibilidade"""
        self._filtrar_produtos()

    def selecionar_produto(self):
        """Método público para compatibilidade"""
        self._selecionar_produto()

    def selecionar_e_fechar(self, index):
        """Método público para compatibilidade"""
        self._selecionar_e_fechar(index)
