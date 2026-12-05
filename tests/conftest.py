"""Configuração comum dos testes."""

import gc
import hashlib
import json
from collections.abc import Iterator, Mapping

import pytest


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
