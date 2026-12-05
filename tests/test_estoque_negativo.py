"""Opção "Permitir estoque negativo": configuração, modelo, telas e cadastro."""

import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from PyQt6.QtWidgets import QMessageBox

from mainerp.core.config import Config
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models import condicional as condicional_model
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.venda_utils import VendaEstoqueManager
from mainerp.ui.dialogs.condicional_dialog_operations import (
    _CondicionalDialogOperations,
)
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.dialogs.quantidade_dialog import (
    MAXIMO_QUANTIDADE,
    confirmar_estoque,
    maximo_quantidade,
)
from mainerp.ui.dialogs.venda_dialog_operations import _VendaDialogOperations


@pytest.fixture
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "estoque_negativo.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(condicional_model, "obter_database", lambda: database)
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute(
            """
            INSERT INTO produtos
            (id, nome, preco_custo_centavos, preco_venda_centavos, estoque)
            VALUES (1, 'Camisa', 1000, 2000, 2)
            """
        )
    yield database
    database.close_connection()


def _permitir(monkeypatch: pytest.MonkeyPatch, permitir: bool) -> None:
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: permitir)
    )


def _produto() -> Produto:
    produto = Produto.buscar_por_id(1)
    assert produto is not None
    return produto


class Mensagens(SimpleNamespace):
    avisos: list[tuple[str, str]]
    perguntas: list[tuple[str, str]]
    respostas: list[QMessageBox.StandardButton]


@pytest.fixture
def mensagens(monkeypatch: pytest.MonkeyPatch) -> Mensagens:
    registro = Mensagens(avisos=[], perguntas=[], respostas=[])

    def aviso(*args: Any) -> QMessageBox.StandardButton:
        registro.avisos.append((args[1], args[2]))
        return QMessageBox.StandardButton.Ok

    def pergunta(*args: Any) -> QMessageBox.StandardButton:
        registro.perguntas.append((args[1], args[2]))
        return registro.respostas.pop(0)

    monkeypatch.setattr(QMessageBox, "warning", aviso)
    monkeypatch.setattr(QMessageBox, "question", pergunta)
    return registro


# ---------- Configuração ----------


@pytest.mark.parametrize("salvo", [None, "sim", 1, "true"])
def test_opcao_desmarcada_por_padrao_e_com_valor_invalido(
    tmp_path: Path, salvo: object
) -> None:
    arquivo = tmp_path / "config.json"
    if salvo is not None:
        arquivo.write_text(
            json.dumps({"stock": {"allow_negative": salvo}}), encoding="utf-8"
        )
    assert Config(str(arquivo)).obter_permitir_estoque_negativo() is False


def test_salvar_opcao_preserva_configuracoes_e_recusa_invalido(tmp_path: Path) -> None:
    arquivo = tmp_path / "config.json"
    arquivo.write_text(json.dumps({"appearance": {"theme": "dark"}}), encoding="utf-8")
    config = Config(str(arquivo))

    assert config.salvar_permitir_estoque_negativo(True)
    with pytest.raises(ValueError):
        config.salvar_permitir_estoque_negativo(cast(bool, 1))

    salvo = json.loads(arquivo.read_text(encoding="utf-8"))
    assert salvo == {"appearance": {"theme": "dark"}, "stock": {"allow_negative": True}}
    assert Config(str(arquivo)).obter_permitir_estoque_negativo() is True


# ---------- Modelo ----------


@pytest.mark.usefixtures("database")
def test_cadastro_so_grava_estoque_negativo_com_a_opcao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    produto = _produto()
    produto.estoque = -3
    _permitir(monkeypatch, False)
    with pytest.raises(ValueError, match="Permitir estoque negativo"):
        produto.salvar()
    assert _produto().estoque == 2
    with pytest.raises(ValueError, match="Permitir estoque negativo"):
        Produto(nome="Nova", preco_custo=1, preco_venda=2, estoque=-1).salvar()

    _permitir(monkeypatch, True)
    produto.salvar()
    assert _produto().estoque == -3


