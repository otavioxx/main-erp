"""Configuração comum dos testes."""

import gc
import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

# A pasta de dados é resolvida na importação de ``mainerp.core.paths``: sem
# ``MAINERP_DATA``, ela seria a pasta real do usuário. Este arquivo é carregado
# antes dos módulos de teste, então toda execução usa uma pasta temporária nova,
# mesmo que a variável já esteja definida no ambiente.
PASTA_DADOS_TESTES = Path(tempfile.mkdtemp(prefix="pluma-testes-"))
os.environ["MAINERP_DATA"] = str(PASTA_DADOS_TESTES)


def pytest_unconfigure(config: pytest.Config) -> None:
    """Apaga a pasta de dados temporária ao fim da execução."""
    shutil.rmtree(PASTA_DADOS_TESTES, ignore_errors=True)


@pytest.fixture(scope="session")
def app() -> QApplication:
    """A ``QApplication`` da execução, criada no primeiro teste que precisar dela.

    Para aplicar um tema, o módulo de teste pode sobrescrever a fixture pedindo
    esta: ``def app(app: QApplication) -> QApplication``.
    """
    instancia = QApplication.instance()
    if isinstance(instancia, QApplication):
        return instancia
    return QApplication([])


@pytest.fixture(scope="session")
def pacotes_release(tmp_path_factory: pytest.TempPathFactory) -> Mapping[str, bytes]:
    """ZIP, instalador e ``version.json`` gerados do repositório, por nome de arquivo."""
    from instalador import criar_release
    from publicacao import criar_instalador

    pasta = tmp_path_factory.mktemp("pacotes")
    zip_caminho = criar_release.construir_zip(pasta)
    pyz_caminho = criar_instalador.construir_instalador(pasta)
    zip_dados = zip_caminho.read_bytes()
    manifesto = {
        "version": criar_release.ler_versao(),
        "url": zip_caminho.name,
        "sha256": hashlib.sha256(zip_dados).hexdigest(),
    }
    return {
        zip_caminho.name: zip_dados,
        pyz_caminho.name: pyz_caminho.read_bytes(),
        "version.json": json.dumps(manifesto).encode(),
    }


@pytest.fixture(autouse=True)
def _coletar_lixo_entre_testes() -> Iterator[None]:
    """Destrói, ao fim de cada teste, as telas presas em ciclos de referência.

    Telas como a ConfigView só são liberadas pelo coletor de ciclos do Python. Sem
    esta coleta, ela pode ocorrer dentro de ``QApplication.setStyleSheet`` num teste
    seguinte, destruindo um widget enquanto o Qt percorre todos eles (falha de
    segmentação observada no CI em ``test_config_view``).
    """
    yield
    gc.collect()
