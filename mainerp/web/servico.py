"""Servidor das consultas dentro do PLUMA: abre em segundo plano e fecha com ele."""

import logging
import socket
import threading

from flask import abort
from waitress.server import create_server

from mainerp.core.config import obter_config
from mainerp.web.servidor import ENDERECO, PORTA, criar_app

logger = logging.getLogger(__name__)
_servidor: threading.Thread | None = None


def _exigir_ligado() -> None:
    """Desligar em Configurações vale na hora; a porta só fecha com o PLUMA."""
    if not obter_config().obter_acesso_web().ligado:
        abort(403)


def _abrir_porta(porta: int) -> socket.socket:
    """Levanta ``OSError`` se outro programa já usa a porta.

    No Windows, sem o modo exclusivo, os dois dividiriam a porta sem erro.
    """
    conexao = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        exclusivo = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusivo is not None:
            conexao.setsockopt(socket.SOL_SOCKET, exclusivo, 1)
        conexao.bind((ENDERECO, porta))
    except OSError:
        conexao.close()
        raise
    return conexao


def iniciar(porta: int = PORTA) -> None:
    """Abre o servidor, se ainda não estiver aberto."""
    global _servidor
    if _servidor is not None and _servidor.is_alive():
        return
    app = criar_app()
    app.before_request(_exigir_ligado)
    servidor = create_server(app, sockets=[_abrir_porta(porta)])
    _servidor = threading.Thread(target=servidor.run, name="acesso-web", daemon=True)
    _servidor.start()
    logger.info("Acesso pelo navegador aberto em http://%s:%s", ENDERECO, porta)
