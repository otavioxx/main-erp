import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QCloseEvent, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QStyle,
    QStyleOptionSpinBox,
)

from mainerp.data.database import Database
from mainerp.data.models.cliente import Cliente
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog


@pytest.fixture(autouse=True)
def _sem_vale_troca(monkeypatch):
    """A tela de pagamento consulta o saldo de vale; aqui o cliente não tem vale."""
    monkeypatch.setattr(
        "mainerp.data.models.vale_troca.ValeTroca.saldo_cliente",
        staticmethod(lambda _cliente_id: 0),
    )


@pytest.fixture
def banco_vendas(tmp_path, monkeypatch):
    banco = Database(str(tmp_path / "venda_valor_minimo.db"))
    for modulo in (
        "mainerp.data.database_utils",
        "mainerp.data.models.base_model",
        "mainerp.data.models.duplicata",
        "mainerp.data.models.venda",
        "mainerp.data.models.condicional",
    ):
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (1, 'Produto', 500, 1000, 3)
            """
        )
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (2, 'Outro produto', 500, 1000, 3)
            """
        )
    yield banco
    banco.close_connection()


def _preparar_venda():
    venda = ProdutoVendaDialog()
    venda.cliente_selecionado = Cliente(id=1, nome="Cliente")
    venda.produtos_selecionados = [
        {"id": 1, "nome": "Produto", "quantidade": 1, "preco": 10, "subtotal": 10}
    ]
    return venda


def _criar_condicional_ativa(database, condicional_id, quantidade):
    with database.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO condicionais
            (id, cliente_id, data_condicional, status)
            VALUES (?, 1, '2026-11-22', 'ativa')
            """,
            (condicional_id,),
        )
        cursor.execute(
            """
            INSERT INTO itens_condicional
            (condicional_id, produto_id, quantidade, preco_unitario_centavos)
            VALUES (?, 1, ?, 1000)
            """,
            (condicional_id, quantidade),
        )


def test_entrada_no_crediario_e_troca_de_forma(app):
    dialogo = PagamentoDialog(100.01, 1)
    dialogo.show()
    app.processEvents()
    assert dialogo.entrada_group.isHidden()

    dialogo.rb_crediario.setChecked(True)
    assert dialogo.get_dados()["valor_entrada"] == 0
    assert dialogo.get_dados()["valor_financiado"] == 100.01
    dialogo.entrada_input.setValue(25)
    dialogo.parcelas_spinner.setValue(3)
    assert not dialogo.entrada_group.isHidden()
    assert "75,01" in dialogo.label_financiado.text()
    assert "25,00" in dialogo.label_valor_parcela.text()
    assert "25,01" in dialogo.label_valor_parcela.text()
    dialogo._validar_e_aceitar()
    assert dialogo.result() == QDialog.DialogCode.Accepted
    assert dialogo.get_dados()["valor_entrada"] == 25
    assert dialogo.get_dados()["valor_financiado"] == 75.01

    dialogo.rb_pix.setChecked(True)
    assert dialogo.entrada_group.isHidden()
    assert dialogo.get_dados()["valor_entrada"] == 0
    assert dialogo.get_dados()["valor_financiado"] == 100.01
    dialogo.rb_crediario.setChecked(True)
    assert dialogo.get_dados()["valor_entrada"] == 25


def test_clicar_na_entrada_seleciona_valor_para_substituicao(app):
    dialogo = PagamentoDialog(100, 1)
    dialogo.show()
    dialogo.rb_crediario.setChecked(True)
    app.processEvents()
    campo = dialogo.entrada_input
    editor = campo.findChild(QLineEdit)
    assert editor is not None
    dialogo.parcelas_spinner.setFocus()

    # Os stubs do PyQt declaram os métodos estáticos de QTest como métodos de instância.
    QTest.mouseClick(editor, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    assert editor.selectedText() == campo.cleanText()
    QTest.keyClicks(editor, "25")  # type: ignore[reportCallIssue]
    assert campo.value() == 25

    QTest.mouseClick(editor, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    assert editor.selectedText() == campo.cleanText()
    QTest.keyClicks(editor, "12")  # type: ignore[reportCallIssue]
    assert campo.value() == 12
    assert dialogo.get_dados()["valor_financiado"] == 88

    dialogo.parcelas_spinner.setFocus()
    campo.setFocus(Qt.FocusReason.TabFocusReason)
    assert editor.selectedText().endswith(campo.cleanText())
    QTest.keyClicks(editor, "12")  # type: ignore[reportCallIssue]
    assert campo.value() == 12
    opcoes = QStyleOptionSpinBox()
    campo.initStyleOption(opcoes)
    estilo = campo.style()
    assert estilo is not None
    seta = estilo.subControlRect(
        QStyle.ComplexControl.CC_SpinBox,
        opcoes,
        QStyle.SubControl.SC_SpinBoxUp,
        campo,
    )
    if not seta.isEmpty():
        QTest.mouseClick(campo, Qt.MouseButton.LeftButton, pos=seta.center())  # type: ignore[reportCallIssue]
        assert campo.value() == 12
    for tecla in (
        Qt.Key.Key_Up,
        Qt.Key.Key_Down,
        Qt.Key.Key_PageUp,
        Qt.Key.Key_PageDown,
    ):
        QTest.keyClick(editor, tecla)  # type: ignore[reportCallIssue]
        assert campo.value() == 12

    for delta in (120, -120):
        evento = QWheelEvent(
            QPointF(5, 5),
            QPointF(campo.mapToGlobal(QPoint(5, 5))),
            QPoint(),
            QPoint(0, delta),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(campo, evento)
        assert campo.value() == 12


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_entrada_permite_digitacao_com_tema(tmp_path, tema):
    root = Path(__file__).resolve().parents[1]
    env = {
        **os.environ,
        "MAINERP_DATA": str(tmp_path),
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONPATH": str(root),
    }
    script = """
