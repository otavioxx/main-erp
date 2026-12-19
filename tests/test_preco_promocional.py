"""Preço promocional do produto: migração, regras e cadastro."""

from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QInputDialog, QMessageBox, QPushButton

from mainerp.core.exceptions import DadoInvalido
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model, opcao_produto
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.preco_venda_dialog import solicitar_preco_venda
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


@pytest.mark.parametrize("criar", DIALOGOS)
def test_preco_normal_vem_preenchido_e_o_f7_usa_o_promocional(
    banco: Database,
    app: QApplication,
    criar: type[ProdutoVendaDialog | CondicionalDialog],
) -> None:
    codigo = _em_estoque(15.9)
    dialogo = criar()
    assert dialogo.btn_promocao.isHidden()

    dialogo.entry_codigo.setText(codigo)
    assert dialogo.entry_valor.text() == "20,00"
    assert not dialogo.btn_promocao.isHidden()
    assert dialogo.btn_promocao.text() == "Promoção: R$ 15,90 (F7)"
    dialogo.entry_valor.returnPressed.emit()
    assert _itens(dialogo) == [(1, 20, 20)]
    assert dialogo.btn_promocao.isHidden()

    # O último preço escolhido vale para todas as unidades do produto.
    dialogo.entry_codigo.setText(codigo)
    dialogo.shortcut_f7.activated.emit()
    assert dialogo.entry_valor.text() == "15,90"
    dialogo.entry_valor.returnPressed.emit()
    assert _itens(dialogo) == [(2, 15.9, 31.8)]
    dialogo.deleteLater()


@pytest.mark.parametrize("criar", DIALOGOS)
@pytest.mark.parametrize(("promocional", "fim"), [(None, None), (15.9, ONTEM)])
def test_sem_promocao_no_dia_o_botao_nao_aparece(
    banco: Database,
    app: QApplication,
    criar: type[ProdutoVendaDialog | CondicionalDialog],
    promocional: float | None,
    fim: date | None,
) -> None:
    codigo = _em_estoque(promocional, fim)
    dialogo = criar()
    dialogo.entry_codigo.setText(codigo)
    assert dialogo.btn_promocao.isHidden()
    dialogo.shortcut_f7.activated.emit()
    assert dialogo.entry_valor.text() == "20,00"
    dialogo.deleteLater()


def test_modo_retirar_da_condicional_esconde_a_promocao(
    banco: Database, app: QApplication
) -> None:
    codigo = _em_estoque(15.9)
    dialogo = CondicionalDialog()
    dialogo.entry_codigo.setText(codigo)
    assert not dialogo.btn_promocao.isHidden()
    dialogo.shortcut_f6.activated.emit()
    assert dialogo.btn_promocao.isHidden()
    dialogo.shortcut_f7.activated.emit()
    assert dialogo.entry_valor.text() == ""
    dialogo.shortcut_f6.activated.emit()
    assert not dialogo.btn_promocao.isHidden()
    dialogo.deleteLater()


def test_janela_do_preco_oferece_o_promocional(app: QApplication) -> None:
    """Produto escolhido pela busca (F3): a janela abre com o preço normal."""
    vistos: list[float] = []
    sobras: list[int] = []

    def usar_promocao() -> None:
        janela = app.activeModalWidget()
        assert isinstance(janela, QInputDialog)
        vistos.append(janela.doubleValue())
        botoes = [b for b in janela.findChildren(QPushButton) if "15,90" in b.text()]
        if botoes:
            sobras.append(botoes[0].width() - botoes[0].sizeHint().width())
            botoes[0].click()
        vistos.append(janela.doubleValue())
        janela.accept()

    QTimer.singleShot(0, usar_promocao)
    assert solicitar_preco_venda(20, preco_promocional=15.9) == 15.9
    assert vistos == [20, 15.9]
    assert sobras[0] >= 0, "o texto do botão aparece cortado"

    QTimer.singleShot(0, usar_promocao)
    assert solicitar_preco_venda(20) == 20
