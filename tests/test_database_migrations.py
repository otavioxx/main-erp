import sqlite3
from collections.abc import Sequence

import pytest

from mainerp.data import database_utils
from mainerp.data.database import COLUNAS_ENDERECO_EMPRESA, Database, MigracaoError
from mainerp.data.models import base_model
from mainerp.data.models.produto import Produto


class DatabaseEsquema3(Database):
    MIGRACOES = Database.MIGRACOES[:3]


class DatabaseEsquema4(Database):
    MIGRACOES = Database.MIGRACOES[:4]


class DatabaseEsquema5(Database):
    MIGRACOES = Database.MIGRACOES[:5]


class DatabaseEsquema6(Database):
    MIGRACOES = Database.MIGRACOES[:6]


class DatabaseEsquema7(Database):
    MIGRACOES = Database.MIGRACOES[:7]


class DatabaseEsquema8(Database):
    MIGRACOES = Database.MIGRACOES[:8]


COLUNAS_REAIS = {
    "produtos": ("preco_custo", "preco_venda"),
    "vendas": ("total", "desconto", "valor_entrada", "valor_financiado"),
    "itens_venda": ("preco_unitario", "desconto"),
    "duplicatas": ("valor_parcela",),
    "duplicatas_pagas": ("valor_original", "valor_recebido"),
    "condicionais": ("desconto",),
    "itens_condicional": ("preco_unitario",),
    "pedidos": ("valor_total", "valor_frete", "desconto"),
    "itens_pedido": ("preco_custo", "preco_venda", "subtotal"),
}


def remover_colunas_reais_em_memoria(origem: sqlite3.Connection) -> sqlite3.Connection:
    """Ensaio de migração: executa DDL somente em uma nova conexão em memória."""
    copia = sqlite3.connect(":memory:")
    try:
        origem.backup(copia)
        if copia.execute("PRAGMA user_version").fetchone() != (3,):
            raise ValueError("O ensaio requer uma cópia no esquema 3.")
        copia.execute("PRAGMA foreign_keys = ON")
        copia.execute("BEGIN")
        for tabela, campos in COLUNAS_REAIS.items():
            copia.execute(f'DROP TRIGGER "trg_{tabela}_centavos_insert"')
            copia.execute(f'DROP TRIGGER "trg_{tabela}_centavos_update"')
            for campo in campos:
                copia.execute(f'ALTER TABLE "{tabela}" DROP COLUMN "{campo}"')
        if (
            copia.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or copia.execute("PRAGMA foreign_key_check").fetchone() is not None
        ):
            raise sqlite3.DatabaseError("A cópia migrada falhou na validação.")
        copia.execute("PRAGMA user_version = 4")
        copia.commit()
        return copia
    except BaseException:
        copia.close()
        raise


