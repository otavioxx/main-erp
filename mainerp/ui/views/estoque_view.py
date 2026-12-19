"""Tela Estoque: abas Movimentações (com o ajuste de estoque) e Inventário."""

from collections.abc import Callable
from datetime import date, timedelta

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.data.models.movimentacao_estoque import (
    TIPOS,
    MovimentacaoEstoque,
    MovimentacaoProduto,
)
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.helpers import converter_data_string, data_br, data_hora_br
from mainerp.reports.padrao_pdf import descrever_periodo
from mainerp.reports.print_estoque import PrintEstoque
from mainerp.ui.dialogs.ajuste_estoque_dialog import AjusteEstoqueDialog
from mainerp.ui.dialogs.produto_selection_dialog import ProdutoSelectionDialog
from mainerp.ui.dialogs.visualizador_pdf import mostrar_pdf
from mainerp.ui.formulario import DICA_DATA_INVALIDA, CampoData, marcar_campo_invalido
from mainerp.ui.listagem_modelo import (
    NOME_BARRA_ACOES,
    NOME_BARRA_FILTROS,
    Acao,
    EstadoFiltros,
    acompanhar_selecao,
    adicionar_busca_especifica,
    atualizar_limpar_filtros,
    configurar_modelo,
    criar_barra,
    filtrar_por_nome,
)
from mainerp.ui.tabela import (
    LARGURA_COLUNA_CODIGO,
    LARGURA_COLUNA_COR,
    LARGURA_MINIMA_DESCRICAO,
    LARGURA_MINIMA_ENCOLHIVEL,
    ajustar_coluna_principal,
    configurar_interacao_listagem,
    fixar_altura_linhas,
)
from mainerp.ui.views.inventario_view import InventarioView

DIAS_PERIODO_PADRAO = 30
FORMATO_DATA = "%d/%m/%Y"
LARGURA_DATA = 88
TODOS, ENTRADAS, SAIDAS = "Todos", "Entradas", "Saídas"
COLUNAS = (
    ("Data", 110),
    ("Código", LARGURA_COLUNA_CODIGO),
    ("Descrição", LARGURA_MINIMA_DESCRICAO),
    ("Cor", LARGURA_COLUNA_COR),
    ("Tamanho", 70),
    ("Tipo", 135),
    ("Qtde", 50),
    ("Saldo", 50),
    ("Origem", 260),
)


