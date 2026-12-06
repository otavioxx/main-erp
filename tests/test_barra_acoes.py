"""Padrão da barra Ações das listagens."""

import pytest
from auxiliares import texto_celula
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
    NOME_BARRA_ACOES,
    Acao,
    configurar_modelo,
    criar_barra,
    definir_ativacao,
    linha_selecionada,
)
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.views import cliente_view, pedido_view


@pytest.fixture
def app(app: QApplication) -> QApplication:
    aplicar_tema(app, "light")
    return app


def _listagem(extra: QWidget | None = None):
    view = QWidget()
    layout = QVBoxLayout(view)
    busca = QLineEdit()
    grupo = criar_barra(NOME_BARRA_ACOES)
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


def _configurar(view, tabela, busca, botoes, acao_padrao=None):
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
        acao_padrao=acao_padrao,
    )


def _sequencia(grupo: QFrame) -> list[str]:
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
    QTest.keyClick(busca, Qt.Key.Key_Delete)  # type: ignore[reportCallIssue]
    assert cliques == []

    tabela.setFocus()
    QTest.keyClick(tabela, Qt.Key.Key_Delete)  # type: ignore[reportCallIssue]
    assert cliques == [True]

    definir_ativacao(botoes["Excluir"], False, "registro")
    QTest.keyClick(tabela, Qt.Key.Key_Delete)  # type: ignore[reportCallIssue]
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
    view.btn_editar.clicked.disconnect()
    view.btn_editar.clicked.connect(lambda: chamadas.append("editar"))
    tabela = view.tabela_clientes
    linhas = {
        texto_celula(tabela, linha, 0): linha for linha in range(tabela.rowCount())
    }

    app.processEvents()
    assert linha_selecionada(tabela) == 0

    _selecionar(app, tabela, linhas["1"])
    assert view.btn_editar.isEnabled()
    view.show()
    view.activateWindow()
    tabela.setFocus()
    app.processEvents()
    QTest.keyClick(tabela, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    assert view.btn_ativacao.text() == "Inativar"
    view.btn_ativacao.click()

    _selecionar(app, tabela, linhas["2"])
    assert view.btn_ativacao.text() == "Reativar"
    assert view.btn_ativacao.property("class") == "secondary"
    view.btn_ativacao.click()
    assert chamadas == ["editar", "inativar", "reativar"]

    clientes.clear()
    view._carregar_clientes()
    app.processEvents()
    assert tabela.rowCount() == 0
    assert not view.btn_editar.isEnabled()
    assert not view.btn_ativacao.isEnabled()
    view.close()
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
    linhas = {
        texto_celula(tabela, linha, 0): linha for linha in range(tabela.rowCount())
    }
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
    linhas = {
        texto_celula(tabela, linha, 0): linha for linha in range(tabela.rowCount())
    }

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


def test_clique_na_barra_nao_tira_o_foco_da_grade(app, monkeypatch):
    pedidos = [
        (10, 1, "2026-01-10", None, 100.0, 0.0, "", "pendente", 0.0, "Fornecedor")
    ]
    monkeypatch.setattr(
        pedido_view.Pedido, "buscar_para_listagem", lambda *_args: pedidos
    )
    view = pedido_view.PedidoView()
    view.show()
    view.activateWindow()
    app.processEvents()
    botoes = (
        view.btn_novo_pedido,
        view.btn_editar,
        view.btn_receber,
        view.btn_cancelar,
        view.btn_imprimir,
        view.btn_exportar,
    )
    assert all(b.focusPolicy() == Qt.FocusPolicy.TabFocus for b in botoes)
    tabela = view.tabela_pedidos
    tabela.setFocus()
    app.processEvents()
    view.btn_editar.clicked.disconnect()
    clicado = []
    view.btn_editar.clicked.connect(lambda: clicado.append(True))

    QTest.mouseClick(view.btn_editar, Qt.MouseButton.LeftButton)  # type: ignore[reportCallIssue]
    app.processEvents()

    assert clicado == [True]
    assert tabela.hasFocus()
    view.close()
    view.deleteLater()


def test_enter_e_duplo_clique_acionam_a_acao_padrao(app):
    view, tabela, busca, _grupo, botoes = _listagem()
    _configurar(view, tabela, busca, botoes, acao_padrao=botoes["Editar"])
    acionado: list[bool] = []
    botoes["Editar"].clicked.connect(lambda: acionado.append(True))
    view.show()
    view.activateWindow()
    app.processEvents()
    assert view.focusProxy() is tabela
    tabela.setFocus()
    tabela.selectRow(0)
    app.processEvents()

    QTest.keyClick(tabela, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    QTest.keyClick(tabela, Qt.Key.Key_Enter)  # type: ignore[reportCallIssue]
    modelo = tabela.model()
    assert modelo is not None
    tabela.doubleClicked.emit(modelo.index(0, 0))
    assert acionado == [True, True, True]

    # Sem linha selecionada ou com a ação desativada, nada acontece.
    botoes["Editar"].setEnabled(False)
    QTest.keyClick(tabela, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    botoes["Editar"].setEnabled(True)
    tabela.clearSelection()
    QTest.keyClick(tabela, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    assert acionado == [True, True, True]
    view.close()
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
    nomes = [texto_celula(tabela, linha, 1) for linha in range(tabela.rowCount())]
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

    QTest.keyClick(view, Qt.Key.Key_F11)  # type: ignore[reportCallIssue]
    assert not view.chk_inativos.isChecked()
    assert not view.mostrar_inativos and consultas[-1] is True
    view.deleteLater()


def test_visto_da_caixa_usa_a_cor_do_token():
    from mainerp.ui.styles import ICONE_VISTO_CHECKBOX
    from mainerp.ui.theme_tokens import CLARO, ESCURO

    svg = ICONE_VISTO_CHECKBOX.read_text(encoding="utf-8")
    for cores in (CLARO, ESCURO):
        assert f'stroke="{cores.button_semantic_text}"' in svg


def test_seta_da_lista_usa_o_texto_secundario_de_cada_tema():
    from mainerp.ui.styles import ICONES_SETA_LISTA
    from mainerp.ui.theme_tokens import CLARO, ESCURO

    for tema, cores in (("light", CLARO), ("dark", ESCURO)):
        svg = ICONES_SETA_LISTA[tema].read_text(encoding="utf-8")
        assert f'stroke="{cores.text_secondary}"' in svg


def test_limpar_filtros_ativo_so_com_filtro_aplicado(app, monkeypatch):
    from mainerp.ui.listagem_modelo import NOME_BARRA_FILTROS

    monkeypatch.setattr(
        cliente_view.Cliente, "buscar_todos", lambda apenas_ativos=True: []
    )
    view = cliente_view.ClienteView()
    assert view.findChild(QFrame, NOME_BARRA_FILTROS) is not None
    assert not view.findChildren(QGroupBox)
    assert not view.btn_limpar.isEnabled()

    view.busca_edit.setText("ana")
    assert view.btn_limpar.isEnabled()
    view.busca_edit.clear()
    assert not view.btn_limpar.isEnabled()

    view.chk_inativos.setChecked(True)
    assert view.btn_limpar.isEnabled()
    view.btn_limpar.click()
    assert not view.chk_inativos.isChecked()
    assert not view.btn_limpar.isEnabled()
    view.deleteLater()


def test_limpar_filtros_volta_condicionais_ao_estado_de_abertura(app, monkeypatch):
    from mainerp.data.models.condicional import Condicional
    from mainerp.ui.views import condicional_view

    monkeypatch.setattr(Condicional, "buscar_todas", staticmethod(lambda: []))
    monkeypatch.setattr(
        condicional_view, "criar_pasta_se_nao_existir", lambda _pasta: None
    )
    view = condicional_view.CondicionalView()
    assert view.combo_status.currentText() == "Ativas"
    assert not view.btn_limpar.isEnabled()

    view.combo_status.setCurrentText("Todos")
    assert view.btn_limpar.isEnabled()
    view.btn_limpar.click()
    assert view.combo_status.currentText() == "Ativas"
    assert not view.btn_limpar.isEnabled()
    view.deleteLater()


def test_clientes_buscam_por_nome_codigo_e_documento(app, monkeypatch):
    clientes = [
        Cliente(id=7, nome="JOSÉ SILVA", cpf_cnpj="123.456.789-00"),
        Cliente(id=8, nome="MARIA", cpf_cnpj="987.654.321-00", telefone="1234"),
    ]
    monkeypatch.setattr(
        cliente_view.Cliente, "buscar_todos", lambda apenas_ativos=True: clientes
    )
    view = cliente_view.ClienteView()
    tabela = view.tabela_clientes

    def nomes():
        return [texto_celula(tabela, linha, 1) for linha in range(tabela.rowCount())]

    rotulos = {b.text() for b in view.findChildren(QPushButton)}
    assert {"Código (F3)", "CPF/CNPJ (F4)"} <= rotulos

    view.busca_edit.setText("jose")
    assert nomes() == ["JOSÉ SILVA"]
    view.busca_edit.setText("1234")
    assert nomes() == []
    view.busca_edit.clear()

    view._buscar_por_codigo("8")
    assert nomes() == ["MARIA"]
    assert view.btn_limpar.isEnabled()
    view._buscar_por_documento("12345678900")
    assert nomes() == ["JOSÉ SILVA"]

    view.btn_limpar.click()
    assert nomes() == ["JOSÉ SILVA", "MARIA"]
    assert not view.btn_limpar.isEnabled()
    view.deleteLater()


def test_produtos_buscam_so_pelo_nome(app, monkeypatch):
    from mainerp.data.models.produto import Produto
    from mainerp.ui.views import produto_view

    produtos = [
        Produto(id=1, nome="CAMISA AZUL", cor="VERDE", estoque=1),
        Produto(id=2, nome="CALÇA VERDE", cor="AZUL", estoque=1),
    ]
    monkeypatch.setattr(
        produto_view.Produto, "buscar_todos", lambda apenas_ativos=True: produtos
    )
    view = produto_view.ProdutoView()
    tabela = view.tabela_produtos
    view.busca_edit.setText("azul")
    assert [texto_celula(tabela, r, 1) for r in range(tabela.rowCount())] == [
        "CAMISA AZUL"
    ]
    view.busca_edit.setText("calca")
    assert [texto_celula(tabela, r, 1) for r in range(tabela.rowCount())] == [
        "CALÇA VERDE"
    ]
    view.deleteLater()


def test_pedidos_buscam_por_numero_fora_do_periodo(app, monkeypatch):
    def pedido(id_, data, status):
        return (id_, 1, data, None, 100.0, 0.0, "", status, 0.0, "FORNEC")

    todos = [
        pedido(10, "2026-01-10", "recebido"),
        pedido(11, "2020-05-01", "cancelado"),
    ]

    def buscar(data_inicio, data_fim, fornecedor_id, status):
        return [p for p in todos if not data_inicio or p[2] >= "2026-01-01"]

    monkeypatch.setattr(pedido_view.Pedido, "buscar_para_listagem", buscar)
    avisos = []
    monkeypatch.setattr(
        pedido_view.QMessageBox, "warning", lambda *args: avisos.append(args[2])
    )
    view = pedido_view.PedidoView()
    assert "Nº do pedido (F3)" in {b.text() for b in view.findChildren(QPushButton)}

    view._buscar_por_numero("99")
    assert avisos == ["Nenhum pedido encontrado com o número 99."]

    view._buscar_por_numero("11")
    tabela = view.tabela_pedidos
    assert [texto_celula(tabela, r, 0) for r in range(tabela.rowCount())] == ["11"]
    assert view.data_inicio.text() == "" and view.combo_status.currentText() == "Todos"
    assert view.btn_limpar.isEnabled()
    app.processEvents()
    assert view.btn_imprimir.isEnabled()
    view.deleteLater()


def test_produtos_filtram_por_cor_e_tamanho(app, monkeypatch):
    from mainerp.data.models.produto import Produto
    from mainerp.ui.views import produto_view

    produtos = [
        Produto(id=1, nome="CAMISA", cor="AZUL", tamanho="M", estoque=1),
        Produto(id=2, nome="CAMISA", cor="Azul", tamanho="GG", estoque=1),
        Produto(id=3, nome="CALÇA", cor="PRETO", tamanho="38", estoque=1),
        Produto(id=4, nome="CALÇA", cor="PRETO", tamanho="P", estoque=1),
        Produto(id=5, nome="BONÉ", cor="", tamanho="ÚNICO", estoque=1),
    ]
    monkeypatch.setattr(
        produto_view.Produto, "buscar_todos", lambda apenas_ativos=True: produtos
    )
    view = produto_view.ProdutoView()
    tabela = view.tabela_produtos

    def ids():
        return sorted(int(texto_celula(tabela, r, 0)) for r in range(tabela.rowCount()))

    cores = [view.combo_cor.itemText(i) for i in range(view.combo_cor.count())]
    assert cores == ["Todas", "AZUL", "PRETO"]
    tamanhos = [
        view.combo_tamanho.itemText(i) for i in range(view.combo_tamanho.count())
    ]
    assert tamanhos == ["Todos", "P", "M", "GG", "38", "ÚNICO"]

    view.combo_cor.setCurrentText("AZUL")
    assert ids() == [1, 2]
    assert view.btn_limpar.isEnabled()
    view.combo_tamanho.setCurrentText("GG")
    assert ids() == [2]
    view.combo_cor.setCurrentText("PRETO")
    assert ids() == []

    view.btn_limpar.click()
    assert view.combo_cor.currentText() == "Todas"
    assert view.combo_tamanho.currentText() == "Todos"
    assert ids() == [1, 2, 3, 4, 5]
    assert not view.btn_limpar.isEnabled()

    view.combo_tamanho.setCurrentText("38")
    view._carregar_produtos()
    assert view.combo_tamanho.currentText() == "38"
    view.deleteLater()


def test_listas_de_cor_e_tamanho_rolam_e_mostram_o_item_inteiro(app, monkeypatch):
    from mainerp.data.models.produto import Produto
    from mainerp.ui.listagem_modelo import LINHAS_VISIVEIS_FILTRO
    from mainerp.ui.views import produto_view

    produtos = [
        Produto(id=i, nome="CAMISA", cor="VERDE ÁGUA ESCURO", tamanho=str(30 + i))
        for i in range(1, 25)
    ]
    monkeypatch.setattr(
        produto_view.Produto, "buscar_todos", lambda apenas_ativos=True: produtos
    )
    view = produto_view.ProdutoView()
    assert "combobox-popup: 0" in app.styleSheet()
    for combo in (view.combo_cor, view.combo_tamanho):
        assert combo.maxVisibleItems() == LINHAS_VISIVEIS_FILTRO
    lista = view.combo_cor.view()
    assert lista is not None
    assert lista.minimumWidth() >= lista.sizeHintForColumn(0)
    view.deleteLater()


def test_cadastro_de_produto_pede_cor_antes_do_tamanho(app):
    from mainerp.ui.dialogs.produto_dialog import ProdutoDialog

    dialogo = ProdutoDialog()
    campos = dialogo.campos_navegacao
    assert campos.index(dialogo.cor_combo) < campos.index(dialogo.tamanho_combo)
    dialogo.deleteLater()
