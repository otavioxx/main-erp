"""Grupo, subgrupo e coleção dos produtos: migração, cadastro, filtros e relatório."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from auxiliares import textos_pdf
from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.core.exceptions import DadoInvalido
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model, opcao_produto
from mainerp.data.models.opcao_produto import CLASSIFICACOES, Colecao, Grupo, Subgrupo
from mainerp.data.models.produto import Produto
from mainerp.reports.print_produto import (
    buscar_dados_relatorio_produtos,
    desenhar_relatorio_produtos,
)
from mainerp.ui.dialogs.opcoes_produto_dialog import OpcoesProdutoDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.dialogs.relatorio_produto_dialog import RelatorioProdutoDialog
from mainerp.ui.views.produto_view import ProdutoView


class DatabaseEsquema9(Database):
    MIGRACOES = Database.MIGRACOES[:9]


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "classificacao.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(opcao_produto, "obter_database", lambda: database)
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: None))
    monkeypatch.setattr(Produto, "campos_obrigatorios", staticmethod(lambda: ()))
    yield database
    database.close_connection()


def _salvar(nome: str, grupo: str = "", subgrupo: str = "", colecao: str = "") -> int:
    produto = Produto(
        nome=nome,
        preco_custo=10,
        preco_venda=20,
        grupo=grupo,
        subgrupo=subgrupo,
        colecao=colecao,
    )
    produto.salvar()
    assert produto.id is not None
    return produto.id


def _classificacao(produto_id: int | None) -> tuple[str, str, str]:
    produto = Produto.buscar_por_id(produto_id)
    assert produto is not None
    return produto.grupo, produto.subgrupo, produto.colecao


def test_migracao_10_preserva_os_produtos(tmp_path: Path) -> None:
    caminho = str(tmp_path / "esquema9.db")
    banco = DatabaseEsquema9(caminho)
    conn = banco.get_connection()
    conn.execute("INSERT INTO produtos (nome, cor, ea) VALUES ('CAMISA', 'AZUL', '1')")
    conn.commit()
    antes = conn.execute("SELECT * FROM produtos").fetchall()
    banco.close_connection()

    banco = Database(caminho)
    try:
        conn = banco.get_connection()
        assert banco.versao_esquema() >= 10
        depois = conn.execute("SELECT * FROM produtos").fetchall()
        assert [linha[: len(antes[0])] for linha in depois] == antes
        assert conn.execute(
            "SELECT grupo, subgrupo, colecao FROM produtos"
        ).fetchall() == [(None, None, None)]
        for tabela in ("grupos", "subgrupos", "colecoes"):
            assert conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone() == (0,)
    finally:
        banco.close_connection()
    assert list((tmp_path / "backups").glob("pre_migracao_v9_*.db"))


def test_grava_e_altera_cada_campo_sem_depender_dos_outros(banco: Database) -> None:
    produto_id = _salvar("CAMISA", subgrupo="POLO")
    assert _classificacao(produto_id) == ("", "POLO", "")
    produto = Produto.buscar_por_id(produto_id)
    assert produto is not None
    produto.subgrupo, produto.colecao = "", "VERÃO"
    produto.salvar()
    assert _classificacao(produto_id) == ("", "", "VERÃO")


def test_listas_seguem_as_regras_de_cor_e_tamanho(banco: Database) -> None:
    for modelo in CLASSIFICACOES:
        assert modelo.adicionar(" verão  26 ") == "VERÃO 26"
    _salvar("CAMISA", colecao="VERÃO 26")
    with pytest.raises(DadoInvalido, match="A coleção VERÃO 26 está em uso") as erro:
        Colecao.excluir_nome("VERÃO 26")
    assert str(erro.value).endswith("excluída.")
    Grupo.excluir_nome("VERÃO 26")
    assert (Grupo.listar(), Subgrupo.listar()) == ([], ["VERÃO 26"])


def test_textos_da_janela_de_colecoes(banco: Database, app: QApplication) -> None:
    janela = OpcoesProdutoDialog(Colecao)
    try:
        assert janela.windowTitle() == "Coleções"
        assert janela.btn_novo.text() == "Nova coleção"
    finally:
        janela.deleteLater()


def test_cadastro_em_lote_grava_e_repete_a_classificacao(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    avisos: list[object] = []
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args))
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: avisos.append(args))
    Grupo.adicionar("ROUPAS")
    Colecao.adicionar("INVERNO")
    dialogo = ProdutoDialog()
    try:
        dialogo.cadastro_lote_checkbox.setChecked(True)
        dialogo.nome_edit.setText("CAMISA")
        dialogo.preco_venda_spin.setValue(20)
        dialogo.classificacao_combos["grupo"].setCurrentText("ROUPAS")
        dialogo.classificacao_combos["colecao"].setCurrentText("INVERNO")
        dialogo._salvar_produto()
        dialogo._salvar_produto()
    finally:
        dialogo.deleteLater()
    assert not avisos
    assert [_classificacao(p.id) for p in Produto.buscar_todos()] == [
        ("ROUPAS", "", "INVERNO")
    ] * 2


def test_editar_sem_mudar_mantem_produto_antigo(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Produto anterior à migração (campos nulos) e nome já fora da lista."""
    monkeypatch.setattr(Produto, "salvar", lambda self: None)
    produto = Produto(id=5, nome="CAMISA", subgrupo="POLO")
    for coluna in ("grupo", "colecao"):
        setattr(produto, coluna, None)
    dialogo = ProdutoDialog(produto)
    try:
        dialogo._salvar_produto()
    finally:
        dialogo.deleteLater()
    assert (produto.grupo or "", produto.subgrupo, produto.colecao or "") == (
        "",
        "POLO",
        "",
    )


