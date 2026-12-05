from datetime import date, datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.data.database import Database
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.vale_troca import ValeTroca
from mainerp.data.models.venda import Venda
from mainerp.reports import print_relat_devolucao
from mainerp.reports.print_relat_devolucao import (
    DadosRelatorioDevolucoes,
    LinhaDevolucao,
    PrintRelatDevolucao,
    buscar_dados_relatorio_devolucoes,
    desenhar_relatorio_devolucoes,
)

# Formato de Devolucao.listar_para_relatorio: id, data, venda, cliente,
# devolvido, abatido, ressarcido, forma gravada e vale emitido (centavos).
REGISTROS = [
    (9, "2026-12-03", 50, "Ana", 10000, 0, 10000, "Pix", 3000),  # vale + Pix
    (8, "2026-12-02", 49, "José Ávila", 4000, 0, 4000, "Vale-troca", 4000),
    (7, "2026-11-30", 48, "Ana", 9000, 6000, 3000, "Dinheiro", 0),  # crediário
    (6, "2026-11-29", 47, None, 2500, 2500, 0, None, 0),  # só abatimento
    (5, "2026-11-28", 46, "Bruno", 1500, 0, 1500, "Cartão", 0),
]


@pytest.fixture
def modelo(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    chamadas: list[tuple] = []

    def listar(inicio: date | None, fim: date | None) -> list[tuple]:
        chamadas.append((inicio, fim))
        return REGISTROS

    monkeypatch.setattr(
        print_relat_devolucao.Devolucao, "listar_para_relatorio", listar
    )
    return chamadas


@pytest.fixture
def app() -> QApplication:
    instancia = QApplication.instance()
    if isinstance(instancia, QApplication):
        return instancia
    return QApplication([])


def _textos(caminho: Path) -> list[str]:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    textos = [documento.getAllText(p).text() for p in range(documento.pageCount())]
    documento.close()
    return textos


def test_busca_separa_o_ressarcimento_por_forma(modelo: list[tuple]) -> None:
    dados = buscar_dados_relatorio_devolucoes("28/11/2026", "03/12/2026")

    assert modelo == [(date(2026, 11, 28), date(2026, 12, 3))]
    assert [d.numero for d in dados.devolucoes] == [9, 8, 7, 6, 5]
    assert dados.devolucoes[3].cliente == "Cliente não informado"
    assert dados.devolucoes[0].data == "03/12/2026"
    assert (dados.periodo, dados.cliente) == ("28/11/2026 a 03/12/2026", "Todos")
    assert dados.quantidade == 5
    assert dados.devolvido_centavos == 27000
    assert dados.abatido_centavos == 8500
    assert dados.ressarcido_centavos == 18500
    assert [dados.ressarcido_em(forma) for forma in ("Dinheiro", "Pix", "Cartão")] == [
        3000,
        7000,
        1500,
    ]
    assert dados.ressarcido_em("Vale-troca") == 7000
    assert (
        sum(dados.ressarcido_em(forma) for forma in print_relat_devolucao.FORMAS)
        == dados.ressarcido_centavos
    )


def test_busca_filtra_cliente_sem_acentos_e_por_numero(modelo: list[tuple]) -> None:
    dados = buscar_dados_relatorio_devolucoes("", "", " avila ")
    assert [d.numero for d in dados.devolucoes] == [8]
    assert (dados.periodo, dados.cliente) == ("Todos", "avila")

    # O número (F3) ignora período e cliente, como na tela.
    dados = buscar_dados_relatorio_devolucoes("01/01/2020", "", "ana", numero=6)
    assert modelo[-1] == (None, None)
    assert [d.numero for d in dados.devolucoes] == [6]
    assert (dados.periodo, dados.cliente) == ("Devolução Nº 6", "Todos")


def test_data_invalida_e_fachada(modelo: list[tuple], tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        buscar_dados_relatorio_devolucoes("2026-11-01", "")
    assert (
        PrintRelatDevolucao.gerar_relatorio(
            "2026-11-01", "", pasta_destino=str(tmp_path)
        )
        is None
    )


def test_fachada_gera_o_pdf(
    modelo: list[tuple], tmp_path: Path, app: QApplication, monkeypatch
) -> None:
    monkeypatch.setattr(print_relat_devolucao.Empresa, "buscar", lambda: None)
    caminho = PrintRelatDevolucao.gerar_relatorio("", "", pasta_destino=str(tmp_path))
    assert caminho is not None
    assert Path(caminho).name.startswith("relatorio_devolucoes_")
    assert "Vale-troca + Pix" in _textos(Path(caminho))[0]


def test_desenho_no_padrao(tmp_path: Path, app: QApplication) -> None:
    devolucoes = tuple(
        LinhaDevolucao(
            100 + n, "20/11/2026", 500 + n, f"Cliente {n}", 12345,
            2345 if n % 2 else 0, 10000 if n % 2 else 12345,
            "Pix" if n % 2 else "Vale-troca", 0 if n % 2 else 12345,
        )
        for n in range(70)
    )  # fmt: skip
    dados = DadosRelatorioDevolucoes("Todos", "Todos", devolucoes)
    caminho = desenhar_relatorio_devolucoes(
        dados, tmp_path / "devolucoes.pdf", None, datetime(2026, 12, 5, 9, 30)
    )

    textos = _textos(caminho)
    assert len(textos) >= 2
    assert all("Relatório de devoluções" in texto for texto in textos)
    assert all("Todo o período" in texto for texto in textos)
    assert all(f"Página {i} de {len(textos)}" in t for i, t in enumerate(textos, 1))
    assert "R$ 123,45" in textos[0]
    ultima = textos[-1]
    assert "R$ 8.641,50" in ultima  # devolvido: 70 x R$ 123,45
    assert "R$ 820,75" in ultima  # abatido: 35 x R$ 23,45
    assert "R$ 3.500,00" in ultima  # em Pix: 35 x R$ 100,00
    assert "R$ 4.320,75" in ultima  # em vale: 35 x R$ 123,45
    assert "R$ 7.820,75" in ultima  # total ressarcido
    assert "Ressarcido em Cartão" in ultima


def test_desenho_sem_devolucoes(tmp_path: Path, app: QApplication) -> None:
    dados = DadosRelatorioDevolucoes("01/01/2020 a 31/01/2020", "Todos", ())
    texto = _textos(desenhar_relatorio_devolucoes(dados, tmp_path / "v.pdf"))[0]
    assert "Nenhuma devolução encontrada para os filtros aplicados." in texto


@pytest.fixture
def banco(tmp_path, monkeypatch):
    banco = Database(str(tmp_path / "devolucoes.db"))
    for alvo in (
        "mainerp.data.database_utils.obter_database",
        "mainerp.data.models.base_model.obter_database",
        "mainerp.data.models.venda.obter_database",
        "mainerp.data.models.devolucao.obter_database",
        "mainerp.data.models.vale_troca.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Maria')")
        cursor.executemany(
            "INSERT INTO produtos (id, nome, estoque) VALUES (?, ?, 5)",
            [(1, "Camisa"), (2, "Calça")],
        )
    yield banco
    banco.close_connection()


def _venda(banco: Database, forma: str, vale: float = 0.0) -> list[int]:
    """Venda à vista de R$ 100,00 (itens de R$ 40,00 e R$ 60,00) da Maria."""
    venda_id = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento=forma,
        status="concluida",
        valor_vale=vale,
    ).salvar()
    ids = []
    with banco.transacao() as cursor:
        for produto, preco in ((1, 4000), (2, 6000)):
            cursor.execute(
                "INSERT INTO itens_venda (venda_id, produto_id, quantidade, "
                "preco_unitario_centavos) VALUES (?, ?, 1, ?)",
                (venda_id, produto, preco),
            )
            ids.append(cursor.lastrowid)
    return ids


def test_listar_para_relatorio_traz_valores_e_vale(banco: Database) -> None:
    # Vale de R$ 30,00 emitido numa devolução anterior, fora do período.
    item, _ = _venda(banco, "Dinheiro")
    primeira = Devolucao.registrar(_venda_id(banco, item), {item: 1}, "Vale-troca")
    with banco.transacao() as cursor:
        cursor.execute(
            "UPDATE devolucoes SET data_devolucao = '2020-01-01' WHERE id = ?",
            (primeira,),
        )
    assert ValeTroca.saldo_cliente(7) == 4000

    item_a, item_b = _venda(banco, "Pix", vale=30.0)
    segunda = Devolucao.registrar(
        _venda_id(banco, item_a), {item_a: 1, item_b: 1}, "Pix"
    )

    hoje = date.today()
    linhas = Devolucao.listar_para_relatorio(hoje, hoje)
    assert [linha[0] for linha in linhas] == [segunda]
    assert linhas[0][3:] == ("Maria", 10000, 0, 10000, "Pix", 3000)

    todas = Devolucao.listar_para_relatorio(None, None)
    assert [(linha[0], linha[7], linha[8]) for linha in todas] == [
        (segunda, "Pix", 3000),
        (primeira, "Vale-troca", 4000),
    ]


def test_total_devolvido_por_venda_soma_as_devolucoes(banco: Database) -> None:
    item_a, item_b = _venda(banco, "Pix")
    venda_id = _venda_id(banco, item_a)
    assert Devolucao.total_devolvido_por_venda() == {}

    Devolucao.registrar(venda_id, {item_a: 1}, "Pix")
    Devolucao.registrar(venda_id, {item_b: 1}, "Dinheiro")
    outro, _ = _venda(banco, "Dinheiro")
    Devolucao.registrar(_venda_id(banco, outro), {outro: 1}, "Vale-troca")

    assert Devolucao.total_devolvido_por_venda() == {
        venda_id: 10000,
        _venda_id(banco, outro): 4000,
    }


def _venda_id(banco: Database, item_venda_id: int) -> int:
    return (
        banco.get_connection()
        .execute("SELECT venda_id FROM itens_venda WHERE id = ?", (item_venda_id,))
        .fetchone()[0]
    )


def test_tela_gera_o_relatorio_com_os_filtros(
    banco: Database, app: QApplication, monkeypatch
) -> None:
    from mainerp.ui.views import devolucao_view

    item, _ = _venda(banco, "Pix")
    devolucao_id = Devolucao.registrar(_venda_id(banco, item), {item: 1}, "Pix")
    chamadas: list[tuple] = []
    abertos: list[tuple] = []
    monkeypatch.setattr(
        devolucao_view.PrintRelatDevolucao,
        "gerar_relatorio",
        lambda *args: chamadas.append(args) or "relatorio.pdf",
    )
    monkeypatch.setattr(
        devolucao_view, "mostrar_pdf", lambda _pai, *args: abertos.append(args)
    )
    view = devolucao_view.DevolucaoView()
    assert view.btn_relatorio.text() == "Relatório"

    view.busca_cliente.setText("mar")
    view.btn_relatorio.click()
    inicio, fim = view.data_inicio.text(), view.data_fim.text()
    assert chamadas[-1] == (inicio, fim, "mar", None, "relatorios")
    assert abertos == [("relatorio.pdf", "Relatório de devoluções")]

    view._buscar_por_numero(str(devolucao_id))
    view.btn_relatorio.click()
    assert chamadas[-1] == ("", "", "", devolucao_id, "relatorios")

    view.btn_limpar.click()
    view.data_inicio.setText("31/02/2026")
    avisos: list[str] = []
    monkeypatch.setattr(
        devolucao_view.QMessageBox,
        "warning",
        lambda _pai, _titulo, texto: avisos.append(texto),
    )
    view.btn_relatorio.click()
    assert avisos == ["Corrija o período antes de gerar o relatório."]
    assert len(chamadas) == 2
    view.deleteLater()
