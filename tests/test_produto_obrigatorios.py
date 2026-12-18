"""Cor e tamanho obrigatórios no cadastro de produtos, conforme Configurações."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox

from mainerp.core.config import Config
from mainerp.core.exceptions import DadoInvalido
from mainerp.data import database_utils
from mainerp.data.database import Database
from mainerp.data.models import base_model, opcao_produto
from mainerp.data.models import produto as produto_model
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog

# ---------- Configuração ----------


def test_padrao_exige_cor_e_tamanho(tmp_path: Path) -> None:
    config = Config(str(tmp_path / "config.json"))
    assert config.obter_campos_obrigatorios_produto() == {"cor", "tamanho"}


@pytest.mark.parametrize("salvo", ["cor", ["cor", "peso"], {"cor": True}])
def test_valor_invalido_volta_ao_padrao(tmp_path: Path, salvo: object) -> None:
    arquivo = tmp_path / "config.json"
    arquivo.write_text(
        json.dumps({"products": {"required_fields": salvo}}), encoding="utf-8"
    )
    assert Config(str(arquivo)).obter_campos_obrigatorios_produto() == {
        "cor",
        "tamanho",
    }


def test_salvar_campos_obrigatorios(tmp_path: Path) -> None:
    arquivo = tmp_path / "config.json"
    config = Config(str(arquivo))
    assert config.salvar_campos_obrigatorios_produto(["tamanho"])
    assert Config(str(arquivo)).obter_campos_obrigatorios_produto() == {"tamanho"}
    assert config.salvar_campos_obrigatorios_produto([])
    assert Config(str(arquivo)).obter_campos_obrigatorios_produto() == frozenset()
    with pytest.raises(ValueError, match="inválidos"):
        config.salvar_campos_obrigatorios_produto(["peso"])
    # Os campos do cliente continuam independentes.
    assert Config(str(arquivo)).obter_campos_obrigatorios_cliente() == frozenset()


# ---------- Modelo e cadastro ----------


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    config = Config(str(tmp_path / "config.json"))
    monkeypatch.setattr(produto_model, "obter_config", lambda: config)
    return config


@pytest.fixture
def banco(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: Config
) -> Iterator[Database]:
    database = Database(str(tmp_path / "obrigatorios.db"))
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(opcao_produto, "obter_database", lambda: database)
    yield database
    database.close_connection()


@pytest.mark.parametrize(
    ("exigidos", "cor", "tamanho", "recusado"),
    [
        (["cor", "tamanho"], "", "M", "cor"),
        (["cor", "tamanho"], "AZUL", " ", "tamanho"),
        (["tamanho"], "", "M", None),
        ([], "", "", None),
    ],
)
def test_modelo_confere_os_campos_exigidos(
    config: Config,
    exigidos: list[str],
    cor: str,
    tamanho: str,
    recusado: str | None,
) -> None:
    assert config.salvar_campos_obrigatorios_produto(exigidos)
    produto = Produto(nome="CAMISA", cor=cor, tamanho=tamanho)
    if recusado is None:
        produto.conferir_obrigatorios()
        return
    with pytest.raises(DadoInvalido, match="obrigatóri") as erro:
        produto.conferir_obrigatorios()
    assert erro.value.campo == recusado


def _rotulos(dialogo: ProdutoDialog) -> list[str]:
    return [rotulo.text() for rotulo in dialogo.findChildren(QLabel)]


def test_cadastro_sem_exigencia_salva_sem_cor_e_tamanho(
    banco: Database,
    config: Config,
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert config.salvar_campos_obrigatorios_produto([])
    avisos: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: None))
    dialogo = ProdutoDialog()
    try:
        assert {"Cor:", "Tamanho:"} <= set(_rotulos(dialogo))
        dialogo.nome_edit.setText("CAMISA")
        dialogo.preco_custo_spin.setValue(10)
        dialogo.preco_venda_spin.setValue(20)
        dialogo._salvar_produto()
        assert not avisos
        assert dialogo.result() == ProdutoDialog.DialogCode.Accepted
        assert banco.get_connection().execute(
            "SELECT nome, COALESCE(cor, ''), COALESCE(tamanho, '') FROM produtos"
        ).fetchone() == ("CAMISA", "", "")
    finally:
        dialogo.deleteLater()
        app.processEvents()


def test_cadastro_exige_o_tamanho_marcado_e_volta_ao_campo(
    banco: Database,
    config: Config,
    app: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert config.salvar_campos_obrigatorios_produto(["tamanho"])
    avisos: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    dialogo = ProdutoDialog()
    dialogo.show()
    try:
        assert {"Cor:", "Tamanho*:"} <= set(_rotulos(dialogo))
        dialogo.nome_edit.setText("CAMISA")
        dialogo._salvar_produto()
        assert avisos == [
            "Informe o tamanho do produto: ele é obrigatório pelas Configurações."
        ]
        # focusWidget, e não hasFocus: no CI (offscreen) a janela não fica ativa.
        assert dialogo.focusWidget() is dialogo.tamanho_combo
        assert dialogo.result() != ProdutoDialog.DialogCode.Accepted
        assert banco.get_connection().execute(
            "SELECT COUNT(*) FROM produtos"
        ).fetchone() == (0,)
    finally:
        dialogo.close()
        dialogo.deleteLater()
        app.processEvents()


def test_produto_antigo_sem_cor_continua_sendo_gravado_fora_do_cadastro(
    banco: Database, config: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Inativar e reativar gravam o produto sem passar pelo cadastro."""
    monkeypatch.setattr(Produto, "markup_minimo", staticmethod(lambda: None))
    monkeypatch.setattr(
        Produto, "estoque_negativo_permitido", staticmethod(lambda: False)
    )
    produto = Produto(nome="CAMISA", preco_custo=10, preco_venda=20)
    produto.salvar()
    produto.inativar()
    assert banco.get_connection().execute("SELECT ativo FROM produtos").fetchone() == (
        0,
    )
