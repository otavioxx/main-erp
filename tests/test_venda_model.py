import sqlite3
from types import SimpleNamespace
from typing import cast

import pytest
from PyQt6.QtWidgets import QMessageBox

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import Database
from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models.venda import Venda, VendaStatus
from mainerp.ui.views.venda_view import VendaView


@pytest.fixture
def banco_vendas(tmp_path, monkeypatch):
    banco = Database(str(tmp_path / "venda_valor_minimo.db"))
    monkeypatch.setattr("mainerp.data.database_utils.obter_database", lambda: banco)
    monkeypatch.setattr("mainerp.data.models.base_model.obter_database", lambda: banco)
    monkeypatch.setattr("mainerp.data.models.venda.obter_database", lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (1, 'Produto', 500, 1000, 3)
            """
        )
    yield banco
    banco.close_connection()


@pytest.mark.parametrize(
    ("status", "parcelas_pagas", "esperado"),
    [
        (VendaStatus.CONCLUIDA, False, (True, "")),
        (
            VendaStatus.CONCLUIDA,
            True,
            (False, "Venda possui parcelas pagas e não pode ser excluída"),
        ),
        (
            VendaStatus.CANCELADA,
            False,
            (False, "Venda já está cancelada"),
        ),
    ],
)
def test_pode_ser_excluida_respeita_pagamentos_e_status(
    banco_vendas, status, parcelas_pagas, esperado
):
    venda = _criar_venda_com_item(banco_vendas)
    with banco_vendas.transacao() as cursor:
        cursor.execute("UPDATE vendas SET status = ? WHERE id = ?", (status, venda.id))
    if parcelas_pagas:
        _registrar_parcela_paga(banco_vendas, venda.id)

    assert venda.pode_ser_excluida() == esperado


def test_salvar_venda_persiste_valores_em_reais_e_centavos(monkeypatch):
    chamadas = []

    def executar_query(query, params=None):
        chamadas.append((query, params))
        return 12

    monkeypatch.setattr(
        "mainerp.data.models.venda.DatabaseUtils.executar_query", executar_query
    )
    venda = Venda(
        cliente_id=3,
        total=12.34,
        desconto=1.05,
        valor_entrada=2.00,
        valor_financiado=10.34,
    )

    assert venda.salvar() == 12

    query, params = chamadas[0]
    assert "total_centavos" in query
    assert "desconto_centavos" in query
    assert "valor_entrada_centavos" in query
    assert "valor_financiado_centavos" in query
    assert params[-4:] == (1234, 105, 200, 1034)


def test_buscar_por_id_le_os_valores_das_colunas_em_centavos(monkeypatch):
    dados = (12, 3, "2026-11-07", 1234, "Dinheiro", "concluida", 1, 105, "", 200, 1034)
    queries = []

    def executar_query(query, params=None):
        queries.append(query)
        return [dados]

    monkeypatch.setattr(
        "mainerp.data.models.venda.DatabaseUtils.executar_query", executar_query
    )

    venda = Venda.buscar_por_id(12)

    assert venda is not None
    assert venda.total == 12.34
    assert venda.desconto == 1.05
    assert venda.valor_entrada == 2.0
    assert venda.valor_financiado == 10.34
    assert "total_centavos" in queries[0]


def test_venda_salva_e_recarrega_centavos_no_banco(tmp_path, monkeypatch):
    banco = Database(str(tmp_path / "venda_centavos.db"))
    monkeypatch.setattr("mainerp.data.database_utils.obter_database", lambda: banco)
    monkeypatch.setattr("mainerp.data.models.venda.obter_database", lambda: banco)

    try:
        venda = Venda(
            total=12.34,
            desconto=1.05,
            valor_entrada=2.00,
            valor_financiado=10.34,
        )
        venda_id = venda.salvar()

        assert banco.get_connection().execute(
            """
            SELECT total_centavos, desconto_centavos,
                   valor_entrada_centavos, valor_financiado_centavos
            FROM vendas WHERE id = ?
            """,
            (venda_id,),
        ).fetchone() == (1234, 105, 200, 1034)

        venda_recarregada = Venda.buscar_por_id(venda_id)

        assert venda_recarregada is not None
        assert venda_recarregada.total == 12.34
        assert venda_recarregada.desconto == 1.05
        assert venda_recarregada.valor_entrada == 2.0
        assert venda_recarregada.valor_financiado == 10.34

        venda_recarregada.total = 20.00
        venda_recarregada.salvar()
        assert banco.get_connection().execute(
            "SELECT total_centavos FROM vendas WHERE id = ?", (venda_id,)
        ).fetchone() == (2000,)
    finally:
        banco.close_connection()


@pytest.mark.parametrize("total", [0, -0.01, 0.004])
def test_nova_venda_recusa_total_inferior_a_um_centavo(banco_vendas, total):
    with pytest.raises(ErroERP, match="0,01"):
        Venda(cliente_id=1, total=total).salvar()

    assert banco_vendas.get_connection().execute(
        "SELECT COUNT(*) FROM vendas"
    ).fetchone() == (0,)


def test_venda_aceita_um_centavo_apos_arredondamento(banco_vendas):
    venda = Venda(cliente_id=1, total=0.005)

    venda.salvar()

    assert banco_vendas.get_connection().execute(
        "SELECT total_centavos FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == (1,)


@pytest.mark.parametrize("desconto", [10, 10.01])
def test_venda_completa_recusa_desconto_que_zera_total_sem_alterar_estoque(
    banco_vendas, desconto
):
    produtos = [
        {"id": 1, "nome": "Produto", "preco": 10, "quantidade": 1, "subtotal": 10}
    ]

    with pytest.raises(ErroERP, match="0,01"):
        Venda.criar_venda_completa(1, produtos, "Pix", desconto=desconto)

    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


def test_venda_completa_recusa_item_sem_subtotal(banco_vendas):
    produtos = [{"id": 1, "preco": 10, "quantidade": 1}]

    with pytest.raises(ErroERP, match="Subtotal"):
        Venda.criar_venda_completa(1, produtos, "Pix")

    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


def test_venda_completa_recusa_estoque_reservado_em_condicional(banco_vendas):
    with banco_vendas.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO condicionais
            (id, cliente_id, data_condicional, status)
            VALUES (7, 1, '2026-11-22', 'ativa')
            """
        )
        cursor.execute(
            """
            INSERT INTO itens_condicional
            (condicional_id, produto_id, quantidade, preco_unitario_centavos)
            VALUES (7, 1, 3, 1000)
            """
        )
    produtos = [
        {"id": 1, "nome": "Produto", "preco": 10, "quantidade": 1, "subtotal": 10}
    ]

    with pytest.raises(ErroERP, match="Estoque insuficiente"):
        Venda.criar_venda_completa(1, produtos, "Pix")

    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )

    with banco_vendas.transacao() as cursor:
        cursor.execute(
            "UPDATE itens_condicional SET quantidade = 1 WHERE condicional_id = 7"
        )
    produtos[0]["quantidade"] = 2
    produtos[0]["subtotal"] = 20
    venda = Venda.criar_venda_completa(1, produtos, "Pix", desconto=1)

    assert conexao.execute(
        "SELECT total_centavos, desconto_centavos FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == (1900, 100)
    assert conexao.execute(
        "SELECT quantidade, preco_unitario_centavos FROM itens_venda WHERE venda_id = ?",
        (venda.id,),
    ).fetchone() == (2, 1000)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        1,
    )


