"""Ícone dos atalhos acompanha o ícone da versão em uso."""

from pathlib import Path

import pytest

from mainerp.core import icone_instalado
from mainerp.core.icone_instalado import pasta_sistema, sincronizar_icone_instalado


def _instalacao(
    tmp_path: Path, icone_release: bytes, icone_sistema: bytes | None
) -> Path:
    """Estrutura sistema/releases/<versão> com o launcher; devolve a release."""
    sistema = tmp_path / "sistema"
    release = sistema / "releases" / "0.17.0"
    release.mkdir(parents=True)
    (sistema / "launcher.pyw").write_text("", encoding="utf-8")
    (release / "icon.ico").write_bytes(icone_release)
    if icone_sistema is not None:
        (sistema / "icon.ico").write_bytes(icone_sistema)
    return release


def test_troca_o_icone_do_sistema_e_avisa_o_windows(tmp_path: Path) -> None:
    release = _instalacao(tmp_path, b"novo", b"antigo")
    avisos: list[str] = []

    assert sincronizar_icone_instalado(release, lambda: avisos.append("ok"))
    assert (tmp_path / "sistema" / "icon.ico").read_bytes() == b"novo"
    assert avisos == ["ok"]
    assert not (tmp_path / "sistema" / "icon.ico.novo").exists()

    # Já igual: não grava nem avisa de novo.
    assert not sincronizar_icone_instalado(release, lambda: avisos.append("ok"))
    assert avisos == ["ok"]


def test_cria_o_icone_que_falta(tmp_path: Path) -> None:
    release = _instalacao(tmp_path, b"novo", None)
    assert sincronizar_icone_instalado(release, lambda: None)
    assert (tmp_path / "sistema" / "icon.ico").read_bytes() == b"novo"


def test_fora_da_instalacao_nada_muda(tmp_path: Path) -> None:
    repositorio = tmp_path / "MainERP"
    repositorio.mkdir()
    (repositorio / "icon.ico").write_bytes(b"novo")
    assert pasta_sistema(repositorio) is None
    assert not sincronizar_icone_instalado(repositorio, lambda: None)

    # releases\ sem o launcher também não é instalação.
    release = _instalacao(tmp_path, b"novo", b"antigo")
    (tmp_path / "sistema" / "launcher.pyw").unlink()
    assert not sincronizar_icone_instalado(release, lambda: None)
    assert (tmp_path / "sistema" / "icon.ico").read_bytes() == b"antigo"


def test_falhas_nao_impedem_a_abertura(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = _instalacao(tmp_path, b"novo", b"antigo")

    def falhar(*_args: object) -> None:
        raise PermissionError("em uso")

    monkeypatch.setattr(icone_instalado.os, "replace", falhar)
    assert not sincronizar_icone_instalado(release, lambda: None)
    assert (tmp_path / "sistema" / "icon.ico").read_bytes() == b"antigo"
    assert not (tmp_path / "sistema" / "icon.ico.novo").exists()
    monkeypatch.undo()

    def aviso_falha() -> None:
        raise OSError("sem shell")

    assert sincronizar_icone_instalado(release, aviso_falha)
    assert (tmp_path / "sistema" / "icon.ico").read_bytes() == b"novo"
