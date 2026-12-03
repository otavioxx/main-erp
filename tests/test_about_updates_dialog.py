import os
import subprocess
import sys
from pathlib import Path

import pytest

from mainerp.ui.dialogs import sobre_atualizacoes_dialog as novidades_ui
from mainerp.ui.dialogs.sobre_atualizacoes_dialog import (
    format_release_date,
    parse_changelog,
    preparar_novidades,
    registrar_novidades_lidas,
)


def test_parse_changelog_returns_versions_dates_and_details():
    changelog = """# Histórico de versões

## 0.09 - 2026-11-07

- Atualização online pelo GitHub.

## 0.08 - 2026-11-06

- Correções de vendas.

## 0.07

- Primeira versão distribuída.
"""

    assert parse_changelog(changelog) == [
        ("0.09", "2026-11-07", "- Atualização online pelo GitHub."),
        ("0.08", "2026-11-06", "- Correções de vendas."),
        ("0.07", None, "- Primeira versão distribuída."),
    ]


def test_format_release_date_handles_missing_and_invalid_values():
    assert format_release_date("2026-11-07") == "07/11/2026"
    assert format_release_date(None) == "Não informada"
    assert format_release_date("2026-13-40") == "2026-13-40"


@pytest.fixture
def releases(tmp_path):
    base = tmp_path / "releases"
    atual = base / "0.12.0"
    atual.mkdir(parents=True)
    (atual / "main.py").touch()
    (atual / "CHANGELOG.md").write_text(
        "# Histórico\n\n## 0.12.0 - 2026-11-08\n\n- Nova tela\n\n"
        "## 0.11.0\n\n- Nova função\n\n## 0.10.5\n\n- Antiga\n",
        encoding="utf-8",
    )
    return base, atual, tmp_path / "dados"


def _criar_release(base, versao, confirmada=True):
    pasta = base / versao
    pasta.mkdir()
    (pasta / "main.py").touch()
    if confirmada:
        (pasta / ".ok").touch()
    return pasta


def test_novidades_apenas_apos_atualizacao_e_uma_vez(releases):
    base, atual, dados = releases
    ok = str(atual / ".ok")
    assert preparar_novidades("0.12.0", atual, dados, ok) is None
    _criar_release(base, "0.10.5")
    _criar_release(base, "0.11.0", confirmada=False)
    resultado = preparar_novidades("0.12.0", atual, dados, ok)
    assert resultado is not None
    marcador, notas = resultado
    assert "Nova tela" in notas and "Nova função" in notas
    assert "Antiga" not in notas
    assert "08/11/2026" in notas
    (atual / ".ok").touch()
    assert preparar_novidades("0.12.0", atual, dados, ok) is not None
    registrar_novidades_lidas(marcador)
    assert preparar_novidades("0.12.0", atual, dados, ok) is None
    assert preparar_novidades("0.12.0", atual, dados, None) is None
    assert preparar_novidades("0.12.0", atual, dados, str(base / ".ok")) is None


def test_rollback_e_versao_nao_confirmada_nao_simulam_atualizacao(releases):
    base, atual, dados = releases
    _criar_release(base, "0.13.0")
    _criar_release(base, "0.11.0", confirmada=False)
    assert preparar_novidades("0.12.0", atual, dados, str(atual / ".ok")) is None
    _criar_release(base, "0.10.5")
    assert preparar_novidades("0.12.0", atual, dados, str(atual / ".ok")) is None


def test_novidades_ausentes_nao_sao_marcadas_como_lidas(releases):
    base, atual, dados = releases
    _criar_release(base, "0.10.5")
    (atual / "CHANGELOG.md").write_text("## 0.11.0\n\n- Antiga", encoding="utf-8")
    with pytest.raises(ValueError, match="Não há novidades"):
        preparar_novidades("0.12.0", atual, dados, str(atual / ".ok"))
    assert not (dados / "novidades" / "0.12.0.lido").exists()


def test_falha_ao_registrar_nao_cria_marcador(releases, monkeypatch):
    _, _, dados = releases
    marcador = dados / "novidades" / "0.12.0.lido"

    def falhar(*args):
        raise OSError("falha simulada")

    monkeypatch.setattr(
        "mainerp.ui.dialogs.sobre_atualizacoes_dialog.os.replace", falhar
    )
    with pytest.raises(OSError, match="falha simulada"):
        registrar_novidades_lidas(marcador)
    assert not marcador.exists()
    assert list(marcador.parent.iterdir()) == []


