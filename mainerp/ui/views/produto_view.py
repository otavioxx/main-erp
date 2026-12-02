"""
View de Produtos - Padronizada com sistema de estilos e correções de ordenação
"""

import logging
import os
import subprocess
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QColor
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.produto_utils import ProdutoUtils
from mainerp.reports.print_produto import PrintProduto
from mainerp.ui.dialogs.busca_especifica_dialog import BuscaEspecificaDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.dialogs.relatorio_produto_dialog import RelatorioProdutoDialog
from mainerp.ui.listagem_modelo import (
    ATALHO_DESTRUTIVO,
    NOME_BARRA_ACOES,
    NOME_BARRA_FILTROS,
    Acao,
    EstadoFiltros,
    acompanhar_selecao,
    atualizar_limpar_filtros,
    configurar_modelo,
    criar_barra,
    definir_ativacao,
    habilitar,
    registro_selecionado,
)
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.styles import cores_ativas
from mainerp.ui.tabela import LARGURA_COLUNA_COR, configurar_interacao_listagem
from mainerp.ui.table_items import (
    NumericTableWidgetItem,
    TextoTableWidgetItem,
    chave_alfabetica,
)

logger = logging.getLogger(__name__)


# ========== Diálogo Simples para Busca Específica ==========


TODAS_AS_CORES = "Todas"
TODOS_OS_TAMANHOS = "Todos"
LINHAS_VISIVEIS_FILTRO = 10
MARGEM_LISTA = 30  # barra de rolagem e respiro, em pixels
# Tamanhos de roupa na ordem de uso; números vêm depois, em ordem crescente.
ORDEM_TAMANHOS = (
    "RN",
    "PP",
    "P",
    "M",
    "G",
    "GG",
    "XG",
    "XGG",
    "EG",
    "EGG",
    "G1",
    "G2",
    "G3",
)


def chave_tamanho(tamanho: str) -> tuple:
    """Ordena tamanhos: letras de roupa, depois números, depois o restante."""
    normalizado = chave_alfabetica(tamanho).upper()
    if normalizado in ORDEM_TAMANHOS:
        return (0, ORDEM_TAMANHOS.index(normalizado), "")
    try:
        return (1, float(normalizado.replace(",", ".")), "")
    except ValueError:
        return (2, 0, normalizado)


