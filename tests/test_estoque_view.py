"""Tela Estoque: movimentações de todos os produtos, filtros e ajuste."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from mainerp.data.database import Database
from mainerp.data.models.inventario import Inventario
from mainerp.data.models.movimentacao_estoque import (
    AJUSTE_ENTRADA,
    MovimentacaoEstoque,
)
from mainerp.data.models.produto import Produto
from mainerp.ui.tabela import _AjusteColunaPrincipal
from mainerp.ui.views import estoque_view
from mainerp.ui.views.estoque_view import EstoqueView, MovimentacoesView

MOVIMENTACOES = (
    # produto, data e hora, tipo, quantidade, saldo, origem
    (1, "2026-01-10 00:00:00", "EP", 5, 5, "Pedido nº 1"),
    (1, "2026-01-11 23:59:59", "SV", -2, 3, "Venda nº 1"),
    (2, "2026-01-12 10:30:00", "EM", 4, 4, "Ajuste: ACHADO"),
)


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "estoque.db"))
    for modulo in ("mainerp.data.database_utils", "mainerp.data.models.base_model"):
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.executemany(
            "INSERT INTO produtos (id, nome, cor, estoque, ea) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "CALÇA", "AZUL", 3, "2000000000015"),
                (2, "BLUSA", None, 4, "2000000000022"),
            ],
        )
        cursor.executemany(
            "INSERT INTO movimentacoes_estoque "
            "(produto_id, data_hora, tipo, quantidade, saldo, origem) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            MOVIMENTACOES,
        )
    yield database
    database.close_connection()


@pytest.fixture
def tela(app: QApplication, banco: Database) -> Iterator[MovimentacoesView]:
    view = MovimentacoesView()
    yield view
    view.deleteLater()


def _coluna(tela: MovimentacoesView, coluna: int) -> list[str]:
    textos = []
    for linha in range(tela.tabela.rowCount()):
        item = tela.tabela.item(linha, coluna)
        assert item is not None
        textos.append(item.text())
    return textos


@pytest.mark.parametrize(
    ("inicio", "fim", "origens"),
    [
        (None, None, ["Ajuste: ACHADO", "Venda nº 1", "Pedido nº 1"]),
        (date(2026, 1, 11), None, ["Ajuste: ACHADO", "Venda nº 1"]),
        # Os dias de início e fim entram inteiros.
        (date(2026, 1, 10), date(2026, 1, 11), ["Venda nº 1", "Pedido nº 1"]),
        (date(2026, 1, 13), None, []),
    ],
)
def test_listar_periodo(
    banco: Database, inicio: date | None, fim: date | None, origens: list[str]
) -> None:
    movimentacoes = MovimentacaoEstoque.listar_periodo(inicio, fim)
    assert [mov.origem for mov in movimentacoes] == origens


def test_abre_nos_ultimos_30_dias_e_filtra(tela: MovimentacoesView) -> None:
    assert tela.tabela.rowCount() == 0
    assert not tela.btn_limpar.isEnabled()

    tela.data_inicio.setText("10/01/2026")
    assert _coluna(tela, 0) == [
        "12/01/2026 10:30",
        "11/01/2026 23:59",
        "10/01/2026 00:00",
    ]
    assert _coluna(tela, 3) == ["", "AZUL", "AZUL"]
    assert _coluna(tela, 6) == ["+4", "-2", "+5"]
    assert tela.label_totais.text() == "Entradas: 9   ·   Saídas: 2"

    tela.combo_tipo.setCurrentText("Saídas")
    assert _coluna(tela, 5) == ["Saída por venda"]
    tela.combo_tipo.setCurrentText("Entrada manual")
    assert _coluna(tela, 2) == ["BLUSA"]
    tela.combo_tipo.setCurrentText("Entradas")
    tela.busca_produto.setText("calca")
    assert _coluna(tela, 8) == ["Pedido nº 1"]
    assert tela.label_totais.text() == "Entradas: 5   ·   Saídas: 0"

    # Data incompleta mantém a lista; Limpar filtros volta aos últimos 30 dias.
    tela.data_fim.setText("99/99/2026")
    assert tela.tabela.rowCount() == 1
    tela.btn_limpar.click()
    assert tela.tabela.rowCount() == 0
    assert not tela.btn_limpar.isEnabled()


@pytest.mark.parametrize("largura", range(1010, 1031))
def test_colunas_cabem_sem_rolagem_horizontal(
    tela: MovimentacoesView, largura: int
) -> None:
    """Inclui as larguras em que a redução das colunas não é exata."""
    viewport = tela.tabela.viewport()
    assert viewport is not None
    viewport.resize(largura, 400)
    ajuste = next(
        filho
        for filho in tela.tabela.children()
        if isinstance(filho, _AjusteColunaPrincipal)
    )
    ajuste.aplicar()
    colunas = range(tela.tabela.columnCount())
    assert sum(map(tela.tabela.columnWidth, colunas)) == largura


def test_busca_por_codigo_e_ean_ignora_o_periodo(
    tela: MovimentacoesView, monkeypatch: pytest.MonkeyPatch
) -> None:
    avisos: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    tela.combo_tipo.setCurrentText("Saídas")
    tela._buscar_por_codigo("1")
    assert _coluna(tela, 8) == ["Venda nº 1", "Pedido nº 1"]
    assert tela.btn_limpar.isEnabled()
    tela._buscar_por_ean("2000000000022")
    assert _coluna(tela, 8) == ["Ajuste: ACHADO"]

    for valor in ("99", "1A"):
        tela._buscar_por_codigo(valor)
    tela._buscar_por_ean("2000000000039")
    assert len(avisos) == 3
    assert tela.tabela.rowCount() == 1


def test_ajustar_estoque_escolhe_o_produto_e_atualiza_a_lista(
    tela: MovimentacoesView, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Selecao:
        def __init__(self, _parent: object) -> None: ...

        def exec(self) -> int:
            return QDialog.DialogCode.Accepted

        def get_produto_selecionado(self) -> Produto | None:
            return Produto.buscar_por_id(2)

    def confirmar(janela: estoque_view.AjusteEstoqueDialog) -> int:
        MovimentacaoEstoque.ajustar(janela._produto_id, AJUSTE_ENTRADA, 3, "COMPRA")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(estoque_view, "ProdutoSelectionDialog", Selecao)
    monkeypatch.setattr(estoque_view.AjusteEstoqueDialog, "exec", confirmar)
    tela.btn_ajustar.click()
    assert _coluna(tela, 8) == ["Ajuste: COMPRA"]
    assert _coluna(tela, 7) == ["7"]


def test_abas_recebem_o_foco_e_atualizam_ao_abrir(
    app: QApplication, banco: Database
) -> None:
    view = EstoqueView()
    assert view.focusProxy() is view.movimentacoes
    Inventario.abrir("Todos os produtos", [1, 2])
    view.abas.setCurrentWidget(view.inventario)
    assert view.focusProxy() is view.inventario
    assert view.inventario.tabela.rowCount() == 1

    MovimentacaoEstoque.ajustar(2, AJUSTE_ENTRADA, 3, "COMPRA")
    view.abas.setCurrentWidget(view.movimentacoes)
    assert view.movimentacoes.tabela.rowCount() == 1
    view.deleteLater()
