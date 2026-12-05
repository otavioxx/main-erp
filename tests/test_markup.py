"""Markup no cadastro do produto e markup mínimo de Configurações."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox

from mainerp.core.config import Config
from mainerp.data.database import Database
from mainerp.data.models import base_model
from mainerp.data.models.produto import Produto
from mainerp.domain.utils.produto_utils import (
    calcular_markup,
    centavos_por_markup,
    formatar_percentual,
    preco_por_markup,
)
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    database = Database(str(tmp_path / "markup.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    yield database
    database.close_connection()


def _minimo(monkeypatch: pytest.MonkeyPatch, markup: float | None) -> None:
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: markup))


def _produto(custo: float, venda: float) -> Produto:
    return Produto(nome="CAMISA", preco_custo=custo, preco_venda=venda, cor="A")


# ---------- Cálculos ----------


def test_calculos_de_markup() -> None:
    assert calcular_markup(10, 20) == 100.0
    assert calcular_markup(10, 18) == 80.0
    assert calcular_markup(10, 5) == -50.0
    assert calcular_markup(3, 4) == 33.33
    assert calcular_markup(0, 5) is None
    assert centavos_por_markup(1000, 80) == 1800
    assert centavos_por_markup(333, 33.3) == 444  # 443,889 arredonda para 444
    assert preco_por_markup(10, 80) == 18.0
    assert preco_por_markup(0, 80) == 0.0
    assert formatar_percentual(80) == "80%"
    assert formatar_percentual(82.5) == "82,5%"
    assert formatar_percentual(33.33) == "33,33%"


# ---------- Configuração ----------


@pytest.mark.parametrize("salvo", [None, "80", -1, 10000, True])
def test_markup_minimo_ausente_ou_invalido_nao_exige(
    tmp_path: Path, salvo: object
) -> None:
    arquivo = tmp_path / "config.json"
    if salvo is not None:
        arquivo.write_text(
            json.dumps({"pricing": {"minimum_markup": salvo}}), encoding="utf-8"
        )
    assert Config(str(arquivo)).obter_markup_minimo() is None


def test_salvar_e_desativar_markup_minimo(tmp_path: Path) -> None:
    arquivo = tmp_path / "config.json"
    config = Config(str(arquivo))
    assert config.salvar_markup_minimo(82.5)
    assert Config(str(arquivo)).obter_markup_minimo() == 82.5
    assert config.salvar_markup_minimo(0)
    assert Config(str(arquivo)).obter_markup_minimo() == 0.0
    assert config.salvar_markup_minimo(None)
    assert Config(str(arquivo)).obter_markup_minimo() is None
    with pytest.raises(ValueError, match="Markup mínimo inválido"):
        config.salvar_markup_minimo(-5)


# ---------- Modelo ----------


@pytest.mark.usefixtures("banco")
def test_produto_novo_respeita_o_markup_minimo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _minimo(monkeypatch, 80)
    with pytest.raises(ValueError, match="abaixo do mínimo de R\\$ 18,00") as erro:
        _produto(10, 17.99).salvar()
    assert "markup mínimo de 80%" in str(erro.value)
    with pytest.raises(ValueError, match="abaixo do mínimo"):
        _produto(10, 0).salvar()
    _produto(10, 18).salvar()

    # Sem custo, o mínimo é zero; sem markup mínimo, nada é exigido.
    _produto(0, 0).salvar()
    _minimo(monkeypatch, None)
    _produto(10, 1).salvar()


@pytest.mark.usefixtures("banco")
def test_produto_antigo_abaixo_do_minimo_so_e_conferido_ao_mudar_o_preco(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _minimo(monkeypatch, None)
    produto = _produto(10, 12)
    produto.salvar()
    _minimo(monkeypatch, 80)

    # Venda (baixa de estoque), inativar e reativar gravam o produto sem conferir.
    produto.estoque = -1
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: True)
    )
    produto.salvar()
    produto.estoque = 0
    produto.inativar()
    produto.reativar()
    produto.nome = "CAMISA AZUL"
    produto.salvar()

    produto.preco_venda = 15
    with pytest.raises(ValueError, match="abaixo do mínimo de R\\$ 18,00"):
        produto.salvar()
    produto.preco_venda = 12
    produto.preco_custo = 11
    with pytest.raises(ValueError, match="abaixo do mínimo de R\\$ 19,80"):
        produto.salvar()
    produto.preco_custo = 10
    produto.preco_venda = 18
    produto.salvar()
    gravado = Produto.buscar_por_id(produto.id)
    assert gravado is not None and gravado.preco_venda == 18


# ---------- Cadastro do produto ----------


@pytest.fixture
def dialogo(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> Iterator[ProdutoDialog]:
    _minimo(monkeypatch, None)
    janela = ProdutoDialog()
    yield janela
    janela.close()
    janela.deleteLater()
    app.processEvents()


def test_markup_calcula_a_venda_e_a_venda_recalcula_o_markup(
    dialogo: ProdutoDialog,
) -> None:
    assert not dialogo.markup_spin.isEnabled()  # sem custo
    dialogo.preco_custo_spin.setValue(10)
    assert dialogo.markup_spin.isEnabled()

    dialogo.markup_spin.setValue(80)
    assert dialogo.preco_venda_spin.value() == 18

    dialogo.preco_venda_spin.setValue(25)
    assert dialogo.markup_spin.value() == 150

    # Mudar o custo mantém a venda e recalcula o markup.
    dialogo.preco_custo_spin.setValue(20)
    assert dialogo.preco_venda_spin.value() == 25
    assert dialogo.markup_spin.value() == 25

    dialogo.preco_custo_spin.setValue(0)
    assert not dialogo.markup_spin.isEnabled()
    assert dialogo.preco_venda_spin.value() == 25


def test_produto_existente_mostra_o_markup(
    banco: Database, app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    _minimo(monkeypatch, None)
    janela = ProdutoDialog(_produto(40, 100))
    assert janela.markup_spin.value() == 150
    assert janela.preco_venda_spin.value() == 100
    janela.deleteLater()
    app.processEvents()


def test_preco_minimo_aparece_e_impede_salvar(
    dialogo: ProdutoDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert dialogo.preco_minimo_label.isHidden()
    _minimo(monkeypatch, 80)
    avisos: list[tuple[str, str]] = []

    def aviso(*args: object) -> QMessageBox.StandardButton:
        avisos.append((str(args[1]), str(args[2])))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", aviso)
    dialogo.nome_edit.setText("CAMISA")
    dialogo._mostrar_opcao(dialogo.cor_combo, "AZUL")
    dialogo._mostrar_opcao(dialogo.tamanho_combo, "M")
    dialogo.preco_custo_spin.setValue(10)
    assert not dialogo.preco_minimo_label.isHidden()
    assert dialogo.preco_minimo_label.text() == (
        "Preço mínimo: R$ 18,00 (markup mínimo de 80%)"
    )

    dialogo.preco_venda_spin.setValue(15)
    dialogo._salvar_produto()
    assert avisos[-1][0] == "Dados do produto"
    assert "abaixo do mínimo de R$ 18,00" in avisos[-1][1]
    assert dialogo.result() != ProdutoDialog.DialogCode.Accepted
