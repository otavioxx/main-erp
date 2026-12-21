"""Aplicação Flask das consultas e as regras de acesso."""

import logging
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from flask import Flask, Response, abort, g, render_template, request
from jinja2 import DictLoader
from werkzeug.exceptions import HTTPException

from mainerp.core.config import AcessoWeb, obter_config
from mainerp.data.database import obter_database
from mainerp.web.modelos import ESTILO, MANIFESTO, MODELOS, icone_png
from mainerp.web.paginas import MENU, paginas

logger = logging.getLogger(__name__)

ENDERECO = "127.0.0.1"
PORTA = 8000
CABECALHOS_DE_TUNEL = ("cf-", "x-forwarded-", "forwarded", "tailscale-")
MENSAGENS = {
    403: "Acesso não permitido.",
    404: "Registro não encontrado.",
}
CABECALHOS = {
    # no-transform: a Cloudflare não troca os e-mails por "[email protected]".
    "Cache-Control": "no-store, no-transform",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; img-src 'self'; manifest-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}


@lru_cache(maxsize=1)
def _chaves(equipe: str) -> jwt.PyJWKClient:
    """Chaves públicas da equipe, guardadas em memória e renovadas sozinhas."""
    return jwt.PyJWKClient(
        f"https://{equipe}.cloudflareaccess.com/cdn-cgi/access/certs", timeout=10
    )


def _email_do_login(acesso: AcessoWeb) -> str | None:
    """Confere o login que a Cloudflare envia, sem confiar só no túnel."""
    token = request.headers.get("Cf-Access-Jwt-Assertion", "")
    try:
        dados = jwt.decode(
            token,
            _chaves(acesso.equipe).get_signing_key_from_jwt(token).key,
            algorithms=["RS256"],
            audience=acesso.codigo,
            issuer=f"https://{acesso.equipe}.cloudflareaccess.com",
            leeway=60,  # o relógio do PC pode estar um pouco atrasado
            options={"require": ["exp", "iat", "aud", "iss", "email"]},
        )
    except jwt.PyJWTError as erro:
        logger.warning("Login da Cloudflare recusado: %s", erro)
        return None
    return str(dados["email"])


def _exigir_acesso() -> None:
    """Este computador entra direto; de fora, só com o login da Cloudflare.

    O túnel também se conecta daqui mesmo: os cabeçalhos e o nome do site é que
    mostram que o pedido veio de fora.
    """
    if request.remote_addr != ENDERECO:
        abort(403)
    encaminhada = any(
        nome.lower().startswith(CABECALHOS_DE_TUNEL) for nome, _ in request.headers
    )
    host = request.host.partition(":")[0]
    if not encaminhada and host in (ENDERECO, "localhost"):
        g.usuario = "Neste computador"
        return
    acesso = obter_config().obter_acesso_web()
    if not acesso.endereco or host != acesso.endereco:
        abort(403)
    g.usuario = _email_do_login(acesso)
    if g.usuario is None:
        abort(403)


def _exigir_formulario_do_pluma() -> None:
    """Outro site aberto no navegador não pode enviar um recebimento."""
    if request.method == "POST":
        origem = urlsplit(request.headers.get("Origin", "")).netloc
        if origem != request.host:
            abort(403)


def _somente_leitura() -> None:
    """O SQLite recusa gravações; só o recebimento as libera, enquanto registra."""
    obter_database().get_connection().execute("PRAGMA query_only = ON")


def _pagina_de_erro(erro: HTTPException) -> tuple[str, int]:
    codigo = erro.code or 500
    mensagem = MENSAGENS.get(
        codigo, "Não foi possível abrir a página. Tente novamente."
    )
    return render_template("mensagem.html", titulo="Aviso", mensagem=mensagem), codigo


def criar_app() -> Flask:
    app = Flask(__name__, static_folder=None)
    app.jinja_env.loader = DictLoader(MODELOS)
    app.context_processor(lambda: {"menu": MENU})
    app.before_request(_exigir_acesso)
    app.before_request(_exigir_formulario_do_pluma)
    app.before_request(_somente_leitura)
    app.register_error_handler(HTTPException, _pagina_de_erro)
    app.register_blueprint(paginas)

    @app.get("/estilo.css")
    def estilo() -> Response:
        return Response(ESTILO, mimetype="text/css")

    @app.get("/apple-touch-icon.png")
    def icone() -> Response:
        return Response(icone_png(), mimetype="image/png")

    @app.get("/manifest.webmanifest")
    def manifesto() -> Response:
        return Response(MANIFESTO, mimetype="application/manifest+json")

    @app.after_request
    def proteger(resposta: Response) -> Response:
        resposta.headers.update(CABECALHOS)
        return resposta

    return app
