"""A suíte nunca pode usar a pasta de dados real do usuário."""

import os
import tempfile
from pathlib import Path

from mainerp.core import paths


def test_pasta_de_dados_e_temporaria_da_execucao() -> None:
    pasta = paths.DATA_DIR.resolve()

    assert pasta == Path(os.environ["MAINERP_DATA"]).resolve()
    assert pasta.name.startswith("pluma-testes-")
    assert pasta.parent == Path(tempfile.gettempdir()).resolve()


def test_pasta_de_dados_nao_e_a_do_usuario() -> None:
    local_appdata = os.environ.get("LOCALAPPDATA")
    reais = [Path.home() / ".mainerp" / "dados"]
    if local_appdata:
        reais.append(Path(local_appdata) / "MainERP" / "dados")

    pasta = paths.DATA_DIR.resolve()
    for real in reais:
        real = real.resolve()
        assert pasta != real
        assert real not in pasta.parents