def test_atualizacao_nao_pode_zerar_venda_existente(banco_vendas):
    venda = Venda(cliente_id=1, total=10)
    venda.salvar()
    venda.total = 0

    with pytest.raises(ErroERP, match="0,01"):
        venda.salvar()

    assert banco_vendas.get_connection().execute(
        "SELECT total_centavos FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == (1000,)


def test_cancelar_com_total_zerado_em_memoria_nao_altera_estoque(banco_vendas):
    venda = Venda(cliente_id=1, total=10)
    venda.salvar()
    with banco_vendas.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO itens_venda
            (venda_id, produto_id, quantidade, preco_unitario_centavos)
            VALUES (?, 1, 1, 1000)
            """,
            (venda.id,),
        )
    venda.total = 0

    with pytest.raises(ErroERP, match="0,01"):
        venda.cancelar()

    assert banco_vendas.get_connection().execute(
        "SELECT estoque FROM produtos WHERE id = 1"
    ).fetchone() == (3,)


def test_venda_antiga_de_valor_zero_pode_ser_cancelada(banco_vendas):
    with banco_vendas.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO vendas
            (id, cliente_id, total_centavos, forma_pagamento, status)
            VALUES (1, 1, 0, 'Dinheiro', 'concluida')
            """
        )
        cursor.execute(
            """
            INSERT INTO itens_venda
            (venda_id, produto_id, quantidade, preco_unitario_centavos)
            VALUES (1, 1, 1, 1000)
            """
        )

    venda = Venda.buscar_por_id(1)
    assert venda is not None
    venda.cancelar()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT total_centavos, status FROM vendas WHERE id = 1"
    ).fetchone() == (0, "cancelada")
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