class EstoqueView(QWidget):
    """Título e abas; a aba aberta recebe o foco da tela."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)
        titulo = QLabel("Estoque")
        titulo.setProperty("class", "title")
        layout.addWidget(titulo)
        self.movimentacoes = MovimentacoesView()
        self.inventario = InventarioView()
        self.abas = QTabWidget()
        self.abas.addTab(self.movimentacoes, "Movimentações")
        self.abas.addTab(self.inventario, "Inventário")
        self.abas.currentChanged.connect(self._trocar_aba)
        layout.addWidget(self.abas)
        self.setFocusProxy(self.movimentacoes)

    def _trocar_aba(self, _indice: int) -> None:
        self.setFocusProxy(self.abas.currentWidget())
        self.carregar_dados()

    def carregar_dados(self) -> None:
        """Atualiza a aba aberta."""
        if self.abas.currentWidget() is self.inventario:
            self.inventario.carregar_dados()
        else:
            self.movimentacoes.carregar_dados()


class MovimentacoesView(QWidget):
    """Consulta das movimentações, com filtros, e ajuste de qualquer produto."""

    def __init__(self) -> None:
        super().__init__()
        self.dados: list[MovimentacaoProduto] = []
        self._exibidas: list[MovimentacaoProduto] = []
        self._produto_buscado = ""
        self._busca_especifica_ativa = False
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela,
            self.busca_produto,
            acoes=[
                Acao(
                    self.btn_ajustar,
                    "plus",
                    "Ctrl+N",
                    "Registrar entrada, saída ou contagem de um produto",
                ),
            ],
            saidas=[
                Acao(
                    self.btn_relatorio,
                    "file-text",
                    dica="Relatório das movimentações exibidas",
                ),
            ],
        )
        self.label_totais = QLabel()
        self.label_totais.setProperty("class", "muted")
        self.acoes_layout.insertWidget(
            self.acoes_layout.indexOf(self.btn_relatorio), self.label_totais
        )
        acompanhar_selecao(self.tabela, lambda: None)
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "Código",
            "F3",
            "Buscar produto por código",
            "Digite o código do produto...",
            self._buscar_por_codigo,
        )
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "EAN",
            "F4",
            "Buscar produto por EAN",
            "Digite o código EAN...",
            self._buscar_por_ean,
        )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [self.busca_produto, self.combo_tipo, self.data_inicio, self.data_fim],
            lambda: self._busca_especifica_ativa,
        )
        self.carregar_dados()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(8, 8, 8, 8)

        filtros = criar_barra(NOME_BARRA_FILTROS)
        filtros_layout = QHBoxLayout(filtros)
        filtros_layout.setContentsMargins(8, 8, 8, 8)
        filtros_layout.setSpacing(10)
        self.busca_produto = QLineEdit()
        self.busca_produto.setPlaceholderText("Buscar por nome do produto...")
        self.busca_produto.setMinimumWidth(160)
        self.busca_produto.setMaximumWidth(300)
        self.busca_produto.textChanged.connect(self._preencher_tabela)
        filtros_layout.addWidget(self.busca_produto)
        filtros_layout.addWidget(QLabel("Tipo:"))
        self.combo_tipo = QComboBox()
        self.combo_tipo.addItems([TODOS, ENTRADAS, SAIDAS, *TIPOS.values()])
        self.combo_tipo.currentIndexChanged.connect(self._preencher_tabela)
        filtros_layout.addWidget(self.combo_tipo)
        filtros_layout.addStretch()
        filtros_layout.addWidget(QLabel("Período de:"))
        self.data_inicio = CampoData()
        self.data_inicio.setFixedWidth(LARGURA_DATA)
        filtros_layout.addWidget(self.data_inicio)
        filtros_layout.addWidget(QLabel("até:"))
        self.data_fim = CampoData()
        self.data_fim.setFixedWidth(LARGURA_DATA)
        filtros_layout.addWidget(self.data_fim)
        self._definir_periodo_padrao()
        self.data_inicio.textChanged.connect(self.carregar_dados)
        self.data_fim.textChanged.connect(self.carregar_dados)
        filtros_layout.addStretch()
        self.btn_limpar = QPushButton("Limpar filtros")
        self.btn_limpar.setProperty("class", "secondary")
        self.btn_limpar.clicked.connect(self._limpar_filtros)
        filtros_layout.addWidget(self.btn_limpar)
        layout.addWidget(filtros)

        acoes = criar_barra(NOME_BARRA_ACOES)
        self.acoes_layout = QHBoxLayout(acoes)
        self.acoes_layout.setContentsMargins(8, 8, 8, 8)
        self.acoes_layout.setSpacing(8)
        self.btn_ajustar = QPushButton("Ajustar estoque…")
        self.btn_ajustar.clicked.connect(self._ajustar_estoque)
        self.btn_relatorio = QPushButton("Relatório")
        self.btn_relatorio.clicked.connect(self._gerar_relatorio)
        layout.addWidget(acoes)

        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels([nome for nome, _ in COLUNAS])
        titulos = self.tabela.horizontalHeader()
        if titulos is not None:
            titulos.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for coluna, (_, largura) in enumerate(COLUNAS):
            self.tabela.setColumnWidth(coluna, largura)
        fixar_altura_linhas(self.tabela)
        configurar_interacao_listagem(self.tabela, ordenar=False)
        ajustar_coluna_principal(
            self.tabela,
            2,
            minimo=LARGURA_MINIMA_DESCRICAO,
            # Em 1280 px de largura (1920 em 150%), todas as colunas ficam visíveis.
            minimos={3: LARGURA_MINIMA_ENCOLHIVEL, 8: 125},
        )
        layout.addWidget(self.tabela)

    def _definir_periodo_padrao(self) -> None:
        hoje = date.today()
        self.data_inicio.setText(data_br(hoje - timedelta(days=DIAS_PERIODO_PADRAO)))
        self.data_fim.setText(data_br(hoje))

    def carregar_dados(self) -> None:
        """Consulta as movimentações do período informado."""
        datas: list[date | None] = []
        for campo in (self.data_inicio, self.data_fim):
            texto = campo.text().strip()
            data = converter_data_string(texto, FORMATO_DATA) if texto else None
            if texto and data is None:
                marcar_campo_invalido(campo, DICA_DATA_INVALIDA)
                return
            marcar_campo_invalido(campo, None)
            datas.append(data)
        try:
            self.dados = MovimentacaoEstoque.listar_periodo(*datas)
        except Exception as erro:
            registrar_excecao(__name__, "Erro ao carregar movimentações de estoque")
            QMessageBox.critical(self, "Erro ao carregar movimentações", str(erro))
            return
        self._preencher_tabela()

    def _filtro_tipo(self) -> Callable[[MovimentacaoProduto], bool]:
        escolhido = self.combo_tipo.currentText()
        if escolhido == ENTRADAS:
            return lambda mov: mov.quantidade > 0
        if escolhido == SAIDAS:
            return lambda mov: mov.quantidade < 0
        return lambda mov: escolhido in (TODOS, TIPOS.get(mov.tipo))

    def _preencher_tabela(self) -> None:
        """Mostra as movimentações carregadas, filtradas por produto e tipo.

        Sem parâmetros: também é o slot dos sinais dos filtros.
        """
        self._busca_especifica_ativa = False
        atualizar_limpar_filtros(self)
        self._exibir(
            list(
                filter(
                    self._filtro_tipo(),
                    filtrar_por_nome(self.dados, self.busca_produto.text()),
                )
            )
        )

    def _exibir(self, movimentacoes: list[MovimentacaoProduto]) -> None:
        self._exibidas = movimentacoes
        self.tabela.setRowCount(len(movimentacoes))
        centro = Qt.AlignmentFlag.AlignCenter
        direita = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        for linha, mov in enumerate(movimentacoes):
            celulas = (
                (data_hora_br(mov.data_hora), centro),
                (str(mov.produto_id), centro),
                (mov.nome, None),
                (mov.cor, None),
                (mov.tamanho, centro),
                (TIPOS.get(mov.tipo, mov.tipo), None),
                (f"{mov.quantidade:+d}", direita),
                (str(mov.saldo), direita),
                (mov.origem, None),
            )
            for coluna, (texto, alinhamento) in enumerate(celulas):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                if alinhamento is not None:
                    item.setTextAlignment(alinhamento)
                self.tabela.setItem(linha, coluna, item)
        entradas = sum(m.quantidade for m in movimentacoes if m.quantidade > 0)
        saidas = -sum(m.quantidade for m in movimentacoes if m.quantidade < 0)
        self.label_totais.setText(f"Entradas: {entradas}   ·   Saídas: {saidas}")

    def _buscar_por_codigo(self, valor: str) -> None:
        """Movimentações do produto com o código (F3), de qualquer período."""
        if not valor.isdecimal():
            QMessageBox.warning(
                self, "Aviso", "Código inválido. Digite apenas números."
            )
            return
        produto = Produto.buscar_por_id(int(valor))
        self._exibir_produtos([produto] if produto else [], f"código {valor}")

    def _buscar_por_ean(self, valor: str) -> None:
        """Movimentações do produto com o EAN (F4), de qualquer período."""
        self._exibir_produtos(Produto.buscar_por_ea(valor), f"EAN {valor}")

    def _exibir_produtos(self, produtos: list[Produto], busca: str) -> None:
        if not produtos:
            QMessageBox.warning(
                self, "Aviso", f"Nenhum produto encontrado com o {busca}."
            )
            return
        # Limpa os filtros para que a lista carregada tenha todo o histórico.
        self.busca_produto.clear()
        self.combo_tipo.setCurrentIndex(0)
        self.data_inicio.clear()
        self.data_fim.clear()
        ids = {produto.id for produto in produtos}
        self._exibir([mov for mov in self.dados if mov.produto_id in ids])
        self._busca_especifica_ativa = True
        self._produto_buscado = busca[0].upper() + busca[1:]
        self.estado_filtros.atualizar()
        self.tabela.setFocus()

    def _limpar_filtros(self) -> None:
        self.busca_produto.clear()
        self.combo_tipo.setCurrentIndex(0)
        self._definir_periodo_padrao()
        self.carregar_dados()

    def _gerar_relatorio(self) -> None:
        """PDF das movimentações exibidas, com os filtros da tela."""
        inicio, fim = (
            campo.text().strip() for campo in (self.data_inicio, self.data_fim)
        )
        for campo, texto in ((self.data_inicio, inicio), (self.data_fim, fim)):
            if texto and converter_data_string(texto, FORMATO_DATA) is None:
                QMessageBox.warning(
                    self, "Aviso", "Corrija o período antes de gerar o relatório."
                )
                campo.setFocus()
                return
        produto = (
            self._produto_buscado
            if self._busca_especifica_ativa
            else self.busca_produto.text().strip()
        )
        caminho = PrintEstoque.movimentacoes(
            self._exibidas,
            descrever_periodo(inicio, fim),
            [
                ("Produto", produto or TODOS),
                ("Tipo", self.combo_tipo.currentText()),
            ],
        )
        mostrar_pdf(self, caminho, "Movimentações de estoque")

    def _ajustar_estoque(self) -> None:
        """Escolhe o produto e abre o ajuste, que é gravado ao confirmar."""
        selecao = ProdutoSelectionDialog(self)
        if not selecao.exec():
            return
        produto = selecao.get_produto_selecionado()
        if produto is None:
            return
        if AjusteEstoqueDialog(produto, self).exec():
            self.carregar_dados()
