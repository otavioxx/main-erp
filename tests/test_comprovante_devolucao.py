from datetime import datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.core.exceptions import ErroERP
from mainerp.reports import print_devolucao
from mainerp.reports.print_devolucao import (
    DadosComprovanteDevolucao,
    ItemDevolvido,
    ParcelaAjustada,
    PrintDevolucao,
    buscar_dados_comprovante_devolucao,
    desenhar_comprovante_devolucao,
)

REGISTRO = {
    "id": 5, "data_devolucao": "2026-12-03", "venda_id": 42,
    "data_venda": "2026-11-20", "cliente_nome": "Maria Souza", "cpf_cnpj": None,
    "valor_total_centavos": 47000, "valor_abatido_centavos": 31333,
    "valor_ressarcido_centavos": 15667, "forma_ressarcimento": "Pix",
    "observacao": " Tamanho errado ", "vale_id": None, "valor_vale_centavos": 0,
    "itens": [(11, "Camisa", "Azul", "M", 1, 18800), (12, "Calça", "", "42", 2, 28200)],
    "parcelas": [(2, 15667, 0), (3, 15666, 0)],
}  # fmt: skip


@pytest.fixture
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


def _texto(caminho: Path) -> str:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    texto = "".join(
        documento.getAllText(p).text() for p in range(documento.pageCount())
    )
    documento.close()
    return texto


def test_dados_como_registrados(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        print_devolucao.Devolucao, "dados_comprovante", lambda _id: REGISTRO
    )

    dados = buscar_dados_comprovante_devolucao(5)

    assert (dados.data, dados.venda, dados.data_venda) == (
        "03/12/2026",
        42,
        "20/11/2026",
    )
    assert (dados.cliente, dados.cpf_cnpj) == ("Maria Souza", "Não informado")
    assert dados.itens == (
        ItemDevolvido(11, "Camisa", "Azul", "M", 1, 18800),
        ItemDevolvido(12, "Calça", "", "42", 2, 28200),
    )
    assert dados.parcelas == (
        ParcelaAjustada(2, 15667, 0),
        ParcelaAjustada(3, 15666, 0),
    )
    assert (dados.quantidade, dados.observacao) == (3, "Tamanho errado")


def test_devolucao_inexistente_continua_com_erro_erp(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def nao_encontrada(_id: int) -> dict:
        raise ErroERP("Devolução não encontrada.")

    monkeypatch.setattr(print_devolucao.Devolucao, "dados_comprovante", nao_encontrada)

    with pytest.raises(ErroERP, match="Devolução não encontrada."):
        PrintDevolucao.gerar_comprovante(999, str(tmp_path))


def test_desenho_com_parcelas_canceladas_e_assinatura(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, app: QApplication
) -> None:
    monkeypatch.setattr(
        print_devolucao.Devolucao, "dados_comprovante", lambda _id: REGISTRO
    )
    dados = buscar_dados_comprovante_devolucao(5)

    texto = _texto(
        desenhar_comprovante_devolucao(
            dados, tmp_path / "d.pdf", None, datetime(2026, 12, 3, 9, 30)
        )
    )

    for trecho in (
        "Comprovante de devolução",
        "Código Descrição Cor Tamanho Qtde Valor",
        "11 Camisa Azul M 1 R$ 188,00",
        "12 Calça 42 2 R$ 282,00",
        "Total 3 R$ 470,00",
        "Cancelada",
        "Abatido nas parcelas R$ 313,33",
        "Valor ressarcido R$ 156,67",
        "Tamanho errado",
        "Assinatura do cliente",
    ):
        assert trecho in texto
    assert "exclusivo do titular" not in texto


def test_desenho_com_vale_mostra_o_aviso(tmp_path: Path, app: QApplication) -> None:
    dados = DadosComprovanteDevolucao(
        numero=6, data="03/12/2026", venda=43, data_venda="", cliente="Maria Souza",
        cpf_cnpj="Não informado", itens=(ItemDevolvido(1, "Camisa", "", "", 1, 10000),),
        valor_centavos=10000, abatido_centavos=0, ressarcido_centavos=10000,
        forma="Vale-troca", vale=8, vale_centavos=10000, parcelas=(), observacao="",
    )  # fmt: skip

    texto = _texto(desenhar_comprovante_devolucao(dados, tmp_path / "v.pdf"))

    assert "Vale-troca Nº 8" in texto
    assert "exclusivo do titular" in texto
    assert "PARCELAS AJUSTADAS" not in texto and "Em vale-troca" not in texto
