from pathlib import Path

import pytest
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import QApplication

from mainerp.ui.dialogs.fornecedor_dialog import FornecedorDialog


def test_dialogo_usa_o_icone_da_aplicacao(
    app: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # O aplicativo roda com a pasta de dados como diretório atual, sem icon.ico:
    # um caminho relativo deixava o diálogo sem ícone.
    monkeypatch.chdir(tmp_path)
    icone_anterior = app.windowIcon()
    imagem = QPixmap(16, 16)
    imagem.fill(QColor("red"))
    app.setWindowIcon(QIcon(imagem))
    try:
        dialogo = FornecedorDialog()
        assert not dialogo.windowIcon().isNull()
        assert dialogo.windowIcon().cacheKey() == app.windowIcon().cacheKey()
        dialogo.deleteLater()
    finally:
        app.setWindowIcon(icone_anterior)
