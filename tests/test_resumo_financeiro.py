"""Rodapé dos diálogos de venda, condicional e pedido: contagem e totais."""

import pytest
from PyQt6.QtWidgets import QApplication, QDialog, QLabel, QWidget

from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.movimento_comum import NOME_RODAPE, texto_contagem
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog


def _rodape(dialogo: QDialog) -> QWidget:
    rodape = dialogo.findChild(QWidget, NOME_RODAPE)
    assert rodape is not None, "Rodapé com os totais não encontrado"
    return rodape


@pytest.mark.parametrize("criar", [ProdutoVendaDialog, CondicionalDialog, PedidoDialog])
def test_totais_e_botoes_ficam_numa_linha_no_rodape(
    app: QApplication, criar: type[QDialog]
) -> None:
    """Uma linha só deixa mais altura para a tabela de itens (150% no Windows)."""
    dialogo = criar()
    dialogo.show()
    app.processEvents()
    rotulos = [r for r in _rodape(dialogo).findChildren(QLabel) if r.isVisible()]
    assert len(rotulos) >= 7  # contagem, rótulo e valor de cada total
    centros = {r.geometry().center().y() for r in rotulos}
    assert max(centros) - min(centros) <= 3, centros
    textos = [r.text() for r in rotulos]
    assert textos[0] == "0 itens · 0 peças"
    assert "Total:" in textos
    dialogo.close()
    dialogo.deleteLater()


def test_contagem_de_itens_e_pecas() -> None:
    assert texto_contagem([]) == "0 itens · 0 peças"
    assert texto_contagem([{"quantidade": 1}]) == "1 item · 1 peça"
    assert texto_contagem([{"quantidade": 2}, {"quantidade": 3}]) == "2 itens · 5 peças"
