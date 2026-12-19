"""Preço promocional do produto: migração, regras e cadastro."""

from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from mainerp.core.exceptions import DadoInvalido
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model, opcao_produto
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs import condicional_dialog_operations, venda_dialog_operations
from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.preco_venda_dialog import PrecoVendaDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog

INICIO = date(2026, 12, 10)
FIM = date(2026, 12, 24)


class DatabaseEsquema11(Database):
    MIGRACOES = Database.MIGRACOES[:11]


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "promocao.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(opcao_produto, "obter_database", lambda: database)
    # Mínimo de R$ 18,00 com custo de R$ 10,00: a promoção pode ficar abaixo.
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: 80.0))
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: False)
    )
    monkeypatch.setattr(Produto, "campos_obrigatorios", staticmethod(lambda: ()))
    yield database
    database.close_connection()


def _produto(
    promocional: float | None, inicio: date | None = None, fim: date | None = None
) -> Produto:
    return Produto(
        nome="CAMISA",
        preco_custo=10,
        preco_venda=20,
        preco_promocional=promocional,
        promocao_inicio=inicio,
        promocao_fim=fim,
    )


def _promocao(
    produto_id: int | None,
) -> tuple[float | None, date | None, date | None]:
    produto = Produto.buscar_por_id(produto_id)
    assert produto is not None
    return produto.preco_promocional, produto.promocao_inicio, produto.promocao_fim


def test_migracao_12_so_acrescenta_colunas_em_branco(tmp_path: Path) -> None:
    caminho = str(tmp_path / "esquema11.db")
    banco = DatabaseEsquema11(caminho)
    conn = banco.get_connection()
    conn.execute(
        "INSERT INTO produtos (nome, preco_venda_centavos, estoque) "
        "VALUES ('CAMISA', 2000, 7)"
    )
    conn.commit()
    antes = conn.execute("SELECT * FROM produtos").fetchall()
    banco.close_connection()

    banco = Database(caminho)
    try:
        assert banco.versao_esquema() >= 12
        depois = banco.get_connection().execute("SELECT * FROM produtos").fetchall()
        assert depois == [(*linha, None, None, None) for linha in antes]
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v11_*.db"))


@pytest.mark.parametrize(
    ("inicio", "fim"), [(None, None), (INICIO, None), (None, FIM), (INICIO, FIM)]
)
def test_grava_altera_e_remove_a_promocao(
    banco: Database, inicio: date | None, fim: date | None
) -> None:
    produto = _produto(15.9, inicio, fim)
    produto.salvar()
    assert _promocao(produto.id) == (15.9, inicio, fim)

    produto.preco_promocional = 12.5
    produto.salvar()
    assert _promocao(produto.id) == (12.5, inicio, fim)

    # Inativar e reativar gravam o produto e mantêm a promoção.
    produto.inativar()
    produto.reativar()
    assert _promocao(produto.id) == (12.5, inicio, fim)

    produto.preco_promocional = produto.promocao_inicio = produto.promocao_fim = None
    produto.salvar()
    assert _promocao(produto.id) == (None, None, None)


@pytest.mark.parametrize(
    ("promocional", "inicio", "fim", "campo"),
    [
        (0, None, None, "preco_promocional"),
        (-1, None, None, "preco_promocional"),
        (20, None, None, "preco_promocional"),
        (25, None, None, "preco_promocional"),
        (None, INICIO, None, "preco_promocional"),
        (15, FIM, INICIO, "promocao_fim"),
    ],
)
def test_recusa_promocao_invalida(
    banco: Database,
    promocional: float | None,
    inicio: date | None,
    fim: date | None,
    campo: str,
) -> None:
    with pytest.raises(DadoInvalido) as erro:
        _produto(promocional, inicio, fim).salvar()
    assert erro.value.campo == campo
    assert Produto.buscar_todos() == []


def test_baixar_o_preco_de_venda_ate_a_promocao_e_recusado(banco: Database) -> None:
    produto = _produto(19)
    produto.salvar()
    produto.preco_venda = 19

    with pytest.raises(DadoInvalido, match="Ajuste ou remova a promoção"):
        produto.salvar()

    gravado = Produto.buscar_por_id(produto.id)
    assert gravado is not None
    assert (gravado.preco_venda, gravado.preco_promocional) == (20, 19)


