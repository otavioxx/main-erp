"""Componentes de CondicionalDialog."""

from PyQt6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
)

from mainerp.data.models.condicional import Condicional
from mainerp.ui.dialogs.movimento_comum import (
    criar_barra_itens,
    criar_linha_pessoa,
    criar_rodape,
)
from mainerp.ui.formulario import CampoData
from mainerp.ui.listagem_modelo import criar_barra
from mainerp.ui.mixins.component_mixin import ComponentMixin
from mainerp.ui.tabela import (
    LARGURA_COLUNA_CODIGO,
    LARGURA_COLUNA_COR,
    fixar_altura_linhas,
)

__all__ = ["_CondicionalDialogLayout"]


class _CondicionalDialogLayout(ComponentMixin):
    def _init_ui(self):
        """Cliente e devolução, entrada rápida, ações dos itens, tabela e rodapé."""
        self.setWindowTitle(
            "Editar Condicional" if self.condicional_id else "Nova Condicional"
        )

        layout = QVBoxLayout()
        layout.setSpacing(8)
        layout.setContentsMargins(12, 12, 12, 12)

        self._criar_secao_cliente_data(layout)
        self._criar_frame_entrada_rapida(layout)
        self._criar_secao_produtos(layout)
        self._criar_rodape(layout)

        self.setLayout(layout)
        self._configurar_atalhos()

    def _criar_secao_cliente_data(self, layout):
        """Linha do cliente com a devolução prevista à direita.

        A data vem logo depois do código do cliente na ordem do Tab.
        """
        self.linha_cliente = criar_linha_pessoa("Cliente")
        self.label_cliente = self.linha_cliente.nome
        self.linha_cliente.lupa.clicked.connect(self._selecionar_cliente)
        self.linha_cliente.codigo.returnPressed.connect(
            self._buscar_cliente_pelo_codigo
        )

        self.linha_cliente.layout.addWidget(QLabel("Devolução prevista:"))
        self.date_devolucao = CampoData()
        data_futura = Condicional.calcular_data_padrao_devolucao(
            self.data_condicional
        ).strftime("%d/%m/%Y")
        self.date_devolucao.setText(data_futura)
        self.date_devolucao.setFixedWidth(110)
        self.date_devolucao.textChanged.connect(self._marcar_como_modificado)
        self.linha_cliente.layout.addWidget(self.date_devolucao)
        layout.addWidget(self.linha_cliente.barra)

    def _criar_frame_entrada_rapida(self, layout):
        """Linha de entrada rápida: código, quantidade e preço unitário."""
        barra = criar_barra("entrada_rapida")
        entrada_layout = QHBoxLayout(barra)

        entrada_layout.addWidget(QLabel("Produto:"))
        self.entry_codigo = QLineEdit()
        self.entry_codigo.setPlaceholderText("Código")
        self.entry_codigo.setFixedWidth(150)
        entrada_layout.addWidget(self.entry_codigo)

        entrada_layout.addWidget(QLabel("Qtde:"))
        self.entry_quantidade = QLineEdit()
        self.entry_quantidade.setText("1")
        self.entry_quantidade.setFixedWidth(60)
        entrada_layout.addWidget(self.entry_quantidade)

        entrada_layout.addWidget(QLabel("Preço unit.:"))
        self.entry_valor = QLineEdit()
        self.entry_valor.setPlaceholderText("R$ 0,00")
        self.entry_valor.setFixedWidth(110)
        entrada_layout.addWidget(self.entry_valor)

        # Produto encontrado (ou o aviso) ao lado dos campos
        self.label_produto_encontrado = QLabel("")
        self.label_produto_encontrado.setProperty("class", "muted")
        entrada_layout.addWidget(self.label_produto_encontrado, 1)

        self.entry_codigo.returnPressed.connect(self._processar_enter_codigo)
        self.entry_codigo.textChanged.connect(self._buscar_produto_por_codigo)
        self.entry_codigo.textChanged.connect(self._marcar_como_modificado)

        self.entry_quantidade.returnPressed.connect(self._processar_enter_quantidade)
        self.entry_quantidade.textChanged.connect(self._marcar_como_modificado)

        self.entry_valor.returnPressed.connect(self._processar_enter_valor)
        self.entry_valor.textChanged.connect(self._marcar_como_modificado)

        layout.addWidget(barra)

    def _criar_secao_produtos(self, layout):
        """Barra com as ações dos itens e a tabela, que ocupa o espaço livre."""
        self.barra_itens = criar_barra_itens()
        self.barra_itens.adicionar.clicked.connect(self._selecionar_produto)
        self.barra_itens.remover.clicked.connect(self._remover_produto)
        self.barra_itens.observacao.clicked.connect(self._abrir_observacao)
        self.btn_observacao = self.barra_itens.observacao
        layout.addWidget(self.barra_itens.barra)

        self._criar_tabela_produtos()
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

    def _criar_rodape(self, layout):
        """F10 e aviso à esquerda; contagem, totais, F5 e Cancelar à direita."""
        self.btn_desconto = QPushButton("F10 - Aplicar Desconto")
        # Ação do fluxo, não aviso: neutro como as outras (amarelo é só atenção).
        self.btn_desconto.setProperty("class", "secondary")
        self.btn_desconto.setAutoDefault(False)
        self.btn_desconto.clicked.connect(self._aplicar_desconto)

        self.btn_salvar = QPushButton("F5 - Salvar Condicional")
        self.btn_salvar.setProperty("class", "primary")
        self.btn_salvar.setEnabled(False)
        self.btn_salvar.clicked.connect(self._salvar_condicional)
        self.btn_salvar.setAutoDefault(False)
        self.btn_salvar.setDefault(False)

        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("class", "secondary")
        btn_cancelar.setAutoDefault(False)
        btn_cancelar.clicked.connect(self._cancelar_condicional)

        self.label_subtotal = QLabel("R$ 0,00")
        self.label_desconto_aplicado = QLabel("R$ 0,00")
        self.label_total_final = QLabel("R$ 0,00")
        rodape = criar_rodape(
            self.btn_desconto,
            [
                ("Subtotal:", self.label_subtotal),
                ("Desconto:", self.label_desconto_aplicado),
            ],
            self.label_total_final,
            self.btn_salvar,
            btn_cancelar,
        )
        self.label_modificacoes = rodape.modificacoes
        self.label_contagem = rodape.contagem
        layout.addWidget(rodape.widget)
