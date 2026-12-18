"""Registro da venda numa única transação: se uma etapa falha, nada fica gravado."""

from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox, QWidget

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import Database
from mainerp.data.models.cliente import Cliente
from mainerp.data.models.condicional import Condicional
from mainerp.data.models.duplicata import Duplicata
from mainerp.data.models.produto import Produto
from mainerp.data.models.vale_troca import ValeTroca
from mainerp.data.models.venda import FormaPagamento, Venda
from mainerp.domain.utils.venda_utils import VendaUtils
from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog
from mainerp.ui.views.condicional_view_actions import _CondicionalViewActions

MODULOS = (
    "mainerp.data.database_utils",
    "mainerp.data.models.base_model",
    "mainerp.data.models.cliente",
    "mainerp.data.models.condicional",
    "mainerp.data.models.duplicata",
    "mainerp.data.models.vale_troca",
    "mainerp.data.models.venda",
)
ITENS = [
    {"id": 1, "nome": "CAMISA", "quantidade": 2, "preco": 10.0, "subtotal": 20.0},
    {"id": 2, "nome": "SHORT", "quantidade": 1, "preco": 30.0, "subtotal": 30.0},
]
VENCIMENTO = date(2027, 1, 10)


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "venda_atomica.db"))
    for modulo in MODULOS:
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: database)
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: False)
    )
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: None))
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'MARIA')")
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_custo_centavos, "
            "preco_venda_centavos, estoque) VALUES (1, 'CAMISA', 500, 1000, 5)"
        )
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_custo_centavos, "
            "preco_venda_centavos, estoque) VALUES (2, 'SHORT', 1500, 3000, 1)"
        )
        # Condicional ativa com os mesmos itens (origem da conversão).
        cursor.execute(
            "INSERT INTO condicionais (id, cliente_id, data_condicional, status) "
            "VALUES (7, 1, '2026-12-01', 'ativa')"
        )
        cursor.execute(
            "INSERT INTO itens_condicional (condicional_id, produto_id, "
            "quantidade, preco_unitario_centavos) VALUES (7, 1, 2, 1000)"
        )
        # Vale-troca de R$ 30,00 do cliente, emitido numa devolução anterior.
        cursor.execute(
            "INSERT INTO vendas (id, cliente_id, data_venda) "
            "VALUES (100, 1, '2026-11-01')"
        )
        cursor.execute(
            "INSERT INTO devolucoes (id, venda_id, cliente_id, data_devolucao) "
            "VALUES (1, 100, 1, '2026-11-02')"
        )
        cursor.execute(
            "INSERT INTO vales_troca (id, cliente_id, devolucao_id, data_emissao) "
            "VALUES (1, 1, 1, '2026-11-02')"
        )
        cursor.execute(
            "INSERT INTO movimentos_vale (vale_id, tipo, valor_centavos) "
            "VALUES (1, 'emissao', 3000)"
        )
    yield database
    database.close_connection()


def _estado(banco: Database) -> dict[str, Any]:
    """Tudo o que a venda grava, para comparar antes e depois."""
    conexao = banco.get_connection()

    def consultar(sql: str) -> list[tuple[Any, ...]]:
        return conexao.execute(sql).fetchall()

    return {
        "vendas": consultar("SELECT * FROM vendas ORDER BY id"),
        "itens": consultar("SELECT * FROM itens_venda ORDER BY id"),
        "estoque": consultar("SELECT id, estoque FROM produtos ORDER BY id"),
        "parcelas": consultar(
            "SELECT numero_parcela, valor_parcela_centavos FROM duplicatas ORDER BY id"
        ),
        "vale": consultar("SELECT * FROM movimentos_vale ORDER BY id"),
        "condicional": consultar("SELECT status FROM condicionais WHERE id = 7"),
    }


def _venda_crediario_com_vale() -> Venda:
    return Venda(
        cliente_id=1,
        total=50,
        forma_pagamento=FormaPagamento.CREDIARIO,
        status="parcelada",
        parcelas=2,
        valor_vale=10,
        valor_financiado=40,
    )


