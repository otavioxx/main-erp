from datetime import date, timedelta

import pytest
from PyQt6.QtWidgets import QApplication

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import Database
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.vale_troca import ValeTroca
from mainerp.data.models.venda import Venda


@pytest.fixture
def app() -> QApplication:
    instancia = QApplication.instance()
    if isinstance(instancia, QApplication):
        return instancia
    return QApplication([])


@pytest.fixture
def banco(tmp_path, monkeypatch):
    banco = Database(str(tmp_path / "vales.db"))
    for alvo in (
        "mainerp.data.database_utils.obter_database",
        "mainerp.data.models.base_model.obter_database",
        "mainerp.data.models.venda.obter_database",
        "mainerp.data.models.devolucao.obter_database",
        "mainerp.data.models.vale_troca.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: banco)
    with banco.transacao() as cursor:
        cursor.executemany(
            "INSERT INTO clientes (id, nome) VALUES (?, ?)",
            [(7, "Maria"), (8, "João")],
        )
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_venda_centavos, estoque) "
            "VALUES (1, 'Camisa', 10000, 5)"
        )
    yield banco
    banco.close_connection()


def _vale(banco: Database, cliente_id: int, valor: int, dias_atras: int = 0) -> int:
    """Emite um vale para o cliente a partir de uma devolução fictícia."""
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO vendas (cliente_id, forma_pagamento, status, total_centavos) "
            "VALUES (?, 'Dinheiro', 'concluida', ?)",
            (cliente_id, valor),
        )
        cursor.execute(
            "INSERT INTO devolucoes (venda_id, cliente_id, data_devolucao) "
            "VALUES (?, ?, ?)",
            (cursor.lastrowid, cliente_id, date.today()),
        )
        devolucao_id = cursor.lastrowid
        assert isinstance(devolucao_id, int)
        vale_id = ValeTroca.emitir(cursor, cliente_id, devolucao_id, valor)
        cursor.execute(
            "UPDATE vales_troca SET data_emissao = ? WHERE id = ?",
            (date.today() - timedelta(days=dias_atras), vale_id),
        )
    return vale_id


def _venda_vazia(banco: Database) -> int:
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO vendas (cliente_id, forma_pagamento, status, total_centavos) "
            "VALUES (7, 'Pix', 'concluida', 10000)"
        )
        venda_id = cursor.lastrowid
    assert isinstance(venda_id, int)
    return venda_id


def _usos(banco: Database) -> list[tuple]:
    return (
        banco.get_connection()
        .execute(
            "SELECT vale_id, venda_id, valor_centavos FROM movimentos_vale "
            "WHERE tipo = 'uso' ORDER BY id"
        )
        .fetchall()
    )


def _contar_vendas(banco: Database) -> int:
    return banco.get_connection().execute("SELECT COUNT(*) FROM vendas").fetchone()[0]


def test_uso_consome_o_vale_mais_antigo_primeiro(banco):
    novo = _vale(banco, 7, 5000, dias_atras=1)
    antigo = _vale(banco, 7, 3000, dias_atras=10)
    _vale(banco, 8, 9000)
    venda_id = _venda_vazia(banco)

    with banco.transacao() as cursor:
        ValeTroca.usar(cursor, 7, venda_id, 4000)

    assert _usos(banco) == [(antigo, venda_id, -3000), (novo, venda_id, -1000)]
    assert ValeTroca.saldo_cliente(7) == 4000
    assert ValeTroca.saldo_cliente(8) == 9000
    assert Devolucao.saldo_vale(antigo) == 0


def test_uso_acima_do_saldo_e_recusado(banco):
    _vale(banco, 7, 3000)
    venda_id = _venda_vazia(banco)

    with pytest.raises(ErroERP, match="insuficiente"), banco.transacao() as cursor:
        ValeTroca.usar(cursor, 7, venda_id, 3001)

    assert _usos(banco) == []
    assert ValeTroca.saldo_cliente(7) == 3000


@pytest.mark.parametrize("valor", [0, -1])
def test_uso_recusa_valor_nao_positivo(banco, valor):
    with pytest.raises(ErroERP, match="maior que zero"), banco.transacao() as cursor:
        ValeTroca.usar(cursor, 7, 99, valor)


