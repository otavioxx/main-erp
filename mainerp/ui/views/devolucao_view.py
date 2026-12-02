"""Listagem das devoluções registradas."""

from datetime import datetime, timedelta

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.exceptions import ErroERP
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.money import de_centavos
from mainerp.domain.utils.export_utils import ExportUtils
from mainerp.domain.utils.helpers import formatar_data, formatar_moeda, validar_data
from mainerp.reports.print_devolucao import PrintDevolucao
from mainerp.ui.formulario import DICA_DATA_INVALIDA, marcar_campo_invalido
from mainerp.ui.listagem_modelo import (
    Acao,
    acompanhar_selecao,
    configurar_modelo,
    habilitar,
    linha_selecionada,
)
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.tabela import configurar_interacao_listagem, fixar_altura_linhas
from mainerp.ui.table_items import NumericTableWidgetItem

FORMATO_DATA = "%d/%m/%Y"


class DevolucaoView(TableScrollNavigationMixin, QWidget):
    """Consulta das devoluções e reimpressão dos comprovantes."""

    def __init__(self):
        super().__init__()
        self.dados: list[tuple] = []
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela,
            self.busca_cliente,
            saidas=[
                Acao(self.btn_imprimir, "printer", "Ctrl+P", "Imprimir comprovante")
            ],
        )
        acompanhar_selecao(self.tabela, self._atualizar_acoes)
        self.carregar_dados()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        header = QHBoxLayout()
        titulo = QLabel("Gestão de Devoluções")
        titulo.setProperty("class", "title")
        header.addWidget(titulo)
        self.label_info = QLabel()
        self.label_info.setProperty("class", "muted")
        header.addWidget(self.label_info)
        header.addStretch()
        ajuda = QLabel("Para registrar uma devolução, use Devolver em Vendas.")
        ajuda.setProperty("class", "muted")
        header.addWidget(ajuda)
        layout.addLayout(header)

        filtros = QGroupBox("Filtros")
        filtros_layout = QHBoxLayout(filtros)
        filtros_layout.setContentsMargins(8, 12, 8, 12)
        filtros_layout.setSpacing(10)
        self.busca_cliente = QLineEdit()
        self.busca_cliente.setPlaceholderText("Buscar por Nome do cliente...")
        self.busca_cliente.setMaximumWidth(300)
        self.busca_cliente.textChanged.connect(self._preencher_tabela)
        filtros_layout.addWidget(self.busca_cliente)
        filtros_layout.addStretch()
        filtros_layout.addWidget(QLabel("Período de:"))
        self.data_inicio = QLineEdit()
        self.data_inicio.setPlaceholderText("DD/MM/AAAA")
        self.data_inicio.setMaximumWidth(100)
        filtros_layout.addWidget(self.data_inicio)
        filtros_layout.addWidget(QLabel("até:"))
        self.data_fim = QLineEdit()
        self.data_fim.setPlaceholderText("DD/MM/AAAA")
        self.data_fim.setMaximumWidth(100)
        filtros_layout.addWidget(self.data_fim)
        self._definir_periodo_padrao()
        self.data_inicio.textChanged.connect(self.carregar_dados)
        self.data_fim.textChanged.connect(self.carregar_dados)
        filtros_layout.addStretch()
        btn_limpar = QPushButton("Limpar Filtros")
        btn_limpar.setProperty("class", "secondary")
        btn_limpar.clicked.connect(self._limpar_filtros)
        filtros_layout.addWidget(btn_limpar)
        layout.addWidget(filtros)

        acoes = QGroupBox("Ações")
        acoes_layout = QHBoxLayout(acoes)
        acoes_layout.setContentsMargins(8, 12, 8, 12)
        acoes_layout.setSpacing(8)
        self.btn_imprimir = QPushButton("Imprimir")
        self.btn_imprimir.clicked.connect(self._imprimir_comprovante)
        layout.addWidget(acoes)

        container = QFrame()
        container.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Raised)
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        titulo_frame = QFrame()
        titulo_layout = QHBoxLayout(titulo_frame)
        titulo_layout.setContentsMargins(8, 4, 8, 4)
        subtitulo = QLabel("Devoluções")
        subtitulo.setProperty("class", "subtitle")
        titulo_layout.addWidget(subtitulo)
        titulo_layout.addStretch()
        container_layout.addWidget(titulo_frame)
        self.tabela = QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(
            ["ID", "Data", "Venda", "Cliente", "Valor", "Ressarcimento"]
        )
        cabecalho = self.tabela.horizontalHeader()
        if cabecalho is not None:
            cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            cabecalho.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for coluna, largura in ((0, 60), (1, 100), (2, 70), (4, 110), (5, 130)):
            self.tabela.setColumnWidth(coluna, largura)
        vertical = self.tabela.verticalHeader()
        if vertical is not None:
            vertical.setVisible(False)
        fixar_altura_linhas(self.tabela)
        configurar_interacao_listagem(self.tabela, ordenar=False)
        self.setup_scroll_navigation(
            tabela=self.tabela, scroll_sensibilidade=1, auto_select_first=True
        )
        container_layout.addWidget(self.tabela)
        layout.addWidget(container)

    def _definir_periodo_padrao(self):
        hoje = datetime.now()
        self.data_inicio.setText((hoje - timedelta(days=30)).strftime(FORMATO_DATA))
        self.data_fim.setText(hoje.strftime(FORMATO_DATA))

    @staticmethod
    def _converter(texto: str):
        texto = texto.strip()
        if not texto:
            return None
        if not validar_data(texto):
            raise ValueError(texto)
        return datetime.strptime(texto, FORMATO_DATA).date()

    @staticmethod
    def _descrever_periodo(inicio, fim) -> str:
        if inicio and fim:
            return f"({inicio:{FORMATO_DATA}} a {fim:{FORMATO_DATA}})"
        if inicio:
            return f"(A partir de {inicio:{FORMATO_DATA}})"
        if fim:
            return f"(Até {fim:{FORMATO_DATA}})"
        return "(Todas as datas)"

    def carregar_dados(self):
        """Consulta as devoluções do período informado."""
        datas = []
        for campo in (self.data_inicio, self.data_fim):
            try:
                datas.append(self._converter(campo.text()))
            except ValueError:
                marcar_campo_invalido(campo, DICA_DATA_INVALIDA)
                return
            marcar_campo_invalido(campo, None)
        inicio, fim = datas
        self.label_info.setText(self._descrever_periodo(inicio, fim))
        try:
            self.dados = Devolucao.listar(inicio, fim)
        except Exception as erro:
            registrar_excecao(__name__, "Erro ao carregar devoluções")
            QMessageBox.critical(self, "Erro ao carregar devoluções", str(erro))
            return
        self._preencher_tabela()

    def _preencher_tabela(self):
        busca = self.busca_cliente.text().strip().lower()
        linhas = [linha for linha in self.dados if busca in (linha[3] or "").lower()]
        self.tabela.setRowCount(len(linhas))
        for indice, (
            devolucao_id,
            data,
            venda_id,
            cliente,
            valor,
            forma,
        ) in enumerate(linhas):
            item_id = NumericTableWidgetItem(str(devolucao_id))
            item_id.setData(Qt.ItemDataRole.UserRole, devolucao_id)
            celulas = [
                item_id,
                QTableWidgetItem(formatar_data(str(data or "")[:10])),
                QTableWidgetItem(str(venda_id)),
                QTableWidgetItem(cliente or "Cliente não informado"),
                QTableWidgetItem(formatar_moeda(float(de_centavos(valor or 0)))),
                QTableWidgetItem(forma or "-"),
            ]
            for coluna, celula in enumerate(celulas):
                if coluna != 3:
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabela.setItem(indice, coluna, celula)

    def _limpar_filtros(self):
        self.busca_cliente.clear()
        self._definir_periodo_padrao()
        self.carregar_dados()

    def _devolucao_selecionada(self) -> int | None:
        linha = self.tabela.currentRow()
        item = self.tabela.item(linha, 0) if linha >= 0 else None
        return int(item.text()) if item is not None else None

    def _atualizar_acoes(self):
        """Habilita a impressão somente com uma devolução selecionada."""
        habilitar(linha_selecionada(self.tabela) is not None, self.btn_imprimir)

    def _imprimir_comprovante(self):
        devolucao_id = self._devolucao_selecionada()
        if devolucao_id is None:
            QMessageBox.warning(self, "Aviso", "Selecione uma devolução para imprimir.")
            return
        try:
            filename = PrintDevolucao.gerar_comprovante(devolucao_id, "relatorios")
        except ErroERP as erro:
            QMessageBox.critical(self, "Erro na Impressão", str(erro))
            return
        if filename and ExportUtils.abrir_arquivo(filename):
            QMessageBox.information(self, "Sucesso", f"Comprovante gerado:\n{filename}")
        else:
            QMessageBox.warning(
                self,
                "Aviso",
                f"Arquivo salvo em: {filename}\n"
                "Não foi possível abrir automaticamente.",
            )
