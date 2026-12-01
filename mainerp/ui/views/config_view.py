# \erp\views\config_view.py
import re

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.config import Config, obter_config
from mainerp.data.models.empresa import Empresa
from mainerp.domain.utils.helpers import SelectAllSpinBox
from mainerp.ui.dialogs.backup_dialog import BackupConfig, BackupDialog
from mainerp.ui.dialogs.restore_backup_dialog import RestoreBackupDialog
from mainerp.ui.icones import icone
from mainerp.ui.styles import cores_ativas


class ConfigView(QWidget):
    empresa_alterada = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.empresa = Empresa.buscar()
        self.logo_path = None
        self._logo_removido = False
        self.edit_mode = False
        self.initUI()
        self.carregar_configuracoes()
        self.toggle_edit_mode(False)

    def initUI(self):
        layout = QVBoxLayout()
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        header_frame = QFrame()
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        self.header_logo = QLabel()
        self.header_logo.setFixedSize(40, 40)
        self.header_logo.setProperty("class", "configuracao-header-logo")
        self.atualizar_header_logo()

        titulo_bloco = QVBoxLayout()
        titulo_bloco.setSpacing(2)
        titulo = QLabel("Configurações da empresa")
        titulo.setProperty("class", "configuracao-title")
        subtitulo = QLabel("Dados institucionais, aparência e cópias de segurança.")
        subtitulo.setProperty("class", "muted")

        header_layout.addWidget(self.header_logo)
        titulo_bloco.addWidget(titulo)
        titulo_bloco.addWidget(subtitulo)
        header_layout.addLayout(titulo_bloco)
        header_layout.addStretch()

        self.btn_editar = QPushButton("Editar")
        self.btn_editar.setProperty("class", "secondary")
        self.btn_editar.setFixedWidth(100)
        self.btn_editar.clicked.connect(self.toggle_edit)
        header_layout.addWidget(self.btn_editar)

        self.action_frame = QFrame()
        action_layout = QHBoxLayout(self.action_frame)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(8)
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setProperty("class", "secondary")
        self.btn_cancelar.clicked.connect(self.cancelar_edicao)
        self.btn_salvar = QPushButton("Salvar")
        self.btn_salvar.setProperty("class", "primary")
        self.btn_salvar.clicked.connect(self.salvar_configuracoes)
        action_layout.addWidget(self.btn_cancelar)
        action_layout.addWidget(self.btn_salvar)
        self.action_frame.setVisible(False)
        header_layout.addWidget(self.action_frame)

        layout.addWidget(header_frame)
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setProperty("estiloVisual", "separador")
        layout.addWidget(separator)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setProperty("estiloVisual", "config-page-scroll")

        content_widget = QWidget()
        content_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum
        )
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(16)
        content_layout.setContentsMargins(0, 0, 0, 0)

        dados_layout = QHBoxLayout()
        dados_layout.setSpacing(16)
        formulario_layout = QVBoxLayout()
        formulario_layout.setSpacing(16)

        secao_basica, basico_layout = self._criar_secao(
            "Informações básicas", "building-2"
        )
        grid_basico = QGridLayout()
        grid_basico.setHorizontalSpacing(16)
        grid_basico.setVerticalSpacing(6)
        label_nome = self._criar_rotulo("Nome da empresa")
        label_cnpj = self._criar_rotulo("CNPJ")
        self.nome_edit = QLineEdit()
        self.nome_edit.setPlaceholderText("Nome completo da empresa")
        self.cnpj_edit = QLineEdit()
        self.cnpj_edit.setPlaceholderText("00.000.000/0000-00")
        self.cnpj_edit.setFixedWidth(180)
        grid_basico.addWidget(label_nome, 0, 0)
        grid_basico.addWidget(label_cnpj, 0, 1)
        grid_basico.addWidget(self.nome_edit, 1, 0)
        grid_basico.addWidget(self.cnpj_edit, 1, 1)
        grid_basico.setColumnStretch(0, 1)
        basico_layout.addLayout(grid_basico)
        formulario_layout.addWidget(secao_basica)

        secao_contato, contato_layout = self._criar_secao("Contato", "users")
        grid_contato = QGridLayout()
        grid_contato.setHorizontalSpacing(16)
        grid_contato.setVerticalSpacing(6)
        label_telefone = self._criar_rotulo("Telefone")
        label_email = self._criar_rotulo("E-mail")
        self.telefone_edit = QLineEdit()
        self.telefone_edit.setPlaceholderText("(00) 00000-0000")
        self.telefone_edit.setFixedWidth(160)
        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText("contato@empresa.com")
        grid_contato.addWidget(label_telefone, 0, 0)
        grid_contato.addWidget(label_email, 0, 1)
        grid_contato.addWidget(self.telefone_edit, 1, 0)
        grid_contato.addWidget(self.email_edit, 1, 1)
        grid_contato.setColumnStretch(1, 1)
        contato_layout.addLayout(grid_contato)
        formulario_layout.addWidget(secao_contato)

        secao_endereco, endereco_layout = self._criar_secao("Endereço")
        endereco_layout.addWidget(self._criar_rotulo("Endereço"))
        self.endereco_edit = QLineEdit()
        self.endereco_edit.setPlaceholderText("Digite o endereço completo da empresa")
        endereco_layout.addWidget(self.endereco_edit)
        formulario_layout.addWidget(secao_endereco)
        dados_layout.addLayout(formulario_layout, 1)

        secao_logo, logo_layout = self._criar_secao("Logo da empresa")
        secao_logo.setFixedWidth(230)

        self.logo_label = QLabel()
        self.logo_label.setFixedSize(196, 120)
        self.logo_label.setProperty("estiloVisual", "configuracao-logo")
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.atualizar_logo()
        self.logo_label.mousePressEvent = self.selecionar_logo
        logo_layout.addWidget(self.logo_label, alignment=Qt.AlignmentFlag.AlignCenter)
        logo_buttons_layout = QHBoxLayout()
        logo_buttons_layout.setSpacing(8)
        self.btn_selecionar_logo = QPushButton("Selecionar")
        self.btn_selecionar_logo.setProperty("class", "secondary")
        self.btn_selecionar_logo.setFixedWidth(96)
        self.btn_selecionar_logo.clicked.connect(self.selecionar_logo)
        self.btn_remover_logo = QPushButton("Remover")
        self.btn_remover_logo.setProperty("class", "danger")
        self.btn_remover_logo.setFixedWidth(96)
        self.btn_remover_logo.clicked.connect(self.remover_logo)
        logo_buttons_layout.addWidget(self.btn_selecionar_logo)
        logo_buttons_layout.addWidget(self.btn_remover_logo)
        logo_layout.addLayout(logo_buttons_layout)
        logo_layout.addStretch()
        dados_layout.addWidget(secao_logo)
        content_layout.addLayout(dados_layout)

        apoio_layout = QHBoxLayout()
        apoio_layout.setSpacing(16)
        secao_tema, tema_layout = self._criar_secao("Aparência", "settings")
        tema_linha = QHBoxLayout()
        tema_linha.addWidget(self._criar_rotulo("Tema"))
        self.tema_combo = QComboBox()
        self.tema_combo.addItem("Claro", "light")
        self.tema_combo.addItem("Escuro", "dark")
        self.tema_combo.setCurrentIndex(
            self.tema_combo.findData(obter_config().obter_tema())
        )
        tema_linha.addWidget(self.tema_combo, 1)
        self.btn_tema = QPushButton("Salvar tema")
        self.btn_tema.setProperty("class", "primary")
        self.btn_tema.setIcon(icone("check", cores_ativas().button_semantic_text))
        self.btn_tema.setIconSize(QSize(16, 16))
        self.btn_tema.setFixedWidth(140)
        self.btn_tema.setSizePolicy(
            QSizePolicy.Policy.Fixed, self.btn_tema.sizePolicy().verticalPolicy()
        )
        self.btn_tema.clicked.connect(self.salvar_tema)
        tema_linha.addWidget(self.btn_tema)
        tema_layout.addLayout(tema_linha)
        ajuda_tema = QLabel("Aplicado na próxima abertura do ERP.")
        ajuda_tema.setProperty("estiloVisual", "ajuda")
        tema_layout.addWidget(ajuda_tema)
        apoio_layout.addWidget(secao_tema, 1)

        secao_backup, backup_layout = self._criar_secao(
            "Backup e restauração", "hard-drive-download"
        )
        btn_layout = QHBoxLayout()
        self.btn_backup = QPushButton("Criar Backup")
        self.btn_backup.setIcon(
            icone("hard-drive-download", cores_ativas().button_semantic_text)
        )
        self.btn_backup.setIconSize(QSize(16, 16))
        self.btn_backup.setProperty("class", "primary")
        self.btn_backup.setFixedWidth(150)
        self.btn_backup.clicked.connect(self._criar_backup)
        self.btn_restore = QPushButton("Restaurar Backup")
        self.btn_restore.setIcon(icone("folder-open", cores_ativas().warning_text))
        self.btn_restore.setIconSize(QSize(16, 16))
        self.btn_restore.setProperty("class", "warning")
        self.btn_restore.setFixedWidth(150)
        self.btn_restore.clicked.connect(self._restaurar_backup)
        btn_layout.addWidget(self.btn_backup)
        btn_layout.addWidget(self.btn_restore)
        btn_layout.addStretch()
        backup_layout.addLayout(btn_layout)
        self.ultimo_backup_label = QLabel(self._texto_ultimo_backup())
        self.ultimo_backup_label.setProperty("class", "muted")
        backup_layout.addWidget(self.ultimo_backup_label)
        apoio_layout.addWidget(secao_backup, 1)
        content_layout.addLayout(apoio_layout)

        devolucoes_layout = QHBoxLayout()
        devolucoes_layout.setSpacing(16)
        secao_devolucoes, prazo_layout = self._criar_secao("Devoluções", "rotate-ccw")
        prazo_linha = QHBoxLayout()
        prazo_linha.addWidget(self._criar_rotulo("Prazo (dias)"))
        self.prazo_devolucao_spin = SelectAllSpinBox()
        self.prazo_devolucao_spin.setRange(
            Config.PRAZO_DEVOLUCAO_MINIMO, Config.PRAZO_DEVOLUCAO_MAXIMO
        )
        self.prazo_devolucao_spin.setValue(obter_config().obter_prazo_devolucao())
        prazo_linha.addWidget(self.prazo_devolucao_spin, 1)
        self.btn_prazo_devolucao = QPushButton("Salvar prazo")
        self.btn_prazo_devolucao.setProperty("class", "primary")
        self.btn_prazo_devolucao.setIcon(
            icone("check", cores_ativas().button_semantic_text)
        )
        self.btn_prazo_devolucao.setIconSize(QSize(16, 16))
        self.btn_prazo_devolucao.setFixedWidth(140)
        self.btn_prazo_devolucao.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            self.btn_prazo_devolucao.sizePolicy().verticalPolicy(),
        )
        self.btn_prazo_devolucao.clicked.connect(self.salvar_prazo_devolucao)
        prazo_linha.addWidget(self.btn_prazo_devolucao)
        prazo_layout.addLayout(prazo_linha)
        ajuda_prazo = QLabel(
            "Após o prazo, a devolução pede confirmação antes de ser registrada."
        )
        ajuda_prazo.setProperty("estiloVisual", "ajuda")
        prazo_layout.addWidget(ajuda_prazo)
        devolucoes_layout.addWidget(secao_devolucoes, 1)
        devolucoes_layout.addStretch(1)
        content_layout.addLayout(devolucoes_layout)
        content_layout.addStretch()

        self.scroll_area.setWidget(content_widget)
        layout.addWidget(self.scroll_area)
        self.setLayout(layout)

    def showEvent(self, event):
        super().showEvent(event)
        self.btn_tema.setFixedWidth(140)
        self.btn_prazo_devolucao.setFixedWidth(140)
        self.btn_backup.setFixedWidth(150)
        self.btn_restore.setFixedWidth(150)
        self.btn_selecionar_logo.setFixedWidth(96)
        self.btn_remover_logo.setFixedWidth(96)

    def _criar_secao(self, titulo, icone_nome=None):
        secao = QWidget()
        layout = QVBoxLayout(secao)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        titulo_label = QLabel(titulo)
        titulo_label.setProperty("class", "config-section-title")
        layout.addWidget(titulo_label)
        corpo_layout = QVBoxLayout()
        corpo_layout.setContentsMargins(0, 0, 0, 0)
        corpo_layout.setSpacing(8)
        layout.addLayout(corpo_layout)
        return secao, corpo_layout

    @staticmethod
    def _criar_rotulo(texto):
        rotulo = QLabel(texto)
        rotulo.setProperty("class", "config-field-label")
        return rotulo

    @staticmethod
    def _texto_ultimo_backup():
        data = BackupConfig.get_last_backup_date()
        if data is None:
            return "Último backup: nenhum registro"
        return f"Último backup: {data.strftime('%d/%m/%Y %H:%M')} · Manual"

    def atualizar_logo(self):
        if self.empresa.logo:
            pixmap = QPixmap()
            pixmap.loadFromData(self.empresa.logo)
            if not pixmap.isNull():
                pixmap = pixmap.scaled(
                    186,
                    110,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.logo_label.setPixmap(pixmap)
                self.logo_label.setText("")
            else:
                self.logo_label.setText(
                    "Logo inválido\nClique para selecionar"
                    if self.edit_mode
                    else "Logo inválido"
                )
        else:
            self.logo_label.setText(
                "Sem logo\nClique para selecionar" if self.edit_mode else "Sem logo"
            )

    def salvar_tema(self):
        config = obter_config()
        tema = self.tema_combo.currentData()
        if not config.salvar_tema(tema):
            QMessageBox.warning(
                self,
                "Tema não salvo",
                "Não foi possível salvar a preferência de tema. "
                "Verifique o acesso à pasta de dados.",
            )
            return
        QMessageBox.information(
            self, "Tema salvo", "O tema será aplicado na próxima abertura do ERP."
        )

    def salvar_prazo_devolucao(self):
        dias = self.prazo_devolucao_spin.value()
        if not obter_config().salvar_prazo_devolucao(dias):
            QMessageBox.warning(
                self,
                "Prazo não salvo",
                "Não foi possível salvar o prazo de devolução. "
                "Verifique o acesso à pasta de dados.",
            )
            return
        QMessageBox.information(
            self, "Prazo salvo", f"Prazo de devolução definido em {dias} dias."
        )

    def atualizar_header_logo(self):
        if self.empresa.logo:
            pixmap = QPixmap()
            pixmap.loadFromData(self.empresa.logo)
            if not pixmap.isNull():
                pixmap = pixmap.scaled(
                    40,
                    40,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.header_logo.setPixmap(pixmap)
            else:
                self.header_logo.setText("")
        else:
            self.header_logo.setPixmap(
                icone("building-2", cores_ativas().text_primary).pixmap(32, 32)
            )

    def toggle_edit_mode(self, edit_mode):
        entrando_em_edicao = edit_mode and not self.edit_mode
        if entrando_em_edicao:
            self._dados_originais = {
                "nome": self.empresa.nome,
                "cnpj": self.empresa.cnpj,
                "telefone": self.empresa.telefone,
                "email": self.empresa.email,
                "endereco": self.empresa.endereco,
                "logo": self.empresa.logo,
            }
            self.cnpj_edit.setText(self._somente_digitos(self._cnpj_armazenado))
            self.telefone_edit.setText(self._somente_digitos(self._telefone_armazenado))

        self.edit_mode = edit_mode

        campos = [
            self.nome_edit,
            self.cnpj_edit,
            self.telefone_edit,
            self.email_edit,
            self.endereco_edit,
        ]

        for campo in campos:
            campo.setReadOnly(not edit_mode)
            campo.setProperty("modoEmpresa", "edicao" if edit_mode else "leitura")
            estilo = campo.style()
            if estilo is not None:
                estilo.unpolish(campo)
                estilo.polish(campo)
            campo.update()

        self.action_frame.setVisible(edit_mode)
        self.btn_editar.setVisible(not edit_mode)

        self.btn_selecionar_logo.setEnabled(edit_mode)
        self.btn_remover_logo.setEnabled(edit_mode)
        self.logo_label.setEnabled(edit_mode)
        self.logo_label.setCursor(
            Qt.CursorShape.PointingHandCursor
            if edit_mode
            else Qt.CursorShape.ArrowCursor
        )

        if edit_mode:
            self.nome_edit.setFocus()
            self.nome_edit.selectAll()
        else:
            self.btn_editar.setText("Editar")
        self.atualizar_logo()

    def toggle_edit(self):
        self.toggle_edit_mode(True)

    def cancelar_edicao(self):
        dados = getattr(self, "_dados_originais", None)
        if dados is not None:
            for chave, valor in dados.items():
                setattr(self.empresa, chave, valor)
        self.logo_path = None
        self._logo_removido = False
        self.carregar_configuracoes()
        self.toggle_edit_mode(False)
        QMessageBox.information(
            self, "Edição Cancelada", "As alterações foram descartadas."
        )

    def carregar_configuracoes(self):
        """Carrega as configurações nos campos"""
        self._cnpj_armazenado = self.empresa.cnpj or ""
        self._telefone_armazenado = self.empresa.telefone or ""
        self.nome_edit.setText(self.empresa.nome or "")
        self.cnpj_edit.setText(self._formatar_cnpj(self._cnpj_armazenado))
        self.telefone_edit.setText(self._formatar_telefone(self._telefone_armazenado))
        self.email_edit.setText(self.empresa.email or "")
        self.endereco_edit.setText(self.empresa.endereco or "")
        self.logo_path = None
        self._logo_removido = False
        self.atualizar_logo()
        self.atualizar_header_logo()

    @staticmethod
    def _somente_digitos(valor):
        return re.sub(r"\D", "", valor or "")

    @classmethod
    def _formatar_cnpj(cls, valor):
        digitos = cls._somente_digitos(valor)
        if len(digitos) != 14:
            return valor or ""
        return (
            f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/"
            f"{digitos[8:12]}-{digitos[12:]}"
        )

    @classmethod
    def _formatar_telefone(cls, valor):
        digitos = cls._somente_digitos(valor)
        if len(digitos) == 11:
            return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
        if len(digitos) == 10:
            return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
        return valor or ""

    @classmethod
    def _valor_para_persistir(cls, texto, original):
        digitos = cls._somente_digitos(texto)
        if digitos == cls._somente_digitos(original):
            return original
        return digitos

    def selecionar_logo(self, event=None):
        if not self.edit_mode:
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar Logo",
            "",
            "Imagens (*.png *.jpg *.jpeg *.bmp *.gif);;Todos os arquivos (*)",
        )

        if file_path:
            self.logo_path = file_path
            self._logo_removido = False
            pixmap = QPixmap(file_path)
            if not pixmap.isNull():
                pixmap = pixmap.scaled(
                    186,
                    110,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.logo_label.setPixmap(pixmap)
                self.logo_label.setText("")

    def remover_logo(self):
        if not self.edit_mode:
            return

        resposta = QMessageBox.question(
            self,
            "Remover Logo",
            "Tem certeza que deseja remover o logo da empresa?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if resposta == QMessageBox.StandardButton.Yes:
            self.logo_path = None
            self._logo_removido = True
            self.logo_label.clear()
            self.logo_label.setText("Sem logo\nClique para selecionar")

    def salvar_configuracoes(self):
        try:
            if not self.nome_edit.text().strip():
                QMessageBox.warning(self, "Aviso", "O nome da empresa é obrigatório!")
                return

            self.empresa.nome = self.nome_edit.text().strip()
            self.empresa.cnpj = self._valor_para_persistir(
                self.cnpj_edit.text(), self._cnpj_armazenado
            )
            self.empresa.telefone = self._valor_para_persistir(
                self.telefone_edit.text(), self._telefone_armazenado
            )
            self.empresa.email = self.email_edit.text().strip()
            self.empresa.endereco = self.endereco_edit.text().strip()

            if self.logo_path:
                with open(self.logo_path, "rb") as f:
                    self.empresa.logo = f.read()
            elif self._logo_removido:
                self.empresa.logo = None

            self.empresa.salvar()
            self.empresa_alterada.emit(self.empresa.nome)

            self.carregar_configuracoes()
            self.toggle_edit_mode(False)

            QMessageBox.information(
                self, "Sucesso", "Configurações salvas com sucesso!"
            )

        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Erro ao salvar configurações: {e!s}")

    # ========== MÉTODOS DE BACKUP/RESTAURAÇÃO ==========

    def _criar_backup(self):
        """Abre diálogo para criar backup manual"""
        try:
            dialog = BackupDialog(self)
            dialog.setWindowTitle("Criar Backup Manual")
            dialog.backup_realizado.connect(self._backup_concluido)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Erro ao abrir diálogo de backup: {e!s}"
            )

    def _restaurar_backup(self):
        """Abre diálogo para restaurar backup"""
        try:
            dialog = RestoreBackupDialog(self)
            dialog.setWindowTitle("Restaurar Backup")
            dialog.restore_completed.connect(self._restauracao_concluida)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Erro ao abrir diálogo de restauração: {e!s}"
            )

    def _backup_concluido(self, backup_path):
        """Chamado quando backup é criado com sucesso"""
        if backup_path:  # Pode ser string vazia
            self.ultimo_backup_label.setText(self._texto_ultimo_backup())

    def _restauracao_concluida(self):
        """Fecha o sistema para aplicar a restauração na próxima inicialização."""
        self._reiniciar_sistema()

    def _reiniciar_sistema(self):
        """Reinicia o sistema após restauração"""
        # Emite código especial para reinício (100)
        from PyQt6.QtWidgets import QApplication

        QApplication.exit(100)
