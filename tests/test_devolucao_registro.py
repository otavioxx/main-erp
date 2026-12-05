import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.core.config import Config
from mainerp.core.exceptions import ErroERP
from mainerp.data.database import Database
from mainerp.data.models import devolucao as devolucao_model
from mainerp.data.models.venda import Venda

Devolucao = devolucao_model.Devolucao


@pytest.fixture
def banco(tmp_path, monkeypatch):
    banco = Database(str(tmp_path / "devolucoes.db"))
    for alvo in (
        "mainerp.data.models.devolucao.obter_database",
        "mainerp.data.database_utils.obter_database",
        "mainerp.data.models.base_model.obter_database",
        "mainerp.data.models.venda.obter_database",
        "mainerp.data.models.vale_troca.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (7, 'Maria')")
        cursor.executemany(
            "INSERT INTO produtos (id, nome, preco_venda_centavos, estoque) "
            "VALUES (?, ?, ?, ?)",
            [(1, "Camisa", 10000, 5), (2, "Calça", 20000, 5)],
        )
    yield banco
    banco.close_connection()


def _venda(
    banco,
    forma="Dinheiro",
    status="concluida",
    desconto=3000,
    venda_id=42,
    data=None,
):
    with banco.transacao() as cursor:
        cursor.execute(
            """
            INSERT INTO vendas
            (id, cliente_id, data_venda, forma_pagamento, status,
             total_centavos, desconto_centavos)
            VALUES (?, 7, ?, ?, ?, ?, ?)
            """,
            (venda_id, data or date.today(), forma, status, 50000 - desconto, desconto),
        )
        cursor.executemany(
            "INSERT INTO itens_venda (id, venda_id, produto_id, quantidade, "
            "preco_unitario_centavos) VALUES (?, ?, ?, ?, ?)",
            [
                (venda_id * 10 + 1, venda_id, 1, 1, 10000),
                (venda_id * 10 + 2, venda_id, 2, 2, 20000),
            ],
        )
    return venda_id * 10 + 1, venda_id * 10 + 2


def _estoques(banco):
    return dict(banco.get_connection().execute("SELECT id, estoque FROM produtos"))


def test_registrar_grava_devolucao_itens_e_devolve_estoque(banco):
    camisa, calca = _venda(banco)

    devolucao_id = Devolucao.registrar(42, {camisa: 1, calca: 1}, "Pix", "tamanho")

    conexao = banco.get_connection()
    assert conexao.execute(
        """
        SELECT venda_id, cliente_id, data_devolucao, valor_total_centavos,
               valor_abatido_centavos, valor_ressarcido_centavos,
               forma_ressarcimento, observacao
        FROM devolucoes WHERE id = ?
        """,
        (devolucao_id,),
    ).fetchone() == (42, 7, date.today().isoformat(), 28200, 0, 28200, "Pix", "tamanho")
    assert conexao.execute(
        "SELECT item_venda_id, produto_id, quantidade, valor_centavos "
        "FROM itens_devolucao ORDER BY id"
    ).fetchall() == [(camisa, 1, 1, 9400), (calca, 2, 1, 18800)]
    assert _estoques(banco) == {1: 6, 2: 6}


def test_devolucoes_parciais_somam_o_valor_da_venda(banco):
    camisa, calca = _venda(banco)

    Devolucao.registrar(42, {calca: 1}, "Dinheiro")
    Devolucao.registrar(42, {camisa: 1, calca: 1}, "Cartão")

    assert banco.get_connection().execute(
        "SELECT SUM(valor_total_centavos) FROM devolucoes"
    ).fetchone() == (47000,)
    with pytest.raises(ErroERP, match="acima do disponível"):
        Devolucao.registrar(42, {calca: 1}, "Dinheiro")
    assert _estoques(banco) == {1: 6, 2: 7}


