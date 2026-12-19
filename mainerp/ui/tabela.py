"""Utilitários para tabelas Qt."""

from collections.abc import Mapping

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QHeaderView, QTableView, QTableWidget, QWidget

# Coluna "Cor" das tabelas de produtos: comporta 20 caracteres em maiúsculas na
# fonte das tabelas (Segoe UI 11 px; até cerca de 145 px em textos reais), mais a
# margem das células comuns (6 px de cada lado) e a margem do estilo.
LARGURA_COLUNA_COR = 180
# Coluna "Código" das tabelas de produtos: cabe o título por extenso também em 125% e
# 150%, como a coluna "Tamanho".
LARGURA_COLUNA_CODIGO = 70
# Listas de produtos: a Descrição não fica abaixo disto; antes, as colunas de
# texto secundárias encolhem até LARGURA_MINIMA_ENCOLHIVEL (cabem cerca de 12 caracteres).
LARGURA_MINIMA_DESCRICAO = 240
LARGURA_MINIMA_ENCOLHIVEL = 120


def configurar_listagem_padrao(tabela: QTableWidget) -> None:
    """Configura uma listagem com altura fixa e ordenação ativa."""
    fixar_altura_linhas(tabela, 22)
    configurar_interacao_listagem(tabela, ordenar=True)


def configurar_interacao_listagem(tabela: QTableWidget, *, ordenar: bool) -> None:
    """Configura seleção, edição, cores, ordenação inicial e a roda do mouse."""
    tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    # A seleção é por linha: o Tab passa ao próximo controle em vez de andar
    # entre as células (as setas continuam movendo a seleção).
    tabela.setTabKeyNavigation(False)
    tabela.setAlternatingRowColors(True)
    tabela.setSortingEnabled(ordenar)
    rolar_por_linha(tabela)


class _RolagemPorLinha(QObject):
    """Troca a rolagem do mouse pela mudança da linha selecionada."""

    PASSO = 120  # um "dente" da roda; o touchpad envia frações

    def __init__(self, tabela: QTableWidget, viewport: QWidget) -> None:
        super().__init__(tabela)
        self._tabela = tabela
        self._viewport = viewport
        self._acumulado = 0
        viewport.installEventFilter(self)

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if a0 is self._viewport and isinstance(a1, QWheelEvent):
            self._rolar(a1.angleDelta().y())
            return True
        return super().eventFilter(a0, a1)

    def _rolar(self, delta: int) -> None:
        if self._tabela.rowCount() == 0:
            return
        if self._tabela.currentRow() == -1:
            self._tabela.setCurrentCell(0, 0)
            return
        self._acumulado += delta
        linhas = abs(self._acumulado) // self.PASSO
        if linhas:
            passo = -1 if self._acumulado > 0 else 1
            self._acumulado = 0
            for _ in range(linhas):
                self._mover(passo)

    def _mover(self, passo: int) -> None:
        """Só rola a lista quando a seleção está na primeira ou última visível."""
        tabela = self._tabela
        atual = tabela.currentRow()
        proxima = atual + passo
        if not 0 <= proxima < tabela.rowCount():
            return
        primeira = tabela.rowAt(0)
        ultima = tabela.rowAt(self._viewport.height() - 1)
        item = tabela.item(proxima, 0)
        if item is not None:
            if passo > 0 and ultima != -1 and atual >= ultima:
                tabela.scrollToItem(item, QTableWidget.ScrollHint.PositionAtBottom)
            elif passo < 0 and atual <= primeira:
                tabela.scrollToItem(item, QTableWidget.ScrollHint.PositionAtTop)
        tabela.setCurrentCell(proxima, 0)


def rolar_por_linha(tabela: QTableWidget) -> None:
    """A roda do mouse muda a linha selecionada, uma a uma.

    ``configurar_interacao_listagem`` já chama; use só nas tabelas sem ela.
    """
    viewport = tabela.viewport()
    if viewport is not None:
        _RolagemPorLinha(tabela, viewport)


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


class _AjusteColunaPrincipal(QObject):
    """Reajusta a coluna principal sempre que a área visível da tabela muda."""

    def __init__(
        self,
        tabela: QTableView,
        coluna: int,
        minimo: int,
        minimos: Mapping[int, int],
    ) -> None:
        super().__init__(tabela)
        self._tabela = tabela
        self._coluna = coluna
        self._minimo = minimo
        self._minimos = dict(minimos)
        modelo = tabela.model()
        total = modelo.columnCount() if modelo is not None else 0
        # Larguras definidas pela tela; as encolhíveis voltam a elas quando há espaço.
        self._base = {
            i: tabela.columnWidth(i)
            for i in range(total)
            if i != coluna and not tabela.isColumnHidden(i)
        }

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if a1 is not None and a1.type() == QEvent.Type.Resize:
            self.aplicar()
        return False

    def aplicar(self) -> None:
        viewport = self._tabela.viewport()
        if viewport is None:
            return
        disponivel = viewport.width()
        larguras = dict(self._base)
        falta = self._minimo - (disponivel - sum(larguras.values()))
        capacidade = {
            i: max(0, larguras[i] - minimo)
            for i, minimo in self._minimos.items()
            if i in larguras
        }
        total_capacidade = sum(capacidade.values())
        if falta > 0 and total_capacidade > 0:
            reduzir = min(falta, total_capacidade)
            for i, folga in capacidade.items():
                # Arredonda para cima: 1 px a mais já mostraria a barra de rolagem.
                larguras[i] -= -(-reduzir * folga // total_capacidade)
        for i, largura in larguras.items():
            if self._tabela.columnWidth(i) != largura:
                self._tabela.setColumnWidth(i, largura)
        self._tabela.setColumnWidth(
            self._coluna, max(self._minimo, disponivel - sum(larguras.values()))
        )


def ajustar_coluna_principal(
    tabela: QTableView,
    coluna: int,
    *,
    minimo: int,
    minimos: Mapping[int, int] | None = None,
) -> None:
    """Faz a coluna principal ocupar o espaço livre, sem ficar abaixo de ``minimo``.

    As outras colunas mantêm as larguras já definidas. Quando falta espaço (janela
    estreita ou escala de 150% no Windows), as colunas de ``minimos`` encolhem
    proporcionalmente até a largura mínima de cada uma; se ainda faltar, a tabela
    mostra a barra de rolagem horizontal. Todas as colunas devem ter modo
    ``Fixed`` ou ``Interactive`` (não ``Stretch``) e as larguras já aplicadas.
    """
    viewport = tabela.viewport()
    if viewport is None:
        return
    ajuste = _AjusteColunaPrincipal(tabela, coluna, minimo, minimos or {})
    viewport.installEventFilter(ajuste)
    ajuste.aplicar()
