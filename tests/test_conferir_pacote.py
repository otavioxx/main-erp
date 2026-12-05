import io
import json
import zipfile
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from instalador import criar_release
from publicacao import conferir_pacote

VERSAO = criar_release.ler_versao()
ZIP = f"MainERP-{VERSAO}.zip"
PYZ = f"MainERP-Instalador-{VERSAO}.pyz"


def _reescrever(
    dados: bytes, alterar: Callable[[dict[str, bytes]], None], *, contar: bool = True
) -> bytes:
    """Copia o pacote aplicando ``alterar`` aos arquivos; atualiza o ``release.json``."""
    with zipfile.ZipFile(io.BytesIO(dados)) as origem:
        arquivos = {nome: origem.read(nome) for nome in origem.namelist()}
    alterar(arquivos)
    if contar and "release.json" in arquivos:
        info = json.loads(arquivos["release.json"])
        info["files"] = len(arquivos) - 1
        arquivos["release.json"] = json.dumps(info).encode()
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as destino:
        for nome, conteudo in arquivos.items():
            destino.writestr(nome, conteudo)
    return saida.getvalue()


def _remover_prefixo(prefixo: str) -> Callable[[dict[str, bytes]], None]:
    def alterar(arquivos: dict[str, bytes]) -> None:
        for nome in [n for n in arquivos if n.startswith(prefixo)]:
            del arquivos[nome]

    return alterar


def test_pacotes_do_repositorio_sao_aprovados(
    pacotes_release: Mapping[str, bytes],
) -> None:
    arquivos = conferir_pacote.conferir_zip(pacotes_release[ZIP], VERSAO)
    conferir_pacote.conferir_pyz(pacotes_release[PYZ], VERSAO, pacotes_release[ZIP])
    conferir_pacote.conferir_manifesto(
        VERSAO, pacotes_release["version.json"], pacotes_release[ZIP]
    )
    conferir_pacote.conferir_com_projeto(
        pacotes_release[PYZ], VERSAO, criar_release.PROJETO
    )

    assert "mainerp/app.py" in arquivos
    assert "release.json" not in arquivos


@pytest.mark.parametrize(
    ("alterar", "mensagem"),
    [
        (_remover_prefixo("mainerp/ui/mixins/"), "importa mainerp.ui.mixins"),
        (_remover_prefixo("mainerp/ui/icons/printer.svg"), "printer.svg"),
        (_remover_prefixo("mainerp/reports/fontes/"), "SourceSans3"),
        (_remover_prefixo("requirements.txt"), "obrigatórios ausentes"),
        (
            lambda a: a.__setitem__("mainerp/erp.db", b"SQLite"),
            "não deve ser distribuído: mainerp/erp.db",
        ),
        (
            lambda a: a.__setitem__("tests/test_x.py", b""),
            "não deve ser distribuído: tests/test_x.py",
        ),
        (
            lambda a: a.__setitem__("mainerp/__pycache__/app.cpython-312.pyc", b""),
            "não deve ser distribuído",
        ),
        (
            lambda a: a.__setitem__("signing/ed25519-private.pem", b""),
            "não deve ser distribuído",
        ),
        (lambda a: a.__setitem__("../fora.py", b""), "caminho inválido"),
        (
            lambda a: a.__setitem__("mainerp/quebrado.py", b"def x(:\n"),
            "erro de sintaxe em mainerp/quebrado.py",
        ),
        (
            lambda a: a.__setitem__("CHANGELOG.md", b"# Historico\n"),
            "CHANGELOG.md sem a seção",
        ),
        (
            lambda a: a.__setitem__(
                "mainerp/core/config.py",
                a["mainerp/core/config.py"].replace(
                    f'"{VERSAO}"'.encode(), b'"99.0.0"'
                ),
            ),
            "APP_VERSION do pacote",
        ),
    ],
)
def test_zip_com_problema_e_recusado(
    pacotes_release: Mapping[str, bytes],
    alterar: Callable[[dict[str, bytes]], None],
    mensagem: str,
) -> None:
    zip_alterado = _reescrever(pacotes_release[ZIP], alterar)

    with pytest.raises(ValueError, match=mensagem):
        conferir_pacote.conferir_zip(zip_alterado, VERSAO)


def test_release_json_com_contagem_errada_e_recusado(
    pacotes_release: Mapping[str, bytes],
) -> None:
    zip_alterado = _reescrever(
        pacotes_release[ZIP], _remover_prefixo("mainerp/ui/icons/LICENSE"), contar=False
    )

    with pytest.raises(ValueError, match="número de arquivos"):
        conferir_pacote.conferir_zip(zip_alterado, VERSAO)