def test_venda_com_vale_grava_o_uso_na_mesma_transacao(banco):
    vale_id = _vale(banco, 7, 3000)
    antes = _contar_vendas(banco)

    venda = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento="Pix",
        status="concluida",
        valor_vale=30.0,
    )
    venda_id = venda.salvar()

    assert _contar_vendas(banco) == antes + 1
    assert _usos(banco) == [(vale_id, venda_id, -3000)]
    with banco.transacao() as cursor:
        assert ValeTroca.valor_usado_na_venda(cursor, venda_id) == 3000
    assert ValeTroca.saldo_cliente(7) == 0


def test_venda_com_vale_sem_saldo_nao_e_gravada(banco):
    _vale(banco, 7, 1000)
    antes = _contar_vendas(banco)

    venda = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento="Pix",
        status="concluida",
        valor_vale=30.0,
    )
    with pytest.raises(ErroERP, match="insuficiente"):
        venda.salvar()

    assert _contar_vendas(banco) == antes
    assert _usos(banco) == []


def test_venda_paga_so_com_vale_usa_a_forma_vale_troca(banco):
    _vale(banco, 7, 10000)

    venda = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento="Vale-troca",
        status="concluida",
        valor_vale=100.0,
    )
    venda_id = venda.salvar()

    assert banco.get_connection().execute(
        "SELECT forma_pagamento, total_centavos FROM vendas WHERE id = ?",
        (venda_id,),
    ).fetchone() == ("Vale-troca", 10000)
    assert ValeTroca.saldo_cliente(7) == 0


@pytest.mark.parametrize(
    ("forma", "vale", "mensagem"),
    [
        ("Vale-troca", 50.0, "no total"),
        ("Pix", 150.0, "até o total"),
        ("Pix", -1.0, "positivo"),
    ],
)
def test_venda_recusa_valor_de_vale_invalido(banco, forma, vale, mensagem):
    _vale(banco, 7, 50000)
    antes = _contar_vendas(banco)

    venda = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento=forma,
        status="concluida",
        valor_vale=vale,
    )
    with pytest.raises(ErroERP, match=mensagem):
        venda.salvar()

    assert _contar_vendas(banco) == antes


def _movimentos(banco: Database, venda_id: int) -> list[tuple]:
    return (
        banco.get_connection()
        .execute(
            "SELECT vale_id, tipo, valor_centavos FROM movimentos_vale "
            "WHERE venda_id = ? ORDER BY id",
            (venda_id,),
        )
        .fetchall()
    )


def test_cancelar_venda_paga_com_vale_devolve_a_cada_vale(banco):
    antigo = _vale(banco, 7, 3000, dias_atras=5)
    novo = _vale(banco, 7, 5000)
    venda = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento="Pix",
        status="concluida",
        valor_vale=50.0,
    )
    venda_id = venda.salvar()
    assert ValeTroca.saldo_cliente(7) == 3000

    assert venda.cancelar()

    assert _movimentos(banco, venda_id) == [
        (antigo, "uso", -3000),
        (novo, "uso", -2000),
        (antigo, "estorno", 3000),
        (novo, "estorno", 2000),
    ]
    assert ValeTroca.saldo_cliente(7) == 8000
    with banco.transacao() as cursor:
        assert ValeTroca.valor_usado_na_venda(cursor, venda_id) == 0
        assert ValeTroca.estornar_venda(cursor, venda_id) == 0
    assert banco.get_connection().execute(
        "SELECT status FROM vendas WHERE id = ?", (venda_id,)
    ).fetchone() == ("cancelada",)


def test_cancelar_venda_sem_vale_nao_cria_movimentos(banco):
    venda = Venda(cliente_id=7, total=100.0, forma_pagamento="Pix", status="concluida")
    venda_id = venda.salvar()

    assert venda.cancelar()

    assert _movimentos(banco, venda_id) == []


def test_venda_paga_com_vale_nao_pode_ser_excluida_nem_alterada(banco):
    _vale(banco, 7, 3000)
    venda = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento="Pix",
        status="concluida",
        valor_vale=30.0,
    )
    venda_id = venda.salvar()
    salva = Venda.buscar_por_id(venda_id)
    assert salva is not None

    pode, motivo = salva.pode_ser_excluida()
    assert not pode
    assert "vale-troca não pode ser excluída" in motivo
    assert "registre a devolução" in motivo
    with pytest.raises(ErroERP, match="vale-troca não pode ser excluída"):
        salva.excluir()
    salva.observacao = "alterada"
    with pytest.raises(ErroERP, match="vale-troca não pode ser alterada"):
        salva.salvar()

    assert banco.get_connection().execute(
        "SELECT status, observacao FROM vendas WHERE id = ?", (venda_id,)
    ).fetchone() == ("concluida", "")
    assert ValeTroca.saldo_cliente(7) == 0


