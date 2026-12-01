import os
import sqlite3
import zipfile
from datetime import datetime
from types import SimpleNamespace
from typing import cast

import pytest
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QApplication, QMessageBox, QSplitter

from mainerp.data.database import Database
from mainerp.data.db_utils import DatabaseManager
from mainerp.data.restore import preparar_restauracao
from mainerp.ui.dialogs.restore_backup_dialog import (
    RestoreBackupDialog,
    VerifyBackupThread,
)


def test_rejeita_banco_incompleto_antes_de_restaurar(tmp_path):
    parcial = tmp_path / "parcial.db"
    conn = sqlite3.connect(parcial)
    conn.execute("CREATE TABLE clientes (id INTEGER)")
    conn.close()
    atual = tmp_path / "atual.db"
    database = Database(str(atual))
    database.close_connection()
    antes = atual.read_bytes()

    assert not DatabaseManager._verify_database(parcial)
    assert not VerifyBackupThread(str(parcial))._get_db_info()["is_valid"]
    with pytest.raises(ValueError, match="inválido"):
        preparar_restauracao(parcial, atual)
    assert atual.read_bytes() == antes


def test_rejeita_quatro_tabelas_essenciais_sem_esquema_completo(tmp_path):
    parcial = tmp_path / "parcial.db"
    conn = sqlite3.connect(parcial)
    for tabela in ("clientes", "produtos", "vendas", "duplicatas"):
        conn.execute(f"CREATE TABLE {tabela} (id INTEGER)")
    conn.commit()
    conn.close()
    atual = tmp_path / "atual.db"
    banco = Database(str(atual))
    banco.close_connection()
    antes = atual.read_bytes()

    assert not DatabaseManager._verify_database(parcial)
    with pytest.raises(ValueError, match="inválido"):
        preparar_restauracao(parcial, atual)
    assert atual.read_bytes() == antes


def test_rejeita_versao_de_esquema_futura(tmp_path):
    arquivo = tmp_path / "futuro.db"
    banco = Database(str(arquivo))
    banco.get_connection().execute("PRAGMA user_version=9999")
    banco.close_connection()
    assert not DatabaseManager._verify_database(arquivo)


def test_rejeita_zip_com_banco_incompleto(tmp_path):
    parcial = tmp_path / "parcial.db"
    conn = sqlite3.connect(parcial)
    conn.execute("CREATE TABLE clientes (id INTEGER)")
    conn.close()
    arquivo = tmp_path / "backup.zip"
    with zipfile.ZipFile(arquivo, "w") as zipf:
        zipf.write(parcial, "erp.db")

    assert not VerifyBackupThread(str(arquivo))._get_zip_info()["is_valid"]


def test_rejeita_zip_com_multiplos_bancos(tmp_path):
    banco = tmp_path / "erp.db"
    database = Database(str(banco))
    database.close_connection()
    arquivo = tmp_path / "backup.zip"
    with zipfile.ZipFile(arquivo, "w") as zipf:
        zipf.write(banco, "primeiro.db")
        zipf.write(banco, "segundo.DB")

    resultado = VerifyBackupThread(str(arquivo))._get_zip_info()
    assert not resultado["is_valid"]
    assert "exatamente um" in resultado["error"]


def test_aceita_banco_criado_pelo_sistema_e_rejeita_corrompido(tmp_path):
    arquivo = tmp_path / "erp.db"
    database = Database(str(arquivo))
    database.close_connection()
    assert DatabaseManager._verify_database(arquivo)
    assert VerifyBackupThread(str(arquivo))._get_db_info()["is_valid"]

    arquivo.write_bytes(b"arquivo corrompido")
    assert not DatabaseManager._verify_database(arquivo)
    assert not VerifyBackupThread(str(arquivo))._get_db_info()["is_valid"]


def test_aceita_dados_validos_e_migra_apenas_uma_copia(tmp_path, monkeypatch):
    arquivo = tmp_path / "legado.db"
    with monkeypatch.context() as patch:
        patch.setattr(Database, "MIGRACOES", Database.MIGRACOES[:2])
        banco = Database(str(arquivo))
        conn = banco.get_connection()
        conn.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente de teste')")
        conn.execute(
            "INSERT INTO vendas (id, cliente_id, total, desconto) VALUES (1, 1, 10, -1)"
        )
        conn.execute("INSERT INTO vendas (id, cliente_id, total) VALUES (2, NULL, 0)")
        conn.commit()
        banco.close_connection()
    antes = arquivo.read_bytes()

    assert DatabaseManager._verify_database(arquivo)
    assert VerifyBackupThread(str(arquivo))._get_db_info()["is_valid"]
    assert arquivo.read_bytes() == antes
    with sqlite3.connect(arquivo) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (2,)
        assert "total_centavos" not in {
            coluna[1] for coluna in conn.execute("PRAGMA table_info(vendas)")
        }


