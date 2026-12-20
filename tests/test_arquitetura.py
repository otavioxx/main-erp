"""Regras de arquitetura que não podem voltar (decisões do UNTANGLE.md)."""

import subprocess
import sys
from pathlib import Path

import pytest

import mainerp.ui
from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models.base_model import BaseModel

_IMPORTAR_PACOTE = """
import importlib, pkgutil, sys
pacote = importlib.import_module(sys.argv[1])
for modulo in pkgutil.walk_packages(pacote.__path__, sys.argv[1] + "."):
    importlib.import_module(modulo.name)
print(sorted(m for m in sys.modules if m.split(".")[0] == "PyQt6"))
"""


@pytest.mark.parametrize("pacote", ["mainerp.domain", "mainerp.web"])
def test_pacote_nao_importa_pyqt6(pacote: str) -> None:
    """D-005: componentes de tela ficam em mainerp/ui (ex.: ui/formulario.py)."""
    resultado = subprocess.run(
        [sys.executable, "-c", _IMPORTAR_PACOTE, pacote],
        capture_output=True,
        text=True,
        check=True,
    )
    assert resultado.stdout.strip() == "[]"


def test_uma_so_executar_query() -> None:
    """D-001: consultas avulsas usam DatabaseUtils.executar_query."""
    assert "executar_query" not in vars(BaseModel)
    assert callable(DatabaseUtils.executar_query)


def test_toda_tabela_muda_de_linha_com_a_roda_do_mouse() -> None:
    """Regra de docs/identidade_visual.md (Navegação por teclado)."""
    # Comparação do backup: sem seleção e sem barra de rolagem.
    excecoes = {"restore_backup_dialog.py"}
    ligacoes = (
        "configurar_interacao_listagem(",
        "configurar_listagem_padrao(",
        "rolar_por_linha(",
    )
    faltando = []
    for arquivo in Path(mainerp.ui.__path__[0]).rglob("*.py"):
        codigo = arquivo.read_text(encoding="utf-8")
        tabelas = codigo.count("= QTableWidget(")
        if arquivo.name not in excecoes and tabelas > sum(
            codigo.count(ligacao) for ligacao in ligacoes
        ):
            faltando.append(arquivo.name)
    assert faltando == []
