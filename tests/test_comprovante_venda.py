from datetime import date, datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.data.database import Database
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.duplicata import Duplicata
from mainerp.data.models.vale_troca import ValeTroca
from mainerp.data.models.venda import Venda
from mainerp.domain.utils.venda_utils import VendaUtils
from mainerp.reports.print_venda import (
    DadosComprovanteVenda,
    DevolucaoDaVenda,
    ItemComprovanteVenda,
    ParcelaCriada,
    PrintVenda,
    buscar_dados_comprovante_venda,
    desenhar_comprovante_venda,
)

HOJE = date.today()


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    banco = Database(str(tmp_path / "comprovante.db"))
    for alvo in (
        "mainerp.data.database_utils.obter_database",
        "mainerp.data.models.base_model.obter_database",
        "mainerp.data.models.venda.obter_database",
        "mainerp.data.models.cliente.obter_database",
        "mainerp.data.models.duplicata.obter_database",
        "mainerp.data.models.devolucao.obter_database",
        "mainerp.data.models.vale_troca.obter_database",
        "mainerp.data.models.empresa.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Maria Souza')")
        cursor.executemany(
            "INSERT INTO produtos (id, nome, cor, tamanho, preco_venda_centavos, "
            "estoque) VALUES (?, ?, ?, ?, ?, 10)",
            [(1, "Camisa", "Azul", "M", 15000), (2, "Calça", None, "42", 9990)],
        )
    yield banco
    banco.close_connection()


@pytest.fixture
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


ITENS = [
    {"id": 1, "preco": 150.00, "quantidade": 2},
    {"id": 2, "preco": 99.90, "quantidade": 3},
]  # subtotal R$ 599,70


def _vale(banco: Database, valor: int) -> None:
    """Saldo de vale-troca para o cliente 7, a partir de uma devolução fictícia."""
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO vendas (cliente_id, status, total_centavos) "
            "VALUES (7, 'concluida', ?)",
            (valor,),
        )
        cursor.execute(
            "INSERT INTO devolucoes (venda_id, cliente_id, data_devolucao) "
            "VALUES (?, 7, ?)",
            (cursor.lastrowid, HOJE),
        )
        devolucao_id = cursor.lastrowid
        assert isinstance(devolucao_id, int)
        ValeTroca.emitir(cursor, 7, devolucao_id, valor)


def _venda_crediario(banco: Database) -> int:
    """Crediário 3x com desconto, vale e entrada; depois, recebimento e devolução."""
    _vale(banco, 5000)
    venda_id = Venda(
        cliente_id=7, total=590.00, forma_pagamento="Crediario", status="parcelada",
        parcelas=3, desconto=9.70, valor_entrada=100.0, valor_financiado=440.0,
        valor_vale=50.0,
    ).salvar()  # fmt: skip
    VendaUtils.salvar_itens_venda(venda_id, ITENS)
    Duplicata.criar_parcelas(venda_id, 7, 440.0, 3, date(2026, 12, 10))
    primeira = next(d for d in Duplicata.buscar_por_venda(venda_id) if d[3] == 1)
    Duplicata.marcar_como_paga(primeira[0], 100.0, HOJE.isoformat(), "Pix")
    calca = next(i for i in Devolucao.itens_devolviveis(venda_id) if i.produto_id == 2)
    Devolucao.registrar(venda_id, {calca.item_venda_id: 1}, "Pix")
    return venda_id


def _textos(caminho: Path) -> str:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    texto = "".join(
        documento.getAllText(p).text() for p in range(documento.pageCount())
    )
    documento.close()
    return texto


def test_divide_parcelas_com_o_resto_na_ultima() -> None:
    assert Duplicata.dividir_em_parcelas(44000, 3) == [14666, 14666, 14668]
    assert Duplicata.dividir_em_parcelas(999, 1) == [999]


