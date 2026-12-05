"""Visualizador de PDF (QPdfView) e abertura dos documentos gerados."""

from collections.abc import Callable
from pathlib import Path

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QPalette, QWheelEvent
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtPdfWidgets import QPdfView
from PyQt6.QtPrintSupport import QPrinter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QPushButton,
)
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from mainerp.ui.dialogs import visualizador_pdf
from mainerp.ui.dialogs.visualizador_pdf import (
    INDICE_LARGURA,
    INDICE_PAGINA,
    VisualizadorPdf,
    abrir_pdf,
    imprimir_documento,
    mostrar_pdf,
)
from mainerp.ui.icones import icone
from mainerp.ui.styles import aplicar_tema, cores_ativas


@pytest.fixture
def app(app: QApplication) -> QApplication:
    aplicar_tema(app, "light")
    return app


def _criar_pdf(caminho: Path, paginas: int = 2, paisagem: bool = False) -> Path:
    tamanho = landscape(A4) if paisagem else A4
    pdf = canvas.Canvas(str(caminho), pagesize=tamanho)
    for numero in range(1, paginas + 1):
        pdf.drawString(72, 760 if not paisagem else 520, f"Pagina {numero}")
        pdf.drawString(72, 80, f"Total geral da pagina {numero}")
        pdf.showPage()
    pdf.save()
    return caminho


