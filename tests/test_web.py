"""Consultas pelo navegador: conteúdo, acesso só local e somente leitura."""

import json
import socket
import sqlite3
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from flask.testing import FlaskClient
from jwt.algorithms import RSAAlgorithm

from mainerp.core.config import AcessoWeb, Config
from mainerp.data import database
from mainerp.data.database import Database
from mainerp.data.models.cliente import Cliente
from mainerp.web import __main__ as principal
from mainerp.web import paginas, servico, servidor
from mainerp.web.servidor import criar_app

ONTEM = (date.today() - timedelta(days=1)).isoformat()
AMANHA = (date.today() + timedelta(days=1)).isoformat()
REGISTROS = f"""
    INSERT INTO clientes (id, nome, cpf_cnpj, telefone, ativo) VALUES
        (1, 'ÁGATA <b>LIMA</b>', '11144477735', '11987654321', 1),
        (2, 'BRUNO', NULL, '1234', 1);
    INSERT INTO fornecedores (id, nome, ativo) VALUES (1, 'MALHARIA', 1);
    INSERT INTO produtos
        (id, nome, cor, tamanho, estoque, preco_venda_centavos, ea, ativo)
        VALUES (7, 'CALÇA', 'AZUL', 'M', 5, 123456, '2000000000077', 1);
    INSERT INTO vendas (id, cliente_id, data_venda, total_centavos,
        forma_pagamento, status, parcelas)
        VALUES (3, 1, '{ONTEM}', 20000, 'Crediario', 'concluida', 2);
    INSERT INTO itens_venda
        (venda_id, produto_id, quantidade, preco_unitario_centavos)
        VALUES (3, 7, 2, 10000);
    INSERT INTO duplicatas (id, venda_id, cliente_id, numero_parcela,
        valor_parcela_centavos, data_vencimento, status) VALUES
        (1, 3, 1, 1, 10000, '{ONTEM}', 'aberto'),
        (2, 3, 1, 2, 9999, '{AMANHA}', 'aberto');
    INSERT INTO condicionais
        (id, cliente_id, data_condicional, data_prevista_devolucao, status) VALUES
        (4, 1, '{ONTEM}', '{ONTEM}', 'ativa'),
        (5, 2, '{ONTEM}', '{ONTEM}', 'devolvida');
    INSERT INTO itens_condicional
        (condicional_id, produto_id, quantidade, preco_unitario_centavos)
        VALUES (4, 7, 2, 10000);
"""


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    db = Database(str(tmp_path / "web.db"))
    monkeypatch.setattr(database._database_por_thread, "database", db, raising=False)
    db.get_connection().executescript(REGISTROS)
    yield db
    db.close_connection()


@pytest.fixture
def cliente(banco: Database) -> FlaskClient:
    return criar_app().test_client()


def _texto(cliente: FlaskClient, endereco: str) -> str:
    resposta = cliente.get(endereco)
    assert resposta.status_code == 200
    return resposta.get_data(as_text=True)


@pytest.mark.parametrize(
    ("endereco", "presentes", "ausentes"),
    [
        ("/", ["R$ 100,00", "R$ 199,99", "devolução vencida: 1"], []),
        ("/parcelas", ["1 dia de atraso", "R$ 100,00", "1 registro<"], ["R$ 99,99"]),
        ("/parcelas?filtro=todas", ["R$ 99,99", "2 registros", "R$ 199,99"], []),
        ("/parcelas?filtro=todas&q=bruno", ["Nenhum registro"], ["R$ 99,99"]),
        ("/parcelas?filtro=inventado", ["R$ 100,00"], ["R$ 99,99"]),
        ("/clientes?q=agata", ["ÁGATA"], ["BRUNO"]),
        ("/clientes?q=111444", ["ÁGATA"], ["BRUNO"]),
        ("/clientes?q=111.444", ["ÁGATA"], ["BRUNO"]),
        (
            "/clientes/1",
            ["111.444.777-35", "R$ 199,99", "Condicional 4", "Venda 3"],
            ["Condicional 5"],
        ),
        ("/clientes/1", ['href="tel:+5511987654321"'], []),
        ("/clientes/2", ["1234"], ["tel:"]),
        ("/fornecedores", ["MALHARIA"], []),
        ("/fornecedores/1", ["MALHARIA"], []),
        ("/produtos?q=2000000000077", ["CALÇA", "R$ 1.234,56", "Estoque 5"], []),
        ("/produtos?q=7", ["CALÇA"], []),
        # 5 em estoque, 2 reservados na condicional ativa.
        ("/produtos/7", ["<dd>5</dd>", "<dd>3</dd>", "/condicionais/4"], []),
        ("/condicionais", ["Vencida", "/condicionais/4"], ["BRUNO"]),
        ("/condicionais?filtro=todas", ["BRUNO", "Devolvida"], []),
        (
            "/condicionais/4",
            ['href="/clientes/1"', "CALÇA", "2 x R$ 100,00", "R$ 200,00"],
            [],
        ),
        ("/vendas?q=3", ["ÁGATA", "Concluída"], []),
        (
            "/vendas/3",
            ['href="/clientes/1"', "Crediário", "CALÇA", "Parcela 2", "R$ 99,99"],
            [],
        ),
    ],
)
def test_paginas(
    cliente: FlaskClient, endereco: str, presentes: list[str], ausentes: list[str]
) -> None:
    texto = _texto(cliente, endereco)
    assert [p for p in presentes if p not in texto] == []
    assert [a for a in ausentes if a in texto] == []
    assert "<b>LIMA" not in texto  # dados do banco nunca viram HTML


