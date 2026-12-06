"""Mantém o ícone dos atalhos igual ao da versão em uso.

O instalador copia o ``icon.ico`` para ``sistema\\icon.ico``, e os atalhos da área de
trabalho e do menu Iniciar apontam para essa cópia. Como o instalador só roda uma
vez, um ícone novo chegaria pelas atualizações apenas à janela. Ao abrir, o
aplicativo compara o ícone da release com a cópia do sistema; se forem diferentes,
troca a cópia (de forma atômica) e pede ao Windows que recarregue os ícones.

Fora da estrutura instalada (por exemplo, rodando do repositório), nada é feito.
Falhas são registradas no log e nunca impedem a abertura.
"""

from __future__ import annotations

import contextlib
import logging
import os
from collections.abc import Callable
from pathlib import Path

from mainerp.core import paths

logger = logging.getLogger(__name__)

NOME_ICONE = "icon.ico"

# SHChangeNotify: "associações mudaram", que faz o Explorer recarregar os ícones.
_SHCNE_ASSOCCHANGED = 0x08000000
_SHCNF_IDLIST = 0x0000


def pasta_sistema(code_dir: Path) -> Path | None:
    """``sistema\\`` de uma instalação (``sistema\\releases\\<versão>``), ou ``None``."""
    releases = code_dir.parent
    sistema = releases.parent
    if releases.name != "releases" or not (sistema / "launcher.pyw").is_file():
        return None
    return sistema


def _notificar_windows() -> None:
    if os.name != "nt":
        return
    import ctypes

    ctypes.windll.shell32.SHChangeNotify(_SHCNE_ASSOCCHANGED, _SHCNF_IDLIST, None, None)


def sincronizar_icone_instalado(
    code_dir: Path = paths.CODE_DIR,
    notificar: Callable[[], None] = _notificar_windows,
) -> bool:
    """Atualiza ``sistema\\icon.ico`` com o ícone da release; ``True`` se trocou."""
    sistema = pasta_sistema(code_dir)
    origem = code_dir / NOME_ICONE
    if sistema is None or not origem.is_file():
        return False
    destino = sistema / NOME_ICONE
    temporario = sistema / f"{NOME_ICONE}.novo"
    try:
        novo = origem.read_bytes()
        if destino.is_file() and destino.read_bytes() == novo:
            return False
        temporario.write_bytes(novo)
        os.replace(temporario, destino)
    except OSError:
        logger.warning("Não foi possível atualizar o ícone dos atalhos.", exc_info=True)
        with contextlib.suppress(OSError):
            temporario.unlink(missing_ok=True)
        return False
    logger.info("Ícone dos atalhos atualizado: %s", destino)
    try:
        notificar()
    except Exception:
        # Só um aviso ao Explorer: sem ele, o ícone muda no próximo login.
        logger.warning("Windows não recarregou os ícones.", exc_info=True)
    return True
