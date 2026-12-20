"""Páginas HTML e CSS das consultas pelo navegador.

Ficam em Python porque o pacote de release só leva arquivos ``.py``.
"""

from dataclasses import asdict
from pathlib import Path
from string import Template

import mainerp.ui
from mainerp.ui.theme_tokens import CLARO

_PASTA_ICONES = Path(mainerp.ui.__path__[0]) / "icons"


def ler_icone(nome: str) -> str:
    """SVG do ícone usado na barra lateral do desktop, para pôr na página."""
    return (_PASTA_ICONES / f"{nome}.svg").read_text(encoding="utf-8")


BASE = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{{ titulo }} - Pluma</title>
<link rel="stylesheet" href="/estilo.css">
</head>
<body>
<header><a href="/">Pluma</a></header>
<nav>
{% for endereco, nome, icone in menu %}
<a href="{{ endereco }}"{% if request.path.startswith(endereco) %} aria-current="page"{% endif %}>{{ icone }}{{ nome }}</a>
{% endfor %}
</nav>
<main>
<h1>{{ titulo }}</h1>
{% block conteudo %}{% endblock %}
</main>
</body>
</html>
"""

CARTOES = """{% macro cartoes(itens) %}
<ul>
{% for item in itens %}
<li>
{% if item.endereco %}<a class="cartao" href="{{ item.endereco }}">{% else %}<div class="cartao">{% endif %}
<span class="texto"><strong>{{ item.titulo }}</strong><small>{{ item.detalhe }}</small></span>
<span class="valor">{{ item.valor }}{% if item.situacao %}<small{% if item.alerta %} class="alerta"{% endif %}>{{ item.situacao }}</small>{% endif %}</span>
{% if item.endereco %}</a>{% else %}</div>{% endif %}
</li>
{% else %}
<li class="vazio">Nenhum registro encontrado.</li>
{% endfor %}
</ul>
{% endmacro %}
"""

TOTAL = """{% macro destaque(total) %}
{% if total %}<p class="total"><span>{{ total[0] }}</span><strong>{{ total[1] }}</strong></p>{% endif %}
{% endmacro %}
"""

LISTA = """{% extends "base.html" %}
{% from "cartoes.html" import cartoes %}
{% from "total.html" import destaque %}
{% block conteudo %}
<form method="get" role="search">
<input type="search" name="q" value="{{ busca }}" placeholder="{{ dica }}" aria-label="{{ dica }}">
{% if filtro %}<input type="hidden" name="filtro" value="{{ filtro }}">{% endif %}
<button>Buscar</button>
</form>
{% if filtros %}
<p class="filtros">
{% for chave, nome in filtros %}
<a href="{{ url_for(request.endpoint, filtro=chave, q=busca or none) }}"{% if chave == filtro %} aria-current="true"{% endif %}>{{ nome }}</a>
{% endfor %}
</p>
{% endif %}
{{ destaque(total) }}
<p class="resumo">{{ resumo }}</p>
{{ cartoes(itens) }}
{% endblock %}
"""

CAMPOS = """{% macro lista_campos(campos) %}
{% if campos %}
<dl>
{% for campo in campos if campo[1] %}
<dt>{{ campo[0] }}</dt><dd>{% if campo[2] %}<a href="{{ campo[2] }}">{{ campo[1] }}</a>{% else %}{{ campo[1] }}{% endif %}</dd>
{% endfor %}
</dl>
{% endif %}
{% endmacro %}
"""

DETALHE = """{% extends "base.html" %}
{% from "cartoes.html" import cartoes %}
{% from "campos.html" import lista_campos %}
{% from "total.html" import destaque %}
{% block conteudo %}
{% if aviso %}<p class="aviso" role="status">{{ aviso }}</p>{% endif %}
{{ lista_campos(campos) }}
{{ destaque(total) }}
{% for nome, itens in blocos %}
<h2>{{ nome }}</h2>
{{ cartoes(itens) }}
{% endfor %}
{% endblock %}
"""

PARCELA = """{% extends "base.html" %}
{% from "campos.html" import lista_campos %}
{% from "total.html" import destaque %}
{% block conteudo %}
{{ lista_campos(campos) }}
{{ destaque(total) }}
<form method="post" class="receber">
{% if erro %}<p class="erro" role="alert">{{ erro }}</p>{% endif %}
{% if confirmacao %}<p class="aviso" role="alert">{{ confirmacao }}</p>{% endif %}
<input type="hidden" name="esperado" value="{{ esperado }}">
<input type="hidden" name="confirmado" value="{{ confirmado }}">
<label>Valor recebido
<input name="valor" value="{{ dados.valor }}" inputmode="decimal" autocomplete="off" required></label>
<label>Data do recebimento
<input type="date" name="data" value="{{ dados.data }}" max="{{ hoje }}" required></label>
<fieldset><legend>Forma de pagamento</legend>
{% for forma in formas %}
<label><input type="radio" name="forma" value="{{ forma }}" required{% if forma == dados.forma %} checked{% endif %}>{{ forma }}</label>
{% endfor %}
</fieldset>
<button>{{ "Confirmar recebimento" if confirmacao else "Receber" }}</button>
</form>
{% endblock %}
"""

MENSAGEM = """{% extends "base.html" %}
{% block conteudo %}<p>{{ mensagem }}</p>{% endblock %}
"""

MODELOS = {
    "base.html": BASE,
    "cartoes.html": CARTOES,
    "total.html": TOTAL,
    "campos.html": CAMPOS,
    "lista.html": LISTA,
    "detalhe.html": DETALHE,
    "parcela.html": PARCELA,
    "mensagem.html": MENSAGEM,
}

ESTILO = Template("""
* { box-sizing: border-box; }
body { margin: 0; font: 16px/1.4 "Segoe UI", system-ui, sans-serif;
  color: $text_primary; background: $background_window; }
