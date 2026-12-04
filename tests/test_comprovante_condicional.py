from datetime import date, datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.data.database import Database
from mainerp.data.models.condicional import Condicional
from mainerp.reports.print_condicional import (
    DadosComprovanteCondicional,
    ItemComprovanteCondicional,
    PrintCondicional,
    buscar_dados_comprovante_condicional,
    desenhar_comprovante_condicional,
)


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    banco = Database(str(tmp_path / "condicionais.db"))
    for alvo in (
        "mainerp.data.models.base_model.obter_database",
        "mainerp.data.models.condicional.obter_database",
        "mainerp.data.models.empresa.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Maria Souza')")
        cursor.executemany(
            "INSERT INTO produtos (id, nome, cor, tamanho, preco_venda_centavos, "
            "estoque) VALUES (?, ?, ?, ?, ?, 10)",
            [(1, "Vestido", "Verde", "P", 15990), (2, "Blusa", None, "M", 6590)],
        )
    yield banco
    banco.close_connection()


@pytest.fixture
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


def _criar_condicional(desconto: float = 5.0, observacao: str = "") -> int:
    condicional = Condicional(
        cliente_id=7,
        data_condicional=date(2026, 11, 28),
        data_prevista_devolucao=date(2026, 12, 5),
        desconto=desconto,
        observacao=observacao,
    )
    condicional.itens = [
        {"produto_id": 1, "quantidade": 1, "preco_unitario": 159.90},
        {"produto_id": 2, "quantidade": 2, "preco_unitario": 65.90},
    ]  # subtotal R$ 291,70
    condicional_id = condicional.salvar()
    assert isinstance(condicional_id, int)
    return condicional_id


def _texto(caminho: Path) -> str:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    texto = "".join(
        documento.getAllText(p).text() for p in range(documento.pageCount())
    )
    documento.close()
    return texto


def test_total_aplica_o_desconto(banco: Database) -> None:
    """Antes o comprovante ignorava o desconto; agora bate com a tela e o relatório."""
    condicional_id = _criar_condicional()

    dados = buscar_dados_comprovante_condicional(condicional_id)

    assert dados is not None
    assert dados.itens == (
        ItemComprovanteCondicional(2, "Blusa", "M", "", 2, 6590),
        ItemComprovanteCondicional(1, "Vestido", "P", "Verde", 1, 15990),
    )
    assert (dados.subtotal_centavos, dados.desconto_centavos) == (29170, 500)
    assert dados.total_centavos == 28670
    condicional = Condicional.buscar_por_id(condicional_id)
    assert condicional is not None
    assert condicional.calcular_total() == 286.70
    assert (dados.cliente, dados.data, dados.devolucao_prevista, dados.situacao) == (
        "Maria Souza",
        "28/11/2026",
        "05/12/2026",
        "Ativa",
    )


def test_condicional_inexistente_nao_gera(banco: Database, tmp_path: Path) -> None:
    assert buscar_dados_comprovante_condicional(999) is None
    assert PrintCondicional.gerar_comprovante(999, str(tmp_path)) is None


def test_pdf_tem_o_numero_no_nome(
    banco: Database, tmp_path: Path, app: QApplication
) -> None:
    condicional_id = _criar_condicional(observacao="Devolver com etiqueta")

    arquivo = PrintCondicional.gerar_comprovante(condicional_id, str(tmp_path))

    assert arquivo is not None
    assert Path(arquivo).name == f"condicional_{condicional_id}_Maria_Souza.pdf"
    texto = _texto(Path(arquivo))
    for trecho in (
        "Comprovante de condicional",
        "R$ 291,70",
        "-R$ 5,00",
        "R$ 286,70",
        "Devolver com etiqueta",
    ):
        assert trecho in texto


def test_desenho_sem_desconto_e_sem_itens(tmp_path: Path, app: QApplication) -> None:
    dados = DadosComprovanteCondicional(
        numero=3, data="28/11/2026", cliente="Maria Souza", devolucao_prevista="",
        situacao="Devolvida", observacao="", itens=(), desconto_centavos=0,
    )  # fmt: skip

    texto = _texto(
        desenhar_comprovante_condicional(
            dados, tmp_path / "c.pdf", None, datetime(2026, 12, 3, 9, 30)
        )
    )

    assert "Nenhum item nesta condicional." in texto
    assert "Devolvida" in texto and "Desconto" not in texto