def test_migracao_4_preserva_centavos_sem_recalcular(tmp_path, monkeypatch):
    caminho = tmp_path / "schema3.db"
    banco = DatabaseEsquema3(str(caminho))
    try:
        origem = banco.get_connection()
        with banco.transacao() as cursor:
            cursor.execute(
                "INSERT INTO produtos (nome, preco_custo, preco_venda) "
                "VALUES ('Teste', 1.25, 2.50)"
            )
            cursor.execute(
                "INSERT INTO duplicatas (valor_parcela) VALUES (?)", (1.004999999999,)
            )
            cursor.execute("UPDATE duplicatas SET valor_parcela_centavos = 100")
        assert banco.versao_esquema() == 3
        assert origem.execute(
            "SELECT valor_parcela, valor_parcela_centavos FROM duplicatas"
        ).fetchone() == (1.004999999999, 100)
    finally:
        banco.close_connection()
    banco = DatabaseEsquema4(str(caminho))
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == 4
        assert conn.execute(
            "SELECT valor_parcela_centavos FROM duplicatas"
        ).fetchone() == (100,)
        assert conn.execute(
            "SELECT preco_custo_centavos, preco_venda_centavos FROM produtos"
        ).fetchone() == (125, 250)
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        for tabela, campos in COLUNAS_REAIS.items():
            colunas = {
                coluna[1] for coluna in conn.execute(f'PRAGMA table_info("{tabela}")')
            }
            assert not set(campos) & colunas
            assert {f"{campo}_centavos" for campo in campos} <= colunas
        assert conn.execute(
            "SELECT count(*) FROM sqlite_master WHERE type = 'trigger' "
            "AND name LIKE 'trg_%_centavos_%'"
        ).fetchone() == (0,)
    finally:
        banco.close_connection()
    # O modelo atual lê e grava os centavos depois das demais migrações.
    banco = Database(str(caminho))
    try:
        conn = banco.get_connection()
        monkeypatch.setattr(base_model, "obter_database", lambda: banco)
        monkeypatch.setattr(database_utils, "obter_database", lambda: banco)
        produto = Produto.buscar_por_id(1)
        assert produto is not None
        assert (produto.preco_custo, produto.preco_venda) == (1.25, 2.50)
        assert Produto(nome="Novo", preco_custo=3.01, preco_venda=5.02).salvar()
        assert conn.execute(
            "SELECT preco_custo_centavos, preco_venda_centavos FROM produtos WHERE nome = 'Novo'"
        ).fetchone() == (301, 502)
    finally:
        banco.close_connection()
    (backup,) = (tmp_path / "backups").glob("pre_migracao_v3_para_v4_*.db")
    with sqlite3.connect(backup) as anterior:
        assert anterior.execute("PRAGMA user_version").fetchone() == (3,)
        assert anterior.execute(
            "SELECT valor_parcela, valor_parcela_centavos FROM duplicatas"
        ).fetchone() == (1.004999999999, 100)


def test_migracao_4_reverte_ddl_e_preserva_backup_se_falhar(tmp_path):
    caminho = tmp_path / "schema3.db"
    banco = DatabaseEsquema3(str(caminho))
    conn = banco.get_connection()
    conn.execute(
        "INSERT INTO produtos (nome, preco_custo, preco_venda) VALUES ('Teste', 1, 2)"
    )
    conn.execute('DROP TRIGGER "trg_itens_venda_centavos_update"')
    conn.commit()
    esquema = conn.execute(
        "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type, name"
    ).fetchall()
    banco.close_connection()

    with pytest.raises(MigracaoError, match="versão 4"):
        DatabaseEsquema4(str(caminho))

    with sqlite3.connect(caminho) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (3,)
        assert (
            conn.execute(
                "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type, name"
            ).fetchall()
            == esquema
        )
        assert conn.execute(
            "SELECT preco_custo_centavos, preco_venda_centavos FROM produtos"
        ).fetchone() == (100, 200)
    (backup,) = (tmp_path / "backups").glob("pre_migracao_v3_para_v4_*.db")
    with sqlite3.connect(backup) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (3,)


def test_migracao_4_recusa_centavos_invalidos_sem_remover_dados(tmp_path):
    caminho = tmp_path / "schema3.db"
    banco = DatabaseEsquema3(str(caminho))
    conn = banco.get_connection()
    conn.execute(
        "INSERT INTO produtos (nome, preco_custo, preco_venda) VALUES ('Teste', 1, 2)"
    )
    conn.execute("UPDATE produtos SET preco_custo_centavos = 1.5")
    conn.commit()
    banco.close_connection()

    with pytest.raises(MigracaoError, match="produtos.preco_custo_centavos"):
        DatabaseEsquema4(str(caminho))

    with sqlite3.connect(caminho) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (3,)
        assert conn.execute(
            "SELECT preco_custo, preco_custo_centavos FROM produtos"
        ).fetchone() == (1, 1.5)
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert list((tmp_path / "backups").glob("pre_migracao_v3_para_v4_*.db"))


