import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor, QIcon, QPalette
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton

from mainerp.core.config import Config
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.theme_tokens import CLARO, ESCURO

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("tema,cores", [("light", CLARO), ("dark", ESCURO)])
def test_estado_visual_atualiza_cores_do_widget_em_tempo_real(tema, cores):
    from mainerp.ui.styles import definir_estado_visual

    app = QApplication.instance() or QApplication([])
    aplicar_tema(app, tema)
    label = QLabel("Estado")
    label.show()
    app.processEvents()
    for estado, cor in (
        ("acento", cores.accent_text),
        ("sucesso", cores.success_text),
        ("erro", cores.danger_text),
        ("acento", cores.accent_text),
    ):
        definir_estado_visual(label, estado)
        app.processEvents()
        assert label.palette().color(QPalette.ColorRole.WindowText) == QColor(cor)
        assert label.font().bold()
    with pytest.raises(ValueError, match="Estado visual desconhecido"):
        definir_estado_visual(label, "invalido")
    label.close()


@pytest.mark.parametrize("tema,cores", [("light", CLARO), ("dark", ESCURO)])
def test_icones_monocromaticos_por_tema_e_estado(tema, cores):
    from mainerp.ui.icones import icone

    app = QApplication.instance() or QApplication([])
    aplicar_tema(app, tema)
    nomes = (
        "shopping-cart",
        "clipboard-check",
        "clipboard-list",
        "wallet",
        "users",
        "package",
        "truck",
        "settings",
        "info",
        "hard-drive-download",
        "folder-open",
        "building-2",
    )
    for nome in nomes:
        simbolo = icone(nome, cores.nav_text, cores.button_semantic_text)
        assert not simbolo.isNull()
        for modo, estado, cor in (
            (QIcon.Mode.Normal, QIcon.State.Off, cores.nav_text),
            (QIcon.Mode.Normal, QIcon.State.On, cores.button_semantic_text),
            (QIcon.Mode.Disabled, QIcon.State.Off, cores.text_disabled),
        ):
            imagem = simbolo.pixmap(QSize(24, 24), modo, estado).toImage()
            pixels = [
                imagem.pixelColor(x, y)
                for y in range(imagem.height())
                for x in range(imagem.width())
                if imagem.pixelColor(x, y).alpha() == 255
            ]
            assert pixels, (nome, modo, estado)
            assert all(pixel == QColor(cor) for pixel in pixels), (nome, modo, estado)


def test_icone_ausente_ou_invalido_nao_e_silenciado(tmp_path, monkeypatch):
    from mainerp.ui import icones

    app = QApplication.instance() or QApplication([])
    aplicar_tema(app, "light")
    monkeypatch.setattr(icones, "PASTA_ICONES", tmp_path)
    with pytest.raises(FileNotFoundError):
        icones.icone("inexistente", "#ffffff")
    with pytest.raises(ValueError, match="Nome de ícone inválido"):
        icones.icone("../fora", "#ffffff")
    (tmp_path / "invalido.svg").write_text("currentColor", encoding="utf-8")
    with pytest.raises(ValueError, match="SVG inválido"):
        icones.icone("invalido", "#ffffff")


def test_preferencia_nova_antiga_invalida_e_persistencia(tmp_path, caplog):
    caminho = tmp_path / "config.json"
    nova = Config(str(caminho))
    assert nova.obter_tema() == "light"
    assert nova.salvar_tema("dark")
    assert Config(str(caminho)).obter_tema() == "dark"
    caminho.write_text(json.dumps({"company": {"name": "Teste"}}), encoding="utf-8")
    antiga = Config(str(caminho))
    assert antiga.obter_tema() == "dark"
    assert antiga.salvar_tema("light")
    assert Config(str(caminho)).obter_tema() == "light"
    assert json.loads(caminho.read_text(encoding="utf-8"))["company"]["name"] == "Teste"
    caminho.write_text('{"appearance": {"theme": "invalido"}}', encoding="utf-8")
    invalida = Config(str(caminho))
    assert invalida.obter_tema() == "dark"
    assert "Tema inválido" in caplog.text
    assert "invalido" in caminho.read_text(encoding="utf-8")


