"""Regras de arquitetura que não podem voltar (decisões do UNTANGLE.md)."""

import subprocess
import sys

from mainerp.data.database_utils import DatabaseUtils
from mainerp.data.models.base_model import BaseModel

_IMPORTAR_DOMINIO = """
import importlib, pkgutil, sys
import mainerp.domain
for modulo in pkgutil.walk_packages(mainerp.domain.__path__, "mainerp.domain."):
    importlib.import_module(modulo.name)
print(sorted(m for m in sys.modules if m.split(".")[0] == "PyQt6"))
"""


def test_dominio_nao_importa_pyqt6() -> None:
    """D-005: componentes de tela ficam em mainerp/ui (ex.: ui/formulario.py)."""
    resultado = subprocess.run(
        [sys.executable, "-c", _IMPORTAR_DOMINIO],
        capture_output=True,
        text=True,
        check=True,
    )
    assert resultado.stdout.strip() == "[]"


def test_uma_so_executar_query() -> None:
    """D-001: consultas avulsas usam DatabaseUtils.executar_query."""
    assert "executar_query" not in vars(BaseModel)
    assert callable(DatabaseUtils.executar_query)
