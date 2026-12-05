"""Navegação com Enter nos formulários de cadastro (produtos, clientes e fornecedores)."""

from collections.abc import Iterator, Sequence

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QWidget

from mainerp.ui.dialogs.fornecedor_dialog import FornecedorDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.views.cliente_view import ClienteDialog

Cadastro = ClienteDialog | FornecedorDialog


@pytest.fixture
def confirmacoes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Registra o accept dos diálogos sem validar nem gravar no banco."""
    chamadas: list[str] = []
    for classe in (ClienteDialog, FornecedorDialog):
        monkeypatch.setattr(
            classe, "accept", lambda self: chamadas.append(type(self).__name__)
        )
    return chamadas


@pytest.fixture(params=["cliente", "fornecedor"])
def dialogo(
    request: pytest.FixtureRequest, app: QApplication, confirmacoes: list[str]
) -> Iterator[Cadastro]:
    dialogo: Cadastro = (
        ClienteDialog() if request.param == "cliente" else FornecedorDialog()
    )
    _mostrar(dialogo)
    yield dialogo
    dialogo.close()
    dialogo.deleteLater()


def _sequencia(dialogo: Cadastro) -> Sequence[QWidget]:
    documento = (
        dialogo.cpf_cnpj_edit
        if isinstance(dialogo, ClienteDialog)
        else dialogo.cnpj_edit
    )
    return [
        dialogo.nome_edit,
        documento,
        dialogo.endereco_edit,
        dialogo.telefone_edit,
        dialogo.email_edit,
        dialogo.observacao_edit,
    ]


def _mostrar(dialogo: QWidget) -> None:
    """Mostra e ativa a janela: o foco real não depende do que outro teste deixou."""
    dialogo.show()
    dialogo.activateWindow()
    assert QTest.qWaitForWindowActive(dialogo)  # type: ignore[reportCallIssue]


def _enter(widget: QWidget) -> None:
    QTest.keyClick(widget, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]


def _percorrer(dialogo: QWidget, campos: Sequence[QWidget]) -> None:
    """Enter em cada campo leva o foco ao seguinte."""
    for indice, atual in enumerate(campos[:-1]):
        atual.setFocus()
        _enter(atual)
        assert dialogo.focusWidget() is campos[indice + 1]


def test_enter_percorre_os_campos_e_termina_no_salvar(
    dialogo: Cadastro, confirmacoes: list[str]
) -> None:
    campos = _sequencia(dialogo)
    _percorrer(dialogo, campos)
    _enter(campos[-1])
    salvar = dialogo.focusWidget()
    assert salvar is not None and salvar.property("class") == "primary"
    assert confirmacoes == []  # Enter nos campos não salva

    _enter(salvar)
    assert confirmacoes == [type(dialogo).__name__]


def test_enter_fora_dos_campos_nao_salva(
    app: QApplication, confirmacoes: list[str]
) -> None:
    # Só o cliente tem a caixa de situação; o fornecedor não tem campo fora da
    # sequência.
    dialogo = ClienteDialog()
    _mostrar(dialogo)
    dialogo.ativo_checkbox.setFocus()
    _enter(dialogo.ativo_checkbox)
    assert confirmacoes == []
    assert dialogo.isVisible()
    dialogo.close()
    dialogo.deleteLater()


def test_enter_na_observacao_vai_ao_salvar_sem_alterar_o_texto(
    dialogo: Cadastro,
) -> None:
    # As observações não guardam quebras de linha (aplicar_maiuscula_widget).
    observacao = dialogo.observacao_edit
    observacao.setPlainText("A")
    observacao.setFocus()
    _enter(observacao)
    assert observacao.toPlainText() == "A"
    salvar = dialogo.focusWidget()
    assert salvar is not None and salvar.property("class") == "primary"


def test_campo_desabilitado_e_pulado(dialogo: Cadastro) -> None:
    campos = _sequencia(dialogo)
    campos[1].setEnabled(False)
    campos[0].setFocus()
    _enter(campos[0])
    assert dialogo.focusWidget() is campos[2]


def test_produto_navega_pelo_fornecedor_ate_o_salvar(app: QApplication) -> None:
    dialogo = ProdutoDialog()
    _mostrar(dialogo)
    try:
        campos = dialogo.campos_navegacao
        # O fornecedor fica depois da referência, antes dos valores.
        indice = campos.index(dialogo.fornecedor_combo)
        assert campos[indice - 1] is dialogo.referencia_edit
        assert campos[indice + 1] is dialogo.preco_custo_spin
        # O markup começa desabilitado (sem custo) e é pulado; antes, o Enter no
        # custo deixava o foco parado.
        assert not dialogo.markup_spin.isEnabled()
        habilitados = [c for c in campos if c.isEnabled()]
        _percorrer(dialogo, habilitados)
        _enter(habilitados[-1])
        assert dialogo.focusWidget() is dialogo.btn_salvar
        assert dialogo.isVisible()
    finally:
        dialogo.close()
        dialogo.deleteLater()