def _esperar(condicao: Callable[[], bool], limite_ms: int = 3000) -> bool:
    for _ in range(limite_ms // 50):
        if condicao():
            return True
        QTest.qWait(50)  # type: ignore[reportCallIssue]
    return condicao()


@pytest.fixture
def visualizador(app: QApplication, tmp_path: Path):
    dialogo = VisualizadorPdf(str(_criar_pdf(tmp_path / "doc.pdf")), "Comprovante")
    dialogo.show()
    QTest.qWait(50)  # type: ignore[reportCallIssue]
    yield dialogo
    dialogo.close()
    dialogo.deleteLater()


def test_carrega_pdf_e_mostra_paginas(visualizador: VisualizadorPdf) -> None:
    assert visualizador.carregado
    assert visualizador.windowTitle() == "Comprovante"
    assert visualizador.documento.pageCount() == 2
    assert visualizador.campo_pagina.text() == "1"
    assert visualizador.lbl_paginas.text() == "de 2"
    assert not visualizador.btn_anterior.isEnabled()
    assert visualizador.btn_proxima.isEnabled()


def test_fundo_das_paginas_usa_a_borda_do_tema(
    visualizador: VisualizadorPdf,
) -> None:
    fundo = visualizador.view.palette().color(QPalette.ColorRole.Dark)
    assert fundo.name().upper() == cores_ativas().border


def test_botoes_de_icone_sao_quadrados_com_a_altura_dos_campos(
    visualizador: VisualizadorPdf,
) -> None:
    visualizador.show()
    QApplication.processEvents()
    altura = visualizador.campo_pagina.height()
    assert visualizador.btn_imprimir.height() == altura
    for botao in (
        visualizador.btn_anterior,
        visualizador.btn_proxima,
        visualizador.btn_menos,
        visualizador.btn_mais,
        visualizador.btn_busca_anterior,
        visualizador.btn_busca_proxima,
    ):
        assert (botao.width(), botao.height()) == (altura, altura)
    visualizador.close()


def test_navega_entre_paginas(visualizador: VisualizadorPdf) -> None:
    visualizador.ir_para(1)
    assert _esperar(lambda: visualizador.campo_pagina.text() == "2")
    assert visualizador.btn_anterior.isEnabled()
    assert not visualizador.btn_proxima.isEnabled()

    visualizador.ir_para(5)  # fora do documento: ignorado
    assert visualizador.campo_pagina.text() == "2"


def test_zoom_inicial_depende_da_orientacao(app: QApplication, tmp_path: Path) -> None:
    retrato = VisualizadorPdf(str(_criar_pdf(tmp_path / "retrato.pdf")))
    paisagem = VisualizadorPdf(
        str(_criar_pdf(tmp_path / "paisagem.pdf", paisagem=True))
    )
    try:
        assert retrato.combo_zoom.currentIndex() == INDICE_PAGINA
        assert paisagem.combo_zoom.currentIndex() == INDICE_LARGURA
    finally:
        retrato.deleteLater()
        paisagem.deleteLater()


def test_passo_de_zoom_respeita_os_limites(visualizador: VisualizadorPdf) -> None:
    visualizador.combo_zoom.setCurrentIndex(4)  # 100%
    visualizador.combo_zoom.activated.emit(4)
    assert visualizador.view.zoomFactor() == pytest.approx(1.0)

    visualizador.passo_zoom(1)
    assert visualizador.view.zoomFactor() == pytest.approx(1.25)
    visualizador.passo_zoom(-1)
    visualizador.passo_zoom(-1)
    assert visualizador.view.zoomFactor() == pytest.approx(0.75)

    for _ in range(10):
        visualizador.passo_zoom(1)
    assert visualizador.view.zoomFactor() == pytest.approx(3.0)


def _rodar(
    visualizador: VisualizadorPdf,
    delta: int,
    teclas: Qt.KeyboardModifier = Qt.KeyboardModifier.ControlModifier,
) -> None:
    viewport = visualizador.view.viewport()
    assert viewport is not None
    posicao = QPointF(100, 100)
    evento = QWheelEvent(
        posicao,
        QPointF(viewport.mapToGlobal(posicao.toPoint())),
        QPoint(),
        QPoint(0, delta),
        Qt.MouseButton.NoButton,
        teclas,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(viewport, evento)


def _extensao(visualizador: VisualizadorPdf) -> tuple[int, int]:
    view = visualizador.view
    horizontal, vertical = view.horizontalScrollBar(), view.verticalScrollBar()
    viewport = view.viewport()
    assert horizontal is not None and vertical is not None and viewport is not None
    return (
        horizontal.maximum() + viewport.width(),
        vertical.maximum() + viewport.height(),
    )


def test_ctrl_roda_aplica_zoom_e_atualiza_o_seletor(
    visualizador: VisualizadorPdf,
) -> None:
    """Antes, no modo de ajuste, o Ctrl+roda não fazia efeito e o seletor não mudava."""
    assert visualizador.combo_zoom.currentIndex() == INDICE_PAGINA
    inicial = visualizador._zoom_atual()

    _rodar(visualizador, 120)

    esperado = min(z for z in visualizador_pdf.ZOOMS if z > inicial + 0.01)
    assert visualizador.view.zoomMode() == QPdfView.ZoomMode.Custom
    assert visualizador.view.zoomFactor() == pytest.approx(esperado)
    assert visualizador.combo_zoom.currentText() == f"{int(esperado * 100)}%"

    _rodar(visualizador, -120)
    menor = max(z for z in visualizador_pdf.ZOOMS if z < esperado - 0.01)
    assert visualizador.combo_zoom.currentText() == f"{int(menor * 100)}%"


def test_roda_sem_ctrl_nao_muda_o_zoom_e_touchpad_acumula(
    visualizador: VisualizadorPdf,
) -> None:
    _rodar(visualizador, -120, Qt.KeyboardModifier.NoModifier)
    assert visualizador.combo_zoom.currentIndex() == INDICE_PAGINA

    visualizador._escolher_zoom(4)  # 100%
    _rodar(visualizador, 60)
    assert visualizador.combo_zoom.currentText() == "100%"
    _rodar(visualizador, 60)
    assert visualizador.combo_zoom.currentText() == "125%"


@pytest.mark.parametrize("indice", [INDICE_LARGURA, INDICE_PAGINA])
def test_zoom_atual_nos_modos_de_ajuste(
    visualizador: VisualizadorPdf, indice: int
) -> None:
    """O passo parte do zoom que aparece na tela: o mesmo fator, em modo
    personalizado, ocupa o mesmo espaço que o modo de ajuste."""
    visualizador._escolher_zoom(indice)
    QApplication.processEvents()
    ajuste = _extensao(visualizador)
    fator = visualizador._zoom_atual()

    visualizador.view.setZoomMode(QPdfView.ZoomMode.Custom)
    visualizador.view.setZoomFactor(fator)
    QApplication.processEvents()

    largura, altura = _extensao(visualizador)
    assert largura == pytest.approx(ajuste[0], abs=2)
    assert altura == pytest.approx(ajuste[1], abs=2)


def test_busca_conta_resultados_e_avanca(visualizador: VisualizadorPdf) -> None:
    visualizador.campo_busca.setText("total geral")
    assert _esperar(lambda: visualizador.total_resultados() == 2)
    assert visualizador.lbl_busca.text() == "0 de 2"

    visualizador.ir_para_resultado(1)
    assert visualizador.lbl_busca.text() == "1 de 2"
    visualizador.ir_para_resultado(1)
    assert visualizador.lbl_busca.text() == "2 de 2"
    visualizador.ir_para_resultado(1)  # volta ao primeiro
    assert visualizador.lbl_busca.text() == "1 de 2"

    visualizador.campo_busca.setText("inexistente")
    assert _esperar(lambda: visualizador.lbl_busca.text() == "Nenhum resultado")
    assert not visualizador.btn_busca_proxima.isEnabled()


def test_salvar_copia_grava_o_pdf(
    visualizador: VisualizadorPdf, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destino = tmp_path / "copia.pdf"
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(destino), "")
    )
    visualizador.salvar_copia()
    assert destino.read_bytes() == Path(visualizador.caminho).read_bytes()


def _imprimir_em_pdf(
    origem: Path, destino: Path, intervalo: tuple[int, int] | None = None
) -> int:
    documento = QPdfDocument(None)
    documento.load(str(origem))
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(destino))
    if intervalo:
        printer.setFromTo(*intervalo)
    imprimir_documento(documento, printer)
    impresso = QPdfDocument(None)
    impresso.load(str(destino))
    return impresso.pageCount()


