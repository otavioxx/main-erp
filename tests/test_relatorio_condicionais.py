from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.reports import print_relat_condicional
from mainerp.reports.print_relat_condicional import (
    DadosRelatorioCondicionais,
    LinhaCondicional,
    PrintRelatCondicional,
    buscar_dados_relatorio_condicionais,
    desenhar_relatorio_condicionais,
)


def _registro(
    numero: int,
    data: str,
    situacao: str | None,
    cliente_id: int | None = 1,
    cliente: str | None = "Ana",
    prevista: str | None = "2026-12-05",
    itens: int = 2,
) -> tuple:
    """Tupla no formato de Condicional.buscar_todas."""
    return (numero, cliente_id, data, prevista, situacao, None, 0.0, cliente, itens)


# número → (subtotal em reais por item, quantidade, desconto em reais)
VALORES = {
    1: ([(10.00, 3)], 5.00),
    2: ([(49.90, 1), (0.10, 1)], 0.0),
    3: ([], 15.00),  # sem itens e com desconto: total zero, nunca negativo
    4: ([(100.00, 1)], 0.0),
}


@pytest.fixture
def modelo(monkeypatch: pytest.MonkeyPatch) -> None:
    registros = [
        _registro(1, "2026-11-10", "ativa"),
        _registro(
            2, "2026-11-20", "devolvida", cliente_id=2, cliente=None, prevista=None
        ),
        _registro(3, "2026-11-20", None, itens=0),
        _registro(4, "2026-10-31", "convertida"),
        _registro(5, "data ruim", "ativa"),
    ]

    def buscar_por_id(numero: int) -> SimpleNamespace:
        itens, desconto = VALORES[numero]
        return SimpleNamespace(
            calcular_subtotal_centavos=lambda: sum(
                round(preco * 100) * quantidade for preco, quantidade in itens
            ),
            desconto=desconto,
        )

    condicional = print_relat_condicional.Condicional
    monkeypatch.setattr(condicional, "buscar_todas", lambda: registros)
    monkeypatch.setattr(condicional, "buscar_por_id", buscar_por_id)
    monkeypatch.setattr(
        condicional, "buscar_nome_cliente", lambda i: "Ana" if i == 1 else None
    )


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


def test_busca_filtra_periodo_ordena_e_calcula(modelo: None) -> None:
    dados = buscar_dados_relatorio_condicionais("01/11/2026", "30/11/2026", "todos")

    assert dados.condicionais == (
        LinhaCondicional(3, "20/11/2026", "Ana", "05/12/2026", "Ativa", 0, 0),
        LinhaCondicional(
            2,
            "20/11/2026",
            "Cliente não informado",
            "Não definida",
            "Devolvida",
            2,
            5000,
        ),
        LinhaCondicional(1, "10/11/2026", "Ana", "05/12/2026", "Ativa", 2, 2500),
    )
    assert (dados.cliente, dados.situacao) == ("Todos", "Todas")
    assert (dados.quantidade, dados.itens, dados.total_centavos) == (3, 4, 7500)
    assert [dados.contar(s) for s in ("ativa", "convertida", "devolvida")] == [2, 0, 1]


@pytest.mark.parametrize(
    ("filtro", "numeros", "rotulo"),
    [
        ("ativas", [3, 1], "Ativas"),
        ("devolvidas", [2], "Devolvidas"),
        ("convertidas", [], "Convertidas"),
        ("todos", [3, 2, 1], "Todas"),
        (None, [3, 2, 1], "Todas"),
    ],
)
def test_filtro_de_situacao(
    modelo: None, filtro: str | None, numeros: list[int], rotulo: str
) -> None:
    dados = buscar_dados_relatorio_condicionais("01/11/2026", "30/11/2026", filtro)
    assert [c.numero for c in dados.condicionais] == numeros
    assert dados.situacao == rotulo


def test_filtro_de_cliente(modelo: None) -> None:
    dados = buscar_dados_relatorio_condicionais("01/10/2026", "30/11/2026", None, 1)
    assert [c.numero for c in dados.condicionais] == [3, 1, 4]
    assert dados.cliente == "Ana"
    vazio = buscar_dados_relatorio_condicionais("01/10/2026", "30/11/2026", None, 9)
    assert (vazio.condicionais, vazio.cliente) == ((), "Nº 9")


def test_data_invalida_e_fachada(modelo: None, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        buscar_dados_relatorio_condicionais("2026-11-01", "30/11/2026")
    assert (
        PrintRelatCondicional.gerar_relatorio_por_periodo(
            "01/11/2026", "", pasta_destino=str(tmp_path)
        )
        is None
    )


def test_desenho_no_padrao(tmp_path: Path, app: QApplication) -> None:
    condicionais = tuple(
        LinhaCondicional(
            n, "20/11/2026", f"Cliente {n}", "05/12/2026",
            ("Ativa", "Convertida", "Devolvida")[n % 3], 2, 12345,
        )
        for n in range(70, 0, -1)
    )  # fmt: skip
    dados = DadosRelatorioCondicionais(
        "01/11/2026", "30/11/2026", "Todos", "Todas", condicionais
    )
    caminho = desenhar_relatorio_condicionais(
        dados, tmp_path / "condicionais.pdf", None, datetime(2026, 12, 3, 9, 30)
    )

    textos = _textos(caminho)
    assert len(textos) >= 2
    assert all("Relatório de condicionais" in texto for texto in textos)
    assert all(f"Página {i} de {len(textos)}" in t for i, t in enumerate(textos, 1))
    assert "R$ 123,45" in textos[0]
    ultima = textos[-1]
    assert "R$ 8.641,50" in ultima  # 70 x R$ 123,45
    assert "140" in ultima  # itens
    assert "Convertidas" in ultima and "Devolvidas" in ultima


def test_desenho_sem_condicionais(tmp_path: Path, app: QApplication) -> None:
    dados = DadosRelatorioCondicionais("01/01/2020", "31/01/2020", "Todos", "Todas", ())
    texto = _textos(desenhar_relatorio_condicionais(dados, tmp_path / "v.pdf"))[0]
    assert "Nenhuma condicional encontrada para os filtros aplicados." in texto