a { color: inherit; text-decoration: none; }
header { background: $nav_bg; color: #fff; padding: 12px 16px; font-size: 20px; }
nav { position: fixed; bottom: 0; left: 0; right: 0; display: flex;
  justify-content: center; background: $nav_bg; color: $nav_text;
  padding-bottom: env(safe-area-inset-bottom); }
nav a { flex: 1; min-width: 0; max-width: 152px; padding: 7px 0 8px; text-align: center;
  font-size: clamp(10px, 3.2vw, 13px); border-top: 3px solid transparent; }
nav a[aria-current] { background: $nav_active; border-color: $nav_indicator; }
nav svg { display: block; margin: 0 auto 2px; width: 22px; height: 22px; }
main { max-width: 760px; margin: 0 auto;
  padding: 16px 16px calc(88px + env(safe-area-inset-bottom)); }
h1 { font-size: 24px; font-weight: 400; margin: 0 0 12px; overflow-wrap: anywhere; }
h2 { font-size: 17px; margin: 24px 0 8px; }
form { display: flex; gap: 8px; }
input[type=search] { flex: 1; min-width: 0; font: inherit; padding: 10px;
  border: 1px solid $border_input; border-radius: 0; background: #fff; color: inherit; }
button { font: inherit; padding: 10px 16px; border: 0; background: $accent; color: #fff; }
a:focus-visible, input:focus-visible, button:focus-visible {
  outline: 3px solid $nav_indicator; outline-offset: -1px; }
.receber { flex-direction: column; gap: 14px; }
.receber p { margin: 0; }
.receber label, legend { color: $text_secondary; }
.receber input:not([type=radio]) { display: block; width: 100%; min-height: 46px;
  margin-top: 4px; padding: 10px; font: inherit; font-size: 18px; color: $text_primary;
  border: 1px solid $border_input; border-radius: 0; background: #fff; }
fieldset { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; padding: 0; border: 0; }
legend { padding: 0 0 4px; }
fieldset label { flex: 1; display: flex; align-items: center; gap: 8px; min-height: 46px;
  padding: 0 12px; color: $text_primary; background: #fff; border: 1px solid $border_input; }
.receber button { min-height: 48px; font-weight: 600; }
.aviso, .erro { margin: 0 0 12px; padding: 12px; background: #fff;
  border: 1px solid $border; border-left: 4px solid $accent; }
.erro { border-left-color: $danger_text; color: $danger_text; }
.filtros { display: flex; gap: 8px; margin: 12px 0 0; }
.filtros a { padding: 8px 12px; border: 1px solid $border_input; background: #fff; }
.filtros a[aria-current] { border-color: $accent; color: $accent_text; font-weight: 600; }
.resumo { color: $text_secondary; margin: 12px 0; }
ul { list-style: none; margin: 0; padding: 0; background: #fff; border: 1px solid $border; }
li + li { border-top: 1px solid $border; }
.cartao { display: flex; justify-content: space-between; gap: 12px; padding: 12px; }
a.cartao::after { content: "\\203A"; align-self: center; font-size: 22px; line-height: 1;
  color: $text_secondary; }
.texto { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.valor { text-align: right; white-space: nowrap; }
small { display: block; color: $text_secondary; font-size: 14px; white-space: pre-line; }
small.alerta { color: $danger_text; font-weight: 600; }
.vazio { padding: 12px; color: $text_secondary; }
dl { display: grid; grid-template-columns: auto 1fr; gap: 8px 16px; margin: 0;
  padding: 12px; background: #fff; border: 1px solid $border; }
dt { color: $text_secondary; }
dd { margin: 0; overflow-wrap: anywhere; white-space: pre-line; }
dd a { color: $accent_text; text-decoration: underline; }
.total { display: flex; justify-content: space-between; align-items: baseline; gap: 12px;
  margin: 12px 0; padding: 12px; background: #fff; border: 1px solid $border;
  border-left: 4px solid $accent; }
.total strong { font-size: 22px; white-space: nowrap; }
""").substitute(asdict(CLARO))
