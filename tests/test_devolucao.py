import pytest

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import Database
from mainerp.data.models import devolucao as devolucao_model
from mainerp.domain.utils.devolucao_utils import AjusteParcela

Devolucao = devolucao_model.Devolucao


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "devolucoes.db"))
    monkeypatch.setattr(devolucao_model, "obter_database", lambda: database)
    monkeypatch.setattr(
        "mainerp.data.models.vale_troca.obter_database", lambda: database
    )
    yield database
    database.close_connection()


def _criar_venda(
    database, itens, desconto=0, status="concluida", venda_id=42, descontos_itens=None
):
    """Cria venda com itens ``(quantidade, preco_centavos)``; retorna ids dos itens."""
    ids = []
    with database.transacao() as cursor:
        cursor.execute(
            "INSERT OR IGNORE INTO clientes (id, nome) VALUES (7, 'Cliente')"
        )
        subtotal = sum(quantidade * preco for quantidade, preco in itens)
        cursor.execute(
            """
            INSERT INTO vendas (id, cliente_id, status, total_centavos, desconto_centavos)
            VALUES (?, 7, ?, ?, ?)
            """,
            (venda_id, status, subtotal - desconto, desconto),
        )
        for indice, (quantidade, preco) in enumerate(itens):
            cursor.execute(
                "INSERT INTO produtos (nome, preco_venda_centavos) VALUES (?, ?)",
                (f"Produto {venda_id}-{indice}", preco),
            )
            produto_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO itens_venda
                (venda_id, produto_id, quantidade, preco_unitario_centavos,
                 desconto_centavos)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    venda_id,
                    produto_id,
                    quantidade,
                    preco,
                    descontos_itens[indice] if descontos_itens else 0,
                ),
            )
            ids.append(cursor.lastrowid)
    return ids


