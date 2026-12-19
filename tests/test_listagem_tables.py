import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import (
    QApplication,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from mainerp.ui.tabela import ajustar_coluna_principal, configurar_interacao_listagem
from mainerp.ui.table_items import NumericTableWidgetItem
from mainerp.ui.views.cliente_view import ClienteView
from mainerp.ui.views.fornecedor_view import FornecedorView

CASES = [
    (
        ClienteView,
        "_carregar_clientes",
        "tabela_clientes",
        ["Código", "Nome", "CPF/CNPJ", "Endereço", "Telefone", "E-mail", "Observação"],
        [70, None, 130, 250, 110, 200, 180],
    ),
    (
        FornecedorView,
        "_carregar_fornecedores",
        "tabela_fornecedores",
        ["Código", "Nome", "CNPJ", "Telefone", "E-mail", "Observação"],
        [70, None, 130, 110, 250, 350],
    ),
]


@pytest.fixture(params=CASES, ids=["clientes", "fornecedores"])
def listagem(request, monkeypatch, app):
    view_class, load_method, table_name, headers, widths = request.param
    monkeypatch.setattr(view_class, load_method, lambda self: None)
    view = view_class()
    view.resize(1600, 600)
    view.show()
    app.processEvents()
    yield view, getattr(view, table_name), headers, widths
    view.close()
    view.deleteLater()
    app.processEvents()


def test_listagem_mantem_configuracao_de_colunas_e_aparencia(listagem):
    _, table, labels, widths = listagem
    assert table.columnCount() == len(labels)
    header = table.horizontalHeader()
    vertical = table.verticalHeader()
    assert header is not None
    assert vertical is not None
    for column, (label, width) in enumerate(zip(labels, widths, strict=True)):
        item = table.horizontalHeaderItem(column)
        assert item is not None
        assert item.text() == label
        assert header.sectionResizeMode(column) == QHeaderView.ResizeMode.Fixed
        if width is not None:
            assert table.columnWidth(column) == width
    assert not vertical.isVisible()
    assert vertical.defaultSectionSize() == 22
    assert vertical.minimumSectionSize() == 22
    assert vertical.maximumSectionSize() == 22
    assert vertical.sectionResizeMode(0) == QHeaderView.ResizeMode.Fixed
    assert table.alternatingRowColors()
    assert table.styleSheet() == ""
    assert table.selectionBehavior() == QTableWidget.SelectionBehavior.SelectRows
    assert table.selectionMode() == QTableWidget.SelectionMode.SingleSelection
    assert table.editTriggers() == QTableWidget.EditTrigger.NoEditTriggers
    assert table.isSortingEnabled()
    assert table.verticalScrollMode() == QTableWidget.ScrollMode.ScrollPerItem


def test_listagem_ordena_seleciona_e_navega_pelo_scroll(listagem, app):
    _, table, _, _ = listagem
    table.setSortingEnabled(False)
    table.setRowCount(3)
    for row, number in enumerate([10, 2, 1]):
        table.setItem(row, 0, NumericTableWidgetItem(str(number)))
    assert [table.rowHeight(i) for i in range(3)] == [22, 22, 22]
    table.setSortingEnabled(True)
    table.sortItems(0, Qt.SortOrder.AscendingOrder)
    values = []
    for row in range(3):
        item = table.item(row, 0)
        assert item is not None
        values.append(item.text())
    assert values == ["1", "2", "10"]

    changes = []
    table.currentCellChanged.connect(lambda *args: changes.append(args))
    table.setCurrentCell(0, 0)
    viewport = table.viewport()
    assert viewport is not None
    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(viewport, event)
    app.processEvents()
    assert table.currentRow() == 1
    assert changes[-1][:2] == (1, 0)
    assert len(table.selectionModel().selectedRows()) == 1


def test_coluna_nome_clientes_ocupa_espaco_disponivel_com_largura_minima(
    monkeypatch, app
):
    monkeypatch.setattr(ClienteView, "_carregar_clientes", lambda self: None)
    view = ClienteView()
    view.resize(1600, 600)
    view.show()
    app.processEvents()
    table = view.tabela_clientes
    viewport = table.viewport()
    assert viewport is not None
    larguras_fixas = [table.columnWidth(i) for i in (0, 2, 3, 4, 5, 6)]
    soma_fixas = sum(larguras_fixas)

    def verificar():
        assert table.columnWidth(1) == max(200, viewport.width() - soma_fixas)
        assert [table.columnWidth(i) for i in (0, 2, 3, 4, 5, 6)] == larguras_fixas

    verificar()
    view.resize(900, 600)
    app.processEvents()
    verificar()
    horizontal_scrollbar = table.horizontalScrollBar()
    assert horizontal_scrollbar is not None
    assert horizontal_scrollbar.maximum() > 0
    view.resize(1400, 600)
    app.processEvents()
    verificar()
    table.setRowCount(100)
    app.processEvents()
    verificar()
    table.setRowCount(0)
    app.processEvents()
    verificar()
    view.close()
    view.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("largura", [960, 985, 1071, 1200])
def test_observacao_de_fornecedores_encolhe_antes_do_nome(
    monkeypatch: pytest.MonkeyPatch, app: QApplication, largura: int
) -> None:
    monkeypatch.setattr(FornecedorView, "_carregar_fornecedores", lambda self: None)
    view = FornecedorView()
    view.resize(1600, 600)
    view.show()
    app.processEvents()
    table = view.tabela_fornecedores
    viewport = table.viewport()
    assert viewport is not None
    view.resize(view.width() + largura - viewport.width(), 600)
    app.processEvents()
    assert viewport.width() == largura
    assert table.columnWidth(1) >= 280
    assert sum(map(table.columnWidth, range(table.columnCount()))) == largura
    view.close()
    view.deleteLater()
    app.processEvents()


def test_coluna_principal_encolhe_as_flexiveis_antes_de_rolar(app) -> None:
    """Como em Produtos: Cor (2) e Fornecedor (4) encolhem até 120 px antes de a
    Descrição (1) ficar abaixo de 240 px; com espaço, voltam às larguras normais."""
    tabela = QTableWidget(0, 5)
    larguras = {0: 70, 2: 180, 3: 100, 4: 180}
    for coluna, largura in larguras.items():
        tabela.setColumnWidth(coluna, largura)
    ajustar_coluna_principal(tabela, 1, minimo=240, minimos={2: 120, 4: 120})
    tabela.show()
    viewport = tabela.viewport()
    assert viewport is not None

    def larguras_atuais() -> list[int]:
        return [tabela.columnWidth(i) for i in range(5)]

    tabela.resize(1200, 300)
    app.processEvents()
    assert larguras_atuais()[2:] == [180, 100, 180]
    assert tabela.columnWidth(1) == viewport.width() - 530

    # Faltam 60 px para a Descrição: Cor e Fornecedor cedem 30 px cada.
    borda = tabela.width() - viewport.width()
    tabela.resize(530 + 240 - 60 + borda, 300)
    app.processEvents()
    assert tabela.columnWidth(1) == 240
    assert (tabela.columnWidth(2), tabela.columnWidth(4)) == (150, 150)

    # Sem espaço nem para os mínimos: tudo no mínimo e rolagem horizontal.
    tabela.resize(500, 300)
    app.processEvents()
    assert larguras_atuais() == [70, 240, 120, 100, 120]
    barra = tabela.horizontalScrollBar()
    assert barra is not None and barra.maximum() > 0

    tabela.resize(1200, 300)
    app.processEvents()
    assert larguras_atuais()[2:] == [180, 100, 180]
    tabela.close()


def _rolar(tabela: QTableWidget, delta: int) -> None:
    viewport = tabela.viewport()
    assert viewport is not None
    evento = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, delta),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(viewport, evento)