def test_migracao_inicial_cria_esquema_base_e_aplica_apenas_uma_vez(tmp_path):
    caminho_banco = tmp_path / "novo.db"

    banco = Database(str(caminho_banco))
    try:
        conn = banco.get_connection()
        tabelas = {
            linha[0]
            for linha in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

        assert banco.versao_esquema() == Database.MIGRACOES[-1][0]
        assert {"produtos", "vendas", "duplicatas", "pedidos"} <= tabelas

        banco.migrar()

        assert banco.versao_esquema() == Database.MIGRACOES[-1][0]
    finally:
        banco.close_connection()


def test_migracao_cria_indices_de_consulta_e_e_idempotente(tmp_path):
    banco = DatabaseEsquema4(str(tmp_path / "indices.db"))
    try:
        conn = banco.get_connection()
        indices = {
            linha[0]
            for linha in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        esperados = {
            "idx_vendas_status_data",
            "idx_vendas_cliente_status_data",
            "idx_pedidos_status_data",
            "idx_pedidos_fornecedor_status_data",
            "idx_condicionais_status_data",
            "idx_condicionais_cliente_status_data",
            "idx_duplicatas_status_vencimento",
            "idx_duplicatas_cliente_status_vencimento",
            "idx_duplicatas_venda_status",
            "idx_duplicatas_pagas_cliente_data",
            "idx_duplicatas_pagas_venda",
            "idx_itens_venda_venda",
            "idx_itens_condicional_condicional",
            "idx_itens_pedido_pedido",
        }
        assert esperados <= indices

        conn.executemany(
            "INSERT INTO vendas (status, data_venda) VALUES (?, ?)",
            [
                (
                    "concluida" if indice % 5 == 0 else "pendente",
                    f"2024-01-{indice % 28 + 1:02d}",
                )
                for indice in range(500)
            ],
        )
        plano = conn.execute(
            """
            EXPLAIN QUERY PLAN
            SELECT id FROM vendas
            WHERE status = ? AND data_venda BETWEEN ? AND ?
            """,
            ("concluida", "2024-01-03", "2024-01-05"),
        ).fetchall()
        assert any("idx_vendas_status_data" in linha[3] for linha in plano)

        banco.migrar()
        indices_apos_segunda_execucao = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master "
            "WHERE type = 'index' AND name LIKE 'idx_%'"
        ).fetchone()[0]
        assert indices_apos_segunda_execucao == len(esperados) + 2
    finally:
        banco.close_connection()


def test_migracao_monetaria_cria_centavos_preserva_valores_e_sincroniza_escritas(
    tmp_path,
):
    caminho_banco = tmp_path / "centavos.db"
    banco = DatabaseEsquema3(str(caminho_banco))
    try:
        conn = banco.get_connection()
        conn.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente de teste')")
        conn.execute(
            "INSERT INTO vendas (id, cliente_id, total, desconto) "
            "VALUES (1, 1, 0.1 + 0.2, 1.005)"
        )
        conn.commit()

        assert conn.execute(
            "SELECT total, total_centavos, desconto_centavos FROM vendas WHERE id = 1"
        ).fetchone() == (0.30000000000000004, 30, 101)

        conn.execute(
            "UPDATE vendas SET total = ?, desconto = ? WHERE id = 1",
            (12.345, -1.005),
        )
        conn.commit()
        assert conn.execute(
            "SELECT total_centavos, desconto_centavos FROM vendas WHERE id = 1"
        ).fetchone() == (1235, -101)

        conn.execute(
            "INSERT INTO produtos (nome, preco_custo, preco_venda) VALUES (?, ?, ?)",
            ("Produto de teste", 3.99, 5.5),
        )
        conn.commit()
        assert conn.execute(
            "SELECT preco_custo_centavos, preco_venda_centavos FROM produtos"
        ).fetchone() == (399, 550)

        banco.migrar()
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM sqlite_master "
                "WHERE type = 'trigger' AND name LIKE 'trg_%_centavos_%'"
            ).fetchone()[0]
            == 18
        )
    finally:
        banco.close_connection()

    conexao_legada = sqlite3.connect(caminho_banco)
    try:
        conexao_legada.execute("UPDATE vendas SET total = 7.25 WHERE id = 1")
        conexao_legada.commit()
        assert conexao_legada.execute(
            "SELECT total_centavos FROM vendas WHERE id = 1"
        ).fetchone() == (725,)
    finally:
        conexao_legada.close()


