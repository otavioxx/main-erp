"""Visualizador de PDF do sistema (QPdfView), com abertura externa como alternativa.

Os relatórios e comprovantes abrem aqui. Se o módulo QtPdf não estiver disponível
ou o arquivo não puder ser carregado, o PDF é aberto no leitor padrão do Windows.
"""

import shutil
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import QEvent, QModelIndex, QObject, QPointF, QRect, QSize, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QGuiApplication,
    QIntValidator,
    QKeySequence,
    QPageLayout,
    QPainter,
    QPalette,
    QShortcut,
    QWheelEvent,
)
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.domain.utils.export_utils import ExportUtils
from mainerp.ui.icones import icone
from mainerp.ui.listagem_modelo import criar_barra
from mainerp.ui.styles import cores_ativas

try:
    from PyQt6.QtPdf import QPdfDocument, QPdfSearchModel
    from PyQt6.QtPdfWidgets import QPdfView

    QTPDF_DISPONIVEL = True
except ImportError:  # instalação sem PyQt6-Pdf: usa o leitor externo
    if TYPE_CHECKING:  # para o Pyright, os nomes do QtPdf sempre existem
        raise
    QTPDF_DISPONIVEL = False

# A impressão pelo QtPdf é rasterizada; 300 dpi mantém o texto nítido sem gerar
# trabalhos de impressão enormes (a 1200 dpi, duas páginas passavam de 13 MB).
DPI_IMPRESSAO = 300
ZOOMS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)
# Um "dente" da roda do mouse; touchpads mandam frações, somadas até completar um.
PASSO_RODA = 120
INDICE_LARGURA = 0
INDICE_PAGINA = 1


