from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.reports import print_relat_venda
from mainerp.reports.print_relat_venda import (
    DadosRelatorioVendas,
    LinhaVenda,
    PrintRelatVenda,
    buscar_dados_relatorio_vendas,
    desenhar_relatorio_vendas,
)


def _registro(
    numero: int,
    data: str,
    forma: str,
    situacao: str,
    total: int,
    desconto: int = 0,
    cliente: str | None = "Ana",
    parcelas: int | None = 1,
) -> tuple:
    """Tupla no formato de VendaRepository.buscar_vendas_com_filtros."""
    return (
        numero, 1, data, total / 100, forma, situacao, parcelas, desconto / 100,
        0.0, 0.0, "", total, desconto, 0, 0, cliente,
    )  # fmt: skip


@pytest.fixture
def repositorio(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    chamadas: list[tuple] = []
    registros = [
        _registro(5, "2026-11-30", "Crediario", "parcelada", 300000, parcelas=3),
        _registro(4, "2026-11-20", "Pix", "concluida", 123456, 1000, cliente=None),
        _registro(3, "2026-11-10", "Cartão", "cancelada", 5000, parcelas=None),
    ]

    def buscar(inicio: str, fim: str, cliente_id: int | None) -> list[tuple]:
        chamadas.append((inicio, fim, cliente_id))
        return registros

    monkeypatch.setattr(
        print_relat_venda.VendaRepository, "buscar_vendas_com_filtros", buscar
    )
    # Venda 5 com R$ 500,00 devolvidos; a 9 não está no período.
    monkeypatch.setattr(
        print_relat_venda.Devolucao,
        "total_devolvido_por_venda",
        lambda: {5: 50000, 9: 1000},
    )
    monkeypatch.setattr(
        print_relat_venda.Cliente,
        "buscar_por_id",
        lambda cliente_id: SimpleNamespace(nome="Ana") if cliente_id == 7 else None,
    )
    return chamadas


@pytest.fixture
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


def _textos(caminho: Path) -> list[str]:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    textos = [documento.getAllText(p).text() for p in range(documento.pageCount())]
    documento.close()
    return textos


def test_busca_calcula_em_centavos_e_usa_rotulos(repositorio: list[tuple]) -> None:
    dados = buscar_dados_relatorio_vendas("01/11/2026", "30/11/2026")

    assert repositorio == [("01/11/2026", "30/11/2026", None)]
    assert dados.vendas == (
        LinhaVenda(5, "30/11/2026", "Ana", "Crediário", 3, 0, 300000, 50000),
        LinhaVenda(4, "20/11/2026", "Cliente não informado", "Pix", 1, 1000, 123456),
        LinhaVenda(3, "10/11/2026", "Ana", "Cartão", 1, 0, 5000),
    )
    assert (dados.cliente, dados.situacao, dados.pagamento) == (
        "Todos",
        "Todas",
        "Todos",
    )
    assert dados.quantidade == 3
    assert dados.total_centavos == 428456
    assert dados.desconto_centavos == 1000
    assert dados.ticket_medio_centavos == 142819  # 142818,67 arredondado, bruto
    assert dados.devolvido_centavos == 50000
    assert dados.liquido_centavos == 378456


def test_filtros_de_situacao_pagamento_e_cliente(repositorio: list[tuple]) -> None:
    dados = buscar_dados_relatorio_vendas(
        "01/11/2026", "30/11/2026", 7, "parcelada", "Crediario"
    )
    assert repositorio[-1] == ("01/11/2026", "30/11/2026", 7)
    assert [v.numero for v in dados.vendas] == [5]
    assert (dados.cliente, dados.situacao, dados.pagamento) == (
        "Ana",
        "Parcelada",
        "Crediário",
    )
    assert (
        buscar_dados_relatorio_vendas("01/11/2026", "30/11/2026", 99).cliente == "Nº 99"
    )
    assert (
        buscar_dados_relatorio_vendas("01/11/2026", "30/11/2026", None, "x").vendas
        == ()
    )


def test_data_invalida_levanta_erro_e_fachada_devolve_none(
    repositorio: list[tuple], tmp_path: Path
) -> None:
    with pytest.raises(ValueError):
        buscar_dados_relatorio_vendas("31/02/2026", "30/11/2026")
    assert (
        PrintRelatVenda.gerar_relatorio_por_periodo(
            "2026-11-01", "30/11/2026", pasta_destino=str(tmp_path)
        )
        is None
    )
    assert repositorio == []


def test_ticket_medio_sem_vendas_e_zero() -> None:
    dados = DadosRelatorioVendas(
        "01/01/2020", "31/01/2020", "Todos", "Todas", "Todos", ()
    )
    assert (dados.quantidade, dados.total_centavos, dados.ticket_medio_centavos) == (
        0,
        0,
        0,
    )


def test_desenho_no_padrao(tmp_path: Path, app: QApplication) -> None:
    vendas = tuple(
        LinhaVenda(
            n, "20/11/2026", f"Cliente {n}", "Pix", 1, 50, 123456, 2000 if n % 2 else 0
        )
        for n in range(80, 0, -1)
    )
    dados = DadosRelatorioVendas(
        "01/11/2026", "30/11/2026", "Todos", "Concluída", "Pix", vendas
    )
    empresa = SimpleNamespace(
        nome="Loja Exemplo", cnpj="", endereco="", telefone="", email="", logo=None
    )
    caminho = desenhar_relatorio_vendas(
        dados, tmp_path / "vendas.pdf", empresa, datetime(2026, 12, 3, 9, 30)
    )

    textos = _textos(caminho)
    assert len(textos) >= 2
    assert all("Relatório de vendas" in texto for texto in textos)
    assert all(f"Página {i} de {len(textos)}" in t for i, t in enumerate(textos, 1))
    primeira, ultima = textos[0], textos[-1]
    assert "FILTROS" in primeira and "Concluída" in primeira
    assert "01/11/2026 a 30/11/2026" in primeira
    assert "R$ 1.234,56" in primeira
    assert "Devolvido" in primeira
    assert "R$ 98.764,80" in ultima  # total da tabela e dos totais
    assert "R$ 800,00" in ultima  # devolvido: 40 x R$ 20,00
    assert "Total líquido" in ultima and "R$ 97.964,80" in ultima
    assert "R$ 40,00" in ultima  # descontos
    assert "Quantidade de vendas" in ultima and "80" in ultima


def test_desenho_sem_vendas_mostra_aviso(tmp_path: Path, app: QApplication) -> None:
    dados = DadosRelatorioVendas(
        "01/01/2020", "31/01/2020", "Todos", "Todas", "Todos", ()
    )
    texto = _textos(desenhar_relatorio_vendas(dados, tmp_path / "vazio.pdf"))[0]
    assert "Nenhuma venda encontrada para os filtros aplicados." in texto
    assert "R$ 0,00" in texto
