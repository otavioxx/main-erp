from datetime import date, datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.data.database import Database
from mainerp.domain.utils.pedido_utils import PedidoUtils
from mainerp.reports.print_pedido import (
    DadosComprovantePedido,
    ItemComprovantePedido,
    PrintPedido,
    buscar_dados_comprovante_pedido,
    desenhar_comprovante_pedido,
)


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    banco = Database(str(tmp_path / "pedidos.db"))
    for alvo in (
        "mainerp.data.database_utils.obter_database",
        "mainerp.data.models.base_model.obter_database",
        "mainerp.data.models.pedido.obter_database",
        "mainerp.data.models.empresa.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO fornecedores (id, nome) VALUES (3, 'Malharia Sul')")
        cursor.executemany(
            "INSERT INTO produtos (id, nome, cor, tamanho, referencia) "
            "VALUES (?, ?, ?, ?, ?)",
            [(1, "Camisa", "Azul", "M", "CAM-1"), (2, "Bermuda", None, "40", None)],
        )
    yield banco
    banco.close_connection()


@pytest.fixture
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


def _item(produto_id: int, quantidade: int, valor: float) -> dict[str, object]:
    return {
        "id": produto_id,
        "quantidade": quantidade,
        "valor_compra": valor,
        "subtotal": round(quantidade * valor, 2),
    }


def _criar_pedido(observacao: str | None = None) -> int:
    return PedidoUtils.criar_pedido(
        3, [_item(1, 10, 35.50), _item(2, 4, 18.75)], 25.0, observacao, 12.40
    )  # produtos R$ 430,00


def _texto(caminho: Path) -> str:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    texto = "".join(
        documento.getAllText(p).text() for p in range(documento.pageCount())
    )
    documento.close()
    return texto


def test_dados_do_pedido_em_centavos(banco: Database) -> None:
    pedido_id = _criar_pedido("Entregar pela manhã")

    dados = buscar_dados_comprovante_pedido(pedido_id)

    assert dados is not None
    assert dados.itens == (
        ItemComprovantePedido(2, "Bermuda", "", "40", "", 4, 1875, 7500),
        ItemComprovantePedido(1, "Camisa", "Azul", "M", "CAM-1", 10, 3550, 35500),
    )
    assert (dados.subtotal_centavos, dados.desconto_centavos) == (43000, 1240)
    assert (dados.frete_centavos, dados.total_centavos) == (2500, 44260)
    assert (dados.fornecedor, dados.situacao, dados.recebimento) == (
        "Malharia Sul",
        "Pendente",
        "",
    )
    assert dados.observacao == "Entregar pela manhã"


def test_pedido_recebido_mostra_a_data_de_recebimento(banco: Database) -> None:
    pedido_id = _criar_pedido()
    PedidoUtils.receber_pedido(pedido_id)

    dados = buscar_dados_comprovante_pedido(pedido_id)

    assert dados is not None
    assert dados.situacao == "Recebido"
    gravada = (
        banco.get_connection()
        .execute("SELECT data_recebimento FROM pedidos WHERE id = ?", (pedido_id,))
        .fetchone()[0]
    )
    assert dados.recebimento == date.fromisoformat(gravada).strftime("%d/%m/%Y")


def test_pedido_inexistente_nao_gera(banco: Database, tmp_path: Path) -> None:
    assert buscar_dados_comprovante_pedido(999) is None
    assert PrintPedido.gerar_comprovante(999, str(tmp_path)) is None


def test_pdf_do_pedido(banco: Database, tmp_path: Path, app: QApplication) -> None:
    pedido_id = _criar_pedido("Conferir as etiquetas")

    arquivo = PrintPedido.gerar_comprovante(pedido_id, str(tmp_path))

    assert arquivo is not None
    assert Path(arquivo).name.startswith(f"pedido_{pedido_id}_")
    texto = _texto(Path(arquivo))
    for trecho in (
        "Comprovante de pedido",
        "Malharia Sul",
        "R$ 430,00",
        "-R$ 12,40",
        "R$ 25,00",
        "R$ 442,60",
        "Conferir as etiquetas",
    ):
        assert trecho in texto


def test_desenho_em_varias_paginas(tmp_path: Path, app: QApplication) -> None:
    itens = tuple(
        ItemComprovantePedido(n, f"Produto {n}", "Azul", "M", f"R{n}", 2, 1000, 2000)
        for n in range(1, 61)
    )
    dados = DadosComprovantePedido(
        numero=7, data="03/12/2026", fornecedor="Malharia Sul", situacao="Cancelado",
        recebimento="", observacao="", itens=itens, desconto_centavos=0,
        frete_centavos=0, total_centavos=120000,
    )  # fmt: skip

    caminho = desenhar_comprovante_pedido(
        dados, tmp_path / "p.pdf", None, datetime(2026, 12, 3, 9, 30)
    )

    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    assert documento.pageCount() >= 2
    documento.close()
    texto = _texto(caminho)
    assert "Cancelado" in texto and "R$ 1.200,00" in texto
    assert "Desconto" not in texto and "OBSERVAÇÕES" not in texto