def _criar_venda_com_item(banco, entrada=0):
    venda = Venda(
        cliente_id=1,
        total=10,
        status=VendaStatus.PARCELADA if entrada else VendaStatus.CONCLUIDA,
        forma_pagamento="Crediario" if entrada else "Pix",
        valor_entrada=entrada,
        valor_financiado=10 - entrada,
    )
    venda.salvar()
    with banco.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO itens_venda
            (venda_id, produto_id, quantidade, preco_unitario_centavos)
            VALUES (?, 1, 1, 1000)
            """,
            (venda.id,),
        )
    return venda


def _registrar_parcela_paga(banco, venda_id):
    with banco.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO duplicatas_pagas
            (venda_id, cliente_id, numero_parcela, valor_original_centavos,
             valor_recebido_centavos, data_vencimento, data_pagamento, forma_pagamento)
            VALUES (?, 1, 1, 1000, 500, '2026-11-23', '2026-11-23', 'Pix')
            """,
            (venda_id,),
        )


def _registrar_parcela_aberta(banco, venda_id):
    with banco.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO duplicatas
            (venda_id, cliente_id, numero_parcela, valor_parcela_centavos,
             data_vencimento, status)
            VALUES (?, 1, 1, 800, '2026-12-23', 'aberto')
            """,
            (venda_id,),
        )


def test_cancelar_novamente_ou_excluir_cancelada_nao_duplica_estoque(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    assert venda.id is not None
    venda_desatualizada = Venda.buscar_por_id(venda.id)
    assert venda_desatualizada is not None

    assert venda.cancelar()
    with pytest.raises(ErroERP, match="cancelada"):
        venda_desatualizada.cancelar()
    with pytest.raises(ErroERP, match="cancelada"):
        venda_desatualizada.excluir()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("cancelada",)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )
    assert conexao.execute("SELECT COUNT(*) FROM itens_venda").fetchone() == (1,)


def test_excluir_novamente_ou_cancelar_excluida_nao_duplica_estoque(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)

    assert venda.excluir()
    with pytest.raises(ErroERP, match="Venda não encontrada"):
        venda.excluir()
    with pytest.raises(ErroERP, match="Venda não encontrada"):
        venda.cancelar()

    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


def test_salvar_venda_desatualizada_nao_reativa_cancelamento(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    assert venda.id is not None
    desatualizada = Venda.buscar_por_id(venda.id)
    assert desatualizada is not None
    venda.cancelar()

    with pytest.raises(ErroERP, match="cancelada"):
        desatualizada.salvar()
    with pytest.raises(ErroERP, match="cancelada"):
        desatualizada.excluir()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("cancelada",)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


def test_salvar_nao_pode_cancelar_venda_sem_devolver_estoque(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    venda.status = VendaStatus.CANCELADA

    with pytest.raises(ErroERP, match="cancelar"):
        venda.salvar()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("concluida",)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


def test_salvar_venda_cancelada_preserva_status_e_estoque(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    venda.cancelar()
    venda.observacao = "Observação atualizada"

    venda.salvar()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT status, observacao FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("cancelada", "Observação atualizada")
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


@pytest.mark.parametrize("acao", ["cancelar", "excluir"])
def test_parcela_paga_impede_operacao_e_preserva_dados(banco_vendas, acao):
    venda = _criar_venda_com_item(banco_vendas)
    _registrar_parcela_paga(banco_vendas, venda.id)

    with pytest.raises(ErroERP, match="parcelas pagas"):
        getattr(venda, acao)()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("concluida",)
    assert conexao.execute("SELECT COUNT(*) FROM duplicatas_pagas").fetchone() == (1,)
    assert conexao.execute("SELECT COUNT(*) FROM itens_venda").fetchone() == (1,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


@pytest.mark.parametrize("acao", ["cancelar", "excluir"])
@pytest.mark.parametrize(
    ("status", "data_pagamento"),
    [("pago", None), ("aberto", "2026-11-23")],
)
def test_parcela_com_pagamento_na_tabela_de_abertas_impede_operacao(
    banco_vendas, acao, status, data_pagamento
):
    venda = _criar_venda_com_item(banco_vendas)
    with banco_vendas.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO duplicatas
            (venda_id, cliente_id, numero_parcela, valor_parcela_centavos,
             data_vencimento, status, data_pagamento)
            VALUES (?, 1, 1, 1000, '2026-11-23', ?, ?)
            """,
            (venda.id, status, data_pagamento),
        )

    with pytest.raises(ErroERP, match="parcelas pagas"):
        getattr(venda, acao)()

    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (1,)
    assert conexao.execute(
        "SELECT status, data_pagamento FROM duplicatas"
    ).fetchone() == (status, data_pagamento)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