@pytest.mark.parametrize(
    ("promocional", "inicio", "fim", "hoje", "vigente"),
    [
        (None, None, None, INICIO, False),
        (15, None, None, INICIO, True),
        (15, INICIO, FIM, date(2026, 12, 9), False),
        (15, INICIO, FIM, INICIO, True),
        (15, INICIO, FIM, FIM, True),
        (15, INICIO, FIM, date(2026, 12, 25), False),
        (15, INICIO, None, date(2027, 6, 1), True),
        (15, None, FIM, date(2026, 1, 1), True),
        (15, INICIO, INICIO, INICIO, True),
    ],
)
def test_periodo_da_promocao(
    promocional: float | None,
    inicio: date | None,
    fim: date | None,
    hoje: date,
    vigente: bool,
) -> None:
    assert _produto(promocional, inicio, fim).promocao_vigente(hoje) is vigente


# ---------- Cadastro ----------


def test_cadastro_mostra_grava_e_remove_a_promocao(
    banco: Database, app: QApplication
) -> None:
    produto = _produto(15.9, INICIO, FIM)
    produto.salvar()
    dialogo = ProdutoDialog(Produto.buscar_por_id(produto.id))
    assert dialogo.preco_promocional_spin.value() == 15.9
    assert dialogo.promocao_inicio_edit.text() == "10/12/2026"
    assert dialogo.promocao_fim_edit.text() == "24/12/2026"

    dialogo.promocao_fim_edit.setText("31/12/2026")
    dialogo._salvar_produto()
    assert _promocao(produto.id) == (15.9, INICIO, date(2026, 12, 31))

    dialogo = ProdutoDialog(Produto.buscar_por_id(produto.id))
    dialogo.preco_promocional_spin.setValue(0)
    dialogo.promocao_inicio_edit.clear()
    dialogo.promocao_fim_edit.clear()
    dialogo._salvar_produto()
    assert _promocao(produto.id) == (None, None, None)