@pytest.mark.parametrize("forma", ["Boleto", None])
def test_registrar_recusa_forma_invalida_quando_ha_ressarcimento(banco, forma):
    camisa, _calca = _venda(banco)

    with pytest.raises(ErroERP, match="ressarcimento inválida"):
        Devolucao.registrar(42, {camisa: 1}, forma)

    assert banco.get_connection().execute(
        "SELECT COUNT(*) FROM devolucoes"
    ).fetchone() == (0,)
    assert _estoques(banco) == {1: 5, 2: 5}


def test_falha_no_estoque_desfaz_toda_a_devolucao(banco):
    camisa, _calca = _venda(banco)
    with banco.transacao() as cursor:
        cursor.execute(
            """
            CREATE TRIGGER falhar_estoque BEFORE UPDATE OF estoque ON produtos
            BEGIN SELECT RAISE(ABORT, 'falha simulada'); END
            """
        )

    with pytest.raises(Exception, match="falha simulada"):
        Devolucao.registrar(42, {camisa: 1}, "Dinheiro")

    conexao = banco.get_connection()
    assert conexao.execute("SELECT COUNT(*) FROM devolucoes").fetchone() == (0,)
    assert conexao.execute("SELECT COUNT(*) FROM itens_devolucao").fetchone() == (0,)


def test_listar_filtra_periodo_e_traz_dados_do_comprovante(banco):
    camisa, _calca = _venda(banco)
    with banco.transacao() as cursor:
        cursor.execute("UPDATE produtos SET cor = 'Azul', tamanho = 'M' WHERE id = 1")
    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Dinheiro")
    hoje = date.today()

    assert Devolucao.listar(hoje, hoje) == [
        (devolucao_id, hoje.isoformat(), 42, "Maria", 9400, "Dinheiro")
    ]
    assert Devolucao.listar(hoje + timedelta(days=1), None) == []
    dados = Devolucao.dados_comprovante(devolucao_id)
    assert dados["cliente_nome"] == "Maria"
    assert dados["itens"] == [(1, "Camisa", "Azul", "M", 1, 9400)]
    with pytest.raises(ErroERP, match="não encontrada"):
        Devolucao.dados_comprovante(999)


def _logo_png() -> bytes:
    import io

    from PIL import Image as PILImage

    saida = io.BytesIO()
    PILImage.new("RGB", (120, 120), "navy").save(saida, format="PNG")
    return saida.getvalue()


@pytest.mark.parametrize("com_logo", [False, True])
def test_comprovante_em_pdf_e_gerado(banco, tmp_path, monkeypatch, caplog, com_logo):
    from mainerp.reports import print_devolucao

    camisa, _calca = _venda(banco)
    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Dinheiro", "<obs & teste>")
    logo = _logo_png() if com_logo else None
    monkeypatch.setattr(
        print_devolucao.Empresa,
        "buscar",
        staticmethod(lambda: SimpleNamespace(nome="Loja", cnpj="", logo=logo)),
    )

    arquivo = print_devolucao.PrintDevolucao.gerar_comprovante(
        devolucao_id, str(tmp_path / "relatorios")
    )

    with open(arquivo, "rb") as pdf:
        conteudo = pdf.read()
    assert conteudo.startswith(b"%PDF")
    assert "Erro ao processar logo" not in caplog.text
    assert (b"/Subtype /Image" in conteudo) is com_logo


def test_venda_com_devolucao_nao_pode_ser_excluida_cancelada_nem_alterada(banco):
    camisa, _calca = _venda(banco)
    Devolucao.registrar(42, {camisa: 1}, "Dinheiro")
    venda = Venda.buscar_por_id(42)
    assert venda is not None

    assert venda.pode_ser_excluida() == (
        False,
        "Venda possui devolução e não pode ser excluída",
    )
    with pytest.raises(ErroERP, match="devolução e não pode ser cancelada"):
        venda.cancelar()
    with pytest.raises(ErroERP, match="excluída"):
        venda.excluir()
    venda.observacao = "alterada"
    with pytest.raises(ErroERP, match="não pode ser alterada"):
        venda.salvar()
    assert banco.get_connection().execute(
        "SELECT status, observacao FROM vendas WHERE id = 42"
    ).fetchone() == ("concluida", "")


