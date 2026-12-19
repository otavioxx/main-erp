import os
import sqlite3
import zipfile
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QApplication, QListWidget, QMessageBox, QTableWidget

from mainerp.data.database import Database
from mainerp.data.db_utils import DatabaseManager
from mainerp.data.restore import preparar_restauracao
from mainerp.ui.dialogs.restore_backup_dialog import (
    RestoreBackupDialog,
    VerifyBackupThread,
    contar_registros_atuais,
    data_amigavel,
    origem_backup,
    tamanho_amigavel,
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


@pytest.mark.parametrize(
    ("promocional", "aceito"), [(None, True), (990, True), (9.5, False), ("x", False)]
)
def test_preco_promocional_pode_ficar_vazio_no_backup(
    tmp_path: Path, promocional: float | str | None, aceito: bool
) -> None:
    arquivo = tmp_path / "erp.db"
    database = Database(str(arquivo))
    conn = database.get_connection()
    conn.execute(
        "INSERT INTO produtos (nome, preco_custo_centavos, preco_venda_centavos, "
        "preco_promocional_centavos) VALUES ('Produto', 100, 2000, ?)",
        (promocional,),
    )
    conn.commit()
    database.close_connection()

    assert DatabaseManager._verify_database(arquivo) is aceito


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


def test_textos_amigaveis_dos_backups():
    hoje = date(2026, 12, 3)
    assert data_amigavel(datetime(2026, 12, 3, 9, 5), hoje) == "hoje, 09:05"
    assert data_amigavel(datetime(2026, 12, 2, 18, 30), hoje) == "ontem, 18:30"
    assert data_amigavel(datetime(2026, 11, 25, 10, 12), hoje) == "25/11/2026, 10:12"
    assert origem_backup("backup_automatico_20261203_0900_x.db") == "Automático"
    assert origem_backup("backup_manual_20261201.db") == "Manual"
    assert origem_backup("pre_restore_20261125.db") == "Antes de restaurar"
    assert origem_backup("pre_migracao_v4_para_v5_x.db") == "Antes de atualizar"
    assert origem_backup("Copia.ZIP") == "Arquivo ZIP"
    assert origem_backup("copia.db") == "Arquivo de banco"
    assert tamanho_amigavel(0.8) == "0,8 MB"
    assert tamanho_amigavel(0.01) == "0,1 MB"


def test_conta_registros_atuais_sem_alterar_o_banco(tmp_path):
    arquivo = tmp_path / "erp.db"
    banco = Database(str(arquivo))
    conn = banco.get_connection()
    conn.executemany("INSERT INTO clientes (nome) VALUES (?)", [("A",), ("B",)])
    conn.commit()
    banco.close_connection()
    antes = arquivo.read_bytes()

    contagens = contar_registros_atuais(str(arquivo))

    assert contagens["clientes"] == 2
    assert contagens["vendas"] == 0
    assert arquivo.read_bytes() == antes
    arquivo.unlink()  # nenhuma conexão ficou aberta
    assert contar_registros_atuais(str(arquivo)) == {}


def test_verificacao_de_zip_apaga_copia_temporaria_e_compara_com_hoje(tmp_path):
    atual = tmp_path / "erp.db"
    banco = Database(str(atual))
    conn = banco.get_connection()
    conn.execute("INSERT INTO clientes (nome) VALUES ('ATUAL')")
    conn.commit()
    banco.close_connection()
    arquivo = tmp_path / "backup.zip"
    with zipfile.ZipFile(arquivo, "w") as zipf:
        zipf.write(atual, "erp.db")
    resultados = []
    thread = VerifyBackupThread(str(arquivo), str(atual))
    thread.verification_complete.connect(resultados.append)

    thread.run()

    assert resultados[0]["is_valid"]
    assert "error" not in resultados[0]
    assert resultados[0]["current_counts"]["clientes"] == 1


def _dialogo_com_backups(tmp_path, monkeypatch):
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
    verificados = []
    monkeypatch.setattr(
        RestoreBackupDialog,
        "_verificar_backup",
        lambda self: verificados.append(self.arquivo_selecionado),
    )
    return RestoreBackupDialog(), arquivos, verificados


def _texto_item(lista: QListWidget, linha: int) -> str:
    item = lista.item(linha)
    assert item is not None
    return item.text()


def _texto_celula(tabela: QTableWidget, linha: int, coluna: int) -> str:
    item = tabela.item(linha, coluna)
    assert item is not None
    return item.text()


def _info_valida(caminho):
    return {
        "is_valid": True,
        "path": caminho,
        "size_mb": 1.25,
        "modified": datetime(2026, 11, 20, 23, 48),
        "type": "zip",
        "schema_version": 6,
        "record_counts": {"clientes": 12, "produtos": 8, "vendas": 1320},
        "current_counts": {"clientes": 15, "produtos": 8, "vendas": 1351},
    }


def test_lista_backups_com_data_e_origem_e_verifica_ao_selecionar(
    tmp_path, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    dialogo, arquivos, verificados = _dialogo_com_backups(tmp_path, monkeypatch)
    dialogo.show()
    app.processEvents()

    textos = [_texto_item(dialogo.backups_lista, i) for i in range(3)]
    assert textos[0].endswith("Antes de restaurar · 0,1 MB")
    assert textos[1].split("\n")[1].startswith("Manual")
    assert textos[2].split("\n")[1].startswith("Automático")
    assert (
        textos[0].split("\n")[0]
        == data_amigavel(datetime.fromtimestamp(1_700_000_002)).capitalize()
    )
    assert not dialogo.lista_vazia_label.isVisible()
    # Abre com o mais recente selecionado e já em verificação.
    assert dialogo.backups_lista.currentRow() == 0
    assert verificados == [str(arquivos[2])]
    assert not dialogo.comparacao_table.isVisible()
    assert not dialogo.btn_restore.isEnabled()

    dialogo.backups_lista.setCurrentRow(1)
    assert verificados[-1] == str(arquivos[1])
    assert dialogo.titulo_backup.text() == arquivos[1].name

    dialogo.close()
    app.processEvents()


def test_backup_valido_mostra_comparacao_e_exige_confirmacao(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    dialogo, arquivos, _ = _dialogo_com_backups(tmp_path, monkeypatch)
    dialogo.show()
    dialogo.backups_lista.setCurrentRow(1)
    caminho = str(arquivos[1])

    dialogo._verificacao_concluida(_info_valida(caminho))
    app.processEvents()

    assert dialogo.titulo_backup.text() == "Backup de 20/11/2026, 23:48"
    assert dialogo.descricao_backup.text() == "Manual · 1,2 MB · versão do banco 6"
    assert dialogo.status_label.property("estadoVisual") == "sucesso"
    tabela = dialogo.comparacao_table
    assert tabela.isVisible() and tabela.rowCount() == 3
    linhas = [
        [_texto_celula(tabela, linha, coluna) for coluna in range(4)]
        for linha in range(3)
    ]
    assert linhas == [
        ["Clientes", "12", "15", "−3"],
        ["Produtos", "8", "8", "igual"],
        ["Vendas", "1.320", "1.351", "−31"],
    ]
    barra = tabela.verticalScrollBar()
    assert barra is not None and barra.maximum() == 0
    assert "20/11/2026 às 23:48" in dialogo.aviso_label.text()
    assert not dialogo.btn_restore.isEnabled()

    dialogo.confirmacao.setChecked(True)
    assert dialogo.btn_restore.isEnabled()

    # Trocar de backup desfaz a confirmação.
    dialogo.backups_lista.setCurrentRow(0)
    assert not dialogo.confirmacao.isChecked()
    assert not dialogo.btn_restore.isEnabled()
    dialogo.close()
    app.processEvents()


def test_resultado_de_backup_anterior_e_ignorado_e_invalido_nao_restaura(
    tmp_path, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    dialogo, arquivos, _ = _dialogo_com_backups(tmp_path, monkeypatch)
    dialogo.show()
    assert dialogo.arquivo_selecionado == str(arquivos[2])

    dialogo._verificacao_concluida(_info_valida(str(arquivos[1])))
    assert dialogo.backup_info is None
    assert not dialogo.comparacao_table.isVisible()

    dialogo._verificacao_concluida(
        {"is_valid": False, "path": str(arquivos[2]), "error": "banco incompleto"}
    )
    assert "banco incompleto" in dialogo.status_label.text()
    assert dialogo.status_label.property("estadoVisual") == "erro"
    assert not dialogo.confirmacao.isVisible()
    assert not dialogo.btn_restore.isEnabled()
    dialogo.close()
    app.processEvents()


def test_arquivo_externo_entra_no_topo_da_lista(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    dialogo, arquivos, verificados = _dialogo_com_backups(tmp_path, monkeypatch)
    externo = tmp_path / "pendrive" / "copia.zip"
    externo.parent.mkdir()
    externo.write_bytes(b"zip")

    dialogo._processar_arquivo_selecionado(str(externo))
    assert dialogo.backups_lista.count() == 4
    primeiro = dialogo.backups_lista.item(0)
    assert primeiro is not None and "Arquivo ZIP" in primeiro.text()
    assert verificados[-1] == str(externo)

    # Um arquivo que já está na lista só é selecionado.
    dialogo._processar_arquivo_selecionado(str(arquivos[0]))
    assert dialogo.backups_lista.count() == 4
    assert verificados[-1] == str(arquivos[0])
    dialogo.close()
    app.processEvents()


def test_sem_backups_orienta_abrir_arquivo(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        "mainerp.ui.dialogs.restore_backup_dialog.obter_config",
        lambda: SimpleNamespace(obter_caminho_banco=lambda: str(tmp_path / "erp.db")),
    )
    dialogo = RestoreBackupDialog()
    dialogo.show()
    app.processEvents()

    assert dialogo.backups_lista.count() == 0
    assert dialogo.lista_vazia_label.isVisible()
    assert dialogo.btn_outro_arquivo.isEnabled()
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


def test_informacoes_de_backup_db_e_zip_validos(tmp_path):
    """Caracterização (F-010): conteúdo devolvido para .db e .zip válidos."""
    banco = tmp_path / "erp.db"
    database = Database(str(banco))
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (nome) VALUES ('Ana')")
    database.close_connection()
    arquivo_zip = tmp_path / "backup.zip"
    with zipfile.ZipFile(arquivo_zip, "w") as zipf:
        zipf.write(banco, "erp.db")
    versao = Database.MIGRACOES[-1][0]

    info_db = VerifyBackupThread(str(banco))._get_db_info()
    assert info_db["type"] == "db"
    assert info_db["is_valid"] is True
    assert info_db["path"] == str(banco)
    assert info_db["size_mb"] == banco.stat().st_size / (1024 * 1024)
    assert info_db["modified"] == datetime.fromtimestamp(banco.stat().st_mtime)
    assert info_db["schema_version"] == versao
    assert "clientes" in info_db["tables"]
    assert info_db["tables_count"] == len(info_db["tables"])
    assert info_db["record_counts"]["clientes"] == 1
    assert set(info_db["record_counts"]) == set(info_db["tables"])

    info_zip = VerifyBackupThread(str(arquivo_zip))._get_zip_info()
    assert info_zip["is_valid"] is True
    assert info_zip["db_name"] == "erp.db"
    assert info_zip["schema_version"] == versao
    assert info_zip["tables"] == info_db["tables"]
    assert info_zip["record_counts"] == info_db["record_counts"]
