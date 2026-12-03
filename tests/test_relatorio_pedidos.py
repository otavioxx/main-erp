from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.reports import print_relat_pedido
from mainerp.reports.print_relat_pedido import (
    DadosRelatorioPedidos,
    LinhaPedido,
    PrintRelatPedido,
    buscar_dados_relatorio_pedidos,
    desenhar_relatorio_pedidos,
)


def _registro(
    numero: int,
    data: str,
    situacao: str | None,
    total: float,
    frete: float = 0.0,
    desconto: float = 0.0,
    fornecedor: str | None = "Malharia",
    recebimento: str | None = None,
    observacao: str | None = None,
) -> tuple:
    """Tupla no formato de Pedido.buscar_para_listagem (valores em reais)."""
    return (
        numero, 1, data, recebimento, total, frete, observacao, situacao, desconto,
        fornecedor,
    )  # fmt: skip


@pytest.fixture
def consultas(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    chamadas: list[tuple] = []
    registros = [
        _registro(
            9, "2026-11-30", "recebido", 1234.56, 25.0, 10.0, recebimento="2026-12-02"
        ),
        _registro(8, "2026-11-20", None, 300.0, observacao="  Entregar cedo  "),
        _registro(7, "2026-11-10", "cancelado", 50.05, fornecedor=None),
    ]

    def buscar(inicio, fim, fornecedor_id, status):
        chamadas.append((inicio, fim, fornecedor_id, status))
        return registros

    monkeypatch.setattr(print_relat_pedido.Pedido, "buscar_para_listagem", buscar)
    monkeypatch.setattr(
        print_relat_pedido.Fornecedor,
        "buscar_por_id",
        lambda fornecedor_id: (
            SimpleNamespace(nome="Malharia") if fornecedor_id == 3 else None
        ),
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


def test_busca_converte_datas_e_calcula_em_centavos(consultas: list[tuple]) -> None:
    dados = buscar_dados_relatorio_pedidos("01/11/2026", "30/11/2026")

    assert consultas == [("2026-11-01", "2026-11-30", None, None)]
    assert dados.pedidos[0] == LinhaPedido(
        9, "30/11/2026", "Malharia", "Recebido", "02/12/2026", 123456, 2500, 1000, ""
    )
    assert dados.pedidos[0].subtotal_centavos == 121956
    assert dados.pedidos[1].situacao == "Pendente"  # situação vazia conta como pendente
    assert dados.pedidos[1].observacao == "Entregar cedo"
    assert dados.pedidos[2].fornecedor == "Fornecedor não informado"
    assert (dados.periodo, dados.fornecedor, dados.situacao) == (
        "01/11/2026 a 30/11/2026",
        "Todos",
        "Todas",
    )
    assert (dados.quantidade, dados.total_centavos) == (3, 158461)
    assert (dados.frete_centavos, dados.desconto_centavos) == (2500, 1000)
    assert dados.subtotal_centavos == 156961
    assert [dados.contar(s) for s in ("pendente", "recebido", "cancelado")] == [1, 1, 1]


@pytest.mark.parametrize(
    ("inicio", "fim", "periodo", "esperado"),
    [
        ("", "", "Todos", (None, None)),
        (None, None, "Todos", (None, None)),
        ("01/11/2026", "", "A partir de 01/11/2026", ("2026-11-01", None)),
        ("", "30/11/2026", "Até 30/11/2026", (None, "2026-11-30")),
    ],
)
def test_periodo_aberto(
    consultas: list[tuple], inicio, fim, periodo: str, esperado: tuple
) -> None:
    assert buscar_dados_relatorio_pedidos(inicio, fim).periodo == periodo
    assert consultas[-1][:2] == esperado


def test_filtros_de_fornecedor_e_situacao(consultas: list[tuple]) -> None:
    dados = buscar_dados_relatorio_pedidos("", "", 3, "recebido")
    assert consultas[-1] == (None, None, 3, "recebido")
    assert (dados.fornecedor, dados.situacao) == ("Malharia", "Recebido")
    assert buscar_dados_relatorio_pedidos("", "", 99).fornecedor == "Nº 99"


def test_data_invalida_e_fachada(consultas: list[tuple], tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        buscar_dados_relatorio_pedidos("2026-11-01", "")
    assert (
        PrintRelatPedido.gerar_relatorio_por_periodo(
            "31/02/2026", "", pasta_destino=str(tmp_path)
        )
        is None
    )
    assert consultas == []


def test_desenho_com_observacoes_e_totais(tmp_path: Path, app: QApplication) -> None:
    pedidos = tuple(
        LinhaPedido(
            n, "20/11/2026", f"Fornecedor {n}", "Recebido" if n % 2 else "Pendente",
            "22/11/2026" if n % 2 else "", 100000, 1500 if n % 3 == 0 else 0,
            500 if n % 4 == 0 else 0, "Conferir grade" if n == 1 else "",
        )
        for n in range(60, 0, -1)
    )  # fmt: skip
    dados = DadosRelatorioPedidos("01/11/2026 a 30/11/2026", "Todos", "Todas", pedidos)
    caminho = desenhar_relatorio_pedidos(
        dados, tmp_path / "pedidos.pdf", None, datetime(2026, 12, 3, 9, 30)
    )

    textos = _textos(caminho)
    assert len(textos) >= 2
    assert all(f"Página {i} de {len(textos)}" in t for i, t in enumerate(textos, 1))
    ultima = textos[-1]
    assert "R$ 6.000.000,00" not in ultima
    assert "R$ 60.000,00" in ultima  # valor total
    assert "R$ 300,00" in ultima  # frete: 20 pedidos x R$ 15,00
    assert "R$ 75,00" in ultima  # descontos: 15 pedidos x R$ 5,00
    assert "R$ 59.775,00" in ultima  # produtos = total + desconto - frete
    assert "Pedido 1 (Fornecedor 1): Conferir grade" in ultima
    assert "Cancelados" in ultima


def test_desenho_sem_pedidos(tmp_path: Path, app: QApplication) -> None:
    dados = DadosRelatorioPedidos("Todos", "Todos", "Todas", ())
    texto = _textos(desenhar_relatorio_pedidos(dados, tmp_path / "vazio.pdf"))[0]
    assert "Nenhum pedido encontrado para os filtros aplicados." in texto
    assert "OBSERVAÇÕES" not in texto