def test_falha_persistencia_avisa_e_permite_repeticao(releases, monkeypatch):
    base, atual, dados = releases
    _criar_release(base, "0.10.5")
    monkeypatch.setattr(novidades_ui, "CODE_DIR", atual)
    monkeypatch.setattr(novidades_ui, "DATA_DIR", dados)
    monkeypatch.setenv("MAINERP_OK_FILE", str(atual / ".ok"))
    mensagens = []
    exibidas = []

    class Dialogo:
        def __init__(self, versao, notas, parent):
            exibidas.append(notas)

        def exec(self):
            return 0

    def falhar(_marcador):
        raise OSError("disco inacessível")

    monkeypatch.setattr(novidades_ui, "NovidadesDialog", Dialogo)
    monkeypatch.setattr(novidades_ui, "registrar_novidades_lidas", falhar)
    monkeypatch.setattr(
        novidades_ui.QMessageBox, "warning", lambda *args: mensagens.append(args)
    )
    novidades_ui.mostrar_novidades_apos_atualizacao(None, "0.12.0")
    assert "Nova tela" in exibidas[0]
    assert "poderão aparecer novamente" in mensagens[0][2]
    assert preparar_novidades("0.12.0", atual, dados, str(atual / ".ok")) is not None


def test_historico_indisponivel_avisa_sem_marcar_leitura(releases, monkeypatch):
    base, atual, dados = releases
    _criar_release(base, "0.10.5")
    (atual / "CHANGELOG.md").unlink()
    monkeypatch.setattr(novidades_ui, "CODE_DIR", atual)
    monkeypatch.setattr(novidades_ui, "DATA_DIR", dados)
    monkeypatch.setenv("MAINERP_OK_FILE", str(atual / ".ok"))
    mensagens = []
    monkeypatch.setattr(
        novidades_ui.QMessageBox, "warning", lambda *args: mensagens.append(args)
    )
    novidades_ui.mostrar_novidades_apos_atualizacao(None, "0.12.0")
    assert "Não foi possível carregar as novidades" in mensagens[0][2]
    assert not (dados / "novidades" / "0.12.0.lido").exists()


