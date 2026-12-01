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


@pytest.mark.parametrize(
    ("forma_venda", "forma", "mensagem"),
    [
        ("Crediario", "Dinheiro", "crediário"),
        ("Dinheiro", "Vale-troca", "ressarcimento inválida"),
        ("Dinheiro", None, "ressarcimento inválida"),
    ],
)
def test_registrar_recusa_crediario_e_forma_invalida(
    banco, forma_venda, forma, mensagem
):
    camisa, _calca = _venda(banco, forma=forma_venda)

    with pytest.raises(ErroERP, match=mensagem):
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
    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Dinheiro")
    hoje = date.today()

    assert Devolucao.listar(hoje, hoje) == [
        (devolucao_id, hoje.isoformat(), 42, "Maria", 9400, "Dinheiro")
    ]
    assert Devolucao.listar(hoje + timedelta(days=1), None) == []
    dados = Devolucao.dados_comprovante(devolucao_id)
    assert dados["cliente_nome"] == "Maria"
    assert dados["itens"] == [("Camisa", 1, 9400)]
    with pytest.raises(ErroERP, match="não encontrada"):
        Devolucao.dados_comprovante(999)


def test_comprovante_em_pdf_e_gerado(banco, tmp_path, monkeypatch):
    from mainerp.reports import print_devolucao

    camisa, _calca = _venda(banco)
    devolucao_id = Devolucao.registrar(42, {camisa: 1}, "Dinheiro", "<obs & teste>")
    monkeypatch.setattr(
        print_devolucao.Empresa,
        "buscar",
        staticmethod(lambda: SimpleNamespace(nome="Loja", cnpj="", logo=None)),
    )

    arquivo = print_devolucao.PrintDevolucao.gerar_comprovante(
        devolucao_id, str(tmp_path / "relatorios")
    )

    with open(arquivo, "rb") as pdf:
        assert pdf.read(4) == b"%PDF"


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
    dialogo.quantidades[1].setValue(2)

    assert dialogo.total_label.text() == "Total a devolver: R$ 376,00"
    item = dialogo.tabela.item(1, 4)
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
    dialogo.quantidades[0].setValue(1)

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
