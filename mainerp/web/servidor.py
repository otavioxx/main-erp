"""Aplicação Flask das consultas e as regras de acesso."""

from flask import Flask, Response, abort, render_template, request
from jinja2 import DictLoader
from werkzeug.exceptions import HTTPException

from mainerp.data.database import obter_database
from mainerp.web.modelos import ESTILO, MODELOS
from mainerp.web.paginas import MENU, paginas

ENDERECO = "127.0.0.1"
PORTA = 8000
CABECALHOS_DE_TUNEL = ("cf-", "x-forwarded-", "forwarded", "tailscale-")
MENSAGENS = {
    403: "Acesso não permitido.",
    404: "Registro não encontrado.",
}
CABECALHOS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; form-action 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}


def _exigir_acesso_local() -> None:
    """Só o próprio computador: ainda não há login.

    Recusa também o que chega por um túnel ou proxy, que se conecta daqui mesmo,
    e nomes de site apontados para este computador.
    """
    encaminhada = any(
        nome.lower().startswith(CABECALHOS_DE_TUNEL) for nome, _ in request.headers
    )
    host = request.host.partition(":")[0]
    if (
        encaminhada
        or request.remote_addr != ENDERECO
        or host not in (ENDERECO, "localhost")
    ):
        abort(403)


def _somente_leitura() -> None:
    """O SQLite recusa qualquer gravação na conexão que atende o navegador."""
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
    app.before_request(_exigir_acesso_local)
    app.before_request(_somente_leitura)
    app.register_error_handler(HTTPException, _pagina_de_erro)
    app.register_blueprint(paginas)

    @app.get("/estilo.css")
    def estilo() -> Response:
        return Response(ESTILO, mimetype="text/css")

    @app.after_request
    def proteger(resposta: Response) -> Response:
        resposta.headers.update(CABECALHOS)
        return resposta

    return app