def test_inicializacao_mostra_novidades_uma_vez(releases):
    base, atual, dados = releases
    _criar_release(base, "0.10.5")
    root = Path(__file__).resolve().parents[1]
    env = {
        **os.environ,
        "MAINERP_DATA": str(dados),
        "MAINERP_OK_FILE": str(atual / ".ok"),
        "QT_QPA_PLATFORM": "offscreen",
        "TESTE_RELEASE": str(atual),
    }
    env.pop("MAINERP_LAUNCHER", None)
    env["MAINERP_SCHEMA_PROTOCOL"] = "1"
    script = """
import os
from pathlib import Path
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox
import mainerp.app as app
from mainerp.ui.dialogs import sobre_atualizacoes_dialog as novidades
novidades.CODE_DIR = Path(os.environ["TESTE_RELEASE"])
app.verificar_instancia_unica = lambda nome: True
app.obter_config().APP_VERSION = "0.12.0"
QMessageBox.critical = lambda *args: print("ERRO:", args[2], flush=True)
QMessageBox.warning = lambda *args: print("AVISO:", args[2], flush=True)
original_dialog = novidades.NovidadesDialog
class Dialogo(original_dialog):
    def exec(self):
        print("NOVIDADES:", self.novidades.toPlainText(), flush=True)
        QTimer.singleShot(0, self.close)
        return super().exec()
novidades.NovidadesDialog = Dialogo
original_exec = QApplication.exec
def executar():
    QTimer.singleShot(1500, lambda: QApplication.exit(0))
    return original_exec()
QApplication.exec = staticmethod(executar)
app.main()
"""
    resultados = []
    for _ in range(2):
        resultado = subprocess.run(
            [sys.executable, "-c", script],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=45,
            check=False,
        )
        assert resultado.returncode == 0, resultado.stdout + resultado.stderr
        resultados.append(resultado.stdout)
    assert "NOVIDADES:" in resultados[0] and "Nova tela" in resultados[0]
    assert "NOVIDADES:" not in resultados[1]
    assert (dados / "novidades" / "0.12.0.lido").is_file()


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_dialogo_novidades_exibe_notas_e_fecha_em_ambos_temas(tmp_path, tema):
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "MAINERP_DATA": str(tmp_path), "QT_QPA_PLATFORM": "offscreen"}
    script = """
import sys
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
from mainerp.ui.dialogs.sobre_atualizacoes_dialog import NovidadesDialog
from mainerp.ui.styles import aplicar_tema
app = QApplication([])
aplicar_tema(app, sys.argv[1])
notas = "## 0.12.0\\n\\n### Adicionado\\n\\n- Nova tela\\n\\n### Corrigido\\n\\n- A\\n- B"
dialog = NovidadesDialog("0.12.0", notas)
QTimer.singleShot(0, dialog.close)
dialog.exec()
assert "Nova tela" in dialog.novidades.toPlainText()
assert dialog.titulo.text() == "Tudo pronto! O PLUMA está atualizado."
assert dialog.selo_versao.text() == "Versão 0.12.0"
assert [e.text() for e in dialog.etiquetas] == ["1 novidade", "2 correções"]
assert not dialog.isVisible()
"""
    resultado = subprocess.run(
        [sys.executable, "-c", script, tema],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_resumo_das_novidades_soma_versoes_e_usa_singular() -> None:
    notas = """## [0.13.0] - 20/11/2026

### Adicionado

- Uma tela
  - detalhe que não conta

### Removido

- Algo antigo

## [0.14.0] - 30/11/2026

### Alterado

- Melhoria 1
- Melhoria 2

### Corrigido

- Correção
"""
    assert novidades_ui.resumir_novidades(notas) == [
        "1 novidade",
        "2 melhorias",
        "1 correção",
    ]
    assert novidades_ui.resumir_novidades("## 0.1.0\n\n- Sem categoria") == []


HISTORICO = """# Histórico

## [Unreleased]

- Em desenvolvimento

## [0.7.0] - 2026-07-01

- Sete

## [0.6.0] - 2026-06-01

- Seis

## [0.5.0] - 2026-05-01

- Cinco

## [0.4.0] - 2026-04-01

- Quatro

## [0.3.0] - 2026-03-01

- Três

## [0.2.0] - 2026-02-01

## [0.1.0] - 2026-01-01

- Um
"""


def test_notas_da_versao_traz_so_a_versao_pedida() -> None:
    releases = parse_changelog(HISTORICO)

    notas = novidades_ui.notas_da_versao(releases, "0.6.0")

    assert notas is not None
    assert "Seis" in notas and "Sete" not in notas
    assert novidades_ui.notas_da_versao(releases, "9.9.9") is None


def test_historico_mostra_as_cinco_ultimas_versoes_publicadas() -> None:
    historico = novidades_ui.historico_recente(parse_changelog(HISTORICO))

    assert "Em desenvolvimento" not in historico  # [Unreleased] fica de fora
    titulos = [
        linha for linha in historico.splitlines() if linha.startswith("### Versão")
    ]
    assert titulos == [
        "### Versão 0.7.0 · 01/07/2026",
        "### Versão 0.6.0 · 01/06/2026",
        "### Versão 0.5.0 · 01/05/2026",
        "### Versão 0.4.0 · 01/04/2026",
        "### Versão 0.3.0 · 01/03/2026",
    ]


def test_texto_para_suporte_nao_inclui_a_pasta_de_dados(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Sem acesso ao banco nem aos backups reais neste processo.
    monkeypatch.setattr(novidades_ui, "_esquema_banco", lambda: "Esquema 5")
    monkeypatch.setattr(novidades_ui, "_ultimo_backup", lambda: "Nenhum registro")
    informacoes = novidades_ui.coletar_informacoes("0.14.0", "30/11/2026")
    texto = novidades_ui.texto_para_suporte(informacoes)

    rotulos = [rotulo for rotulo, _ in informacoes]
    assert rotulos == [
        "Versão",
        "Banco de dados",
        "Último backup",
        "Sistema operacional",
        "Componentes",
    ]
    assert "Versão: 0.14.0 (30/11/2026)" in texto
    assert str(novidades_ui.DATA_DIR) not in texto
    assert "Pasta de dados" not in texto


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_tela_sobre_abas_copia_e_historico(tmp_path, tema):
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "MAINERP_DATA": str(tmp_path), "QT_QPA_PLATFORM": "offscreen"}
    script = """
import sys
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton
from mainerp.core.config import obter_config
from mainerp.core.paths import preparar_ambiente
from mainerp.data.database import obter_database
from mainerp.ui.dialogs.sobre_atualizacoes_dialog import SobreAtualizacoesDialog
from mainerp.ui.styles import aplicar_tema
app = QApplication([])
preparar_ambiente()
obter_database()
aplicar_tema(app, sys.argv[1])
dialog = SobreAtualizacoesDialog()
dialog.show()
app.processEvents()
abas = [dialog.abas.tabText(i) for i in range(dialog.abas.count())]
assert abas == ["Visão geral", "Novidades", "Informações técnicas"], abas
versao = obter_config().APP_VERSION
assert dialog.selo_versao.text() == f"Versão {versao}"
textos = " ".join(rotulo.text() for rotulo in dialog.findChildren(QLabel))
assert "Otávio" not in textos and "PLUMA · Todos os direitos reservados" in textos
assert dict(dialog.informacoes)["Banco de dados"].startswith("Esquema ")

assert f"versão {versao}" in dialog.novidades.toPlainText()
dialog.btn_historico.click()
assert dialog.novidades.toPlainText().count("Versão ") >= 2
assert dialog.btn_historico.text() == "Ver só esta versão"
dialog.btn_historico.click()
assert dialog.btn_historico.text() == "Ver histórico de versões"

copiar = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Copiar informações")
copiar.click()
copiado = QApplication.clipboard().text()
assert copiado.startswith("PLUMA - informações para o suporte"), copiado
assert str(obter_config().obter_caminho_banco()) not in copiado
assert "Copiado. Cole no e-mail de suporte." in " ".join(r.text() for r in dialog.findChildren(QLabel))
"""
    resultado = subprocess.run(
        [sys.executable, "-c", script, tema],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr
