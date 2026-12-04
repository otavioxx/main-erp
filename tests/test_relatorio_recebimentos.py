from datetime import date, datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.domain.utils.recebimento_utils import (
    filtrar_recebimentos,
    passa_filtro_data,
    passa_filtro_status,
)
from mainerp.reports import print_relat_recebimento
from mainerp.reports.print_relat_recebimento import (
    DadosRelatorioRecebimentos,
    LinhaRecebimento,
    PrintRelatRecebimento,
    buscar_dados_relatorio_recebimentos,
    desenhar_relatorio_recebimentos,
)

HOJE = date(2026, 12, 3)


def _aberta(
    id_: int,
    venda: int,
    parcela: int,
    cliente: str | None,
    vencimento: str | None,
    valor: float,
) -> tuple:
    """Tupla no formato de Duplicata.buscar_para_recebimento."""
    return (id_, 1, venda, parcela, valor, vencimento, None, "aberto", cliente,
            0.0, "2026-10-01", None, 0, None)  # fmt: skip


def _paga(
    id_: int,
    venda: int,
    parcela: int,
    cliente: str | None,
    pagamento: str | None,
    valor: float,
    recebido: float,
    forma: str = "Pix",
) -> tuple:
    return (id_, 1, venda, parcela, valor, "2026-11-01", pagamento, "pago", cliente,
            0.0, "2026-10-01", forma, 1, recebido)  # fmt: skip


REGISTROS = [
    # O mesmo id 1 aparece nas duas tabelas: o relatório não mostra mais o id.
    _aberta(1, 10, 2, "Zé", "2026-12-10", 50.00),
    _aberta(2, 11, 1, "Ana", "2026-11-20", 30.00),  # vencida
    _paga(1, 10, 1, "Zé", "2026-11-20", 50.00, 48.50, "Dinheiro"),
    _paga(2, 12, 1, "Álvaro", "2026-11-20", 20.00, 20.00),
    _aberta(3, 13, 1, "João Ávila", None, 10.00),  # sem vencimento
]
TOTAL_PARCELAS = {10: 2, 11: 3, 12: 1, 13: 0}