def test_venda_sem_devolucao_continua_podendo_ser_excluida(banco):
    _venda(banco)
    venda = Venda.buscar_por_id(42)
    assert venda is not None

    assert venda.pode_ser_excluida() == (True, "")


@pytest.mark.parametrize(
    ("salvo", "esperado"),
    [(None, 30), (15, 15), (0, 30), (400, 30), ("10", 30), (True, 30)],
)
def test_prazo_de_devolucao_padrao_e_valores_invalidos(tmp_path, salvo, esperado):
    arquivo = tmp_path / "config.json"
    if salvo is not None:
        arquivo.write_text(
            json.dumps({"returns": {"deadline_days": salvo}}), encoding="utf-8"
        )

    assert Config(str(arquivo)).obter_prazo_devolucao() == esperado


def test_salvar_prazo_preserva_configuracoes_e_recusa_invalido(tmp_path):
    arquivo = tmp_path / "config.json"
    arquivo.write_text(json.dumps({"appearance": {"theme": "dark"}}), encoding="utf-8")
    config = Config(str(arquivo))

    assert config.salvar_prazo_devolucao(45)
    with pytest.raises(ValueError):
        config.salvar_prazo_devolucao(0)

    salvo = json.loads(arquivo.read_text(encoding="utf-8"))
    assert salvo == {"appearance": {"theme": "dark"}, "returns": {"deadline_days": 45}}
    assert Config(str(arquivo)).obter_prazo_devolucao() == 45


def test_salvar_prazo_nao_sobrescreve_configuracao_ilegivel(tmp_path):
    arquivo = tmp_path / "config.json"
    arquivo.write_text("{invalido", encoding="utf-8")

    assert not Config(str(arquivo)).salvar_prazo_devolucao(10)
    assert arquivo.read_text(encoding="utf-8") == "{invalido"


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _venda_namespace(data=None):
    return SimpleNamespace(
        id=42, data_venda=data or date.today(), forma_pagamento="Dinheiro", total=470.0
    )


def test_dialogo_calcula_total_e_registra_devolucao(banco, app, monkeypatch):
    from mainerp.ui.dialogs import devolucao_dialog

    _venda(banco)
    perguntas = []
    monkeypatch.setattr(
        devolucao_dialog.QMessageBox,
        "question",
        lambda *args, **kwargs: (
            perguntas.append(args[1]) or QMessageBox.StandardButton.Yes
        ),
    )
    dialogo = devolucao_dialog.DevolucaoDialog(_venda_namespace(), "Maria")
    dialogo.definir_quantidade(1, 2)

    assert dialogo.total_label.text() == "Total a devolver: R$ 376,00"
    item = dialogo.tabela.item(1, 7)
    assert item is not None and item.text() == "R$ 376,00"
    dialogo._confirmar()

    assert perguntas == ["Confirmar devolução"]
    assert dialogo.devolucao_id is not None
    assert dialogo.result() == 1
    assert _estoques(banco) == {1: 5, 2: 7}
    dialogo.deleteLater()


def test_dialogo_fora_do_prazo_pede_confirmacao(banco, app, monkeypatch):
    from mainerp.ui.dialogs import devolucao_dialog

    _venda(banco, data=date.today() - timedelta(days=40))
    perguntas = []
    monkeypatch.setattr(
        devolucao_dialog.QMessageBox,
        "question",
        lambda *args, **kwargs: (
            perguntas.append(args[2]) or QMessageBox.StandardButton.No
        ),
    )
    monkeypatch.setattr(
        devolucao_dialog.obter_config(), "obter_prazo_devolucao", lambda: 30
    )
    dialogo = devolucao_dialog.DevolucaoDialog(
        _venda_namespace(date.today() - timedelta(days=40))
    )
    dialogo.definir_quantidade(0, 1)

    dialogo._confirmar()

    assert len(perguntas) == 1
    assert (
        "há 40 dias" in perguntas[0] and "prazo de devolução de 30 dias" in perguntas[0]
    )
    assert dialogo.devolucao_id is None
    assert banco.get_connection().execute(
        "SELECT COUNT(*) FROM devolucoes"
    ).fetchone() == (0,)
    dialogo.deleteLater()


