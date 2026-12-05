"""Utilitários para tabelas Qt."""

from PyQt6.QtWidgets import QHeaderView, QTableWidget

# Coluna "Cor" das tabelas de produtos: comporta 20 caracteres em maiúsculas na
# fonte das tabelas (Segoe UI 11 px; até cerca de 145 px em textos reais), mais a
# margem das células comuns (6 px de cada lado) e a margem do estilo.
LARGURA_COLUNA_COR = 180
# Coluna "Código" das tabelas de produtos: cabe o título por extenso também em 125% e
# 150%, como a coluna "Tamanho".
LARGURA_COLUNA_CODIGO = 70


def configurar_listagem_padrao(tabela: QTableWidget) -> None:
    """Configura uma listagem com altura fixa e ordenação ativa."""
    fixar_altura_linhas(tabela, 22)
    configurar_interacao_listagem(tabela, ordenar=True)


def configurar_interacao_listagem(tabela: QTableWidget, *, ordenar: bool) -> None:
    """Configura seleção, edição, cores e estado inicial da ordenação."""
    tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabela.setAlternatingRowColors(True)
    tabela.setSortingEnabled(ordenar)


def fixar_altura_linhas(tabela: QTableWidget, altura: int = 22) -> None:
    """Fixa a altura das linhas e a reaplica sempre que entram linhas novas.

    Substitui o bloco de ~30 linhas que estava copiado em várias telas.
    """
    vheader = tabela.verticalHeader()
    assert vheader is not None
    vheader.setMinimumSectionSize(altura)
    vheader.setMaximumSectionSize(altura)
    vheader.setDefaultSectionSize(altura)
    vheader.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
    vheader.setCascadingSectionResizes(False)
    vheader.setStretchLastSection(False)
    vheader.setVisible(False)

    def aplicar() -> None:
        try:
            for row in range(tabela.rowCount()):
                tabela.setRowHeight(row, altura)
        except RuntimeError:  # o widget Qt já foi destruído
            pass

    model = tabela.model()
    if model is not None:
        model.rowsInserted.connect(lambda *_: aplicar())