@pytest.mark.parametrize("valor", ["valor invalido", 1.5])
def test_rejeita_valor_monetario_nao_inteiro(tmp_path, valor):
    arquivo = tmp_path / "invalido.db"
    database = Database(str(arquivo))
    conn = database.get_connection()
    conn.execute("INSERT INTO vendas (id, total_centavos) VALUES (1, 1000)")
    conn.execute("UPDATE vendas SET total_centavos = ? WHERE id = 1", (valor,))
    conn.commit()
    database.close_connection()

    assert not DatabaseManager._verify_database(arquivo)
    assert not VerifyBackupThread(str(arquivo))._get_db_info()["is_valid"]


def test_zip_invalido_nao_altera_banco_ou_cria_pendencia(tmp_path):
    atual = tmp_path / "atual.db"
    database = Database(str(atual))
    database.close_connection()
    origem = tmp_path / "origem.db"
    database = Database(str(origem))
    conn = database.get_connection()
    conn.execute("INSERT INTO vendas (id, total_centavos) VALUES (1, 1000)")
    conn.execute("UPDATE vendas SET total_centavos = 1.5 WHERE id = 1")
    conn.commit()
    database.close_connection()
    arquivo = tmp_path / "backup.zip"
    with zipfile.ZipFile(arquivo, "w") as zf:
        zf.write(origem, "erp.db")
    antes = atual.read_bytes()

    assert not VerifyBackupThread(str(arquivo))._get_zip_info()["is_valid"]
    with pytest.raises(ValueError, match="inválido"):
        preparar_restauracao(arquivo, atual)
    assert atual.read_bytes() == antes
    assert not (tmp_path / "atual.db.restauracao-pendente.db").exists()


def test_rejeita_referencia_orfa_em_backup(tmp_path):
    arquivo = tmp_path / "orfao.db"
    database = Database(str(arquivo))
    database.close_connection()
    conn = sqlite3.connect(arquivo)
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("INSERT INTO vendas (id, cliente_id) VALUES (1, 999)")
    conn.commit()
    assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert conn.execute("PRAGMA foreign_key_check").fetchone() is not None
    conn.close()
    assert not DatabaseManager._verify_database(arquivo)
    atual = tmp_path / "atual.db"
    database = Database(str(atual))
    database.close_connection()
    antes = atual.read_bytes()
    with pytest.raises(ValueError, match="inválido"):
        preparar_restauracao(arquivo, atual)
    assert atual.read_bytes() == antes
    assert not (tmp_path / "atual.db.restauracao-pendente.db").exists()


@pytest.mark.parametrize("atividade", ["verify_thread", "restore_thread"])
def test_nao_interrompe_thread_ao_fechar(atividade, monkeypatch):
    dialogo = cast(
        RestoreBackupDialog,
        SimpleNamespace(verify_thread=None, restore_thread=None),
    )
    dialogo._pode_fechar = lambda: RestoreBackupDialog._pode_fechar(dialogo)
    setattr(dialogo, atividade, SimpleNamespace(isRunning=lambda: True))
    evento = QCloseEvent()
    RestoreBackupDialog.closeEvent(dialogo, evento)
    assert not evento.isAccepted()


@pytest.mark.parametrize("atividade", ["verify_thread", "restore_thread"])
def test_nao_interrompe_thread_ao_cancelar(atividade, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        RestoreBackupDialog, "_carregar_backups_locais", lambda self: None
    )
    dialogo = RestoreBackupDialog()
    setattr(dialogo, atividade, SimpleNamespace(isRunning=lambda: True))
    dialogo.show()

    dialogo.reject()

    assert dialogo.isVisible()
    assert "Aguarde" in dialogo.status_label.text()
    setattr(dialogo, atividade, None)
    dialogo.close()
    app.processEvents()


def test_launcher_antigo_nao_prepara_restauracao(monkeypatch):
    app = QApplication.instance() or QApplication([])
    avisos = []
    monkeypatch.setenv("MAINERP_LAUNCHER", "1")
    monkeypatch.delenv("MAINERP_RESTORE_PROTOCOL", raising=False)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: avisos.append(args))
    monkeypatch.setattr(
        RestoreBackupDialog, "_carregar_backups_locais", lambda self: None
    )
    dialogo = RestoreBackupDialog()
    dialogo.backup_info = {"is_valid": True}

    RestoreBackupDialog._iniciar_restauracao(dialogo)

    assert len(avisos) == 1
    assert "launcher" in avisos[0][2]
    dialogo.close()
    app.processEvents()