@pytest.fixture
def modelo(monkeypatch: pytest.MonkeyPatch) -> None:
    duplicata = print_relat_recebimento.Duplicata
    monkeypatch.setattr(duplicata, "buscar_para_recebimento", lambda: REGISTROS)
    monkeypatch.setattr(
        duplicata, "contar_parcelas_por_venda", lambda v: TOTAL_PARCELAS[v]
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


@pytest.mark.parametrize(
    ("filtro", "status", "vencimento", "esperado"),
    [
        ("Abertas", "aberto", "2026-12-10", True),
        ("Abertas", "pago", "2026-11-01", False),
        ("Vencidas", "aberto", "2026-12-02", True),
        ("Vencidas", "aberto", "2026-12-03", False),
        ("Vencidas", "aberto", None, False),
        ("Vencidas", "aberto", "data ruim", False),
        ("Vencidas", "pago", "2026-11-01", False),
        ("Pagas", "pago", None, True),
        ("Todas", "aberto", None, True),
        ("Outro", "aberto", None, False),
    ],
)
def test_filtro_de_status(
    filtro: str, status: str, vencimento: str | None, esperado: bool
) -> None:
    assert passa_filtro_status(filtro, status, vencimento, HOJE) is esperado


def test_filtro_de_data_usa_vencimento_ou_pagamento() -> None:
    inicio, fim = date(2026, 11, 1), date(2026, 11, 30)
    assert passa_filtro_data("aberto", "2026-11-10", "2026-12-10", inicio, fim)
    assert not passa_filtro_data("pago", "2026-11-10", "2026-12-10", inicio, fim)
    assert passa_filtro_data("pago", "2026-12-10", "2026-11-30", inicio, fim)
    assert passa_filtro_data("aberto", None, None, None, None)
    assert not passa_filtro_data("aberto", None, None, inicio, None)
    assert not passa_filtro_data("aberto", "ruim", None, None, fim)


def test_filtro_de_cliente_ignora_acentos_e_maiusculas() -> None:
    filtradas = filtrar_recebimentos(REGISTROS, "Todas", None, None, " avila ", HOJE)
    assert [r[8] for r in filtradas] == ["João Ávila"]
    assert len(filtrar_recebimentos(REGISTROS, "Todas", None, None, "", HOJE)) == 5


def test_busca_ordena_e_calcula(modelo: None) -> None:
    dados = buscar_dados_relatorio_recebimentos("", "", "Todas", hoje=HOJE)

    assert dados.parcelas == (
        # Sem data de referência primeiro; no mesmo dia, pelo nome sem acentos.
        LinhaRecebimento(13, "1/1", "João Ávila", "-", 1000, "Aberta", "", None, ""),
        LinhaRecebimento(
            12, "1/1", "Álvaro", "01/11/2026", 2000, "Paga", "20/11/2026", 2000, "Pix"
        ),
        LinhaRecebimento(11, "1/3", "Ana", "20/11/2026", 3000, "Vencida", "", None, ""),
        LinhaRecebimento(
            10, "1/2", "Zé", "01/11/2026", 5000, "Paga", "20/11/2026", 4850, "Dinheiro"
        ),
        LinhaRecebimento(10, "2/2", "Zé", "10/12/2026", 5000, "Aberta", "", None, ""),
    )
    assert (dados.periodo, dados.situacao, dados.cliente) == ("Todos", "Todas", "Todos")
    assert dados.contar("Aberta", "Vencida") == 3
    assert (dados.aberto_centavos, dados.vencido_centavos) == (9000, 3000)
    assert (dados.recebido_centavos, dados.total_geral_centavos) == (6850, 15850)
    assert dados.valor_centavos == 16000


def test_busca_aplica_filtros_da_tela(modelo: None) -> None:
    dados = buscar_dados_relatorio_recebimentos(
        "01/11/2026", "30/11/2026", "Pagas", "ze", hoje=HOJE
    )
    assert [(p.venda, p.parcela) for p in dados.parcelas] == [(10, "1/2")]
    assert (dados.periodo, dados.cliente) == ("01/11/2026 a 30/11/2026", "ze")

    vencidas = buscar_dados_relatorio_recebimentos("", "", "Vencidas", hoje=HOJE)
    assert [p.venda for p in vencidas.parcelas] == [11]


def test_data_invalida_e_fachada(modelo: None, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        buscar_dados_relatorio_recebimentos("2026-11-01", "", "Todas")
    assert (
        PrintRelatRecebimento.gerar_relatorio(
            "2026-11-01", "", "Todas", pasta_destino=str(tmp_path)
        )
        is None
    )


def test_desenho_no_padrao(tmp_path: Path, app: QApplication) -> None:
    parcelas = tuple(
        LinhaRecebimento(
            100 + n, "1/2", f"Cliente {n}", "20/11/2026", 12345,
            "Paga" if n % 2 else "Vencida", "21/11/2026" if n % 2 else "",
            12000 if n % 2 else None, "Pix" if n % 2 else "",
        )
        for n in range(70)
    )  # fmt: skip
    dados = DadosRelatorioRecebimentos("Todos", "Todas", "Todos", parcelas)
    caminho = desenhar_relatorio_recebimentos(
        dados, tmp_path / "recebimentos.pdf", None, datetime(2026, 12, 3, 9, 30)
    )

    textos = _textos(caminho)
    assert len(textos) >= 2
    assert all("Relatório de recebimentos" in texto for texto in textos)
    assert all("Todo o período" in texto for texto in textos)
    assert all(f"Página {i} de {len(textos)}" in t for i, t in enumerate(textos, 1))
    assert "R$ 123,45" in textos[0]
    assert "Recebido" not in textos[0]  # só nos totais, não como coluna
    ultima = textos[-1]
    assert "R$ 8.641,50" in ultima  # 70 x R$ 123,45
    assert "R$ 4.200,00" in ultima  # recebido nos totais: 35 x R$ 120,00
    assert "R$ 4.320,75" in ultima  # vencido: 35 x R$ 123,45
    assert "R$ 8.520,75" in ultima  # total geral


def test_desenho_sem_parcelas(tmp_path: Path, app: QApplication) -> None:
    dados = DadosRelatorioRecebimentos("01/01/2020 a 31/01/2020", "Pagas", "Todos", ())
    texto = _textos(desenhar_relatorio_recebimentos(dados, tmp_path / "v.pdf"))[0]
    assert "Nenhuma parcela encontrada para os filtros aplicados." in texto
