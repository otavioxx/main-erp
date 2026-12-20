import sqlite3
from datetime import date, timedelta

import pytest

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import Database
from mainerp.data.models import duplicata as duplicata_model


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "duplicatas.db"))
    monkeypatch.setattr(duplicata_model, "obter_database", lambda: database)
    yield database
    database.close_connection()


def test_criar_parcelas_divide_valor_e_incrementa_vencimentos(database):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, ?)", ("Cliente",))
        cursor.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")
    primeiro_vencimento = date(2026, 1, 15)

    parcelas = duplicata_model.Duplicata.criar_parcelas(
        venda_id=42,
        cliente_id=7,
        valor_financiado=100,
        parcelas=3,
        data_primeiro_vencimento=primeiro_vencimento,
    )

    assert [parcela.id for parcela in parcelas] == [1, 2, 3]
    assert [parcela.numero_parcela for parcela in parcelas] == [1, 2, 3]
    assert [parcela.valor_parcela for parcela in parcelas] == [33.33, 33.33, 33.34]
    assert [parcela.data_vencimento for parcela in parcelas] == [
        primeiro_vencimento + timedelta(days=30 * indice) for indice in range(3)
    ]
    assert all(parcela.status == "aberto" for parcela in parcelas)
    assert database.get_connection().execute(
        """
            SELECT venda_id, cliente_id, numero_parcela, valor_parcela_centavos
            FROM duplicatas ORDER BY numero_parcela
            """
    ).fetchall() == [
        (42, 7, 1, 3333),
        (42, 7, 2, 3333),
        (42, 7, 3, 3334),
    ]


def test_consultas_de_duplicatas_preservam_tuplas_legadas_em_reais(database):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
        cursor.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")
        cursor.execute(
            """
            INSERT INTO duplicatas
                (id, venda_id, cliente_id, numero_parcela, valor_parcela_centavos,
                 data_vencimento, status)
            VALUES (1, 42, 7, 1, 1234, '2026-04-01', 'aberto')
            """
        )
        cursor.execute(
            """
            INSERT INTO duplicatas_pagas
                (id, venda_id, cliente_id, numero_parcela, valor_original_centavos,
                 valor_recebido_centavos, data_vencimento, data_pagamento, forma_pagamento)
            VALUES (2, 42, 7, 2, 1234, 1235, '2026-04-01', '2026-04-02', 'Pix')
            """
        )

    abertas = duplicata_model.Duplicata.buscar_por_venda(42)
    abertas_cliente = duplicata_model.Duplicata.buscar_por_status("aberto")
    pagas_cliente = duplicata_model.Duplicata.buscar_por_status("pago")
    por_cliente = duplicata_model.Duplicata.buscar_por_cliente(7)

    assert len(abertas[0]) == 8
    assert abertas[0][4] == 12.34
    assert abertas_cliente[0][8] == "Cliente"
    assert abertas_cliente[0][4] == 12.34
    assert len(pagas_cliente[0]) == 11
    assert pagas_cliente[0][4:6] == (12.34, 12.35)
    assert len(por_cliente) == 2
    assert por_cliente[1][4:6] == (12.34, 12.35)


def test_criar_parcelas_reverte_todos_os_inserts_se_algum_falhar(database):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (nome) VALUES (?)", ("Cliente",))
        cursor.execute("INSERT INTO vendas (cliente_id) VALUES (1)")
        cursor.execute("""
            CREATE TRIGGER falhar_segunda_parcela
            BEFORE INSERT ON duplicatas
            WHEN NEW.numero_parcela = 2
            BEGIN
                SELECT RAISE(ABORT, 'falha simulada');
            END
        """)

    with pytest.raises(sqlite3.IntegrityError, match="falha simulada"):
        duplicata_model.Duplicata.criar_parcelas(
            venda_id=1,
            cliente_id=1,
            valor_financiado=100,
            parcelas=3,
            data_primeiro_vencimento=date(2026, 1, 15),
        )

    assert (
        database.get_connection()
        .execute("SELECT COUNT(*) FROM duplicatas")
        .fetchone()[0]
        == 0
    )


