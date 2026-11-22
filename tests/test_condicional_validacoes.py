import pytest

from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import condicional as condicional_model


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "condicional_validacoes.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(condicional_model, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (1, 'Camisa', 1000, 2000, 10)
            """
        )
    yield database
    database.close_connection()


def _criar_condicional(**kwargs):
    condicional = condicional_model.Condicional(cliente_id=1, **kwargs)
    condicional.itens = [{"produto_id": 1, "quantidade": 2, "preco_unitario": 20}]
    return condicional


@pytest.mark.parametrize("quantidade", [0, -1, 1.5, True, "2"])
def test_salvar_recusa_quantidade_invalida(database, quantidade):
    condicional = _criar_condicional()
    condicional.itens[0]["quantidade"] = quantidade

    with pytest.raises(ValueError, match="quantidade"):
        condicional.salvar()

    assert database.get_connection().execute(
        "SELECT COUNT(*) FROM condicionais"
    ).fetchone() == (0,)


@pytest.mark.parametrize("preco", [-0.01, "inválido"])
def test_salvar_recusa_preco_invalido(database, preco):
    condicional = _criar_condicional()
    condicional.itens[0]["preco_unitario"] = preco

    with pytest.raises(ValueError, match="preço|Preço"):
        condicional.salvar()

    assert database.get_connection().execute(
        "SELECT COUNT(*) FROM condicionais"
    ).fetchone() == (0,)


@pytest.mark.parametrize(
    ("desconto", "mensagem"),
    [(-0.01, "negativo"), (40.01, "superar")],
)
def test_salvar_recusa_desconto_invalido(database, desconto, mensagem):
    condicional = _criar_condicional(desconto=desconto)

    with pytest.raises(ValueError, match=mensagem):
        condicional.salvar()

    assert database.get_connection().execute(
        "SELECT COUNT(*) FROM condicionais"
    ).fetchone() == (0,)


@pytest.mark.usefixtures("database")
def test_salvar_aceita_desconto_igual_ao_subtotal():
    condicional = _criar_condicional(desconto=40)

    condicional.salvar()

    assert condicional.calcular_total() == 0


def test_salvar_invalido_na_edicao_preserva_dados_gravados(database):
    condicional = _criar_condicional()
    condicional.salvar()
    condicional.itens[0]["quantidade"] = 0
    condicional.desconto = 1

    with pytest.raises(ValueError, match="quantidade"):
        condicional.salvar()

    assert database.get_connection().execute(
        "SELECT desconto_centavos FROM condicionais WHERE id = ?",
        (condicional.id,),
    ).fetchone() == (0,)
    assert database.get_connection().execute(
        "SELECT quantidade FROM itens_condicional WHERE condicional_id = ?",
        (condicional.id,),
    ).fetchone() == (2,)


@pytest.mark.parametrize("status", ["devolvida", "convertida", "inválida"])
@pytest.mark.usefixtures("database")
def test_salvar_recusa_status_fora_de_ativa(status):
    condicional = _criar_condicional(status=status)

    with pytest.raises(ValueError, match="condicionais ativas"):
        condicional.salvar()


@pytest.mark.parametrize(
    ("metodo", "status_final"),
    [
        ("marcar_como_devolvida", "devolvida"),
        ("marcar_como_convertida", "convertida"),
    ],
)
def test_transicao_final_so_ocorre_uma_vez(database, metodo, status_final):
    condicional = _criar_condicional()
    condicional.salvar()

    getattr(condicional, metodo)()

    assert condicional.status == status_final
    assert database.get_connection().execute(
        "SELECT status FROM condicionais WHERE id = ?", (condicional.id,)
    ).fetchone() == (status_final,)
    with pytest.raises(ValueError, match="condicionais ativas"):
        condicional.marcar_como_devolvida()


def test_condicional_encerrada_nao_pode_ser_editada_ou_excluida(database):
    condicional = _criar_condicional()
    condicional.salvar()
    condicional.marcar_como_convertida()
    condicional.itens[0]["quantidade"] = 1

    with pytest.raises(ValueError, match="condicionais ativas"):
        condicional.salvar()
    with pytest.raises(ValueError, match="condicionais ativas"):
        condicional_model.Condicional.excluir_por_id(condicional.id)

    assert database.get_connection().execute(
        "SELECT quantidade FROM itens_condicional WHERE condicional_id = ?",
        (condicional.id,),
    ).fetchone() == (2,)


def test_excluir_condicional_ativa_remove_cabecalho_e_itens(database):
    condicional = _criar_condicional()
    condicional.salvar()

    condicional_model.Condicional.excluir_por_id(condicional.id)

    assert database.get_connection().execute(
        "SELECT COUNT(*) FROM condicionais WHERE id = ?", (condicional.id,)
    ).fetchone() == (0,)
    assert database.get_connection().execute(
        "SELECT COUNT(*) FROM itens_condicional WHERE condicional_id = ?",
        (condicional.id,),
    ).fetchone() == (0,)