class ProdutoView(TableScrollNavigationMixin, QWidget):
    """Interface de gestão de produtos otimizada para o novo sistema de estilos"""

    def __init__(self):
        super().__init__()
        self.mostrar_inativos = False
        self._busca_especifica_ativa = False
        self.dados = []

        # Variáveis para manter o estado da tabela
        # Ordem padrão: alfabética pelo nome
        self.ultima_ordenacao_coluna = 1
        self.ultima_ordenacao_ordem = Qt.SortOrder.AscendingOrder
        self.ultimo_produto_selecionado_id = None  # ID do último produto selecionado

        self._init_ui()
        configurar_modelo(
            self,
            self.tabela_produtos,
            self.busca_edit,
            acoes=[
                Acao(self.btn_novo, "plus", "Ctrl+N"),
                Acao(self.btn_editar, "pencil", "Ctrl+E", "Editar produto"),
            ],
            destrutivas=[
                Acao(
                    self.btn_ativacao,
                    "circle-minus",
                    ATALHO_DESTRUTIVO,
                    "Inativar produto",
                )
            ],
            saidas=[
                Acao(self.btn_exportar, "file-text", "Ctrl+P", "Relatório de produtos")
            ],
        )
        acompanhar_selecao(self.tabela_produtos, self._atualizar_acoes)
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [self.busca_edit, self.chk_inativos, self.combo_cor, self.combo_tamanho],
            lambda: self._busca_especifica_ativa,
        )
        self._carregar_produtos()

    def _init_ui(self):
        """Inicializa a interface com classes CSS semânticas"""
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        # Header com título
        self._criar_header(layout)

        # Grupo de filtros
        self._criar_grupo_filtros(layout)

        # Grupo de ações
        self._criar_grupo_acoes(layout)

        # Grupo de produtos (tabela)
        self._criar_grupo_produtos(layout)

        self.setLayout(layout)

    def _criar_header(self, layout):
        """Cria o cabeçalho da tela"""
        header_frame = QFrame()
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        titulo = QLabel("Produtos")
        titulo.setProperty("class", "title")
        header_layout.addWidget(titulo)

        # Label para mostrar estado do filtro
        header_layout.addStretch()

        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)

    def _criar_grupo_filtros(self, layout):
        """Cria o grupo de filtros com botões de busca específica"""
        grupo_filtros = criar_barra(NOME_BARRA_FILTROS)

        filtro_layout = QHBoxLayout()
        filtro_layout.setContentsMargins(8, 8, 8, 8)
        filtro_layout.setSpacing(8)

        # Campo de busca
        self.busca_edit = QLineEdit()
        self.busca_edit.setPlaceholderText("Buscar por nome...")
        self.busca_edit.setMinimumWidth(170)
        self.busca_edit.setMaximumWidth(300)
        self.busca_edit.textChanged.connect(self._filtrar_produtos)
        filtro_layout.addWidget(self.busca_edit)

        self.chk_inativos = QCheckBox("Mostrar inativos (F11)")
        self.chk_inativos.setToolTip("Mostrar também os registros inativos (F11)")
        self.chk_inativos.toggled.connect(self._definir_mostrar_inativos)
        filtro_layout.addWidget(self.chk_inativos)

        # Listas de cor e tamanho, montadas com os valores dos produtos carregados
        filtro_layout.addWidget(QLabel("Cor:"))
        self.combo_cor = QComboBox()
        self.combo_cor.addItem(TODAS_AS_CORES)
        self.combo_cor.setMinimumWidth(120)
        self.combo_cor.setMaxVisibleItems(LINHAS_VISIVEIS_FILTRO)
        self.combo_cor.currentTextChanged.connect(self._filtrar_produtos)
        filtro_layout.addWidget(self.combo_cor)

        filtro_layout.addWidget(QLabel("Tamanho:"))
        self.combo_tamanho = QComboBox()
        self.combo_tamanho.addItem(TODOS_OS_TAMANHOS)
        self.combo_tamanho.setMinimumWidth(70)
        self.combo_tamanho.setMaxVisibleItems(LINHAS_VISIVEIS_FILTRO)
        self.combo_tamanho.currentTextChanged.connect(self._filtrar_produtos)
        filtro_layout.addWidget(self.combo_tamanho)

        filtro_layout.addStretch()

        # Botões de busca específica
        btn_id = QPushButton("ID (F3)")
        btn_id.setProperty("class", "secondary")
        btn_id.setToolTip("Buscar por ID do produto")
        btn_id.clicked.connect(self._buscar_por_id)
        filtro_layout.addWidget(btn_id)

        btn_ean = QPushButton("EAN (F4)")
        btn_ean.setProperty("class", "secondary")
        btn_ean.setToolTip("Buscar por código EAN")
        btn_ean.clicked.connect(self._buscar_por_ean)
        filtro_layout.addWidget(btn_ean)

        btn_referencia = QPushButton("Referência (F5)")
        btn_referencia.setProperty("class", "secondary")
        btn_referencia.setToolTip("Buscar por referência do produto")
        btn_referencia.clicked.connect(self._buscar_por_referencia)
        filtro_layout.addWidget(btn_referencia)

        # Botão limpar
        self.btn_limpar = QPushButton("Limpar filtros")
        self.btn_limpar.setProperty("class", "secondary")
        self.btn_limpar.setToolTip("Limpar todos os filtros e buscas")
        self.btn_limpar.clicked.connect(self._limpar_filtros)
        filtro_layout.addWidget(self.btn_limpar)

        grupo_filtros.setLayout(filtro_layout)
        layout.addWidget(grupo_filtros)

    def _criar_grupo_acoes(self, layout):
        """Cria os botões; a barra é montada por configurar_modelo."""
        grupo_acoes = criar_barra(NOME_BARRA_ACOES)

        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(8, 8, 8, 8)
        btn_layout.setSpacing(8)

        self.btn_novo = QPushButton("Novo Produto")
        self.btn_novo.clicked.connect(self._novo_produto)
        self.btn_editar = QPushButton("Editar")
        self.btn_editar.clicked.connect(self._editar_produto)
        self.btn_ativacao = QPushButton("Inativar")
        self.btn_ativacao.clicked.connect(self._alternar_ativacao)
        self.btn_exportar = QPushButton("Relatório")
        self.btn_exportar.clicked.connect(self._exportar_produtos)

        grupo_acoes.setLayout(btn_layout)
        layout.addWidget(grupo_acoes)

    def _criar_grupo_produtos(self, layout):
        """Cria a tabela de produtos com configuração otimizada"""
        # Frame container
        container = QFrame()
        container.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Raised)

        # Layout principal
        container_layout = QVBoxLayout()
        container_layout.setContentsMargins(0, 0, 0, 0)

        # Tabela
        self.tabela_produtos = QTableWidget()
        self.tabela_produtos.sortItems(
            1, Qt.SortOrder.AscendingOrder
        )  # Ordena pelo nome inicialmente
        self._configurar_tabela_produtos()
        container_layout.addWidget(self.tabela_produtos)

        container.setLayout(container_layout)
        layout.addWidget(container)

    def _configurar_tabela_produtos(self):
        """Configura a tabela de produtos - VERSÃO FINAL COM STRETCH"""

        # Configuração básica das colunas
        self.tabela_produtos.setColumnCount(11)
        self.tabela_produtos.setHorizontalHeaderLabels(
            [
                "ID",
                "Nome",
                "Cor",
                "Tamanho",
                "Referência",
                "Preço Custo",
                "Preço Venda",
                "Estoque",
                "Lucro %",
                "Markup %",
                "Fornecedor",
            ]
        )

        # Configuração das colunas (com Stretch na coluna Nome)
        header = self.tabela_produtos.horizontalHeader()
        assert header is not None

        # Modo Interactive para permitir redimensionamento manual
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

        # Configurações específicas por coluna
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # ID
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Nome
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)  # Cor
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)  # Tamanho
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)  # Referência
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)  # Preço Custo
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)  # Preço Venda
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)  # Estoque
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.Fixed)  # Lucro %
        header.setSectionResizeMode(9, QHeaderView.ResizeMode.Fixed)  # Markup %
        header.setSectionResizeMode(10, QHeaderView.ResizeMode.Fixed)  # Fornecedor

        # Larguras para colunas fixas (a coluna Nome será stretch)
        larguras_fixas = [
            50,
            0,
            LARGURA_COLUNA_COR,
            70,
            100,
            100,
            100,
            80,
            80,
            80,
            180,
        ]  # 0 para Nome pois será stretch
        for i, largura in enumerate(larguras_fixas):
            if largura > 0:  # Aplica apenas larguras positivas
                self.tabela_produtos.setColumnWidth(i, largura)

        # ========== CONFIGURAÇÃO DE ALTURA ==========
        self.tabela_produtos.setProperty("linhaCompacta", True)

        # 2. Configurar VERTICAL HEADER
        vheader = self.tabela_produtos.verticalHeader()

        # ALTURA DESEJADA (use o mesmo valor da tabela de vendas)
        altura_desejada = 22

        if vheader is not None:
            vheader.setMinimumSectionSize(altura_desejada)
            vheader.setMaximumSectionSize(altura_desejada)
            vheader.setDefaultSectionSize(altura_desejada)
            vheader.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            vheader.setCascadingSectionResizes(False)
            vheader.setStretchLastSection(False)
            vheader.setVisible(False)  # Opcional: esconder números

        # 4. Timer para garantir após renderização
        from PyQt6.QtCore import QTimer

        QTimer.singleShot(100, lambda: self._forcar_altura_final(altura_desejada))

        # ========== FIM DA CONFIGURAÇÃO ==========

        configurar_interacao_listagem(self.tabela_produtos, ordenar=True)

        # Conectar sinal de ordenação para salvar o estado
        cabecalho_horizontal = self.tabela_produtos.horizontalHeader()
        if cabecalho_horizontal is not None:
            cabecalho_horizontal.sectionClicked.connect(self._salvar_estado_ordenacao)

        # Menu e navegação
        self.tabela_produtos.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.tabela_produtos.customContextMenuRequested.connect(
            self._mostrar_menu_contexto
        )
        self.setup_scroll_navigation(
            tabela=self.tabela_produtos, scroll_sensibilidade=1, auto_select_first=True
        )

    def _forcar_altura_final(self, altura_desejada):
        """Força a altura após renderização"""
        if not hasattr(self, "tabela_produtos"):
            return

        vheader = self.tabela_produtos.verticalHeader()
        if vheader is None:
            return

        # Forçar linha por linha (só se necessário)
        for row in range(self.tabela_produtos.rowCount()):
            if vheader.sectionSize(row) != altura_desejada:
                vheader.resizeSection(row, altura_desejada)

    def _salvar_estado_ordenacao(self, coluna):
        """Salva o estado atual da ordenação da tabela"""
        self.ultima_ordenacao_coluna = coluna
        header = self.tabela_produtos.horizontalHeader()
        if header is not None:
            self.ultima_ordenacao_ordem = header.sortIndicatorOrder()

    def _salvar_estado_selecao(self):
        """Salva o ID do produto atualmente selecionado"""
        produto = self._get_produto_selecionado()
        if produto:
            self.ultimo_produto_selecionado_id = produto.id
        else:
            self.ultimo_produto_selecionado_id = None

    def _restaurar_estado_tabela(self):
        """Restaura o estado da tabela (ordenação e seleção)"""
        try:
            # Restaurar ordenação
            self.tabela_produtos.sortItems(
                self.ultima_ordenacao_coluna, self.ultima_ordenacao_ordem
            )

            # Restaurar seleção se houver um produto para selecionar
            if self.ultimo_produto_selecionado_id:
                self._selecionar_produto_por_id(self.ultimo_produto_selecionado_id)
        except Exception:
            logger.exception("Erro ao restaurar estado da tabela")

    def _selecionar_produto_por_id(self, produto_id):
        """Seleciona um produto na tabela pelo ID"""
        for row in range(self.tabela_produtos.rowCount()):
            item_id = self.tabela_produtos.item(row, 0)
            if item_id and item_id.text() == str(produto_id):
                self.tabela_produtos.selectRow(row)

                # Garantir que a linha seja visível
                self.tabela_produtos.scrollToItem(
                    item_id, QTableWidget.ScrollHint.PositionAtCenter
                )
                return True
        return False

    # ========== MÉTODOS DE CARREGAMENTO E FILTROS ==========

    def _carregar_produtos(self):
        """Carrega produtos na tabela com tratamento de erros"""
        try:
            # Salvar estado atual antes de recarregar
            self._salvar_estado_selecao()

            if self.mostrar_inativos:
                self.dados = Produto.buscar_todos(apenas_ativos=False)
            else:
                self.dados = Produto.buscar_todos(apenas_ativos=True)

            self._atualizar_opcoes_cor_tamanho()
            self._filtrar_produtos()

        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in ProdutoView._carregar_produtos in views/produto_view.py",
            )
            self._mostrar_erro("Erro ao carregar produtos", str(e))

    def _filtrar_produtos(self):
        """CORREÇÃO: Filtra produtos por texto de busca - sempre usa dados originais"""
        self._busca_especifica_ativa = False
        atualizar_limpar_filtros(self)
        texto_busca = self.busca_edit.text().lower().strip()

        # Salvar estado atual antes de filtrar
        self._salvar_estado_selecao()

        # CORREÇÃO: Sempre trabalhar com os dados originais
        if texto_busca:
            dados_filtrados = [
                p
                for p in self.dados  # CORREÇÃO: sempre usar self.dados original
                if self._produto_corresponde_busca(p, texto_busca)
            ]
        else:
            dados_filtrados = self.dados

        cor = self.combo_cor.currentText()
        if cor != TODAS_AS_CORES:
            dados_filtrados = [
                p
                for p in dados_filtrados
                if chave_alfabetica(p.cor) == chave_alfabetica(cor)
            ]
        tamanho = self.combo_tamanho.currentText()
        if tamanho != TODOS_OS_TAMANHOS:
            dados_filtrados = [
                p
                for p in dados_filtrados
                if chave_alfabetica(p.tamanho) == chave_alfabetica(tamanho)
            ]

        self.tabela_produtos.setRowCount(len(dados_filtrados))
        self._preencher_tabela_produtos(dados_filtrados)

        # Restaurar o estado após preencher
        self._restaurar_estado_tabela()

    def _atualizar_opcoes_cor_tamanho(self):
        """Monta as listas com as cores e os tamanhos dos produtos carregados.

        Mantém a opção escolhida quando ela continua existindo.
        """
        for combo, todos, atributo, chave in (
            (self.combo_cor, TODAS_AS_CORES, "cor", chave_alfabetica),
            (self.combo_tamanho, TODOS_OS_TAMANHOS, "tamanho", chave_tamanho),
        ):
            valores = {}
            for produto in self.dados:
                valor = (getattr(produto, atributo) or "").strip()
                if valor:
                    valores.setdefault(chave_alfabetica(valor), valor)
            atual = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(todos)
            combo.addItems(sorted(valores.values(), key=chave))
            indice = combo.findText(atual)
            combo.setCurrentIndex(max(indice, 0))
            combo.blockSignals(False)
            # A lista aberta acompanha o maior item (cores longas não são cortadas).
            lista = combo.view()
            if lista is not None:
                lista.setMinimumWidth(lista.sizeHintForColumn(0) + MARGEM_LISTA)
        atualizar_limpar_filtros(self)

    def _produto_corresponde_busca(self, produto, texto_busca):
        """Busca pelo nome do produto, sem diferenciar acentos e maiúsculas."""
        return chave_alfabetica(texto_busca) in chave_alfabetica(produto.nome)

    def _preencher_tabela_produtos(self, produtos):
        """CORREÇÃO: Preenche a tabela com ordenação numérica correta"""

        # CORREÇÃO: Desabilitar ordenação durante preenchimento
        self.tabela_produtos.setSortingEnabled(False)

        # Cores para produtos inativos
        cor_texto_inativo = QColor(cores_ativas().danger_text)
        cor_lucro_positivo = QColor(cores_ativas().success_text)
        cor_lucro_negativo = QColor(cores_ativas().danger_text)

        for row, produto in enumerate(produtos):
            dados, lucro, markup = ProdutoUtils.formatar_item_produto(produto)

            # CORREÇÃO: ID usando NumericTableWidgetItem para ordenação numérica
            item_id = NumericTableWidgetItem(dados["id"])
            item_id.setData(
                Qt.ItemDataRole.UserRole, produto.id
            )  # Armazenar valor numérico
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not produto.ativo:
                item_id.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 0, item_id)

            # Nome
            item_nome = TextoTableWidgetItem(dados["nome"])
            if not produto.ativo:
                item_nome.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 1, item_nome)

            # Cor
            item_cor = QTableWidgetItem(produto.cor or "")
            item_cor.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not produto.ativo:
                item_cor.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 2, item_cor)

            # Tamanho
            item_tamanho = QTableWidgetItem(produto.tamanho or "")
            item_tamanho.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not produto.ativo:
                item_tamanho.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 3, item_tamanho)

            # Referência
            item_ref = QTableWidgetItem(produto.referencia or "")
            item_ref.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not produto.ativo:
                item_ref.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 4, item_ref)

            # CORREÇÃO: Preço Custo usando NumericTableWidgetItem
            item_custo = NumericTableWidgetItem(dados["preco_custo"])
            item_custo.setData(
                Qt.ItemDataRole.UserRole, produto.preco_custo
            )  # Valor numérico
            item_custo.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            if not produto.ativo:
                item_custo.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 5, item_custo)

            # CORREÇÃO: Preço Venda usando NumericTableWidgetItem
            item_venda = NumericTableWidgetItem(dados["preco_venda"])
            item_venda.setData(
                Qt.ItemDataRole.UserRole, produto.preco_venda
            )  # Valor numérico
            item_venda.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            if not produto.ativo:
                item_venda.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 6, item_venda)

            # CORREÇÃO: Estoque usando NumericTableWidgetItem
            item_estoque = NumericTableWidgetItem(dados["estoque"])
            item_estoque.setData(
                Qt.ItemDataRole.UserRole, produto.estoque
            )  # Valor numérico
            item_estoque.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not produto.ativo:
                item_estoque.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 7, item_estoque)

            # CORREÇÃO: Lucro % usando NumericTableWidgetItem
            item_lucro = NumericTableWidgetItem(dados["lucro"])
            item_lucro.setData(Qt.ItemDataRole.UserRole, lucro)  # Valor numérico
            item_lucro.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if produto.ativo:
                if lucro > 25:
                    item_lucro.setForeground(cor_lucro_positivo)
                elif lucro < 25:
                    item_lucro.setForeground(cor_lucro_negativo)
            else:
                item_lucro.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 8, item_lucro)

            # CORREÇÃO: Markup % usando NumericTableWidgetItem
            item_markup = NumericTableWidgetItem(dados["markup"])
            item_markup.setData(Qt.ItemDataRole.UserRole, markup)  # Valor numérico
            item_markup.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if produto.ativo:
                if markup > 50:
                    item_markup.setForeground(cor_lucro_positivo)
                elif markup < 50:
                    item_markup.setForeground(cor_lucro_negativo)
            else:
                item_markup.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 9, item_markup)

            # Fornecedor
            item_fornecedor = QTableWidgetItem(dados["fornecedor"])
            if not produto.ativo:
                item_fornecedor.setForeground(cor_texto_inativo)
            self.tabela_produtos.setItem(row, 10, item_fornecedor)

        # CORREÇÃO: Reabilitar ordenação após preenchimento
        self.tabela_produtos.setSortingEnabled(True)

    def _limpar_filtros(self):
        """Limpa todos os filtros e recarrega produtos"""
        self.busca_edit.clear()
        self.chk_inativos.setChecked(False)
        self.combo_cor.setCurrentIndex(0)
        self.combo_tamanho.setCurrentIndex(0)
        # Resetar para ordenação padrão ao limpar filtros
        self.ultima_ordenacao_coluna = 1
        self.ultima_ordenacao_ordem = Qt.SortOrder.AscendingOrder
        self.ultimo_produto_selecionado_id = None
        self._carregar_produtos()

    # ========== MÉTODOS DE BUSCA ESPECÍFICA ==========

    def _buscar_por_id(self):
        """Abre diálogo para buscar por ID (F3)"""
        dialog = BuscaEspecificaDialog("Buscar por ID", "Digite o ID do produto...")

        if dialog.exec():
            id_busca = dialog.get_valor()
            if id_busca:
                try:
                    # Busca exata por ID
                    id_num = int(id_busca)
                    produtos = [p for p in self.dados if p.id == id_num]

                    if produtos:
                        self.tabela_produtos.setRowCount(len(produtos))
                        self._preencher_tabela_produtos(produtos)
                        self._busca_especifica_ativa = True
                        self.estado_filtros.atualizar()

                        # Seleciona o produto encontrado
                        if len(produtos) == 1:
                            self.tabela_produtos.selectRow(0)
                            self.tabela_produtos.setFocus()
                    else:
                        self._mostrar_aviso(
                            f"Nenhum produto encontrado com ID: {id_busca}"
                        )

                except ValueError:
                    self._mostrar_aviso("ID inválido. Digite um número válido.")

    def _buscar_por_ean(self):
        """Abre diálogo para buscar por EAN (F4)"""
        dialog = BuscaEspecificaDialog("Buscar por EAN", "Digite o código EAN...")

        if dialog.exec():
            ean_busca = dialog.get_valor()
            if ean_busca:
                # Busca por EAN (busca parcial)
                produtos = [p for p in self.dados if ean_busca in str(p.ea or "")]

                if produtos:
                    self.tabela_produtos.setRowCount(len(produtos))
                    self._preencher_tabela_produtos(produtos)
                    self._busca_especifica_ativa = True
                    self.estado_filtros.atualizar()

                    # Seleciona o primeiro resultado
                    self.tabela_produtos.selectRow(0)
                    self.tabela_produtos.setFocus()
                else:
                    self._mostrar_aviso(
                        f"Nenhum produto encontrado com EAN: {ean_busca}"
                    )

    def _buscar_por_referencia(self):
        """Abre diálogo para buscar por Referência (F5)"""
        dialog = BuscaEspecificaDialog(
            "Buscar por Referência", "Digite a referência do produto..."
        )

        if dialog.exec():
            ref_busca = dialog.get_valor()
            if ref_busca:
                # Busca por referência (busca parcial, case-insensitive)
                ref_busca_lower = ref_busca.lower()
                produtos = [
                    p
                    for p in self.dados
                    if ref_busca_lower in str(p.referencia or "").lower()
                ]

                if produtos:
                    self.tabela_produtos.setRowCount(len(produtos))
                    self._preencher_tabela_produtos(produtos)
                    self._busca_especifica_ativa = True
                    self.estado_filtros.atualizar()

                    # Seleciona o primeiro resultado
                    self.tabela_produtos.selectRow(0)
                    self.tabela_produtos.setFocus()
                else:
                    self._mostrar_aviso(
                        f"Nenhum produto encontrado com referência: {ref_busca}"
                    )

    # ========== MÉTODOS DE AÇÕES ==========

    def _novo_produto(self):
        """Abre dialog para novo produto"""
        dialog = ProdutoDialog()
        if dialog.exec():
            # Salvar estado antes de recarregar
            self._salvar_estado_selecao()
            self._carregar_produtos()
            self._mostrar_sucesso("Produto cadastrado com sucesso!")

    def _get_produto_selecionado(self):
        """Obtém o produto selecionado na tabela"""
        row = self.tabela_produtos.currentRow()
        if row == -1:
            return None
        try:
            item = self.tabela_produtos.item(row, 0)
            if item is None:
                return None
            produto_id = int(item.text())
            return Produto.buscar_por_id(produto_id)
        except (ValueError, AttributeError):
            return None

    def _editar_produto(self):
        """Edita o produto selecionado"""
        produto = self._get_produto_selecionado()
        if not produto:
            self._mostrar_aviso("Selecione um produto para editar")
            return

        # Salvar estado atual antes de abrir o diálogo
        self._salvar_estado_selecao()

        dialog = ProdutoDialog(produto)
        if dialog.exec():
            self._carregar_produtos()
            self._mostrar_sucesso("Produto atualizado com sucesso!")

    def _atualizar_acoes(self):
        """Habilita as ações conforme o produto selecionado."""
        produto = registro_selecionado(self.tabela_produtos, self.dados)
        habilitar(produto is not None, self.btn_editar)
        definir_ativacao(
            self.btn_ativacao, None if produto is None else produto.ativo, "produto"
        )

    def _alternar_ativacao(self):
        """Inativa ou reativa o produto selecionado, conforme a situação atual."""
        produto = registro_selecionado(self.tabela_produtos, self.dados)
        if produto is not None and not produto.ativo:
            self._reativar_produto()
        else:
            self._inativar_produto()

    def _inativar_produto(self):
        """Inativa o produto selecionado com validações de negócio"""
        produto = self._get_produto_selecionado()
        if not produto:
            self._mostrar_aviso("Selecione um produto para inativar")
            return

        # Salvar estado atual antes de processar
        self._salvar_estado_selecao()

        # Verifica se o produto pode ser inativado
        verificacao = produto.pode_ser_inativado()

        if not verificacao["pode"]:
            # Mostra os motivos pelos quais não pode ser inativado
            motivos_texto = "\n• ".join(verificacao["motivos"])
            self._mostrar_aviso(
                f"O produto '{produto.nome}' não pode ser inativado pelos seguintes motivos:\n\n"
                f"• {motivos_texto}\n\n"
                "Para inativar este produto, você deve:\n"
                "• Zerar o estoque (se houver)\n"
                "• Finalizar ou cancelar pedidos que o contenham\n"
                "• Finalizar ou cancelar condicionais que o contenham"
            )
            return

        # Se chegou até aqui, pode ser inativado
        if self._confirmar_inativacao(produto):
            try:
                produto.inativar()
                self._carregar_produtos()
                self._mostrar_sucesso("Produto inativado com sucesso!")
            except Exception as e:
                registrar_excecao(
                    __name__,
                    "Exception handled in ProdutoView._inativar_produto in views/produto_view.py",
                )
                self._mostrar_erro("Erro ao inativar produto", str(e))

    def _reativar_produto(self):
        """Reativa o produto selecionado"""
        produto = self._get_produto_selecionado()
        if not produto:
            self._mostrar_aviso("Selecione um produto para reativar")
            return

        # Salvar estado atual antes de processar
        self._salvar_estado_selecao()

        try:
            produto.ativo = True
            produto.salvar()
            self._carregar_produtos()
            self._mostrar_sucesso("Produto reativado com sucesso!")
        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in ProdutoView._reativar_produto in views/produto_view.py",
            )
            self._mostrar_erro("Erro ao reativar produto", str(e))

    def _confirmar_inativacao(self, produto):
        """Confirma a inativação do produto com informações detalhadas"""
        from PyQt6.QtWidgets import QMessageBox

        # Verifica novamente para mostrar informações na confirmação
        verificacao = produto.pode_ser_inativado()

        if verificacao["pode"]:
            mensagem = (
                f"Tem certeza que deseja inativar o produto:\n\n"
                f"Nome: {produto.nome}\n"
                f"Estoque: {produto.estoque}\n"
                f"Preço de Venda: R$ {produto.preco_venda:.2f}\n\n"
                "O produto ficará inativo mas seus dados serão preservados."
            )
        else:
            # Isso não deveria acontecer, mas é uma segurança extra
            motivos_texto = "\n• ".join(verificacao["motivos"])
            mensagem = (
                f"ATENÇÃO: Este produto não pode ser inativado!\n\n"
                f"Motivos:\n• {motivos_texto}\n\n"
                "Deseja continuar mesmo assim? (NÃO RECOMENDADO)"
            )

        resposta = QMessageBox.question(
            self,
            "Confirmar Inativação",
            mensagem,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return resposta == QMessageBox.StandardButton.Yes

    def _exportar_produtos(self):
        """Abre diálogo para selecionar filtros e exporta relatório"""
        dialog = RelatorioProdutoDialog(self)
        if dialog.exec():
            filtros = dialog.get_filtros()
            self._gerar_relatorio_com_filtros(filtros)

    def _gerar_relatorio_com_filtros(self, filtros):
        """Gera relatório com base nos filtros selecionados"""
        try:
            filename = PrintProduto.gerar_relatorio_com_filtros(
                filtros=filtros, pasta_destino="relatorios"
            )

            if filename:
                self._abrir_arquivo(filename)
                self._mostrar_sucesso("Relatório gerado com sucesso!")
            else:
                self._mostrar_aviso("Não foi possível gerar o relatório")

        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in ProdutoView._gerar_relatorio_com_filtros in views/produto_view.py",
            )
            self._mostrar_erro(
                "Erro na Exportação", f"Erro ao exportar produtos:\n{e!s}"
            )

    def _abrir_arquivo(self, filename):
        """Abre arquivo gerado"""
        try:
            if os.name == "nt":
                os.startfile(filename)
            elif os.name == "posix":
                subprocess.run(
                    ["open" if sys.platform == "darwin" else "xdg-open", filename],
                    check=False,
                )
        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in ProdutoView._abrir_arquivo in views/produto_view.py",
            )
            self._mostrar_aviso(f"Não foi possível abrir automaticamente:\n{e}")

    def _mostrar_menu_contexto(self, pos):
        """Menu contextual"""
        menu = QMenu()

        editar_action = QAction("Editar", self)
        exportar_action = QAction("Exportar Lista", self)

        editar_action.triggered.connect(self._editar_produto)
        exportar_action.triggered.connect(self._exportar_produtos)

        menu.addAction(editar_action)
        menu.addAction(exportar_action)

        produto = self._get_produto_selecionado()
        if produto:
            if produto.ativo:
                inativar_action = QAction("Inativar", self)
                inativar_action.triggered.connect(self._inativar_produto)
                menu.addAction(inativar_action)
            else:
                reativar_action = QAction("Reativar", self)
                reativar_action.triggered.connect(self._reativar_produto)
                menu.addAction(reativar_action)

        menu.exec(self.tabela_produtos.mapToGlobal(pos))

    # ========== MÉTODOS DE INTERFACE ==========

    def _mostrar_erro(self, titulo, mensagem):
        """Mostra mensagem de erro"""
        QMessageBox.critical(self, titulo, mensagem)

    def _mostrar_aviso(self, mensagem):
        """Mostra mensagem de aviso"""
        QMessageBox.warning(self, "Aviso", mensagem)

    def _mostrar_sucesso(self, mensagem):
        """Mostra mensagem de sucesso"""
        QMessageBox.information(self, "Sucesso", mensagem)

    # ========== MÉTODOS PÚBLICOS PARA COMPATIBILIDADE ==========

    def carregar_dados(self):
        """Método público para compatibilidade com código existente"""
        self._carregar_produtos()

    def filtrar_produtos(self):
        """Método público para compatibilidade com código existente"""
        self._filtrar_produtos()

    def novo_registro(self):
        """Método público para compatibilidade com código existente"""
        self._novo_produto()

    def editar_registro(self):
        """Método público para compatibilidade com código existente"""
        self._editar_produto()

    def inativar_registro(self):
        """Método público para compatibilidade com código existente"""
        self._inativar_produto()

    def reativar_registro(self):
        """Método público para compatibilidade com código existente"""
        self._reativar_produto()

    def exportar_produtos(self):
        """Método público para compatibilidade com código existente"""
        self._exportar_produtos()

    def toggle_mostrar_inativos(self):
        """Alterna a caixa Mostrar inativos (atalho F11)."""
        self.chk_inativos.toggle()

    def _definir_mostrar_inativos(self, mostrar: bool):
        self.mostrar_inativos = mostrar
        self._carregar_produtos()

    def keyPressEvent(self, event):
        """Manipula eventos de teclado - atalhos funcionam em qualquer lugar"""
        key = event.key()

        if key == Qt.Key.Key_F11:
            self.toggle_mostrar_inativos()
            event.accept()
        elif key == Qt.Key.Key_F3:
            self._buscar_por_id()
            event.accept()
        elif key == Qt.Key.Key_F4:
            self._buscar_por_ean()
            event.accept()
        elif key == Qt.Key.Key_F5:
            self._buscar_por_referencia()
            event.accept()
        elif key == Qt.Key.Key_Escape:
            # ESC limpa o campo de busca
            if self.busca_edit.text():
                self.busca_edit.clear()
                self.busca_edit.setFocus()
                event.accept()
            else:
                super().keyPressEvent(event)
        else:
            super().keyPressEvent(event)