import sys
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLineEdit, QStyle, QStyleOptionSpinBox
from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog
from mainerp.ui.styles import aplicar_tema

app = QApplication([])
aplicar_tema(app, sys.argv[1])
dialogo = PagamentoDialog(100, 1)
dialogo.rb_crediario.setChecked(True)
dialogo.show()
app.processEvents()
campo = dialogo.entrada_input
editor = campo.findChild(QLineEdit)
assert editor is not None
assert editor.width() >= campo.width() - 10, (editor.width(), campo.width())
opcoes = QStyleOptionSpinBox()
campo.initStyleOption(opcoes)
for botao in (QStyle.SubControl.SC_SpinBoxUp, QStyle.SubControl.SC_SpinBoxDown):
    assert campo.style().subControlRect(
        QStyle.ComplexControl.CC_SpinBox, opcoes, botao, campo
    ).width() == 0
QTest.mouseClick(editor, Qt.MouseButton.LeftButton)
QTest.keyClicks(editor, "25")
assert campo.value() == 25
assert dialogo.get_dados()["valor_financiado"] == 75
"""
    resultado = subprocess.run(
        [sys.executable, "-c", script, tema],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


@pytest.mark.usefixtures("app")
def test_entrada_igual_ao_total_e_parcelas_zero_sao_rejeitadas(monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    dialogo = PagamentoDialog(1, 1)
    dialogo.rb_crediario.setChecked(True)
    dialogo.entrada_input.setValue(1)
    dialogo._validar_e_aceitar()
    assert dialogo.result() != QDialog.DialogCode.Accepted
    assert "menor que o total" in avisos[-1]

    dialogo.entrada_input.setValue(0.99)
    dialogo.parcelas_spinner.setValue(2)
    dialogo._validar_e_aceitar()
    assert dialogo.result() != QDialog.DialogCode.Accepted
    assert "parcelas de pelo menos" in avisos[-1]


@pytest.mark.usefixtures("app")
def test_venda_crediario_com_entrada_persiste_parcelas_sem_recebimento(
    tmp_path, monkeypatch
):
    banco = Database(str(tmp_path / "venda.db"))
    for modulo in (
        "mainerp.data.database_utils",
        "mainerp.data.models.base_model",
        "mainerp.data.models.duplicata",
        "mainerp.data.models.venda",
        "mainerp.data.models.condicional",
    ):
        monkeypatch.setattr(f"{modulo}.obter_database", lambda: banco)

    try:
        with banco.transacao() as cursor:
            cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        produto = Produto(nome="Produto", preco_custo=10, preco_venda=100.01, estoque=2)
        produto.salvar()

        def executar_pagamento(dialogo):
            dialogo.rb_crediario.setChecked(True)
            dialogo.entrada_input.setValue(25)
            dialogo.parcelas_spinner.setValue(3)
            dialogo._validar_e_aceitar()
            return dialogo.result()

        erros = []
        monkeypatch.setattr(PagamentoDialog, "exec", executar_pagamento)
        monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
        monkeypatch.setattr(
            QMessageBox, "critical", lambda *args: erros.append(args[2])
        )
        venda = ProdutoVendaDialog()
        venda.cliente_selecionado = Cliente(id=1, nome="Cliente")
        venda.produtos_selecionados = [
            {"id": produto.id, "quantidade": 1, "preco": 100.01, "subtotal": 100.01}
        ]
        venda._finalizar_venda()

        assert not erros
        assert venda.result() == QDialog.DialogCode.Accepted
        conexao = banco.get_connection()
        assert conexao.execute(
            "SELECT total_centavos, valor_entrada_centavos, valor_financiado_centavos FROM vendas"
        ).fetchone() == (10001, 2500, 7501)
        parcelas = conexao.execute(
            "SELECT valor_parcela_centavos FROM duplicatas ORDER BY numero_parcela"
        ).fetchall()
        assert parcelas == [(2500,), (2500,), (2501,)]
        assert 2500 + sum(parcela[0] for parcela in parcelas) == 10001
        assert conexao.execute("SELECT COUNT(*) FROM duplicatas_pagas").fetchone() == (
            0,
        )
        assert conexao.execute("SELECT estoque FROM produtos").fetchone() == (1,)
    finally:
        banco.close_connection()


@pytest.mark.parametrize("forma", ["dinheiro", "pix", "cartao", "crediario"])
@pytest.mark.usefixtures("app")
def test_pagamento_recusa_valor_zero_em_qualquer_forma(monkeypatch, forma):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    dialogo = PagamentoDialog(0, 1)
    getattr(dialogo, f"rb_{forma}").setChecked(True)

    dialogo._validar_e_aceitar()

    assert dialogo.result() != QDialog.DialogCode.Accepted
    assert avisos and "0,01" in avisos[-1]


@pytest.mark.parametrize(
    ("forma", "registrada", "status", "parcelas_esperadas"),
    [
        ("dinheiro", "Dinheiro", "concluida", []),
        ("pix", "Pix", "concluida", []),
        ("cartao", "Cartão", "concluida", []),
        ("crediario", "Crediario", "parcelada", [(1,)]),
    ],
)
@pytest.mark.usefixtures("app")
def test_venda_de_um_centavo_funciona_em_cada_forma_de_pagamento(
    banco_vendas, monkeypatch, forma, registrada, status, parcelas_esperadas
):
    def executar_pagamento(dialogo):
        getattr(dialogo, f"rb_{forma}").setChecked(True)
        dialogo._validar_e_aceitar()
        return dialogo.result()

    erros = []
    monkeypatch.setattr(PagamentoDialog, "exec", executar_pagamento)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: erros.append(args[2]))
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: erros.append(args[2]))
    venda = _preparar_venda()
    venda.desconto_total = 9.99

    venda._finalizar_venda()

    assert not erros
    assert venda.result() == QDialog.DialogCode.Accepted
    conexao = banco_vendas.get_connection()
    assert conexao.execute(
        "SELECT total_centavos, desconto_centavos, forma_pagamento, status FROM vendas"
    ).fetchone() == (1, 999, registrada, status)
    assert (
        conexao.execute(
            "SELECT valor_parcela_centavos FROM duplicatas ORDER BY numero_parcela"
        ).fetchall()
        == parcelas_esperadas
    )
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        2,
    )


@pytest.mark.usefixtures("app")
def test_crediario_sem_entrada_recusa_parcelas_de_valor_zero(monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    dialogo = PagamentoDialog(0.01, 1)
    dialogo.rb_crediario.setChecked(True)
    dialogo.parcelas_spinner.setValue(2)

    dialogo._validar_e_aceitar()

    assert dialogo.result() != QDialog.DialogCode.Accepted
    assert avisos and "parcelas de pelo menos" in avisos[-1]


@pytest.mark.parametrize(("subtotal", "limite"), [(10, 9.99), (0.01, 0)])
@pytest.mark.usefixtures("app")
def test_desconto_na_tela_preserva_pelo_menos_um_centavo(monkeypatch, subtotal, limite):
    limites = []

    def aplicar_desconto(dialogo):
        limites.append(dialogo.doubleMaximum())
        dialogo.setDoubleValue(10)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QInputDialog, "exec", aplicar_desconto)
    venda = _preparar_venda()
    venda.produtos_selecionados[0]["preco"] = subtotal
    venda.produtos_selecionados[0]["subtotal"] = subtotal

    venda._aplicar_desconto()

    assert limites == [limite]
    assert venda.desconto_total == limite
    assert "0,01" in venda.label_total_final.text()


@pytest.mark.parametrize("desconto", [10, 10.01])
@pytest.mark.usefixtures("app")
def test_finalizacao_recusa_total_zero_sem_abrir_pagamento(
    banco_vendas, monkeypatch, desconto
):
    avisos = []
    pagamentos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    monkeypatch.setattr(
        PagamentoDialog, "exec", lambda _dialogo: pagamentos.append(True) or 0
    )
    venda = _preparar_venda()
    venda.desconto_total = desconto

    venda._finalizar_venda()

    assert avisos and "0,01" in avisos[-1]
    assert not pagamentos
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3,
    )


@pytest.mark.parametrize("alteracao", ["reserva", "estoque"])
@pytest.mark.usefixtures("app")
def test_finalizacao_revalida_estoque_depois_do_pagamento(
    banco_vendas, monkeypatch, alteracao
):
    avisos = []
    erros = []

    def executar_pagamento(_dialogo):
        if alteracao == "reserva":
            _criar_condicional_ativa(banco_vendas, 7, 3)
        else:
            with banco_vendas.transacao() as cursor:
                cursor.execute("UPDATE produtos SET estoque = 0 WHERE id = 1")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(PagamentoDialog, "exec", executar_pagamento)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: erros.append(args[2]))
    venda = _preparar_venda()

    resultado = venda._finalizar_venda()

    assert not resultado
    assert avisos and "Estoque insuficiente" in avisos[-1]
    assert not erros
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM vendas").fetchone() == (0,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        3 if alteracao == "reserva" else 0,
    )


@pytest.mark.usefixtures("app")
def test_finalizacao_de_condicional_ignora_sua_propria_reserva(
    banco_vendas, monkeypatch
):
    _criar_condicional_ativa(banco_vendas, 7, 1)
    with banco_vendas.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 1 WHERE id = 1")

    def executar_pagamento(dialogo):
        dialogo.rb_pix.setChecked(True)
        dialogo._validar_e_aceitar()
        return dialogo.result()

    erros = []
    monkeypatch.setattr(PagamentoDialog, "exec", executar_pagamento)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: erros.append(args[2]))
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: erros.append(args[2]))
    venda = _preparar_venda()
    venda.condicional_origem_id = 7

    resultado = venda._finalizar_venda()

    assert resultado
    assert not erros
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT total_centavos FROM vendas").fetchone() == (1000,)
    assert conexao.execute("SELECT estoque FROM produtos WHERE id = 1").fetchone() == (
        0,
    )


@pytest.mark.parametrize("subtotal", [None, "inválido"])
@pytest.mark.usefixtures("app")
def test_finalizacao_exibe_erro_para_subtotal_ausente_ou_invalido(
    banco_vendas, monkeypatch, subtotal
):
    avisos = []
    pagamentos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    monkeypatch.setattr(
        PagamentoDialog, "exec", lambda _dialogo: pagamentos.append(True) or 0
    )
    venda = _preparar_venda()
    if subtotal is None:
        del venda.produtos_selecionados[0]["subtotal"]
    else:
        venda.produtos_selecionados[0]["subtotal"] = subtotal

    assert not venda._finalizar_venda()
    assert avisos and "subtotal" in avisos[-1].lower()
    assert not pagamentos
    assert banco_vendas.get_connection().execute(
        "SELECT COUNT(*) FROM vendas"
    ).fetchone() == (0,)


@pytest.mark.usefixtures("app")
def test_finalizacao_exibe_falha_ao_consultar_estoque(banco_vendas, monkeypatch):
    erros = []
    pagamentos = []

    def falhar_consulta(_produto_id):
        raise sqlite3.OperationalError("falha simulada")

    monkeypatch.setattr(Produto, "buscar_por_id", falhar_consulta)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: erros.append(args[2]))
    monkeypatch.setattr(
        PagamentoDialog, "exec", lambda _dialogo: pagamentos.append(True) or 0
    )
    venda = _preparar_venda()

    assert not venda._finalizar_venda()
    assert erros and "falha simulada" in erros[-1]
    assert not pagamentos
    assert banco_vendas.get_connection().execute(
        "SELECT COUNT(*) FROM vendas"
    ).fetchone() == (0,)


@pytest.mark.usefixtures("app")
def test_finalizacao_recusa_total_alterado_durante_pagamento(banco_vendas, monkeypatch):
    avisos = []
    venda = _preparar_venda()

    def alterar_itens(_dialogo):
        venda.produtos_selecionados[0]["quantidade"] = 2
        venda.produtos_selecionados[0]["subtotal"] = 20
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(PagamentoDialog, "exec", alterar_itens)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: avisos.append(args[2]))

    assert not venda._finalizar_venda()
    assert avisos and "alterado" in avisos[-1].lower()
    assert banco_vendas.get_connection().execute(
        "SELECT COUNT(*) FROM vendas"
    ).fetchone() == (0,)


@pytest.mark.usefixtures("app")
def test_adicionar_mesmo_produto_com_novo_preco_mantem_total_coerente(
    banco_vendas, monkeypatch
):
    erros = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: erros.append(args[2]))
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: erros.append(args[2]))
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)

    def confirmar_pagamento(dialogo):
        dialogo._validar_e_aceitar()
        return dialogo.result()

    monkeypatch.setattr(PagamentoDialog, "exec", confirmar_pagamento)
    venda = ProdutoVendaDialog()
    venda.cliente_selecionado = Cliente(id=1, nome="Cliente")
    produto = Produto.buscar_por_id(1)
    assert produto is not None
    venda._adicionar_produto(produto, 1)
    produto.preco_venda = 8
    venda._adicionar_produto(produto, 1)

    assert venda._finalizar_venda()
    assert not erros
    conexao = banco_vendas.get_connection()
    assert conexao.execute("SELECT total_centavos FROM vendas").fetchone() == (1600,)
    assert conexao.execute(
        "SELECT quantidade, preco_unitario_centavos FROM itens_venda"
    ).fetchone() == (2, 800)


@pytest.mark.usefixtures("app")
def test_remover_produto_exige_revisar_desconto_que_passou_do_subtotal(
    banco_vendas, monkeypatch
):
    avisos = []
    pagamentos = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args[2]))
    monkeypatch.setattr(
        PagamentoDialog, "exec", lambda _dialogo: pagamentos.append(True) or 0
    )
    venda = _preparar_venda()
    venda.produtos_selecionados.append(
        {"id": 2, "nome": "Outro produto", "quantidade": 1, "preco": 10, "subtotal": 10}
    )
    venda.desconto_total = 15
    venda._atualizar_tabela()

    venda._remover_produto()
    venda._finalizar_venda()

    assert len(venda.produtos_selecionados) == 1
    assert venda.desconto_total == 15
    assert avisos and "0,01" in avisos[-1]
    assert not pagamentos
    assert banco_vendas.get_connection().execute(
        "SELECT COUNT(*) FROM vendas"
    ).fetchone() == (0,)


@pytest.mark.parametrize("fechar", ["janela", "cancelar"])
@pytest.mark.usefixtures("app")
def test_venda_invalida_nao_e_descartada_ao_tentar_salvar_e_fechar(monkeypatch, fechar):
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Save
    )
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: None)
    monkeypatch.setattr(PagamentoDialog, "exec", lambda _dialogo: 0)
    venda = _preparar_venda()
    venda.desconto_total = 10
    venda._modificacoes_nao_salvas = True
    rejeicoes = []
    monkeypatch.setattr(venda, "reject", lambda: rejeicoes.append(True))

    if fechar == "janela":
        evento = QCloseEvent()
        venda.closeEvent(evento)
        assert not evento.isAccepted()
    else:
        venda._cancelar_venda()
        assert not rejeicoes

    assert venda._modificacoes_nao_salvas


@pytest.mark.parametrize("fechar", ["janela", "cancelar"])
@pytest.mark.usefixtures("app", "banco_vendas")
def test_cancelar_pagamento_nao_descarta_venda(monkeypatch, fechar):
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Save
    )
    monkeypatch.setattr(PagamentoDialog, "exec", lambda _dialogo: 0)
    venda = _preparar_venda()
    venda._modificacoes_nao_salvas = True
    rejeicoes = []
    monkeypatch.setattr(venda, "reject", lambda: rejeicoes.append(True))

    if fechar == "janela":
        evento = QCloseEvent()
        venda.closeEvent(evento)
        assert not evento.isAccepted()
    else:
        venda._cancelar_venda()
        assert not rejeicoes

    assert venda._modificacoes_nao_salvas


@pytest.mark.parametrize("fechar", ["janela", "cancelar"])
@pytest.mark.usefixtures("app")
def test_salvar_ao_fechar_mantem_venda_confirmada(banco_vendas, monkeypatch, fechar):
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Save
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)

    def executar_pagamento(dialogo):
        dialogo._validar_e_aceitar()
        return dialogo.result()

    monkeypatch.setattr(PagamentoDialog, "exec", executar_pagamento)
    venda = _preparar_venda()
    venda._modificacoes_nao_salvas = True

    if fechar == "janela":
        evento = QCloseEvent()
        venda.closeEvent(evento)
        assert evento.isAccepted()
    else:
        venda._cancelar_venda()

    assert venda.result() == QDialog.DialogCode.Accepted
    assert banco_vendas.get_connection().execute(
        "SELECT total_centavos FROM vendas"
    ).fetchone() == (1000,)
