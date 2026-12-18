"""Listas de cores e tamanhos do cadastro de produtos e a janela que as gerencia."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QTableWidget,
)

from mainerp.core.exceptions import DadoInvalido
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model, opcao_produto
from mainerp.data.models.opcao_produto import CLASSIFICACOES, Cor, OpcaoProduto, Tamanho
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs import opcoes_produto_dialog, produto_dialog
from mainerp.ui.dialogs.opcoes_produto_dialog import OpcoesProdutoDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "opcoes.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(opcao_produto, "obter_database", lambda: database)
    yield database
    database.close_connection()


@pytest.fixture
def avisos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Avisos registrados e confirmações respondidas com Sim."""
    mensagens: list[str] = []

    def aviso(*args: object) -> QMessageBox.StandardButton:
        mensagens.append(str(args[2]))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", aviso)
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes
    )
    return mensagens


def _produto(banco: Database, cor: str, tamanho: str, ativo: bool) -> None:
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO produtos (nome, preco_custo_centavos, preco_venda_centavos, "
            "cor, tamanho, ativo) VALUES ('CAMISA', 0, 0, ?, ?, ?)",
            (cor, tamanho, int(ativo)),
        )


def test_lista_em_ordem_alfabetica_ignorando_acentos(banco: Database) -> None:
    for nome in ("VERDE", "ÂMBAR", "AZUL"):
        Cor.adicionar(nome)
    assert Cor.listar() == ["ÂMBAR", "AZUL", "VERDE"]
    for nome in ("P", "GG", "M"):
        Tamanho.adicionar(nome)
    assert Tamanho.listar() == ["GG", "M", "P"]


def test_adicionar_normaliza_e_recusa_vazio_ou_repetido(banco: Database) -> None:
    assert Cor.adicionar("  azul   claro ") == "AZUL CLARO"
    with pytest.raises(DadoInvalido, match="A cor AZUL CLARO já está na lista"):
        Cor.adicionar("Azul Claro")
    with pytest.raises(DadoInvalido, match="Informe a cor"):
        Cor.adicionar("   ")
    assert Cor.listar() == ["AZUL CLARO"]


@pytest.mark.parametrize("modelo", [Cor, Tamanho, *CLASSIFICACOES])
def test_nenhuma_lista_aceita_nomes_iguais(
    banco: Database, modelo: type[OpcaoProduto]
) -> None:
    modelo.adicionar("VERÃO")
    modelo.adicionar("INVERNO")
    for igual in ("VERÃO", "verão", "  Verão ", "VERAO"):
        with pytest.raises(DadoInvalido, match="VERÃO já está na lista"):
            modelo.adicionar(igual)
        with pytest.raises(DadoInvalido, match="VERÃO já está na lista"):
            modelo.renomear("INVERNO", igual)
    assert modelo.listar() == ["INVERNO", "VERÃO"]
    # O banco também recusa, mesmo sem passar pelo modelo.
    with pytest.raises(sqlite3.IntegrityError), banco.transacao() as cursor:
        cursor.execute(f"INSERT INTO {modelo.TABLE_NAME} (nome) VALUES ('VERÃO')")


def _cores(banco: Database) -> list[str]:
    linhas = banco.get_connection().execute("SELECT cor FROM produtos ORDER BY id")
    return [cor for (cor,) in linhas]


def test_renomear_atualiza_produtos_ativos_e_inativos(banco: Database) -> None:
    for nome in ("AZUL", "AZUL CLARO"):
        Cor.adicionar(nome)
    _produto(banco, "azul ", "M", ativo=True)
    _produto(banco, "AZUL", "M", ativo=False)
    _produto(banco, "AZUL CLARO", "M", ativo=True)
    assert Cor.renomear("AZUL", " marinho ") == "MARINHO"
    assert Cor.listar() == ["AZUL CLARO", "MARINHO"]
    assert _cores(banco) == ["MARINHO", "MARINHO", "AZUL CLARO"]

    # Nome repetido, vazio ou fora da lista: nada muda.
    for atual, novo in (("MARINHO", "Azul claro"), ("MARINHO", " "), ("ROSA", "LILÁS")):
        with pytest.raises(DadoInvalido):
            Cor.renomear(atual, novo)
    assert _cores(banco) == ["MARINHO", "MARINHO", "AZUL CLARO"]
    assert Cor.listar() == ["AZUL CLARO", "MARINHO"]


