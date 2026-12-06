"""Campo Fornecedor do cadastro de produtos: lista suspensa sem digitação livre."""

from collections.abc import Iterator

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QGroupBox, QMessageBox

from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.opcao_produto import Cor, Tamanho
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs import produto_dialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog

ATIVOS = [
    Fornecedor(id=1, nome="CONFECÇÕES ALFA"),
    Fornecedor(id=2, nome="MALHARIA SUL"),
    Fornecedor(id=4, nome="MALHAS LESTE"),
    Fornecedor(id=3, nome="TECIDOS NORTE"),
]
INATIVO = Fornecedor(id=9, nome="ANTIGO LTDA", ativo=False)


@pytest.fixture
def avisos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Fornecedores fictícios, gravação substituída e avisos registrados."""
    monkeypatch.setattr(
        produto_dialog.Fornecedor, "buscar_todos", classmethod(lambda cls: list(ATIVOS))
    )
    monkeypatch.setattr(
        produto_dialog.Fornecedor,
        "buscar_por_id",
        classmethod(lambda cls, id_: INATIVO if id_ == INATIVO.id else None),
    )
    monkeypatch.setattr(Cor, "listar", classmethod(lambda cls: ["AZUL"]))
    monkeypatch.setattr(Tamanho, "listar", classmethod(lambda cls: ["M"]))
    monkeypatch.setattr(Produto, "salvar", lambda self: None)
    mensagens: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args: mensagens.append(str(args[2]))
    )
    return mensagens


def _dialogo(produto: Produto | None = None) -> ProdutoDialog:
    dialogo = ProdutoDialog(produto)
    dialogo.nome_edit.setText("CAMISETA")
    dialogo.cor_combo.setCurrentText("AZUL")
    dialogo.tamanho_combo.setCurrentText("M")
    return dialogo


@pytest.fixture
def dialogo(app: QApplication, avisos: list[str]) -> Iterator[ProdutoDialog]:
    dialogo = _dialogo()
    dialogo.show()
    yield dialogo
    dialogo.close()
    dialogo.deleteLater()


def test_fornecedor_fica_no_grupo_de_informacoes_depois_da_referencia(
    dialogo: ProdutoDialog,
) -> None:
    grupo = dialogo.fornecedor_combo.parentWidget()
    assert isinstance(grupo, QGroupBox)
    assert grupo.title() == "Informações do Produto"
    assert dialogo.referencia_edit.parentWidget() is grupo
    assert (
        dialogo.fornecedor_combo.geometry().top()
        > dialogo.referencia_edit.geometry().bottom()
    )
    titulos = [g.title() for g in dialogo.findChildren(QGroupBox)]
    assert "Fornecedor" not in titulos


def _ativar(dialogo: ProdutoDialog) -> None:
    dialogo.activateWindow()
    assert QTest.qWaitForWindowActive(dialogo)  # type: ignore[reportCallIssue]


def test_lista_sem_edicao_com_os_fornecedores_ativos(dialogo: ProdutoDialog) -> None:
    combo = dialogo.fornecedor_combo
    assert not combo.isEditable()
    assert combo.lineEdit() is None
    assert [combo.itemText(i) for i in range(combo.count())] == [
        "",
        "CONFECÇÕES ALFA",
        "MALHARIA SUL",
        "MALHAS LESTE",
        "TECIDOS NORTE",
    ]


def test_clique_abre_a_lista(dialogo: ProdutoDialog) -> None:
    _ativar(dialogo)
    combo = dialogo.fornecedor_combo
    QTest.mouseClick(combo, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    lista = combo.view()
    assert lista is not None
    for _ in range(20):
        if lista.isVisible():
            break
        QTest.qWait(50)  # type: ignore[reportCallIssue]
    assert lista.isVisible()
    combo.hidePopup()


def test_enter_so_seleciona_o_campo_sem_abrir_a_lista(dialogo: ProdutoDialog) -> None:
    _ativar(dialogo)
    combo = dialogo.fornecedor_combo
    anterior = dialogo.classificacao_combos["colecao"]
    anterior.setFocus()
    QTest.keyClick(anterior, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    assert dialogo.focusWidget() is combo
    lista = combo.view()
    assert lista is not None and not lista.isVisible()
    assert combo.currentIndex() == 0  # nada escolhido pelo Enter
    QTest.keyClick(combo, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    assert dialogo.focusWidget() is dialogo.preco_custo_spin


def test_digitar_vai_ao_fornecedor_pelo_nome(dialogo: ProdutoDialog) -> None:
    _ativar(dialogo)
    combo = dialogo.fornecedor_combo
    combo.setFocus()
    QTest.keyClicks(combo, "malhas")  # type: ignore[reportCallIssue]
    assert combo.currentText() == "MALHAS LESTE"
    QTest.qWait(QApplication.keyboardInputInterval() + 100)  # type: ignore[reportCallIssue]

    # Com a lista aberta, a digitação só destaca o fornecedor.
    combo.showPopup()
    lista = combo.view()
    assert lista is not None
    QTest.keyClicks(lista, "t")  # type: ignore[reportCallIssue]
    assert lista.currentIndex().data() == "TECIDOS NORTE"
    QTest.keyClick(lista, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    assert combo.currentText() == "TECIDOS NORTE"


@pytest.mark.parametrize("tecla", [Qt.Key.Key_Backspace, Qt.Key.Key_Delete])
def test_apagar_deixa_o_campo_em_branco(dialogo: ProdutoDialog, tecla: Qt.Key) -> None:
    _ativar(dialogo)
    combo = dialogo.fornecedor_combo
    combo.setCurrentIndex(2)
    combo.setFocus()
    QTest.keyClick(combo, tecla)  # type: ignore[reportCallIssue]
    assert combo.currentIndex() == 0 and combo.currentText() == ""

    # Também com a lista aberta: fecha a lista e deixa em branco.
    combo.setCurrentIndex(3)
    combo.showPopup()
    lista = combo.view()
    assert lista is not None
    QTest.keyClick(lista, tecla)  # type: ignore[reportCallIssue]
    assert combo.currentIndex() == 0
    assert not lista.isVisible()


def test_salvar_grava_o_fornecedor_escolhido(
    dialogo: ProdutoDialog, avisos: list[str]
) -> None:
    dialogo.fornecedor_combo.setCurrentIndex(2)
    dialogo._salvar_produto()
    assert avisos == []
    assert dialogo.produto.fornecedor_id == 2


def test_opcao_vazia_salva_sem_fornecedor(
    dialogo: ProdutoDialog, avisos: list[str]
) -> None:
    dialogo.fornecedor_combo.setCurrentIndex(0)
    dialogo._salvar_produto()
    assert avisos == []
    assert dialogo.produto.fornecedor_id is None


def test_produto_com_fornecedor_inativo_mostra_e_mantem(
    app: QApplication, avisos: list[str]
) -> None:
    dialogo = _dialogo(Produto(nome="CAMISETA", fornecedor_id=INATIVO.id))
    try:
        assert dialogo.fornecedor_combo.currentText() == "ANTIGO LTDA"
        dialogo._salvar_produto()
        assert avisos == []
        assert dialogo.produto.fornecedor_id == INATIVO.id
    finally:
        dialogo.deleteLater()