def test_dialogo_sem_quantidade_avisa_e_nao_registra(banco, app, monkeypatch):
    from mainerp.ui.dialogs import devolucao_dialog

    _venda(banco)
    avisos = []
    monkeypatch.setattr(
        devolucao_dialog.QMessageBox,
        "warning",
        lambda *args: avisos.append(args[2]),
    )
    dialogo = devolucao_dialog.DevolucaoDialog(_venda_namespace())

    dialogo._confirmar()

    assert avisos == ["Informe a quantidade a devolver."]
    assert dialogo.devolucao_id is None
    dialogo.deleteLater()


def test_listagem_de_devolucoes_mostra_registros_do_periodo(banco, app):
    from mainerp.ui.views.devolucao_view import DevolucaoView

    camisa, _calca = _venda(banco)
    Devolucao.registrar(42, {camisa: 1}, "Pix")

    view = DevolucaoView()

    assert view.tabela.rowCount() == 1
    textos = []
    for coluna in range(6):
        item = view.tabela.item(0, coluna)
        assert item is not None
        textos.append(item.text())
    assert textos[2:] == ["42", "Maria", "R$ 94,00", "Pix"]
    view.busca_cliente.setText("joão")
    assert view.tabela.rowCount() == 0
    view.deleteLater()


def test_listagem_de_devolucoes_segue_o_modelo_e_avisa_data_invalida(banco, app):
    from PyQt6.QtWidgets import QLabel

    from mainerp.ui.formulario import DICA_DATA_INVALIDA
    from mainerp.ui.views.devolucao_view import DevolucaoView

    view = DevolucaoView()
    titulos = [
        label.text()
        for label in view.findChildren(QLabel)
        if label.property("class") in ("title", "subtitle")
    ]
    assert titulos == ["Devoluções"]

    view.data_inicio.setText("31/02/2026")
    assert view.data_inicio.property("class") == "error"
    assert view.data_inicio.toolTip() == DICA_DATA_INVALIDA
    view.data_inicio.setText("")
    assert view.data_inicio.property("class") == ""
    view.deleteLater()


def test_devolucoes_buscam_por_numero_de_qualquer_periodo(banco, app):
    from mainerp.ui.views.devolucao_view import DevolucaoView

    camisa, _calca = _venda(banco)
    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Pix")
    with banco.transacao() as cursor:
        cursor.execute(
            "UPDATE devolucoes SET data_devolucao = '2020-01-01' WHERE id = ?",
            (devolucao_id,),
        )
    view = DevolucaoView()
    assert view.tabela.rowCount() == 0

    view._buscar_por_numero(str(devolucao_id))
    assert view.tabela.rowCount() == 1
    assert _texto(view.tabela, 0, 0) == str(devolucao_id)
    assert view.data_inicio.text() == ""
    assert view.btn_limpar.isEnabled()

    view.btn_limpar.click()
    assert view.tabela.rowCount() == 0
    assert not view.btn_limpar.isEnabled()
    view.deleteLater()


def test_dialogo_de_devolucao_tem_uma_acao_primaria_e_destaca_erro(
    banco, app, monkeypatch
):
    from PyQt6.QtWidgets import QPushButton

    from mainerp.ui.dialogs import devolucao_dialog

    _venda(banco)
    dialogo = devolucao_dialog.DevolucaoDialog(_venda_namespace(), "Maria")
    primarios = [
        botao.text()
        for botao in dialogo.findChildren(QPushButton)
        if botao.property("class") == "primary"
    ]
    assert primarios == ["Registrar devolução"]

    dialogo.definir_quantidade(0, 1)
    assert not dialogo.resumo_label.property("estadoVisual")

    def falhar(*_args, **_kwargs):
        raise ErroERP("Quantidade indisponível.")

    monkeypatch.setattr(devolucao_dialog.Devolucao, "simular", falhar)
    dialogo.definir_quantidade(0, 1)
    assert dialogo.resumo_label.text() == "Quantidade indisponível."
    assert dialogo.resumo_label.property("estadoVisual") == "erro"
    dialogo.deleteLater()


