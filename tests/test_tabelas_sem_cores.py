"""As tabelas indicam status por texto, sem cor nem negrito.

Exceção mantida por decisão: cadastros inativos (clientes, fornecedores e
produtos) continuam em vermelho.
"""

from datetime import date, timedelta

import pytest
from auxiliares import texto_celula
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QTableWidget

from mainerp.data.models.condicional import Condicional
from mainerp.ui.views import condicional_view, pedido_view, recebimento_view
from mainerp.ui.views.condicional_view_filters import texto_status_condicional

ONTEM = date.today() - timedelta(days=1)
AMANHA = date.today() + timedelta(days=1)


def _sem_destaque(tabela: QTableWidget) -> None:
    for linha in range(tabela.rowCount()):
        for coluna in range(tabela.columnCount()):
            item = tabela.item(linha, coluna)
            if item is None:
                continue
            assert item.data(Qt.ItemDataRole.ForegroundRole) is None, (linha, coluna)
            assert item.data(Qt.ItemDataRole.BackgroundRole) is None, (linha, coluna)
            assert not item.font().bold(), (linha, coluna)


def _coluna(tabela: QTableWidget, titulo: str) -> int:
    for coluna in range(tabela.columnCount()):
        item = tabela.horizontalHeaderItem(coluna)
        if item is not None and item.text() == titulo:
            return coluna
    raise AssertionError(f"Coluna {titulo!r} não encontrada")


@pytest.mark.parametrize(
    ("status", "prevista", "esperado"),
    [
        ("ativa", ONTEM, "Vencida"),
        ("ativa", AMANHA, "Ativa"),
        ("devolvida", ONTEM, "Devolvida"),
        ("convertida", ONTEM, "Convertida"),
    ],
)
def test_texto_status_condicional(status: str, prevista: date, esperado: str) -> None:
    condicional = Condicional(
        id=1, cliente_id=1, data_prevista_devolucao=prevista, status=status
    )
    assert texto_status_condicional(condicional, status) == esperado


def test_texto_status_condicional_sem_objeto_usa_status() -> None:
    assert texto_status_condicional(None, "devolvida") == "Devolvida"
    assert texto_status_condicional(None, None) == ""


def test_condicionais_mostram_status_sem_cor(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    hoje = date.today().isoformat()
    previstas = {20: ONTEM, 21: AMANHA, 22: ONTEM, 23: ONTEM}
    status = {20: "ativa", 21: "ativa", 22: "devolvida", 23: "convertida"}
    dados = [
        # Mesmo formato de Condicional.buscar_todas().
        (id_, 7, hoje, previstas[id_].isoformat(), status[id_], "", 0.0, "Maria", 1)
        for id_ in previstas
    ]
    monkeypatch.setattr(Condicional, "buscar_todas", staticmethod(lambda: list(dados)))
    monkeypatch.setattr(
        Condicional,
        "buscar_por_id",
        staticmethod(
            lambda id_: Condicional(
                id=id_,
                cliente_id=7,
                data_prevista_devolucao=previstas[id_],
                status=status[id_],
            )
        ),
    )
    monkeypatch.setattr(
        condicional_view, "criar_pasta_se_nao_existir", lambda _pasta: None
    )
    view = condicional_view.CondicionalView()
    view.combo_status.setCurrentText("Todos")
    view._filtrar_condicionais()
    tabela = view.tabela_condicionais
    coluna = _coluna(tabela, "Situação")
    obtido = {
        texto_celula(tabela, linha, 0): texto_celula(tabela, linha, coluna)
        for linha in range(tabela.rowCount())
    }
    assert obtido == {
        "20": "Vencida",
        "21": "Ativa",
        "22": "Devolvida",
        "23": "Convertida",
    }
    _sem_destaque(tabela)
    view.deleteLater()


def test_recebimentos_mostram_vencido_sem_cor(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        recebimento_view.RecebimentoView, "_carregar_duplicatas", lambda self: None
    )
    monkeypatch.setattr(
        recebimento_view, "criar_pasta_se_nao_existir", lambda _pasta: None
    )
    view = recebimento_view.RecebimentoView()

    def duplicata(id_: int, vencimento: date, status: str, forma: str = "") -> tuple:
        # Índices lidos por _preencher_linha_tabela_otimizado.
        return (
            id_,
            1,
            5,
            1,
            50.0,
            vencimento.isoformat(),
            None,
            status,
            "Maria",
            0,
            0,
            forma,
        )

    linhas = [
        duplicata(1, ONTEM, "aberto"),
        duplicata(2, AMANHA, "aberto"),
        duplicata(3, ONTEM, "pago", "Pix"),
    ]
    tabela = view.tabela_duplicatas
    tabela.setSortingEnabled(False)
    tabela.setRowCount(len(linhas))
    for linha, dup in enumerate(linhas):
        view._preencher_linha_tabela_otimizado(linha, dup)

    coluna = _coluna(tabela, "Situação")
    assert [texto_celula(tabela, linha, coluna) for linha in range(3)] == [
        "Vencido",
        "Aberto",
        "Pago (Pix)",
    ]
    _sem_destaque(tabela)
    view.deleteLater()


def test_pedidos_sem_cor_no_status_e_no_desconto(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    def pedido(id_: int, status: str) -> tuple:
        return (id_, 1, "2026-01-10", None, 100.0, 5.0, "", status, 10.0, "Fornecedor")

    pedidos = [pedido(10, "pendente"), pedido(11, "recebido"), pedido(12, "cancelado")]
    monkeypatch.setattr(
        pedido_view.Pedido, "buscar_para_listagem", lambda *_args: pedidos
    )
    view = pedido_view.PedidoView()
    view.combo_status.setCurrentText("Todos")
    app.processEvents()
    assert view.tabela_pedidos.rowCount() == 3
    _sem_destaque(view.tabela_pedidos)
    view.deleteLater()
