import logging
from collections.abc import Callable
from datetime import datetime

from PyQt6.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.config import obter_config
from mainerp.data.automatic_backup import BackupAutomatico
from mainerp.ui.dialogs.backup_dialog import BackupDialog
from mainerp.ui.dialogs.sobre_atualizacoes_dialog import SobreAtualizacoesDialog
from mainerp.ui.formulario import aplicar_maiuscula_formulario
from mainerp.ui.icones import icone
from mainerp.ui.listagem_modelo import selecionar_topo
from mainerp.ui.splash_pluma import pixmap_simbolo_navegacao
from mainerp.ui.styles import cores_ativas
from mainerp.ui.theme_tokens import DIMENSOES
from mainerp.ui.views.cliente_view import ClienteView
from mainerp.ui.views.condicional_view import CondicionalView
from mainerp.ui.views.config_view import ConfigView
from mainerp.ui.views.devolucao_view import DevolucaoView
from mainerp.ui.views.estoque_view import EstoqueView
from mainerp.ui.views.fornecedor_view import FornecedorView
from mainerp.ui.views.pedido_view import PedidoView
from mainerp.ui.views.produto_view import ProdutoView
from mainerp.ui.views.recebimento_view import RecebimentoView
from mainerp.ui.views.venda_view import VendaView

logger = logging.getLogger(__name__)

# Espaço entre ícone e texto na barra lateral (unidades da grade de 24 do ícone;
# 16 equivale a 12 px com o ícone de 18 px).
FOLGA_ICONE_NAVEGACAO = 16
TAMANHO_SIMBOLO = 28