def test_renomear_corrige_o_acento_do_proprio_nome(banco: Database) -> None:
    Cor.adicionar("LILAS")
    assert Cor.renomear("LILAS", "LILÁS") == "LILÁS"
    assert Cor.listar() == ["LILÁS"]


def test_nao_exclui_em_uso_em_produto_ativo(banco: Database) -> None:
    Cor.adicionar("AZUL")
    Tamanho.adicionar("M")
    _produto(banco, "azul", "M", ativo=True)
    _produto(banco, "AZUL", "M", ativo=True)
    with pytest.raises(DadoInvalido, match="em uso em 2 produtos ativos") as erro:
        Cor.excluir_nome("AZUL")
    assert str(erro.value).endswith("não pode ser excluída.")
    with pytest.raises(DadoInvalido, match="O tamanho M está em uso"):
        Tamanho.excluir_nome("M")
    assert Cor.listar() == ["AZUL"]
    assert Tamanho.listar() == ["M"]


def test_exclui_se_so_produto_inativo_usa(banco: Database) -> None:
    Cor.adicionar("AZUL")
    _produto(banco, "AZUL", "M", ativo=False)
    Cor.excluir_nome("AZUL")
    assert Cor.listar() == []
    # O produto inativo continua com a cor.
    with banco.transacao() as cursor:
        cursor.execute("SELECT cor FROM produtos")
        assert cursor.fetchone() == ("AZUL",)


@pytest.fixture
def janela(
    banco: Database, app: QApplication, avisos: list[str]
) -> Iterator[OpcoesProdutoDialog]:
    Cor.adicionar("AZUL")
    Cor.adicionar("VERDE")
    dialogo = OpcoesProdutoDialog(Cor)
    dialogo.show()
    yield dialogo
    dialogo.close()
    dialogo.deleteLater()


def _itens(tabela: QTableWidget) -> list[str]:
    itens = [tabela.item(i, 0) for i in range(tabela.rowCount())]
    return [item.text() for item in itens if item is not None]


def test_janela_com_excluir_no_topo_e_nova_cor(janela: OpcoesProdutoDialog) -> None:
    assert janela.windowTitle() == "Cores"
    assert janela.btn_novo.text() == "Nova cor"
    assert janela.btn_excluir.geometry().bottom() < janela.tabela.geometry().top()
    assert janela.tabela.columnCount() == 1
    titulo = janela.tabela.horizontalHeaderItem(0)
    assert titulo is not None and titulo.text() == "Cor"
    assert _itens(janela.tabela) == ["AZUL", "VERDE"]
    assert not janela.btn_excluir.isEnabled()  # nada selecionado
    janela.tabela.selectRow(0)
    assert janela.btn_excluir.isEnabled()


def test_titulos_da_janela_de_tamanhos(banco: Database, app: QApplication) -> None:
    dialogo = OpcoesProdutoDialog(Tamanho)
    try:
        assert dialogo.windowTitle() == "Tamanhos"
        assert dialogo.btn_novo.text() == "Novo tamanho"
    finally:
        dialogo.deleteLater()


def test_nova_cor_entra_na_lista_selecionada(
    janela: OpcoesProdutoDialog, monkeypatch: pytest.MonkeyPatch, avisos: list[str]
) -> None:
    monkeypatch.setattr(janela, "_pedir_nome", lambda: "branco")
    janela.btn_novo.click()
    assert Cor.listar() == ["AZUL", "BRANCO", "VERDE"]
    assert janela.selecionado() == "BRANCO"
    assert janela.adicionada == "BRANCO"

    # Repetida: avisa e não inclui.
    monkeypatch.setattr(janela, "_pedir_nome", lambda: "Azul")
    janela.btn_novo.click()
    assert avisos == ["A cor AZUL já está na lista."]
    assert Cor.listar() == ["AZUL", "BRANCO", "VERDE"]

    # Cancelada: nada muda.
    monkeypatch.setattr(janela, "_pedir_nome", lambda: None)
    janela.btn_novo.click()
    assert janela.tabela.rowCount() == 3


