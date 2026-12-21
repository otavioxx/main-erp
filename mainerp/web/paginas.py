"""Consultas e recebimento de parcelas, com as regras dos modelos."""

import logging
import sqlite3
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date
from typing import Any, NamedTuple

from flask import Blueprint, abort, g, redirect, render_template, request
from markupsafe import Markup
from werkzeug.wrappers import Response

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import obter_database
from mainerp.data.models.cliente import Cliente
from mainerp.data.models.condicional import Condicional
from mainerp.data.models.duplicata import Duplicata
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.produto import Produto
from mainerp.data.money import (
    de_centavos,
    moeda_centavos,
    para_centavos,
    para_centavos_localizado,
)
from mainerp.domain.utils.contatos import formatar_telefone
from mainerp.domain.utils.documentos import formatar_documento
from mainerp.domain.utils.helpers import chave_alfabetica, data_br, formatar_moeda
from mainerp.domain.utils.venda_utils import VendaUtils
from mainerp.web.modelos import ler_icone

logger = logging.getLogger(__name__)
paginas = Blueprint("paginas", __name__)

# Fornecedores, menos usado, fica no Resumo.
MENU = tuple(
    (endereco, nome, Markup(ler_icone(icone)))  # noqa: S704 - arquivo do projeto
    for endereco, nome, icone in (
        ("/parcelas", "Parcelas", "wallet"),
        ("/clientes", "Clientes", "users"),
        ("/condicionais", "Condicionais", "clipboard-check"),
        ("/vendas", "Vendas", "shopping-cart"),
        ("/produtos", "Produtos", "package"),
    )
)
LIMITE = 100
SEM_CLIENTE = "Cliente não identificado"
FORMAS_RECEBIMENTO = ("Dinheiro", "Pix", "Cartão")


class Cartao(NamedTuple):
    titulo: str
    detalhe: str = ""
    valor: str = ""
    endereco: str = ""
    situacao: str = ""
    alerta: bool = False


# ----------------------------------------------------------------------
# Apoio
# ----------------------------------------------------------------------


def _juntar(*partes: object) -> str:
    return " · ".join(str(parte) for parte in partes if parte)


def _busca() -> str:
    return request.args.get("q", "").strip()


def _combina(busca: str, *textos: object) -> bool:
    """Busca sem diferença de acentos ou maiúsculas, em qualquer dos textos."""
    chave = chave_alfabetica(busca)
    return any(chave in chave_alfabetica(str(texto or "")) for texto in textos)


def _por_nome(registros: Iterable[Any]) -> list[Any]:
    """Ordem alfabética sem diferença de acentos; a do SQLite deixa "Á" no fim."""
    return sorted(registros, key=lambda registro: chave_alfabetica(registro.nome))


def _pagina() -> int:
    """Página pedida (?pagina=N); ausente ou inválida vira a primeira."""
    valor = request.args.get("pagina", "")
    return max(1, int(valor)) if valor.isascii() and valor.isdigit() else 1


def _filtro(filtros: Sequence[tuple[str, str]]) -> str:
    """Filtro escolhido; ausente ou desconhecido vira o primeiro."""
    escolhido = request.args.get("filtro", "")
    chaves = [chave for chave, _ in filtros]
    return escolhido if escolhido in chaves else chaves[0]