def test_migracao_monetaria_cria_centavos_para_todos_os_campos_do_esquema(tmp_path):
    banco = Database(str(tmp_path / "todos_centavos.db"))
    campos_monetarios = {
        "produtos": {"preco_custo", "preco_venda"},
        "vendas": {"total", "desconto", "valor_entrada", "valor_financiado"},
        "itens_venda": {"preco_unitario", "desconto"},
        "duplicatas": {"valor_parcela"},
        "duplicatas_pagas": {"valor_original", "valor_recebido"},
        "condicionais": {"desconto"},
        "itens_condicional": {"preco_unitario"},
        "pedidos": {"valor_total", "valor_frete", "desconto"},
        "itens_pedido": {"preco_custo", "preco_venda", "subtotal"},
    }

    try:
        conn = banco.get_connection()
        assert sum(map(len, campos_monetarios.values())) == 19
        for tabela, campos in campos_monetarios.items():
            colunas = set(banco._colunas(conn.cursor(), tabela))
            assert {f"{campo}_centavos" for campo in campos} <= colunas
    finally:
        banco.close_connection()


def test_migracao_adiciona_colunas_ausentes_e_preserva_dados_anteriores(tmp_path):
    caminho_banco = tmp_path / "legado.db"
    conn = sqlite3.connect(caminho_banco)
    conn.executescript("""
        CREATE TABLE condicionais (id INTEGER PRIMARY KEY);
        CREATE TABLE produtos (id INTEGER PRIMARY KEY, preco_custo REAL);
        CREATE TABLE itens_pedido (
            id INTEGER PRIMARY KEY,
            preco_custo REAL
        );
        CREATE TABLE vendas (id INTEGER PRIMARY KEY, total REAL);
        CREATE TABLE pedidos (id INTEGER PRIMARY KEY);
        INSERT INTO produtos (id, preco_custo) VALUES (1, 10);
        INSERT INTO itens_pedido (id, preco_custo) VALUES (1, 10);
        INSERT INTO vendas (id, total) VALUES (1, 80);
    """)
    conn.commit()
    conn.close()

    banco = Database(str(caminho_banco))
    try:
        conn = banco.get_connection()

        assert banco.versao_esquema() == Database.MIGRACOES[-1][0]
        assert conn.execute(
            "SELECT preco_venda_centavos FROM itens_pedido WHERE id = 1"
        ).fetchone() == (1300,)
        assert conn.execute(
            "SELECT valor_financiado_centavos FROM vendas WHERE id = 1"
        ).fetchone() == (8000,)

        colunas_condicionais = banco._colunas(conn.cursor(), "condicionais")
        colunas_pedidos = banco._colunas(conn.cursor(), "pedidos")
        assert "desconto_centavos" in colunas_condicionais
        assert "desconto_centavos" in colunas_pedidos
    finally:
        banco.close_connection()

    assert list((tmp_path / "backups").glob("pre_migracao_*.db"))


TABELAS_DEVOLUCAO = {
    "devolucoes",
    "itens_devolucao",
    "devolucao_parcelas",
    "vales_troca",
    "movimentos_vale",
}