def _crediario(banco, abertas, pagas=(), entrada=0):
    """Venda de R$ 470,00 no crediário (camisa e duas calças, R$ 30,00 de desconto).

    ``abertas``: valores das parcelas em aberto, numeradas após as pagas.
    ``pagas``: valores recebidos das parcelas já pagas.
    """
    itens = _venda(banco, forma="Crediario", status="parcelada")
    with banco.transacao() as cursor:
        cursor.execute(
            "UPDATE vendas SET valor_entrada_centavos = ? WHERE id = 42", (entrada,)
        )
        for numero, recebido in enumerate(pagas, 1):
            cursor.execute(
                """
                INSERT INTO duplicatas_pagas
                (venda_id, cliente_id, numero_parcela, valor_original_centavos,
                 valor_recebido_centavos, data_vencimento, data_pagamento,
                 forma_pagamento)
                VALUES (42, 7, ?, ?, ?, ?, ?, 'Pix')
                """,
                (numero, recebido, recebido, date.today(), date.today()),
            )
        for indice, valor in enumerate(abertas, len(pagas) + 1):
            cursor.execute(
                """
                INSERT INTO duplicatas
                (id, venda_id, cliente_id, numero_parcela, valor_parcela_centavos,
                 data_vencimento, status)
                VALUES (?, 42, 7, ?, ?, ?, 'aberto')
                """,
                (indice, indice, valor, date.today() + timedelta(days=30 * indice)),
            )
    return itens


def _parcelas(banco):
    return (
        banco.get_connection()
        .execute(
            "SELECT numero_parcela, valor_parcela_centavos, status FROM duplicatas "
            "ORDER BY numero_parcela"
        )
        .fetchall()
    )


def _devolucao(banco, devolucao_id):
    return (
        banco.get_connection()
        .execute(
            "SELECT valor_total_centavos, valor_abatido_centavos, "
            "valor_ressarcido_centavos, forma_ressarcimento FROM devolucoes WHERE id = ?",
            (devolucao_id,),
        )
        .fetchone()
    )


def test_crediario_sem_pagamento_abate_ultima_parcela_sem_ressarcir(banco):
    camisa, _calca = _crediario(banco, [15667, 15667, 15666])

    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Dinheiro")

    assert _devolucao(banco, devolucao_id) == (9400, 9400, 0, None)
    assert _parcelas(banco) == [
        (1, 15667, "aberto"),
        (2, 15667, "aberto"),
        (3, 6266, "aberto"),
    ]
    assert banco.get_connection().execute(
        "SELECT duplicata_id, numero_parcela, valor_anterior_centavos, "
        "valor_novo_centavos FROM devolucao_parcelas"
    ).fetchall() == [(3, 3, 15666, 6266)]
    assert _estoques(banco) == {1: 6, 2: 5}


def test_crediario_parcialmente_pago_devolucao_total_cancela_e_ressarce(
    banco, tmp_path, monkeypatch
):
    from mainerp.reports import print_devolucao

    camisa, calca = _crediario(banco, [15667, 15666], pagas=[15667])

    devolucao_id = Devolucao.registrar(42, {camisa: 1, calca: 2}, "Pix")

    assert _devolucao(banco, devolucao_id) == (47000, 31333, 15667, "Pix")
    assert _parcelas(banco) == [(2, 15667, "cancelado"), (3, 15666, "cancelado")]
    dados = Devolucao.dados_comprovante(devolucao_id)
    assert dados["parcelas"] == [(2, 15667, 0), (3, 15666, 0)]
    monkeypatch.setattr(
        print_devolucao.Empresa,
        "buscar",
        staticmethod(lambda: SimpleNamespace(nome="Loja", cnpj="", logo=None)),
    )
    arquivo = print_devolucao.PrintDevolucao.gerar_comprovante(
        devolucao_id, str(tmp_path)
    )
    with open(arquivo, "rb") as pdf:
        assert pdf.read(4) == b"%PDF"


