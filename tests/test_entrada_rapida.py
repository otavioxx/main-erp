"""Entrada rápida de produtos: código ou EAN, avisos e inclusão pelo Enter."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.data.database import Database
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs.entrada_rapida import buscar_produto_por_texto
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog

PRODUTOS = (
    # id, nome, custo, venda (centavos), estoque, ativo, ea
    (1, "BLUSA", 2000, 5990, 4, 1, "7891234567895"),
    (2, "SAIA", 3000, 0, 2, 1, ""),
    (3, "CALCA", 4000, 8990, 0, 1, "7890000000017"),
    (4, "VESTIDO", 5000, 9990, 1, 0, "7890000000024"),
    (5, "SHORT", 1000, 3990, 1, 1, "7890000000031"),
    (6, "SHORT B", 1000, 3990, 1, 1, "7890000000031"),
)


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "entrada.db"))
    for alvo in (
        "mainerp.data.database_utils.obter_database",
        "mainerp.data.models.base_model.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: database)
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: False)
    )
    with database.transacao() as cursor:
        for id_, nome, custo, venda, estoque, ativo, ea in PRODUTOS:
            cursor.execute(
                "INSERT INTO produtos (id, nome, preco_custo_centavos, "
                "preco_venda_centavos, estoque, ativo, ea) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (id_, nome, custo, venda, estoque, ativo, ea),
            )
    yield database
    database.close_connection()


@pytest.fixture
def avisos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    mensagens: list[str] = []

    def registrar(*args: object) -> QMessageBox.StandardButton:
        mensagens.append(str(args[2]))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", registrar)
    return mensagens


@pytest.mark.parametrize(
    ("texto", "produto_id", "aviso"),
    [
        ("1", 1, ""),
        (" 7891234567895 ", 1, ""),
        ("99", None, "Produto 99 não encontrado"),
        ("4", None, "Produto 4 está inativo"),
        ("1A", None, "Código inválido: 1A"),
        ("7890000000024", None, "Produto do EAN 7890000000024 está inativo"),
        ("7899999999999", None, "Nenhum produto com o EAN 7899999999999"),
        (
            "7890000000031",
            None,
            "EAN 7890000000031 em mais de um produto (5, 6); use o código",
        ),
    ],
)
def test_busca_por_codigo_ou_ean(
    banco: Database, texto: str, produto_id: int | None, aviso: str
) -> None:
    produto, mensagem = buscar_produto_por_texto(texto)
    assert (produto.id if produto else None) == produto_id
    assert mensagem == aviso


def test_venda_por_ean_inclui_com_o_preco_digitado(
    app: QApplication, banco: Database, avisos: list[str]
) -> None:
    dialogo = ProdutoVendaDialog()
    dialogo.entry_codigo.setText("7891234567895")
    info = dialogo.label_produto_encontrado
    assert info.text() == "BLUSA (R$ 59,90 · disponível: 4)"
    assert info.property("class") == "muted"
    assert dialogo.entry_valor.text() == "59,90"

    dialogo.entry_quantidade.setText("2")
    dialogo.entry_valor.setText("55,00")
    dialogo.entry_valor.returnPressed.emit()
    assert avisos == []
    item = dialogo.produtos_selecionados[0]
    assert (item["id"], item["quantidade"], item["preco"]) == (1, 2, 55.0)
    assert dialogo.entry_codigo.text() == ""
    assert dialogo.label_contagem.text() == "1 item · 2 peças"
    dialogo.deleteLater()


def test_venda_avisa_na_cor_de_atencao(
    app: QApplication, banco: Database, avisos: list[str]
) -> None:
    dialogo = ProdutoVendaDialog()
    info = dialogo.label_produto_encontrado
    dialogo.entry_codigo.setText("2")
    assert info.text() == "SAIA: sem preço de venda"
    assert info.property("class") == "warning"
    dialogo.entry_codigo.setText("3")
    assert info.text() == "CALCA: sem estoque disponível"
    dialogo.entry_codigo.setText("99")
    assert info.text() == "Produto 99 não encontrado"
    assert info.property("class") == "warning"

    # Sem estoque e sem estoque negativo permitido: avisa e não inclui.
    dialogo.entry_codigo.setText("3")
    dialogo.entry_valor.returnPressed.emit()
    assert dialogo.produtos_selecionados == []
    assert len(avisos) == 1
    dialogo.deleteLater()


def test_pedido_tem_entrada_rapida_com_custo(
    app: QApplication, banco: Database, avisos: list[str]
) -> None:
    dialogo = PedidoDialog()
    dialogo.entry_codigo.setText("3")
    assert (
        dialogo.label_produto_encontrado.text() == "CALCA (custo R$ 40,00 · estoque: 0)"
    )
    assert dialogo.entry_valor.text() == "40,00"

    dialogo.entry_quantidade.setText("6")
    dialogo.entry_valor.setText("38,50")
    dialogo.entry_valor.returnPressed.emit()
    assert avisos == []
    item = dialogo.produtos_selecionados[0]
    assert (item["id"], item["quantidade"], item["valor_compra"]) == (3, 6, 38.5)
    assert dialogo.label_contagem.text() == "1 item · 6 peças"
    dialogo.deleteLater()


def test_valor_zero_nao_inclui(
    app: QApplication, banco: Database, avisos: list[str]
) -> None:
    dialogo = PedidoDialog()
    dialogo.entry_codigo.setText("1")
    dialogo.entry_valor.setText("")
    dialogo.entry_valor.returnPressed.emit()
    assert dialogo.produtos_selecionados == []
    assert avisos == ["O custo unitário deve ser maior que zero."]
    dialogo.deleteLater()