def test_migracao_5_cria_tabelas_de_devolucao_e_preserva_dados(tmp_path):
    caminho = tmp_path / "esquema4.db"
    banco = DatabaseEsquema4(str(caminho))
    conn = banco.get_connection()
    conn.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
    conn.execute(
        "INSERT INTO vendas (id, cliente_id, total_centavos) VALUES (42, 7, 1234)"
    )
    conn.commit()
    banco.close_connection()

    banco = Database(str(caminho))
    try:
        conn = banco.get_connection()
        tabelas = {
            linha[0]
            for linha in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert banco.versao_esquema() == Database.MIGRACOES[-1][0]
        assert TABELAS_DEVOLUCAO <= tabelas
        assert conn.execute("SELECT total_centavos FROM vendas").fetchone() == (1234,)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        indices = {
            linha[0]
            for linha in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            )
        }
        assert {"idx_devolucoes_venda", "idx_movimentos_vale_vale"} <= indices
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v4_para_v*.db"))


def _base_com_devolucao(conn):
    conn.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
    conn.execute("INSERT INTO produtos (id, nome) VALUES (1, 'Produto')")
    conn.execute("INSERT INTO vendas (id, cliente_id) VALUES (42, 7)")
    conn.execute(
        "INSERT INTO itens_venda (id, venda_id, produto_id, quantidade) "
        "VALUES (10, 42, 1, 2)"
    )
    conn.execute(
        "INSERT INTO devolucoes (id, venda_id, cliente_id, data_devolucao) "
        "VALUES (1, 42, 7, '2026-12-01')"
    )


def test_parcela_abatida_ainda_pode_ser_recebida_e_removida(tmp_path):
    banco = Database(str(tmp_path / "parcelas.db"))
    try:
        conn = banco.get_connection()
        _base_com_devolucao(conn)
        conn.execute(
            "INSERT INTO duplicatas (id, venda_id, cliente_id, numero_parcela) "
            "VALUES (5, 42, 7, 1)"
        )
        conn.execute(
            """
            INSERT INTO devolucao_parcelas
            (devolucao_id, duplicata_id, numero_parcela,
             valor_anterior_centavos, valor_novo_centavos)
            VALUES (1, 5, 1, 1000, 500)
            """
        )
        conn.execute("DELETE FROM duplicatas WHERE id = 5")
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM devolucao_parcelas").fetchone() == (
            1,
        )
    finally:
        banco.close_connection()


def test_venda_com_item_devolvido_nao_pode_ser_apagada(tmp_path):
    banco = Database(str(tmp_path / "protecao.db"))
    try:
        conn = banco.get_connection()
        _base_com_devolucao(conn)
        conn.execute(
            "INSERT INTO itens_devolucao "
            "(devolucao_id, item_venda_id, produto_id, quantidade) VALUES (1, 10, 1, 1)"
        )
        conn.commit()

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM itens_venda WHERE venda_id = 42")
    finally:
        banco.close_connection()


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO itens_devolucao (devolucao_id, item_venda_id, produto_id, "
        "quantidade) VALUES (1, 10, 1, 0)",
        "INSERT INTO devolucoes (venda_id, cliente_id, data_devolucao, "
        "valor_total_centavos) VALUES (42, 7, '2026-12-01', -1)",
        "INSERT INTO vales_troca (cliente_id, devolucao_id, data_emissao) "
        "VALUES (7, 999, '2026-12-01')",
        "INSERT INTO movimentos_vale (vale_id, tipo, valor_centavos) "
        "VALUES (1, 'saque', 100)",
    ],
)
def test_tabelas_de_devolucao_recusam_dados_invalidos(tmp_path, sql):
    banco = Database(str(tmp_path / "restricoes.db"))
    try:
        conn = banco.get_connection()
        _base_com_devolucao(conn)
        conn.execute(
            "INSERT INTO vales_troca (id, cliente_id, devolucao_id, data_emissao) "
            "VALUES (1, 7, 1, '2026-12-01')"
        )
        conn.commit()

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql)
    finally:
        banco.close_connection()


