"""PDFs da tela Estoque: movimentações, folha de contagem e diferenças."""

from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path

import pytest
from auxiliares import texto_pdf, textos_pdf
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.data.database import Database
from mainerp.data.models.inventario import (
    CANCELADO,
    Inventario,
    InventarioResumo,
    ItemInventario,
)
from mainerp.data.models.movimentacao_estoque import MovimentacaoProduto
from mainerp.reports import print_estoque
from mainerp.reports.print_estoque import (
    PrintEstoque,
    desenhar_diferencas,
    desenhar_folha_contagem,
    desenhar_movimentacoes,
)
from mainerp.ui.views import estoque_view, inventario_view

RESUMO = InventarioResumo(
    3, "Grupo: JEANS", "aberto", "2026-12-18 09:05:00", None, 3, 2, 2, 0
)
ITENS = [
    ItemInventario(1, "SAIA", "AZUL", "M", 4, 1, 3),  # sobra 2
    ItemInventario(2, "ÁGUIA", "", "", None, 0, 7654),  # não contado
    ItemInventario(3, "BLUSA", "", "G", 6, 1, 7),  # sem diferença
    ItemInventario(5, "CALÇA", "", "P", 0, 0, 5),  # falta 5
]


@pytest.fixture
def banco(
    app: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Database]:
    database = Database(str(tmp_path / "estoque.db"))
    for modulo in ("mainerp.data.database_utils", "mainerp.data.models.base_model"):
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: database)
    monkeypatch.setattr(print_estoque.Empresa, "buscar", lambda: None)
    with database.transacao() as cursor:
        cursor.executemany(
            "INSERT INTO produtos (id, nome, estoque) VALUES (?, ?, 5)",
            [(1, "CALCA"), (2, "BLUSA")],
        )
        cursor.executemany(
            "INSERT INTO movimentacoes_estoque "
            "(produto_id, data_hora, tipo, quantidade, saldo, origem) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, f"{date.today()} 10:00:00", "EP", 5, 5, "Pedido nº 1"),
                (2, f"{date.today()} 11:00:00", "SV", -2, 5, "Venda nº 1"),
            ],
        )
    yield database
    database.close_connection()


