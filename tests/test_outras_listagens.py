import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QApplication, QHeaderView, QTableWidget

from mainerp.ui.tabela import LARGURA_COLUNA_CODIGO, LARGURA_COLUNA_COR
from mainerp.ui.table_items import NumericTableWidgetItem
from mainerp.ui.views import (
    condicional_view,
    pedido_view,
    produto_view,
    recebimento_view,
    venda_view,
)

# Coluna principal com largura calculada por ajustar_coluna_principal (modo Fixed).
PRINCIPAL = -1

CASES = [
    (
        pedido_view,
        "PedidoView",
        "_carregar_dados",
        "tabela_pedidos",
        [
            "Nº",
            "Data",
            "Fornecedor",
            "Situação",
            "Recebido em",
            "Desconto",
            "Frete",
            "Total",
        ],
        [50, 100, None, 90, 100, 80, 70, 80],
        True,
        False,
    ),
    (
        condicional_view,
        "CondicionalView",
        "_carregar_condicionais",
        "tabela_condicionais",
        [
            "Nº",
            "Data",
            "Cliente",
            "Devolução prevista",
            "Situação",
            "Itens",
            "Desconto",
            "Total",
        ],
        [50, 100, None, 130, 90, 60, 80, 100],
        True,
        False,
    ),
    (
        venda_view,
        "VendaView",
        "_carregar_vendas",
        "tabela_vendas",
        ["Nº", "Data", "Cliente", "Pagamento", "Desconto", "Total"],
        [50, 100, None, 120, 80, 100],
        False,
        True,
    ),
    (
        produto_view,
        "ProdutoView",
        "_carregar_produtos",
        "tabela_produtos",
        [
            "Código",
            "Descrição",
            "Cor",
            "Tamanho",
            "Referência",
            "Preço de custo",
            "Preço de venda",
            "Estoque",
            "Fornecedor",
        ],
        [
            LARGURA_COLUNA_CODIGO,
            PRINCIPAL,
            LARGURA_COLUNA_COR,
            70,
            100,
            100,
            100,
            80,
            180,
        ],
        True,
        True,
    ),
    (
        recebimento_view,
        "RecebimentoView",
        "_carregar_duplicatas",
        "tabela_duplicatas",
        [
            "Nº",
            "Vencimento",
            "Cliente",
            "Venda",
            "Parcela",
            "Valor",
            "Situação",
            "Pagamento",
        ],
        [50, 100, None, 60, 60, 80, 120, 100],
        True,
        False,
    ),
]


def test_pedido_limpar_periodo_reconsulta_todos_os_registros(monkeypatch):
    consultas = []
    pedidos = [
        (
            10,
            1,
            "2025-01-10",
            None,
            100.0,
            0.0,
            "",
            "pendente",
            0.0,
            "Fornecedor",
        )
    ]

    def buscar(data_inicio, data_fim, fornecedor_id, status):
        consultas.append((data_inicio, data_fim, fornecedor_id, status))
        return pedidos

    monkeypatch.setattr(pedido_view.Pedido, "buscar_para_listagem", buscar)
    app = QApplication.instance() or QApplication([])
    view = pedido_view.PedidoView()

    view.data_inicio.clear()
    view.data_fim.clear()
    view.combo_status.setCurrentText("Todos")
    app.processEvents()

    assert consultas[-1] == (None, None, None, None)
    assert view.tabela_pedidos.rowCount() == 1
    item = view.tabela_pedidos.item(0, 0)
    assert item is not None
    assert item.text() == "10"
    view.deleteLater()
    app.processEvents()


@pytest.fixture(
    params=CASES, ids=["pedidos", "condicionais", "vendas", "produtos", "recebimentos"]
)
def listagem(request, monkeypatch, app):
    module, name, load_method, table_name, labels, widths, sorting, has_css = (
        request.param
    )
    view_class = getattr(module, name)
    monkeypatch.setattr(view_class, load_method, lambda self: None)
    if hasattr(module, "criar_pasta_se_nao_existir"):
        monkeypatch.setattr(module, "criar_pasta_se_nao_existir", lambda path: None)
    view = view_class()
    # Largura folgada: em Produtos, Cor e Fornecedor só encolhem sem espaço.
    view.resize(1600, 900)
    view.show()
    app.processEvents()
    yield view, getattr(view, table_name), labels, widths, sorting, has_css
    view.close()
    view.deleteLater()
    app.processEvents()