def test_pagamento_parcial_da_ultima_parcela_cria_nova_parcela_com_saldo(database):
    vencimento = date(2026, 1, 15)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
        cursor.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")
        cursor.execute(
            """
            INSERT INTO duplicatas
            (id, venda_id, cliente_id, numero_parcela,
             valor_parcela_centavos, data_vencimento, status)
            VALUES (5, 42, 7, 3, 10000, ?, 'aberto')
            """,
            (vencimento,),
        )

    assert duplicata_model.Duplicata.marcar_como_paga(
        5, 80, date(2026, 1, 15), "Dinheiro"
    )

    parcelas = (
        database.get_connection()
        .execute(
            """
        SELECT numero_parcela, valor_parcela_centavos,
               data_vencimento, status
        FROM duplicatas WHERE venda_id = 42
        """
        )
        .fetchall()
    )
    assert parcelas == [(4, 2000, "2026-02-14", "aberto")]

    parcela_paga = (
        database.get_connection()
        .execute(
            """
        SELECT numero_parcela, valor_original_centavos, valor_recebido_centavos
        FROM duplicatas_pagas WHERE venda_id = 42
        """
        )
        .fetchone()
    )
    assert parcela_paga == (3, 10000, 8000)


def test_ajuste_de_ultima_parcela_cria_parcela_para_o_saldo(database):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
        cursor.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")
        cursor.execute(
            """
            INSERT INTO duplicatas
            (id, venda_id, cliente_id, numero_parcela,
             valor_parcela_centavos, data_vencimento, status)
            VALUES (5, 42, 7, 2, 5000, '2026-03-01', 'aberto')
            """
        )

    duplicata_model.Duplicata.ajustar_parcelas_restantes(42, 5, 30)

    parcela = (
        database.get_connection()
        .execute(
            """
        SELECT numero_parcela, valor_parcela_centavos, data_vencimento
        FROM duplicatas WHERE id != 5
        """
        )
        .fetchone()
    )
    assert parcela == (3, 2000, "2026-03-31")


def test_buscar_para_recebimento_le_valores_em_centavos(database):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
        cursor.execute(
            "INSERT INTO vendas (id, cliente_id, total_centavos) VALUES (42, 7, 2500)"
        )
        cursor.execute(
            """
            INSERT INTO duplicatas
            (id, venda_id, cliente_id, numero_parcela, valor_parcela_centavos, data_vencimento)
            VALUES (5, 42, 7, 1, 1000, '2026-01-15')
            """
        )
        cursor.execute(
            """
            INSERT INTO duplicatas_pagas
            (id, venda_id, cliente_id, numero_parcela, valor_original_centavos,
             valor_recebido_centavos, data_vencimento, data_pagamento, forma_pagamento)
            VALUES (6, 42, 7, 2, 800, 700, '2026-02-15', '2026-02-15', 'Dinheiro')
            """
        )
        cursor.execute("UPDATE vendas SET total_centavos = 2600 WHERE id = 42")
        cursor.execute(
            "UPDATE duplicatas SET valor_parcela_centavos = 1100 WHERE id = 5"
        )
        cursor.execute(
            """
            UPDATE duplicatas_pagas
            SET valor_original_centavos = 900, valor_recebido_centavos = 800
            WHERE id = 6
            """
        )

    registros = duplicata_model.Duplicata.buscar_para_recebimento()

    aberta = next(registro for registro in registros if registro[7] == "aberto")
    paga = next(registro for registro in registros if registro[7] == "pago")
    assert (aberta[4], aberta[9], aberta[13]) == (11.0, 26.0, None)
    assert (paga[4], paga[9], paga[13]) == (9.0, 26.0, 8.0)