def test_registra_todas_as_etapas_juntas(banco: Database) -> None:
    venda = _venda_crediario_com_vale()

    venda_id = venda.registrar(
        ITENS, data_primeiro_vencimento=VENCIMENTO, condicional_origem_id=7
    )

    estado = _estado(banco)
    assert venda.id == venda_id
    assert [linha[0] for linha in estado["vendas"]] == [100, venda_id]
    assert [(i[2], i[3]) for i in estado["itens"]] == [(1, 2), (2, 1)]
    assert estado["estoque"] == [(1, 3), (2, 0)]
    assert estado["parcelas"] == [(1, 2000), (2, 2000)]
    assert ValeTroca.saldo_cliente(1) == 2000
    assert estado["condicional"] == [("convertida",)]


def _falhar(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError("falha simulada")


def _estoque_insuficiente(banco: Database, _monkeypatch: pytest.MonkeyPatch) -> str:
    with banco.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 0 WHERE id = 2")
    return "estoque não pode ficar negativo"


def _condicional_encerrada(banco: Database, _monkeypatch: pytest.MonkeyPatch) -> str:
    with banco.transacao() as cursor:
        cursor.execute("UPDATE condicionais SET status = 'devolvida' WHERE id = 7")
    return "Apenas condicionais ativas"


def _itens_falham(_banco: Database, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(VendaUtils, "salvar_itens_venda", _falhar)
    return "falha simulada"


def _parcelas_falham(_banco: Database, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(Duplicata, "criar_parcelas", staticmethod(_falhar))
    return "falha simulada"


FALHAS: dict[str, Callable[[Database, pytest.MonkeyPatch], str]] = {
    "itens": _itens_falham,
    "estoque": _estoque_insuficiente,
    "parcelas": _parcelas_falham,
    "condicional": _condicional_encerrada,
}


@pytest.mark.parametrize("etapa", list(FALHAS))
def test_falha_em_qualquer_etapa_nao_grava_nada(
    banco: Database, monkeypatch: pytest.MonkeyPatch, etapa: str
) -> None:
    mensagem = FALHAS[etapa](banco, monkeypatch)
    antes = _estado(banco)
    venda = _venda_crediario_com_vale()

    with pytest.raises(Exception, match=mensagem):
        venda.registrar(
            ITENS, data_primeiro_vencimento=VENCIMENTO, condicional_origem_id=7
        )

    assert _estado(banco) == antes
    assert ValeTroca.saldo_cliente(1) == 3000
    assert venda.id is None
    # A conexão segue utilizável depois da reversão.
    assert not banco.get_connection().in_transaction
    with banco.transacao() as cursor:
        cursor.execute("UPDATE clientes SET nome = 'MARIA' WHERE id = 1")


def test_crediario_exige_vencimento_e_venda_nao_e_registrada_duas_vezes(
    banco: Database,
) -> None:
    antes = _estado(banco)
    venda = _venda_crediario_com_vale()
    with pytest.raises(ValueError, match="primeiro vencimento"):
        venda.registrar(ITENS)
    assert _estado(banco) == antes

    venda.registrar(ITENS, data_primeiro_vencimento=VENCIMENTO)
    with pytest.raises(ValueError, match="já foi registrada"):
        venda.registrar(ITENS, data_primeiro_vencimento=VENCIMENTO)


def test_produto_inexistente_nao_grava_nada(banco: Database) -> None:
    antes = _estado(banco)
    venda = Venda(cliente_id=1, total=10, forma_pagamento=FormaPagamento.PIX)
    itens = [{"id": 99, "quantidade": 1, "preco": 10.0, "subtotal": 10.0}]

    with pytest.raises((ValueError, ErroERP)):
        venda.registrar(itens)

    assert _estado(banco) == antes


# ---------- Tela de venda ----------


def _dialogo_de_venda(monkeypatch: pytest.MonkeyPatch) -> ProdutoVendaDialog:
    def pagar_com_pix(dialogo: PagamentoDialog) -> QDialog.DialogCode:
        dialogo.rb_pix.setChecked(True)
        dialogo._validar_e_aceitar()
        return QDialog.DialogCode(dialogo.result())

    monkeypatch.setattr(PagamentoDialog, "exec", pagar_com_pix)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    venda = ProdutoVendaDialog()
    venda.cliente_selecionado = Cliente(id=1, nome="MARIA")
    venda.produtos_selecionados = [dict(ITENS[0])]
    venda.condicional_origem_id = 7
    return venda


def test_tela_converte_a_condicional_junto_com_a_venda(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    erros: list[str] = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: erros.append(a[2]))
    venda = _dialogo_de_venda(monkeypatch)

    assert venda._finalizar_venda()

    assert not erros
    estado = _estado(banco)
    assert estado["condicional"] == [("convertida",)]
    assert estado["estoque"][0] == (1, 3)
    venda.deleteLater()
    app.processEvents()


def test_tela_mostra_o_erro_e_nao_grava_nada(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    erros: list[str] = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: erros.append(a[2]))
    monkeypatch.setattr(VendaUtils, "salvar_itens_venda", _falhar)
    antes = _estado(banco)
    venda = _dialogo_de_venda(monkeypatch)

    assert not venda._finalizar_venda()

    assert erros and "falha simulada" in erros[-1]
    assert _estado(banco) == antes
    assert venda.result() != QDialog.DialogCode.Accepted
    venda.deleteLater()
    app.processEvents()


# ---------- Conversão pela tela de condicionais ----------


class _TelaCondicionais(_CondicionalViewActions, QWidget):
    """Só o necessário da tela para converter a condicional 7."""

    def _get_condicional_selecionada(self) -> Condicional | None:
        return Condicional.buscar_por_id(7)

    def _get_nome_cliente(self, _cliente_id: int) -> str:
        return "MARIA"

    def _carregar_condicionais(self) -> None:
        pass

    def _mostrar_sucesso(self, _mensagem: str) -> None:
        pass

    def _mostrar_erro(self, titulo: str, mensagem: str) -> None:
        raise AssertionError(f"{titulo}: {mensagem}")


def _converter(
    monkeypatch: pytest.MonkeyPatch, *, finalizar: bool
) -> tuple[list[int], str, list[str]]:
    """Converte a condicional 7: produtos e total ao abrir a venda, e avisos."""
    abertas: list[tuple[list[int], str]] = []
    avisos: list[str] = []

    def abrir(dialogo: ProdutoVendaDialog) -> int:
        produtos = [item["id"] for item in dialogo.produtos_selecionados]
        abertas.append((produtos, dialogo.label_total_final.text()))
        return int(finalizar and dialogo._finalizar_venda())

    def pagar_com_pix(dialogo: PagamentoDialog) -> int:
        dialogo.rb_pix.setChecked(True)
        dialogo._validar_e_aceitar()
        return dialogo.result()

    monkeypatch.setattr(ProdutoVendaDialog, "exec", abrir)
    monkeypatch.setattr(PagamentoDialog, "exec", pagar_com_pix)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: avisos.append(a[2]))
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Yes
    )
    tela = _TelaCondicionais()
    tela._converter_em_venda()
    assert len(abertas) == 1
    return *abertas[0], avisos


@pytest.mark.parametrize("preco_cadastro", [1500, 0])
def test_conversao_mantem_preco_e_desconto_da_condicional(
    banco: Database,
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    preco_cadastro: int,
) -> None:
    with banco.transacao() as cursor:
        cursor.execute(
            "UPDATE produtos SET preco_venda_centavos = ? WHERE id = 1",
            (preco_cadastro,),
        )
        cursor.execute("UPDATE condicionais SET desconto_centavos = 300 WHERE id = 7")

    _produtos, total, avisos = _converter(monkeypatch, finalizar=True)

    assert not avisos
    assert total == "R$ 17,00"
    conexao = banco.get_connection()
    assert conexao.execute(
        "SELECT total_centavos, desconto_centavos FROM vendas WHERE id <> 100"
    ).fetchall() == [(1700, 300)]
    assert conexao.execute(
        "SELECT quantidade, preco_unitario_centavos FROM itens_venda"
    ).fetchall() == [(2, 1000)]
    assert _estado(banco)["condicional"] == [("convertida",)]
    # O preço do cadastro não muda.
    assert conexao.execute(
        "SELECT preco_venda_centavos FROM produtos WHERE id = 1"
    ).fetchone() == (preco_cadastro,)


def test_conversao_avisa_os_itens_que_nao_entraram(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO itens_condicional (condicional_id, produto_id, "
            "quantidade, preco_unitario_centavos) VALUES (7, 2, 1, 0)"
        )

    produtos, _total, avisos = _converter(monkeypatch, finalizar=False)

    assert produtos == [1]
    assert len(avisos) == 1
    assert "SHORT" in avisos[0]
    assert "CAMISA" not in avisos[0]
    assert _estado(banco)["condicional"] == [("ativa",)]