def test_crediario_mostra_as_parcelas_como_foram_criadas(banco: Database) -> None:
    """Recebimento parcial e devolução mudam as parcelas guardadas, não o comprovante."""
    venda_id = _venda_crediario(banco)

    dados = buscar_dados_comprovante_venda(venda_id)

    assert dados is not None
    assert dados.parcelas == (
        ParcelaCriada(1, "10/12/2026", 14666),
        ParcelaCriada(2, "09/01/2027", 14666),
        ParcelaCriada(3, "08/02/2027", 14668),
    )
    assert (dados.subtotal_centavos, dados.desconto_centavos, dados.total_centavos) == (
        59970,
        970,
        59000,
    )
    assert (dados.vale_centavos, dados.entrada_centavos) == (5000, 10000)
    assert dados.financiado_centavos == 44000
    assert (dados.pagamento, dados.situacao, dados.cliente) == (
        "Crediário em 3×",
        "Parcelada",
        "Maria Souza",
    )
    assert dados.itens[0] == ItemComprovanteVenda(2, "Calça", "42", "", 3, 9990)
    devolucao = dados.devolucoes[0]
    assert (devolucao.valor_centavos, devolucao.ressarcido_centavos) == (
        devolucao.abatido_centavos,
        0,
    )
    assert devolucao.data == HOJE.strftime("%d/%m/%Y")


def test_vale_aparece_mesmo_com_a_venda_cancelada(banco: Database) -> None:
    _vale(banco, 9990)
    venda_id = Venda(
        cliente_id=7, total=99.90, forma_pagamento="Vale-troca", status="concluida",
        valor_vale=99.90,
    ).salvar()  # fmt: skip
    VendaUtils.salvar_itens_venda(venda_id, ITENS[1:2])
    venda = Venda.buscar_por_id(venda_id)
    assert venda is not None and venda.cancelar()

    dados = buscar_dados_comprovante_venda(venda_id)

    assert dados is not None
    assert (dados.vale_centavos, dados.situacao, dados.parcelas) == (
        9990,
        "Cancelada",
        (),
    )


def test_venda_inexistente_nao_gera(banco: Database, tmp_path: Path) -> None:
    assert buscar_dados_comprovante_venda(999) is None
    assert PrintVenda.gerar_comprovante(999, str(tmp_path)) is None


def test_pdf_tem_o_numero_da_venda_no_nome(
    banco: Database, tmp_path: Path, app: QApplication
) -> None:
    venda_id = _venda_crediario(banco)

    arquivo = PrintVenda.gerar_comprovante(venda_id, str(tmp_path))

    assert arquivo is not None
    assert Path(arquivo).name == f"venda_{venda_id}_Maria_Souza.pdf"
    texto = _textos(Path(arquivo))
    for trecho in (
        "Comprovante de venda",
        "Crediário em 3×",
        "R$ 146,66",
        "R$ 146,68",
        "Pago com vale-troca",
        "Valor financiado",
        "R$ 440,00",
        "DEVOLUÇÕES",
    ):
        assert trecho in texto


def test_desenho_a_vista_com_vale(tmp_path: Path, app: QApplication) -> None:
    dados = DadosComprovanteVenda(
        numero=12, data="03/12/2026", cliente="Maria Souza", pagamento="Pix",
        crediario=False, situacao="Concluída",
        itens=(ItemComprovanteVenda(1, "Camisa", "M", "Azul", 2, 15000),),
        desconto_centavos=0, vale_centavos=3000, entrada_centavos=0,
        financiado_centavos=0, parcelas=(),
        devolucoes=(
            DevolucaoDaVenda(3, "03/12/2026", 15000, 0, 15000, "Vale-troca + Pix"),
        ),
    )  # fmt: skip

    texto = _textos(
        desenhar_comprovante_venda(
            dados, tmp_path / "v.pdf", None, datetime(2026, 12, 3, 9, 30)
        )
    )

    assert "Pago em Pix" in texto and "R$ 270,00" in texto
    assert "Vale-troca + Pix" in texto
    assert "Parcelas do crediário".upper() not in texto