def test_parcela_paga_aparece_na_venda(cliente: FlaskClient, banco: Database) -> None:
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO duplicatas_pagas (venda_id, cliente_id, numero_parcela, "
            "valor_original_centavos, valor_recebido_centavos, data_vencimento, "
            "data_pagamento, forma_pagamento) "
            "VALUES (3, 1, 1, 10000, 8000, ?, ?, 'Pix')",
            (ONTEM, ONTEM),
        )
    texto = _texto(cliente, "/vendas/3")
    assert "Paga em" in texto
    assert "R$ 80,00" in texto


@pytest.mark.parametrize(
    "endereco",
    [
        "/clientes/99",
        "/fornecedores/99",
        "/produtos/99",
        "/condicionais/99",
        "/vendas/99",
        "/nada",
    ],
)
def test_registro_inexistente(cliente: FlaskClient, endereco: str) -> None:
    resposta = cliente.get(endereco)
    assert resposta.status_code == 404
    assert "não encontrado" in resposta.get_data(as_text=True)


def test_lista_longa_avisa_o_limite(
    cliente: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(paginas, "LIMITE", 1)
    texto = _texto(cliente, "/clientes")
    assert "Mostrando 1 de 2 registros" in texto
    assert "BRUNO" not in texto


@pytest.mark.parametrize(
    "opcoes",
    [
        {"headers": {"Host": "app.exemplo.com.br"}},
        {"headers": {"Cf-Ray": "1"}},
        {"headers": {"X-Forwarded-For": "1.2.3.4"}},
        {"environ_base": {"REMOTE_ADDR": "192.168.1.20"}},
    ],
)
def test_recusa_acesso_de_fora(cliente: FlaskClient, opcoes: dict[str, Any]) -> None:
    resposta = cliente.get("/clientes", **opcoes)
    assert resposta.status_code == 403
    assert "ÁGATA" not in resposta.get_data(as_text=True)


ACESSO = AcessoWeb(True, "pluma.exemplo.com.br", "equipe", "a" * 64)
CHAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OUTRA_CHAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    config = Config(str(tmp_path / "config.json"))
    monkeypatch.setattr(servidor, "obter_config", lambda: config)
    monkeypatch.setattr(servico, "obter_config", lambda: config)
    return config


@pytest.fixture
def cloudflare(config: Config, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Login configurado; as chaves públicas não vêm da internet."""
    assert config.salvar_acesso_web(ACESSO)
    publica = json.loads(RSAAlgorithm.to_jwk(CHAVE.public_key()))
    chaves = {"keys": [publica | {"kid": "k1", "alg": "RS256", "use": "sig"}]}
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda _self: chaves)
    servidor._chaves.cache_clear()
    yield
    servidor._chaves.cache_clear()


def _de_fora(
    chave: rsa.RSAPrivateKey = CHAVE, host: str = ACESSO.endereco, **mudancas: Any
) -> dict[str, str]:
    agora = int(time.time())
    dados = {
        "iss": "https://equipe.cloudflareaccess.com",
        "aud": [ACESSO.codigo],
        "email": "pessoa@exemplo.com",
        "iat": agora,
        "exp": agora + 600,
    } | mudancas
    dados = {campo: valor for campo, valor in dados.items() if valor is not None}
    token = jwt.encode(dados, chave, algorithm="RS256", headers={"kid": "k1"})
    return {"Host": host, "Cf-Ray": "1", "Cf-Access-Jwt-Assertion": token}


@pytest.mark.usefixtures("cloudflare")
def test_login_da_cloudflare_abre_de_fora(cliente: FlaskClient) -> None:
    resposta = cliente.get("/clientes", headers=_de_fora())
    assert resposta.status_code == 200
    assert "BRUNO" in resposta.get_data(as_text=True)


@pytest.mark.usefixtures("cloudflare")
@pytest.mark.parametrize(
    "cabecalhos",
    [
        _de_fora(chave=OUTRA_CHAVE),
        _de_fora(aud=["b" * 64]),
        _de_fora(iss="https://outra.cloudflareaccess.com"),
        _de_fora(iat=1, exp=2),
        _de_fora(exp=None),
        _de_fora(email=None),
        _de_fora(host="outro.exemplo.com.br"),
        _de_fora(host="127.0.0.1"),
        _de_fora() | {"Cf-Access-Jwt-Assertion": "invalido"},
        {"Host": ACESSO.endereco, "Cf-Ray": "1"},
        {"Host": ACESSO.endereco},
    ],
)
def test_login_invalido_e_recusado(
    cliente: FlaskClient, cabecalhos: dict[str, str]
) -> None:
    assert cliente.get("/clientes", headers=cabecalhos).status_code == 403


@pytest.mark.usefixtures("cloudflare")
def test_sem_login_configurado_recusa_token_valido(
    cliente: FlaskClient, config: Config
) -> None:
    assert config.salvar_acesso_web(AcessoWeb(ligado=True))
    assert cliente.get("/clientes", headers=_de_fora()).status_code == 403


@pytest.mark.usefixtures("cloudflare")
def test_falha_ao_buscar_as_chaves_recusa(
    cliente: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar(_self: jwt.PyJWKClient) -> None:
        raise jwt.PyJWKClientConnectionError("sem internet")

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", falhar)
    assert cliente.get("/clientes", headers=_de_fora()).status_code == 403


def _porta_livre() -> int:
    with socket.socket() as conexao:
        conexao.bind(("127.0.0.1", 0))
        return conexao.getsockname()[1]


def test_servidor_liga_e_desliga_na_hora(
    config: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(servico, "_servidor", None)
    assert config.salvar_acesso_web(AcessoWeb(ligado=True))
    porta = _porta_livre()
    servico.iniciar(porta)
    servico.iniciar(porta)  # já aberto: não faz nada
    endereco = f"http://127.0.0.1:{porta}/estilo.css"
    with urllib.request.urlopen(endereco, timeout=10) as resposta:
        assert resposta.status == 200

    assert config.salvar_acesso_web(AcessoWeb(ligado=False))
    with pytest.raises(urllib.error.HTTPError, match="403"):
        urllib.request.urlopen(endereco, timeout=10)

    # Outro PLUMA ou programa na mesma porta é avisado, não ignorado.
    monkeypatch.setattr(servico, "_servidor", None)
    with pytest.raises(OSError):
        servico.iniciar(porta)


def test_somente_leitura(cliente: FlaskClient, banco: Database) -> None:
    _texto(cliente, "/")
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        banco.get_connection().execute("UPDATE clientes SET nome = 'X'")
    assert cliente.post("/clientes").status_code == 405


def test_falha_mostra_aviso_sem_detalhes(
    cliente: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar() -> None:
        raise sqlite3.OperationalError("segredo interno")

    monkeypatch.setattr(Cliente, "buscar_todos", falhar)
    resposta = cliente.get("/clientes")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 500
    assert "Não foi possível abrir a página" in texto
    assert "segredo" not in texto


def test_seta_dos_cartoes(cliente: FlaskClient) -> None:
    assert 'content: "\\203A"' in _texto(cliente, "/estilo.css")


def test_cabecalhos_de_seguranca(cliente: FlaskClient) -> None:
    cabecalhos = cliente.get("/").headers
    assert cabecalhos["Cache-Control"] == "no-store, no-transform"
    assert "default-src 'none'" in cabecalhos["Content-Security-Policy"]


def test_nao_abre_sem_pasta_de_teste(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAINERP_DATA")
    with pytest.raises(SystemExit, match="MAINERP_DATA"):
        principal.main()
