"""Padrão dos botões de confirmar e cancelar nos diálogos (Fase D).

Confirmar em azul (``primary``) com o verbo da ação, à esquerda de Cancelar
(``secondary``), como no Windows.
"""

from collections.abc import Callable

import pytest
from PyQt6.QtWidgets import QApplication, QDialog, QPushButton, QWidget

from mainerp.ui.dialogs.busca_especifica_dialog import BuscaEspecificaDialog
from mainerp.ui.dialogs.cliente_selection_dialog import ClienteSelectionDialog
from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.fornecedor_dialog import FornecedorDialog
from mainerp.ui.dialogs.fornecedor_selection_dialog import FornecedorSelectionDialog
from mainerp.ui.dialogs.observacao_dialog import ObservacaoDialog
from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.preco_venda_dialog import PrecoVendaDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.dialogs.produto_selection_dialog import ProdutoSelectionDialog
from mainerp.ui.dialogs.recebimento_dialog import RecebimentoDialog
from mainerp.ui.dialogs.relatorio_condicional_dialog import RelatorioCondicionalDialog
from mainerp.ui.dialogs.relatorio_produto_dialog import RelatorioProdutoDialog
from mainerp.ui.dialogs.relatorio_venda_dialog import RelatorioVendaDialog
from mainerp.ui.dialogs.restore_backup_dialog import RestoreBackupDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog
from mainerp.ui.views.cliente_view import ClienteDialog

CASOS: list[tuple[str, Callable[[], QDialog], str, str]] = [
    ("cliente", ClienteDialog, "Salvar", "primary"),
    ("fornecedor", FornecedorDialog, "Salvar", "primary"),
    ("produto", ProdutoDialog, "Salvar", "primary"),
    (
        "recebimento",
        lambda: RecebimentoDialog((1, 1, 1, 1, 100, "2026-01-01")),
        "Receber",
        "primary",
    ),
    ("pagamento", lambda: PagamentoDialog(280.0, 7), "Confirmar", "primary"),
    ("selecionar cliente", ClienteSelectionDialog, "Selecionar", "primary"),
    ("selecionar fornecedor", FornecedorSelectionDialog, "Selecionar", "primary"),
    ("selecionar produto", ProdutoSelectionDialog, "Selecionar", "primary"),
    (
        "escolher preço",
        lambda: PrecoVendaDialog("CAMISA", 20, 15.9),
        "Selecionar",
        "primary",
    ),
    ("busca", lambda: BuscaEspecificaDialog("Buscar"), "Buscar", "primary"),
    ("observação", ObservacaoDialog, "Confirmar", "primary"),
    ("relatório de vendas", RelatorioVendaDialog, "Gerar Relatório", "primary"),
    (
        "relatório de condicionais",
        RelatorioCondicionalDialog,
        "Gerar Relatório",
        "primary",
    ),
    ("relatório de produtos", RelatorioProdutoDialog, "Gerar Relatório", "primary"),
    # Ação destrutiva: mantém o vermelho, mas segue a ordem do padrão.
    ("restaurar backup", RestoreBackupDialog, "Restaurar este backup", "danger"),
]


def _botao(dialogo: QWidget, texto: str) -> QPushButton:
    botoes = [
        b
        for b in dialogo.findChildren(QPushButton)
        if b.text().replace("&", "") == texto and b.isVisible()
    ]
    assert len(botoes) == 1, (texto, [b.text() for b in botoes])
    return botoes[0]


@pytest.fixture(autouse=True)
def _sem_vale_troca(monkeypatch: pytest.MonkeyPatch) -> None:
    """O pagamento consulta o saldo de vale; aqui o cliente não tem vale."""
    monkeypatch.setattr(
        "mainerp.data.models.vale_troca.ValeTroca.saldo_cliente",
        staticmethod(lambda _cliente_id: 0),
    )


@pytest.mark.parametrize(
    ("criar", "texto", "classe"),
    [caso[1:] for caso in CASOS],
    ids=[caso[0] for caso in CASOS],
)
def test_confirmar_azul_com_verbo_a_esquerda_de_cancelar(
    app: QApplication, criar: Callable[[], QDialog], texto: str, classe: str
) -> None:
    dialogo = criar()
    dialogo.show()
    app.processEvents()
    confirmar = _botao(dialogo, texto)
    cancelar = _botao(dialogo, "Cancelar")
    assert confirmar.property("class") == classe
    assert cancelar.property("class") == "secondary"
    assert (
        confirmar.mapTo(dialogo, confirmar.rect().topLeft()).x()
        < cancelar.mapTo(dialogo, cancelar.rect().topLeft()).x()
    )
    dialogo.close()
    dialogo.deleteLater()


@pytest.mark.parametrize(
    ("criar", "texto"),
    [
        (ProdutoVendaDialog, "F10 - Aplicar Desconto"),
        (CondicionalDialog, "F10 - Aplicar Desconto"),
        (PedidoDialog, "F10 - Frete e Desconto"),
    ],
    ids=["venda", "condicional", "pedido"],
)
def test_desconto_e_acao_neutra_nao_aviso(
    app: QApplication, criar: Callable[[], QDialog], texto: str
) -> None:
    """Amarelo é cor de atenção; o F10 é uma ação do fluxo como as outras."""
    dialogo = criar()
    dialogo.show()
    app.processEvents()
    assert _botao(dialogo, texto).property("class") == "secondary"
    dialogo.close()
    dialogo.deleteLater()
