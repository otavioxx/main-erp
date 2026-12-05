"""Resumo financeiro dos diálogos de venda, condicional e pedido."""

import pytest
from PyQt6.QtWidgets import QApplication, QDialog, QGroupBox, QLabel

from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog


def _resumo(dialogo: QDialog) -> QGroupBox:
    for grupo in dialogo.findChildren(QGroupBox):
        if grupo.title() == "Resumo Financeiro":
            return grupo
    raise AssertionError("Resumo Financeiro não encontrado")


@pytest.mark.parametrize("criar", [ProdutoVendaDialog, CondicionalDialog, PedidoDialog])
def test_rotulos_e_valores_do_resumo_ficam_na_mesma_linha(
    app: QApplication, criar: type[QDialog]
) -> None:
    """Uma linha só deixa mais altura para a tabela de itens (150% no Windows)."""
    dialogo = criar()
    dialogo.show()
    app.processEvents()
    rotulos = [r for r in _resumo(dialogo).findChildren(QLabel) if r.isVisible()]
    assert len(rotulos) >= 6  # rótulo e valor de cada total
    centros = {r.geometry().center().y() for r in rotulos}
    assert max(centros) - min(centros) <= 3, centros
    dialogo.close()
    dialogo.deleteLater()
