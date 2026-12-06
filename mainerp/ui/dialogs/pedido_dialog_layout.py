"""Componentes de PedidoDialog."""

from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
)

from mainerp.ui.dialogs.movimento_comum import (
    criar_barra_itens,
    criar_linha_pessoa,
    criar_rodape,
)
from mainerp.ui.listagem_modelo import ligar_acao_padrao
from mainerp.ui.mixins.component_mixin import ComponentMixin
from mainerp.ui.tabela import (
    LARGURA_COLUNA_CODIGO,
    LARGURA_COLUNA_COR,
    fixar_altura_linhas,
)

__all__ = ["_PedidoDialogLayout"]


class _PedidoDialogLayout(ComponentMixin):
    def _init_ui(self):
        """Fornecedor, entrada rápida, ações dos itens, tabela e rodapé."""
        self.setWindowTitle("Novo Pedido")

        layout = QVBoxLayout()
        layout.setSpacing(8)
        layout.setContentsMargins(12, 12, 12, 12)

        self._criar_secao_fornecedor(layout)
        self._criar_frame_entrada_rapida(layout)
        self._criar_secao_produtos(layout)
        self._criar_rodape(layout)

        self.setLayout(layout)
        self._configurar_atalhos()

    def _criar_secao_fornecedor(self, layout):
        """Código (Enter seleciona), lupa (F2), nome e CNPJ do fornecedor."""
        self.linha_fornecedor = criar_linha_pessoa("Fornecedor")
        self.label_fornecedor = self.linha_fornecedor.nome
        self.linha_fornecedor.lupa.clicked.connect(self._selecionar_fornecedor)
        self.linha_fornecedor.codigo.returnPressed.connect(
            self._buscar_fornecedor_pelo_codigo
        )
        layout.addWidget(self.linha_fornecedor.barra)

    def _criar_secao_produtos(self, layout):
        """Barra com as ações dos itens e a tabela, que ocupa o espaço livre."""
        self.barra_itens = criar_barra_itens()
        self.barra_itens.adicionar.clicked.connect(self._selecionar_produto)
        self.barra_itens.alterar.clicked.connect(self._alterar_quantidade)
        self.barra_itens.remover.clicked.connect(self._remover_produto)
        self.barra_itens.observacao.clicked.connect(self._abrir_observacao)
        self.btn_observacao = self.barra_itens.observacao
        layout.addWidget(self.barra_itens.barra)

        self._criar_tabela_produtos()
        ligar_acao_padrao(self.tabela_produtos, self.barra_itens.alterar)
        layout.addWidget(self.tabela_produtos, 1)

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
                "Custo unit.",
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
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)  # Valor de compra
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)  # Qtd
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)  # Subtotal

        # Definir larguras das colunas
        self.tabela_produtos.setColumnWidth(0, LARGURA_COLUNA_CODIGO)
        self.tabela_produtos.setColumnWidth(2, LARGURA_COLUNA_COR)  # Cor
        self.tabela_produtos.setColumnWidth(3, 70)  # Tamanho
        self.tabela_produtos.setColumnWidth(4, 100)  # Referência
        self.tabela_produtos.setColumnWidth(5, 60)  # Qtde
        self.tabela_produtos.setColumnWidth(6, 90)  # Custo unit.
        self.tabela_produtos.setColumnWidth(7, 90)  # Total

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
        self.tabela_produtos.setSortingEnabled(False)

        self.setup_scroll_navigation(
            tabela=self.tabela_produtos,
            scroll_sensibilidade=1,  # 1 linha por scroll (padrão)
            auto_select_first=True,  # Seleciona primeira linha automaticamente
        )

    def _criar_rodape(self, layout):
        """F10 e aviso à esquerda; contagem, totais, F5 e Cancelar à direita."""
        self.btn_frete_desconto = QPushButton("F10 - Frete e Desconto")
        # Ação do fluxo, não aviso: neutro como as outras (amarelo é só atenção).
        self.btn_frete_desconto.setProperty("class", "secondary")
        self.btn_frete_desconto.setAutoDefault(False)
        self.btn_frete_desconto.clicked.connect(self._definir_frete_desconto)

        self.btn_finalizar = QPushButton("F5 - Salvar Pedido")
        self.btn_finalizar.setProperty("class", "primary")
        self.btn_finalizar.setEnabled(False)
        self.btn_finalizar.clicked.connect(self._finalizar_pedido)
        # Evitar que Enter acione o botão
        self.btn_finalizar.setAutoDefault(False)
        self.btn_finalizar.setDefault(False)

        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("class", "secondary")
        btn_cancelar.setAutoDefault(False)
        btn_cancelar.clicked.connect(self._cancelar_pedido)

        self.label_subtotal = QLabel("R$ 0,00")
        self.label_desconto = QLabel("R$ 0,00")
        self.label_frete = QLabel("R$ 0,00")
        self.label_total = QLabel("R$ 0,00")
        rodape = criar_rodape(
            self.btn_frete_desconto,
            [
                ("Subtotal:", self.label_subtotal),
                ("Desconto:", self.label_desconto),
                ("Frete:", self.label_frete),
            ],
            self.label_total,
            self.btn_finalizar,
            btn_cancelar,
        )
        self.label_modificacoes = rodape.modificacoes
        self.label_contagem = rodape.contagem
        layout.addWidget(rodape.widget)

    def _configurar_atalhos(self):
        """Configura atalhos de teclado"""
        self.shortcut_f2 = QShortcut("F2", self)
        self.shortcut_f2.activated.connect(self._selecionar_fornecedor)

        self.shortcut_f3 = QShortcut("F3", self)
        self.shortcut_f3.activated.connect(self._selecionar_produto)

        self.shortcut_f4 = QShortcut("F4", self)
        self.shortcut_f4.activated.connect(self._abrir_observacao)

        self.shortcut_f5 = QShortcut("F5", self)
        self.shortcut_f5.activated.connect(self._finalizar_pedido)

        self.shortcut_f10 = QShortcut("F10", self)
        self.shortcut_f10.activated.connect(self._definir_frete_desconto)

        self.shortcut_delete = QShortcut(
            QKeySequence(QKeySequence.StandardKey.Delete), self
        )
        self.shortcut_delete.activated.connect(self._remover_produto)