class VisualizadorPdf(QDialog):
    """Mostra um PDF com navegação, zoom, busca, cópia, abertura externa e impressão.

    Abre maximizado e bloqueia o restante do sistema até ser fechado. Minimizar o
    visualizador minimiza o sistema inteiro: no Windows, uma janela com dona
    minimizada vira uma faixa no canto da tela, fora da barra de tarefas.
    """

    def __init__(
        self, caminho: str, titulo: str | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.caminho = caminho
        self.setWindowTitle(titulo or Path(caminho).name)
        self.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self._dimensionar()
        if parent is not None:
            parent.installEventFilter(self)

        self.documento = QPdfDocument(self)
        self.erro = self.documento.load(caminho)
        self.busca = QPdfSearchModel(self)
        self.busca.setDocument(self.documento)
        self.indice_busca = -1

        self.view = QPdfView(self)
        self.view.setDocument(self.documento)
        self.view.setPageMode(QPdfView.PageMode.MultiPage)
        self.view.setPageSpacing(12)
        # O QPdfView pinta o fundo com o papel Dark da paleta, que o tema não
        # define: usa a borda do tema para destacar as páginas em ambos os temas.
        paleta = self.view.palette()
        paleta.setColor(QPalette.ColorRole.Dark, QColor(cores_ativas().border))
        self.view.setPalette(paleta)
        self.view.setSearchModel(self.busca)
        # Ctrl+roda usa os mesmos passos dos botões: o QPdfView só mudaria o fator,
        # sem efeito nos modos de ajuste e sem atualizar o seletor de zoom.
        self._roda_acumulada = 0
        viewport = self.view.viewport()
        if viewport is not None:
            viewport.installEventFilter(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.addWidget(self._criar_barra())
        layout.addWidget(self.view, 1)

        navegador = self.view.pageNavigator()
        if navegador is not None:
            navegador.currentPageChanged.connect(self._pagina_mudou)
        self.busca.countChanged.connect(self._atualizar_busca)
        self._criar_atalhos()
        self._atualizar_paginas()
        self._atualizar_busca()
        # Comprovantes (retrato) cabem inteiros; relatórios (paisagem) pela largura.
        self._escolher_zoom(INDICE_LARGURA if self._paisagem() else INDICE_PAGINA)

    @property
    def carregado(self) -> bool:
        return self.erro == QPdfDocument.Error.None_ and self.documento.pageCount() > 0

    def _dimensionar(self) -> None:
        tela = QGuiApplication.primaryScreen()
        if tela is None:
            self.resize(1100, 800)
            return
        area = tela.availableGeometry()
        self.resize(
            min(1100, int(area.width() * 0.9)), min(860, int(area.height() * 0.9))
        )

    # ---- janela -----------------------------------------------------------------

    def changeEvent(self, a0: QEvent | None) -> None:
        super().changeEvent(a0)
        dona = self.parentWidget()
        if (
            a0 is not None
            and a0.type() == QEvent.Type.WindowStateChange
            and self.isMinimized()
            and dona is not None
        ):
            self.setWindowState(Qt.WindowState.WindowMaximized)
            dona.showMinimized()

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if (
            a0 is self.view.viewport()
            and isinstance(a1, QWheelEvent)
            and a1.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            self._zoom_pela_roda(a1.angleDelta().y())
            return True
        dona = self.parentWidget()
        if (
            a0 is dona
            and dona is not None
            and a1 is not None
            and a1.type() == QEvent.Type.WindowStateChange
            and not dona.isMinimized()
            and self.isVisible()
        ):
            # Ao restaurar o sistema, o visualizador volta maximizado e à frente.
            QTimer.singleShot(0, self._reexibir)
        return super().eventFilter(a0, a1)

    def _reexibir(self) -> None:
        self.showMaximized()
        self.raise_()
        self.activateWindow()

    def _paisagem(self) -> bool:
        if self.documento.pageCount() == 0:
            return False
        tamanho = self.documento.pagePointSize(0)
        return tamanho.width() > tamanho.height()

    # ---- barra ----------------------------------------------------------------

    def _botao(
        self, texto: str, dica: str, nome_icone: str, classe: str = "secondary"
    ) -> QPushButton:
        botao = QPushButton(texto)
        botao.setProperty("class", classe)
        botao.setToolTip(dica)
        cores = cores_ativas()
        cor = cores.button_semantic_text if classe == "primary" else cores.text_primary
        botao.setIcon(icone(nome_icone, cor))
        # Com a janela aberta, a troca de tema recolore o ícone como nas listagens.
        botao.setProperty("icone_listagem", nome_icone)
        botao.setIconSize(QSize(16, 16))
        return botao

    def _criar_barra(self) -> QWidget:
        barra = criar_barra("barra_visualizador")
        linha = QHBoxLayout(barra)
        linha.setContentsMargins(6, 4, 6, 4)
        linha.setSpacing(4)

        self.btn_anterior = self._botao("", "Página anterior", "chevron-left", "icone")
        self.campo_pagina = QLineEdit()
        self.campo_pagina.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.campo_pagina.setFixedWidth(52)
        self.campo_pagina.setToolTip("Digite o número da página e tecle Enter")
        self.lbl_paginas = QLabel()
        self.btn_proxima = self._botao("", "Próxima página", "chevron-right", "icone")
        for widget in (
            self.btn_anterior,
            self.campo_pagina,
            self.lbl_paginas,
            self.btn_proxima,
        ):
            linha.addWidget(widget)
        linha.addSpacing(12)

        self.btn_menos = self._botao("", "Diminuir zoom (Ctrl+-)", "zoom-out", "icone")
        self.combo_zoom = QComboBox()
        self.combo_zoom.addItems(["Largura da página", "Página inteira"])
        self.combo_zoom.addItems([f"{int(z * 100)}%" for z in ZOOMS])
        self.combo_zoom.setToolTip("Zoom (Ctrl+0: largura da página)")
        self.btn_mais = self._botao("", "Aumentar zoom (Ctrl++)", "zoom-in", "icone")
        for widget in (self.btn_menos, self.combo_zoom, self.btn_mais):
            linha.addWidget(widget)
        linha.addSpacing(12)

        self.campo_busca = QLineEdit()
        self.campo_busca.setPlaceholderText("Localizar no documento (Ctrl+F)")
        self.campo_busca.setClearButtonEnabled(True)
        self.campo_busca.setMinimumWidth(200)
        self.btn_busca_anterior = self._botao(
            "", "Resultado anterior (Shift+Enter)", "chevron-left", "icone"
        )
        self.btn_busca_proxima = self._botao(
            "", "Próximo resultado (Enter)", "chevron-right", "icone"
        )
        self.lbl_busca = QLabel()
        self.lbl_busca.setProperty("class", "muted")
        for widget in (
            self.campo_busca,
            self.btn_busca_anterior,
            self.btn_busca_proxima,
            self.lbl_busca,
        ):
            linha.addWidget(widget)
        linha.addStretch(1)

        self.btn_salvar = self._botao("Salvar", "Salvar uma cópia (Ctrl+S)", "save")
        self.btn_externo = self._botao(
            "Abrir fora", "Abrir no leitor de PDF do Windows", "external-link"
        )
        self.btn_imprimir = self._botao(
            "Imprimir", "Imprimir (Ctrl+P)", "printer", "primary"
        )
        for widget in (self.btn_salvar, self.btn_externo, self.btn_imprimir):
            linha.addWidget(widget)

        self.btn_anterior.clicked.connect(lambda: self.ir_para(self._pagina() - 1))
        self.btn_proxima.clicked.connect(lambda: self.ir_para(self._pagina() + 1))
        self.campo_pagina.returnPressed.connect(self._pagina_digitada)
        self.btn_menos.clicked.connect(lambda: self.passo_zoom(-1))
        self.btn_mais.clicked.connect(lambda: self.passo_zoom(1))
        self.combo_zoom.activated.connect(self._escolher_zoom)
        self.campo_busca.textChanged.connect(self._buscar)
        self.campo_busca.returnPressed.connect(lambda: self.ir_para_resultado(1))
        self.btn_busca_anterior.clicked.connect(lambda: self.ir_para_resultado(-1))
        self.btn_busca_proxima.clicked.connect(lambda: self.ir_para_resultado(1))
        self.btn_salvar.clicked.connect(self.salvar_copia)
        self.btn_externo.clicked.connect(self.abrir_externamente)
        self.btn_imprimir.clicked.connect(self.imprimir)
        return barra

    def _criar_atalhos(self) -> None:
        atalhos = (
            (QKeySequence.StandardKey.Find, self._focar_busca),
            (QKeySequence.StandardKey.Print, self.imprimir),
            (QKeySequence.StandardKey.Save, self.salvar_copia),
            (QKeySequence.StandardKey.ZoomIn, lambda: self.passo_zoom(1)),
            ("Ctrl+=", lambda: self.passo_zoom(1)),
            (QKeySequence.StandardKey.ZoomOut, lambda: self.passo_zoom(-1)),
            ("Ctrl+0", lambda: self._escolher_zoom(INDICE_LARGURA)),
            ("Shift+Return", lambda: self.ir_para_resultado(-1)),
        )
        for tecla, acao in atalhos:
            QShortcut(QKeySequence(tecla), self).activated.connect(acao)

    # ---- páginas e zoom ---------------------------------------------------------

    def _pagina(self) -> int:
        navegador = self.view.pageNavigator()
        return navegador.currentPage() if navegador is not None else 0

    def ir_para(self, pagina: int) -> None:
        navegador = self.view.pageNavigator()
        if navegador is not None and 0 <= pagina < self.documento.pageCount():
            navegador.jump(pagina, QPointF(), navegador.currentZoom())

    def _pagina_digitada(self) -> None:
        texto = self.campo_pagina.text()
        if texto.isdigit():
            self.ir_para(int(texto) - 1)

    def _atualizar_paginas(self) -> None:
        total = max(self.documento.pageCount(), 1)
        self.campo_pagina.setValidator(QIntValidator(1, total, self.campo_pagina))
        self.lbl_paginas.setText(f"de {total}")
        self._pagina_mudou(self._pagina())

    def _pagina_mudou(self, pagina: int) -> None:
        self.campo_pagina.setText(str(pagina + 1))
        self.btn_anterior.setEnabled(pagina > 0)
        self.btn_proxima.setEnabled(pagina < self.documento.pageCount() - 1)

    def _escolher_zoom(self, indice: int) -> None:
        if indice == INDICE_LARGURA:
            self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        elif indice == INDICE_PAGINA:
            self.view.setZoomMode(QPdfView.ZoomMode.FitInView)
        else:
            self.view.setZoomMode(QPdfView.ZoomMode.Custom)
            self.view.setZoomFactor(ZOOMS[indice - 2])
        self.combo_zoom.setCurrentIndex(indice)

    def _zoom_atual(self) -> float:
        """Zoom que aparece na tela; nos modos de ajuste, o calculado pelo QPdfView."""
        modo = self.view.zoomMode()
        viewport = self.view.viewport()
        if (
            modo == QPdfView.ZoomMode.Custom
            or viewport is None
            or self.documento.pageCount() == 0
        ):
            return self.view.zoomFactor()
        pagina = self.documento.pagePointSize(0)
        margens = self.view.documentMargins()
        pixels_por_ponto = self.view.logicalDpiY() / 72
        largura = (viewport.width() - margens.left() - margens.right()) / (
            pagina.width() * pixels_por_ponto
        )
        if modo == QPdfView.ZoomMode.FitToWidth:
            return largura
        altura = (viewport.height() - margens.top() - margens.bottom()) / (
            pagina.height() * pixels_por_ponto
        )
        return min(largura, altura)

    def _zoom_pela_roda(self, delta: int) -> None:
        self._roda_acumulada += delta
        while abs(self._roda_acumulada) >= PASSO_RODA:
            direcao = 1 if self._roda_acumulada > 0 else -1
            self._roda_acumulada -= direcao * PASSO_RODA
            self.passo_zoom(direcao)

    def passo_zoom(self, direcao: int) -> None:
        """Vai para o próximo zoom fixo acima (1) ou abaixo (-1) do atual."""
        atual = self._zoom_atual()
        if direcao > 0:
            candidatos = [z for z in ZOOMS if z > atual + 0.01]
            alvo = min(candidatos) if candidatos else None
        else:
            candidatos = [z for z in ZOOMS if z < atual - 0.01]
            alvo = max(candidatos) if candidatos else None
        if alvo is not None:
            self._escolher_zoom(ZOOMS.index(alvo) + 2)

    # ---- busca ------------------------------------------------------------------

    def _focar_busca(self) -> None:
        self.campo_busca.setFocus()
        self.campo_busca.selectAll()

    def _buscar(self, texto: str) -> None:
        self.indice_busca = -1
        self.busca.setSearchString(texto)

    def total_resultados(self) -> int:
        return self.busca.rowCount(QModelIndex())

    def _atualizar_busca(self) -> None:
        total = self.total_resultados()
        if not self.campo_busca.text():
            self.lbl_busca.setText("")
        elif total == 0:
            self.lbl_busca.setText("Nenhum resultado")
        else:
            self.lbl_busca.setText(f"{max(self.indice_busca + 1, 0)} de {total}")
        self.btn_busca_anterior.setEnabled(total > 0)
        self.btn_busca_proxima.setEnabled(total > 0)

    def ir_para_resultado(self, passo: int) -> None:
        total = self.total_resultados()
        if total == 0:
            return
        self.indice_busca = (self.indice_busca + passo) % total
        self.view.setCurrentSearchResultIndex(self.indice_busca)
        resultado = self.busca.resultAtIndex(self.indice_busca)
        self._rolar_para(resultado.page(), resultado.location().y())
        self._atualizar_busca()

    def _rolar_para(self, pagina: int, y_pontos: float) -> None:
        """Rola até a altura ``y_pontos`` da página, no modo de várias páginas.

        No Qt 6.12, ``QPdfPageNavigator.jump`` não rola dentro da página atual; a
        escala é deduzida da altura total do conteúdo rolável.
        """
        barra = self.view.verticalScrollBar()
        viewport = self.view.viewport()
        if barra is None or viewport is None:
            return
        alturas = [
            self.documento.pagePointSize(i).height()
            for i in range(self.documento.pageCount())
        ]
        if not alturas:
            return
        margens = self.view.documentMargins()
        espaco = self.view.pageSpacing()
        fixo = margens.top() + margens.bottom() + espaco * (len(alturas) - 1)
        escala = (barra.maximum() + viewport.height() - fixo) / sum(alturas)
        topo = margens.top() + sum(h * escala + espaco for h in alturas[:pagina])
        barra.setValue(int(topo + y_pontos * escala - viewport.height() / 3))

    # ---- saídas -----------------------------------------------------------------

    def salvar_copia(self) -> None:
        sugestao = str(Path.home() / "Documents" / Path(self.caminho).name)
        destino, _ = QFileDialog.getSaveFileName(
            self, "Salvar cópia do PDF", sugestao, "PDF (*.pdf)"
        )
        if not destino:
            return
        try:
            shutil.copyfile(self.caminho, destino)
        except OSError as erro:
            registrar_excecao(__name__, "Falha ao salvar cópia do PDF")
            QMessageBox.warning(
                self, "Salvar cópia", f"Não foi possível salvar:\n{erro}"
            )

    def abrir_externamente(self) -> None:
        if not ExportUtils.abrir_arquivo(self.caminho):
            QMessageBox.warning(
                self,
                "Abrir fora",
                f"Não foi possível abrir o leitor de PDF.\nArquivo: {self.caminho}",
            )

    def imprimir(self) -> None:
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageOrientation(
            QPageLayout.Orientation.Landscape
            if self._paisagem()
            else QPageLayout.Orientation.Portrait
        )
        total = self.documento.pageCount()
        dialogo = QPrintDialog(printer, self)
        dialogo.setMinMax(1, total)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            imprimir_documento(self.documento, printer)
        except OSError as erro:
            registrar_excecao(__name__, "Falha ao imprimir PDF")
            QMessageBox.warning(self, "Imprimir", f"Não foi possível imprimir:\n{erro}")


def imprimir_documento(documento: "QPdfDocument", printer: QPrinter) -> None:
    """Renderiza as páginas escolhidas e centraliza cada uma na área útil."""
    total = documento.pageCount()
    inicio, fim = printer.fromPage(), printer.toPage()
    if inicio == 0:  # sem intervalo escolhido: todas as páginas
        inicio, fim = 1, total
    painter = QPainter()
    if not painter.begin(printer):
        raise OSError("A impressora não aceitou o trabalho.")
    try:
        area = printer.pageLayout().paintRectPixels(printer.resolution())
        fator = min(1.0, DPI_IMPRESSAO / printer.resolution())
        for numero in range(inicio - 1, min(fim, total)):
            if numero > inicio - 1:
                printer.newPage()
            pontos = documento.pagePointSize(numero)
            escala = min(area.width() / pontos.width(), area.height() / pontos.height())
            largura = int(pontos.width() * escala)
            altura = int(pontos.height() * escala)
            imagem = documento.render(
                numero, QSize(int(largura * fator), int(altura * fator))
            )
            destino = QRect(
                (area.width() - largura) // 2,
                (area.height() - altura) // 2,
                largura,
                altura,
            )
            painter.drawImage(destino, imagem)
    finally:
        painter.end()


def abrir_pdf(parent: QWidget | None, caminho: str, titulo: str | None = None) -> bool:
    """Abre o PDF no visualizador; se não for possível, no leitor externo."""
    if QTPDF_DISPONIVEL:
        try:
            janela = parent.window() if parent is not None else None
            visualizador = VisualizadorPdf(caminho, titulo, janela)
            if visualizador.carregado:
                visualizador.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
                visualizador.showMaximized()
                return True
            visualizador.deleteLater()
        except Exception:
            registrar_excecao(__name__, "Falha no visualizador de PDF")
    return ExportUtils.abrir_arquivo(caminho)


def mostrar_pdf(parent: QWidget | None, caminho: str | None, titulo: str) -> None:
    """Mostra o PDF gerado ou avisa por que não foi possível."""
    if not caminho:
        QMessageBox.warning(
            parent,
            titulo,
            "Não foi possível gerar o arquivo. Os detalhes estão no log.",
        )
        return
    if not abrir_pdf(parent, caminho, titulo):
        QMessageBox.warning(
            parent,
            titulo,
            f"Arquivo salvo em: {caminho}\nNão foi possível abrir automaticamente.",
        )