def test_arquivo_que_nao_e_zip_e_recusado() -> None:
    with pytest.raises(ValueError, match="não é um arquivo ZIP válido"):
        conferir_pacote.conferir_zip(b"nao e zip", VERSAO)


@pytest.mark.parametrize(
    ("alterar", "mensagem"),
    [
        (_remover_prefixo("instalador/launcher.pyw"), "instalação ausentes"),
        (_remover_prefixo("__main__.py"), "instalação ausentes"),
        (_remover_prefixo("mainerp/ui/views/"), "código diferente do ZIP"),
        (
            lambda a: a.__setitem__("mainerp/app.py", a["mainerp/app.py"] + b"\n# x\n"),
            "conteúdo diferente do ZIP em \\['mainerp/app.py'\\]",
        ),
        (
            lambda a: a.__setitem__("instalador/instalar.py", b"def x(:\n"),
            "erro de sintaxe em instalador/instalar.py",
        ),
    ],
)
def test_instalador_com_problema_e_recusado(
    pacotes_release: Mapping[str, bytes],
    alterar: Callable[[dict[str, bytes]], None],
    mensagem: str,
) -> None:
    pyz_alterado = _reescrever(pacotes_release[PYZ], alterar, contar=False)

    with pytest.raises(ValueError, match=mensagem):
        conferir_pacote.conferir_pyz(pyz_alterado, VERSAO, pacotes_release[ZIP])


def test_launcher_do_instalador_diferente_do_projeto_e_recusado(
    pacotes_release: Mapping[str, bytes],
) -> None:
    def alterar(arquivos: dict[str, bytes]) -> None:
        arquivos["instalador/launcher.pyw"] += b"\n# outro launcher\n"

    pyz_alterado = _reescrever(pacotes_release[PYZ], alterar, contar=False)

    with pytest.raises(ValueError, match="instalador/launcher.pyw difere"):
        conferir_pacote.conferir_com_projeto(
            pyz_alterado, VERSAO, criar_release.PROJETO
        )


@pytest.mark.parametrize(
    ("manifesto", "mensagem"),
    [
        (b"{", "version.json inválido"),
        (b'{"version": "0.0.1"}', "version.json indica"),
        (
            json.dumps({"version": VERSAO, "url": "outro.zip"}).encode(),
            "aponta para 'outro.zip'",
        ),
        (
            json.dumps({"version": VERSAO, "url": ZIP, "sha256": "0" * 64}).encode(),
            "SHA-256 do version.json",
        ),
    ],
)
def test_manifesto_divergente_e_recusado(
    pacotes_release: Mapping[str, bytes], manifesto: bytes, mensagem: str
) -> None:
    with pytest.raises(ValueError, match=mensagem):
        conferir_pacote.conferir_manifesto(VERSAO, manifesto, pacotes_release[ZIP])


@pytest.mark.parametrize(
    ("arquivo", "codigo", "esperado"),
    [
        (
            "mainerp/reports/__init__.py",
            "from .print_x import A",
            {"mainerp.reports.print_x"},
        ),
        (
            "mainerp/data/models/pedido.py",
            "from .base import B",
            {"mainerp.data.models.base"},
        ),
        ("mainerp/ui/views/tela.py", "from ..dialogs import d", {"mainerp.ui.dialogs"}),
        ("mainerp/ui/views/tela.py", "from . import x", {"mainerp.ui.views"}),
        (
            "mainerp/app.py",
            "import mainerp.core.config\nimport os",
            {"mainerp.core.config"},
        ),
        ("mainerp/app.py", "def f():\n    from mainerp.ui import x", {"mainerp.ui"}),
    ],
)
def test_importacoes_internas_resolvem_relativas(
    arquivo: str, codigo: str, esperado: set[str]
) -> None:
    assert conferir_pacote._importacoes_internas(arquivo, codigo) == esperado


def test_main_confere_a_pasta_de_pacotes(
    pacotes_release: Mapping[str, bytes],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for nome, dados in pacotes_release.items():
        (tmp_path / nome).write_bytes(dados)
    monkeypatch.setattr("sys.argv", ["conferir_pacote", "--pasta", str(tmp_path)])

    conferir_pacote.main()

    assert f"Pacote {VERSAO} conferido" in capsys.readouterr().out


def test_main_sem_pacotes_falha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.argv", ["conferir_pacote", "--pasta", str(tmp_path)])

    with pytest.raises(SystemExit, match="Pacote incompleto"):
        conferir_pacote.main()
