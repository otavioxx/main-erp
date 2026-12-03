"""Configuração comum dos testes."""

import gc
from collections.abc import Iterator

import pytest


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