def test_impressao_inclui_todas_as_paginas_ou_o_intervalo(
    app: QApplication, tmp_path: Path
) -> None:
    origem = _criar_pdf(tmp_path / "doc.pdf", paginas=3)
    assert _imprimir_em_pdf(origem, tmp_path / "todas.pdf") == 3
    assert _imprimir_em_pdf(origem, tmp_path / "uma.pdf", (2, 2)) == 1


def test_impressao_limita_a_resolucao_da_imagem(
    app: QApplication, tmp_path: Path
) -> None:
    origem = _criar_pdf(tmp_path / "doc.pdf", paginas=1)
    _imprimir_em_pdf(origem, tmp_path / "impresso.pdf")
    # A 300 dpi uma página A4 ocupa poucas centenas de KB; a 1200 dpi passava de 5 MB.
    assert (tmp_path / "impresso.pdf").stat().st_size < 2_000_000


@pytest.fixture
def leitor_externo(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    abertos: list[str] = []

    def abrir(caminho: str) -> bool:
        abertos.append(caminho)
        return True

    monkeypatch.setattr(visualizador_pdf.ExportUtils, "abrir_arquivo", abrir)
    return abertos


def _visualizadores_abertos() -> list[VisualizadorPdf]:
    return [
        w
        for w in QApplication.topLevelWidgets()
        if isinstance(w, VisualizadorPdf) and w.isVisible()
    ]


def test_abrir_pdf_usa_o_visualizador(
    app: QApplication, tmp_path: Path, leitor_externo: list[str]
) -> None:
    caminho = _criar_pdf(tmp_path / "doc.pdf")
    assert abrir_pdf(None, str(caminho), "Relatório de vendas")
    abertos = _visualizadores_abertos()
    try:
        assert leitor_externo == []
        assert [v.windowTitle() for v in abertos] == ["Relatório de vendas"]
    finally:
        for janela in abertos:
            janela.close()


def test_abrir_pdf_sem_qtpdf_usa_o_leitor_externo(
    app: QApplication,
    tmp_path: Path,
    leitor_externo: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(visualizador_pdf, "QTPDF_DISPONIVEL", False)
    caminho = str(_criar_pdf(tmp_path / "doc.pdf"))
    assert abrir_pdf(None, caminho)
    assert leitor_externo == [caminho]


def test_abrir_pdf_invalido_usa_o_leitor_externo(
    app: QApplication, tmp_path: Path, leitor_externo: list[str]
) -> None:
    caminho = tmp_path / "corrompido.pdf"
    caminho.write_text("não é um PDF", encoding="utf-8")
    assert abrir_pdf(None, str(caminho))
    assert leitor_externo == [str(caminho)]
    assert _visualizadores_abertos() == []


@pytest.fixture
def avisos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    mensagens: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda _p, _t, texto, *a, **k: mensagens.append(texto)
    )
    return mensagens


def test_mostrar_pdf_sem_arquivo_explica_a_falha(
    app: QApplication, avisos: list[str], leitor_externo: list[str]
) -> None:
    mostrar_pdf(None, None, "Comprovante de venda")
    assert len(avisos) == 1
    assert "None" not in avisos[0]
    assert "Não foi possível gerar" in avisos[0]
    assert leitor_externo == []


def test_mostrar_pdf_informa_o_caminho_quando_nada_abre(
    app: QApplication,
    tmp_path: Path,
    avisos: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(visualizador_pdf, "QTPDF_DISPONIVEL", False)
    monkeypatch.setattr(
        visualizador_pdf.ExportUtils, "abrir_arquivo", lambda _caminho: False
    )
    caminho = str(_criar_pdf(tmp_path / "doc.pdf"))
    mostrar_pdf(None, caminho, "Relatório de pedidos")
    assert len(avisos) == 1
    assert caminho in avisos[0]


@pytest.mark.parametrize(
    "nome",
    ["chevron-left", "chevron-right", "zoom-in", "zoom-out", "save", "external-link"],
)
def test_icones_do_visualizador(app: QApplication, nome: str) -> None:
    assert not icone(nome, "#000000").isNull()


def _cor_do_icone(botao: QPushButton) -> str:
    imagem = botao.icon().pixmap(48, 48).toImage()
    for x in range(imagem.width()):
        for y in range(imagem.height()):
            cor = imagem.pixelColor(x, y)
            if cor.alpha() == 255:
                return cor.name()
    return ""


def test_icones_acompanham_a_troca_de_tema(
    app: QApplication, visualizador: VisualizadorPdf
) -> None:
    assert _cor_do_icone(visualizador.btn_mais) == cores_ativas().text_primary.lower()
    try:
        aplicar_tema(app, "dark")
        escuro = cores_ativas()
        assert _cor_do_icone(visualizador.btn_mais) == escuro.text_primary.lower()
        assert (
            _cor_do_icone(visualizador.btn_imprimir)
            == escuro.button_semantic_text.lower()
        )
    finally:
        aplicar_tema(app, "light")


def test_abre_maximizado_e_bloqueia_o_sistema(
    app: QApplication, tmp_path: Path, leitor_externo: list[str]
) -> None:
    principal = QMainWindow()
    principal.show()
    caminho = _criar_pdf(tmp_path / "doc.pdf")
    assert abrir_pdf(principal, str(caminho), "Relatório de vendas")
    abertos = _visualizadores_abertos()
    try:
        assert len(abertos) == 1
        visualizador = abertos[0]
        assert visualizador.windowModality() == Qt.WindowModality.ApplicationModal
        assert visualizador.windowState() & Qt.WindowState.WindowMaximized
        assert visualizador.windowFlags() & Qt.WindowType.WindowMinimizeButtonHint
        assert QApplication.activeModalWidget() is visualizador
    finally:
        for janela in abertos:
            janela.close()
        principal.close()


def test_minimizar_leva_o_sistema_e_restaurar_traz_o_relatorio(
    app: QApplication, tmp_path: Path
) -> None:
    principal = QMainWindow()
    principal.show()
    visualizador = VisualizadorPdf(
        str(_criar_pdf(tmp_path / "doc.pdf")), "R", principal
    )
    visualizador.showMaximized()
    try:
        visualizador.showMinimized()
        assert _esperar(principal.isMinimized)
        assert not visualizador.isMinimized()
        principal.showNormal()
        assert _esperar(
            lambda: (
                bool(visualizador.windowState() & Qt.WindowState.WindowMaximized)
                and visualizador.isVisible()
            )
        )
    finally:
        visualizador.close()
        principal.close()
