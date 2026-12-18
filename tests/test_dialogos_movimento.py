"""Diálogos de venda, condicional e pedido: janela, cliente/fornecedor e itens."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox, QPushButton

from mainerp.data.models.cliente import Cliente
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.movimento_comum import (
    buscar_por_codigo,
    descrever_documento,
    marcar_observacao,
)
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog

CLIENTES = {
    27: Cliente(id=27, nome="ANA RITA", cpf_cnpj="52998224725"),
    28: Cliente(id=28, nome="INATIVA", ativo=False),
}
FORNECEDORES = {1: Fornecedor(id=1, nome="RISTY", cnpj="56064537000170")}


@pytest.fixture
def cadastros(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Cliente, "buscar_por_id", staticmethod(CLIENTES.get))
    monkeypatch.setattr(
        Fornecedor, "buscar_por_id", classmethod(lambda _cls, i: FORNECEDORES.get(i))
    )


def _digitar_codigo(dialogo: QDialog, linha_nome: str, texto: str) -> None:
    linha = getattr(dialogo, linha_nome)
    linha.codigo.setText(texto)
    linha.codigo.returnPressed.emit()


@pytest.mark.parametrize("criar", [ProdutoVendaDialog, CondicionalDialog, PedidoDialog])
def test_abre_maximizado_sem_titulo_grande(
    app: QApplication, criar: type[QDialog]
) -> None:
    dialogo = criar()
    assert dialogo.windowState() & Qt.WindowState.WindowMaximized
    assert dialogo.minimumWidth() == 700
    dialogo.deleteLater()


@pytest.mark.parametrize(
    ("criar", "linha"),
    [(ProdutoVendaDialog, "linha_cliente"), (CondicionalDialog, "linha_cliente")],
)
def test_codigo_do_cliente_seleciona_e_avisa(
    app: QApplication,
    cadastros: None,
    criar: type[ProdutoVendaDialog | CondicionalDialog],
    linha: str,
) -> None:
    dialogo = criar()
    pessoa = getattr(dialogo, linha)

    _digitar_codigo(dialogo, linha, "27")
    assert dialogo.cliente_selecionado is CLIENTES[27]
    assert pessoa.nome.text() == "ANA RITA"
    assert pessoa.documento.text() == "CPF 529.982.247-25"

    # Inexistente, inativo ou inválido: avisa e mantém a seleção anterior.
    for texto, aviso in (
        ("99", "Cliente 99 não encontrado"),
        ("28", "Cliente 28 está inativo"),
        ("-5", "Código inválido: -5"),
    ):
        _digitar_codigo(dialogo, linha, texto)
        assert dialogo.cliente_selecionado is CLIENTES[27]
        assert pessoa.codigo.text() == "27"
        assert pessoa.nome.text() == "ANA RITA"
        assert pessoa.documento.text() == aviso
        assert pessoa.documento.property("class") == "warning"
    dialogo.deleteLater()


def test_codigo_do_fornecedor_seleciona(app: QApplication, cadastros: None) -> None:
    dialogo = PedidoDialog()
    _digitar_codigo(dialogo, "linha_fornecedor", "1")
    assert dialogo.fornecedor_selecionado is FORNECEDORES[1]
    assert dialogo.linha_fornecedor.documento.text() == "CNPJ 56.064.537/0001-70"
    _digitar_codigo(dialogo, "linha_fornecedor", "5")
    assert dialogo.fornecedor_selecionado is FORNECEDORES[1]
    assert dialogo.linha_fornecedor.documento.text() == "Fornecedor 5 não encontrado"
    dialogo.deleteLater()


def test_tab_vai_do_codigo_do_cliente_para_a_devolucao(app: QApplication) -> None:
    dialogo = CondicionalDialog()
    dialogo.show()
    dialogo.activateWindow()
    dialogo.linha_cliente.codigo.setFocus()
    app.processEvents()
    QTest.keyClick(dialogo.linha_cliente.codigo, Qt.Key.Key_Tab)  # type: ignore[reportCallIssue]
    app.processEvents()
    foco = app.focusWidget()
    assert foco is dialogo.date_devolucao or dialogo.date_devolucao.isAncestorOf(foco)
    dialogo.close()
    dialogo.deleteLater()


def test_busca_por_codigo_sem_dialogo() -> None:
    assert buscar_por_codigo(" 27 ", CLIENTES.get, "Cliente") == (CLIENTES[27], "")
    assert buscar_por_codigo("", CLIENTES.get, "Cliente") == (None, "Código inválido: ")


def test_documento_e_observacao(app: QApplication) -> None:
    assert descrever_documento(None) == ""
    assert descrever_documento("") == ""
    botao = QPushButton()
    marcar_observacao(botao, "  entregar sexta ")
    assert botao.text() == "Observação (F4) ✓"
    assert botao.toolTip() == "entregar sexta"
    marcar_observacao(botao, "")
    assert botao.text() == "Observação (F4)"


@pytest.mark.parametrize(
    ("criar", "linha"),
    [
        (ProdutoVendaDialog, "linha_cliente"),
        (CondicionalDialog, "linha_cliente"),
        (PedidoDialog, "linha_fornecedor"),
    ],
)
def test_abre_no_codigo_do_cliente_ou_fornecedor(
    app: QApplication, criar: type[QDialog], linha: str
) -> None:
    dialogo = criar()
    dialogo.show()
    dialogo.activateWindow()
    app.processEvents()
    assert app.focusWidget() is getattr(dialogo, linha).codigo
    dialogo.close()
    dialogo.deleteLater()


@pytest.mark.parametrize("salvou", [False, True])
def test_cancelar_condicional_e_salvar_so_fecha_se_gravou(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, salvou: bool
) -> None:
    dialogo = CondicionalDialog()
    dialogo.cliente_selecionado = CLIENTES[27]
    dialogo.produtos_selecionados = [{"id": 1}]
    dialogo._modificacoes_nao_salvas = True
    fechamentos: list[bool] = []
    monkeypatch.setattr(dialogo, "_salvar_condicional", lambda: salvou)
    monkeypatch.setattr(dialogo, "reject", lambda: fechamentos.append(True))
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Save
    )

    dialogo._cancelar_condicional()

    assert fechamentos == ([True] if salvou else [])
    assert dialogo.produtos_selecionados
    dialogo.deleteLater()