def test_crediario_devolucoes_sucessivas_nao_ressarcem_alem_do_pago(banco):
    camisa, calca = _crediario(banco, [15667, 15666], pagas=[15667])

    primeira = Devolucao.registrar(42, {calca: 1}, "Dinheiro")
    segunda = Devolucao.registrar(42, {camisa: 1, calca: 1}, "Pix")

    assert _devolucao(banco, primeira) == (18800, 18800, 0, None)
    assert _devolucao(banco, segunda) == (28200, 12533, 15667, "Pix")
    assert all(status == "cancelado" for _n, _v, status in _parcelas(banco))


@pytest.mark.parametrize(
    ("abertas", "pagas", "esperado"),
    [
        ([15667, 15667, 15667], [], (47000, 47001, 0, None)),
        ([], [60000], (47000, 0, 47000, "Dinheiro")),
        ([15667, 15667], [15667], (47000, 31334, 15666, "Dinheiro")),
    ],
)
def test_crediario_com_dados_antigos_divergentes_usa_saldo_real(
    banco, abertas, pagas, esperado
):
    camisa, calca = _crediario(banco, abertas, pagas=pagas)

    devolucao_id = Devolucao.registrar(42, {camisa: 1, calca: 2}, "Dinheiro")

    assert _devolucao(banco, devolucao_id) == esperado
    assert all(status == "cancelado" for _n, _v, status in _parcelas(banco))


def test_parcela_reduzida_pela_devolucao_pode_ser_recebida(banco, monkeypatch):
    from mainerp.data.models import duplicata

    monkeypatch.setattr(duplicata, "obter_database", lambda: banco)
    camisa, _calca = _crediario(banco, [15667, 15667, 15666])
    Devolucao.registrar(42, {camisa: 1}, "Dinheiro")

    assert duplicata.Duplicata.saldo_devedor_venda(42) == 376.0
    assert duplicata.Duplicata.marcar_como_paga(3, 62.66, date.today(), "Pix")
    assert _parcelas(banco) == [(1, 15667, "aberto"), (2, 15667, "aberto")]


def test_parcela_alterada_durante_a_devolucao_desfaz_tudo(banco, monkeypatch):
    camisa, _calca = _crediario(banco, [15667, 15667, 15666])
    original = devolucao_model.planejar_abatimento

    def planejar_com_valor_desatualizado(parcelas, valor):
        ajustes, excedente = original(parcelas, valor)
        return [a._replace(valor_anterior_centavos=1) for a in ajustes], excedente

    monkeypatch.setattr(
        devolucao_model, "planejar_abatimento", planejar_com_valor_desatualizado
    )

    with pytest.raises(ErroERP, match="parcelas da venda foram alteradas"):
        Devolucao.registrar(42, {camisa: 1}, "Dinheiro")

    assert banco.get_connection().execute(
        "SELECT COUNT(*) FROM devolucoes"
    ).fetchone() == (0,)
    assert _parcelas(banco)[-1] == (3, 15666, "aberto")
    assert _estoques(banco) == {1: 5, 2: 5}


def test_dialogo_do_crediario_mostra_abatimento_e_dispensa_forma(
    banco, app, monkeypatch
):
    from mainerp.ui.dialogs import devolucao_dialog

    _crediario(banco, [15667, 15667, 15666])
    mensagens = []
    monkeypatch.setattr(
        devolucao_dialog.QMessageBox,
        "question",
        lambda *args, **kwargs: (
            mensagens.append(args[2]) or QMessageBox.StandardButton.Yes
        ),
    )
    venda = _venda_namespace()
    venda.forma_pagamento = "Crediario"
    dialogo = devolucao_dialog.DevolucaoDialog(venda, "Maria")
    dialogo.definir_quantidade(0, 1)

    assert dialogo.resumo_label.text() == (
        "Abatido das parcelas: R$ 94,00 · A ressarcir: R$ 0,00"
    )
    assert not any(botao.isEnabled() for botao in dialogo.formas.buttons())
    dialogo._confirmar()

    assert "Abatido das parcelas em aberto: R$ 94,00" in mensagens[0]
    assert "Sem valor a ressarcir." in mensagens[0]
    assert dialogo.devolucao_id is not None
    assert _devolucao(banco, dialogo.devolucao_id) == (9400, 9400, 0, None)
    dialogo.deleteLater()