def test_ajustar_parcelas_persiste_novo_valor_em_centavos(database):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
        cursor.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")
        cursor.execute(
            """
            INSERT INTO duplicatas
            (id, venda_id, cliente_id, numero_parcela,
             valor_parcela_centavos, data_vencimento, status)
            VALUES
                (5, 42, 7, 1, 10000, '2026-03-01', 'aberto'),
                (6, 42, 7, 2, 10000, '2026-03-31', 'aberto')
            """
        )

    duplicata_model.Duplicata.ajustar_parcelas_restantes(42, 5, 80)

    assert database.get_connection().execute(
        "SELECT valor_parcela_centavos FROM duplicatas WHERE id = 6"
    ).fetchone() == (12000,)


def _criar_crediario(database, valores, status_primeira="aberto"):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
        cursor.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")
        for numero, valor in enumerate(valores, 1):
            cursor.execute(
                """
                INSERT INTO duplicatas
                (id, venda_id, cliente_id, numero_parcela,
                 valor_parcela_centavos, data_vencimento, status)
                VALUES (?, 42, 7, ?, ?, date('2026-01-15', ?), ?)
                """,
                (
                    numero,
                    numero,
                    valor,
                    f"+{30 * (numero - 1)} days",
                    status_primeira if numero == 1 else "aberto",
                ),
            )


def _receber(valor):
    return duplicata_model.Duplicata.marcar_como_paga(
        1, valor, date(2026, 1, 15), "Pix"
    )


def _situacao(database):
    conexao = database.get_connection()
    abertas = conexao.execute(
        "SELECT numero_parcela, valor_parcela_centavos FROM duplicatas "
        "WHERE status = 'aberto' ORDER BY numero_parcela"
    ).fetchall()
    pagas = conexao.execute(
        "SELECT numero_parcela, valor_original_centavos, valor_recebido_centavos "
        "FROM duplicatas_pagas ORDER BY numero_parcela"
    ).fetchall()
    return abertas, pagas


def test_excedente_quita_proximas_parcelas_e_reduz_a_seguinte(database):
    _criar_crediario(database, [10000, 10000, 10000, 10000])

    assert _receber(250)

    abertas, pagas = _situacao(database)
    assert abertas == [(3, 5000), (4, 10000)]
    assert pagas == [(1, 10000, 15000), (2, 10000, 10000)]
    assert sum(p[2] for p in pagas) == 25000


def test_excedente_igual_ao_saldo_quita_venda_sem_duplicar_recebido(database):
    _criar_crediario(database, [10000, 1000, 10000])

    assert _receber(210)

    abertas, pagas = _situacao(database)
    assert abertas == []
    assert sum(p[2] for p in pagas) == 21000


def test_pagamento_parcial_divide_diferenca_em_centavos(database):
    _criar_crediario(database, [10000, 10000, 10000, 10000])

    assert _receber(0.01)

    abertas, pagas = _situacao(database)
    assert abertas == [(2, 13333), (3, 13333), (4, 13333)]
    assert sum(a[1] for a in abertas) + pagas[0][2] == 40000


@pytest.mark.parametrize(
    ("valores", "valor", "mensagem"),
    [
        ([10000, 10000], 200.01, "R\\$ 200,00"),
        ([10000], 150, "R\\$ 100,00"),
        ([10000], 0, "maior que zero"),
    ],
)
def test_recebimento_invalido_nao_altera_parcelas(database, valores, valor, mensagem):
    _criar_crediario(database, valores)
    antes = _situacao(database)

    with pytest.raises(ErroERP, match=mensagem):
        _receber(valor)

    assert _situacao(database) == antes


def test_parcela_que_nao_esta_aberta_nao_pode_ser_recebida(database):
    _criar_crediario(database, [10000, 10000], status_primeira="cancelado")

    with pytest.raises(ErroERP, match="em aberto"):
        _receber(100)

    assert _situacao(database) == ([(2, 10000)], [])