def test_cancelar_com_parcelas_abertas_cancela_cobranca(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas, entrada=2)
    _registrar_parcela_aberta(banco_vendas, venda.id)
    _registrar_parcela_aberta(banco_vendas, venda.id)

    assert venda.cancelar()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("cancelada",)
    assert conexao.execute("SELECT DISTINCT status FROM duplicatas").fetchall() == [
        ("cancelado",)
    ]
    assert conexao.execute(
        "SELECT COUNT(*) FROM duplicatas WHERE status = 'aberto'"
    ).fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


def test_parcela_paga_entre_abertas_impede_cancelamento(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas, entrada=2)
    _registrar_parcela_aberta(banco_vendas, venda.id)
    _registrar_parcela_paga(banco_vendas, venda.id)

    with pytest.raises(ErroERP, match="parcelas pagas"):
        venda.cancelar()

    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("parcelada",)
    assert conexao.execute("SELECT status FROM duplicatas").fetchone() == ("aberto",)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


@pytest.mark.parametrize("acao", ["cancelar", "excluir"])
def test_entrada_nao_impede_operacao_sem_parcela_paga(banco_vendas, acao):
    venda = _criar_venda_com_item(banco_vendas, entrada=2)
    if acao == "excluir":
        _registrar_parcela_aberta(banco_vendas, venda.id)

    assert getattr(venda, acao)()

    conexao = banco_vendas.get_connection()
    resultado = conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone()
    assert resultado == (("cancelada",) if acao == "cancelar" else None)
    assert conexao.execute("SELECT COUNT(*) FROM duplicatas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


def test_falha_ao_devolver_estoque_reverte_cancelamento(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    with banco_vendas.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (2, 'Segundo produto', 500, 1000, 2)
            """
        )
        cursor.execute(
            """
            INSERT INTO itens_venda
            (venda_id, produto_id, quantidade, preco_unitario_centavos)
            VALUES (?, 2, 1, 1000)
            """,
            (venda.id,),
        )
        cursor.execute("""
            CREATE TRIGGER falhar_devolucao
            BEFORE UPDATE OF estoque ON produtos WHEN OLD.id = 2
            BEGIN
                SELECT RAISE(ABORT, 'falha simulada');
            END
        """)

    with pytest.raises(ErroERP, match="falha simulada"):
        venda.cancelar()

    conexao = banco_vendas.get_connection()
    assert venda.status == "concluida"
    assert conexao.execute(
        "SELECT status FROM vendas WHERE id = ?", (venda.id,)
    ).fetchone() == ("concluida",)
    assert conexao.execute(
        "SELECT id, estoque FROM produtos ORDER BY id"
    ).fetchall() == [(1, 3), (2, 2)]


def test_falha_ao_excluir_venda_reverte_estoque_e_relacionamentos(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    _registrar_parcela_aberta(banco_vendas, venda.id)
    with banco_vendas.transacao() as cursor:
        cursor.execute("""
            CREATE TRIGGER falhar_exclusao
            BEFORE DELETE ON vendas
            BEGIN
                SELECT RAISE(ABORT, 'falha simulada');
            END
        """)

    with pytest.raises(ErroERP, match="falha simulada"):
        venda.excluir()

    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (1,)
    assert conexao.execute("SELECT COUNT(*) FROM itens_venda").fetchone() == (1,)
    assert conexao.execute("SELECT COUNT(*) FROM duplicatas").fetchone() == (1,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


@pytest.mark.parametrize("resultado_vazio", [False, True])
def test_falha_ao_verificar_pagamentos_impede_exclusao(
    banco_vendas, monkeypatch, resultado_vazio
):
    venda = _criar_venda_com_item(banco_vendas)
    executar_query = DatabaseUtils.executar_query

    def consultar(query, params=None):
        if "COUNT(*) FROM duplicatas_pagas" in query:
            if resultado_vazio:
                return []
            raise sqlite3.OperationalError("falha simulada")
        return executar_query(query, params)

    monkeypatch.setattr(DatabaseUtils, "executar_query", consultar)

    with pytest.raises(ErroERP, match="parcelas pagas|falha simulada"):
        venda.excluir()

    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (1,)
    assert conexao.execute("SELECT COUNT(*) FROM itens_venda").fetchone() == (1,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


def _criar_view_vendas(venda, confirmar):
    avisos = []
    erros = []
    sucessos = []
    view = cast(
        VendaView,
        SimpleNamespace(
            _get_venda_selecionada=lambda: venda,
            _confirmar_exclusao=confirmar,
            _mostrar_aviso=avisos.append,
            _mostrar_erro=lambda _titulo, mensagem: erros.append(mensagem),
            _mostrar_sucesso=sucessos.append,
            _carregar_vendas=lambda: None,
            tabela_vendas=SimpleNamespace(clearSelection=lambda: None),
        ),
    )
    return view, avisos, erros, sucessos


def test_exclusao_pela_tela_devolve_estoque_uma_vez(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    view, avisos, erros, sucessos = _criar_view_vendas(venda, lambda _venda: True)

    VendaView._excluir_venda(view)

    assert not avisos and not erros and sucessos
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


def test_tela_recusa_exclusao_de_venda_cancelada(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)
    venda.cancelar()
    view, avisos, erros, sucessos = _criar_view_vendas(venda, lambda _venda: True)

    VendaView._excluir_venda(view)

    assert avisos and "cancelada" in avisos[-1]
    assert not erros and not sucessos
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (1,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        4,
    )


def test_tela_revalida_pagamento_ocorrido_durante_confirmacao(banco_vendas):
    venda = _criar_venda_com_item(banco_vendas)

    def confirmar(_venda):
        _registrar_parcela_paga(banco_vendas, venda.id)
        return True

    view, avisos, erros, sucessos = _criar_view_vendas(venda, confirmar)

    VendaView._excluir_venda(view)

    assert not avisos and erros and "parcelas pagas" in erros[-1]
    assert not sucessos
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (1,)
    assert conexao.execute("SELECT COUNT(*) FROM duplicatas_pagas").fetchone() == (1,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


def test_tela_informa_falha_ao_verificar_pagamentos(banco_vendas, monkeypatch):
    venda = _criar_venda_com_item(banco_vendas)

    def falhar():
        raise sqlite3.OperationalError("falha simulada")

    monkeypatch.setattr(venda, "tem_parcelas_pagas", falhar)
    view, avisos, erros, sucessos = _criar_view_vendas(venda, lambda _venda: True)

    VendaView._excluir_venda(view)

    assert not avisos and erros and "falha simulada" in erros[-1]
    assert not sucessos
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (1,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


def test_confirmacao_de_exclusao_informa_que_entrada_nao_e_estornada(monkeypatch):
    mensagens = []
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda _parent, _titulo, mensagem, _botoes: (
            mensagens.append(mensagem) or QMessageBox.StandardButton.No
        ),
    )
    venda = Venda(id=1, total=10, valor_entrada=2)
    view = cast(VendaView, object())

    assert not VendaView._confirmar_exclusao(view, venda)
    assert "entrada" in mensagens[-1].lower()
    assert "estorn" in mensagens[-1].lower()
    assert "remove o registro" in mensagens[-1].lower()