def _texto(tabela, linha, coluna):
    item = tabela.item(linha, coluna)
    assert item is not None
    return item.text()


def test_tabela_do_dialogo_segue_o_padrao_das_listagens(banco, app, monkeypatch):
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QAbstractItemView

    from mainerp.ui.dialogs import devolucao_dialog
    from mainerp.ui.theme_tokens import DIMENSOES

    with banco.transacao() as cursor:
        cursor.execute("UPDATE produtos SET cor = 'AZUL', tamanho = 'M' WHERE id = 2")
    _venda(banco)
    pedidos = []
    monkeypatch.setattr(
        devolucao_dialog,
        "solicitar_quantidade",
        lambda _pai, rotulo, maximo, *, minimo, valor: (
            pedidos.append((rotulo, maximo, minimo, valor)) or 1
        ),
    )
    dialogo = devolucao_dialog.DevolucaoDialog(_venda_namespace(), "Maria")
    dialogo.show()
    app.processEvents()
    tabela = dialogo.tabela

    vertical = tabela.verticalHeader()
    assert vertical is not None and not vertical.isVisible()
    assert all(tabela.rowHeight(linha) == DIMENSOES.altura_linha for linha in range(2))
    assert tabela.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers
    assert all(
        tabela.cellWidget(linha, coluna) is None
        for linha in range(2)
        for coluna in range(tabela.columnCount())
    )
    cabecalhos = [tabela.horizontalHeaderItem(c) for c in range(4)]
    assert [c.text() for c in cabecalhos if c is not None] == [
        "Código",
        "Descrição",
        "Cor",
        "Tamanho",
    ]
    textos = [_texto(tabela, 1, coluna) for coluna in range(8)]
    assert textos == ["2", "Calça", "AZUL", "M", "2", "2", "0", "R$ 0,00"]

    tabela.setFocus()
    tabela.selectRow(1)
    QTest.keyClick(tabela, Qt.Key.Key_Return)  # type: ignore[reportCallIssue]
    assert pedidos == [("Calça AZUL M", 2, 0, 2)]
    assert dialogo.quantidades == [0, 1]
    assert _texto(tabela, 1, 6) == "1"
    assert _texto(tabela, 1, 7) == "R$ 188,00"
    assert dialogo.result() == 0

    tabela.cellDoubleClicked.emit(0, 0)
    assert pedidos[-1] == ("Camisa", 1, 0, 1)

    dialogo.btn_devolver_tudo.click()
    assert dialogo.quantidades == [1, 2]
    assert dialogo.total_label.text() == "Total a devolver: R$ 470,00"
    dialogo.btn_limpar.click()
    assert dialogo.quantidades == [0, 0]
    assert dialogo.total_label.text() == "Total a devolver: R$ 0,00"
    dialogo.deleteLater()


def _vales(banco):
    return (
        banco.get_connection()
        .execute(
            """
            SELECT v.id, v.cliente_id, v.devolucao_id, v.data_emissao,
                   m.tipo, m.venda_id, m.valor_centavos
            FROM vales_troca v JOIN movimentos_vale m ON m.vale_id = v.id
            ORDER BY v.id, m.id
            """
        )
        .fetchall()
    )


def test_ressarcimento_em_vale_emite_vale_para_o_cliente(banco):
    camisa, calca = _venda(banco)

    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Vale-troca")

    hoje = date.today().isoformat()
    assert _devolucao(banco, devolucao_id) == (9400, 0, 9400, "Vale-troca")
    assert _vales(banco) == [(1, 7, devolucao_id, hoje, "emissao", None, 9400)]
    assert Devolucao.saldo_vale(1) == 9400
    assert Devolucao.dados_comprovante(devolucao_id)["vale_id"] == 1

    segunda = Devolucao.registrar(42, {calca: 1}, "Vale-troca")
    assert Devolucao.saldo_vales_cliente(7) == 9400 + 18800
    assert Devolucao.dados_comprovante(segunda)["vale_id"] == 2
    assert _estoques(banco) == {1: 6, 2: 6}