@pytest.mark.usefixtures("database")
def test_sem_a_opcao_o_estoque_ja_negativo_permanece(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _permitir(monkeypatch, True)
    produto = _produto()
    produto.estoque = -3
    produto.salvar()

    _permitir(monkeypatch, False)
    produto.nome = "Camisa Azul"
    produto.salvar()  # mantém o -3 ao editar outros dados
    produto.estoque = -1
    produto.salvar()  # aumentar é permitido
    assert _produto().estoque == -1
    produto.estoque = -2
    with pytest.raises(ValueError, match="Permitir estoque negativo"):
        produto.salvar()
    assert _produto().estoque == -1

    # Venda e condicional não usam mais o que falta.
    ok, _ = VendaEstoqueManager.verificar_disponibilidade_produtos(
        [{"id": 1, "quantidade": 1}]
    )
    assert not ok
    condicional = condicional_model.Condicional(cliente_id=1, status="ativa")
    condicional.itens = [{"produto_id": 1, "quantidade": 1, "preco_unitario": 20}]
    with pytest.raises(ValueError, match="Estoque disponível insuficiente"):
        condicional.salvar()


@pytest.mark.usefixtures("database")
def test_venda_e_condicional_passam_do_estoque_so_com_a_opcao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    itens = [{"id": 1, "quantidade": 3}]
    condicional = condicional_model.Condicional(cliente_id=1, status="ativa")
    condicional.itens = [{"produto_id": 1, "quantidade": 3, "preco_unitario": 20}]

    _permitir(monkeypatch, False)
    ok, mensagem = VendaEstoqueManager.verificar_disponibilidade_produtos(itens)
    assert not ok and "Estoque insuficiente" in mensagem
    with pytest.raises(ValueError, match="Estoque disponível insuficiente"):
        condicional.salvar()

    _permitir(monkeypatch, True)
    assert VendaEstoqueManager.verificar_disponibilidade_produtos(itens) == (True, "")
    condicional.salvar()
    produto = _produto()
    assert produto.calcular_estoque_livre() == -1
    assert produto.calcular_estoque_disponivel() == 0


# ---------- Confirmação nas telas ----------


@pytest.mark.usefixtures("database")
def test_sem_a_opcao_avisa_e_recusa_como_antes(
    monkeypatch: pytest.MonkeyPatch, mensagens: Mensagens
) -> None:
    _permitir(monkeypatch, False)
    produto = _produto()

    assert confirmar_estoque(None, produto, 2)
    assert not confirmar_estoque(None, produto, 3)
    assert not confirmar_estoque(None, produto, 1, ja_selecionada=2)
    assert mensagens.avisos == [
        (
            "Estoque insuficiente",
            "Quantidade solicitada maior que o estoque disponível (2).",
        ),
        (
            "Estoque insuficiente",
            "Quantidade total (3) excede o estoque disponível (2).",
        ),
    ]
    assert mensagens.perguntas == []
    assert maximo_quantidade(2) == 2


def test_com_a_opcao_mostra_o_saldo_e_pede_confirmacao(
    database: Database, monkeypatch: pytest.MonkeyPatch, mensagens: Mensagens
) -> None:
    _permitir(monkeypatch, True)
    with database.transacao() as cursor:
        cursor.execute("UPDATE produtos SET estoque = 3 WHERE id = 1")
    condicional = condicional_model.Condicional(cliente_id=1, status="ativa")
    condicional.itens = [{"produto_id": 1, "quantidade": 1, "preco_unitario": 20}]
    condicional.salvar()
    produto = _produto()

    mensagens.respostas = [
        QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes,
    ]
    assert not confirmar_estoque(None, produto, 2, ja_selecionada=1)
    assert confirmar_estoque(None, produto, 2, ja_selecionada=1)

    titulo, texto = mensagens.perguntas[0]
    assert titulo == "Estoque insuficiente"
    assert "tem 2 unidade(s) disponível(is)" in texto
    assert "1 unidade(s) estão reservadas em condicionais" in texto
    assert "Quantidade total: 3." in texto
    assert "o estoque disponível ficará em -1" in texto
    assert mensagens.avisos == []
    assert maximo_quantidade(0) == MAXIMO_QUANTIDADE

    # Na própria condicional, a reserva dela não conta.
    assert confirmar_estoque(None, produto, 3, ignorar_condicional_id=condicional.id)
    assert len(mensagens.perguntas) == 2


def _tela(**atributos: Any) -> Any:
    tela = SimpleNamespace(
        produtos_selecionados=[
            {"id": 1, "nome": "Camisa", "preco": 20.0, "quantidade": 2, "subtotal": 40}
        ],
        _atualizar_tabela=lambda: None,
        _marcar_como_modificado=lambda: None,
        **atributos,
    )
    return tela


@pytest.mark.parametrize(
    ("classe", "atributos"),
    [
        (_VendaDialogOperations, {"condicional_origem_id": None}),
        (_CondicionalDialogOperations, {"condicional_id": None}),
    ],
)
@pytest.mark.usefixtures("database")
def test_telas_somam_o_ja_selecionado_e_respeitam_a_resposta(
    monkeypatch: pytest.MonkeyPatch,
    mensagens: Mensagens,
    classe: type,
    atributos: dict[str, Any],
) -> None:
    tela = _tela(**atributos)
    produto = _produto()

    _permitir(monkeypatch, False)
    classe._adicionar_produto(tela, produto, 1)
    assert tela.produtos_selecionados[0]["quantidade"] == 2
    assert mensagens.avisos[-1][1] == (
        "Quantidade total (3) excede o estoque disponível (2)."
    )

    _permitir(monkeypatch, True)
    mensagens.respostas = [
        QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes,
    ]
    classe._adicionar_produto(tela, produto, 1)
    assert tela.produtos_selecionados[0]["quantidade"] == 2
    classe._adicionar_produto(tela, produto, 1)
    assert tela.produtos_selecionados[0]["quantidade"] == 3
    assert "ficará em -1" in mensagens.perguntas[-1][1]


# ---------- Cadastro do produto ----------


@pytest.mark.usefixtures("app", "database")
@pytest.mark.parametrize(
    ("permitir", "estoque", "minimo"),
    [(False, 2, 0), (False, -4, -4), (True, 2, -999999)],
)
def test_campo_estoque_aceita_negativo_so_com_a_opcao(
    monkeypatch: pytest.MonkeyPatch, permitir: bool, estoque: int, minimo: int
) -> None:
    _permitir(monkeypatch, permitir)
    produto = _produto()
    produto.estoque = estoque
    dialogo = ProdutoDialog(produto)
    assert dialogo.estoque_spin.minimum() == minimo
    assert dialogo.estoque_spin.value() == estoque
    dialogo.deleteLater()
