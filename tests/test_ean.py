"""EAN-13 automático e único dos produtos."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.core.exceptions import DadoInvalido
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.ean import (
    digito_verificador,
    ean13_valido,
    ean_interno,
    validar_ean,
)
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog

EAN_FORNECEDOR = "7891234567895"
OUTRO_EAN = "7890000000017"


class DatabaseEsquema8(Database):
    MIGRACOES = Database.MIGRACOES[:8]


class DatabaseEsquema9(Database):
    MIGRACOES = Database.MIGRACOES[:9]


# ---------- Regras ----------


def test_ean_interno_e_digito_verificador() -> None:
    assert digito_verificador("789123456789") == "5"
    assert ean_interno(1) == "2000000000015"
    assert ean_interno(654) == "2000000006543"
    assert ean13_valido(ean_interno(99_999_999_999))
    for codigo in (0, 10**11):
        with pytest.raises(ValueError, match="fora da faixa"):
            ean_interno(codigo)


@pytest.mark.parametrize(
    ("texto", "codigo", "esperado"),
    [
        ("", None, ""),
        ("   ", 5, ""),
        (" 789 1234567895 ", None, EAN_FORNECEDOR),
        ("2000000000053", 5, "2000000000053"),
    ],
)
def test_ean_aceito(texto: str, codigo: int | None, esperado: str) -> None:
    assert ean_interno(5) == "2000000000053"
    assert validar_ean(texto, codigo) == esperado


@pytest.mark.parametrize(
    ("texto", "codigo", "mensagem"),
    [
        ("789123456789", None, "13 dígitos"),
        ("78912345678951", None, "13 dígitos"),
        ("789123456789A", None, "13 dígitos"),
        ("7891234567890", None, "dígito verificador"),
        ("2000000000053", None, "reservados"),
        ("2000000000053", 6, "reservados"),
    ],
)
def test_ean_recusado(texto: str, codigo: int | None, mensagem: str) -> None:
    with pytest.raises(ValueError, match=mensagem):
        validar_ean(texto, codigo)


# ---------- Modelo ----------


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "ean.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: None))
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: False)
    )
    yield database
    database.close_connection()


def _produto(ea: str = "", nome: str = "CAMISA") -> Produto:
    return Produto(nome=nome, preco_custo=10, preco_venda=20, cor="AZUL", ea=ea)


def _ea_gravado(banco: Database, produto_id: int | None) -> str:
    linha = (
        banco.get_connection()
        .execute("SELECT ea FROM produtos WHERE id = ?", (produto_id,))
        .fetchone()
    )
    assert linha is not None
    return linha[0]


def test_produto_sem_ean_recebe_o_automatico(banco: Database) -> None:
    produto = _produto()
    produto.salvar()
    assert produto.id is not None
    assert produto.ea == ean_interno(produto.id)
    assert _ea_gravado(banco, produto.id) == ean_interno(produto.id)

    # Apagar o EAN na edição restaura o automático.
    produto.ea = EAN_FORNECEDOR
    produto.salvar()
    assert _ea_gravado(banco, produto.id) == EAN_FORNECEDOR
    produto.ea = "  "
    produto.salvar()
    assert _ea_gravado(banco, produto.id) == ean_interno(produto.id)


def test_ean_digitado_e_gravado_sem_espacos(banco: Database) -> None:
    produto = _produto(" 7891234567895 ")
    produto.salvar()
    assert produto.ea == EAN_FORNECEDOR
    assert _ea_gravado(banco, produto.id) == EAN_FORNECEDOR


def test_dois_produtos_nunca_tem_o_mesmo_ean(banco: Database) -> None:
    primeiro = _produto(EAN_FORNECEDOR)
    primeiro.salvar()

    with pytest.raises(DadoInvalido, match="já é usado pelo produto 1 - CAMISA") as e:
        _produto(EAN_FORNECEDOR, "BLUSA").salvar()
    assert e.value.campo == "ea"

    segundo = _produto("", "BLUSA")
    segundo.salvar()
    segundo.ea = EAN_FORNECEDOR
    with pytest.raises(DadoInvalido, match="já é usado"):
        segundo.salvar()
    # O EAN automático de outro produto também é recusado.
    segundo.ea = ean_interno(1)
    with pytest.raises(DadoInvalido, match="reservados"):
        segundo.salvar()
    assert _ea_gravado(banco, segundo.id) == ean_interno(2)

    # O banco também recusa o repetido, mesmo gravado sem passar pelo modelo.
    with pytest.raises(sqlite3.IntegrityError), banco.transacao() as cursor:
        cursor.execute("UPDATE produtos SET ea = ? WHERE id = 2", (EAN_FORNECEDOR,))


def test_ean_invalido_novo_e_recusado_sem_gravar(banco: Database) -> None:
    with pytest.raises(DadoInvalido, match="dígito verificador"):
        _produto("7891234567890").salvar()
    assert banco.get_connection().execute(
        "SELECT COUNT(*) FROM produtos"
    ).fetchone() == (0,)


def test_ean_antigo_fora_do_padrao_so_e_conferido_ao_mudar(banco: Database) -> None:
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_custo_centavos, "
            "preco_venda_centavos, estoque, ea) VALUES (1, 'CAMISA', 1000, 2000, 5, "
            "'12345')"
        )
    produto = Produto.buscar_por_id(1)
    assert produto is not None

    # Salvar sem mudar o EAN, inativar e reativar continuam funcionando.
    produto.estoque = 0
    produto.salvar()
    produto.inativar()
    produto.reativar()
    assert _ea_gravado(banco, 1) == "12345"

    produto.ea = "123456"
    with pytest.raises(DadoInvalido, match="13 dígitos"):
        produto.salvar()
    assert _ea_gravado(banco, 1) == "12345"


# ---------- Migração 9 ----------


def test_migracao_9_da_um_ean_unico_a_cada_produto(tmp_path: Path) -> None:
    caminho = tmp_path / "esquema8.db"
    banco = DatabaseEsquema8(str(caminho))
    conn = banco.get_connection()
    conn.executemany(
        "INSERT INTO produtos (id, nome, ea) VALUES (?, ?, ?)",
        [
            (1, "SEM EAN", None),
            (2, "VAZIO", ""),
            (3, "COM ESPACOS", " 7891234567895 "),
            (4, "REPETIDO", "7891234567895"),
            (5, "FAIXA RESERVADA", ean_interno(9)),
            (6, "PROPRIO AUTOMATICO", ean_interno(6)),
            (7, "FORA DO PADRAO", "123"),
        ],
    )
    conn.commit()
    banco.close_connection()

    banco = DatabaseEsquema9(str(caminho))
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == 9
        eans = dict(conn.execute("SELECT id, ea FROM produtos").fetchall())
        assert eans == {
            1: ean_interno(1),
            2: ean_interno(2),
            3: EAN_FORNECEDOR,
            4: ean_interno(4),
            5: ean_interno(5),
            6: ean_interno(6),
            7: "123",
        }
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE produtos SET ea = '123' WHERE id = 1")
        conn.rollback()
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v8_para_v9_*.db"))


# ---------- Cadastro do produto ----------


@pytest.fixture
def dialogo(banco: Database, app: QApplication) -> Iterator[ProdutoDialog]:
    janela = ProdutoDialog()
    yield janela
    janela.close()
    janela.deleteLater()
    app.processEvents()


def _preencher(dialogo: ProdutoDialog, nome: str, ea: str = "") -> None:
    dialogo.nome_edit.setText(nome)
    dialogo._mostrar_opcao(dialogo.cor_combo, "AZUL")
    dialogo._mostrar_opcao(dialogo.tamanho_combo, "M")
    dialogo.preco_custo_spin.setValue(10)
    dialogo.preco_venda_spin.setValue(20)
    dialogo.ea_edit.setText(ea)


def test_cadastro_recusa_ean_repetido_e_volta_ao_campo(
    banco: Database, dialogo: ProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    _produto(OUTRO_EAN).salvar()
    avisos: list[str] = []

    def aviso(*args: object) -> QMessageBox.StandardButton:
        avisos.append(str(args[2]))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", aviso)
    dialogo.show()
    _preencher(dialogo, "BLUSA", OUTRO_EAN)
    dialogo._salvar_produto()

    assert avisos and "já é usado pelo produto 1" in avisos[-1]
    # focusWidget, e não hasFocus: no CI (offscreen) a janela não fica ativa.
    assert dialogo.focusWidget() is dialogo.ea_edit
    assert dialogo.result() != ProdutoDialog.DialogCode.Accepted


def test_cadastro_em_lote_nao_copia_o_ean(
    banco: Database, dialogo: ProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    avisos: list[object] = []
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args))
    dialogo.cadastro_lote_checkbox.setChecked(True)
    _preencher(dialogo, "BLUSA", EAN_FORNECEDOR)
    dialogo._salvar_produto()
    assert dialogo.ea_edit.text() == ""

    dialogo._salvar_produto()
    eans = [
        ea
        for (ea,) in banco.get_connection().execute(
            "SELECT ea FROM produtos ORDER BY id"
        )
    ]
    assert eans == [EAN_FORNECEDOR, ean_interno(2)]
    assert not avisos