def test_falha_ao_salvar_preserva_configuracao(tmp_path, monkeypatch):
    caminho = tmp_path / "config.json"
    caminho.write_text('{"appearance": {"theme": "dark"}}', encoding="utf-8")
    config = Config(str(caminho))
    original = caminho.read_bytes()

    def falhar(*args):
        raise OSError("falha simulada")

    monkeypatch.setattr("mainerp.core.config.os.replace", falhar)
    assert not config.salvar_tema("light")
    assert config.obter_tema() == "dark"
    assert caminho.read_bytes() == original
    assert list(tmp_path.iterdir()) == [caminho]


def test_configuracao_corrompida_nao_e_sobrescrita(tmp_path):
    caminho = tmp_path / "config.json"
    caminho.write_text("{", encoding="utf-8")
    config = Config(str(caminho))
    assert not config.salvar_tema("light")
    assert caminho.read_text(encoding="utf-8") == "{"


def test_configuracao_nova_grava_so_opcoes_usadas_e_antiga_e_preservada(
    tmp_path: Path,
) -> None:
    caminho = tmp_path / "config.json"
    assert Config(str(caminho)).salvar_tema("dark")
    assert json.loads(caminho.read_text(encoding="utf-8")) == {
        "database": {"name": "erp.db"},
        "appearance": {"theme": "dark"},
        "reports": {"default_report_path": "relatorios"},
    }

    antiga = {
        "database": {"name": "erp.db"},
        "appearance": {"theme": "light", "font_size": 9},
        "sales": {"max_installments": 12},
    }
    caminho.write_text(json.dumps(antiga), encoding="utf-8")
    assert Config(str(caminho)).salvar_tema("dark")
    antiga["appearance"]["theme"] = "dark"
    assert json.loads(caminho.read_text(encoding="utf-8")) == antiga


@pytest.mark.parametrize("tema,cores", [("light", CLARO), ("dark", ESCURO)])
def test_tema_aplica_paleta_raio_e_estado_desabilitado(tema, cores):
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    aplicar_tema(app, tema)
    assert (
        app.palette().color(QPalette.ColorRole.Window).name().upper()
        == cores.background_window
    )
    # Única exceção ao raio zero: a opção única (QRadioButton) é redonda.
    excecao = re.search(
        r"QRadioButton::indicator\s*\{\s*border-radius:\s*8px;\s*\}",
        app.styleSheet(),
    )
    assert excecao is not None
    restante = app.styleSheet().replace(excecao.group(0), "")
    raios = re.findall(
        r"border(?:-(?:top|bottom)-(?:left|right))?-radius\s*:\s*([^;}]+)",
        restante,
    )
    assert raios
    assert all(re.fullmatch(r"0(?:px)?", valor.strip()) for valor in raios), raios
    button = QPushButton("Editar")
    button.setProperty("class", "secondary")
    button.resize(120, 40)
    button.show()
    app.processEvents()
    habilitado = button.grab().toImage()
    button.setEnabled(False)
    app.processEvents()
    desabilitado = button.grab().toImage()
    assert habilitado != desabilitado
    button.close()


def test_toda_classe_visual_usada_tem_estilo():
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    aplicar_tema(app, "light")
    usadas = {
        classe
        for arquivo in (ROOT / "mainerp" / "ui").rglob("*.py")
        for classe in re.findall(
            r'setProperty\(\s*"class",\s*"([^"]+)"\s*\)',
            arquivo.read_text(encoding="utf-8"),
        )
    }
    assert usadas
    sem_estilo = sorted(c for c in usadas if f'[class="{c}"]' not in app.styleSheet())
    assert not sem_estilo, sem_estilo