def test_caixa_da_nova_cor_escreve_em_maiusculas(
    janela: OpcoesProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    textos: list[str] = []

    def exec_simulado(caixa: QInputDialog) -> int:
        campo = caixa.findChild(QLineEdit)
        assert campo is not None
        campo.setText("rosa")
        textos.append(campo.text())
        return 1

    monkeypatch.setattr(opcoes_produto_dialog.QInputDialog, "exec", exec_simulado)
    assert janela._pedir_nome() == "ROSA"
    assert textos == ["ROSA"]


def test_renomear_na_janela_avisa_se_ja_existe(
    janela: OpcoesProdutoDialog, monkeypatch: pytest.MonkeyPatch, avisos: list[str]
) -> None:
    assert not janela.btn_renomear.isEnabled()  # nada selecionado
    janela.tabela.selectRow(0)
    monkeypatch.setattr(janela, "_pedir_nome", lambda atual: "VERDE")
    janela.btn_renomear.click()
    assert avisos == ["A cor VERDE já está na lista."]
    assert (Cor.listar(), janela.renomeadas) == (["AZUL", "VERDE"], [])

    monkeypatch.setattr(janela, "_pedir_nome", lambda atual: f"{atual} CLARO")
    janela.btn_renomear.click()
    assert Cor.listar() == ["AZUL CLARO", "VERDE"]
    assert janela.selecionado() == "AZUL CLARO"
    assert janela.renomeadas == [("AZUL", "AZUL CLARO")]


def test_caixa_de_renomear_comeca_com_o_nome_atual(
    janela: OpcoesProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(opcoes_produto_dialog.QInputDialog, "exec", lambda caixa: 1)
    assert janela._pedir_nome("AZUL") == "AZUL"


def test_excluir_remove_ou_avisa_se_em_uso(
    janela: OpcoesProdutoDialog, banco: Database, avisos: list[str]
) -> None:
    _produto(banco, "VERDE", "M", ativo=True)
    janela.tabela.selectRow(1)
    janela.btn_excluir.click()
    assert avisos == [
        "A cor VERDE está em uso em 1 produto ativo e não pode ser excluída."
    ]
    assert Cor.listar() == ["AZUL", "VERDE"]

    janela.tabela.selectRow(0)
    janela.btn_excluir.click()
    assert Cor.listar() == ["VERDE"]
    assert janela.tabela.rowCount() == 1


def test_excluir_pede_confirmacao(
    janela: OpcoesProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No
    )
    janela.tabela.selectRow(0)
    janela.btn_excluir.click()
    assert Cor.listar() == ["AZUL", "VERDE"]


# --- Cadastro de produto ----------------------------------------------------


@pytest.fixture
def cadastro(banco: Database, app: QApplication) -> Iterator[ProdutoDialog]:
    for nome in ("AZUL", "VERDE"):
        Cor.adicionar(nome)
    for nome in ("M", "P"):
        Tamanho.adicionar(nome)
    dialogo = ProdutoDialog()
    dialogo.show()
    yield dialogo
    dialogo.close()
    dialogo.deleteLater()


def test_cor_e_tamanho_em_listas_com_botao_mais(cadastro: ProdutoDialog) -> None:
    for combo, botao, itens in (
        (cadastro.cor_combo, cadastro.btn_cores, ["", "AZUL", "VERDE"]),
        (cadastro.tamanho_combo, cadastro.btn_tamanhos, ["", "M", "P"]),
    ):
        assert not combo.isEditable()
        assert [combo.itemText(i) for i in range(combo.count())] == itens
        assert combo.currentIndex() == 0
        assert not botao.icon().isNull()  # ícone "+"
        assert botao.toolTip().startswith("Gerenciar ")
        # O "+" fica à direita da lista, na mesma linha.
        assert botao.geometry().left() > combo.geometry().right()
        # Mesma altura da lista, e quadrado.
        assert botao.height() == combo.height()
        assert botao.width() == botao.height()
        assert abs(botao.geometry().center().y() - combo.geometry().center().y()) < 5
    campos = cadastro.campos_navegacao
    assert cadastro.btn_cores not in campos


def test_sem_caixa_produto_ativo(cadastro: ProdutoDialog) -> None:
    textos = [c.text() for c in cadastro.findChildren(QCheckBox)]
    assert textos == ["Cadastro em lote"]


def test_nova_cor_da_janela_fica_selecionada(
    cadastro: ProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    def exec_simulado(janela: OpcoesProdutoDialog) -> int:
        janela.adicionada = Cor.adicionar("ROSA")
        return 1

    monkeypatch.setattr(produto_dialog.OpcoesProdutoDialog, "exec", exec_simulado)
    cadastro.cor_combo.setCurrentIndex(1)
    cadastro.btn_cores.click()
    assert cadastro.cor_combo.currentText() == "ROSA"
    assert cadastro.cor_combo.findText("ROSA") == 2  # em ordem alfabética

    # Sem inclusão, a escolha anterior continua.
    monkeypatch.setattr(produto_dialog.OpcoesProdutoDialog, "exec", lambda self: 1)
    cadastro.cor_combo.setCurrentIndex(1)
    cadastro.btn_cores.click()
    assert cadastro.cor_combo.currentText() == "AZUL"


def test_cadastro_aberto_acompanha_a_cor_renomeada(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Salvar depois de renomear pelo "+" não devolve o nome antigo ao produto."""
    Cor.adicionar("AZUL")
    _produto(banco, "AZUL", "M", ativo=True)
    produto = Produto.buscar_por_id(1)
    dialogo = ProdutoDialog(produto)

    def exec_simulado(janela: OpcoesProdutoDialog) -> int:
        janela.renomeadas.append(("AZUL", Cor.renomear("AZUL", "MARINHO")))
        return 1

    monkeypatch.setattr(produto_dialog.OpcoesProdutoDialog, "exec", exec_simulado)
    try:
        dialogo.btn_cores.click()
        assert dialogo.dados_alterados
        assert dialogo.cor_combo.currentText() == "MARINHO"
        assert dialogo.cor_combo.findText("AZUL") < 0
        assert dialogo.get_data().cor == "MARINHO"
    finally:
        dialogo.deleteLater()


def test_cor_excluida_na_janela_deixa_o_campo_em_branco(
    cadastro: ProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    def exec_simulado(janela: OpcoesProdutoDialog) -> int:
        Cor.excluir_nome("VERDE")
        return 1

    monkeypatch.setattr(produto_dialog.OpcoesProdutoDialog, "exec", exec_simulado)
    cadastro.cor_combo.setCurrentText("VERDE")
    cadastro.btn_cores.click()
    assert cadastro.cor_combo.currentIndex() == 0
    assert cadastro.cor_combo.findText("VERDE") < 0


def test_valor_fora_da_lista_e_mantido_ao_editar(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Produto inativo com cor excluída da lista: ao reativar e editar, não perde."""
    Cor.adicionar("AZUL")
    Tamanho.adicionar("M")
    monkeypatch.setattr(Produto, "salvar", lambda self: None)
    produto = Produto(id=5, nome="CAMISA", cor="Cinza", tamanho="XGG", ativo=False)
    dialogo = ProdutoDialog(produto)
    try:
        assert dialogo.cor_combo.currentText() == "Cinza"
        assert dialogo.tamanho_combo.currentText() == "XGG"
        dialogo._salvar_produto()
        assert (produto.cor, produto.tamanho) == ("Cinza", "XGG")
        assert produto.ativo is False  # o cadastro não muda a situação
    finally:
        dialogo.deleteLater()


def test_cor_obrigatoria(
    cadastro: ProdutoDialog, avisos: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Produto, "salvar", lambda self: None)
    cadastro.nome_edit.setText("CAMISA")
    cadastro.tamanho_combo.setCurrentText("M")
    cadastro._salvar_produto()
    assert avisos == [
        "Informe a cor do produto: ela é obrigatória pelas Configurações."
    ]
    assert cadastro.focusWidget() in (cadastro.cor_combo, None)


def test_salvar_sem_mudar_mantem_o_texto_gravado(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cadastros antigos com espaços sobrando não mudam só por abrir e salvar."""
    Cor.adicionar("AMARELO")
    Tamanho.adicionar("M")
    monkeypatch.setattr(Produto, "salvar", lambda self: None)
    produto = Produto(id=5, nome="CAMISA", cor=" amarelo ", tamanho="M ")
    dialogo = ProdutoDialog(produto)
    try:
        assert dialogo.cor_combo.currentText() == "AMARELO"
        assert dialogo.cor_combo.count() == 2  # não duplica " amarelo "
        dialogo._salvar_produto()
        assert (produto.cor, produto.tamanho) == (" amarelo ", "M ")

        # Escolhendo outra cor, grava a da lista.
        Cor.adicionar("AZUL")
        dialogo._preencher_opcoes(dialogo.cor_combo, Cor, "AZUL")
        dialogo._salvar_produto()
        assert produto.cor == "AZUL"
    finally:
        dialogo.deleteLater()