def test_devolucao_no_crediario_conta_o_vale_como_valor_pago(banco):
    _vale(banco, 7, 3000)
    venda = Venda(
        cliente_id=7,
        total=100.0,
        forma_pagamento="Crediario",
        status="parcelada",
        parcelas=1,
        valor_financiado=70.0,
        valor_vale=30.0,
    )
    venda_id = venda.salvar()
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO itens_venda (id, venda_id, produto_id, quantidade, "
            "preco_unitario_centavos) VALUES (1, ?, 1, 1, 10000)",
            (venda_id,),
        )
        cursor.execute(
            "INSERT INTO duplicatas (venda_id, cliente_id, numero_parcela, status, "
            "valor_parcela_centavos, data_vencimento) "
            "VALUES (?, 7, 1, 'aberto', 7000, ?)",
            (venda_id, date.today() + timedelta(days=30)),
        )

    simulacao = Devolucao.simular(venda_id, {1: 1})

    assert simulacao.valor_abatido_centavos == 7000
    assert simulacao.valor_ressarcir_centavos == 3000


def _dialogo(monkeypatch, saldo: int, total: float = 100.0):
    from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog

    monkeypatch.setattr(
        "mainerp.data.models.vale_troca.ValeTroca.saldo_cliente",
        staticmethod(lambda _cliente_id: saldo),
    )
    return PagamentoDialog(total, 7)


@pytest.mark.usefixtures("app")
def test_pagamento_sem_vale_esconde_a_opcao(monkeypatch):
    dialogo = _dialogo(monkeypatch, 0)

    assert dialogo.vale_group.isHidden()
    dados = dialogo.get_dados()
    assert dados["valor_vale"] == 0
    assert dados["forma_pagamento"] == "Dinheiro"
    dialogo.deleteLater()


@pytest.mark.usefixtures("app")
def test_pagamento_com_vale_parcial_e_restante_na_forma_escolhida(monkeypatch):
    dialogo = _dialogo(monkeypatch, 3000)

    assert not dialogo.vale_group.isHidden()
    assert dialogo.vale_input.value() == 30
    assert dialogo.label_restante.text() == "Restante a pagar: R$ 70,00"
    dialogo.rb_pix.setChecked(True)
    dados = dialogo.get_dados()
    assert (dados["forma_pagamento"], dados["valor_vale"]) == ("Pix", 30)

    dialogo.vale_input.setValue(10)
    assert dialogo.label_restante.text() == "Restante a pagar: R$ 90,00"
    assert dialogo.get_dados()["valor_vale"] == 10
    dialogo.deleteLater()


@pytest.mark.usefixtures("app")
def test_pagamento_com_vale_no_crediario_reduz_o_financiado(monkeypatch):
    dialogo = _dialogo(monkeypatch, 3000)
    dialogo.rb_crediario.setChecked(True)
    dialogo.entrada_input.setValue(10)
    dialogo.parcelas_spinner.setValue(2)

    dados = dialogo.get_dados()

    assert dados["forma_pagamento"] == "Crediario"
    assert dados["valor_vale"] == 30
    assert dados["valor_entrada"] == 10
    assert dados["valor_financiado"] == 60
    assert dialogo.label_financiado.text() == "Valor financiado: R$ 60,00"
    assert dialogo.entrada_input.maximum() == 70
    dialogo.deleteLater()


@pytest.mark.usefixtures("app")
def test_pagamento_coberto_pelo_vale_usa_forma_vale_troca(monkeypatch):
    dialogo = _dialogo(monkeypatch, 50000)
    dialogo.rb_crediario.setChecked(True)

    assert dialogo.vale_input.value() == 100
    assert not dialogo.pagamento_group.isEnabled()
    assert dialogo.parcelas_group.isHidden()
    dados = dialogo.get_dados()
    assert dados["forma_pagamento"] == "Vale-troca"
    assert dados["valor_vale"] == 100
    assert dados["parcelas"] == 1
    assert dados["valor_entrada"] == 0
    dialogo.deleteLater()
