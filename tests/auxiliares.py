"""Funções auxiliares compartilhadas pelos testes."""

from pathlib import Path

from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QTableWidget


def texto_celula(tabela: QTableWidget, linha: int, coluna: int) -> str:
    """Texto da célula, exigindo que ela exista."""
    item = tabela.item(linha, coluna)
    assert item is not None
    return item.text()


def textos_pdf(caminho: Path | str) -> list[str]:
    """Texto de cada página do PDF, na ordem das páginas."""
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    textos = [documento.getAllText(p).text() for p in range(documento.pageCount())]
    documento.close()
    return textos


def texto_pdf(caminho: Path | str) -> str:
    """Texto de todas as páginas do PDF, emendado."""
    return "".join(textos_pdf(caminho))
