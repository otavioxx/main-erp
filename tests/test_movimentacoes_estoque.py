"""Movimentações de estoque: registro em cada operação, ajuste e telas."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.core.exceptions import DadoInvalido
from mainerp.data.database import Database
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.movimentacao_estoque import (
    AJUSTE_CONTAGEM,
    AJUSTE_ENTRADA,
    AJUSTE_SAIDA,
    MovimentacaoEstoque,
)
from mainerp.data.models.produto import Produto
from mainerp.data.models.venda import Venda
from mainerp.domain.utils.pedido_utils import PedidoUtils
from mainerp.ui.dialogs import produto_dialog
from mainerp.ui.dialogs.ajuste_estoque_dialog import AjusteEstoqueDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog

MODULOS = (
    "mainerp.data.database_utils",
    "mainerp.data.models.base_model",
    "mainerp.data.models.cliente",
    "mainerp.data.models.condicional",
    "mainerp.data.models.devolucao",
    "mainerp.data.models.duplicata",
    "mainerp.data.models.opcao_produto",
    "mainerp.data.models.vale_troca",
    "mainerp.data.models.venda",
)
ITEM = {"id": 1, "nome": "CAMISA", "quantidade": 2, "preco": 10.0, "subtotal": 20.0}


class DatabaseEsquema10(Database):
    MIGRACOES = Database.MIGRACOES[:10]


class DatabaseEsquema11(Database):
    MIGRACOES = Database.MIGRACOES[:11]


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "movimentacoes.db"))
    for modulo in MODULOS:
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: database)
    _permitir_negativo(monkeypatch, False)
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: None))
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'MARIA')")
        cursor.execute(
            "INSERT INTO produtos (id, nome, preco_custo_centavos, "
            "preco_venda_centavos, estoque, ea) VALUES (1, 'CAMISA', 500, 1000, 5, "
            "'2000000000015')"
        )
    yield database
    database.close_connection()


def _permitir_negativo(monkeypatch: pytest.MonkeyPatch, permitir: bool) -> None:
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: permitir)
    )


def _movimentos() -> list[tuple[str, int, int, str]]:
    """Da mais antiga para a mais recente, sem a data."""
    return [
        (m.tipo, m.quantidade, m.saldo, m.origem)
        for m in reversed(MovimentacaoEstoque.listar(1))
    ]


def _estoque(banco: Database) -> int:
    conn = banco.get_connection()
    return conn.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone()[0]


def _vender() -> Venda:
    venda = Venda(cliente_id=1, total=20.0, forma_pagamento="dinheiro")
    venda.registrar([ITEM])
    return venda


def test_migracao_11_cria_a_tabela_vazia_sem_mudar_o_estoque(tmp_path: Path) -> None:
    caminho = str(tmp_path / "esquema10.db")
    banco = DatabaseEsquema10(caminho)
    conn = banco.get_connection()
    conn.execute("INSERT INTO produtos (nome, estoque) VALUES ('CAMISA', 7)")
    conn.commit()
    antes = conn.execute("SELECT * FROM produtos").fetchall()
    banco.close_connection()

    banco = DatabaseEsquema11(caminho)
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() == 11
        assert conn.execute("SELECT * FROM produtos").fetchall() == antes
        assert conn.execute(
            "SELECT COUNT(*) FROM movimentacoes_estoque"
        ).fetchone() == (0,)
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v10_*.db"))


def test_venda_cancelada_e_excluida(banco: Database) -> None:
    primeira = _vender()
    primeira.cancelar()
    segunda = _vender()
    codigo = segunda.id
    segunda.excluir()
    assert _movimentos() == [
        ("SV", -2, 3, f"Venda {primeira.id}"),
        ("EV", 2, 5, f"Venda {primeira.id} cancelada"),
        ("SV", -2, 3, f"Venda {codigo}"),
        ("EV", 2, 5, f"Venda {codigo} excluída"),
    ]
    assert _estoque(banco) == 5


def test_pedido_recebido(banco: Database) -> None:
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO fornecedores (id, nome) VALUES (1, 'MALHARIA')")
        cursor.execute(
            "INSERT INTO pedidos (id, fornecedor_id, data_pedido, status) "
            "VALUES (87, 1, '2026-12-01', 'pendente')"
        )
        cursor.execute(
            "INSERT INTO itens_pedido (pedido_id, produto_id, quantidade) "
            "VALUES (87, 1, 12)"
        )
    assert PedidoUtils.receber_pedido(87)
    assert _movimentos() == [("EP", 12, 17, "Pedido 87")]
    assert _estoque(banco) == 17


def test_devolucao(banco: Database) -> None:
    venda = _vender()
    assert venda.id is not None
    (item_id,) = banco.get_connection().execute("SELECT id FROM itens_venda").fetchone()
    devolucao_id = Devolucao.registrar(venda.id, {item_id: 1}, "Dinheiro")
    assert _movimentos()[-1] == ("ED", 1, 4, f"Devolução {devolucao_id}")
    assert _estoque(banco) == 4


def test_venda_acima_do_estoque_nao_deixa_movimentacao(banco: Database) -> None:
    venda = Venda(cliente_id=1, total=60.0, forma_pagamento="dinheiro")
    with pytest.raises(ValueError, match="Permitir estoque negativo"):
        venda.registrar([{**ITEM, "quantidade": 6, "subtotal": 60.0}])
    assert (_movimentos(), _estoque(banco)) == ([], 5)
    assert banco.get_connection().execute("SELECT COUNT(*) FROM vendas").fetchone() == (
        0,
    )


def test_falha_no_registro_desfaz_a_mudanca_do_estoque(banco: Database) -> None:
    with banco.transacao() as cursor:
        cursor.execute(
            "CREATE TRIGGER falhar BEFORE INSERT ON movimentacoes_estoque "
            "BEGIN SELECT RAISE(ABORT, 'falha simulada'); END"
        )
    with pytest.raises(sqlite3.Error, match="falha simulada"):
        MovimentacaoEstoque.ajustar(1, AJUSTE_ENTRADA, 1, "TESTE")
    assert _estoque(banco) == 5


def test_produto_inexistente_devolve_none(banco: Database) -> None:
    with banco.transacao() as cursor:
        assert MovimentacaoEstoque.registrar(cursor, 99, "EP", 1, "Pedido 1") is None


def test_ajustes(banco: Database) -> None:
    assert (
        MovimentacaoEstoque.ajustar(1, AJUSTE_ENTRADA, 3, " ACHADO  NO DEPÓSITO") == 8
    )
    assert MovimentacaoEstoque.ajustar(1, AJUSTE_SAIDA, 1, "DEFEITO") == 7
    assert MovimentacaoEstoque.ajustar(1, AJUSTE_CONTAGEM, 10, "MENSAL") == 10
    assert MovimentacaoEstoque.ajustar(1, AJUSTE_CONTAGEM, 0, "MENSAL") == 0
    assert _movimentos() == [
        ("EM", 3, 8, "Ajuste: ACHADO NO DEPÓSITO"),
        ("SM", -1, 7, "Ajuste: DEFEITO"),
        ("EC", 3, 10, "Contagem: MENSAL"),
        ("SC", -10, 0, "Contagem: MENSAL"),
    ]


@pytest.mark.parametrize(
    ("ajuste", "quantidade", "motivo", "campo", "mensagem"),
    [
        (AJUSTE_ENTRADA, 0, "X", "quantidade", "maior que zero"),
        (AJUSTE_SAIDA, 0, "X", "quantidade", "maior que zero"),
        (AJUSTE_CONTAGEM, 5, "X", "quantidade", "O estoque já é 5"),
        (AJUSTE_ENTRADA, 1, "  ", "motivo", "Informe o motivo"),
        (AJUSTE_SAIDA, 6, "X", "quantidade", "Permitir estoque negativo"),
    ],
)
def test_ajuste_recusado_nao_grava(
    banco: Database,
    ajuste: str,
    quantidade: int,
    motivo: str,
    campo: str,
    mensagem: str,
) -> None:
    with pytest.raises(DadoInvalido, match=mensagem) as erro:
        MovimentacaoEstoque.ajustar(1, ajuste, quantidade, motivo)
    assert erro.value.campo == campo
    assert (_movimentos(), _estoque(banco)) == ([], 5)


def test_estoque_negativo_com_a_opcao_e_entrada_parcial_sem_ela(
    banco: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    _permitir_negativo(monkeypatch, True)
    assert MovimentacaoEstoque.ajustar(1, AJUSTE_SAIDA, 8, "X") == -3
    _permitir_negativo(monkeypatch, False)
    assert MovimentacaoEstoque.ajustar(1, AJUSTE_ENTRADA, 2, "X") == -1
    with pytest.raises(DadoInvalido):
        MovimentacaoEstoque.ajustar(1, AJUSTE_SAIDA, 1, "X")


def test_salvar_o_cadastro_nao_muda_o_estoque(banco: Database) -> None:
    """Um cadastro aberto com estoque desatualizado não desfaz uma movimentação."""
    produto = Produto.buscar_por_id(1)
    assert produto is not None
    MovimentacaoEstoque.ajustar(1, AJUSTE_SAIDA, 1, "DEFEITO")
    produto.nome = "CAMISA AZUL"
    produto.salvar()
    assert _estoque(banco) == 4


# ---------- Telas ----------


@pytest.fixture
def avisos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    mensagens: list[str] = []
    for tipo in ("warning", "critical"):
        monkeypatch.setattr(QMessageBox, tipo, lambda *a: mensagens.append(a[2]))
    return mensagens


def test_janela_de_ajuste(
    banco: Database, app: QApplication, avisos: list[str]
) -> None:
    produto = Produto.buscar_por_id(1)
    assert produto is not None
    janela = AjusteEstoqueDialog(produto)
    try:
        assert janela.resultado_label.text() == "Estoque: 5 → 5"
        janela.opcoes[AJUSTE_SAIDA].setChecked(True)
        janela.quantidade_spin.setValue(2)
        assert janela.rotulo_quantidade.text() == "Quantidade que sai*:"
        assert janela.resultado_label.text() == (
            "Estoque: 5 → 3   (SM, saída manual: -2)"
        )
        janela.opcoes[AJUSTE_CONTAGEM].setChecked(True)
        assert janela.resultado_label.text() == (
            "Estoque: 5 → 2   (SC, saída por contagem: -3)"
        )
        janela.btn_ajustar.click()
        assert avisos == ["Informe o motivo do ajuste."]
        assert janela.novo_estoque is None

        janela.motivo_edit.setText("mensal")
        janela.btn_ajustar.click()
        assert janela.novo_estoque == 2
        assert _movimentos() == [("SC", -3, 2, "Contagem: MENSAL")]
    finally:
        janela.deleteLater()


def test_cadastro_mostra_movimentacoes_e_o_novo_estoque(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialogo = ProdutoDialog(Produto.buscar_por_id(1))
    tabela = dialogo.tabela_movimentacoes

    def exec_simulado(janela: AjusteEstoqueDialog) -> int:
        janela.novo_estoque = MovimentacaoEstoque.ajustar(1, AJUSTE_SAIDA, 1, "DEFEITO")
        return 1

    monkeypatch.setattr(produto_dialog.AjusteEstoqueDialog, "exec", exec_simulado)
    try:
        assert tabela.isHidden() and not dialogo.sem_movimentacoes_label.isHidden()
        assert not dialogo.estoque_edit.isEnabled()
        assert dialogo.estoque_edit.text() == "5"
        assert not dialogo.dados_alterados

        _vender()
        dialogo.btn_ajustar_estoque.click()
        assert dialogo.estoque_edit.text() == "2"
        assert dialogo.dados_alterados
        assert not tabela.isHidden() and dialogo.sem_movimentacoes_label.isHidden()
        linhas = []
        for linha in range(tabela.rowCount()):
            itens = [tabela.item(linha, coluna) for coluna in range(1, 5)]
            linhas.append([item.text() for item in itens if item is not None])
        assert linhas == [
            ["SM", "-1", "2", "Ajuste: DEFEITO"],
            ["SV", "-2", "3", "Venda 1"],
        ]
        tipo = tabela.item(0, 1)
        assert tipo is not None and tipo.toolTip() == "Saída manual"
    finally:
        dialogo.deleteLater()


def test_campo_recusado_volta_para_a_aba_produto(
    banco: Database, app: QApplication, avisos: list[str]
) -> None:
    dialogo = ProdutoDialog(Produto.buscar_por_id(1))
    dialogo.show()
    try:
        assert dialogo.focusWidget() is dialogo.nome_edit
        dialogo.nome_edit.clear()
        dialogo.abas.setCurrentIndex(1)
        dialogo._salvar_produto()
        assert avisos == ["O nome do produto é obrigatório!"]
        assert dialogo.abas.currentIndex() == 0
        assert dialogo.focusWidget() is dialogo.nome_edit
    finally:
        dialogo.close()
        dialogo.deleteLater()


def test_produto_novo_nao_tem_estoque_nem_abas(
    banco: Database, app: QApplication
) -> None:
    dialogo = ProdutoDialog()
    try:
        assert not hasattr(dialogo, "abas")
        assert not hasattr(dialogo, "btn_ajustar_estoque")
    finally:
        dialogo.deleteLater()