def test_roda_do_mouse_em_duas_tabelas_da_mesma_janela(app: QApplication) -> None:
    janela = QWidget()
    tabelas = [QTableWidget(30, 1, janela) for _ in range(2)]
    for tabela in tabelas:
        configurar_interacao_listagem(tabela, ordenar=False)
        for linha in range(30):
            tabela.setItem(linha, 0, QTableWidgetItem(str(linha)))
    janela.show()
    primeira, segunda = tabelas

    _rolar(primeira, -120)  # sem linha atual: seleciona a primeira
    assert (primeira.currentRow(), segunda.currentRow()) == (0, -1)
    _rolar(primeira, -60)  # touchpad: duas frações valem uma linha
    assert primeira.currentRow() == 0
    _rolar(primeira, -60)
    assert primeira.currentRow() == 1
    _rolar(primeira, -120 * 50)
    assert primeira.currentRow() == 29
    ultima = primeira.item(29, 0)
    viewport = primeira.viewport()
    assert ultima is not None
    assert viewport is not None
    assert viewport.rect().contains(primeira.visualItemRect(ultima).center())
    _rolar(primeira, 120)
    assert primeira.currentRow() == 28

    segunda.setRowCount(0)
    _rolar(segunda, -120)
    assert segunda.currentRow() == -1
    janela.close()
    janela.deleteLater()