def test_migracao_6_separa_endereco_da_empresa_sem_alterar_dados(tmp_path):
    caminho = tmp_path / "esquema5.db"
    banco = DatabaseEsquema5(str(caminho))
    conn = banco.get_connection()
    conn.execute(
        "INSERT INTO empresa (id, nome, endereco) VALUES (1, 'LOJA', 'RUA A, 10')"
    )
    conn.commit()
    banco.close_connection()

    banco = DatabaseEsquema6(str(caminho))
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == 6
        colunas = banco._colunas(conn.cursor(), "empresa")
        assert set(COLUNAS_ENDERECO_EMPRESA) <= set(colunas)
        linha = conn.execute(
            "SELECT nome, endereco, logradouro, cidade, cep FROM empresa"
        ).fetchone()
        assert linha == ("LOJA", "RUA A, 10", "", "", "")
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v5_para_v6_*.db"))


def _venda_crediario(
    conn: sqlite3.Connection,
    venda_id: int,
    total: int,
    abertas: list[int],
    pagas: Sequence[tuple[int, int]] = (),
    *,
    entrada: int = 0,
    status: str = "parcelada",
) -> None:
    """Grava venda no crediário com parcelas abertas e recebimentos (original, recebido)."""
    conn.execute(
        "INSERT INTO vendas (id, cliente_id, forma_pagamento, status, total_centavos, "
        "valor_entrada_centavos) VALUES (?, 7, 'Crediario', ?, ?, ?)",
        (venda_id, status, total, entrada),
    )
    for numero, (original, recebido) in enumerate(pagas, start=1):
        conn.execute(
            "INSERT INTO duplicatas_pagas (venda_id, cliente_id, numero_parcela, "
            "valor_original_centavos, valor_recebido_centavos, forma_pagamento) "
            "VALUES (?, 7, ?, ?, ?, 'Pix')",
            (venda_id, numero, original, recebido),
        )
    for numero, valor in enumerate(abertas, start=len(pagas) + 1):
        conn.execute(
            "INSERT INTO duplicatas (venda_id, cliente_id, numero_parcela, status, "
            "valor_parcela_centavos, data_vencimento) "
            "VALUES (?, 7, ?, 'aberto', ?, '2026-01-01')",
            (venda_id, numero, valor),
        )


def _abertas(conn: sqlite3.Connection, venda_id: int) -> list[int]:
    return [
        linha[0]
        for linha in conn.execute(
            "SELECT valor_parcela_centavos FROM duplicatas WHERE venda_id = ? "
            "ORDER BY numero_parcela",
            (venda_id,),
        )
    ]


def _recebidos(conn: sqlite3.Connection, venda_id: int) -> list[int]:
    return [
        linha[0]
        for linha in conn.execute(
            "SELECT valor_recebido_centavos FROM duplicatas_pagas WHERE venda_id = ? "
            "ORDER BY numero_parcela",
            (venda_id,),
        )
    ]


def test_migracao_7_corrige_saldos_divergentes_do_crediario(tmp_path):
    caminho = tmp_path / "esquema6.db"
    banco = DatabaseEsquema6(str(caminho))
    conn = banco.get_connection()
    conn.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
    # Centavos de arredondamento, a menos e a mais, com e sem recebimento.
    _venda_crediario(conn, 1, 28000, [9333, 9333, 9333])
    _venda_crediario(conn, 2, 30332, [2333] * 11 + [2335, 2336])
    _venda_crediario(conn, 3, 55790, [13948] * 3, [(13948, 13947)])
    _venda_crediario(conn, 4, 30000, [9999, 10000], entrada=10000)
    # Recebido acima do total, sem parcelas em aberto.
    _venda_crediario(conn, 5, 14000, [], [(7000, 15992), (7000, 7000)])
    # Venda correta.
    _venda_crediario(conn, 6, 30000, [10000, 10000], [(10000, 10000)])
    conn.commit()
    banco.close_connection()

    banco = DatabaseEsquema7(str(caminho))
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == 7
        assert _abertas(conn, 1) == [9333, 9333, 9334]
        assert _abertas(conn, 2) == [2333] * 11 + [2335, 2334]
        assert _abertas(conn, 3) == [13948, 13948, 13947]
        assert _abertas(conn, 4) == [9999, 10001]
        assert _recebidos(conn, 5) == [7000, 7000]
        assert _abertas(conn, 6) == [10000, 10000]
        assert _recebidos(conn, 6) == [10000]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v6_para_v7_*.db"))