def _pagina_lista(
    titulo: str,
    dica: str,
    itens: Sequence[Cartao],
    *,
    filtros: Sequence[tuple[str, str]] = (),
    filtro: str = "",
    total: tuple[str, str] | None = None,
) -> str:
    quantidade = f"{len(itens)} registro{'' if len(itens) == 1 else 's'}"
    total_paginas = max(1, -(-len(itens) // LIMITE))
    pagina = min(_pagina(), total_paginas)
    inicio = (pagina - 1) * LIMITE
    return render_template(
        "lista.html",
        titulo=titulo,
        dica=dica,
        busca=_busca(),
        itens=itens[inicio : inicio + LIMITE],
        pagina=pagina,
        paginas=total_paginas,
        filtros=filtros,
        filtro=filtro,
        resumo=quantidade,
        total=total,
    )


def _parcelas_abertas() -> list[tuple[Any, ...]]:
    return [p for p in Duplicata.buscar_para_recebimento() if p[7] == "aberto"]


def _atrasada(data_iso: object) -> bool:
    return bool(data_iso) and str(data_iso)[:10] < date.today().isoformat()


def _total_parcelas(parcelas: Iterable[tuple[Any, ...]]) -> str:
    return moeda_centavos(sum(para_centavos(p[4]) for p in parcelas))


def _atraso(data_iso: object) -> str:
    """ "1 dia de atraso", "73 dias de atraso" ou vazio se ainda não venceu."""
    if not _atrasada(data_iso):
        return ""
    dias = (date.today() - date.fromisoformat(str(data_iso)[:10])).days
    return f"{dias} dia{'' if dias == 1 else 's'} de atraso"


def _cartao_parcela(parcela: tuple[Any, ...]) -> Cartao:
    atraso = _atraso(parcela[5])
    vencimento = f"{'Venceu' if atraso else 'Vence'} em {data_br(parcela[5])}"
    return Cartao(
        parcela[8] or SEM_CLIENTE,
        f"{vencimento}\nVenda {parcela[2]} · Parcela {parcela[3]}",
        formatar_moeda(parcela[4]),
        f"/parcelas/{parcela[0]}",
        atraso,
        bool(atraso),
    )


def _pagamento(forma: str | None) -> str:
    """O banco guarda "Crediario", sem acento."""
    return (forma or "").replace("Crediario", "Crediário")


def _telefone(texto: str | None) -> tuple[str, str, str]:
    """Campo do telefone, com o link para ligar quando o número tem DDD."""
    digitos = "".join(c for c in texto or "" if c.isdigit())
    ligar = f"tel:+55{digitos}" if len(digitos) in (10, 11) else ""
    return "Telefone", formatar_telefone(texto), ligar


def _cartao_condicional(dados: tuple[Any, ...], titulo: str = "") -> Cartao:
    ativa = dados[4] == "ativa"
    vencida = ativa and _atrasada(dados[3])
    return Cartao(
        titulo or dados[7] or SEM_CLIENTE,
        _juntar(f"Nº {dados[0]}", data_br(dados[2])),
        "Vencida" if vencida else str(dados[4] or "").capitalize(),
        f"/condicionais/{dados[0]}",
        f"Devolução {data_br(dados[3])}" if ativa and dados[3] else "",
        vencida,
    )


def _situacao_venda(status: str | None) -> str:
    return "Concluída" if status == "concluida" else (status or "").capitalize()


def _cartao_venda(venda: tuple[Any, ...], titulo: str = "") -> Cartao:
    return Cartao(
        titulo or venda[15] or SEM_CLIENTE,
        _juntar(f"Nº {venda[0]}", data_br(venda[2]), _pagamento(venda[4])),
        moeda_centavos(venda[11]),
        f"/vendas/{venda[0]}",
        _situacao_venda(venda[5]),
        venda[5] == "cancelada",
    )


def _cartao_item(
    produto_id: int,
    nome: str,
    cor: str | None,
    tamanho: str | None,
    quantidade: int,
    preco: float,
) -> Cartao:
    return Cartao(
        nome,
        _juntar(cor, tamanho, f"{quantidade} x {formatar_moeda(preco)}"),
        moeda_centavos(para_centavos(preco) * quantidade),
        f"/produtos/{produto_id}",
    )


# ----------------------------------------------------------------------
# Páginas
# ----------------------------------------------------------------------


@paginas.get("/")
def inicio() -> str:
    abertas = _parcelas_abertas()
    vencidas = [p for p in abertas if _atrasada(p[5])]
    ativas = [c for c in Condicional.buscar_todas() if c[4] == "ativa"]
    atrasadas = sum(_atrasada(c[3]) for c in ativas)
    blocos = [
        (
            "Parcelas em aberto",
            [
                Cartao(
                    "Vencidas",
                    f"Quantidade: {len(vencidas)}",
                    _total_parcelas(vencidas),
                    "/parcelas?filtro=vencidas",
                ),
                Cartao(
                    "Todas",
                    f"Quantidade: {len(abertas)}",
                    _total_parcelas(abertas),
                    "/parcelas?filtro=todas",
                ),
            ],
        ),
        (
            "Condicionais",
            [
                Cartao(
                    "Ativas",
                    f"Com a devolução vencida: {atrasadas}",
                    str(len(ativas)),
                    "/condicionais",
                )
            ],
        ),
        ("Outros cadastros", [Cartao("Fornecedores", endereco="/fornecedores")]),
    ]
    return render_template("detalhe.html", titulo="Resumo", campos=(), blocos=blocos)


@paginas.get("/parcelas")
def parcelas() -> str:
    filtros = (("vencidas", "Vencidas"), ("todas", "Todas em aberto"))
    filtro = _filtro(filtros)
    busca = _busca()
    encontradas = [
        p
        for p in _parcelas_abertas()
        if (filtro == "todas" or _atrasada(p[5])) and _combina(busca, p[8])
    ]
    return _pagina_lista(
        "Parcelas em aberto",
        "Nome do cliente",
        [_cartao_parcela(p) for p in encontradas],
        filtros=filtros,
        filtro=filtro,
        total=(
            "Total vencido" if filtro == "vencidas" else "Total em aberto",
            _total_parcelas(encontradas),
        ),
    )


@contextmanager
def _gravacao() -> Iterator[None]:
    """Libera a gravação na conexão só durante o recebimento."""
    conexao = obter_database().get_connection()
    conexao.execute("PRAGMA query_only = OFF")
    try:
        yield
    finally:
        conexao.execute("PRAGMA query_only = ON")


def _receber(parcela: tuple[Any, ...], dados: Mapping[str, str]) -> str:
    """Registra o recebimento. Devolve o aviso se o valor ainda pede confirmação."""
    try:
        recebido = para_centavos_localizado(dados["valor"])
    except ValueError as erro:
        raise ErroERP("Valor inválido. Use, por exemplo, 150,00.") from erro
    diferenca = recebido - para_centavos(parcela[4])
    saldo = para_centavos(Duplicata.saldo_devedor_venda(parcela[2]))
    if (
        diferenca
        and 0 < recebido <= saldo
        and request.form.get("confirmado") != str(recebido)
    ):
        tipo, explicacao = (
            (
                "maior",
                "O excedente quitará as próximas parcelas por ordem de vencimento "
                "e reduzirá a seguinte.",
            )
            if diferenca > 0
            else (
                "menor",
                "A diferença será dividida entre as próximas parcelas ou gerará "
                "uma nova parcela, se esta for a última.",
            )
        )
        return (
            f"{moeda_centavos(recebido)} é {moeda_centavos(abs(diferenca))} {tipo} "
            f"que a parcela. {explicacao}"
        )
    try:
        esperado = de_centavos(int(request.form.get("esperado", "")))
    except ValueError:
        abort(400)
    try:
        with _gravacao():
            pagamento_id = Duplicata.marcar_como_paga(
                parcela[0],
                de_centavos(recebido),
                dados["data"],
                dados["forma"],
                valor_esperado=esperado,
                recebido_por=g.usuario,
            )
    except sqlite3.OperationalError as erro:
        logger.exception("Banco ocupado no recebimento pelo navegador")
        raise ErroERP(
            "O banco está ocupado e nada foi registrado. Tente novamente."
        ) from erro
    logger.info("Recebimento %s registrado pelo navegador", pagamento_id)
    return ""


@paginas.route("/parcelas/<int:parcela_id>", methods=["GET", "POST"])
def parcela(parcela_id: int) -> str | Response | tuple[str, int]:
    registro = next((p for p in _parcelas_abertas() if p[0] == parcela_id), None)
    if registro is None:
        mensagem = "Esta parcela não está em aberto. Ela pode já ter sido recebida."
        return render_template(
            "mensagem.html", titulo="Parcela", mensagem=mensagem
        ), 404
    valor = para_centavos(registro[4])
    dados = {
        "valor": moeda_centavos(valor).removeprefix("R$").strip(),
        "data": date.today().isoformat(),
        "forma": FORMAS_RECEBIMENTO[0],
    }
    erro = confirmacao = ""
    if request.method == "POST":
        dados = {campo: request.form.get(campo, "").strip() for campo in dados}
        try:
            confirmacao = _receber(registro, dados)
            if not confirmacao:
                return redirect(f"/vendas/{registro[2]}?recebido=1", 303)
        except ErroERP as falha:
            erro = str(falha)
    return render_template(
        "parcela.html",
        titulo=f"Receber parcela {registro[3]}",
        campos=(
            ("Cliente", registro[8] or SEM_CLIENTE, f"/clientes/{registro[1]}"),
            ("Venda", registro[2], f"/vendas/{registro[2]}"),
            ("Vencimento", data_br(registro[5])),
            ("Situação", _atraso(registro[5])),
        ),
        total=("Valor da parcela", moeda_centavos(valor)),
        esperado=valor,
        dados=dados,
        formas=FORMAS_RECEBIMENTO,
        hoje=date.today().isoformat(),
        erro=erro,
        confirmacao=confirmacao,
        confirmado=para_centavos_localizado(dados["valor"]) if confirmacao else "",
    )


@paginas.get("/clientes")
def clientes() -> str:
    busca = _busca()
    return _pagina_lista(
        "Clientes",
        "Nome ou CPF/CNPJ",
        [
            Cartao(
                c.nome,
                _juntar(formatar_telefone(c.telefone), c.email),
                "",
                f"/clientes/{c.id}",
            )
            for c in _por_nome(Cliente.buscar_todos())
            if _combina(busca, c.nome, c.cpf_cnpj, formatar_documento(c.cpf_cnpj))
        ],
    )


@paginas.get("/clientes/<int:cliente_id>")
def cliente(cliente_id: int) -> str:
    registro = Cliente.buscar_por_id(cliente_id) or abort(404)
    abertas = [p for p in _parcelas_abertas() if p[1] == cliente_id]
    condicionais = [c for c in Condicional.buscar_todas() if c[1] == cliente_id]
    vendas = VendaUtils.filtrar_vendas(cliente_id=cliente_id)
    return render_template(
        "detalhe.html",
        titulo=registro.nome,
        campos=(
            ("Código", registro.id),
            ("Situação", "" if registro.ativo else "Inativo"),
            ("CPF/CNPJ", formatar_documento(registro.cpf_cnpj)),
            _telefone(registro.telefone),
            ("E-mail", registro.email),
            ("Endereço", registro.endereco),
            ("Observação", registro.observacao),
        ),
        total=("Em aberto", _total_parcelas(abertas)),
        blocos=(
            (
                "Parcelas em aberto",
                [
                    _cartao_parcela(p)._replace(titulo=f"Parcela {p[3]}")
                    for p in abertas
                ],
            ),
            (
                "Condicionais",
                [_cartao_condicional(c, f"Condicional {c[0]}") for c in condicionais],
            ),
            ("Vendas", [_cartao_venda(v, f"Venda {v[0]}") for v in vendas]),
        ),
    )


@paginas.get("/fornecedores")
def fornecedores() -> str:
    busca = _busca()
    return _pagina_lista(
        "Fornecedores",
        "Nome ou CNPJ",
        [
            Cartao(
                f.nome,
                _juntar(formatar_telefone(f.telefone), f.email),
                "",
                f"/fornecedores/{f.id}",
            )
            for f in _por_nome(Fornecedor.buscar_todos())
            if _combina(busca, f.nome, f.cnpj, formatar_documento(f.cnpj))
        ],
    )


@paginas.get("/fornecedores/<int:fornecedor_id>")
def fornecedor(fornecedor_id: int) -> str:
    registro = Fornecedor.buscar_por_id(fornecedor_id) or abort(404)
    return render_template(
        "detalhe.html",
        titulo=registro.nome,
        campos=(
            ("Código", registro.id),
            ("Situação", "" if registro.ativo else "Inativo"),
            ("CNPJ", formatar_documento(registro.cnpj)),
            _telefone(registro.telefone),
            ("E-mail", registro.email),
            ("Endereço", registro.endereco),
            ("Observação", registro.observacao),
        ),
        blocos=(),
    )


@paginas.get("/produtos")
def produtos() -> str:
    busca = _busca()
    return _pagina_lista(
        "Produtos",
        "Nome, código, EAN ou referência",
        [
            Cartao(
                p.nome,
                _juntar(f"Código {p.id}", p.cor, p.tamanho),
                formatar_moeda(p.preco_venda),
                f"/produtos/{p.id}",
                f"Estoque {p.estoque or 0}",
            )
            for p in _por_nome(Produto.buscar_todos())
            if busca == str(p.id) or _combina(busca, p.nome, p.ea, p.referencia)
        ],
    )


@paginas.get("/produtos/<int:produto_id>")
def produto(produto_id: int) -> str:
    registro = Produto.buscar_por_id(produto_id) or abort(404)
    promocao = registro.preco_promocional if registro.promocao_vigente() else None
    reservas = [
        Cartao(
            nome or SEM_CLIENTE,
            f"Devolução {data_br(devolucao)}" if devolucao else "",
            str(quantidade),
            f"/condicionais/{numero}",
        )
        for numero, nome, devolucao, quantidade in (
            Produto.listar_reservas_em_condicionais(produto_id)
        )
    ]
    return render_template(
        "detalhe.html",
        titulo=registro.nome,
        campos=(
            ("Código", registro.id),
            ("Situação", "" if registro.ativo else "Inativo"),
            ("Cor", registro.cor),
            ("Tamanho", registro.tamanho),
            ("Preço de venda", formatar_moeda(registro.preco_venda)),
            ("Preço promocional", formatar_moeda(promocao) if promocao else ""),
            ("Estoque", str(registro.estoque or 0)),
            ("Disponível", str(registro.calcular_estoque_disponivel())),
            ("EAN", registro.ea),
            ("Referência", registro.referencia),
            ("Fornecedor", registro.fornecedor_nome),
        ),
        blocos=(("Em condicionais ativas", reservas),),
    )


@paginas.get("/condicionais")
def condicionais() -> str:
    filtros = (("ativas", "Ativas"), ("todas", "Todas"))
    filtro = _filtro(filtros)
    busca = _busca()
    return _pagina_lista(
        "Condicionais",
        "Cliente ou número",
        [
            _cartao_condicional(c)
            for c in Condicional.buscar_todas()
            if (filtro == "todas" or c[4] == "ativa")
            and (busca == str(c[0]) or _combina(busca, c[7]))
        ],
        filtros=filtros,
        filtro=filtro,
    )


@paginas.get("/condicionais/<int:condicional_id>")
def condicional(condicional_id: int) -> str:
    registro = Condicional.buscar_por_id(condicional_id) or abort(404)
    status = "vencida" if registro.esta_vencida() else str(registro.status or "")
    desconto = formatar_moeda(registro.desconto) if registro.desconto else ""
    itens = [
        _cartao_item(
            item["produto_id"],
            item["produto_nome"],
            item["cor"],
            item["tamanho"],
            item["quantidade"],
            item["preco_unitario"],
        )
        for item in registro.itens
    ]
    return render_template(
        "detalhe.html",
        titulo=f"Condicional {registro.id}",
        campos=(
            (
                "Cliente",
                Condicional.buscar_nome_cliente(registro.cliente_id),
                f"/clientes/{registro.cliente_id}",
            ),
            ("Data", data_br(registro.data_condicional)),
            ("Devolução prevista", data_br(registro.data_prevista_devolucao)),
            ("Situação", status.capitalize()),
            ("Desconto", desconto),
            ("Observação", registro.observacao),
        ),
        total=("Total", formatar_moeda(registro.calcular_total())),
        blocos=(("Itens", itens),),
    )


@paginas.get("/vendas")
def vendas() -> str:
    busca = _busca()
    return _pagina_lista(
        "Vendas",
        "Cliente ou número",
        [
            _cartao_venda(v)
            for v in VendaUtils.filtrar_vendas()
            if busca == str(v[0]) or _combina(busca, v[15])
        ],
    )


def _cartao_parcela_da_venda(
    parcela: tuple[Any, ...], quem_recebeu: Mapping[int, str]
) -> Cartao:
    titulo = f"Parcela {parcela[3]}"
    if parcela[7] == "aberto":
        cartao = _cartao_parcela(parcela)
        vencimento = cartao.detalhe.partition("\n")[0]
        return cartao._replace(titulo=titulo, detalhe=vencimento)
    return Cartao(
        titulo,
        "\n".join(filter(None, (parcela[11], quem_recebeu.get(parcela[0])))),
        formatar_moeda(parcela[13]),
        situacao=f"Paga em {data_br(parcela[6])}",
    )


@paginas.get("/vendas/<int:venda_id>")
def venda(venda_id: int) -> str:
    encontradas = [v for v in VendaUtils.filtrar_vendas() if v[0] == venda_id]
    if not encontradas:
        abort(404)
    registro = encontradas[0]
    itens = [
        _cartao_item(i[2], i[6], i[8], i[9], i[3], i[4])
        for i in VendaUtils.repository.buscar_itens_venda_detalhados(venda_id)
    ]
    blocos = [("Itens", itens)]
    da_venda = [p for p in Duplicata.buscar_para_recebimento() if p[2] == venda_id]
    if da_venda:
        da_venda.sort(key=lambda p: (p[3], p[5] or ""))
        quem = Duplicata.quem_recebeu(venda_id)
        blocos.append(
            ("Parcelas", [_cartao_parcela_da_venda(p, quem) for p in da_venda])
        )
    return render_template(
        "detalhe.html",
        titulo=f"Venda {venda_id}",
        aviso="Recebimento registrado." if "recebido" in request.args else "",
        campos=(
            ("Cliente", registro[15], f"/clientes/{registro[1]}"),
            ("Data", data_br(registro[2])),
            ("Situação", _situacao_venda(registro[5])),
            ("Pagamento", _pagamento(registro[4])),
            ("Desconto", moeda_centavos(registro[12]) if registro[12] else ""),
            ("Entrada", moeda_centavos(registro[13]) if registro[13] else ""),
            ("Observação", registro[10]),
        ),
        total=("Total", moeda_centavos(registro[11])),
        blocos=blocos,
    )
