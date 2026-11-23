"""
Diálogo para Restauração de Backup
"""

import os
import sqlite3
from datetime import datetime

from PyQt6.QtCore import QSize, Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog,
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
from mainerp.core.config import obter_config
from mainerp.data.db_utils import DatabaseManager
from mainerp.data.restore import preparar_restauracao
from mainerp.ui.backup_widgets import BarraProgressoBackup, CaminhoElididoLabel
from mainerp.ui.dialog_base import DialogBase
from mainerp.ui.dialog_geometry import ajustar_dialogo_a_tela
from mainerp.ui.icones import icone
from mainerp.ui.styles import cores_ativas, definir_estado_visual


class _DataBackupItem(QTableWidgetItem):
    def __lt__(self, other: QTableWidgetItem) -> bool:
        return float(self.data(Qt.ItemDataRole.UserRole) or 0) < float(
            other.data(Qt.ItemDataRole.UserRole) or 0
        )


def _completar_informacoes_banco(info: dict, caminho: str) -> dict:
    with sqlite3.connect(caminho) as conexao:
        info["schema_version"] = conexao.execute("PRAGMA user_version").fetchone()[0]
        tabelas = [
            linha[0]
            for linha in conexao.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        contagens = {}
        for tabela in tabelas:
            nome_seguro = '"' + tabela.replace('"', '""') + '"'
            contagens[tabela] = conexao.execute(
                f"SELECT COUNT(*) FROM {nome_seguro}"
            ).fetchone()[0]
        info["tables"] = tabelas
        info["record_counts"] = contagens
        info["tables_count"] = len(tabelas)
    return info


class VerifyBackupThread(QThread):
    """Thread para verificar backup em segundo plano"""

    verification_complete = pyqtSignal(dict)
    verification_error = pyqtSignal(str)

    def __init__(self, backup_path):
        super().__init__()
        self.backup_path = backup_path

    def run(self):
        try:
            if not os.path.exists(self.backup_path):
                self.verification_error.emit(
                    f"Arquivo não encontrado: {self.backup_path}"
                )
                return

            # Obter informações do backup
            if self.backup_path.lower().endswith(".zip"):
                info = self._get_zip_info()
            else:
                info = self._get_db_info()

            self.verification_complete.emit(info)

        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in VerifyBackupThread.run in dialogs/restore_backup_dialog.py",
            )
            self.verification_error.emit(f"Erro ao verificar backup: {e!s}")

    def _get_zip_info(self):
        """Obtém informações de arquivo ZIP"""
        import shutil
        import tempfile
        import zipfile

        info = {
            "type": "zip",
            "path": self.backup_path,
            "size_mb": os.path.getsize(self.backup_path) / (1024 * 1024),
            "modified": datetime.fromtimestamp(os.path.getmtime(self.backup_path)),
            "is_valid": False,
            "tables": [],
            "record_counts": {},
            "db_files": [],
        }

        try:
            with zipfile.ZipFile(self.backup_path, "r") as zipf:
                # Listar arquivos
                info["files"] = zipf.namelist()

                # Procurar arquivo .db
                db_files = [
                    item
                    for item in zipf.infolist()
                    if not item.is_dir() and item.filename.lower().endswith(".db")
                ]
                info["db_files"] = [item.filename for item in db_files]

                if len(db_files) == 1:
                    with tempfile.TemporaryDirectory() as temp_dir:
                        db_filename = db_files[0].filename
                        extracted_db = os.path.join(temp_dir, "backup.db")
                        with (
                            zipf.open(db_files[0]) as origem,
                            open(extracted_db, "wb") as destino,
                        ):
                            shutil.copyfileobj(origem, destino)

                        # Verificar o banco extraído
                        db_info = DatabaseManager.get_database_info(extracted_db)
                        if db_info and DatabaseManager._verify_database(extracted_db):
                            db_info = _completar_informacoes_banco(
                                db_info, extracted_db
                            )
                            info["is_valid"] = True
                            info["tables"] = db_info["tables"]
                            info["record_counts"] = db_info["record_counts"]
                            info["schema_version"] = db_info.get("schema_version")
                            info["db_name"] = db_filename
                else:
                    info["error"] = "O backup ZIP deve conter exatamente um banco .db"
        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in VerifyBackupThread._get_zip_info in dialogs/restore_backup_dialog.py",
            )
            info["error"] = str(e)

        return info

    def _get_db_info(self):
        """Obtém informações de arquivo .db"""
        info = DatabaseManager.get_database_info(self.backup_path)
        if info and DatabaseManager._verify_database(self.backup_path):
            info["type"] = "db"
            info["is_valid"] = True
            info = _completar_informacoes_banco(info, self.backup_path)
        else:
            info = {
                "type": "db",
                "path": self.backup_path,
                "is_valid": False,
                "error": "Arquivo de banco de dados inválido",
            }

        return info