class StatusBarWidget(QWidget):
    """Widget personalizado para a status bar com múltiplas informações"""

    def __init__(self, parent=None):
        super().__init__(parent)
        # Estados anteriores das teclas para detectar mudanças
        self.caps_state_anterior = None
        self.num_state_anterior = None
        self.init_ui()

    def init_ui(self):
        """Inicializa a interface da status bar"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 2, 5, 2)
        layout.setSpacing(15)

        self.label_empresa = QLabel()
        layout.addWidget(self.label_empresa)

        # Assinatura do rodapé; a versão fica em "Sobre e atualizações"
        self.label_version = QLabel("© OTC Technology - Pluma")
        self.label_version.setProperty("class", "version-label")
        layout.addWidget(self.label_version)
        self.label_backup = QLabel("Backup automático: ainda não verificado")
        layout.addWidget(self.label_backup)


class MainWindow(QMainWindow):
    # Sinal para quando backup é realizado
    backup_realizado = pyqtSignal(str)

    def __init__(self, progress_callback: Callable[[str], None] | None = None):
        super().__init__()
        self.setWindowTitle("Pluma")
        self.setGeometry(100, 100, 1200, 800)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        # Layout principal horizontal
        main_layout = QHBoxLayout(self.central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # Barra lateral de navegação
        self.nav_bar = self._criar_barra_navegacao()
        main_layout.addWidget(self.nav_bar)

        # Área de conteúdo
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(10, 10, 10, 10)

        # Widget empilhado para as views
        self.stacked_widget = QStackedWidget()
        content_layout.addWidget(self.stacked_widget)

        main_layout.addWidget(content_widget, 1)  # 1 = stretch factor

        # Criar todas as views
        self._criar_views(progress_callback)

        # Criar status bar
        self._criar_status_bar()

        self.configurar_maiuscula_global()

        # Selecionar a primeira aba por padrão
        self._selecionar_aba(0)

        self._aguardando_backup_automatico = False
        self.backup_automatico = BackupAutomatico(
            obter_config().obter_caminho_banco(), self
        )
        self.backup_automatico.backup_concluido.connect(
            self._backup_automatico_concluido
        )
        self.backup_automatico.backup_falhou.connect(self._backup_automatico_falhou)
        self.backup_automatico.retencao_falhou.connect(self._retencao_backup_falhou)
        self.backup_automatico.aviso.connect(self._aviso_backup_automatico)
        self.backup_automatico.situacao_alterada.connect(self._atualizar_status_backup)
        self.backup_automatico.operacao_finalizada.connect(
            self._retomar_fechamento_apos_backup
        )
        self._timer_status_backup = QTimer(self)
        self._timer_status_backup.setInterval(60_000)
        self._timer_status_backup.timeout.connect(self._atualizar_status_backup)
        self._timer_status_backup.start()
        self.backup_automatico.iniciar()

        self.showMaximized()

    def _criar_status_bar(self):
        """Cria a barra de status personalizada"""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # Widget personalizado para a status bar
        self.status_widget = StatusBarWidget(self)
        self.status_widget.label_empresa.setText(self.config_view.empresa.nome)
        self.config_view.empresa_alterada.connect(
            self.status_widget.label_empresa.setText
        )
        self.config_view.acesso_web_alterado.connect(self.iniciar_acesso_web)

        # Adicionar o widget personalizado à status bar
        self.status_bar.addPermanentWidget(self.status_widget, 1)

        # REMOVA O STYLESHEET INLINE - será aplicado pelo tema
        # Apenas defina classes para estilização via CSS
        self.status_bar.setProperty("class", "main-statusbar")
        self.status_widget.setProperty("class", "statusbar-widget")

    def iniciar_acesso_web(self) -> None:
        """Abre as consultas pelo navegador, se ligadas em Configurações."""
        if not obter_config().obter_acesso_web().ligado:
            return
        try:
            # Só aqui: quem não usa o acesso não carrega o Flask ao abrir o Pluma.
            from mainerp.web import servico

            servico.iniciar()
        except (ImportError, OSError):
            logger.exception("Falha ao abrir o acesso pelo navegador")
            QMessageBox.warning(
                self,
                "Acesso pelo navegador",
                "Não foi possível abrir as consultas pelo navegador. Outro programa "
                "pode estar usando a porta 8000.\n\nO restante do Pluma funciona "
                "normalmente.",
            )

    def _criar_barra_navegacao(self):
        """Cria a barra de navegação vertical"""
        nav_frame = QFrame()
        nav_frame.setProperty("class", "sidebar")
        nav_frame.setFixedWidth(DIMENSOES.largura_navegacao)

        # REMOVA O STYLESHEET INLINE - será aplicado pelo tema
        # Apenas defina classes para estilização via CSS

        nav_layout = QVBoxLayout(nav_frame)
        nav_layout.setSpacing(0)
        nav_layout.setContentsMargins(0, 10, 0, 8)
        cores = cores_ativas()

        # Cabeçalho: símbolo e marca Pluma
        cabecalho = QHBoxLayout()
        cabecalho.setContentsMargins(16, 4, 16, 10)
        cabecalho.setSpacing(8)
        simbolo = QLabel()
        simbolo.setProperty("class", "sidebar-simbolo")
        simbolo.setPixmap(
            pixmap_simbolo_navegacao(cores, TAMANHO_SIMBOLO, self.devicePixelRatioF())
        )
        cabecalho.addWidget(simbolo)
        marca = QLabel("Pluma")
        marca.setProperty("class", "sidebar-marca")
        cabecalho.addWidget(marca)
        cabecalho.addStretch()
        nav_layout.addLayout(cabecalho)
        nav_layout.addWidget(self._divisor_navegacao())

        # A posição em nav_buttons corresponde ao índice da tela no stacked_widget.
        self.nav_button_group = QButtonGroup(self)
        self.nav_buttons = []
        secoes = (
            (
                "Movimento",
                [
                    ("shopping-cart", "Vendas"),
                    ("clipboard-check", "Condicionais"),
                    ("clipboard-list", "Pedidos"),
                    ("wallet", "Recebimentos"),
                    ("rotate-ccw", "Devoluções"),
                    ("arrow-right-left", "Estoque"),
                ],
            ),
            (
                "Cadastros",
                [
                    ("users", "Clientes"),
                    ("package", "Produtos"),
                    ("truck", "Fornecedores"),
                ],
            ),
        )
        for titulo, itens in secoes:
            nav_layout.addWidget(self._secao_navegacao(titulo))
            for nome_icone, texto in itens:
                nav_layout.addWidget(self._botao_navegacao(nome_icone, texto, cores))

        nav_layout.addStretch()

        # Sistema, no rodapé
        nav_layout.addWidget(self._divisor_navegacao())
        nav_layout.addWidget(self._secao_navegacao("Sistema"))
        nav_layout.addWidget(self._botao_navegacao("settings", "Configurações", cores))
        self.about_updates_button = self._botao_navegacao(
            "info", "Sobre", cores, navegavel=False
        )
        self.about_updates_button.clicked.connect(self._mostrar_sobre_atualizacoes)
        nav_layout.addWidget(self.about_updates_button)
        versao = QLabel(f"v{obter_config().APP_VERSION}")
        versao.setProperty("class", "sidebar-versao")
        nav_layout.addWidget(versao)

        return nav_frame

    @staticmethod
    def _divisor_navegacao() -> QFrame:
        divisor = QFrame()
        divisor.setProperty("class", "sidebar-divisor")
        divisor.setFixedHeight(DIMENSOES.borda)
        return divisor

    @staticmethod
    def _secao_navegacao(titulo: str) -> QLabel:
        rotulo = QLabel(titulo.upper())
        rotulo.setProperty("class", "sidebar-secao")
        return rotulo

    def _botao_navegacao(
        self, nome_icone: str, texto: str, cores, navegavel: bool = True
    ) -> QPushButton:
        """Botão da barra lateral; os navegáveis entram em nav_buttons."""
        botao = QPushButton(texto)
        botao.setIcon(
            icone(
                nome_icone,
                cores.nav_text,
                cores.button_semantic_text,
                folga=FOLGA_ICONE_NAVEGACAO,
            )
        )
        tamanho = DIMENSOES.tamanho_icone_navegacao
        botao.setIconSize(QSize(tamanho * (24 + FOLGA_ICONE_NAVEGACAO) // 24, tamanho))
        botao.setProperty("class", "nav-button")
        botao.setCursor(Qt.CursorShape.PointingHandCursor)
        if navegavel:
            botao.setCheckable(True)
            self.nav_button_group.addButton(botao)
            self.nav_buttons.append(botao)
        return botao

    def _mostrar_sobre_atualizacoes(self):
        dialog = SobreAtualizacoesDialog(self)
        dialog.exec()

    def _criar_views(self, progress_callback: Callable[[str], None] | None = None):
        """Cria e adiciona as views, notificando o progresso de cada tela."""

        def informar_progresso(indice: int, nome: str):
            if progress_callback:
                progress_callback(f"Carregando tela {indice}/10: {nome}...")

        informar_progresso(1, "Vendas")
        self.venda_view = VendaView()
        informar_progresso(2, "Condicionais")
        self.condicional_view = CondicionalView()
        informar_progresso(3, "Pedidos")
        self.pedido_view = PedidoView()
        informar_progresso(4, "Recebimentos")
        self.recebimento_view = RecebimentoView()
        informar_progresso(5, "Devoluções")
        self.devolucao_view = DevolucaoView()
        informar_progresso(6, "Estoque")
        self.estoque_view = EstoqueView()
        informar_progresso(7, "Clientes")
        self.cliente_view = ClienteView()
        informar_progresso(8, "Produtos")
        self.produto_view = ProdutoView()
        informar_progresso(9, "Fornecedores")
        self.fornecedor_view = FornecedorView()
        informar_progresso(10, "Configurações")
        self.config_view = ConfigView()

        self.stacked_widget.addWidget(self.venda_view)
        self.stacked_widget.addWidget(self.condicional_view)
        self.stacked_widget.addWidget(self.pedido_view)
        self.stacked_widget.addWidget(self.recebimento_view)
        self.stacked_widget.addWidget(self.devolucao_view)
        self.stacked_widget.addWidget(self.estoque_view)
        self.stacked_widget.addWidget(self.cliente_view)
        self.stacked_widget.addWidget(self.produto_view)
        self.stacked_widget.addWidget(self.fornecedor_view)
        self.stacked_widget.addWidget(self.config_view)

        # Conectar botões de navegação
        for i, btn in enumerate(self.nav_buttons):
            btn.clicked.connect(lambda checked, idx=i: self._selecionar_aba(idx))

    def _selecionar_aba(self, index):
        """Seleciona a aba pelo índice"""
        saindo_das_configuracoes = (
            self.stacked_widget.currentWidget() is self.config_view
            and self.stacked_widget.widget(index) is not self.config_view
        )
        if saindo_das_configuracoes and not self.config_view.confirmar_saida():
            indice_config = self.stacked_widget.indexOf(self.config_view)
            if 0 <= indice_config < len(self.nav_buttons):
                self.nav_buttons[indice_config].setChecked(True)
            return

        # Atualizar botão de navegação
        if 0 <= index < len(self.nav_buttons):
            self.nav_buttons[index].setChecked(True)

        # Atualizar conteúdo
        self.stacked_widget.setCurrentIndex(index)

        # Executar ações específicas da aba
        current_view = self.stacked_widget.currentWidget()

        if current_view == self.recebimento_view:
            self.recebimento_view.carregar_duplicatas()
        elif current_view == self.produto_view:
            self.produto_view.carregar_dados()
        elif current_view == self.venda_view:
            self.venda_view.carregar_vendas()
        elif current_view == self.devolucao_view:
            self.devolucao_view.carregar_dados()
        elif current_view == self.estoque_view:
            self.estoque_view.carregar_dados()
        elif current_view == self.cliente_view:
            self.cliente_view.carregar_dados()
        elif current_view == self.fornecedor_view:
            self.fornecedor_view.carregar_dados()
        elif current_view == self.pedido_view:
            self.pedido_view.carregar_dados()

        # Ao abrir a tela, a seleção vai para a primeira linha da grade, e a
        # grade recebe o foco (focusProxy das listagens) para os atalhos valerem.
        if current_view is not None:
            selecionar_topo(current_view)
            if current_view.focusProxy() is not None:
                current_view.setFocus()

    def configurar_maiuscula_global(self):
        """Aplica conversão automática para maiúscula em toda a aplicação"""
        try:
            aplicar_maiuscula_formulario(self)
        except Exception:
            logger.exception("Erro ao configurar maiúscula global")

    def closeEvent(self, event):
        """Fecha o sistema, mostrando diálogo de backup apenas se necessário"""
        if self.backup_automatico.em_execucao:
            event.ignore()
            if not self._aguardando_backup_automatico:
                self._aguardando_backup_automatico = True
                self.status_bar.showMessage(
                    "Aguarde a conclusão do backup automático para fechar..."
                )
            return

        if not self.config_view.confirmar_saida():
            event.ignore()
            return

        self.backup_automatico.parar()

        # Impede fechamento automático
        event.ignore()
        fechar = False
        try:
            try:
                mostrar_dialogo = BackupDialog.should_show_dialog()
            except Exception:
                logger.exception("Erro ao verificar necessidade de backup")
                fechar = self._perguntar_fechamento_emergencial()
            else:
                if not mostrar_dialogo:
                    logger.info("Backup recente detectado; fechando sistema")
                    fechar = True
                else:
                    fechar = self._mostrar_dialogo_backup()
            app = QApplication.instance()
            if fechar and app is not None:
                app.quit()
            else:
                fechar = False
        finally:
            if not fechar:
                self.backup_automatico.iniciar()

    def _backup_automatico_concluido(self, caminho: str):
        self.status_bar.showMessage(f"Backup automático salvo: {caminho}", 10000)

    def _backup_automatico_falhou(self, erro: str):
        logger.error("Backup automático não foi concluído: %s", erro)
        self.status_bar.showMessage(f"Falha no backup automático: {erro}", 15000)

    def _retencao_backup_falhou(self, erro: str):
        self.status_bar.showMessage(f"Falha na retenção de backups: {erro}", 15000)

    def _aviso_backup_automatico(self, mensagem: str):
        self.status_bar.showMessage(mensagem, 15000)

    def _atualizar_status_backup(self):
        ultimo = self.backup_automatico.ultimo_backup
        if ultimo is None:
            idade = "nenhum arquivo encontrado"
        else:
            minutos = max(
                0, int((datetime.now().timestamp() - ultimo.timestamp()) // 60)
            )
            dias, minutos = divmod(minutos, 1440)
            horas, minutos = divmod(minutos, 60)
            idade = f"{dias}d {horas}h {minutos}min"
        texto = f"Backup automático: {idade} — {self.backup_automatico.resultado}"
        if self.backup_automatico.aviso_pendente:
            texto = f"Backup automático: {idade} — alerta"
            detalhes = (
                f"{self.backup_automatico.resultado}\n"
                f"{self.backup_automatico.aviso_pendente}"
            )
        else:
            detalhes = texto
        self.status_widget.label_backup.setText(texto)
        self.status_widget.label_backup.setToolTip(detalhes)

    def _retomar_fechamento_apos_backup(self):
        if not self._aguardando_backup_automatico:
            return
        self._aguardando_backup_automatico = False
        self.close()

    def _mostrar_dialogo_backup(self):
        """Mostra o diálogo de backup (apenas quando necessário)"""
        try:
            # Criar diálogo de backup
            backup_dialog = BackupDialog(self)
            backup_dialog.setWindowTitle(f"Backup - {self.windowTitle()}")

            # Conectar sinal de backup realizado
            backup_dialog.backup_realizado.connect(self._backup_concluido)

            # Mostrar diálogo modalmente
            result = backup_dialog.exec()

            # VERIFICAÇÃO EXPLÍCITA: Se o diálogo foi aceito, fecha o sistema
            if result == QDialog.DialogCode.Accepted:
                logger.info("Backup concluído; fechando sistema")
                return True
            return False

        except Exception:
            logger.exception("Erro ao mostrar diálogo de backup")
            return self._perguntar_fechamento_emergencial()

    def _backup_concluido(self, backup_path):
        """Chamado quando o backup é concluído com sucesso"""
        # Não tenta acessar status_label que não existe
        # Opcional: mostrar mensagem na status bar
        if hasattr(self, "status_bar"):
            self.status_bar.showMessage("Backup concluído com sucesso!", 3000)

        # Emitir sinal de backup realizado (se necessário)
        self.backup_realizado.emit(backup_path)

        # O fechamento do sistema será feito no método _mostrar_dialogo_backup
        # após verificar o resultado do diálogo

    def _perguntar_fechamento_emergencial(self):
        """Fallback: pergunta se quer fechar sem backup (apenas em caso de erro no diálogo)"""
        reply = QMessageBox.question(
            self,
            "Erro no Backup",
            "Não foi possível verificar ou abrir o diálogo de backup.\n\n"
            "Deseja fechar o sistema mesmo assim?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        return reply == QMessageBox.StandardButton.Yes