def test_interface_de_restauracao_prioriza_leitura_e_fluxo(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    atual = tmp_path / "dados" / "erp.db"
    pasta_backups = atual.parent / "backups"
    pasta_backups.mkdir(parents=True)
    arquivos = [
        pasta_backups / "backup_automatico_antigo.db",
        pasta_backups / "backup_manual_recente.zip",
        pasta_backups / "pre_restore_anterior.db",
    ]
    arquivos[0].write_bytes(b"db")
    with zipfile.ZipFile(arquivos[1], "w") as backup:
        backup.writestr("erp.db", b"db")
    arquivos[2].write_bytes(b"db")
    for indice, arquivo in enumerate(arquivos):
        os.utime(arquivo, (1_700_000_000 + indice, 1_700_000_000 + indice))

    monkeypatch.setattr(
        "mainerp.ui.dialogs.restore_backup_dialog.obter_config",
        lambda: SimpleNamespace(obter_caminho_banco=lambda: str(atual)),
    )
    dialogo = RestoreBackupDialog()
    dialogo.show()
    app.processEvents()

    assert dialogo.selecao_panel.height() == 200
    assert dialogo.info_panel.height() == 175
    assert dialogo.status_panel.height() == 48
    assert not dialogo.findChildren(QSplitter)
    cabecalho_vertical = dialogo.backups_table.verticalHeader()
    assert cabecalho_vertical is not None and cabecalho_vertical.isHidden()
    assert dialogo.backups_table.rowCount() == 3
    textos = {}
    for linha, coluna in ((0, 0), (0, 2), (0, 3), (1, 3), (2, 3)):
        item = dialogo.backups_table.item(linha, coluna)
        assert item is not None
        textos[linha, coluna] = item.text()
    assert textos[0, 0] == arquivos[2].name
    assert textos[0, 2].count("/") == 1
    assert textos[0, 3] == "Pré-restore"
    assert textos[1, 3] == "ZIP"
    assert textos[2, 3] == "Automático"

    dialogo.filtro_backup.setText("automatico")
    assert [dialogo.backups_table.isRowHidden(i) for i in range(3)] == [
        True,
        True,
        False,
    ]
    dialogo.filtro_backup.clear()

    caminho = str(arquivos[1])
    dialogo._processar_arquivo_selecionado(caminho)
    assert dialogo.file_label.toolTip() == caminho
    assert dialogo.file_label.text() != caminho

    dialogo._verificacao_concluida(
        {
            "is_valid": True,
            "path": caminho,
            "size_mb": 1.25,
            "modified": datetime(2026, 11, 20, 23, 48),
            "type": "zip",
            "schema_version": 4,
            "tables": ["clientes", "produtos"],
            "record_counts": {"clientes": 12, "produtos": 8},
        }
    )
    assert dialogo.btn_restore.isEnabled()
    assert dialogo.status_label.property("estadoVisual") == "sucesso"
    assert dialogo.resumo_label.text() == "2 tabelas · 20 registros · 0 erros · ZIP"
    assert dialogo.info_table.rowCount() == 6
    assert dialogo.progress_bar.width() == 260
    assert dialogo.progress_bar.height() == 4
    assert dialogo.status_label.font().pixelSize() <= 12

    dialogo.close()
    app.processEvents()


class _DatabaseEsquema4(Database):
    MIGRACOES = Database.MIGRACOES[:4]


def test_aceita_backup_do_esquema_anterior_as_devolucoes(tmp_path):
    arquivo = tmp_path / "esquema4.db"
    banco = _DatabaseEsquema4(str(arquivo))
    conn = banco.get_connection()
    conn.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
    conn.commit()
    banco.close_connection()

    assert DatabaseManager._verify_database(arquivo)
    with sqlite3.connect(arquivo) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (4,)


def test_rejeita_backup_do_esquema_5_sem_tabela_de_devolucoes(tmp_path):
    arquivo = tmp_path / "esquema5.db"
    banco = Database(str(arquivo))
    conn = banco.get_connection()
    conn.execute("DROP TABLE movimentos_vale")
    conn.commit()
    banco.close_connection()

    assert not DatabaseManager._verify_database(arquivo)
