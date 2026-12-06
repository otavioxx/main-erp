"""Componentes de CondicionalDialog."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,  # NOVO: Importado para layout em grid
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,  # NOVO: Para controle de tamanho
    QTableWidget,
    QVBoxLayout,
)

from mainerp.data.models.condicional import Condicional
from mainerp.ui.formulario import CampoData
from mainerp.ui.mixins.component_mixin import ComponentMixin
from mainerp.ui.tabela import (
    LARGURA_COLUNA_CODIGO,
    LARGURA_COLUNA_COR,
    fixar_altura_linhas,
)

__all__ = ["_CondicionalDialogLayout"]


class _CondicionalDialogLayout(ComponentMixin):
    def _init_ui(self):
        """Inicializa interface usando classes CSS semânticas"""
        self.setWindowTitle(
            "Editar Condicional" if self.condicional_id else "Nova Condicional"
        )

        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        # Header
        self._criar_header(layout)

        # ========== LAYOUT MODIFICADO: Cliente + Data lado a lado com Entrada Rápida ==========
        # Criar um layout horizontal para os dois frames
        cliente_entrada_layout = QHBoxLayout()
        cliente_entrada_layout.setSpacing(12)

        # Frame do cliente + data (lado esquerdo) - OCUPA 40% DO ESPAÇO
        self._criar_secao_cliente_data(cliente_entrada_layout, 40)

        # Frame de entrada rápida (lado direito) - OCUPA 60% DO ESPAÇO
        self._criar_frame_entrada_rapida(cliente_entrada_layout, 60)

        # Adicionar o layout horizontal ao layout principal
        layout.addLayout(cliente_entrada_layout)
        # ========== FIM DA MODIFICAÇÃO ==========

        # Tabela de produtos (agora com mais espaço vertical)
        self._criar_secao_produtos(layout)

        # Resumo financeiro
        self._criar_resumo_financeiro(layout)

        # Botões de ação
        self._criar_botoes_acao(layout)

        self.setLayout(layout)
        self._configurar_atalhos()

    def _criar_header(self, layout):
        """Cria cabeçalho da dialog"""
        header_frame = QFrame()
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(0, 0, 0, 0)

        titulo = QLabel(
            "Editar Condicional" if self.condicional_id else "Nova Condicional"
        )
        titulo.setProperty("class", "title")
        header_layout.addWidget(titulo)
        header_layout.addStretch()

        # Indicador de modificações não salvas
        self.label_modificacoes = QLabel("")
        self.label_modificacoes.setProperty("class", "warning")
        self.label_modificacoes.setVisible(False)
        header_layout.addWidget(self.label_modificacoes)

        layout.addWidget(header_frame)

    def _criar_secao_cliente_data(self, parent_layout, percentual=40):
        """Cria seção combinada de cliente e data de devolução"""
        grupo_cliente_data = QGroupBox("Informações da Condicional")

        # Configurar tamanho mínimo e altura fixa
        grupo_cliente_data.setMinimumWidth(250)
        grupo_cliente_data.setFixedHeight(130)  # Altura fixa igual à entrada rápida

        main_layout = QVBoxLayout()  # Mudou para VBox para melhor organização
        main_layout.setContentsMargins(8, 12, 8, 12)
        main_layout.setSpacing(10)

        # Seção do cliente
        cliente_header = QHBoxLayout()
        cliente_header.addWidget(QLabel("Cliente:"))
        cliente_atalho = QLabel("F2 - Selecionar")
        cliente_atalho.setProperty("class", "muted")
        cliente_header.addWidget(cliente_atalho)
        cliente_header.addStretch()
        main_layout.addLayout(cliente_header)

        # Label do cliente selecionado (com quebra de linha)
        self.label_cliente = QLabel("Não selecionado")
        self.label_cliente.setWordWrap(True)
        main_layout.addWidget(self.label_cliente)

        # Separador visual
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        separator.setMaximumHeight(1)
        main_layout.addWidget(separator)

        # Seção da data
        data_layout = QHBoxLayout()
        data_layout.addWidget(QLabel("Data prevista:"))

        self.date_devolucao = CampoData()
        data_futura = Condicional.calcular_data_padrao_devolucao(
            self.data_condicional
        ).strftime("%d/%m/%Y")
        self.date_devolucao.setText(data_futura)
        self.date_devolucao.setMaximumWidth(100)
        self.date_devolucao.textChanged.connect(self._marcar_como_modificado)
        data_layout.addWidget(self.date_devolucao)
        data_layout.addStretch()

        main_layout.addLayout(data_layout)
        main_layout.addStretch()

        grupo_cliente_data.setLayout(main_layout)
        parent_layout.addWidget(grupo_cliente_data)

    def _criar_frame_entrada_rapida(self, parent_layout, percentual=60):
        """Cria frame para entrada rápida de produtos"""
        grupo_entrada = QGroupBox("Entrada Rápida de Produto")

        # Configurar tamanho mínimo e altura fixa
        grupo_entrada.setMinimumWidth(350)
        grupo_entrada.setFixedHeight(130)  # Altura fixa igual à seção cliente

        entrada_layout = QVBoxLayout()
        entrada_layout.setContentsMargins(8, 12, 8, 12)
        entrada_layout.setSpacing(8)

        # Campos de entrada em grid para melhor organização
        campos_grid = QGridLayout()
        campos_grid.setHorizontalSpacing(10)
        campos_grid.setVerticalSpacing(5)

        # Linha 0: Labels
        campos_grid.addWidget(QLabel("Código:"), 0, 0)
        campos_grid.addWidget(QLabel("Quantidade:"), 0, 1)
        campos_grid.addWidget(QLabel("Valor de Venda:"), 0, 2)

        # Linha 1: Campos de entrada
        self.entry_codigo = QLineEdit()
        self.entry_codigo.setPlaceholderText("ID do produto")
        campos_grid.addWidget(self.entry_codigo, 1, 0)

        self.entry_quantidade = QLineEdit()
        self.entry_quantidade.setPlaceholderText("1")
        self.entry_quantidade.setText("1")
        campos_grid.addWidget(self.entry_quantidade, 1, 1)

        self.entry_valor = QLineEdit()
        self.entry_valor.setPlaceholderText("R$ 0,00")
        campos_grid.addWidget(self.entry_valor, 1, 2)

        # Configurar expansão das colunas do grid
        campos_grid.setColumnStretch(0, 1)  # Código
        campos_grid.setColumnStretch(1, 1)  # Quantidade
        campos_grid.setColumnStretch(2, 2)  # Valor (maior)

        entrada_layout.addLayout(campos_grid)

        # Label para mostrar produto encontrado
        self.label_produto_encontrado = QLabel("")
        self.label_produto_encontrado.setProperty("class", "muted")
        self.label_produto_encontrado.setWordWrap(True)
        entrada_layout.addWidget(self.label_produto_encontrado)

        # Conectar eventos
        self.entry_codigo.returnPressed.connect(self._processar_enter_codigo)
        self.entry_codigo.textChanged.connect(self._buscar_produto_por_codigo)
        self.entry_codigo.textChanged.connect(self._marcar_como_modificado)

        self.entry_quantidade.returnPressed.connect(self._processar_enter_quantidade)
        self.entry_quantidade.textChanged.connect(self._marcar_como_modificado)

        self.entry_valor.returnPressed.connect(self._processar_enter_valor)
        self.entry_valor.textChanged.connect(self._marcar_como_modificado)

        grupo_entrada.setLayout(entrada_layout)
        parent_layout.addWidget(grupo_entrada)

    def _criar_secao_produtos(self, layout):
        """Cria seção da tabela de produtos - AGORA COM MAIS ESPAÇO"""
        grupo_produtos = QGroupBox("Produtos da Condicional")

        # Fazer este grupo ocupar mais espaço vertical
        grupo_produtos.setSizePolicy(
            QSizePolicy.Policy.Expanding,  # Horizontal
            QSizePolicy.Policy.Expanding,  # Vertical
        )

        produtos_layout = QVBoxLayout()
        produtos_layout.setContentsMargins(8, 12, 8, 12)

        # Header com atalhos
        produtos_header = QHBoxLayout()
        produtos_header.addWidget(QLabel("Itens:"))

        produto_atalho = QLabel("F3 - Adicionar | F4 - Observação | Delete - Remover")
        produto_atalho.setProperty("class", "muted")
        produtos_header.addWidget(produto_atalho)
        produtos_header.addStretch()
        produtos_layout.addLayout(produtos_header)

        # Configurar tabela
        self._criar_tabela_produtos()
        produtos_layout.addWidget(self.tabela_produtos)

        grupo_produtos.setLayout(produtos_layout)
        layout.addWidget(grupo_produtos, 1)  # Stretch=1 para ocupar espaço extra

    def _criar_tabela_produtos(self):
        """Configura tabela de produtos - VERSÃO COM ALTURA FIXA"""
        self.tabela_produtos = QTableWidget()
        # Tab passa ao próximo controle (as setas movem a seleção)
        self.tabela_produtos.setTabKeyNavigation(False)
        self.tabela_produtos.setColumnCount(8)
        self.tabela_produtos.setHorizontalHeaderLabels(
            [
                "Código",
                "Descrição",
                "Cor",
                "Tamanho",
                "Referência",
                "Qtde",
                "Preço unit.",
                "Total",
            ]
        )

        # Configurar colunas
        header = self.tabela_produtos.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # Código
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Nome
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)  # Cor
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)  # Tamanho
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)  # Referência
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)  # Preço
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)  # Qtd
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)  # Subtotal

        # Larguras das colunas
        self.tabela_produtos.setColumnWidth(0, LARGURA_COLUNA_CODIGO)
        self.tabela_produtos.setColumnWidth(2, LARGURA_COLUNA_COR)  # Cor
        self.tabela_produtos.setColumnWidth(3, 70)  # Tamanho
        self.tabela_produtos.setColumnWidth(4, 100)  # Referência
        self.tabela_produtos.setColumnWidth(5, 60)  # Qtde
        self.tabela_produtos.setColumnWidth(6, 90)  # Preço unit.
        self.tabela_produtos.setColumnWidth(7, 90)  # Total

        # Configurar VERTICAL HEADER para altura fixa
        fixar_altura_linhas(self.tabela_produtos, 22)

        # Configurações gerais
        self.tabela_produtos.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.tabela_produtos.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.tabela_produtos.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_produtos.setAlternatingRowColors(True)
        self.tabela_produtos.setSortingEnabled(False)

        self.setup_scroll_navigation(
            tabela=self.tabela_produtos,
            scroll_sensibilidade=1,
            auto_select_first=True,
        )

    def _criar_resumo_financeiro(self, layout):
        """Cria resumo financeiro"""
        grupo_resumo = QGroupBox("Resumo Financeiro")

        resumo_layout = QHBoxLayout()
        resumo_layout.setContentsMargins(12, 12, 12, 12)
        resumo_layout.setSpacing(20)
        # Rótulo ao lado do valor, numa linha: sobra altura para a tabela de itens
        # (em 150% no Windows ela mostrava só quatro linhas).

        # Subtotal
        subtotal_layout = QHBoxLayout()
        subtotal_label = QLabel("Subtotal:")
        subtotal_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        subtotal_layout.addWidget(subtotal_label)

        self.label_subtotal = QLabel("R$ 0,00")
        self.label_subtotal.setAlignment(Qt.AlignmentFlag.AlignRight)
        subtotal_layout.addWidget(self.label_subtotal)
        # Resumo à direita, sob as colunas de valor da tabela
        resumo_layout.addStretch()
        resumo_layout.addLayout(subtotal_layout)

        # Desconto
        desconto_layout = QHBoxLayout()
        desconto_label = QLabel("Desconto Aplicado:")
        desconto_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        desconto_layout.addWidget(desconto_label)

        self.label_desconto_aplicado = QLabel("R$ 0,00")
        self.label_desconto_aplicado.setAlignment(Qt.AlignmentFlag.AlignRight)
        desconto_layout.addWidget(self.label_desconto_aplicado)
        resumo_layout.addLayout(desconto_layout)

        # Total
        total_layout = QHBoxLayout()
        total_label = QLabel("Total Final:")
        total_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        total_layout.addWidget(total_label)

        self.label_total_final = QLabel("R$ 0,00")
        self.label_total_final.setProperty("class", "valor-total")
        self.label_total_final.setAlignment(Qt.AlignmentFlag.AlignRight)
        total_layout.addWidget(self.label_total_final)
        resumo_layout.addLayout(total_layout)

        grupo_resumo.setLayout(resumo_layout)
        layout.addWidget(grupo_resumo)

    def _criar_botoes_acao(self, layout):
        """Cria botões de ação com classes CSS semânticas"""
        buttons_layout = QHBoxLayout()

        # Botão salvar
        self.btn_salvar = QPushButton("F5 - Salvar Condicional")
        self.btn_salvar.setProperty("class", "primary")
        self.btn_salvar.setEnabled(False)
        self.btn_salvar.clicked.connect(self._salvar_condicional)
        self.btn_salvar.setAutoDefault(False)
        self.btn_salvar.setDefault(False)
        buttons_layout.addWidget(self.btn_salvar)

        # Botão desconto
        self.btn_desconto = QPushButton("F10 - Aplicar Desconto")
        # Ação do fluxo, não aviso: neutro como as outras (amarelo é só atenção).
        self.btn_desconto.setProperty("class", "secondary")
        self.btn_desconto.setAutoDefault(False)
        self.btn_desconto.clicked.connect(self._aplicar_desconto)
        buttons_layout.addWidget(self.btn_desconto)

        buttons_layout.addStretch()

        # Botão cancelar
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("class", "secondary")
        btn_cancelar.setAutoDefault(False)
        btn_cancelar.clicked.connect(self._cancelar_condicional)
        buttons_layout.addWidget(btn_cancelar)

        layout.addLayout(buttons_layout)
