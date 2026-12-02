"""Padrão da barra Ações das listagens."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mainerp.data.models.cliente import Cliente
from mainerp.ui.listagem_modelo import (
    ATALHO_DESTRUTIVO,
    Acao,
    configurar_modelo,
    definir_ativacao,
    linha_selecionada,
)
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.views import cliente_view, pedido_view


@pytest.fixture
def app():
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    aplicar_tema(app, "light")
    return app


def _listagem(extra: QWidget | None = None):
    view = QWidget()
    layout = QVBoxLayout(view)
    busca = QLineEdit()
    grupo = QGroupBox("Ações")
    barra = QHBoxLayout(grupo)
    botoes = {
        nome: QPushButton(nome)
        for nome in ("Novo", "Editar", "Excluir", "Imprimir", "Relatório")
    }
    for botao in botoes.values():
        barra.addWidget(botao)
    if extra is not None:
        barra.addWidget(extra)
    tabela = QTableWidget(2, 1)
    for linha in range(2):
        tabela.setItem(linha, 0, QTableWidgetItem(str(linha + 1)))
    layout.addWidget(busca)
    layout.addWidget(grupo)
    layout.addWidget(tabela)
    return view, tabela, busca, grupo, botoes


def _configurar(view, tabela, busca, botoes):
    configurar_modelo(
        view,
        tabela,
        busca,
        acoes=[
            Acao(botoes["Novo"], "plus", "Ctrl+N"),
            Acao(botoes["Editar"], "pencil", "Ctrl+E", "Editar registro"),
        ],
        destrutivas=[Acao(botoes["Excluir"], "trash-2", ATALHO_DESTRUTIVO)],
        saidas=[
            Acao(botoes["Imprimir"], "printer", "Ctrl+P"),
            Acao(botoes["Relatório"], "file-text"),
        ],
    )


def _sequencia(grupo: QGroupBox) -> list[str]:
    barra = grupo.layout()
    assert barra is not None
    sequencia = []
    for indice in range(barra.count()):
        item = barra.itemAt(indice)
        assert item is not None
        widget = item.widget()
        if item.spacerItem() is not None:
            sequencia.append("<->")
        elif isinstance(widget, QPushButton):
            sequencia.append(f"{widget.text()}:{widget.property('class')}")
        elif isinstance(widget, QFrame):
            sequencia.append("|")
    return sequencia


def test_barra_segue_ordem_cores_e_dicas_do_padrao(app):
    view, tabela, busca, grupo, botoes = _listagem()
    _configurar(view, tabela, busca, botoes)

    assert _sequencia(grupo) == [
        "Novo:primary",
        "Editar:secondary",
        "|",
        "Excluir:danger",
        "<->",
        "Pesquisar:secondary",
        "|",
        "Imprimir:secondary",
        "Relatório:secondary",
    ]
    assert botoes["Editar"].toolTip() == "Editar registro (Ctrl+E)"
    assert botoes["Excluir"].toolTip() == "Excluir (Delete)"
    assert botoes["Relatório"].toolTip() == "Relatório"
    assert all(not botao.icon().isNull() for botao in botoes.values())
    separador = grupo.findChild(QFrame)
    assert separador is not None
    assert separador.property("class") == "separador-acoes"
    view.deleteLater()


def test_barra_recusa_item_fora_do_padrao(app):
    view, tabela, busca, _grupo, botoes = _listagem(QLabel("ajuda"))
    with pytest.raises(RuntimeError, match="fora do padrão"):
        _configurar(view, tabela, busca, botoes)
    view.deleteLater()


def test_delete_age_so_na_grade_e_no_modo_destrutivo(app):
    view, tabela, busca, _grupo, botoes = _listagem()
    _configurar(view, tabela, busca, botoes)
    cliques = []
    botoes["Excluir"].clicked.connect(lambda: cliques.append(True))
    view.show()
    app.processEvents()

    busca.setFocus()
    QTest.keyClick(busca, Qt.Key.Key_Delete)
    assert cliques == []

    tabela.setFocus()
    QTest.keyClick(tabela, Qt.Key.Key_Delete)
    assert cliques == [True]

    definir_ativacao(botoes["Excluir"], False, "registro")
    QTest.keyClick(tabela, Qt.Key.Key_Delete)
    assert cliques == [True]
    view.close()


def test_botao_unico_alterna_inativar_e_reativar(app):
    botao = QPushButton()
    definir_ativacao(botao, None, "cliente")
    assert (botao.text(), botao.property("class"), botao.isEnabled()) == (
        "Inativar",
        "danger",
        False,
    )
    definir_ativacao(botao, True, "cliente")
    assert (botao.text(), botao.property("class"), botao.isEnabled()) == (
        "Inativar",
        "danger",
        True,
    )
    assert botao.toolTip() == "Inativar cliente (Delete)"
    definir_ativacao(botao, False, "cliente")
    assert (botao.text(), botao.property("class"), botao.isEnabled()) == (
        "Reativar",
        "secondary",
        True,
    )
    assert botao.toolTip() == "Reativar cliente"
    assert botao.property("icone_listagem") == "rotate-ccw"


def _selecionar(app, tabela: QTableWidget, linha: int) -> None:
    tabela.selectRow(linha)
    app.processEvents()


def test_clientes_habilitam_acoes_e_alternam_ativacao(app, monkeypatch):
    clientes = [
        Cliente(id=1, nome="ALFA", ativo=True),
        Cliente(id=2, nome="BETA", ativo=False),
    ]
    monkeypatch.setattr(
        cliente_view.Cliente, "buscar_todos", lambda apenas_ativos=True: clientes
    )
    view = cliente_view.ClienteView()
    chamadas = []
    monkeypatch.setattr(view, "_inativar_cliente", lambda: chamadas.append("inativar"))
    monkeypatch.setattr(view, "_reativar_cliente", lambda: chamadas.append("reativar"))
    tabela = view.tabela_clientes
    linhas = {tabela.item(linha, 0).text(): linha for linha in range(tabela.rowCount())}

    app.processEvents()
    assert linha_selecionada(tabela) == 0

    _selecionar(app, tabela, linhas["1"])
    assert view.btn_editar.isEnabled()
    assert view.btn_ativacao.text() == "Inativar"
    view.btn_ativacao.click()

    _selecionar(app, tabela, linhas["2"])
    assert view.btn_ativacao.text() == "Reativar"
    assert view.btn_ativacao.property("class") == "secondary"
    view.btn_ativacao.click()
    assert chamadas == ["inativar", "reativar"]

    clientes.clear()
    view._carregar_clientes()
    app.processEvents()
    assert tabela.rowCount() == 0
    assert not view.btn_editar.isEnabled()
    assert not view.btn_ativacao.isEnabled()
    view.deleteLater()


def test_condicionais_habilitam_acoes_conforme_status(app, monkeypatch):
    from datetime import date

    from mainerp.data.models.condicional import Condicional
    from mainerp.ui.views import condicional_view

    hoje = date.today().isoformat()

    def condicional(id_, status):
        # Mesmo formato de Condicional.buscar_todas().
        return (id_, 7, hoje, hoje, status, "", 0.0, "Maria", 1)

    dados = [condicional(20, "ativa"), condicional(21, "devolvida")]
    monkeypatch.setattr(Condicional, "buscar_todas", staticmethod(lambda: list(dados)))
    monkeypatch.setattr(Condicional, "buscar_por_id", staticmethod(lambda _id: None))
    monkeypatch.setattr(
        condicional_view, "criar_pasta_se_nao_existir", lambda _pasta: None
    )
    view = condicional_view.CondicionalView()
    view.combo_status.setCurrentText("Todos")
    view._filtrar_condicionais()
    tabela = view.tabela_condicionais
    linhas = {tabela.item(linha, 0).text(): linha for linha in range(tabela.rowCount())}
    acoes_da_ativa = (
        view.btn_editar_condicional,
        view.btn_converter_venda,
        view.btn_marcar_devolvida,
        view.btn_excluir,
    )

    _selecionar(app, tabela, linhas["20"])
    assert all(botao.isEnabled() for botao in (*acoes_da_ativa, view.btn_imprimir))
    _selecionar(app, tabela, linhas["21"])
    assert not any(botao.isEnabled() for botao in acoes_da_ativa)
    assert view.btn_imprimir.isEnabled()
    view.deleteLater()


def test_pedidos_habilitam_acoes_conforme_status(app, monkeypatch):
    def pedido(id_, status):
        return (id_, 1, "2026-01-10", None, 100.0, 0.0, "", status, 0.0, "Fornecedor")

    pedidos = [pedido(10, "pendente"), pedido(11, "recebido"), pedido(12, "cancelado")]
    monkeypatch.setattr(
        pedido_view.Pedido, "buscar_para_listagem", lambda *_args: pedidos
    )
    view = pedido_view.PedidoView()
    view.combo_status.setCurrentText("Todos")
    app.processEvents()
    tabela = view.tabela_pedidos
    linhas = {tabela.item(linha, 0).text(): linha for linha in range(tabela.rowCount())}

    def estado():
        return [
            botao.isEnabled()
            for botao in (
                view.btn_editar,
                view.btn_receber,
                view.btn_cancelar,
                view.btn_imprimir,
            )
        ]

    assert linha_selecionada(tabela) == 0
    _selecionar(app, tabela, linhas["10"])
    assert estado() == [True, True, True, True]
    _selecionar(app, tabela, linhas["11"])
    assert estado() == [False, False, False, True]
    _selecionar(app, tabela, linhas["12"])
    assert estado() == [False, False, False, True]
    assert view.btn_novo_pedido.isEnabled()

    pedidos.clear()
    view._carregar_dados()
    app.processEvents()
    assert estado() == [False, False, False, False]
    view.deleteLater()


def test_chave_alfabetica_ignora_acentos_e_caixa(app):
    from mainerp.ui.table_items import TextoTableWidgetItem, chave_alfabetica

    nomes = ["ZECA", "ÉRICA", "ana", "ÁLVARO", "Bruno"]
    assert sorted(nomes, key=chave_alfabetica) == [
        "ÁLVARO",
        "ana",
        "Bruno",
        "ÉRICA",
        "ZECA",
    ]
    assert TextoTableWidgetItem("ÁGUA") < TextoTableWidgetItem("BOLA")


def test_selecionar_topo_vai_para_a_primeira_linha(app):
    from mainerp.ui.listagem_modelo import acompanhar_selecao, selecionar_topo

    view, tabela, _busca, _grupo, _botoes = _listagem()
    acompanhar_selecao(tabela, lambda: None)
    app.processEvents()
    assert linha_selecionada(tabela) == 0
    _selecionar(app, tabela, 1)
    assert linha_selecionada(tabela) == 1

    selecionar_topo(view)
    app.processEvents()
    assert linha_selecionada(tabela) == 0
    view.deleteLater()


def test_clientes_abrem_em_ordem_alfabetica(app, monkeypatch):
    clientes = [
        Cliente(id=1, nome="ZECA"),
        Cliente(id=2, nome="ÉRICA"),
        Cliente(id=3, nome="ÁLVARO"),
        Cliente(id=4, nome="BRUNO"),
    ]
    monkeypatch.setattr(
        cliente_view.Cliente, "buscar_todos", lambda apenas_ativos=True: clientes
    )
    view = cliente_view.ClienteView()
    app.processEvents()
    tabela = view.tabela_clientes
    nomes = [tabela.item(linha, 1).text() for linha in range(tabela.rowCount())]
    assert nomes == ["ÁLVARO", "BRUNO", "ÉRICA", "ZECA"]
    assert linha_selecionada(tabela) == 0
    view.deleteLater()


def test_cabecalho_mostra_so_o_nome_da_tela(app, monkeypatch):
    from PyQt6.QtWidgets import QLabel

    monkeypatch.setattr(
        cliente_view.Cliente, "buscar_todos", lambda apenas_ativos=True: []
    )
    view = cliente_view.ClienteView()
    destaques = [
        label.text()
        for label in view.findChildren(QLabel)
        if label.property("class") in ("title", "subtitle")
    ]
    assert destaques == ["Clientes"]
    view.deleteLater()


def test_caixa_e_f11_alternam_inativos(app, monkeypatch):
    consultas = []

    def buscar(apenas_ativos=True):
        consultas.append(apenas_ativos)
        return []

    monkeypatch.setattr(cliente_view.Cliente, "buscar_todos", buscar)
    view = cliente_view.ClienteView()
    assert view.chk_inativos.text() == "Mostrar inativos (F11)"
    assert not view.chk_inativos.isChecked()
    assert consultas[-1] is True

    view.chk_inativos.setChecked(True)
    assert view.mostrar_inativos and consultas[-1] is False

    QTest.keyClick(view, Qt.Key.Key_F11)
    assert not view.chk_inativos.isChecked()
    assert not view.mostrar_inativos and consultas[-1] is True
    view.deleteLater()


def test_visto_da_caixa_usa_a_cor_do_token():
    from mainerp.ui.styles import ICONE_VISTO_CHECKBOX
    from mainerp.ui.theme_tokens import CLARO, ESCURO

    svg = ICONE_VISTO_CHECKBOX.read_text(encoding="utf-8")
    for cores in (CLARO, ESCURO):
        assert f'stroke="{cores.button_semantic_text}"' in svg
