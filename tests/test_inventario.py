"""Inventário de estoque: contagem salva, diferenças e encerramento."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from mainerp.core.exceptions import DadoInvalido, ErroERP
from mainerp.data.database import Database
from mainerp.data.models.inventario import Inventario
from mainerp.data.models.movimentacao_estoque import (
    AJUSTE_CONTAGEM,
    MovimentacaoEstoque,
)
from mainerp.data.models.produto import Produto


class DatabaseEsquema12(Database):
    MIGRACOES = Database.MIGRACOES[:12]


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    """Três produtos com 5, 4 e 3 peças; 2 do primeiro estão em condicional."""
    database = Database(str(tmp_path / "inventario.db"))
    for modulo in ("mainerp.data.database_utils", "mainerp.data.models.base_model"):
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: database)
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: False)
    )
    with database.transacao() as cursor:
        cursor.executemany(
            "INSERT INTO produtos (id, nome, estoque, ea) VALUES (?, ?, ?, ?)",
            [
                (1, "CALCA", 5, "2000000000015"),
                (2, "BLUSA", 4, "2000000000022"),
                (3, "SAIA", 3, "2000000000039"),
            ],
        )
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'MARIA')")
        cursor.execute(
            "INSERT INTO condicionais (id, cliente_id, data_condicional, status) "
            "VALUES (1, 1, '2026-12-01', 'ativa')"
        )
        cursor.execute(
            "INSERT INTO itens_condicional (condicional_id, produto_id, quantidade, "
            "preco_unitario_centavos) VALUES (1, 1, 2, 1000)"
        )
    yield database
    database.close_connection()


def _estoques(banco: Database) -> list[int]:
    linhas = banco.get_connection().execute("SELECT estoque FROM produtos ORDER BY id")
    return [estoque for (estoque,) in linhas]


def _mover(banco: Database, produto_id: int, tipo: str, quantidade: int) -> None:
    with banco.transacao() as cursor:
        MovimentacaoEstoque.registrar(cursor, produto_id, tipo, quantidade, "TESTE")


def test_migracao_13_so_acrescenta_tabelas_vazias(tmp_path: Path) -> None:
    caminho = str(tmp_path / "esquema12.db")
    banco = DatabaseEsquema12(caminho)
    conn = banco.get_connection()
    conn.execute("INSERT INTO produtos (nome, estoque) VALUES ('CAMISA', 7)")
    conn.commit()
    antes = conn.execute("SELECT * FROM produtos").fetchall()
    banco.close_connection()

    banco = Database(caminho)
    try:
        assert banco.versao_esquema() >= 13
        conn = banco.get_connection()
        assert conn.execute("SELECT * FROM produtos").fetchall() == antes
        for tabela in ("inventarios", "inventario_itens"):
            assert conn.execute(f"SELECT * FROM {tabela}").fetchall() == []
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v12_*.db"))


def test_diferenca_considera_as_pecas_em_condicional(banco: Database) -> None:
    inventario = Inventario.abrir("Todos", [1, 2, 3])
    Inventario.contar(inventario, 1, 3)
    Inventario.contar(inventario, 2, 6)

    itens = Inventario.itens(inventario)
    assert [(i.contado, i.em_condicional, i.estoque, i.diferenca) for i in itens] == [
        (3, 2, 5, 0),
        (6, 0, 4, 2),
        (None, 0, 3, None),
    ]
    # Nada muda até finalizar; o não contado fica com estoque 0.
    assert _estoques(banco) == [5, 4, 3]
    assert Inventario.finalizar(inventario) == 2
    assert _estoques(banco) == [5, 6, 0]
    movimentacoes = MovimentacaoEstoque.listar_periodo(None, None)
    assert [(m.produto_id, m.tipo, m.quantidade) for m in movimentacoes] == [
        (3, "SC", -3),
        (2, "EC", 2),
    ]
    assert {m.origem for m in movimentacoes} == {f"Inventário nº {inventario}"}
    zerado = Inventario.itens(inventario)[2]
    assert (zerado.contado, zerado.estoque, zerado.diferenca) == (None, 3, -3)

    (resumo,) = Inventario.listar()
    assert (resumo.status, resumo.produtos, resumo.contados) == ("finalizado", 3, 2)
    assert (resumo.sobras, resumo.faltas) == (2, 3)
    assert resumo.encerrado_em


def test_nao_contado_guarda_so_as_pecas_em_condicional(banco: Database) -> None:
    inventario = Inventario.abrir("Parte", [1, 2])
    Inventario.contar(inventario, 2, 4)
    # Venda e ajuste durante o inventário: vale o estoque do encerramento.
    _mover(banco, 1, "SV", -1)
    MovimentacaoEstoque.ajustar(1, AJUSTE_CONTAGEM, 3, "CONFERIDO")
    assert Inventario.finalizar(inventario) == 1
    # O produto 3 não faz parte do inventário e não muda.
    assert _estoques(banco) == [2, 4, 3]


def test_vendas_depois_da_contagem_continuam_valendo(banco: Database) -> None:
    inventario = Inventario.abrir("Todos", [2])
    Inventario.contar(inventario, 2, 3)
    _mover(banco, 2, "SV", -2)
    Inventario.finalizar(inventario)
    # Havia 3 na loja e 2 foram vendidas depois.
    assert _estoques(banco)[1] == 1


def test_leituras_somam_e_pedem_recontagem_se_o_estoque_mudar(banco: Database) -> None:
    inventario = Inventario.abrir("Todos", [2])
    assert Inventario.contar(inventario, 2, 1, somar=True) == 1
    assert Inventario.contar(inventario, 2, 1, somar=True) == 2
    _mover(banco, 2, "SV", -1)
    with pytest.raises(DadoInvalido, match="mudou depois de 2 peça"):
        Inventario.contar(inventario, 2, 1, somar=True)

    # Informar o total recomeça com o estoque de agora.
    assert Inventario.contar(inventario, 2, 3) == 3
    assert Inventario.itens(inventario)[0].diferenca == 0


def test_ajuste_depois_da_contagem_nao_e_lancado_em_dobro(banco: Database) -> None:
    inventario = Inventario.abrir("Todos", [2, 3])
    Inventario.contar(inventario, 2, 3)
    Inventario.contar(inventario, 3, 1)
    MovimentacaoEstoque.ajustar(3, AJUSTE_CONTAGEM, 1, "CONFERIDO")
    with pytest.raises(DadoInvalido, match="3 - SAIA foi ajustado"):
        Inventario.finalizar(inventario)
    # A recusa desfaz tudo, inclusive o que já tinha sido lançado.
    assert _estoques(banco) == [5, 4, 1]
    assert Inventario.listar()[0].status == "aberto"

    Inventario.contar(inventario, 3, 1)
    assert Inventario.finalizar(inventario) == 1
    assert _estoques(banco) == [5, 3, 1]


def test_recusa_diferenca_que_deixaria_o_estoque_negativo(banco: Database) -> None:
    inventario = Inventario.abrir("Todos", [2])
    Inventario.contar(inventario, 2, 0)
    _mover(banco, 2, "SV", -1)
    with pytest.raises(DadoInvalido, match="Produto 2 - BLUSA"):
        Inventario.finalizar(inventario)
    assert _estoques(banco)[1] == 3


def test_produto_de_fora_entra_e_a_contagem_pode_ser_limpa(banco: Database) -> None:
    inventario = Inventario.abrir("Grupo X", [1])
    Inventario.contar(inventario, 3, 2)
    assert [i.produto_id for i in Inventario.itens(inventario)] == [1, 3]
    Inventario.limpar_contagem(inventario, 3)
    assert Inventario.itens(inventario)[1].contado is None
    with pytest.raises(DadoInvalido, match="Nenhum produto foi contado"):
        Inventario.finalizar(inventario)


def test_um_aberto_por_vez_e_encerrado_nao_muda(banco: Database) -> None:
    with pytest.raises(DadoInvalido):
        Inventario.abrir("Vazio", [])
    primeiro = Inventario.abrir("Todos", [1, 2])
    with pytest.raises(ErroERP, match="está aberto"):
        Inventario.abrir("Outro", [3])

    Inventario.contar(primeiro, 2, 0)
    Inventario.cancelar(primeiro)
    assert _estoques(banco) == [5, 4, 3]
    for acao in (
        lambda: Inventario.contar(primeiro, 1, 1),
        lambda: Inventario.limpar_contagem(primeiro, 2),
        lambda: Inventario.finalizar(primeiro),
        lambda: Inventario.cancelar(primeiro),
    ):
        with pytest.raises(ErroERP, match="já foi encerrado"):
            acao()
    segundo = Inventario.abrir("Outro", [3])
    assert [r.id for r in Inventario.listar()] == [segundo, primeiro]
