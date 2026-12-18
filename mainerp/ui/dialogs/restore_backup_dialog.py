"""
Diálogo para Restauração de Backup
"""

import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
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
from mainerp.ui.backup_widgets import BarraProgressoBackup
from mainerp.ui.dialog_base import DialogBase
from mainerp.ui.dialog_geometry import ajustar_dialogo_a_tela
from mainerp.ui.icones import icone
from mainerp.ui.styles import cores_ativas, definir_estado_visual
from mainerp.ui.tabela import fixar_altura_linhas
from mainerp.ui.theme_tokens import DIMENSOES

LARGURA_LISTA = 250
ALTURA_LINHA_COMPARACAO = 26

# Prefixo do nome do arquivo -> origem mostrada ao usuário.
ORIGENS_BACKUP = (
    ("backup_automatico_", "Automático"),
    ("backup_manual_", "Manual"),
    ("pre_restore_", "Antes de restaurar"),
    ("pre_migracao_", "Antes de atualizar"),
)

# Tabelas comparadas entre o backup e os dados de hoje, na ordem exibida.
TABELAS_COMPARADAS = (
    ("clientes", "Clientes"),
    ("fornecedores", "Fornecedores"),
    ("produtos", "Produtos"),
    ("vendas", "Vendas"),
    ("condicionais", "Condicionais"),
    ("pedidos", "Pedidos"),
    ("devolucoes", "Devoluções"),
)


def origem_backup(nome_arquivo: str) -> str:
    """Automático, Manual, Antes de restaurar ou Antes de atualizar."""
    nome = nome_arquivo.lower()
    for prefixo, origem in ORIGENS_BACKUP:
        if nome.startswith(prefixo):
            return origem
    return "Arquivo ZIP" if nome.endswith(".zip") else "Arquivo de banco"


def data_amigavel(momento: datetime, hoje: date | None = None) -> str:
    """'hoje, 09:00', 'ontem, 09:00' ou '01/12/2026, 18:30'."""
    hoje = hoje or date.today()
    hora = momento.strftime("%H:%M")
    if momento.date() == hoje:
        return f"hoje, {hora}"
    if momento.date() == hoje - timedelta(days=1):
        return f"ontem, {hora}"
    return f"{momento.strftime('%d/%m/%Y')}, {hora}"


def tamanho_amigavel(tamanho_mb: float) -> str:
    """Tamanho em MB com uma casa e vírgula; nunca mostra 0,0 MB."""
    return f"{max(tamanho_mb, 0.1):.1f} MB".replace(".", ",")


def _numero(valor: int | None) -> str:
    return "—" if valor is None else f"{valor:,}".replace(",", ".")


def _diferenca(no_backup: int | None, hoje: int | None) -> str:
    """Quanto o backup tem a mais (+) ou a menos (−) que os dados de hoje."""
    if no_backup is None or hoje is None:
        return "—"
    diferenca = no_backup - hoje
    if diferenca == 0:
        return "igual"
    sinal = "+" if diferenca > 0 else "−"
    return f"{sinal}{_numero(abs(diferenca))}"