def test_migracao_7_nao_altera_casos_fora_da_regra(tmp_path):
    caminho = tmp_path / "esquema6.db"
    banco = DatabaseEsquema6(str(caminho))
    conn = banco.get_connection()
    conn.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Cliente')")
    conn.execute("INSERT INTO produtos (id, nome) VALUES (1, 'Produto')")
    # Diferença acima do limite com parcela em aberto.
    _venda_crediario(conn, 1, 28000, [9333, 9333, 9340])
    # Venda cancelada.
    _venda_crediario(conn, 2, 28000, [9333, 9333, 9333], status="cancelada")
    # Venda com devolução.
    _venda_crediario(conn, 3, 28000, [9333, 9333, 9333])
    conn.execute(
        "INSERT INTO devolucoes (venda_id, cliente_id, data_devolucao) "
        "VALUES (3, 7, '2026-12-01')"
    )
    # Recebido a menos, sem parcela em aberto.
    _venda_crediario(conn, 4, 14000, [], [(7000, 6999), (7000, 7000)])
    # Excedente que não vem de recebimento acima do original.
    _venda_crediario(conn, 5, 14000, [], [(7000, 7000), (7000, 7000)], entrada=500)
    # Parcela que absorveria a diferença ficaria sem valor.
    _venda_crediario(conn, 6, 9999, [10000, 1])
    # Parcela em estado legado.
    _venda_crediario(conn, 7, 28000, [9333, 9333, 9333])
    conn.execute(
        "UPDATE duplicatas SET status = 'pago' "
        "WHERE venda_id = 7 AND numero_parcela = 1"
    )
    conn.commit()
    banco.close_connection()

    banco = DatabaseEsquema7(str(caminho))
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == 7
        assert _abertas(conn, 1) == [9333, 9333, 9340]
        assert _abertas(conn, 2) == [9333, 9333, 9333]
        assert _abertas(conn, 3) == [9333, 9333, 9333]
        assert _recebidos(conn, 4) == [6999, 7000]
        assert _recebidos(conn, 5) == [7000, 7000]
        assert _abertas(conn, 6) == [10000, 1]
        assert _abertas(conn, 7) == [9333, 9333, 9333]
    finally:
        banco.close_connection()


def test_migracao_8_cria_cores_e_tamanhos_com_os_valores_dos_produtos(tmp_path):
    caminho = tmp_path / "esquema7.db"
    banco = DatabaseEsquema7(str(caminho))
    conn = banco.get_connection()
    conn.executemany(
        "INSERT INTO produtos (nome, cor, tamanho, ativo) VALUES (?, ?, ?, ?)",
        [
            ("CAMISA", "AZUL", "M", 1),
            ("BLUSA", "azul ", "GG", 1),
            ("SAIA", "verde  claro", "", 0),
            ("CALÇA", None, None, 1),
        ],
    )
    conn.commit()
    banco.close_connection()

    banco = DatabaseEsquema8(str(caminho))
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == 8
        cores = [n for (n,) in conn.execute("SELECT nome FROM cores ORDER BY nome")]
        tamanhos = [
            n for (n,) in conn.execute("SELECT nome FROM tamanhos ORDER BY nome")
        ]
        assert cores == ["AZUL", "VERDE CLARO"]
        assert tamanhos == ["GG", "M"]
        # Os produtos não são alterados.
        assert conn.execute(
            "SELECT cor FROM produtos WHERE nome = 'BLUSA'"
        ).fetchone() == ("azul ",)
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v7_para_v8_*.db"))
