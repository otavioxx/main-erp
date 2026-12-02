"""
View de Pedidos - Otimizada com correções de ordenação e layout reorganizado - CORRIGIDO para nova estrutura
"""

import logging
from datetime import datetime, timedelta

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QComboBox,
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

from mainerp.data.models.pedido import Pedido
from mainerp.domain.utils.export_utils import ExportUtils
from mainerp.domain.utils.helpers import (
    criar_pasta_se_nao_existir,
    formatar_data,
    formatar_moeda,
    validar_data,
)
from mainerp.domain.utils.pedido_utils import PedidoUtils
from mainerp.reports.print_pedido import PrintPedido
from mainerp.reports.print_relat_pedido import PrintRelatPedido
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.formulario import DICA_DATA_INVALIDA, marcar_campo_invalido
from mainerp.ui.listagem_modelo import (
    ATALHO_DESTRUTIVO,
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
    registro_selecionado,
)
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.styles import cores_ativas
from mainerp.ui.tabela import configurar_listagem_padrao
from mainerp.ui.table_items import NumericTableWidgetItem, chave_alfabetica

logger = logging.getLogger(__name__)


class PedidoView(TableScrollNavigationMixin, QWidget):
    """View de gestão de pedidos otimizada - CORRIGIDA para nova estrutura"""

    def __init__(self):
        super().__init__()
        self.btn_novo_pedido: QPushButton
        self.btn_receber: QPushButton
        self.btn_editar: QPushButton
        self.btn_cancelar: QPushButton
        self.btn_imprimir: QPushButton
        self.btn_exportar: QPushButton
        self.fornecedor_filtro = None
        self._busca_especifica_ativa = False
        self.dados = []
        criar_pasta_se_nao_existir("relatorios")
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela_pedidos,
            self.busca_fornecedor,
            acoes=[
                Acao(self.btn_novo_pedido, "plus", "Ctrl+N"),
                Acao(self.btn_editar, "pencil", "Ctrl+E", "Editar pedido"),
                Acao(self.btn_receber, "package-check", dica="Receber pedido"),
            ],
            destrutivas=[Acao(self.btn_cancelar, "circle-x", ATALHO_DESTRUTIVO)],
            saidas=[
                Acao(self.btn_imprimir, "printer", "Ctrl+P", "Imprimir pedido"),
                Acao(self.btn_exportar, "file-text", dica="Relatório de pedidos"),
            ],
        )
        acompanhar_selecao(self.tabela_pedidos, self._atualizar_acoes)
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "Nº do pedido",
            "F3",
            "Buscar pedido pelo número",
            "Digite o número do pedido...",
            self._buscar_por_numero,
        )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [
                self.busca_fornecedor,
                self.combo_status,
                self.data_inicio,
                self.data_fim,
            ],
            lambda: self.fornecedor_filtro is not None or self._busca_especifica_ativa,
        )
        self._carregar_dados()

    def _init_ui(self):
        """Inicializa interface otimizada"""
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        # Header
        self._criar_header(layout)

        # Filtros
        self._criar_grupo_filtros(layout)

        # Ações
        self._criar_grupo_acoes(layout)

        # Tabela
        self._criar_grupo_pedidos(layout)

        self.setLayout(layout)

    def _criar_header(self, layout):
        """Cria cabeçalho"""
        header_frame = QFrame()
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        titulo = QLabel("Pedidos")
        titulo.setProperty("class", "title")
        header_layout.addWidget(titulo)

        # Label informativo sobre filtros
        header_layout.addStretch()

        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)

    def _criar_grupo_filtros(self, layout):
        """Cria grupo de filtros similar ao VendaView"""
        grupo_filtros = criar_barra(NOME_BARRA_FILTROS)

        filtro_layout = QHBoxLayout()
        filtro_layout.setContentsMargins(8, 8, 8, 8)
        filtro_layout.setSpacing(10)

        # Busca por fornecedor (lado esquerdo)
        self.busca_fornecedor = QLineEdit()
        self.busca_fornecedor.setPlaceholderText("Buscar por nome do fornecedor...")
        self.busca_fornecedor.setMinimumWidth(250)
        self.busca_fornecedor.setMaximumWidth(300)
        self.busca_fornecedor.textChanged.connect(self._filtrar_pedidos)
        filtro_layout.addWidget(self.busca_fornecedor)

        # ComboBox de status (após busca de fornecedor)
        filtro_layout.addWidget(QLabel("Status:"))

        self.combo_status = QComboBox()
        self.combo_status.addItems(["Todos", "Pendentes", "Recebidos", "Cancelados"])
        self.combo_status.setCurrentText("Todos")
        self.combo_status.setMaximumWidth(120)
        self.combo_status.currentTextChanged.connect(self._recarregar_filtros)
        filtro_layout.addWidget(self.combo_status)

        filtro_layout.addStretch()

        # Filtros de data (centro)
        self._criar_filtros_data_centralizados(filtro_layout)

        filtro_layout.addStretch()

        # Botão limpar (direita)
        self.btn_limpar = QPushButton("Limpar filtros")
        self.btn_limpar.setProperty("class", "secondary")
        self.btn_limpar.clicked.connect(self._limpar_filtros)
        filtro_layout.addWidget(self.btn_limpar)

        grupo_filtros.setLayout(filtro_layout)
        layout.addWidget(grupo_filtros)

    def _criar_filtros_data_centralizados(self, layout):
        """Cria os campos de filtro por data centralizados"""
        layout.addWidget(QLabel("Período de:"))

        self.data_inicio = QLineEdit()
        self.data_inicio.setPlaceholderText("DD/MM/AAAA")
        self.data_inicio.setMaximumWidth(100)
        self.data_inicio.setText(
            (datetime.now() - timedelta(days=30)).strftime("%d/%m/%Y")
        )
        self.data_inicio.textChanged.connect(self._recarregar_filtros)
        layout.addWidget(self.data_inicio)

        layout.addWidget(QLabel("até:"))

        self.data_fim = QLineEdit()
        self.data_fim.setPlaceholderText("DD/MM/AAAA")
        self.data_fim.setMaximumWidth(100)
        self.data_fim.setText(datetime.now().strftime("%d/%m/%Y"))
        self.data_fim.textChanged.connect(self._recarregar_filtros)
        layout.addWidget(self.data_fim)

    def _criar_grupo_acoes(self, layout):
        """Cria os botões; a barra é montada por configurar_modelo."""
        grupo_acoes = criar_barra(NOME_BARRA_ACOES)

        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(8, 8, 8, 8)
        btn_layout.setSpacing(8)

        self.btn_novo_pedido = QPushButton("Novo Pedido")
        self.btn_novo_pedido.clicked.connect(self._abrir_novo_pedido)
        self.btn_editar = QPushButton("Editar")
        self.btn_editar.clicked.connect(self._editar_pedido)
        self.btn_receber = QPushButton("Receber")
        self.btn_receber.clicked.connect(self._receber_pedido)
        self.btn_cancelar = QPushButton("Cancelar Pedido")
        self.btn_cancelar.clicked.connect(self._cancelar_pedido)
        self.btn_imprimir = QPushButton("Imprimir")
        self.btn_imprimir.clicked.connect(self._imprimir_pedido)
        self.btn_exportar = QPushButton("Relatório")
        self.btn_exportar.clicked.connect(self._exportar_pedidos)

        grupo_acoes.setLayout(btn_layout)
        layout.addWidget(grupo_acoes)

    def _criar_grupo_pedidos(self, layout):
        """Cria grupo da tabela de pedidos"""
        # Frame container
        container = QFrame()
        container.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Raised)

        # Layout principal
        container_layout = QVBoxLayout()
        container_layout.setContentsMargins(0, 0, 0, 0)

        # Tabela
        self._criar_tabela_pedidos()  # Este método deve criar self.tabela_pedidos
        container_layout.addWidget(self.tabela_pedidos)

        container.setLayout(container_layout)
        layout.addWidget(container)

    def _criar_tabela_pedidos(self):
        """Configura tabela de pedidos - VERSÃO COM ALTURA FIXA"""
        self.tabela_pedidos = QTableWidget()
        self.tabela_pedidos.setColumnCount(8)  # AUMENTADO para incluir desconto
        self.tabela_pedidos.setHorizontalHeaderLabels(
            [
                "ID",
                "Fornecedor",
                "Data Pedido",
                "Status",
                "Recebimento",
                "Desconto",
                "Frete",
                "Total",
            ]
        )

        # Configuração das colunas
        header = self.tabela_pedidos.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # ID
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Fornecedor
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)  # Data
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)  # Status
            header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)  # Recebimento
            header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)  # Desconto
            header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)  # Frete
            header.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)  # Total

        # LARGURAS AJUSTADAS para incluir desconto
        larguras = [50, 150, 100, 90, 100, 80, 70, 80]
        for i, largura in enumerate(larguras):
            if largura > 0:  # Aplica apenas larguras positivas
                self.tabela_pedidos.setColumnWidth(i, largura)

        configurar_listagem_padrao(self.tabela_pedidos)

        self.setup_scroll_navigation(
            tabela=self.tabela_pedidos,
            scroll_sensibilidade=1,  # 1 linha por scroll (padrão)
            auto_select_first=True,  # Seleciona primeira linha automaticamente
        )

    # ========== MÉTODOS DE DADOS ==========

    def _get_status_selecionado(self):
        """Retorna status selecionado"""
        status_selecionado = self.combo_status.currentText()
        if status_selecionado == "Todos":
            return None
        elif status_selecionado == "Pendentes":
            return "pendente"
        elif status_selecionado == "Recebidos":
            return "recebido"
        elif status_selecionado == "Cancelados":
            return "cancelado"
        return None

    def _buscar_pedidos_com_estrutura_correta(
        self, data_inicio_str=None, data_fim_str=None, fornecedor_id=None, status=None
    ):
        """Normaliza datas da interface e delega a consulta ao model Pedido."""
        try:
            data_inicio_str = data_inicio_str or None
            data_fim_str = data_fim_str or None
            if data_inicio_str:
                try:
                    data_inicio_str = datetime.strptime(
                        data_inicio_str, "%d/%m/%Y"
                    ).strftime("%Y-%m-%d")
                except ValueError:
                    data_inicio_str = None

            if data_fim_str:
                try:
                    data_fim_str = datetime.strptime(data_fim_str, "%d/%m/%Y").strftime(
                        "%Y-%m-%d"
                    )
                except ValueError:
                    data_fim_str = None

            return Pedido.buscar_para_listagem(
                data_inicio_str, data_fim_str, fornecedor_id, status
            )

        except Exception:
            logger.exception("Erro ao buscar pedidos")
            return []

    def _carregar_dados(
        self, data_inicio_str=None, data_fim_str=None, fornecedor_id=None, status=None
    ):
        """Carrega dados na tabela - MÉTODO ATUALIZADO"""
        if not hasattr(self, "tabela_pedidos"):
            return

        try:
            # Se não foram passados parâmetros, usa os valores dos filtros
            if data_inicio_str is None:
                data_inicio_str = self.data_inicio.text().strip()
            if data_fim_str is None:
                data_fim_str = self.data_fim.text().strip()
            if status is None:
                status = self._get_status_selecionado()

            # CORREÇÃO: Usar novo método que busca com estrutura explícita
            self.dados = self._buscar_pedidos_com_estrutura_correta(
                data_inicio_str, data_fim_str, fornecedor_id, status
            )

            self._filtrar_pedidos()

        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Erro ao carregar pedidos: {e!s}")

    def _recarregar_filtros(self):
        """Reconsulta o banco quando datas ou status mudam."""
        data_inicio = self.data_inicio.text().strip()
        data_fim = self.data_fim.text().strip()

        if data_inicio and not validar_data(data_inicio):
            marcar_campo_invalido(self.data_inicio, DICA_DATA_INVALIDA)
            return
        marcar_campo_invalido(self.data_inicio, None)

        if data_fim and not validar_data(data_fim):
            marcar_campo_invalido(self.data_fim, DICA_DATA_INVALIDA)
            return
        marcar_campo_invalido(self.data_fim, None)

        self._carregar_dados(
            data_inicio,
            data_fim,
            self.fornecedor_filtro.id if self.fornecedor_filtro is not None else None,
            self._get_status_selecionado(),
        )

    def _filtrar_pedidos(self):
        """CORREÇÃO: Filtra pedidos com validação - sempre usa dados originais"""
        self._busca_especifica_ativa = False
        atualizar_limpar_filtros(self)
        data_inicio_str = self.data_inicio.text().strip()
        data_fim_str = self.data_fim.text().strip()
        fornecedor_nome = self.busca_fornecedor.text().strip()
        status_selecionado = self.combo_status.currentText()

        # Validação visual
        if data_inicio_str and not validar_data(data_inicio_str):
            marcar_campo_invalido(self.data_inicio, DICA_DATA_INVALIDA)
            return
        else:
            marcar_campo_invalido(self.data_inicio, None)

        if data_fim_str and not validar_data(data_fim_str):
            marcar_campo_invalido(self.data_fim, DICA_DATA_INVALIDA)
            return
        else:
            marcar_campo_invalido(self.data_fim, None)

        # CORREÇÃO: Aplicar filtros sempre nos dados originais
        dados_filtrados = self.dados.copy()  # Partir sempre dos dados originais

        # Filtro por status
        if status_selecionado != "Todos":
            status_map = {
                "Pendentes": "pendente",
                "Recebidos": "recebido",
                "Cancelados": "cancelado",
            }
            status_filtro = status_map.get(status_selecionado, "")
            dados_filtrados = [
                p for p in dados_filtrados if str(p[7]).lower() == status_filtro
            ]

        # Filtro por nome do fornecedor na busca local
        # CORREÇÃO: Usar índice 9 para nome do fornecedor
        if fornecedor_nome:
            dados_filtrados = [
                p
                for p in dados_filtrados
                if chave_alfabetica(fornecedor_nome)
                in chave_alfabetica(str(p[9]) if len(p) > 9 and p[9] else "")
            ]

        self.tabela_pedidos.setRowCount(len(dados_filtrados))
        self._preencher_linha_tabela(dados_filtrados)

    def _buscar_por_numero(self, valor: str):
        """Mostra o pedido com o número informado (F3), de qualquer período."""
        try:
            numero = int(valor)
        except ValueError:
            QMessageBox.warning(
                self, "Aviso", "Número inválido. Digite apenas números."
            )
            return
        todos = Pedido.buscar_para_listagem(None, None, None, None)
        if not any(p[0] == numero for p in todos):
            QMessageBox.warning(
                self, "Aviso", f"Nenhum pedido encontrado com o número {valor}."
            )
            return
        # Limpa nome, status e período para que a lista carregada inclua o pedido.
        self.busca_fornecedor.clear()
        self.fornecedor_filtro = None
        self.combo_status.setCurrentText("Todos")
        self.data_inicio.clear()
        self.data_fim.clear()
        encontrados = [p for p in self.dados if p[0] == numero]
        self.tabela_pedidos.setRowCount(len(encontrados))
        self._preencher_linha_tabela(encontrados)
        self._busca_especifica_ativa = True
        self.estado_filtros.atualizar()
        self.tabela_pedidos.setFocus()

    def _preencher_linha_tabela(self, pedidos):
        """CORREÇÃO: Preenche tabela com NOVA ESTRUTURA incluindo desconto"""

        # CORREÇÃO: Desabilitar ordenação durante preenchimento
        self.tabela_pedidos.setSortingEnabled(False)

        for row, pedido in enumerate(pedidos):
            # ESTRUTURA CORRIGIDA:
            # 0=id, 1=fornecedor_id, 2=data_pedido, 3=data_recebimento, 4=valor_total,
            # 5=valor_frete, 6=observacao, 7=status, 8=desconto, 9=fornecedor_nome

            # CORREÇÃO: ID usando NumericTableWidgetItem para ordenação numérica
            item_id = NumericTableWidgetItem(str(pedido[0]))
            item_id.setData(
                Qt.ItemDataRole.UserRole, pedido[0]
            )  # Armazenar valor numérico
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_pedidos.setItem(row, 0, item_id)

            # CORREÇÃO: Fornecedor - agora no índice 9
            fornecedor_nome = (
                str(pedido[9])
                if len(pedido) > 9 and pedido[9]
                else "Fornecedor não informado"
            )
            self.tabela_pedidos.setItem(row, 1, QTableWidgetItem(fornecedor_nome))

            # Data Pedido
            data_pedido = QTableWidgetItem(
                formatar_data(pedido[2], "%Y-%m-%d", "%d/%m/%Y")
            )
            data_pedido.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_pedidos.setItem(row, 2, data_pedido)

            # Status com cores - índice 7
            self._preencher_status(row, pedido[7])

            # Data Recebimento - índice 3
            data_recebimento = (
                formatar_data(pedido[3], "%Y-%m-%d", "%d/%m/%Y") if pedido[3] else "-"
            )
            data_recebimento_item = QTableWidgetItem(data_recebimento)
            data_recebimento_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_pedidos.setItem(row, 4, data_recebimento_item)

            # NOVO: Desconto - índice 8
            desconto_valor = float(pedido[8]) if len(pedido) > 8 and pedido[8] else 0
            desconto_item = NumericTableWidgetItem(
                formatar_moeda(desconto_valor) if desconto_valor > 0 else "-"
            )
            desconto_item.setData(Qt.ItemDataRole.UserRole, desconto_valor)
            desconto_item.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            # Destacar desconto em vermelho se houver
            if desconto_valor > 0:
                desconto_item.setForeground(QBrush(QColor(cores_ativas().danger_text)))
            self.tabela_pedidos.setItem(row, 5, desconto_item)

            # CORREÇÃO: Frete - índice 5
            frete_valor = float(pedido[5]) if pedido[5] else 0
            frete_item = NumericTableWidgetItem(
                formatar_moeda(frete_valor) if frete_valor > 0 else "-"
            )
            frete_item.setData(
                Qt.ItemDataRole.UserRole, frete_valor
            )  # Valor numérico para ordenação
            frete_item.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_pedidos.setItem(row, 6, frete_item)

            # CORREÇÃO: Total - índice 4
            total_valor = float(pedido[4]) if pedido[4] else 0
            total_item = NumericTableWidgetItem(formatar_moeda(total_valor))
            total_item.setData(
                Qt.ItemDataRole.UserRole, total_valor
            )  # Valor numérico para ordenação
            total_item.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            self.tabela_pedidos.setItem(row, 7, total_item)

        # CORREÇÃO: Reabilitar ordenação após preenchimento
        self.tabela_pedidos.setSortingEnabled(True)

        # CORREÇÃO: Ordenar por ID em ordem decrescente por padrão
        self.tabela_pedidos.sortItems(0, Qt.SortOrder.DescendingOrder)

    def _preencher_status(self, row, status):
        """Preenche status com cores"""
        status_str = (
            str(status) if status is not None else "pendente"
        )  # CORREÇÃO: Garantir que seja string
        status_item = QTableWidgetItem(status_str.capitalize())
        status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        # Cores baseadas no status
        if status_str.lower() == "pendente":
            status_item.setForeground(QBrush(QColor(cores_ativas().warning_text)))
        elif status_str.lower() == "recebido":
            status_item.setForeground(QBrush(QColor(cores_ativas().success_text)))
        elif status_str.lower() == "cancelado":
            status_item.setForeground(QBrush(QColor(cores_ativas().danger_text)))

        self.tabela_pedidos.setItem(row, 3, status_item)

    def _limpar_filtros(self):
        """Limpa todos os filtros"""
        self.data_inicio.setText(
            (datetime.now() - timedelta(days=30)).strftime("%d/%m/%Y")
        )
        self.data_fim.setText(datetime.now().strftime("%d/%m/%Y"))
        self.busca_fornecedor.clear()
        marcar_campo_invalido(self.data_inicio, None)
        marcar_campo_invalido(self.data_fim, None)
        self.fornecedor_filtro = None
        self.combo_status.setCurrentText("Todos")
        self._carregar_dados()

    # ========== MÉTODOS DE AÇÃO ==========

    def _selecionar_fornecedor(self):
        """Abre dialog de seleção de fornecedor"""
        from mainerp.ui.dialogs.fornecedor_selection_dialog import (
            FornecedorSelectionDialog,
        )

        dialog = FornecedorSelectionDialog(self)
        if dialog.exec():
            fornecedor = dialog.get_fornecedor_selecionado()
            if fornecedor:
                self.fornecedor_filtro = fornecedor
                self.busca_fornecedor.setText(fornecedor.nome)
                self._filtrar_pedidos()

    def _atualizar_acoes(self):
        """Habilita as ações conforme o pedido selecionado e sua situação."""
        pedido = registro_selecionado(
            self.tabela_pedidos, self.dados, lambda registro: registro[0]
        )
        status = str(pedido[7]).lower() if pedido is not None else ""
        habilitar(pedido is not None, self.btn_imprimir)
        habilitar(status == "pendente", self.btn_editar)
        habilitar(
            pedido is not None and status not in ("recebido", "cancelado"),
            self.btn_receber,
            self.btn_cancelar,
        )

    def _get_pedido_selecionado(self):
        """Obtém pedido selecionado"""
        row = self.tabela_pedidos.currentRow()
        if row == -1:
            return None
        try:
            item = self.tabela_pedidos.item(row, 0)
            if item is None:
                return None
            pedido_id = int(item.text())
            from mainerp.data.models.pedido import Pedido

            return Pedido.buscar_por_id(pedido_id)
        except (ValueError, AttributeError):
            return None

    def _abrir_novo_pedido(self):
        """Abre dialog de novo pedido"""
        dialog = PedidoDialog(self)
        dialog.pedido_realizado.connect(self._carregar_dados)
        dialog.exec()

    def _receber_pedido(self):
        """Recebe pedido selecionado"""
        pedido = self._get_pedido_selecionado()
        if not pedido:
            QMessageBox.warning(self, "Aviso", "Selecione um pedido para receber")
            return

        if pedido.status == "recebido":
            QMessageBox.warning(self, "Aviso", "Este pedido já foi recebido")
            return

        if pedido.status == "cancelado":
            QMessageBox.warning(
                self, "Aviso", "Não é possível receber um pedido cancelado"
            )
            return

        pedido_id = pedido.id
        if not isinstance(pedido_id, int):
            QMessageBox.warning(self, "Aviso", "ID do pedido inválido")
            return

        if self._confirmar_recebimento(pedido):
            try:
                PedidoUtils.receber_pedido(pedido_id)
                self._carregar_dados()
                QMessageBox.information(self, "Sucesso", "Pedido recebido!")
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Erro ao receber pedido: {e!s}")

    def _confirmar_recebimento(self, pedido):
        """Confirma recebimento do pedido"""
        resposta = QMessageBox.question(
            self,
            "Confirmar Recebimento",
            f"Marcar pedido #{pedido.id} como recebido?\n"
            f"Fornecedor: {pedido.obter_fornecedor().nome if pedido.obter_fornecedor() else 'N/A'}\n"
            f"Total: {formatar_moeda(pedido.valor_total)}\n\n"
            "Esta ação irá atualizar o estoque dos produtos. "
            "Os preços do produto não serão alterados.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return resposta == QMessageBox.StandardButton.Yes

    def _editar_pedido(self):
        """Edita pedido selecionado"""
        pedido = self._get_pedido_selecionado()
        if not pedido:
            QMessageBox.warning(self, "Aviso", "Selecione um pedido para editar")
            return

        if pedido.status != "pendente":
            QMessageBox.warning(
                self,
                "Aviso",
                f"Só é possível editar pedidos pendentes.\nStatus atual: {pedido.status.capitalize()}",
            )
            return

        dialog = PedidoDialog(self, pedido=pedido)
        dialog.pedido_realizado.connect(self._carregar_dados)
        dialog.exec()

    def _cancelar_pedido(self):
        """Cancela pedido selecionado"""
        pedido = self._get_pedido_selecionado()
        if not pedido:
            QMessageBox.warning(self, "Aviso", "Selecione um pedido para cancelar")
            return

        if pedido.status == "recebido":
            QMessageBox.warning(
                self, "Aviso", "Não é possível cancelar um pedido já recebido"
            )
            return

        if pedido.status == "cancelado":
            QMessageBox.warning(self, "Aviso", "Este pedido já está cancelado")
            return

        if self._confirmar_cancelamento(pedido):
            try:
                pedido_id = pedido.id
                if not isinstance(pedido_id, int):
                    QMessageBox.warning(
                        self, "Aviso", "Pedido inválido para cancelamento"
                    )
                    return

                PedidoUtils.cancelar_pedido(pedido_id)
                self._carregar_dados()
                QMessageBox.information(self, "Sucesso", "Pedido cancelado!")
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Erro ao cancelar pedido: {e!s}")

    def _confirmar_cancelamento(self, pedido):
        """Confirma cancelamento do pedido"""
        resposta = QMessageBox.question(
            self,
            "Confirmar Cancelamento",
            f"Cancelar pedido #{pedido.id}?\n"
            f"Fornecedor: {pedido.obter_fornecedor().nome if pedido.obter_fornecedor() else 'N/A'}\n"
            f"Total: {formatar_moeda(pedido.valor_total)}\n\n"
            "Esta ação não pode ser desfeita!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return resposta == QMessageBox.StandardButton.Yes

    def _exportar_pedidos(self):
        """Exporta relatório de pedidos"""
        try:
            data_inicio = self.data_inicio.text().strip()
            data_fim = self.data_fim.text().strip()
            fornecedor_id = (
                self.fornecedor_filtro.id if self.fornecedor_filtro else None
            )
            status = self._get_status_selecionado()

            if data_inicio and not validar_data(data_inicio):
                QMessageBox.warning(self, "Aviso", "Data inicial inválida")
                return
            if data_fim and not validar_data(data_fim):
                QMessageBox.warning(self, "Aviso", "Data final inválida")
                return

            filename = PrintRelatPedido.gerar_relatorio_por_periodo(
                data_inicio, data_fim, fornecedor_id, status, "relatorios"
            )

            if filename and ExportUtils.abrir_arquivo(filename):
                QMessageBox.information(
                    self, "Sucesso", f"Relatório exportado:\n{filename}"
                )
            else:
                QMessageBox.warning(
                    self,
                    "Arquivo salvo",
                    f"Arquivo salvo em: {filename}\nNão foi possível abrir automaticamente.",
                )
        except Exception as e:
            QMessageBox.critical(
                self, "Erro na Exportação", f"Erro ao exportar pedidos:\n{e!s}"
            )

    def _imprimir_pedido(self):
        """Imprime pedido selecionado"""
        pedido = self._get_pedido_selecionado()
        if not pedido:
            QMessageBox.warning(self, "Aviso", "Selecione um pedido para imprimir")
            return
        try:
            filename = PrintPedido.gerar_comprovante(pedido.id, "relatorios")
            if filename and ExportUtils.abrir_arquivo(filename):
                QMessageBox.information(
                    self, "Sucesso", f"Comprovante gerado:\n{filename}"
                )
            else:
                QMessageBox.warning(
                    self,
                    "Arquivo salvo",
                    f"Arquivo salvo em: {filename}\nNão foi possível abrir automaticamente.",
                )
        except Exception as e:
            QMessageBox.critical(
                self, "Erro na Impressão", f"Erro ao gerar comprovante:\n{e!s}"
            )

    # ========== MÉTODOS PÚBLICOS PARA COMPATIBILIDADE ==========

    def selecionar_fornecedor(self):
        """Método público para compatibilidade"""
        self._selecionar_fornecedor()

    def carregar_dados(
        self, data_inicio_str=None, data_fim_str=None, fornecedor_id=None, status=None
    ):
        """Método público para compatibilidade"""
        self._carregar_dados(data_inicio_str, data_fim_str, fornecedor_id, status)

    def get_status_selecionado(self):
        """Método público para compatibilidade"""
        return self._get_status_selecionado()

    def filtrar_pedidos(self):
        """Método público para compatibilidade"""
        self._filtrar_pedidos()

    def limpar_filtros(self):
        """Método público para compatibilidade"""
        self._limpar_filtros()

    def abrir_novo_pedido(self):
        """Método público para compatibilidade"""
        self._abrir_novo_pedido()

    def get_pedido_selecionado(self):
        """Método público para compatibilidade"""
        return self._get_pedido_selecionado()

    def receber_pedido(self):
        """Método público para compatibilidade"""
        self._receber_pedido()

    def editar_pedido(self):
        """Método público para compatibilidade"""
        self._editar_pedido()

    def cancelar_pedido(self):
        """Método público para compatibilidade"""
        self._cancelar_pedido()

    def exportar_pedidos(self):
        """Método público para compatibilidade"""
        self._exportar_pedidos()

    def imprimir_pedido(self):
        """Método público para compatibilidade"""
        self._imprimir_pedido()

    def atualizar_tabela(self):
        """Método público para compatibilidade"""
        self._carregar_dados()