def test_configuracao_individual(listagem):
    _, table, labels, widths, sorting, has_css = listagem
    assert table.columnCount() == len(labels)
    header = table.horizontalHeader()
    vertical = table.verticalHeader()
    assert header is not None and vertical is not None
    for column, (label, width) in enumerate(zip(labels, widths, strict=True)):
        item = table.horizontalHeaderItem(column)
        assert item is not None
        assert item.text() == label
        assert header.sectionResizeMode(column) == (
            QHeaderView.ResizeMode.Stretch
            if width is None
            else QHeaderView.ResizeMode.Fixed
        )
        if width is not None and width != PRINCIPAL:
            assert table.columnWidth(column) == width
    assert not vertical.isVisible()
    assert vertical.defaultSectionSize() == 22
    assert vertical.minimumSectionSize() == 22
    assert vertical.maximumSectionSize() == 22
    assert vertical.sectionResizeMode(0) == QHeaderView.ResizeMode.Fixed
    assert table.selectionBehavior() == QTableWidget.SelectionBehavior.SelectRows
    assert table.selectionMode() == QTableWidget.SelectionMode.SingleSelection
    assert table.editTriggers() == QTableWidget.EditTrigger.NoEditTriggers
    assert table.alternatingRowColors()
    assert table.isSortingEnabled() is sorting
    assert not table.styleSheet()
    assert bool(table.property("linhaCompacta")) is has_css
    assert table.verticalScrollMode() == QTableWidget.ScrollMode.ScrollPerItem


def test_ordenacao_selecao_altura_e_navegacao(listagem, app):
    _, table, _, _, _, _ = listagem
    table.setSortingEnabled(False)
    table.setRowCount(3)
    for row, number in enumerate([10, 2, 1]):
        table.setItem(row, 0, NumericTableWidgetItem(str(number)))
    assert [table.rowHeight(row) for row in range(3)] == [22, 22, 22]
    table.setSortingEnabled(True)
    table.sortItems(0, Qt.SortOrder.AscendingOrder)
    items = [table.item(row, 0) for row in range(3)]
    assert all(item is not None for item in items)
    assert [item.text() for item in items if item is not None] == ["1", "2", "10"]
    table.setCurrentCell(0, 0)
    changes = []
    table.currentCellChanged.connect(lambda *args: changes.append(args))
    viewport = table.viewport()
    assert viewport is not None
    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(),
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
    selection = table.selectionModel()
    assert selection is not None
    assert len(selection.selectedRows()) == 1


@pytest.mark.parametrize("listagem", [CASES[3]], indirect=True, ids=["produtos"])
def test_produtos_preserva_sinal_de_ordenacao_e_menu(listagem):
    view, table, _, _, _, _ = listagem
    assert isinstance(view, produto_view.ProdutoView)
    assert table.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu
    header = table.horizontalHeader()
    assert header is not None
    header.setSortIndicator(2, Qt.SortOrder.AscendingOrder)
    header.sectionClicked.emit(2)
    assert view.ultima_ordenacao_coluna == 2
    assert view.ultima_ordenacao_ordem == Qt.SortOrder.AscendingOrder
    table.sortItems(0, Qt.SortOrder.DescendingOrder)
    view._restaurar_estado_tabela()
    assert header.sortIndicatorSection() == 2
    assert header.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder


def test_condicionais_convertem_datas_do_filtro():
    from datetime import date, datetime

    from mainerp.domain.utils.helpers import converter_data_string
    from mainerp.ui.views.condicional_view_filters import _CondicionalViewFilters

    filtros = _CondicionalViewFilters()
    assert filtros._parse_data(datetime(2026, 3, 4, 15, 30)) == date(2026, 3, 4)
    assert filtros._parse_data(date(2026, 3, 4)) == date(2026, 3, 4)
    assert filtros._parse_data("2026-03-04") == date(2026, 3, 4)
    assert filtros._parse_data("04/03/2026") is None
    assert filtros._parse_data(None) is None
    assert converter_data_string("04/03/2026", "%d/%m/%Y") == date(2026, 3, 4)
    assert converter_data_string("2026-03-04", "%d/%m/%Y") is None