@pytest.fixture
def abertos(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[tuple[str, str]]:
    """Textos e títulos dos PDFs abertos pelas telas, gerados na pasta do teste."""
    monkeypatch.chdir(tmp_path)
    vistos: list[tuple[str, str]] = []

    def mostrar(_pai: object, caminho: str | None, titulo: str) -> None:
        assert caminho is not None
        vistos.append((texto_pdf(caminho), titulo))

    for modulo in (estoque_view, inventario_view):
        monkeypatch.setattr(modulo, "mostrar_pdf", mostrar)
    return vistos


def test_movimentacoes_soma_e_repete_o_cabecalho(
    app: QApplication, tmp_path: Path
) -> None:
    movimentacoes = [
        MovimentacaoProduto(
            "2026-12-18 14:30:59", "SV" if n % 2 else "EP", -1 if n % 2 else 3,
            n, f"Origem {n}", n, f"PRODUTO {n}", "AZUL", "M",
        )
        for n in range(100)
    ]  # fmt: skip
    textos = textos_pdf(
        desenhar_movimentacoes(
            movimentacoes,
            "Todos",
            [("Tipo", "Saídas")],
            tmp_path / "m.pdf",
            None,
            datetime(2026, 12, 18, 15, 0),
        )
    )
    assert len(textos) > 1
    assert all("Movimentações de estoque" in texto for texto in textos)
    assert all("Todo o período" in texto for texto in textos)
    assert "18/12/2026 14:30" in textos[0]
    assert "Saída por venda" in textos[0]
    for trecho in ("+3", "-1", "Saídas"):
        assert trecho in textos[0]
    for total in ("150", "50", "100"):
        assert total in textos[-1]


def test_movimentacoes_vazias(app: QApplication, tmp_path: Path) -> None:
    texto = texto_pdf(desenhar_movimentacoes([], "Todos", [], tmp_path / "v.pdf"))
    assert "Nenhuma movimentação encontrada" in texto


def test_folha_em_ordem_alfabetica_e_sem_o_estoque(
    app: QApplication, tmp_path: Path
) -> None:
    texto = texto_pdf(desenhar_folha_contagem(RESUMO, ITENS, tmp_path / "f.pdf"))
    assert "Inventário Nº 3" in texto
    assert "Grupo: JEANS" in texto
    posicoes = [texto.index(nome) for nome in ("ÁGUIA", "BLUSA", "CALÇA", "SAIA")]
    assert posicoes == sorted(posicoes)
    assert "7654" not in texto
    assert "Estoque" not in texto


def test_diferencas_lista_so_sobras_e_faltas(app: QApplication, tmp_path: Path) -> None:
    texto = texto_pdf(desenhar_diferencas(RESUMO, ITENS, tmp_path / "d.pdf"))
    for trecho in ("SAIA", "+2", "CALÇA", "-5", "3 de 4", "Aberto"):
        assert trecho in texto
    assert "BLUSA" not in texto
    assert "ÁGUIA" not in texto

    cancelado = RESUMO._replace(status=CANCELADO, encerrado_em="2026-12-19 08:00:00")
    texto = texto_pdf(desenhar_diferencas(cancelado, ITENS[2:3], tmp_path / "c.pdf"))
    assert "Cancelado" in texto
    assert "19/12/2026 08:00" in texto
    assert "Nenhuma diferença encontrada." in texto


def test_falha_devolve_none(
    banco: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar(_inventario_id: int) -> None:
        raise RuntimeError("banco")

    monkeypatch.setattr(Inventario, "itens", falhar)
    assert PrintEstoque.diferencas(RESUMO, str(tmp_path)) is None


def test_relatorio_segue_o_que_a_tela_mostra(
    banco: Database,
    abertos: list[tuple[str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tela = estoque_view.MovimentacoesView()
    tela.combo_tipo.setCurrentText("Saídas")
    tela.btn_relatorio.click()
    texto, titulo = abertos[-1]
    assert titulo == "Movimentações de estoque"
    assert "BLUSA" in texto
    assert "CALCA" not in texto
    assert f"{tela.data_inicio.text()} a {tela.data_fim.text()}" in texto

    tela._buscar_por_codigo("1")
    tela.btn_relatorio.click()
    assert "Código 1" in abertos[-1][0]
    assert "CALCA" in abertos[-1][0]
    assert "BLUSA" not in abertos[-1][0]

    avisos: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda _pai, _titulo, texto: avisos.append(texto)
    )
    tela.data_inicio.setText("31/02/2026")
    tela.btn_relatorio.click()
    assert avisos == ["Corrija o período antes de gerar o relatório."]
    assert len(abertos) == 2
    tela.deleteLater()


def test_botoes_do_inventario(banco: Database, abertos: list[tuple[str, str]]) -> None:
    numero = Inventario.abrir("Todos os produtos", [1, 2])
    tela = inventario_view.InventarioView()
    tela.tabela.selectRow(0)
    tela._atualizar_acoes()
    assert tela.btn_folha.isEnabled()
    assert not tela.btn_diferencas.isEnabled()
    tela.btn_folha.click()
    assert abertos[-1][1] == "Folha de contagem"

    Inventario.contar(numero, 1, 8)  # o 2 fica sem contar
    Inventario.finalizar(numero)
    tela.carregar_dados()
    tela.tabela.selectRow(0)
    tela._atualizar_acoes()
    assert not tela.btn_folha.isEnabled()
    tela.btn_diferencas.click()
    texto, titulo = abertos[-1]
    assert titulo == "Diferenças do inventário"
    for trecho in ("+3", "BLUSA", "-5", "1 de 2", "Finalizado"):
        assert trecho in texto
    tela.deleteLater()
