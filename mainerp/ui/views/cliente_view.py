from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.data.models.cliente import Cliente, DadoInvalido
from mainerp.data.models.duplicata import Duplicata
from mainerp.data.models.vale_troca import ValeTroca
from mainerp.data.money import de_centavos
from mainerp.domain.utils.contatos import formatar_telefone
from mainerp.domain.utils.documentos import formatar_documento
from mainerp.domain.utils.helpers import (
    aplicar_maiuscula_formulario,
    formatar_data,
    formatar_moeda,
)
from mainerp.ui.dialog_geometry import ajustar_dialogo_a_tela
from mainerp.ui.formulario import NavegacaoEnter, configurar_botoes_formulario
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
    definir_ativacao,
    filtrar_por_codigo,
    filtrar_por_digitos,
    habilitar,
    registro_selecionado,
)
from mainerp.ui.mixins.table_scroll_mixin import TableScrollNavigationMixin
from mainerp.ui.styles import cores_ativas
from mainerp.ui.tabela import (
    configurar_interacao_listagem,
    configurar_listagem_padrao,
    fixar_altura_linhas,
)
from mainerp.ui.table_items import (
    NumericTableWidgetItem,
    TextoTableWidgetItem,
    chave_alfabetica,
)


class ClienteDialog(QDialog):
    def __init__(self, parent=None, cliente=None):
        super().__init__(parent)
        self.cliente = cliente or Cliente()
        self._init_ui()
        aplicar_maiuscula_formulario(self)
        self._primeira_exibicao = True

    def showEvent(self, event):
        super().showEvent(event)
        if self._primeira_exibicao:
            self._primeira_exibicao = False
            ajustar_dialogo_a_tela(self)

    def _init_ui(self):
        self.setWindowTitle("Cadastro de Cliente")
        editando = self.cliente.id is not None
        self.setMinimumWidth(900 if editando else 500)
        self.resize(950 if editando else 500, 650)

        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(15, 15, 15, 15)

        area = QScrollArea()
        area.setWidgetResizable(True)
        conteudo = QWidget()
        conteudo_layout = QVBoxLayout(conteudo)
        conteudo_layout.setSpacing(12)
        conteudo_layout.setContentsMargins(0, 0, 0, 0)
        if editando:
            corpo = QHBoxLayout()
            corpo.setSpacing(12)
            corpo.addWidget(self._criar_grupo_em_aberto(), 2)
            corpo.addWidget(area, 3)
            layout.addLayout(corpo)
        else:
            layout.addWidget(area)
        area.setWidget(conteudo)

        exigidos = Cliente.campos_obrigatorios()

        def rotulo(texto: str, campo: str) -> QLabel:
            return QLabel(
                f"{texto} (obrigatório):" if campo in exigidos else f"{texto}:"
            )

        # Dados Pessoais
        grupo_dados = QGroupBox("Dados Pessoais")
        dados_layout = QVBoxLayout()
        dados_layout.setSpacing(8)

        dados_layout.addWidget(QLabel("Nome completo:"))
        self.nome_edit = QLineEdit(self.cliente.nome or "")
        self.nome_edit.setPlaceholderText("Ex: João da Silva Santos")
        dados_layout.addWidget(self.nome_edit)

        dados_layout.addWidget(rotulo("CPF/CNPJ", "cpf_cnpj"))
        self.cpf_cnpj_edit = QLineEdit(formatar_documento(self.cliente.cpf_cnpj))
        self.cpf_cnpj_edit.setPlaceholderText(
            "Ex: 123.456.789-00 ou 12.345.678/0001-90"
        )
        self.cpf_cnpj_edit.editingFinished.connect(
            lambda: self.cpf_cnpj_edit.setText(
                formatar_documento(self.cpf_cnpj_edit.text())
            )
        )
        dados_layout.addWidget(self.cpf_cnpj_edit)

        grupo_dados.setLayout(dados_layout)
        conteudo_layout.addWidget(grupo_dados)

        # Contato
        grupo_contato = QGroupBox("Informações de Contato")
        contato_layout = QVBoxLayout()
        contato_layout.setSpacing(8)

        contato_layout.addWidget(QLabel("Endereço:"))
        self.endereco_edit = QLineEdit(self.cliente.endereco or "")
        self.endereco_edit.setPlaceholderText(
            "Rua das Flores, 123 - Centro - São Paulo/SP"
        )
        contato_layout.addWidget(self.endereco_edit)

        contato_layout.addWidget(rotulo("Telefone", "telefone"))
        self.telefone_edit = QLineEdit(formatar_telefone(self.cliente.telefone))
        self.telefone_edit.setPlaceholderText("(11) 99999-9999")
        self.telefone_edit.editingFinished.connect(
            lambda: self.telefone_edit.setText(
                formatar_telefone(self.telefone_edit.text())
            )
        )
        contato_layout.addWidget(self.telefone_edit)

        contato_layout.addWidget(rotulo("Email", "email"))
        self.email_edit = QLineEdit(self.cliente.email or "")
        self.email_edit.setPlaceholderText("joao.silva@email.com")
        contato_layout.addWidget(self.email_edit)

        grupo_contato.setLayout(contato_layout)
        conteudo_layout.addWidget(grupo_contato)

        # Observações
        grupo_obs = QGroupBox("Observações")
        obs_layout = QVBoxLayout()

        self.observacao_edit = QTextEdit(self.cliente.observacao or "")
        self.observacao_edit.setPlaceholderText(
            "Informações adicionais sobre o cliente..."
        )
        self.observacao_edit.setMaximumHeight(80)
        obs_layout.addWidget(self.observacao_edit)

        grupo_obs.setLayout(obs_layout)
        conteudo_layout.addWidget(grupo_obs)

        # Status
        status_layout = QHBoxLayout()
        self.ativo_checkbox = QCheckBox("Cliente ativo")
        self.ativo_checkbox.setChecked(self.cliente.ativo)
        status_layout.addWidget(self.ativo_checkbox)
        status_layout.addStretch()
        conteudo_layout.addLayout(status_layout)

        # Botões
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        confirmar = configurar_botoes_formulario(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)
        self.navegacao = NavegacaoEnter(
            self,
            [
                self.nome_edit,
                self.cpf_cnpj_edit,
                self.endereco_edit,
                self.telefone_edit,
                self.email_edit,
                self.observacao_edit,
            ],
            confirmar,
        )
        self.nome_edit.setFocus()

    def _criar_grupo_em_aberto(self) -> QGroupBox:
        """Parcelas e vales-troca em aberto do cliente, somente para consulta."""
        self.grupo_em_aberto = QGroupBox("Em aberto")
        self.grupo_em_aberto.setMinimumWidth(360)
        grupo_layout = QVBoxLayout(self.grupo_em_aberto)
        grupo_layout.setSpacing(6)
        self.abas_em_aberto = QTabWidget()
        grupo_layout.addWidget(self.abas_em_aberto)

        cliente_id = self.cliente.id
        try:
            parcelas = [
                parcela
                for parcela in Duplicata.buscar_por_cliente(cliente_id)
                if parcela[7] == "aberto"
            ]
            vales = ValeTroca.vales_em_aberto(cliente_id)
        except Exception:
            registrar_excecao(__name__, "Erro ao carregar parcelas e vales do cliente")
            aviso = QLabel("Não foi possível carregar as parcelas e os vales.")
            aviso.setWordWrap(True)
            grupo_layout.insertWidget(0, aviso)
            self.abas_em_aberto.setVisible(False)
            return self.grupo_em_aberto

        self.abas_em_aberto.addTab(
            self._criar_aba_em_aberto(
                ["Venda", "Nº", "Vencimento", "Valor R$"],
                [
                    (
                        str(venda_id),
                        str(numero),
                        formatar_data(vencimento),
                        formatar_moeda(valor),
                    )
                    for _id, venda_id, _cliente, numero, valor, vencimento, *_ in (
                        parcelas
                    )
                ],
                "Nenhuma parcela em aberto.",
                f"Total em aberto: {formatar_moeda(sum(p[4] for p in parcelas))}",
            ),
            f"Parcelas ({len(parcelas)})",
        )
        self.abas_em_aberto.addTab(
            self._criar_aba_em_aberto(
                ["Vale", "Emissão", "Venda", "Saldo R$"],
                [
                    (
                        str(vale_id),
                        formatar_data(emissao),
                        str(venda_id),
                        formatar_moeda(float(de_centavos(saldo))),
                    )
                    for vale_id, emissao, venda_id, saldo in vales
                ],
                "Nenhum vale-troca em aberto.",
                "Saldo em vales: "
                f"{formatar_moeda(float(de_centavos(sum(v[3] for v in vales))))}",
            ),
            f"Vales ({len(vales)})",
        )
        return self.grupo_em_aberto

    @staticmethod
    def _criar_aba_em_aberto(
        cabecalhos: list[str],
        linhas: list[tuple[str, ...]],
        texto_vazio: str,
        texto_total: str,
    ) -> QWidget:
        """Aba com a tabela somente leitura e o total; o valor fica na última coluna."""
        aba = QWidget()
        aba_layout = QVBoxLayout(aba)
        aba_layout.setContentsMargins(6, 6, 6, 6)
        aba_layout.setSpacing(6)
        if not linhas:
            aba_layout.addWidget(QLabel(texto_vazio))
            aba_layout.addStretch()
            return aba

        tabela = QTableWidget(len(linhas), len(cabecalhos))
        tabela.setObjectName("tabelaEmAberto")
        tabela.setHorizontalHeaderLabels(cabecalhos)
        configurar_interacao_listagem(tabela, ordenar=False)
        fixar_altura_linhas(tabela)
        cabecalho_vertical = tabela.verticalHeader()
        if cabecalho_vertical is not None:
            cabecalho_vertical.setVisible(False)
        alinhamento_numerico = (
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        ultima = len(cabecalhos) - 1
        for linha, valores in enumerate(linhas):
            for coluna, valor in enumerate(valores):
                item = QTableWidgetItem(valor)
                if coluna == ultima:
                    item.setTextAlignment(alinhamento_numerico)
                tabela.setItem(linha, coluna, item)
        cabecalho = tabela.horizontalHeader()
        if cabecalho is not None:
            for coluna in range(len(cabecalhos)):
                cabecalho.setSectionResizeMode(
                    coluna, QHeaderView.ResizeMode.ResizeToContents
                )
            cabecalho.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        aba_layout.addWidget(tabela)
        total = QLabel(texto_total)
        total.setAlignment(Qt.AlignmentFlag.AlignRight)
        aba_layout.addWidget(total)
        return aba

    def get_data(self):
        self.cliente.nome = self.nome_edit.text().strip()
        self.cliente.cpf_cnpj = self.cpf_cnpj_edit.text().strip()
        self.cliente.endereco = self.endereco_edit.text().strip()
        self.cliente.telefone = self.telefone_edit.text().strip()
        self.cliente.email = self.email_edit.text().strip()
        self.cliente.observacao = self.observacao_edit.toPlainText().strip()
        self.cliente.ativo = self.ativo_checkbox.isChecked()
        return self.cliente

    def accept(self):
        """Só fecha com os dados conferidos (nome, obrigatórios e CPF/CNPJ)."""
        try:
            self.get_data().conferir()
        except DadoInvalido as erro:
            QMessageBox.warning(self, "Dados do cliente", str(erro))
            if erro.campo == "ativo":
                self.ativo_checkbox.setChecked(True)
                self.ativo_checkbox.setFocus()
                return
            campo = {
                "nome": self.nome_edit,
                "cpf_cnpj": self.cpf_cnpj_edit,
                "email": self.email_edit,
                "telefone": self.telefone_edit,
            }[erro.campo]
            campo.setFocus()
            campo.selectAll()
            return
        super().accept()


class ClienteView(TableScrollNavigationMixin, QWidget):
    """Interface de gestão de clientes otimizada para o novo sistema de estilos"""

    def __init__(self):
        super().__init__()
        self.mostrar_inativos = False
        self._busca_especifica_ativa = False
        self.dados = []
        self._init_ui()
        configurar_modelo(
            self,
            self.tabela_clientes,
            self.busca_edit,
            acoes=[
                Acao(self.btn_novo, "plus", "Ctrl+N"),
                Acao(self.btn_editar, "pencil", "Ctrl+E", "Editar cliente"),
            ],
            destrutivas=[
                Acao(
                    self.btn_ativacao,
                    "circle-minus",
                    ATALHO_DESTRUTIVO,
                    "Inativar cliente",
                )
            ],
        )
        acompanhar_selecao(self.tabela_clientes, self._atualizar_acoes)
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "Código",
            "F3",
            "Buscar cliente por código",
            "Digite o código do cliente...",
            self._buscar_por_codigo,
        )
        adicionar_busca_especifica(
            self,
            self.btn_limpar,
            "CPF/CNPJ",
            "F4",
            "Buscar por CPF/CNPJ",
            "Digite o CPF ou CNPJ (com ou sem pontuação)...",
            self._buscar_por_documento,
        )
        self.estado_filtros = EstadoFiltros(
            self.btn_limpar,
            [self.busca_edit, self.chk_inativos],
            lambda: self._busca_especifica_ativa,
        )
        self._carregar_clientes()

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

        # Grupo de clientes (tabela)
        self._criar_grupo_clientes(layout)

        self.setLayout(layout)

    def _criar_header(self, layout):
        """Cria o cabeçalho da tela"""
        header_frame = QFrame()
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        titulo = QLabel("Clientes")
        titulo.setProperty("class", "title")
        header_layout.addWidget(titulo)

        # Label para mostrar estado do filtro
        header_layout.addStretch()

        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)

    def _criar_grupo_filtros(self, layout):
        """Cria o grupo de filtros"""
        grupo_filtros = criar_barra(NOME_BARRA_FILTROS)

        filtro_layout = QHBoxLayout()
        filtro_layout.setContentsMargins(8, 8, 8, 8)
        filtro_layout.setSpacing(10)

        # Campo de busca
        self.busca_edit = QLineEdit()
        self.busca_edit.setPlaceholderText("Buscar por nome...")
        self.busca_edit.setMaximumWidth(300)
        self.busca_edit.textChanged.connect(self._filtrar_clientes)
        filtro_layout.addWidget(self.busca_edit)

        self.chk_inativos = QCheckBox("Mostrar inativos (F11)")
        self.chk_inativos.setToolTip("Mostrar também os registros inativos (F11)")
        self.chk_inativos.toggled.connect(self._definir_mostrar_inativos)
        filtro_layout.addWidget(self.chk_inativos)

        filtro_layout.addStretch()

        # Botão limpar
        self.btn_limpar = QPushButton("Limpar filtros")
        self.btn_limpar.setProperty("class", "secondary")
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

        self.btn_novo = QPushButton("Novo Cliente")
        self.btn_novo.clicked.connect(self._novo_cliente)
        self.btn_editar = QPushButton("Editar")
        self.btn_editar.clicked.connect(self._editar_cliente)
        self.btn_ativacao = QPushButton("Inativar")
        self.btn_ativacao.clicked.connect(self._alternar_ativacao)

        grupo_acoes.setLayout(btn_layout)
        layout.addWidget(grupo_acoes)

    def _criar_grupo_clientes(self, layout):
        """Cria a tabela de clientes com configuração otimizada"""
        # Frame container
        container = QFrame()
        container.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Raised)

        # Layout principal
        container_layout = QVBoxLayout()
        container_layout.setContentsMargins(0, 0, 0, 0)

        # Tabela
        self.tabela_clientes = QTableWidget()
        self._configurar_tabela_clientes()
        container_layout.addWidget(self.tabela_clientes)

        container.setLayout(container_layout)
        layout.addWidget(container)

    def _configurar_tabela_clientes(self):
        """Configura a tabela de clientes - VERSÃO COM ALTURA FIXA"""
        self.tabela_clientes.setColumnCount(7)
        self.tabela_clientes.setHorizontalHeaderLabels(
            ["ID", "Nome", "CPF/CNPJ", "Endereço", "Telefone", "Email", "Observação"]
        )

        # Configuração das colunas
        header = self.tabela_clientes.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # ID
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)  # Nome
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)  # CPF/CNPJ
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)  # Endereço
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)  # Telefone
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)  # Email
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)  # Observação

        # Larguras otimizadas
        larguras_colunas = [50, 200, 130, 250, 110, 200, 200]
        for i, largura in enumerate(larguras_colunas):
            if largura > 0:  # Aplica apenas larguras positivas
                self.tabela_clientes.setColumnWidth(i, largura)

        configurar_listagem_padrao(self.tabela_clientes)

        viewport = self.tabela_clientes.viewport()
        assert viewport is not None
        viewport.installEventFilter(self)
        self._ajustar_coluna_nome()

        self.setup_scroll_navigation(
            tabela=self.tabela_clientes,
            scroll_sensibilidade=1,  # 1 linha por scroll (padrão)
            auto_select_first=True,  # Seleciona primeira linha automaticamente
        )

    def eventFilter(self, obj: QObject | None, event: QEvent | None) -> bool:
        if (
            obj is self.tabela_clientes.viewport()
            and event is not None
            and event.type() == QEvent.Type.Resize
        ):
            self._ajustar_coluna_nome()
        return super().eventFilter(obj, event)

    def _ajustar_coluna_nome(self) -> None:
        viewport = self.tabela_clientes.viewport()
        assert viewport is not None
        largura_fixa = sum(
            self.tabela_clientes.columnWidth(i) for i in (0, 2, 3, 4, 5, 6)
        )
        self.tabela_clientes.setColumnWidth(
            1, max(200, viewport.width() - largura_fixa)
        )

    # ========== MÉTODOS DE CARREGAMENTO E FILTROS ==========

    def _carregar_clientes(self):
        """Carrega clientes na tabela com tratamento de erros"""
        try:
            if self.mostrar_inativos:
                self.dados = Cliente.buscar_todos(apenas_ativos=False)
            else:
                self.dados = Cliente.buscar_todos(apenas_ativos=True)

            self._filtrar_clientes()

        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in ClienteView._carregar_clientes in views/cliente_view.py",
            )
            self._mostrar_erro("Erro ao carregar clientes", str(e))

    def _filtrar_clientes(self):
        """CORREÇÃO: Filtra clientes por texto de busca - sempre usa dados originais"""
        self._busca_especifica_ativa = False
        atualizar_limpar_filtros(self)
        texto_busca = chave_alfabetica(self.busca_edit.text().strip())

        # CORREÇÃO: Sempre trabalhar com os dados originais
        if texto_busca:
            dados_filtrados = [
                c
                for c in self.dados  # CORREÇÃO: sempre usar self.dados original
                if texto_busca in chave_alfabetica(c.nome)
            ]
        else:
            dados_filtrados = self.dados

        self.tabela_clientes.setRowCount(len(dados_filtrados))
        self._preencher_tabela_clientes(dados_filtrados)

    def _preencher_tabela_clientes(self, clientes):
        """CORREÇÃO: Preenche a tabela com ordenação numérica correta"""

        # CORREÇÃO: Desabilitar ordenação durante preenchimento
        self.tabela_clientes.setSortingEnabled(False)

        # Cores para clientes inativos (mesmas do sistema de estilos)
        cor_fundo_inativo = QColor(cores_ativas().danger_bg)
        cor_texto_inativo = QColor(cores_ativas().danger_text)

        for row, cliente in enumerate(clientes):
            # CORREÇÃO: ID usando NumericTableWidgetItem para ordenação numérica
            item_id = NumericTableWidgetItem(str(cliente.id))
            item_id.setData(
                Qt.ItemDataRole.UserRole, cliente.id
            )  # Armazenar valor numérico
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not cliente.ativo:
                item_id.setBackground(cor_fundo_inativo)
                item_id.setForeground(cor_texto_inativo)
            self.tabela_clientes.setItem(row, 0, item_id)

            # Nome
            nome = cliente.nome or ""
            item_nome = TextoTableWidgetItem(nome)
            if not cliente.ativo:
                item_nome.setBackground(cor_fundo_inativo)
                item_nome.setForeground(cor_texto_inativo)
            self.tabela_clientes.setItem(row, 1, item_nome)

            # CPF/CNPJ
            item_cpf = QTableWidgetItem(formatar_documento(cliente.cpf_cnpj))
            if not cliente.ativo:
                item_cpf.setBackground(cor_fundo_inativo)
                item_cpf.setForeground(cor_texto_inativo)
            self.tabela_clientes.setItem(row, 2, item_cpf)

            # Endereço
            endereco = cliente.endereco or ""
            item_endereco = QTableWidgetItem(endereco)
            if not cliente.ativo:
                item_endereco.setBackground(cor_fundo_inativo)
                item_endereco.setForeground(cor_texto_inativo)
            self.tabela_clientes.setItem(row, 3, item_endereco)

            # Telefone
            item_telefone = QTableWidgetItem(formatar_telefone(cliente.telefone))
            if not cliente.ativo:
                item_telefone.setBackground(cor_fundo_inativo)
                item_telefone.setForeground(cor_texto_inativo)
            self.tabela_clientes.setItem(row, 4, item_telefone)

            # Email
            email = cliente.email or ""
            item_email = QTableWidgetItem(email)
            if not cliente.ativo:
                item_email.setBackground(cor_fundo_inativo)
                item_email.setForeground(cor_texto_inativo)
            self.tabela_clientes.setItem(row, 5, item_email)

            # Observação
            obs = cliente.observacao or ""
            item_obs = QTableWidgetItem(obs)
            if obs:
                item_obs.setToolTip(obs)
            if not cliente.ativo:
                item_obs.setBackground(cor_fundo_inativo)
                item_obs.setForeground(cor_texto_inativo)
            self.tabela_clientes.setItem(row, 6, item_obs)

        # CORREÇÃO: Reabilitar ordenação após preenchimento
        self.tabela_clientes.setSortingEnabled(True)

        # Ordem padrão: alfabética pelo nome
        self.tabela_clientes.sortItems(1, Qt.SortOrder.AscendingOrder)

    def _limpar_filtros(self):
        """Limpa todos os filtros e recarrega clientes"""
        self.busca_edit.clear()
        self.chk_inativos.setChecked(False)
        self._carregar_clientes()

    # ========== BUSCA ESPECÍFICA ==========

    def _buscar_por_codigo(self, valor: str):
        """Mostra o cliente com o código informado (F3)."""
        encontrados = filtrar_por_codigo(self.dados, valor)
        if encontrados is None:
            self._mostrar_aviso("Código inválido. Digite apenas números.")
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum cliente encontrado com o código {valor}."
        )

    def _buscar_por_documento(self, valor: str):
        """Mostra os registros cujo CPF/CNPJ contém os dígitos informados (F4)."""
        encontrados = filtrar_por_digitos(self.dados, valor, "cpf_cnpj")
        if encontrados is None:
            self._mostrar_aviso("Digite os números do CPF/CNPJ.")
            return
        self._exibir_busca_especifica(
            encontrados, f"Nenhum cliente encontrado com o CPF/CNPJ {valor}."
        )

    def _exibir_busca_especifica(self, encontrados: list, aviso: str):
        if not encontrados:
            self._mostrar_aviso(aviso)
            return
        self.busca_edit.clear()
        self.tabela_clientes.setRowCount(len(encontrados))
        self._preencher_tabela_clientes(encontrados)
        self._busca_especifica_ativa = True
        self.estado_filtros.atualizar()
        self.tabela_clientes.setFocus()

    # ========== MÉTODOS DE AÇÕES ==========

    def _novo_cliente(self):
        """Abre dialog para novo cliente"""
        dialog = ClienteDialog()
        if dialog.exec():
            try:
                novo_cliente = dialog.get_data()
                novo_cliente.salvar()
                self._carregar_clientes()
                self._mostrar_sucesso("Cliente cadastrado com sucesso!")
            except Exception as e:
                registrar_excecao(
                    __name__,
                    "Exception handled in ClienteView._novo_cliente in views/cliente_view.py",
                )
                self._mostrar_erro("Erro ao salvar cliente", str(e))

    def _get_cliente_selecionado(self):
        """Obtém o cliente selecionado na tabela"""
        row = self.tabela_clientes.currentRow()
        if row == -1:
            return None
        try:
            item = self.tabela_clientes.item(row, 0)
            if item is None:
                return None
            cliente_id = int(item.text())
            return Cliente.buscar_por_id(cliente_id)
        except (ValueError, AttributeError):
            return None

    def _editar_cliente(self):
        """Edita o cliente selecionado"""
        cliente = self._get_cliente_selecionado()
        if not cliente:
            self._mostrar_aviso("Selecione um cliente para editar")
            return

        dialog = ClienteDialog(self, cliente)
        if dialog.exec():
            try:
                cliente_editado = dialog.get_data()
                cliente_editado.salvar()
                self._carregar_clientes()
                self._mostrar_sucesso("Cliente atualizado com sucesso!")
            except Exception as e:
                registrar_excecao(
                    __name__,
                    "Exception handled in ClienteView._editar_cliente in views/cliente_view.py",
                )
                self._mostrar_erro("Erro ao salvar cliente", str(e))

    def _atualizar_acoes(self):
        """Habilita as ações conforme o cliente selecionado."""
        cliente = registro_selecionado(self.tabela_clientes, self.dados)
        habilitar(cliente is not None, self.btn_editar)
        definir_ativacao(
            self.btn_ativacao, None if cliente is None else cliente.ativo, "cliente"
        )

    def _alternar_ativacao(self):
        """Inativa ou reativa o cliente selecionado, conforme a situação atual."""
        cliente = registro_selecionado(self.tabela_clientes, self.dados)
        if cliente is not None and not cliente.ativo:
            self._reativar_cliente()
        else:
            self._inativar_cliente()

    def _inativar_cliente(self):
        """Inativa o cliente selecionado"""
        cliente = self._get_cliente_selecionado()
        if not cliente:
            self._mostrar_aviso("Selecione um cliente para inativar")
            return
        try:
            cliente.conferir_inativacao()
        except DadoInvalido as erro:
            self._mostrar_aviso(str(erro))
            return

        if self._confirmar_inativacao(cliente):
            try:
                cliente.inativar()
                self._carregar_clientes()
                self.tabela_clientes.clearSelection()
                self._mostrar_sucesso("Cliente inativado com sucesso!")
            except Exception as e:
                registrar_excecao(
                    __name__,
                    "Exception handled in ClienteView._inativar_cliente in views/cliente_view.py",
                )
                self._mostrar_erro("Erro ao inativar cliente", str(e))

    def _reativar_cliente(self):
        """Reativa o cliente selecionado"""
        cliente = self._get_cliente_selecionado()
        if not cliente:
            self._mostrar_aviso("Selecione um cliente para reativar")
            return

        try:
            cliente.reativar()
            self._carregar_clientes()
            self.tabela_clientes.clearSelection()
            self._mostrar_sucesso("Cliente reativado com sucesso!")
        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in ClienteView._reativar_cliente in views/cliente_view.py",
            )
            self._mostrar_erro("Erro ao reativar cliente", str(e))

    def _confirmar_inativacao(self, cliente):
        """Confirma a inativação do cliente"""
        resposta = QMessageBox.question(
            self,
            "Confirmar Inativação",
            f"Tem certeza que deseja inativar o cliente:\n"
            f"Nome: {cliente.nome}\n"
            f"CPF/CNPJ: {formatar_documento(cliente.cpf_cnpj) or 'Não informado'}\n\n"
            "O cliente ficará inativo mas seus dados serão preservados.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return resposta == QMessageBox.StandardButton.Yes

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
        self._carregar_clientes()

    def filtrar_clientes(self):
        """Método público para compatibilidade com código existente"""
        self._filtrar_clientes()

    def novo_registro(self):
        """Método público para compatibilidade com código existente"""
        self._novo_cliente()

    def editar_registro(self):
        """Método público para compatibilidade com código existente"""
        self._editar_cliente()

    def inativar_registro(self):
        """Método público para compatibilidade com código existente"""
        self._inativar_cliente()

    def reativar_registro(self):
        """Método público para compatibilidade com código existente"""
        self._reativar_cliente()

    def toggle_mostrar_inativos(self):
        """Alterna a caixa Mostrar inativos (atalho F11)."""
        self.chk_inativos.toggle()

    def _definir_mostrar_inativos(self, mostrar: bool):
        self.mostrar_inativos = mostrar
        self._carregar_clientes()

    def keyPressEvent(self, event):
        """Manipula eventos de teclado"""
        if event.key() == Qt.Key.Key_F11:
            self.toggle_mostrar_inativos()
        else:
            super().keyPressEvent(event)