class RestoreBackupThread(QThread):
    """Prepara o backup; a restauração é feita na próxima inicialização."""

    progress_changed = pyqtSignal(int)
    restore_complete = pyqtSignal(str)
    restore_error = pyqtSignal(str)

    def __init__(self, backup_path, target_db):
        super().__init__()
        self.backup_path = backup_path
        self.target_db = target_db

    def run(self):
        try:
            self.progress_changed.emit(10)

            # Verificar backup
            if not os.path.exists(self.backup_path):
                self.restore_error.emit(f"Arquivo não encontrado: {self.backup_path}")
                return

            self.progress_changed.emit(30)

            preparar_restauracao(self.backup_path, self.target_db)
            self.progress_changed.emit(100)
            self.restore_complete.emit(
                f"Backup preparado: {os.path.basename(self.backup_path)}"
            )

        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in RestoreBackupThread.run in dialogs/restore_backup_dialog.py",
            )
            self.restore_error.emit(f"Erro durante a restauração: {e!s}")


class RestoreBackupDialog(DialogBase):
    """Diálogo para restauração de backup"""

    restore_completed = pyqtSignal()  # Sinal emitido quando restauração é concluída

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_db = obter_config().obter_caminho_banco()  # Banco atual
        self.backup_info = None
        self.verify_thread = None
        self.restore_thread = None

        self._init_ui()
        self._carregar_backups_locais()

    def showEvent(self, event):
        """Centraliza quando o diálogo é exibido"""
        super().showEvent(event)
        # Centraliza depois que a janela já tem seu tamanho calculado
        self._centralizar_janela()

    def resizeEvent(self, event):
        """Recentraliza quando redimensionado (opcional)"""
        super().resizeEvent(event)
        self._centralizar_janela()

    def _centralizar_janela(self):
        """Centraliza a janela na tela"""
        ajustar_dialogo_a_tela(self)

    def _init_ui(self):
        """Inicializa interface do diálogo"""
        self.setWindowTitle("Restauração de Backup")
        self.setMinimumSize(760, 620)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        titulo = QLabel("Restaurar backup")
        titulo.setProperty("estiloVisual", "backup-titulo")
        layout.addWidget(titulo)
        subtitulo = QLabel("Escolha um arquivo e verifique antes de restaurar.")
        subtitulo.setProperty("class", "muted")
        layout.addWidget(subtitulo)

        self.selecao_panel = QWidget()
        self.selecao_panel.setFixedHeight(200)
        selecao_layout = QVBoxLayout(self.selecao_panel)
        selecao_layout.setContentsMargins(0, 0, 0, 0)
        selecao_layout.setSpacing(8)
        self.arquivo_selecionado = ""

        file_layout = QHBoxLayout()
        self.file_label = CaminhoElididoLabel("Nenhum arquivo selecionado")
        file_layout.addWidget(self.file_label, 1)

        btn_browse = QPushButton("Procurar...")
        btn_browse.setIcon(icone("folder-open", cores_ativas().accent_text))
        btn_browse.setIconSize(QSize(16, 16))
        btn_browse.clicked.connect(self._selecionar_arquivo)
        btn_browse.setProperty("class", "secondary")
        file_layout.addWidget(btn_browse)
        selecao_layout.addLayout(file_layout)

        filtro_layout = QHBoxLayout()
        filtro_layout.addWidget(QLabel("Buscar:"))
        self.filtro_backup = QLineEdit()
        self.filtro_backup.setPlaceholderText("Nome ou tipo do backup")
        self.filtro_backup.textChanged.connect(self._filtrar_backups)
        filtro_layout.addWidget(self.filtro_backup, 1)
        selecao_layout.addLayout(filtro_layout)

        self.backups_table = QTableWidget()
        self.backups_table.setColumnCount(4)
        self.backups_table.setHorizontalHeaderLabels(
            ["Arquivo", "Tamanho", "Data", "Tipo"]
        )
        header = self.backups_table.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSortIndicatorShown(True)
        self.backups_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.backups_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.backups_table.setAlternatingRowColors(True)
        self.backups_table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        vertical_header = self.backups_table.verticalHeader()
        if vertical_header is not None:
            vertical_header.setVisible(False)
        self.backups_table.cellDoubleClicked.connect(self._selecionar_backup_tabela)
        selecao_layout.addWidget(self.backups_table)

        self.info_panel = QWidget()
        self.info_panel.setFixedHeight(175)
        info_layout = QVBoxLayout(self.info_panel)
        info_layout.setContentsMargins(0, 0, 0, 0)
        info_layout.setSpacing(6)
        titulo_info = QLabel("Informações da verificação")
        titulo_info.setProperty("class", "config-section-title")
        info_layout.addWidget(titulo_info)
        self.resumo_label = QLabel("Selecione um backup e clique em Verificar.")
        self.resumo_label.setProperty("class", "muted")
        info_layout.addWidget(self.resumo_label)

        self.info_table = QTableWidget(0, 2)
        self.info_table.setHorizontalHeaderLabels(["Informação", "Detalhe"])
        info_header = self.info_table.horizontalHeader()
        assert info_header is not None
        info_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        info_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        info_vertical = self.info_table.verticalHeader()
        if info_vertical is not None:
            info_vertical.setVisible(False)
        self.info_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.info_table.setAlternatingRowColors(True)
        self.info_table.setMinimumHeight(110)
        info_layout.addWidget(self.info_table)

        self.progress_container = QWidget()
        progress_layout = QHBoxLayout(self.progress_container)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.addStretch()
        self.progress_bar = BarraProgressoBackup()
        self.progress_bar.setRange(0, 100)
        progress_layout.addWidget(self.progress_bar)
        self.progress_percent = QLabel("")
        self.progress_percent.setMinimumWidth(44)
        self.progress_percent.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        progress_layout.addWidget(self.progress_percent)
        progress_layout.addStretch()
        self.progress_container.setVisible(False)
        self.status_label = QLabel("")
        self.status_label.setProperty("estiloVisual", "backup-status")
        self.status_label.setWordWrap(True)

        self.status_panel = QWidget()
        self.status_panel.setFixedHeight(48)
        status_layout = QVBoxLayout(self.status_panel)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(6)
        status_layout.addWidget(self.progress_container)
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()

        layout.addWidget(self.selecao_panel)
        layout.addWidget(self.info_panel)
        layout.addWidget(self.status_panel)

        button_layout = QHBoxLayout()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        btn_cancel.setProperty("class", "secondary")
        self.btn_verify = QPushButton("Verificar backup")
        self.btn_verify.clicked.connect(self._verificar_backup)
        self.btn_verify.setEnabled(False)
        self.btn_verify.setProperty("class", "secondary")
        self.btn_restore = QPushButton("Restaurar backup")
        self.btn_restore.clicked.connect(self._iniciar_restauracao)
        self.btn_restore.setEnabled(False)
        self.btn_restore.setProperty("class", "danger")
        button_layout.addWidget(btn_cancel)
        button_layout.addStretch()
        button_layout.addWidget(self.btn_verify)
        button_layout.addWidget(self.btn_restore)
        layout.addLayout(button_layout)

    def _carregar_backups_locais(self):
        """Carrega lista de backups locais"""
        backups_folder = os.path.join(os.path.dirname(self.current_db), "backups")
        if os.path.exists(backups_folder):
            backups = DatabaseManager.list_backups(backups_folder)
            self.backups_table.setSortingEnabled(False)
            self.backups_table.setRowCount(len(backups))

            for i, backup in enumerate(backups):
                # Nome do arquivo
                name_item = QTableWidgetItem(backup["name"])
                name_item.setData(Qt.ItemDataRole.UserRole, backup["path"])

                # Tamanho
                size_item = QTableWidgetItem(f"{backup['size_mb']:.2f} MB")
                size_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )

                # Data
                date_item = _DataBackupItem(backup["modified"].strftime("%d/%m %H:%M"))
                date_item.setData(
                    Qt.ItemDataRole.UserRole, backup["modified"].timestamp()
                )

                # Tipo
                tipo = self._classificar_backup(backup)
                type_item = QTableWidgetItem(tipo)
                type_item.setData(Qt.ItemDataRole.UserRole, tipo)

                self.backups_table.setItem(i, 0, name_item)
                self.backups_table.setItem(i, 1, size_item)
                self.backups_table.setItem(i, 2, date_item)
                self.backups_table.setItem(i, 3, type_item)

            self.backups_table.setSortingEnabled(True)
            self.backups_table.sortItems(2, Qt.SortOrder.DescendingOrder)

    @staticmethod
    def _classificar_backup(backup):
        nome = backup["name"].lower()
        if nome.startswith("pre_restore_"):
            return "Pré-restore"
        if "automatico" in nome:
            return "Automático"
        return "ZIP" if backup["type"] == "zip" else "DB"

    def _filtrar_backups(self, texto):
        termo = texto.casefold()
        for linha in range(self.backups_table.rowCount()):
            nome = self.backups_table.item(linha, 0)
            tipo = self.backups_table.item(linha, 3)
            visivel = (
                not termo
                or (nome is not None and termo in nome.text().casefold())
                or (
                    tipo is not None
                    and termo in str(tipo.data(Qt.ItemDataRole.UserRole)).casefold()
                )
            )
            self.backups_table.setRowHidden(linha, not visivel)

    def _selecionar_arquivo(self):
        """Abre diálogo para selecionar arquivo de backup"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar Arquivo de Backup",
            "",
            "Arquivos de Backup (*.db *.zip);;Todos os arquivos (*.*)",
        )

        if file_path:
            self._processar_arquivo_selecionado(file_path)

    def _selecionar_backup_tabela(self, row, column):
        """Seleciona backup da tabela"""
        item = self.backups_table.item(row, 0)
        if item is None:
            return
        file_path = item.data(Qt.ItemDataRole.UserRole)
        if file_path:
            self._processar_arquivo_selecionado(file_path)

    def _processar_arquivo_selecionado(self, file_path):
        """Processa arquivo selecionado"""
        self.arquivo_selecionado = file_path
        self.file_label.definir_caminho(file_path)
        self.btn_verify.setEnabled(True)
        self.btn_restore.setEnabled(False)
        self.backup_info = None
        self.info_table.setRowCount(0)
        self.resumo_label.setText(
            "Arquivo selecionado. Clique em Verificar para continuar."
        )
        self.status_label.setText("")

    def _verificar_backup(self):
        """Verifica o arquivo de backup selecionado"""
        file_path = self.arquivo_selecionado
        if not file_path:
            QMessageBox.warning(
                self, "Aviso", "Selecione um arquivo de backup primeiro."
            )
            return

        # Desabilitar botões durante verificação
        self.btn_verify.setEnabled(False)
        self.btn_restore.setEnabled(False)

        # Mostrar progresso
        self.progress_bar.setRange(0, 0)
        self.progress_percent.setText("…")
        self.progress_container.setVisible(True)
        self.status_label.setText(
            "Verificando arquivo, estrutura e integridade do banco..."
        )
        definir_estado_visual(self.status_label, "acento")

        # Criar e iniciar thread de verificação
        self.verify_thread = VerifyBackupThread(file_path)
        self.verify_thread.verification_complete.connect(self._verificacao_concluida)
        self.verify_thread.verification_error.connect(self._verificacao_erro)
        self.verify_thread.start()

    def _verificacao_concluida(self, info):
        """Chamado quando a verificação é concluída"""
        self.backup_info = info
        self.progress_container.setVisible(False)

        if info.get("is_valid"):
            total_tables = len(info.get("tables", []))
            total_records = sum(info.get("record_counts", {}).values())
            self.resumo_label.setText(
                f"{total_tables} tabelas · {total_records:,} registros · "
                f"0 erros · {info.get('type', '').upper() or '—'}".replace(",", ".")
            )
            modificada = info.get("modified")
            detalhes = [
                ("Arquivo", os.path.basename(info["path"])),
                ("Data", modificada.strftime("%d/%m/%Y %H:%M") if modificada else "—"),
                ("Tamanho", f"{info.get('size_mb', 0):.2f} MB"),
                ("Versão do banco", str(info.get("schema_version", "—"))),
            ]
            detalhes.extend(
                (tabela, str(info.get("record_counts", {}).get(tabela, 0)))
                for tabela in info.get("tables", [])
            )
            self._preencher_informacoes(detalhes)

            self.btn_restore.setEnabled(True)
            self.status_label.setText("Backup verificado e válido para restauração.")
            definir_estado_visual(self.status_label, "sucesso")
        else:
            self._preencher_informacoes(
                [("Erro", info.get("error", "Arquivo inválido"))]
            )
            self.resumo_label.setText(
                f"0 tabelas · 0 registros · 1 erro · "
                f"{info.get('type', '').upper() or '—'}"
            )
            self.status_label.setText("Backup inválido. Não pode ser restaurado.")
            definir_estado_visual(self.status_label, "erro")

        self.btn_verify.setEnabled(True)

    def _preencher_informacoes(self, linhas):
        self.info_table.setRowCount(len(linhas))
        for linha, (rotulo, detalhe) in enumerate(linhas):
            self.info_table.setItem(linha, 0, QTableWidgetItem(rotulo))
            self.info_table.setItem(linha, 1, QTableWidgetItem(detalhe))

    def _verificacao_erro(self, mensagem_erro):
        """Chamado quando ocorre erro na verificação"""
        self.progress_container.setVisible(False)
        self.btn_verify.setEnabled(True)

        self._preencher_informacoes([("Erro", mensagem_erro)])
        self.resumo_label.setText("0 tabelas · 0 registros · 1 erro · —")
        self.status_label.setText(f"Erro na verificação: {mensagem_erro}")
        definir_estado_visual(self.status_label, "erro")

    def _iniciar_restauracao(self):
        """Inicia o processo de restauração"""
        if not self.backup_info or not self.backup_info.get("is_valid"):
            QMessageBox.warning(self, "Aviso", "Verifique o backup antes de restaurar.")
            return

        if (
            os.environ.get("MAINERP_LAUNCHER") == "1"
            and os.environ.get("MAINERP_RESTORE_PROTOCOL") != "1"
        ):
            QMessageBox.critical(
                self,
                "Atualização do launcher necessária",
                "Atualize o launcher com o instalador antes de restaurar um backup. "
                "Nenhum dado foi alterado.",
            )
            return

        # Confirmar restauração
        reply = QMessageBox.warning(
            self,
            "CONFIRMAR RESTAURAÇÃO",
            "ATENÇÃO: Esta ação irá SUBSTITUIR o banco de dados atual!\n\n"
            "• Todos os dados atuais serão perdidos\n"
            "• O sistema será fechado e a restauração ocorrerá na próxima abertura\n"
            "• Um backup do estado atual será criado antes da restauração\n\n"
            "Deseja continuar?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Desabilitar botões
        self.btn_verify.setEnabled(False)
        self.btn_restore.setEnabled(False)

        # Mostrar progresso
        self.progress_container.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_percent.setText("0%")

        self.status_label.setText(
            "Preparando o backup para aplicação na próxima abertura..."
        )
        definir_estado_visual(self.status_label, "acento")

        # Criar e iniciar thread de restauração
        self.restore_thread = RestoreBackupThread(
            self.backup_info["path"], self.current_db
        )
        self.restore_thread.progress_changed.connect(
            self._atualizar_progresso_restauracao
        )
        self.restore_thread.restore_complete.connect(self._restauracao_concluida)
        self.restore_thread.restore_error.connect(self._restauracao_erro)
        self.restore_thread.start()

    def _atualizar_progresso_restauracao(self, valor):
        """Atualiza a barra de progresso da restauração"""
        self.progress_bar.setValue(valor)
        self.progress_percent.setText(f"{valor}%")

        # Atualizar mensagem de status
        if valor < 30:
            self.status_label.setText("Preparando restauração…")
        elif valor < 60:
            self.status_label.setText("Validando backup…")
        elif valor < 90:
            self.status_label.setText("Preparando restauração…")
        else:
            self.status_label.setText("Finalizando restauração…")

    def _restauracao_concluida(self, mensagem):
        """Chamado quando o backup foi preparado com sucesso."""
        if self.restore_thread is not None:
            self.restore_thread.wait()
        self.progress_bar.setValue(100)
        self.progress_percent.setText("100%")

        self.status_label.setText(
            f"{mensagem}\n\nO sistema será fechado; a restauração será aplicada "
            "antes da próxima abertura."
        )
        definir_estado_visual(self.status_label, "sucesso")

        # Emitir sinal de restauração concluída
        self.restore_completed.emit()

        # Fechar o diálogo
        self.accept()

        # O sistema principal deve tratar o reinício

    def _restauracao_erro(self, mensagem_erro):
        """Chamado quando ocorre erro na restauração"""
        self.btn_verify.setEnabled(True)
        self.btn_restore.setEnabled(True)
        self.progress_container.setVisible(False)

        self.status_label.setText(
            f"Erro durante a restauração: {mensagem_erro}\n\n"
            "A preparação falhou; nenhum dado atual foi substituído."
        )
        definir_estado_visual(self.status_label, "erro")

    def _pode_fechar(self):
        if self.restore_thread and self.restore_thread.isRunning():
            if hasattr(self, "status_label"):
                self.status_label.setText(
                    "Aguarde a conclusão da restauração antes de fechar esta janela."
                )
            return False

        if self.verify_thread and self.verify_thread.isRunning():
            if hasattr(self, "status_label"):
                self.status_label.setText(
                    "Aguarde a conclusão da verificação antes de fechar esta janela."
                )
            return False

        return True

    def reject(self):
        if self._pode_fechar():
            super().reject()

    def closeEvent(self, event):
        """Intercepta o fechamento da janela"""
        if self._pode_fechar():
            event.accept()
        else:
            event.ignore()