@pytest.mark.parametrize("tema,cores", [("light", CLARO), ("dark", ESCURO)])
def test_campo_invalido_destaca_explica_e_restaura(tema, cores):
    from PyQt6.QtWidgets import QLineEdit

    from mainerp.ui.formulario import DICA_DATA_INVALIDA, marcar_campo_invalido

    app = QApplication.instance() or QApplication([])
    aplicar_tema(app, tema)
    campo = QLineEdit()
    campo.setToolTip("Data inicial")
    campo.resize(160, 30)
    campo.show()
    app.processEvents()
    normal = campo.grab().toImage()

    marcar_campo_invalido(campo, DICA_DATA_INVALIDA)
    app.processEvents()
    assert campo.property("class") == "error"
    assert campo.toolTip() == DICA_DATA_INVALIDA
    imagem = campo.grab().toImage()
    centro = imagem.pixelColor(imagem.width() // 2, imagem.height() // 2)
    assert centro.name().upper() == cores.danger_bg

    marcar_campo_invalido(campo, None)
    app.processEvents()
    assert campo.property("class") == ""
    assert campo.toolTip() == "Data inicial"
    assert campo.grab().toImage() == normal
    campo.close()


def test_titulo_de_listagem_e_total_destacados():
    from mainerp.ui.styles import ConfiguracaoFonte

    app = QApplication.instance() or QApplication([])
    aplicar_tema(app, "light")
    medio = ConfiguracaoFonte().tamanho_medio
    comum, titulo, total = QLabel("Texto"), QLabel("Clientes"), QLabel("R$ 0,00")
    titulo.setProperty("class", "subtitle")
    total.setProperty("class", "valor-total")
    for label in (comum, titulo, total):
        label.show()
    app.processEvents()
    assert titulo.font().pixelSize() == medio > comum.font().pixelSize()
    assert total.font().pixelSize() == medio
    assert total.font().bold() and not comum.font().bold()
    for label in (titulo, total):
        assert label.palette().color(QPalette.ColorRole.WindowText) == QColor(
            CLARO.text_primary
        )
        label.close()
    comum.close()


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("escala", ["1", "1.25", "1.5"])
def test_controles_retos_e_interacoes_com_fusion(tmp_path, tema, escala):
    env = {
        **os.environ,
        "MAINERP_DATA": str(tmp_path),
        "QT_QPA_PLATFORM": "offscreen",
        "QT_SCALE_FACTOR": escala,
        "PYTHONPATH": str(ROOT),
    }
    script = r"""
import sys
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QLineEdit, QMenu, QPushButton,
    QScrollBar, QStyle, QStyleOptionSlider, QTabWidget, QTableWidget,
    QVBoxLayout, QWidget,
)
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.theme_tokens import CLARO, ESCURO

class App(QApplication):
    estilo_selecionado = None
    def setStyle(self, estilo):
        resultado = super().setStyle(estilo)
        self.estilo_selecionado = resultado.objectName() if resultado else None
        return resultado

app = App([])
aplicar_tema(app, sys.argv[1])
assert app.estilo_selecionado.lower() == "fusion"
cores = CLARO if sys.argv[1] == "light" else ESCURO
janela = QDialog()
layout = QVBoxLayout(janela)
botao = QPushButton("Salvar")
campo = QLineEdit()
combo = QComboBox()
combo.addItems(["Primeiro", "Segundo"])
abas = QTabWidget()
abas.addTab(QWidget(), "Uma")
abas.addTab(QWidget(), "Duas")
tabela = QTableWidget(20, 2)
barra = QScrollBar(Qt.Orientation.Horizontal)
barra.setRange(0, 100)
for widget in (botao, campo, combo, abas, tabela, barra):
    layout.addWidget(widget)
janela.resize(500, 600)
janela.show()
app.processEvents()
# O botão abre com o foco e mostraria o anel; a borda normal é medida sem foco.
assert botao.hasFocus()
assert botao.grab().toImage().pixelColor(0, 0) == QColor(cores.focus)
botao.clearFocus()
app.processEvents()

for widget, cor in ((botao, cores.info_border), (campo, cores.border_input),
                    (combo, cores.border_input), (tabela, cores.border)):
    imagem = widget.grab().toImage()
    assert imagem.pixelColor(0, 0) == QColor(cor), (type(widget).__name__, imagem.pixelColor(0, 0).name())
    direito = round((widget.width() - 1) * imagem.devicePixelRatio())
    assert imagem.pixelColor(direito, 0) == QColor(cor), type(widget).__name__

campo.setFocus()
QTest.keyClicks(campo, "teste")
assert campo.text() == "teste"
combo.setFocus()
QTest.keyClick(combo, Qt.Key.Key_Down)
assert combo.currentText() == "Segundo"
combo.showPopup()
app.processEvents()
assert combo.view().isVisible()
combo.hidePopup()
abas.setCurrentIndex(1)
assert abas.currentIndex() == 1
QTest.mouseClick(barra, Qt.MouseButton.LeftButton, pos=QPoint(barra.width() - 10, 4))
assert barra.value() > 0
opcao = QStyleOptionSlider()
barra.initStyleOption(opcao)
ret = barra.style().subControlRect(
    QStyle.ComplexControl.CC_ScrollBar, opcao,
    QStyle.SubControl.SC_ScrollBarSlider, barra,
)
imagem = barra.grab().toImage()
dpr = imagem.devicePixelRatio()
for x, y in ((ret.left(), ret.top()), (ret.right(), ret.top())):
    assert imagem.pixelColor(round(x*dpr), round(y*dpr)) == QColor(cores.border)
menu = QMenu(janela)
acionadas = []
acao = menu.addAction("Editar")
acao.triggered.connect(lambda: acionadas.append(True))
menu.popup(janela.mapToGlobal(janela.rect().center()))
app.processEvents()
assert menu.isVisible()
imagem_menu = menu.grab().toImage()
assert imagem_menu.pixelColor(0, 0) == QColor(cores.border_input)
acao.trigger()
assert acionadas == [True]
menu.close()
janela.close()
assert not janela.isVisible()
"""
    result = subprocess.run(
        [sys.executable, "-c", script, tema],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_telas_e_dialogos_abrem_em_tema_isolado(tmp_path, tema):
    env = {
        **os.environ,
        "MAINERP_DATA": str(tmp_path),
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONPATH": str(ROOT),
    }
    script = r"""
import sys
from PyQt6.QtWidgets import QApplication, QPushButton
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.views.cliente_view import ClienteDialog, ClienteView
from mainerp.ui.views.config_view import ConfigView
from mainerp.ui.views.condicional_view import CondicionalView
from mainerp.ui.views.fornecedor_view import FornecedorView
from mainerp.ui.views.pedido_view import PedidoView
from mainerp.ui.views.produto_view import BuscaEspecificaDialog, ProdutoView
from mainerp.ui.views.recebimento_view import RecebimentoView
from mainerp.ui.views.venda_view import VendaView
from mainerp.ui.views.main_window import MainWindow
from mainerp.data.automatic_backup import BackupAutomatico
from mainerp.ui.dialogs.backup_dialog import BackupDialog
from mainerp.ui.dialogs.cliente_selection_dialog import ClienteSelectionDialog
from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.fornecedor_dialog import FornecedorDialog
from mainerp.ui.dialogs.fornecedor_selection_dialog import FornecedorSelectionDialog
from mainerp.ui.dialogs.observacao_dialog import ObservacaoDialog
from mainerp.ui.dialogs.pagamento_dialog import PagamentoDialog
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
from mainerp.ui.dialogs.produto_selection_dialog import ProdutoSelectionDialog
from mainerp.ui.dialogs.recebimento_dialog import RecebimentoDialog
from mainerp.ui.dialogs.relatorio_condicional_dialog import RelatorioCondicionalDialog
from mainerp.ui.dialogs.relatorio_produto_dialog import RelatorioProdutoDialog
from mainerp.ui.dialogs.relatorio_venda_dialog import RelatorioVendaDialog
from mainerp.ui.dialogs.restore_backup_dialog import RestoreBackupDialog
from mainerp.ui.dialogs.sobre_atualizacoes_dialog import SobreAtualizacoesDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog
app = QApplication([])
aplicar_tema(app, sys.argv[1])
BackupAutomatico.iniciar = lambda self: None
constructors = [
    ClienteView, ConfigView, CondicionalView, FornecedorView, PedidoView,
    ProdutoView, RecebimentoView, VendaView, ClienteDialog, BackupDialog,
    ClienteSelectionDialog, CondicionalDialog,
    FornecedorDialog, FornecedorSelectionDialog, ObservacaoDialog,
    lambda: PagamentoDialog(100, 1), PedidoDialog, ProdutoDialog,
    ProdutoSelectionDialog,
    lambda: RecebimentoDialog((1, 1, 1, 1, 100, '2026-01-01')),
    RelatorioCondicionalDialog, RelatorioProdutoDialog, RelatorioVendaDialog,
    RestoreBackupDialog, SobreAtualizacoesDialog, ProdutoVendaDialog,
    lambda: BuscaEspecificaDialog('Busca', 'Digite'), MainWindow,
]
for create in constructors:
    widget = create()
    widget.show()
    app.processEvents()
    if isinstance(widget, MainWindow):
        assert len(widget.nav_buttons) == 10
        assert all(not botao.icon().isNull() for botao in widget.nav_buttons)
        assert not widget.about_updates_button.icon().isNull()
        widget.nav_buttons[1].click()
        assert widget.stacked_widget.currentIndex() == 1
        botoes = widget.config_view.findChildren(QPushButton)
        for texto in ("Fazer backup agora", "Restaurar…", "Abrir pasta de backups"):
            assert any(botao.text() == texto and not botao.icon().isNull() for botao in botoes)
        assert all(botao.accessibleName() != "Configurações avançadas" for botao in botoes)
    print(type(widget).__name__, flush=True)
    widget.hide()
    widget.deleteLater()
    app.processEvents()
"""
    result = subprocess.run(
        [sys.executable, "-c", script, tema],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ClienteView" in result.stdout
    assert "RestoreBackupDialog" in result.stdout
    assert "ProdutoVendaDialog" in result.stdout
    assert "MainWindow" in result.stdout


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("escala", ["1", "1.25", "1.5"])
def test_navegacao_compacta_e_alturas_com_fontes_e_escalas(tmp_path, tema, escala):
    env = {
        **os.environ,
        "MAINERP_DATA": str(tmp_path),
        "QT_QPA_PLATFORM": "offscreen",
        "QT_SCALE_FACTOR": escala,
        "PYTHONPATH": str(ROOT),
    }
    if sys.platform == "win32":
        # No Windows, o offscreen não encontra as fontes do sistema e mede o texto
        # com caixas; aponta para a pasta de fontes para medir com a Segoe UI.
        env.setdefault(
            "QT_QPA_FONTDIR",
            str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"),
        )
    script = r"""
import sys
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QComboBox, QLineEdit, QPushButton, QTableWidget
from mainerp.data.automatic_backup import BackupAutomatico
from mainerp.ui.styles import ConfiguracaoFonte, aplicar_tema
from mainerp.ui.theme_tokens import DIMENSOES, cores_do_tema
from mainerp.ui.views.main_window import MainWindow

app = QApplication([])
BackupAutomatico.iniciar = lambda self: None
for tamanho in (12, 14):
    aplicar_tema(app, sys.argv[1], ConfiguracaoFonte(tamanho_base=tamanho))
    janela = MainWindow()
    app.processEvents()
    for classe in (QPushButton, QLineEdit, QComboBox):
        controle = classe()
        controle.show()
        app.processEvents()
        assert 28 <= controle.sizeHint().height() <= 34, (classe.__name__, controle.sizeHint().height())
        controle.close()
    assert janela.nav_bar.width() == DIMENSOES.largura_navegacao
    assert len(janela.nav_buttons) == 10
    for indice, botao in enumerate(janela.nav_buttons):
        assert botao.height() <= 38, botao.height()
        assert botao.fontMetrics().horizontalAdvance(botao.text()) + botao.iconSize().width() + 30 <= botao.width(), (botao.text(), botao.width(), botao.fontMetrics().horizontalAdvance(botao.text()), botao.font().pointSize(), botao.font().pixelSize())
        botao.click()
        app.processEvents()
        assert janela.stacked_widget.currentIndex() == indice
        assert sum(b.isChecked() for b in janela.nav_buttons) == 1
        image = botao.grab().toImage()
        dpr = image.devicePixelRatio()
        assert image.pixelColor(round(dpr), round(image.height() / 2)) == QColor(cores_do_tema(sys.argv[1]).nav_indicator)
        anterior = janela.nav_buttons[(indice + 1) % len(janela.nav_buttons)]
        image = anterior.grab().toImage()
        assert image.pixelColor(round(image.devicePixelRatio()), image.height() // 2) != QColor(cores_do_tema(sys.argv[1]).nav_indicator)
    for view, nome in (
        (janela.venda_view, "tabela_vendas"),
        (janela.condicional_view, "tabela_condicionais"),
        (janela.pedido_view, "tabela_pedidos"),
        (janela.recebimento_view, "tabela_duplicatas"),
        (janela.devolucao_view, "tabela"),
        (janela.estoque_view.movimentacoes, "tabela"),
        (janela.estoque_view.inventario, "tabela"),
        (janela.cliente_view, "tabela_clientes"),
        (janela.produto_view, "tabela_produtos"),
        (janela.fornecedor_view, "tabela_fornecedores"),
    ):
        tabela = getattr(view, nome)
        assert isinstance(tabela, QTableWidget)
        header = tabela.verticalHeader()
        assert header.defaultSectionSize() == DIMENSOES.altura_linha, nome
        assert tabela.fontMetrics().height() <= DIMENSOES.altura_linha - 2, (nome, tamanho, tabela.fontMetrics().height())
    janela.hide()
    janela.deleteLater()
    app.processEvents()
"""
    result = subprocess.run(
        [sys.executable, "-c", script, tema],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_coluna_cor_comporta_vinte_caracteres(tmp_path):
    from mainerp.ui.dialogs import devolucao_dialog
    from mainerp.ui.tabela import LARGURA_COLUNA_COR

    assert dict(devolucao_dialog.COLUNAS)["Cor"] == LARGURA_COLUNA_COR
    env = {
        **os.environ,
        "MAINERP_DATA": str(tmp_path),
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONPATH": str(ROOT),
    }
    script = r"""
import os, sys
from PyQt6.QtWidgets import QApplication, QTableWidget
from mainerp.ui.styles import aplicar_tema
from mainerp.ui.tabela import LARGURA_COLUNA_COR
from mainerp.ui.dialogs.condicional_dialog import CondicionalDialog
from mainerp.ui.dialogs.pedido_dialog import PedidoDialog
from mainerp.ui.dialogs.produto_selection_dialog import ProdutoSelectionDialog
from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog
from mainerp.ui.views.produto_view import ProdutoView
app = QApplication([])
aplicar_tema(app, "light")
for criar in (ProdutoView, ProdutoSelectionDialog, ProdutoVendaDialog, CondicionalDialog, PedidoDialog):
    widget = criar()
    # Largura folgada: em listas de produtos estreitas (150%) a Cor encolhe.
    widget.resize(1600, 900)
    widget.show()
    app.processEvents()
    encontradas = 0
    for tabela in widget.findChildren(QTableWidget):
        for coluna in range(tabela.columnCount()):
            cabecalho = tabela.horizontalHeaderItem(coluna)
            if cabecalho is None or cabecalho.text() != "Cor":
                continue
            encontradas += 1
            assert tabela.columnWidth(coluna) == LARGURA_COLUNA_COR, type(widget).__name__
    assert encontradas == 1, type(widget).__name__
    widget.close()
sys.stdout.flush()
os._exit(0)
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
