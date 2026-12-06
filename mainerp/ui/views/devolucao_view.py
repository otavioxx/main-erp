"""Listagem das devoluções registradas."""

from datetime import datetime, timedelta

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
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
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.exceptions import ErroERP
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.money import de_centavos
from mainerp.domain.utils.helpers import formatar_data, formatar_moeda, validar_data
from mainerp.reports.print_devolucao import PrintDevolucao
from mainerp.reports.print_relat_devolucao import PrintRelatDevolucao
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
    habilitar,
    linha_selecionada,
)
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.tabela import configurar_interacao_listagem, fixar_altura_linhas
from mainerp.ui.table_items import NumericTableWidgetItem, chave_alfabetica

FORMATO_DATA = "%d/%m/%Y"


class DevolucaoView(TableScrollNavigationMixin, QWidget):
    """Consulta das devoluções e reimpressão dos comprovantes."""

    def __init__(self):
        super().__init__()
        self.dados: list[tuple] = []
        self._busca_especifica_ativa = False
        self._numero_buscado: int | None = None
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela,
            self.busca_cliente,
            saidas=[
                Acao(self.btn_imprimir, "printer", "Ctrl+P", "Imprimir comprovante"),
                Acao(self.btn_relatorio, "file-text", dica="Relatório de devoluções"),
            ],
        )
        acompanhar_selecao(self.tabela, self._atualizar_acoes)
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "Nº da devolução",
            "F3",
            "Buscar devolução pelo número",
            "Digite o número da devolução...",
            self._buscar_por_numero,
        )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [self.busca_cliente, self.data_inicio, self.data_fim],
            lambda: self._busca_especifica_ativa,
        )
        self.carregar_dados()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        header = QHBoxLayout()
        titulo = QLabel("Devoluções")
        titulo.setProperty("class", "title")
        header.addWidget(titulo)
        header.addStretch()
        ajuda = QLabel("Para registrar uma devolução, use Devolver em Vendas.")
        ajuda.setProperty("class", "muted")
        header.addWidget(ajuda)
        layout.addLayout(header)

        filtros = criar_barra(NOME_BARRA_FILTROS)
        filtros_layout = QHBoxLayout(filtros)
        filtros_layout.setContentsMargins(8, 8, 8, 8)
        filtros_layout.setSpacing(10)
        self.busca_cliente = QLineEdit()
        self.busca_cliente.setPlaceholderText("Buscar por nome do cliente...")
        self.busca_cliente.setMinimumWidth(220)
        self.busca_cliente.setMaximumWidth(300)
        self.busca_cliente.textChanged.connect(self._preencher_tabela)
        filtros_layout.addWidget(self.busca_cliente)
        filtros_layout.addStretch()
        filtros_layout.addWidget(QLabel("Período de:"))
        self.data_inicio = CampoData()
        self.data_inicio.setMaximumWidth(100)
        filtros_layout.addWidget(self.data_inicio)
        filtros_layout.addWidget(QLabel("até:"))
        self.data_fim = CampoData()
        self.data_fim.setMaximumWidth(100)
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
        acoes_layout = QHBoxLayout(acoes)
        acoes_layout.setContentsMargins(8, 8, 8, 8)
        acoes_layout.setSpacing(8)
        self.btn_imprimir = QPushButton("Imprimir")
        self.btn_imprimir.clicked.connect(self._imprimir_comprovante)
        self.btn_relatorio = QPushButton("Relatório")
        self.btn_relatorio.clicked.connect(self._gerar_relatorio)
        layout.addWidget(acoes)

        container = QFrame()
        container.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Raised)
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        self.tabela = QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(
            ["Nº", "Data", "Cliente", "Venda", "Valor", "Ressarcimento"]
        )
        cabecalho = self.tabela.horizontalHeader()
        if cabecalho is not None:
            cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            cabecalho.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for coluna, largura in ((0, 60), (1, 100), (3, 70), (4, 110), (5, 130)):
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
        try:
            self.dados = Devolucao.listar(inicio, fim)
        except Exception as erro:
            registrar_excecao(__name__, "Erro ao carregar devoluções")
            QMessageBox.critical(self, "Erro ao carregar devoluções", str(erro))
            return
        self._preencher_tabela()

    def _preencher_tabela(self):
        """Mostra as devoluções carregadas, filtradas pelo nome do cliente.

        Sem parâmetros: também é o slot de ``textChanged`` da busca.
        """
        self._busca_especifica_ativa = False
        self._numero_buscado = None
        atualizar_limpar_filtros(self)
        busca = chave_alfabetica(self.busca_cliente.text().strip())
        self._exibir_linhas(
            [linha for linha in self.dados if busca in chave_alfabetica(linha[3])]
        )

    def _exibir_linhas(self, linhas: list[tuple]):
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
                QTableWidgetItem(cliente or "Cliente não informado"),
                QTableWidgetItem(str(venda_id)),
                QTableWidgetItem(formatar_moeda(float(de_centavos(valor or 0)))),
                QTableWidgetItem(forma or "-"),
            ]
            for coluna, celula in enumerate(celulas):
                if coluna != 2:
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabela.setItem(indice, coluna, celula)

    def _buscar_por_numero(self, valor: str):
        """Mostra a devolução com o número informado (F3), de qualquer período."""
        try:
            numero = int(valor)
        except ValueError:
            QMessageBox.warning(
                self, "Aviso", "Número inválido. Digite apenas números."
            )
            return
        if not any(linha[0] == numero for linha in Devolucao.listar(None, None)):
            QMessageBox.warning(
                self, "Aviso", f"Nenhuma devolução encontrada com o número {valor}."
            )
            return
        # Limpa nome e período para que a lista carregada inclua a devolução.
        self.busca_cliente.clear()
        self.data_inicio.clear()
        self.data_fim.clear()
        self._exibir_linhas([linha for linha in self.dados if linha[0] == numero])
        self._busca_especifica_ativa = True
        self._numero_buscado = numero
        self.estado_filtros.atualizar()
        self.tabela.setFocus()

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
        mostrar_pdf(self, filename, "Comprovante de devolução")

    def _gerar_relatorio(self):
        """Relatório das devoluções com os filtros da tela (ou o número do F3)."""
        for campo in (self.data_inicio, self.data_fim):
            texto = campo.text().strip()
            if texto and not validar_data(texto):
                QMessageBox.warning(
                    self, "Aviso", "Corrija o período antes de gerar o relatório."
                )
                campo.setFocus()
                return
        filename = PrintRelatDevolucao.gerar_relatorio(
            self.data_inicio.text().strip(),
            self.data_fim.text().strip(),
            self.busca_cliente.text(),
            self._numero_buscado,
            "relatorios",
        )
        mostrar_pdf(self, filename, "Relatório de devoluções")