def test_tela_recusa_valor_acima_do_saldo(monkeypatch):
    from PyQt6.QtWidgets import QApplication

    from mainerp.ui.dialogs import recebimento_dialog

    app = QApplication.instance() or QApplication([])
    avisos = []
    monkeypatch.setattr(
        recebimento_dialog.Duplicata, "saldo_devedor_venda", lambda _venda_id: 200.0
    )
    monkeypatch.setattr(
        recebimento_dialog.Duplicata,
        "validar_data_recebimento",
        lambda _venda_id, _data: None,
    )
    monkeypatch.setattr(
        recebimento_dialog.QMessageBox,
        "warning",
        lambda *args: avisos.append(args[2]),
    )
    dialogo = recebimento_dialog.RecebimentoDialog((1, 7, 42, 1, 100, "2026-01-15"))
    dialogo.valor_recebido_input.setValue(200.01)

    dialogo._verificar_e_aceitar()

    assert dialogo.result() == 0
    assert "R$ 200,00" in avisos[0]
    dialogo.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("data", ["15/01/2026", "15-01-2026", "2026-01-15"])
def test_recebimento_aceita_datas_no_padrao_brasileiro(database, data):
    _criar_crediario(database, [10000])

    assert duplicata_model.Duplicata.marcar_como_paga(1, 100, data, "Pix")

    assert database.get_connection().execute(
        "SELECT data_pagamento, forma_pagamento FROM duplicatas_pagas"
    ).fetchone() == ("2026-01-15", "Pix")


# Resolvida dentro do teste: calculada na coleta, a data de amanhã deixaria de ser
# futura se a suíte atravessasse a meia-noite.
AMANHA = "amanhã"


@pytest.mark.parametrize(
    ("data", "forma", "mensagem"),
    [
        ("31/02/2026", "Pix", "Data de recebimento inválida"),
        ("", "Pix", "Data de recebimento inválida"),
        (AMANHA, "Pix", "futura"),
        (date(2026, 1, 9), "Pix", "anterior à venda \\(10/01/2026\\)"),
        (date(2026, 1, 15), "Crediario", "Forma de pagamento inválida"),
        (date(2026, 1, 15), None, "Forma de pagamento inválida"),
    ],
)
def test_recebimento_recusa_data_ou_forma_invalida(database, data, forma, mensagem):
    _criar_crediario(database, [10000, 10000])
    with database.transacao() as cursor:
        cursor.execute("UPDATE vendas SET data_venda = '2026-01-10' WHERE id = 42")
    antes = _situacao(database)
    if data == AMANHA:
        data = date.today() + timedelta(days=1)

    with pytest.raises(ErroERP, match=mensagem):
        duplicata_model.Duplicata.marcar_como_paga(1, 100, data, forma)

    assert _situacao(database) == antes


def test_ajuste_com_excedente_registra_data_e_forma_informadas(database):
    _criar_crediario(database, [10000, 10000, 10000])

    duplicata_model.Duplicata.ajustar_parcelas_restantes(
        42, 1, 200, data_pagamento="15/01/2026", forma_pagamento="Dinheiro"
    )

    assert database.get_connection().execute(
        "SELECT numero_parcela, data_pagamento, forma_pagamento FROM duplicatas_pagas"
    ).fetchall() == [(2, "2026-01-15", "Dinheiro")]


def _criar_venda(database):
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
        cursor.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")


def _valores_criados(database):
    return [
        linha[0]
        for linha in database.get_connection().execute(
            "SELECT valor_parcela_centavos FROM duplicatas ORDER BY numero_parcela"
        )
    ]


@pytest.mark.parametrize(
    ("valor", "parcelas", "esperado"),
    [
        (0.03, 3, [1, 1, 1]),
        (10, 3, [333, 333, 334]),
        (0.1 + 0.2, 3, [10, 10, 10]),
        (1234.56, 7, [17636] * 6 + [17640]),
    ],
)
def test_criar_parcelas_concentra_resto_na_ultima_sem_perder_centavos(
    database, valor, parcelas, esperado
):
    _criar_venda(database)

    duplicata_model.Duplicata.criar_parcelas(42, 7, valor, parcelas, date(2026, 1, 15))

    valores = _valores_criados(database)
    assert valores == esperado
    assert sum(valores) == sum(esperado)