def _registrar_devolucao_anterior(database, item_venda_id, quantidade, valor):
    with database.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO devolucoes (venda_id, cliente_id, data_devolucao,
                                    valor_total_centavos)
            VALUES (42, 7, '2026-12-01', ?)
            """,
            (valor,),
        )
        devolucao_id = cursor.lastrowid
        cursor.execute(
            "SELECT produto_id FROM itens_venda WHERE id = ?", (item_venda_id,)
        )
        cursor.execute(
            """
            INSERT INTO itens_devolucao
            (devolucao_id, item_venda_id, produto_id, quantidade, valor_centavos)
            VALUES (?, ?, ?, ?, ?)
            """,
            (devolucao_id, item_venda_id, cursor.fetchone()[0], quantidade, valor),
        )


def _contagens(database):
    conexao = database.get_connection()
    return {
        tabela: conexao.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
        for tabela in (
            "devolucoes",
            "itens_devolucao",
            "duplicatas",
            "duplicatas_pagas",
        )
    } | {
        "valores_parcelas": conexao.execute(
            "SELECT group_concat(valor_parcela_centavos) FROM duplicatas"
        ).fetchone()[0]
    }


def test_valor_liquido_rateia_desconto_da_venda_entre_os_itens(database):
    camisa, calca = _criar_venda(database, [(1, 10000), (1, 20000)], desconto=3000)

    itens = Devolucao.itens_devolviveis(42)

    assert [(i.item_venda_id, i.valor_liquido_centavos) for i in itens] == [
        (camisa, 9000),
        (calca, 18000),
    ]
    assert all(i.quantidade_disponivel == 1 for i in itens)


def test_desconto_gravado_por_item_e_usado_quando_confere_com_a_venda(database):
    _criar_venda(
        database, [(1, 10000), (1, 20000)], desconto=3000, descontos_itens=[3000, 0]
    )

    assert [i.valor_liquido_centavos for i in Devolucao.itens_devolviveis(42)] == [
        7000,
        20000,
    ]


def test_simulacao_de_venda_a_vista_ressarce_valor_liquido(database):
    camisa, _calca = _criar_venda(database, [(1, 10000), (1, 20000)], desconto=3000)
    antes = _contagens(database)

    simulacao = Devolucao.simular(42, {camisa: 1})

    assert simulacao.cliente_id == 7
    assert simulacao.valor_total_centavos == 9000
    assert simulacao.ajustes_parcelas == []
    assert simulacao.valor_abatido_centavos == 0
    assert simulacao.valor_ressarcir_centavos == 9000
    assert _contagens(database) == antes


def test_simulacao_no_crediario_abate_das_ultimas_parcelas(database):
    (item,) = _criar_venda(database, [(3, 10000)], status="parcelada")
    with database.transacao() as cursor:
        cursor.execute("UPDATE vendas SET forma_pagamento = 'Crediario' WHERE id = 42")
        cursor.execute(
            """
            INSERT INTO duplicatas_pagas
            (venda_id, cliente_id, numero_parcela, valor_original_centavos,
             valor_recebido_centavos, data_vencimento, data_pagamento,
             forma_pagamento)
            VALUES (42, 7, 1, 10000, 10000, '2026-01-15', '2026-01-15', 'Pix')
            """
        )
        cursor.executemany(
            """
            INSERT INTO duplicatas
            (id, venda_id, cliente_id, numero_parcela, valor_parcela_centavos,
             data_vencimento, status)
            VALUES (?, 42, 7, ?, 10000, ?, 'aberto')
            """,
            [(2, 2, "2026-02-14"), (3, 3, "2026-03-16")],
        )
    antes = _contagens(database)

    parcial = Devolucao.simular(42, {item: 1})
    acima = Devolucao.simular(42, {item: 3})

    assert parcial.ajustes_parcelas == [AjusteParcela(3, 3, 10000, 0)]
    assert (parcial.valor_abatido_centavos, parcial.valor_ressarcir_centavos) == (
        10000,
        0,
    )
    assert acima.valor_total_centavos == 30000
    assert acima.valor_abatido_centavos == 20000
    assert acima.valor_ressarcir_centavos == 10000
    assert _contagens(database) == antes


def test_devolucoes_anteriores_reduzem_quantidade_e_completam_o_valor(database):
    (item,) = _criar_venda(database, [(3, 1000)], desconto=1)
    _registrar_devolucao_anterior(database, item, 1, 1000)

    (disponivel,) = Devolucao.itens_devolviveis(42)
    simulacao = Devolucao.simular(42, {item: 2})

    assert disponivel.valor_liquido_centavos == 2999
    assert disponivel.quantidade_devolvida == 1
    assert disponivel.quantidade_disponivel == 2
    assert simulacao.valor_total_centavos == 1999


@pytest.mark.parametrize(
    ("quantidades", "mensagem"),
    [
        ({}, "ao menos um item"),
        ({"outro": 1}, "não pertence"),
        ({"item": 0}, "inteiro positivo"),
        ({"item": 1.5}, "inteiro positivo"),
        ({"item": True}, "inteiro positivo"),
        ({"item": 3}, "acima do disponível"),
    ],
)
def test_simulacao_recusa_itens_e_quantidades_invalidos(
    database, quantidades, mensagem
):
    (item,) = _criar_venda(database, [(2, 1000)])
    (outro,) = _criar_venda(database, [(1, 1000)], venda_id=43)
    ids = {"item": item, "outro": outro}

    with pytest.raises(ErroERP, match=mensagem):
        Devolucao.simular(
            42, {ids[chave]: valor for chave, valor in quantidades.items()}
        )


def test_venda_cancelada_ou_inexistente_nao_pode_ter_devolucao(database):
    (item,) = _criar_venda(database, [(1, 1000)], status="cancelada")

    with pytest.raises(ErroERP, match="canceladas"):
        Devolucao.simular(42, {item: 1})
    with pytest.raises(ErroERP, match="não encontrada"):
        Devolucao.itens_devolviveis(999)


def test_saldo_do_vale_e_a_soma_dos_movimentos(database):
    _criar_venda(database, [(1, 10000)])
    with database.transacao() as cursor:
        for devolucao_id in (1, 2):
            cursor.execute(
                """
                INSERT INTO devolucoes (id, venda_id, cliente_id, data_devolucao)
                VALUES (?, 42, 7, '2026-12-01')
                """,
                (devolucao_id,),
            )
            cursor.execute(
                """
                INSERT INTO vales_troca (id, cliente_id, devolucao_id, data_emissao)
                VALUES (?, 7, ?, '2026-12-01')
                """,
                (devolucao_id, devolucao_id),
            )
        cursor.executemany(
            "INSERT INTO movimentos_vale (vale_id, tipo, venda_id, valor_centavos) "
            "VALUES (?, ?, ?, ?)",
            [
                (1, "emissao", None, 5000),
                (1, "uso", 42, -2000),
                (1, "estorno", 42, 500),
                (2, "emissao", None, 1000),
            ],
        )

    assert Devolucao.saldo_vale(1) == 3500
    assert Devolucao.saldo_vale(2) == 1000
    assert Devolucao.saldo_vales_cliente(7) == 4500
    assert Devolucao.saldo_vales_cliente(8) == 0
    with pytest.raises(ErroERP, match="não encontrado"):
        Devolucao.saldo_vale(99)