def test_ressarcimento_em_dinheiro_nao_emite_vale(banco):
    camisa, _calca = _venda(banco)

    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Pix")

    assert _vales(banco) == []
    assert Devolucao.dados_comprovante(devolucao_id)["vale_id"] is None


def test_crediario_sem_valor_a_ressarcir_nao_emite_vale(banco):
    camisa, _calca = _crediario(banco, [15667, 15667, 15666])

    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Vale-troca")

    assert _devolucao(banco, devolucao_id) == (9400, 9400, 0, None)
    assert _vales(banco) == []


def test_falha_ao_emitir_vale_desfaz_toda_a_devolucao(banco, monkeypatch):
    camisa, _calca = _venda(banco)

    def falhar(*_args, **_kwargs):
        raise ErroERP("Falha simulada no vale.")

    monkeypatch.setattr(devolucao_model.ValeTroca, "emitir", staticmethod(falhar))
    with pytest.raises(ErroERP, match="Falha simulada"):
        Devolucao.registrar(42, {camisa: 1}, "Vale-troca")

    assert banco.get_connection().execute(
        "SELECT COUNT(*) FROM devolucoes"
    ).fetchone() == (0,)
    assert _vales(banco) == []
    assert _estoques(banco) == {1: 5, 2: 5}


def test_comprovante_em_pdf_com_vale_e_gerado(banco, tmp_path, monkeypatch):
    from mainerp.reports import print_devolucao

    camisa, _calca = _venda(banco)
    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Vale-troca")
    monkeypatch.setattr(
        print_devolucao.Empresa,
        "buscar",
        staticmethod(lambda: SimpleNamespace(nome="Loja", cnpj="", logo=None)),
    )

    arquivo = print_devolucao.PrintDevolucao.gerar_comprovante(
        devolucao_id, str(tmp_path / "relatorios")
    )

    with open(arquivo, "rb") as pdf:
        assert pdf.read().startswith(b"%PDF")


def test_dialogo_registra_devolucao_com_vale(banco, app, monkeypatch):
    from mainerp.ui.dialogs import devolucao_dialog

    _venda(banco)
    mensagens = []
    monkeypatch.setattr(
        devolucao_dialog.QMessageBox,
        "question",
        lambda *args, **kwargs: (
            mensagens.append(args[2]) or QMessageBox.StandardButton.Yes
        ),
    )
    dialogo = devolucao_dialog.DevolucaoDialog(_venda_namespace(), "Maria")
    formas = {botao.text(): botao for botao in dialogo.formas.buttons()}
    assert list(formas) == ["Dinheiro", "Pix", "Cartão", "Vale-troca"]
    formas["Vale-troca"].setChecked(True)
    dialogo.definir_quantidade(0, 1)
    dialogo._confirmar()

    assert "A ressarcir: R$ 94,00 em Vale-troca" in mensagens[0]
    assert "não é convertido em dinheiro" in mensagens[0]
    assert dialogo.devolucao_id is not None
    assert Devolucao.saldo_vales_cliente(7) == 9400
    dialogo.deleteLater()


def test_campo_de_observacao_tem_duas_linhas(banco, app) -> None:
    from mainerp.ui.dialogs import devolucao_dialog

    _venda(banco)
    dialogo = devolucao_dialog.DevolucaoDialog(_venda_namespace(), "Maria")
    dialogo.show()
    app.processEvents()
    campo = dialogo.observacao
    linha = campo.fontMetrics().lineSpacing()
    area_texto = campo.viewport()
    assert area_texto is not None

    assert 2 * linha <= area_texto.height() < 3 * linha
    assert campo.tabChangesFocus()

    campo.setPlainText("troca\nde tamanho")
    assert campo.toPlainText() == "TROCA DE TAMANHO"
    campo.setPlainText("x" * 250)
    assert len(campo.toPlainText()) == 200
    dialogo.close()