def test_cadastro_avisa_data_invalida_e_nao_grava(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    avisos: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    dialogo = ProdutoDialog()
    dialogo.nome_edit.setText("CAMISA")
    dialogo.preco_custo_spin.setValue(10)
    dialogo.preco_venda_spin.setValue(20)
    dialogo.preco_promocional_spin.setValue(15)
    dialogo.promocao_inicio_edit.setText("31/02/2026")

    dialogo._salvar_produto()

    assert len(avisos) == 1
    assert "início da promoção" in avisos[0]
    assert Produto.buscar_todos() == []


# ---------- Venda e condicional ----------

DIALOGOS = [ProdutoVendaDialog, CondicionalDialog]
ONTEM = date.today() - timedelta(days=1)


def _em_estoque(promocional: float | None, fim: date | None = None) -> str:
    """Produto com 5 peças; devolve o código digitado na entrada rápida."""
    produto = _produto(promocional, None, fim)
    produto.estoque = 5
    return str(produto.salvar())


def _itens(
    dialogo: ProdutoVendaDialog | CondicionalDialog,
) -> list[tuple[int, float, float]]:
    return [
        (item["quantidade"], item["preco"], item["subtotal"])
        for item in dialogo.produtos_selecionados
    ]


class _Escolhas(list[int | None]):
    """Linhas a escolher em cada abertura da janela (``None`` cancela)."""

    aberturas = 0


@pytest.fixture
def escolhas(monkeypatch: pytest.MonkeyPatch) -> _Escolhas:
    fila = _Escolhas()

    def responder(janela: PrecoVendaDialog) -> int:
        fila.aberturas += 1
        linha = fila.pop(0)
        if linha is None:
            return QDialog.DialogCode.Rejected
        janela.tabela.selectRow(linha)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(PrecoVendaDialog, "exec", responder)
    return fila


def _incluir(
    dialogo: ProdutoVendaDialog | CondicionalDialog, codigo: str, qtde: str = "1"
) -> None:
    dialogo.entry_codigo.setText(codigo)
    dialogo.entry_quantidade.setText(qtde)
    dialogo.entry_quantidade.returnPressed.emit()


@pytest.mark.parametrize("criar", DIALOGOS)
def test_com_promocao_escolhe_um_dos_dois_precos(
    banco: Database,
    app: QApplication,
    escolhas: _Escolhas,
    criar: type[ProdutoVendaDialog | CondicionalDialog],
) -> None:
    codigo = _em_estoque(15.9)
    dialogo = criar()
    escolhas.extend([0, 1, None])
    _incluir(dialogo, codigo)
    assert _itens(dialogo) == [(1, 20, 20)]

    # O último preço escolhido vale para todas as unidades do produto.
    _incluir(dialogo, codigo)
    assert _itens(dialogo) == [(2, 15.9, 31.8)]

    # Cancelar não inclui e mantém o que foi digitado.
    _incluir(dialogo, codigo, "2")
    assert _itens(dialogo) == [(2, 15.9, 31.8)]
    assert dialogo.entry_codigo.text() == codigo
    assert dialogo.entry_quantidade.text() == "2"
    dialogo.deleteLater()


@pytest.mark.parametrize("criar", DIALOGOS)
@pytest.mark.parametrize(("promocional", "fim"), [(None, None), (15.9, ONTEM)])
def test_sem_promocao_no_dia_usa_o_preco_do_cadastro_sem_perguntar(
    banco: Database,
    app: QApplication,
    escolhas: _Escolhas,
    criar: type[ProdutoVendaDialog | CondicionalDialog],
    promocional: float | None,
    fim: date | None,
) -> None:
    dialogo = criar()
    _incluir(dialogo, _em_estoque(promocional, fim), "2")
    assert _itens(dialogo) == [(2, 20, 40)]
    assert escolhas.aberturas == 0
    dialogo.deleteLater()


def test_sem_estoque_avisa_antes_de_perguntar_o_preco(
    banco: Database,
    app: QApplication,
    escolhas: _Escolhas,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    avisos: list[object] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    dialogo = ProdutoVendaDialog()
    _incluir(dialogo, _em_estoque(15.9), "6")
    assert len(avisos) == 1
    assert escolhas.aberturas == 0
    dialogo.deleteLater()


@pytest.mark.parametrize(
    ("criar", "modulo"),
    [
        (ProdutoVendaDialog, venda_dialog_operations),
        (CondicionalDialog, condicional_dialog_operations),
    ],
)
def test_busca_pede_a_quantidade_e_so_pergunta_o_preco_com_promocao(
    banco: Database,
    app: QApplication,
    escolhas: _Escolhas,
    monkeypatch: pytest.MonkeyPatch,
    criar: type[ProdutoVendaDialog | CondicionalDialog],
    modulo: ModuleType,
) -> None:
    """Produto escolhido pela busca (F3)."""
    monkeypatch.setattr(modulo, "solicitar_quantidade", lambda *_a, **_k: 2)
    dialogo = criar()
    normal = Produto.buscar_por_id(int(_em_estoque(None)))
    promocao = Produto.buscar_por_id(int(_em_estoque(15.9)))
    assert normal is not None and promocao is not None

    dialogo._processar_produto(normal)
    assert escolhas.aberturas == 0
    escolhas.append(1)
    dialogo._processar_produto(promocao)
    assert _itens(dialogo) == [(2, 20, 40), (2, 15.9, 31.8)]
    # O preço escolhido vale só para o movimento.
    assert promocao.preco_venda == 20
    dialogo.deleteLater()


def test_janela_abre_no_preco_normal_e_aceita_o_teclado(app: QApplication) -> None:
    janela = PrecoVendaDialog("CAMISA", 20, 15.9)
    janela.show()
    textos = [
        [
            item.text() if (item := janela.tabela.item(linha, coluna)) else ""
            for coluna in (0, 1)
        ]
        for linha in (0, 1)
    ]
    assert textos == [["Normal", "R$ 20,00"], ["Promocional", "R$ 15,90"]]
    assert janela.preco() == 20
    QTest.keyClick(janela.tabela, Qt.Key.Key_Down)  # type: ignore[reportCallIssue]
    assert janela.preco() == 15.9
    QTest.keyClick(janela.tabela, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    assert janela.result() == QDialog.DialogCode.Accepted
    janela.deleteLater()