def _nomes(view: ProdutoView) -> list[str]:
    itens = [
        view.tabela_produtos.item(linha, 1)
        for linha in range(view.tabela_produtos.rowCount())
    ]
    return [item.text() for item in itens if item is not None]


def test_filtros_da_tela_so_aparecem_com_valores(
    banco: Database, app: QApplication
) -> None:
    _salvar("SAIA")
    view = ProdutoView()
    try:
        assert all(c.isHidden() for _, c in view.filtros_classificacao.values())
        view.resize(1100, 600)
        view.show()
        app.processEvents()
        topo_sem_filtros = view.tabela_produtos.mapTo(view, QPoint(0, 0)).y()

        _salvar("BLUSA", grupo="ROUPAS", colecao="VERÃO")
        _salvar("CAMISA", grupo="ROUPAS", colecao="INVERNO")
        view.carregar_dados()
        app.processEvents()
        topo = view.tabela_produtos.mapTo(view, QPoint(0, 0)).y()
        assert topo > topo_sem_filtros  # a segunda linha só ocupa espaço agora
        _, grupo = view.filtros_classificacao["grupo"]
        _, subgrupo = view.filtros_classificacao["subgrupo"]
        _, colecao = view.filtros_classificacao["colecao"]
        assert subgrupo.isHidden() and not grupo.isHidden()
        assert (grupo.itemText(0), colecao.itemText(0)) == ("Todos", "Todas")

        grupo.setCurrentText("ROUPAS")
        assert _nomes(view) == ["BLUSA", "CAMISA"]
        colecao.setCurrentText("VERÃO")
        assert _nomes(view) == ["BLUSA"]
        assert view.btn_limpar.isEnabled()
        view.btn_limpar.click()
        assert _nomes(view) == ["BLUSA", "CAMISA", "SAIA"]
        assert not view.btn_limpar.isEnabled()
    finally:
        view.close()
        view.deleteLater()


def test_relatorio_filtra_e_mostra_a_classificacao(
    banco: Database, app: QApplication, tmp_path: Path
) -> None:
    _salvar("SAIA")
    sem_valores = RelatorioProdutoDialog()
    assert sem_valores.classificacao_combos == {}
    sem_valores.deleteLater()

    _salvar("BLUSA", grupo="ROUPAS", colecao="VERÃO")
    _salvar("CAMISA", grupo="ROUPAS", colecao="INVERNO")
    dialogo = RelatorioProdutoDialog()
    try:
        assert list(dialogo.classificacao_combos) == ["grupo", "colecao"]
        assert "grupo" not in dialogo.get_filtros()
        dialogo.classificacao_combos["colecao"].setCurrentText("VERÃO")
        filtros = dialogo.get_filtros()
    finally:
        dialogo.deleteLater()

    dados = buscar_dados_relatorio_produtos(filtros)
    assert [produto.nome for produto in dados.produtos] == ["BLUSA"]
    assert dados.classificacao == (("Coleção", "VERÃO"),)
    texto = textos_pdf(desenhar_relatorio_produtos(dados, tmp_path / "p.pdf"))[0]
    assert "VERÃO" in texto and "CAMISA" not in texto