def contar_registros_atuais(caminho_banco: str) -> dict[str, int]:
    """Conta os registros das tabelas comparadas, abrindo o banco só para leitura."""
    if not caminho_banco or not os.path.exists(caminho_banco):
        return {}
    uri = Path(caminho_banco).resolve().as_uri() + "?mode=ro"
    conexao = sqlite3.connect(uri, uri=True)
    try:
        existentes = {
            linha[0]
            for linha in conexao.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        return {
            tabela: conexao.execute(f'SELECT COUNT(*) FROM "{tabela}"').fetchone()[0]
            for tabela, _rotulo in TABELAS_COMPARADAS
            if tabela in existentes
        }
    finally:
        conexao.close()


def _completar_informacoes_banco(info: dict, caminho: str) -> dict:
    # closing: o "with" do sqlite3 só encerra a transação; sem fechar, o
    # Windows mantém o arquivo preso e a pasta temporária do ZIP não é apagada.
    with closing(sqlite3.connect(caminho)) as conexao:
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

    def __init__(self, backup_path, banco_atual: str = ""):
        super().__init__()
        self.backup_path = backup_path
        self.banco_atual = banco_atual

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

            if info.get("is_valid") and self.banco_atual:
                try:
                    info["current_counts"] = contar_registros_atuais(self.banco_atual)
                except sqlite3.Error:
                    # A comparação é informativa: sem ela, a restauração continua.
                    registrar_excecao(
                        __name__, "Falha ao contar os registros do banco atual"
                    )
                    info["current_counts"] = {}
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
                        if DatabaseManager._verify_database(extracted_db):
                            db_info = _completar_informacoes_banco({}, extracted_db)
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
        if DatabaseManager._verify_database(self.backup_path):
            info = _completar_informacoes_banco(
                {
                    "type": "db",
                    "path": self.backup_path,
                    "size_mb": os.path.getsize(self.backup_path) / (1024 * 1024),
                    "modified": datetime.fromtimestamp(
                        os.path.getmtime(self.backup_path)
                    ),
                    "is_valid": True,
                },
                self.backup_path,
            )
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
    """Lista os backups à esquerda e, à direita, o que muda ao restaurar o escolhido."""

    restore_completed = pyqtSignal()  # Sinal emitido quando restauração é concluída

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_db = obter_config().obter_caminho_banco()  # Banco atual
        self.backup_info = None
        self.verify_thread = None
        self.restore_thread = None
        self.arquivo_selecionado = ""
        self._verificacao_pendente = ""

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
        self.setWindowTitle("Restaurar backup")
        self.setMinimumSize(860, 640)

        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 20, 24, 20)

        titulo = QLabel("Restaurar backup")
        titulo.setProperty("estiloVisual", "backup-titulo")
        layout.addWidget(titulo)
        subtitulo = QLabel(
            "Escolha a cópia que quer recuperar. A verificação é automática."
        )
        subtitulo.setProperty("class", "muted")
        layout.addWidget(subtitulo)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)
        corpo.addLayout(self._criar_lista_backups())
        corpo.addWidget(self._criar_painel_detalhes(), 1)
        layout.addLayout(corpo, 1)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        btn_cancel.setProperty("class", "secondary")
        self.btn_restore = QPushButton("Restaurar este backup")
        self.btn_restore.setIcon(icone("rotate-ccw", cores_ativas().danger_text))
        self.btn_restore.setIconSize(QSize(16, 16))
        self.btn_restore.clicked.connect(self._iniciar_restauracao)
        self.btn_restore.setEnabled(False)
        self.btn_restore.setProperty("class", "danger")
        # Padrão dos diálogos: confirmar à esquerda de Cancelar.
        button_layout.addWidget(self.btn_restore)
        button_layout.addWidget(btn_cancel)
        self.setTabOrder(self.btn_restore, btn_cancel)
        layout.addLayout(button_layout)

        self._mostrar_detalhes(False)
        self._mostrar_status("", None)

    def _criar_lista_backups(self) -> QVBoxLayout:
        coluna = QVBoxLayout()
        coluna.setSpacing(8)
        rotulo = QLabel("Backups disponíveis")
        rotulo.setProperty("class", "config-field-label")
        coluna.addWidget(rotulo)

        self.backups_lista = QListWidget()
        self.backups_lista.setFixedWidth(LARGURA_LISTA)
        self.backups_lista.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.backups_lista.setSpacing(2)
        self.backups_lista.currentItemChanged.connect(self._backup_escolhido)
        coluna.addWidget(self.backups_lista, 1)

        self.lista_vazia_label = QLabel(
            "Nenhum backup na pasta do Pluma. Use “Abrir outro arquivo…”."
        )
        self.lista_vazia_label.setProperty("class", "muted")
        self.lista_vazia_label.setWordWrap(True)
        self.lista_vazia_label.setFixedWidth(LARGURA_LISTA)
        self.lista_vazia_label.setVisible(False)
        coluna.addWidget(self.lista_vazia_label)

        self.btn_outro_arquivo = QPushButton("Abrir outro arquivo…")
        self.btn_outro_arquivo.setIcon(icone("folder-open", cores_ativas().accent_text))
        self.btn_outro_arquivo.setIconSize(QSize(16, 16))
        self.btn_outro_arquivo.setProperty("class", "secondary")
        self.btn_outro_arquivo.setFixedWidth(LARGURA_LISTA)
        self.btn_outro_arquivo.clicked.connect(self._selecionar_arquivo)
        coluna.addWidget(self.btn_outro_arquivo)
        return coluna

    def _criar_painel_detalhes(self) -> QFrame:
        painel = QFrame()
        painel.setProperty("class", "config-cartao")
        lay = QVBoxLayout(painel)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)

        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(8)
        icone_backup = QLabel()
        icone_backup.setPixmap(
            icone("hard-drive-download", cores_ativas().text_primary).pixmap(18, 18)
        )
        cabecalho.addWidget(icone_backup)
        self.titulo_backup = QLabel("Nenhum backup selecionado")
        self.titulo_backup.setProperty("class", "config-cartao-titulo")
        cabecalho.addWidget(self.titulo_backup, 1)
        lay.addLayout(cabecalho)

        self.descricao_backup = QLabel(
            "Selecione um backup na lista para ver o conteúdo e compará-lo "
            "com os dados de hoje."
        )
        self.descricao_backup.setProperty("class", "muted")
        self.descricao_backup.setWordWrap(True)
        lay.addWidget(self.descricao_backup)

        self.status_label = QLabel("")
        self.status_label.setProperty("estiloVisual", "faixa")
        self.status_label.setWordWrap(True)
        lay.addWidget(self.status_label)

        self.comparacao_titulo = QLabel("O que muda se você restaurar")
        self.comparacao_titulo.setProperty("class", "config-field-label")
        lay.addWidget(self.comparacao_titulo)

        self.comparacao_table = QTableWidget(0, 4)
        self.comparacao_table.setHorizontalHeaderLabels(
            ["", "No backup", "Hoje", "Diferença"]
        )
        cabecalho_tabela = self.comparacao_table.horizontalHeader()
        assert cabecalho_tabela is not None
        cabecalho_tabela.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for coluna in (1, 2, 3):
            cabecalho_tabela.setSectionResizeMode(
                coluna, QHeaderView.ResizeMode.ResizeToContents
            )
        vertical = self.comparacao_table.verticalHeader()
        if vertical is not None:
            vertical.setVisible(False)
        self.comparacao_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.comparacao_table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        self.comparacao_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.comparacao_table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        fixar_altura_linhas(self.comparacao_table, ALTURA_LINHA_COMPARACAO)
        lay.addWidget(self.comparacao_table)

        self.aviso_label = QLabel("")
        self.aviso_label.setProperty("estiloVisual", "faixa-aviso")
        self.aviso_label.setWordWrap(True)
        lay.addWidget(self.aviso_label)

        self.confirmacao = QCheckBox(
            "Entendi que os lançamentos posteriores ao backup serão perdidos"
        )
        self.confirmacao.toggled.connect(self._atualizar_botao_restaurar)
        lay.addWidget(self.confirmacao)

        self.progress_container = QWidget()
        progress_layout = QHBoxLayout(self.progress_container)
        progress_layout.setContentsMargins(0, 0, 0, 0)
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
        lay.addWidget(self.progress_container)
        lay.addStretch()
        return painel

    def _mostrar_detalhes(self, visiveis: bool) -> None:
        """Comparação, aviso e confirmação só aparecem para um backup válido."""
        for widget in (
            self.comparacao_titulo,
            self.comparacao_table,
            self.aviso_label,
            self.confirmacao,
        ):
            widget.setVisible(visiveis)

    def _mostrar_status(self, texto: str, estado: str | None) -> None:
        self.status_label.setText(texto)
        self.status_label.setVisible(bool(texto))
        definir_estado_visual(self.status_label, estado)

    def _carregar_backups_locais(self):
        """Lista os backups da pasta do PLUMA, do mais recente ao mais antigo."""
        backups_folder = os.path.join(os.path.dirname(self.current_db), "backups")
        backups = DatabaseManager.list_backups(backups_folder)
        for backup in backups:
            self._adicionar_item(backup["path"], backup["modified"], backup["size_mb"])
        self._atualizar_lista_vazia()
        if self.backups_lista.count():
            # Começa pelo mais recente, que já é verificado.
            self.backups_lista.setCurrentRow(0)

    def _adicionar_item(
        self, caminho: str, modificado: datetime, tamanho_mb: float, inicio=False
    ) -> QListWidgetItem:
        nome = os.path.basename(caminho)
        item = QListWidgetItem(
            f"{data_amigavel(modificado).capitalize()}\n"
            f"{origem_backup(nome)} · {tamanho_amigavel(tamanho_mb)}"
        )
        item.setData(Qt.ItemDataRole.UserRole, caminho)
        item.setToolTip(caminho)
        linha = self.backups_lista.fontMetrics().lineSpacing()
        item.setSizeHint(QSize(0, 2 * linha + DIMENSOES.espacamento * 2))
        if inicio:
            self.backups_lista.insertItem(0, item)
        else:
            self.backups_lista.addItem(item)
        return item

    def _atualizar_lista_vazia(self) -> None:
        self.lista_vazia_label.setVisible(self.backups_lista.count() == 0)

    def _selecionar_arquivo(self):
        """Abre diálogo para selecionar arquivo de backup"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir arquivo de backup",
            "",
            "Arquivos de Backup (*.db *.zip);;Todos os arquivos (*.*)",
        )

        if file_path:
            self._processar_arquivo_selecionado(file_path)

    def _processar_arquivo_selecionado(self, file_path):
        """Seleciona o arquivo na lista, incluindo-o no topo se vier de fora."""
        for linha in range(self.backups_lista.count()):
            item = self.backups_lista.item(linha)
            if item is not None and os.path.normcase(
                str(item.data(Qt.ItemDataRole.UserRole))
            ) == os.path.normcase(file_path):
                self.backups_lista.setCurrentItem(item)
                return
        try:
            modificado = datetime.fromtimestamp(os.path.getmtime(file_path))
            tamanho = os.path.getsize(file_path) / (1024 * 1024)
        except OSError:
            modificado, tamanho = datetime.now(), 0.0
        item = self._adicionar_item(file_path, modificado, tamanho, inicio=True)
        self._atualizar_lista_vazia()
        self.backups_lista.setCurrentItem(item)

    def _backup_escolhido(self, atual, _anterior=None):
        if atual is None:
            return
        caminho = str(atual.data(Qt.ItemDataRole.UserRole) or "")
        if not caminho or caminho == self.arquivo_selecionado:
            return
        self.arquivo_selecionado = caminho
        self.backup_info = None
        self.confirmacao.setChecked(False)
        self._atualizar_botao_restaurar()
        self._mostrar_detalhes(False)
        nome = os.path.basename(caminho)
        self.titulo_backup.setText(nome)
        self.descricao_backup.setText(origem_backup(nome))
        self._verificar_backup()

    def _verificar_backup(self):
        """Verifica o backup selecionado em segundo plano."""
        file_path = self.arquivo_selecionado
        if not file_path:
            return
        if self.verify_thread is not None and self.verify_thread.isRunning():
            # Verifica o último escolhido assim que a verificação atual terminar.
            self._verificacao_pendente = file_path
            return

        self._verificacao_pendente = ""
        self._mostrar_status("Verificando o arquivo…", "acento")
        self.verify_thread = VerifyBackupThread(file_path, self.current_db)
        self.verify_thread.verification_complete.connect(self._verificacao_concluida)
        self.verify_thread.verification_error.connect(self._verificacao_erro)
        self.verify_thread.finished.connect(self._verificar_pendente)
        self.verify_thread.start()

    def _verificar_pendente(self):
        if self._verificacao_pendente:
            self._verificar_backup()

    def _resultado_antigo(self, caminho) -> bool:
        """Resultado de um backup que já não é o selecionado."""
        return bool(caminho) and caminho != self.arquivo_selecionado

    def _verificacao_concluida(self, info):
        """Mostra o resultado da verificação e a comparação com os dados de hoje."""
        if self._resultado_antigo(info.get("path")):
            return
        self.backup_info = info
        modificado = info.get("modified")
        nome = os.path.basename(info.get("path", self.arquivo_selecionado))
        partes = [origem_backup(nome)]
        if info.get("size_mb") is not None:
            partes.append(tamanho_amigavel(info["size_mb"]))
        if info.get("schema_version") is not None:
            partes.append(f"versão do banco {info['schema_version']}")
        self.descricao_backup.setText(" · ".join(partes))
        if isinstance(modificado, datetime):
            self.titulo_backup.setText(f"Backup de {data_amigavel(modificado)}")

        if not info.get("is_valid"):
            self._mostrar_detalhes(False)
            self._mostrar_status(
                "Este arquivo não pode ser restaurado: "
                f"{info.get('error') or 'não é um backup válido do Pluma'}.",
                "erro",
            )
            self._atualizar_botao_restaurar()
            return

        self._mostrar_status(
            "✓  Arquivo verificado: íntegro e compatível com esta versão.", "sucesso"
        )
        self._preencher_comparacao(
            info.get("record_counts", {}), info.get("current_counts", {})
        )
        quando = (
            modificado.strftime("%d/%m/%Y às %H:%M")
            if isinstance(modificado, datetime)
            else "a data do backup"
        )
        self.aviso_label.setText(
            f"Tudo o que foi lançado depois de {quando} será perdido. Antes de "
            "restaurar, o Pluma guarda uma cópia dos dados atuais; depois fecha "
            "e reabre sozinho para aplicar o backup."
        )
        self._mostrar_detalhes(True)
        self._atualizar_botao_restaurar()

    def _preencher_comparacao(self, no_backup, hoje) -> None:
        linhas = [
            (rotulo, no_backup.get(tabela), hoje.get(tabela))
            for tabela, rotulo in TABELAS_COMPARADAS
            if tabela in no_backup or tabela in hoje
        ]
        self.comparacao_table.setRowCount(len(linhas))
        for linha, (rotulo, qtd_backup, qtd_hoje) in enumerate(linhas):
            valores = [
                rotulo,
                _numero(qtd_backup),
                _numero(qtd_hoje),
                _diferenca(qtd_backup, qtd_hoje),
            ]
            for coluna, valor in enumerate(valores):
                item = QTableWidgetItem(valor)
                if coluna:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.comparacao_table.setItem(linha, coluna, item)
        # Altura exata das linhas: a comparação aparece inteira, sem rolagem.
        cabecalho = self.comparacao_table.horizontalHeader()
        altura_cabecalho = cabecalho.sizeHint().height() if cabecalho else 0
        self.comparacao_table.setFixedHeight(
            altura_cabecalho
            + len(linhas) * ALTURA_LINHA_COMPARACAO
            + 2 * self.comparacao_table.frameWidth()
        )

    def _verificacao_erro(self, mensagem_erro):
        """Chamado quando ocorre erro na verificação"""
        self.backup_info = None
        self._mostrar_detalhes(False)
        self._mostrar_status(f"Não foi possível verificar: {mensagem_erro}", "erro")
        self._atualizar_botao_restaurar()

    def _atualizar_botao_restaurar(self, *_args) -> None:
        ocupado = self.restore_thread is not None and self.restore_thread.isRunning()
        valido = bool(self.backup_info and self.backup_info.get("is_valid"))
        self.btn_restore.setEnabled(
            valido and self.confirmacao.isChecked() and not ocupado
        )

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

        if not self.confirmacao.isChecked():
            return

        self.btn_restore.setEnabled(False)
        self.backups_lista.setEnabled(False)
        self.btn_outro_arquivo.setEnabled(False)
        self.confirmacao.setEnabled(False)

        self.progress_container.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_percent.setText("0%")
        self._mostrar_status("Preparando o backup para a próxima abertura…", "acento")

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

    def _restauracao_concluida(self, mensagem):
        """Chamado quando o backup foi preparado com sucesso."""
        if self.restore_thread is not None:
            self.restore_thread.wait()
        self.progress_bar.setValue(100)
        self.progress_percent.setText("100%")
        self._mostrar_status(
            f"{mensagem}. O Pluma será fechado e a restauração aplicada na "
            "próxima abertura.",
            "sucesso",
        )

        # O sistema principal trata o reinício.
        self.restore_completed.emit()
        self.accept()

    def _restauracao_erro(self, mensagem_erro):
        """Chamado quando ocorre erro na restauração"""
        if self.restore_thread is not None:
            self.restore_thread.wait()
        self.progress_container.setVisible(False)
        self.backups_lista.setEnabled(True)
        self.btn_outro_arquivo.setEnabled(True)
        self.confirmacao.setEnabled(True)
        self._atualizar_botao_restaurar()
        self._mostrar_status(
            f"{mensagem_erro}. A preparação falhou; nenhum dado atual foi substituído.",
            "erro",
        )

    def _pode_fechar(self):
        if self.restore_thread and self.restore_thread.isRunning():
            if hasattr(self, "status_label"):
                self._mostrar_status(
                    "Aguarde a conclusão da restauração antes de fechar esta janela.",
                    "acento",
                )
            return False

        if self.verify_thread and self.verify_thread.isRunning():
            if hasattr(self, "status_label"):
                self._mostrar_status(
                    "Aguarde a conclusão da verificação antes de fechar esta janela.",
                    "acento",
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