@pytest.mark.parametrize(
    ("primeiro", "esperado"),
    [
        (date(2026, 12, 15), ["2026-12-15", "2027-01-14", "2027-02-13"]),
        (date(2027, 1, 31), ["2027-01-31", "2027-03-02", "2027-04-01"]),
        (date(2028, 1, 31), ["2028-01-31", "2028-03-01", "2028-03-31"]),
    ],
)
def test_vencimentos_seguem_intervalo_de_30_dias_na_virada_de_mes_e_ano(
    database, primeiro, esperado
):
    _criar_venda(database)

    duplicata_model.Duplicata.criar_parcelas(42, 7, 300, 3, primeiro)

    assert [
        linha[0]
        for linha in database.get_connection().execute(
            "SELECT data_vencimento FROM duplicatas ORDER BY numero_parcela"
        )
    ] == esperado


def test_parcela_do_saldo_vence_30_dias_apos_a_parcela_na_virada_do_ano(database):
    _criar_venda(database)
    with database.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO duplicatas
            (id, venda_id, cliente_id, numero_parcela,
             valor_parcela_centavos, data_vencimento, status)
            VALUES (1, 42, 7, 1, 10000, '2026-12-15', 'aberto')
            """
        )

    assert _receber(80)

    assert database.get_connection().execute(
        "SELECT numero_parcela, valor_parcela_centavos, data_vencimento FROM duplicatas"
    ).fetchall() == [(2, 2000, "2027-01-14")]


def test_falta_com_resto_acrescenta_centavos_nas_ultimas_parcelas(database):
    _criar_crediario(database, [10000, 10000, 10000, 10000])

    assert _receber(99.90)

    abertas, pagas = _situacao(database)
    assert abertas == [(2, 10003), (3, 10003), (4, 10004)]
    assert pagas == [(1, 10000, 9990)]
    assert sum(a[1] for a in abertas) + pagas[0][2] == 40000


def test_pagamento_exato_nao_altera_as_demais_parcelas(database):
    _criar_crediario(database, [10000, 10000])

    assert _receber(100)

    assert _situacao(database) == ([(2, 10000)], [(1, 10000, 10000)])


def test_excedente_igual_a_proxima_parcela_quita_sem_alterar_a_seguinte(database):
    _criar_crediario(database, [10000, 10000, 10000])

    assert _receber(200)

    assert _situacao(database) == (
        [(3, 10000)],
        [(1, 10000, 10000), (2, 10000, 10000)],
    )


def test_valor_recebido_usa_arredondamento_comercial(database):
    _criar_crediario(database, [10000, 10000])

    assert _receber(100.005)

    assert _situacao(database) == ([(2, 9999)], [(1, 10000, 10001)])


def test_recebimentos_sucessivos_preservam_total_e_numeracao(database):
    _criar_crediario(database, [10000, 10000])

    assert _receber(150)
    assert duplicata_model.Duplicata.marcar_como_paga(2, 30, date(2026, 1, 15), "Pix")
    conexao = database.get_connection()
    assert conexao.execute(
        "SELECT numero_parcela, valor_parcela_centavos, data_vencimento FROM duplicatas"
    ).fetchall() == [(3, 2000, "2026-03-16")]
    nova_id = conexao.execute("SELECT id FROM duplicatas").fetchone()[0]

    assert duplicata_model.Duplicata.marcar_como_paga(
        nova_id, 20, date(2026, 1, 15), "Pix"
    )

    abertas, pagas = _situacao(database)
    assert abertas == []
    assert pagas == [(1, 10000, 15000), (2, 5000, 3000), (3, 2000, 2000)]
    assert sum(p[2] for p in pagas) == 20000


@pytest.mark.parametrize("forma", ["Dinheiro", "Pix", "Cartão"])
def test_recebimento_aceita_formas_permitidas(database, forma):
    _criar_crediario(database, [10000])

    assert duplicata_model.Duplicata.marcar_como_paga(1, 100, date(2026, 1, 15), forma)

    assert database.get_connection().execute(
        "SELECT forma_pagamento FROM duplicatas_pagas"
    ).fetchone() == (forma,)


@pytest.mark.parametrize(
    ("duplicata_id", "valor", "mensagem"),
    [(999, 100, "não encontrada"), (1, -10, "maior que zero")],
)
def test_recebimento_recusa_parcela_inexistente_ou_valor_negativo(
    database, duplicata_id, valor, mensagem
):
    _criar_crediario(database, [10000, 10000])
    antes = _situacao(database)

    with pytest.raises(ErroERP, match=mensagem):
        duplicata_model.Duplicata.marcar_como_paga(
            duplicata_id, valor, date(2026, 1, 15), "Pix"
        )

    assert _situacao(database) == antes


def test_ajuste_sem_diferenca_nao_altera_parcelas(database):
    _criar_crediario(database, [10000, 10000])
    antes = _situacao(database)

    duplicata_model.Duplicata.ajustar_parcelas_restantes(42, 1, 100)

    assert _situacao(database) == antes


def test_ajuste_sem_parcela_nem_valor_original_e_recusado(database):
    _criar_crediario(database, [10000])

    with pytest.raises(ErroERP, match="valor da duplicata original"):
        duplicata_model.Duplicata.ajustar_parcelas_restantes(42, 999, 50)


def test_ajuste_com_excedente_recusa_forma_invalida_sem_alterar(database):
    _criar_crediario(database, [10000, 10000, 10000])
    antes = _situacao(database)

    with pytest.raises(ErroERP, match="Forma de pagamento inválida"):
        duplicata_model.Duplicata.ajustar_parcelas_restantes(
            42, 1, 200, data_pagamento="15/01/2026", forma_pagamento="Crediario"
        )

    assert _situacao(database) == antes


def test_tela_exibe_dd_mm_aaaa_e_aceita_hifen():
    from PyQt6.QtWidgets import QApplication

    from mainerp.ui.dialogs import recebimento_dialog

    app = QApplication.instance() or QApplication([])
    dialogo = recebimento_dialog.RecebimentoDialog((1, 7, 42, 1, 100, "2026-01-15"))

    assert dialogo.data_recebimento.placeholderText() == "DD/MM/AAAA"
    assert dialogo.data_recebimento.text() == date.today().strftime("%d/%m/%Y")
    for texto in ("15-01-2026", "15/01/2026"):
        dialogo.data_recebimento.setText(texto)
        assert dialogo.get_dados()[1] == date(2026, 1, 15)
    dialogo.deleteLater()
    app.processEvents()


def test_migracao_14_guarda_quem_recebeu_sem_alterar_pagamentos(tmp_path) -> None:
    class DatabaseEsquema13(Database):
        MIGRACOES = Database.MIGRACOES[:13]

    caminho = str(tmp_path / "erp.db")
    consulta = "SELECT id, venda_id, valor_recebido_centavos FROM duplicatas_pagas"
    anterior = DatabaseEsquema13(caminho)
    conn = anterior.get_connection()
    conn.execute(
        "INSERT INTO duplicatas_pagas (numero_parcela, valor_original_centavos, "
        "valor_recebido_centavos, forma_pagamento) VALUES (1, 5000, 4500, 'Pix')"
    )
    conn.commit()
    antes = conn.execute(consulta).fetchall()
    anterior.close_connection()

    banco = Database(caminho)
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == Database.MIGRACOES[-1][0]
        assert conn.execute(consulta).fetchall() == antes
        assert conn.execute("SELECT recebido_por FROM duplicatas_pagas").fetchall() == [
            (None,)
        ]
    finally:
        banco.close_connection()


def test_recebimento_recusa_parcela_que_mudou_de_valor(database) -> None:
    _criar_crediario(database, [10000, 10000])
    antes = _situacao(database)

    with pytest.raises(ErroERP, match="mudou por outro recebimento"):
        duplicata_model.Duplicata.marcar_como_paga(
            1, 100, date.today(), "Dinheiro", valor_esperado=90
        )

    assert _situacao(database) == antes
