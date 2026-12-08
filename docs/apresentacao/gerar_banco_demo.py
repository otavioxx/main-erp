"""Cria um banco fictício, com dados em todas as telas, para apresentar o Pluma.

Na raiz do projeto:

    python docs/apresentacao/gerar_banco_demo.py [pasta]

A pasta padrão é ``dist/demo`` (fora do Git). O script só grava numa pasta sem
``erp.db``: nunca altera um banco existente nem usa a pasta de dados do usuário.

Tudo é inventado. Os CPFs e CNPJs têm dígito verificador inválido de propósito,
para não coincidirem com os de ninguém, e os e-mails usam ``example.com``
(domínio reservado). Por isso, o Pluma recusa salvar esses cadastros até o
documento ser corrigido ou apagado. As datas são relativas ao dia da execução.
"""

from __future__ import annotations

import os
import random
import sys
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA_PADRAO = RAIZ / "dist" / "demo"

NOMES = (
    "Ana Beatriz Moura", "Bruna Salgado", "Camila Teixeira", "Carla Nogueira",
    "Cecília Prado", "Daniela Furtado", "Débora Siqueira", "Eduarda Pires",
    "Elisa Monteiro", "Fernanda Queiroz", "Gabriela Antunes", "Helena Vasques",
    "Isabela Rocha", "Joana Meireles", "Juliana Brandão", "Larissa Couto",
    "Letícia Amaral", "Lívia Fontes", "Luciana Bastos", "Manuela Dias",
    "Marcos Vilela", "Mariana Leal", "Natália Rezende", "Olívia Sampaio",
    "Patrícia Lemos", "Paulo Arruda", "Rafaela Guerra", "Renata Cordeiro",
    "Sabrina Neves", "Simone Valente", "Tatiana Freire", "Vanessa Paiva",
)  # fmt: skip
RUAS = ("Rua das Acácias", "Rua dos Ipês", "Avenida Central", "Rua do Mirante")
FORNECEDORES = (
    "Confecções Exemplo", "Malharia Modelo", "Jeans Demonstração",
    "Acessórios Fictícios", "Tecelagem Amostra", "Calçados Ensaio",
    "Aviamentos Protótipo", "Bijuterias Simulação", "Embalagens Teste",
    "Estamparia Hipótese", "Lingerie Rascunho", "Moda Praia Maquete",
)  # fmt: skip
# Nome, grupo, subgrupo, fornecedor, custo, venda, cores, tamanhos
PRODUTOS = (
    ("Vestido midi floral", "Vestidos", "Midi", 0, 72, 169.9, "Azul Rosa", "P M G"),
    ("Vestido longo liso", "Vestidos", "Longo", 0, 89, 219.9, "Preto Verde", "P M G"),
    ("Blusa canelada", "Blusas", "Manga curta", 1, 19.5, 49.9, "Branco Preto", "P M G"),
    ("Camisa de linho", "Blusas", "Manga longa", 4, 58, 139.9, "Branco Bege", "P M G"),
    ("Cardigã de tricô", "Casacos", "Tricô", 1, 64, 159.9, "Bege Rosa", "M G"),
    ("Jaqueta jeans", "Casacos", "Jeans", 2, 85, 199.9, "Azul", "P M G"),
    ("Calça wide leg", "Calças", "Jeans", 2, 69, 169.9, "Azul Preto", "38 40 42"),
    ("Calça pantalona", "Calças", "Alfaiataria", 4, 66, 159.9, "Preto Bege", "38 40 42"),
    ("Saia plissada", "Saias", "Midi", 0, 45, 109.9, "Verde Preto", "P M"),
    ("Short de linho", "Shorts", "Alfaiataria", 4, 38, 89.9, "Bege Branco", "38 40"),
    ("Sandália de tiras", "Calçados", "Sandálias", 5, 54, 129.9, "Bege Preto", "36 37"),
    ("Cinto trançado", "Acessórios", "Cintos", 3, 14, 39.9, "Marrom Preto", "U"),
    ("Bolsa transversal", "Acessórios", "Bolsas", 3, 49, 119.9, "Marrom Preto", "U"),
    ("Brinco de argola", "Acessórios", "Bijuterias", 3, 7.5, 24.9, "Dourado", "U"),
)  # fmt: skip


def _usar_pasta(pasta: Path) -> None:
    """Aponta o Pluma para a pasta da demonstração, antes de importá-lo."""
    if (pasta / "erp.db").exists():
        raise SystemExit(f"Já existe um banco em {pasta}. Apague-o ou use outra pasta.")
    pasta.mkdir(parents=True, exist_ok=True)
    os.environ["MAINERP_DATA"] = str(pasta)
    sys.path.insert(0, str(RAIZ))


def gerar(pasta: Path) -> dict[str, int]:
    """Cria o banco e devolve a quantidade de registros das tabelas principais."""
    _usar_pasta(pasta)
    from mainerp.core import paths

    if paths.DATA_DIR.resolve() != pasta.resolve():
        raise SystemExit("O Pluma já foi carregado com outra pasta de dados.")

    from mainerp.data.database import obter_database
    from mainerp.data.models.cliente import Cliente
    from mainerp.data.models.condicional import Condicional
    from mainerp.data.models.devolucao import Devolucao
    from mainerp.data.models.duplicata import Duplicata
    from mainerp.data.models.empresa import Empresa
    from mainerp.data.models.fornecedor import Fornecedor
    from mainerp.data.models.movimentacao_estoque import MovimentacaoEstoque
    from mainerp.data.models.opcao_produto import (
        Colecao,
        Cor,
        Grupo,
        Subgrupo,
        Tamanho,
    )
    from mainerp.data.models.produto import Produto
    from mainerp.data.models.vale_troca import ValeTroca
    from mainerp.data.models.venda import FormaPagamento, Venda, VendaStatus
    from mainerp.domain.utils.documentos import cnpj_valido, cpf_valido
    from mainerp.domain.utils.helpers import chave_alfabetica
    from mainerp.domain.utils.pedido_utils import PedidoUtils

    sorteio = random.Random(2026)
    hoje = date.today()
    banco = obter_database()

    def sql(comando: str, *valores: object) -> list[tuple]:
        with banco.transacao() as cursor:
            cursor.execute(comando, valores)
            return cursor.fetchall()

    def documento(base: str) -> str:
        """Completa com dígitos verificadores errados (ver o docstring do módulo)."""
        valido = cpf_valido if len(base) == 9 else cnpj_valido
        return next(base + dv for dv in ("00", "01") if not valido(base + dv))

    # ---------- Cadastros ----------
    empresa = Empresa.buscar() or Empresa()
    empresa.nome = "LOJA MODELO"
    empresa.telefone, empresa.email = "11900000000", "contato@example.com"
    empresa.logradouro, empresa.numero = "RUA DAS ACÁCIAS", "100"
    empresa.bairro, empresa.cidade, empresa.uf = "CENTRO", "CIDADE EXEMPLO", "SP"
    empresa.cep, empresa.cnpj = "00000000", ""
    empresa.endereco = "RUA DAS ACÁCIAS, 100 - CENTRO - CIDADE EXEMPLO/SP"
    empresa.salvar()
    sql("UPDATE empresa SET cnpj = ?", documento("000000010001"))

    fornecedores: list[int] = []
    for i, nome in enumerate(FORNECEDORES):
        fornecedor = Fornecedor(
            nome=nome.upper(),
            endereco=f"AVENIDA INDUSTRIAL, {200 + i * 35}",
            telefone=f"119000001{i:02d}",
            email=f"fornecedor{i + 1}@example.com",
        )
        fornecedor.salvar()
        sql(
            "UPDATE fornecedores SET cnpj = ? WHERE nome = ?",
            documento(f"0000{i + 2:04d}0001"),
            fornecedor.nome,
        )
        fornecedores.append(
            sql("SELECT id FROM fornecedores WHERE nome = ?", fornecedor.nome)[0][0]
        )

    clientes: list[int] = []
    for i, nome in enumerate(NOMES):
        usuario = chave_alfabetica(nome).replace(" ", ".")
        Cliente(
            nome=nome.upper(),
            endereco=f"{RUAS[i % 4]}, {sorteio.randint(10, 900)}".upper(),
            telefone=f"119000002{i:02d}",
            email=f"{usuario}@example.com",
            data_cadastro=hoje - timedelta(days=400 - i * 7),
        ).salvar()
        cliente_id = sql("SELECT MAX(id) FROM clientes")[0][0]
        sql(
            "UPDATE clientes SET cpf_cnpj = ? WHERE id = ?",
            documento(f"00000{1000 + i * 37:04d}"),
            cliente_id,
        )
        clientes.append(cliente_id)

    produtos: list[int] = []
    for n, linha in enumerate(PRODUTOS):
        nome, grupo, subgrupo, fornecedor, custo, preco, cores, tamanhos = linha
        colecao = ("VERÃO", "BÁSICOS", "INVERNO")[n % 3]
        for lista, valores in (
            (Grupo, [grupo]),
            (Subgrupo, [subgrupo]),
            (Colecao, [colecao]),
            (Cor, cores.split()),
            (Tamanho, tamanhos.split()),
        ):
            for valor in valores:
                if valor.upper() not in lista.listar():
                    lista.adicionar(valor)
        for cor in cores.split():
            for tamanho in tamanhos.split():
                produto = Produto(
                    nome=nome.upper(),
                    preco_custo=custo,
                    preco_venda=preco,
                    estoque=sorteio.randint(5, 9),
                    fornecedor_id=fornecedores[fornecedor],
                    tamanho=tamanho,
                    cor=cor.upper(),
                    referencia=f"REF{101 + n}",
                    grupo=grupo.upper(),
                    subgrupo=subgrupo.upper(),
                    colecao=colecao,
                )
                produto.salvar()
                assert produto.id is not None
                produtos.append(produto.id)

    # ---------- Movimento, do dia mais antigo para o mais recente ----------
    def datar_estoque(desde: int, dia: date) -> None:
        """Leva para ``dia`` as movimentações criadas depois da de número ``desde``."""
        quando = datetime.combine(dia, time(sorteio.randint(9, 17), 30))
        sql(
            "UPDATE movimentacoes_estoque SET data_hora = ? WHERE id > ?",
            quando.isoformat(" "),
            desde,
        )

    def ultima_movimentacao() -> int:
        return sql("SELECT COALESCE(MAX(id), 0) FROM movimentacoes_estoque")[0][0]

    def escolher(quantos: int) -> list[Produto]:
        """Produtos que ainda têm peças livres."""
        livres: list[Produto] = []
        for produto_id in sorteio.sample(produtos, len(produtos)):
            produto = Produto.buscar_por_id(produto_id)
            if produto is not None and produto.calcular_estoque_livre() >= 3:
                livres.append(produto)
            if len(livres) == quantos:
                break
        return livres

    def vender(
        dia: date,
        itens: list[dict],
        cliente_id: int,
        condicional_id: int | None = None,
        vale: float = 0,
    ) -> int:
        subtotal = sum(item["preco"] * item["quantidade"] for item in itens)
        desconto = sorteio.choice((0, 0, 0, 5, 10))
        total = round(subtotal - desconto, 2)
        forma = sorteio.choice(
            (
                FormaPagamento.PIX,
                FormaPagamento.CARTAO,
                FormaPagamento.DINHEIRO,
                FormaPagamento.CREDIARIO,
                FormaPagamento.CREDIARIO,
            )
        )
        if vale:
            forma, vale = FormaPagamento.PIX, min(vale, total)
        crediario = forma == FormaPagamento.CREDIARIO
        venda = Venda(
            cliente_id=cliente_id,
            data_venda=dia,
            total=total,
            forma_pagamento=forma,
            status=VendaStatus.PARCELADA if crediario else VendaStatus.CONCLUIDA,
            parcelas=sorteio.choice((2, 3, 4)) if crediario else 1,
            desconto=desconto,
            valor_vale=vale,
        )
        return venda.registrar(
            itens,
            data_primeiro_vencimento=dia + timedelta(days=30) if crediario else None,
            condicional_origem_id=condicional_id,
        )

    def venda_comum(dia: date) -> None:
        itens = [
            {
                "id": p.id,
                "preco": p.preco_venda,
                "quantidade": sorteio.choice((1, 1, 2)),
            }
            for p in escolher(sorteio.randint(1, 4))
        ]
        if itens:
            vender(dia, itens, sorteio.choice(clientes))

    def venda_cancelada(dia: date) -> None:
        produto = escolher(1)[0]
        itens = [{"id": produto.id, "preco": produto.preco_venda, "quantidade": 1}]
        venda = Venda.buscar_por_id(vender(dia, itens, sorteio.choice(clientes)))
        assert venda is not None
        venda.cancelar()

    def pedido(dia: date, situacao: str) -> None:
        # Só os seis primeiros têm produtos, e os pedidos se alternam entre eles.
        feitos = sql("SELECT COUNT(*) FROM pedidos")[0][0]
        fornecedor = fornecedores[feitos % 6]
        ids = sql(
            "SELECT id, preco_custo_centavos FROM produtos WHERE fornecedor_id = ? "
            "ORDER BY estoque LIMIT 6",
            fornecedor,
        )
        itens = []
        for produto_id, custo in ids:
            quantidade = sorteio.randint(4, 8)
            itens.append(
                {
                    "id": produto_id,
                    "quantidade": quantidade,
                    "valor_compra": custo / 100,
                    "subtotal": custo * quantidade / 100,
                }
            )
        pedido_id = PedidoUtils.criar_pedido(
            fornecedor, itens, sorteio.choice((0, 25, 38.5)), desconto=0
        )
        # No recebido, ``dia`` é o da chegada (e da entrada no estoque).
        feito_em = dia - timedelta(days=4 if situacao == "recebido" else 0)
        sql("UPDATE pedidos SET data_pedido = ? WHERE id = ?", feito_em, pedido_id)
        if situacao == "recebido":
            PedidoUtils.receber_pedido(pedido_id)
            sql("UPDATE pedidos SET data_recebimento = ? WHERE id = ?", dia, pedido_id)
        elif situacao == "cancelado":
            PedidoUtils.cancelar_pedido(pedido_id)

    def condicional(dia: date, situacao: str, prazo: int = 2) -> None:
        cliente_id = sorteio.choice(clientes)
        nova = Condicional(
            cliente_id=cliente_id,
            data_condicional=dia,
            data_prevista_devolucao=dia + timedelta(days=prazo),
        )
        nova.itens = [
            {"produto_id": p.id, "quantidade": 1, "preco_unitario": p.preco_venda}
            for p in escolher(sorteio.randint(2, 5))
        ]
        condicional_id = nova.salvar()
        assert condicional_id is not None
        if situacao == "devolvida":
            Condicional.encerrar_por_id(condicional_id, "devolvida")
        elif situacao == "convertida":
            itens = [
                {"id": i["produto_id"], "preco": i["preco_unitario"], "quantidade": 1}
                for i in nova.itens[:2]
            ]
            vender(dia, itens, cliente_id, condicional_id)

    def devolucao(dia: date, forma: str) -> None:
        """Devolve uma peça de uma venda dos 15 dias anteriores."""
        vendas = sql(
            "SELECT id FROM vendas WHERE date(data_venda) BETWEEN ? AND ? "
            "AND id NOT IN (SELECT venda_id FROM devolucoes) ORDER BY id DESC",
            dia - timedelta(days=15),
            dia,
        )
        venda_id = sorteio.choice(vendas)[0]
        item = Devolucao.itens_devolviveis(venda_id)[0]
        motivo = sorteio.choice(("TAMANHO ERRADO", "TROCA DE COR", "PRESENTE REPETIDO"))
        devolucao_id = Devolucao.registrar(
            venda_id, {item.item_venda_id: 1}, forma, motivo
        )
        sql("UPDATE devolucoes SET data_devolucao = ? WHERE id = ?", dia, devolucao_id)
        sql(
            "UPDATE vales_troca SET data_emissao = ? WHERE devolucao_id = ?",
            dia,
            devolucao_id,
        )

    def usar_vale(dia: date) -> None:
        for cliente_id in clientes:
            saldo = ValeTroca.saldo_cliente(cliente_id)
            if saldo:
                p = escolher(1)[0]
                itens = [{"id": p.id, "preco": p.preco_venda, "quantidade": 1}]
                vender(dia, itens, cliente_id, vale=saldo / 100)
                return

    def ajuste(_dia: date, tipo: str, quantidade: int, motivo: str) -> None:
        produto = escolher(1)[0]
        assert produto.id is not None
        MovimentacaoEstoque.ajustar(produto.id, tipo, quantidade, motivo)

    eventos: list[tuple[int, Callable[..., None], tuple]] = [
        (sorteio.randint(0, 120), venda_comum, ()) for _ in range(150)
    ]
    eventos += [(sorteio.randint(0, 6), venda_comum, ()) for _ in range(12)]
    eventos += [(dias, pedido, ("recebido",)) for dias in range(118, 30, -8)]
    eventos += [(dias, pedido, ("recebido",)) for dias in range(29, 8, -2)]
    eventos += [(dias, pedido, ("cancelado",)) for dias in (40, 22)]
    eventos += [(dias, pedido, ("pendente",)) for dias in (7, 5, 3, 1, 0)]
    eventos += [(dias, condicional, ("devolvida",)) for dias in range(60, 8, -5)]
    eventos += [(dias, condicional, ("convertida",)) for dias in range(58, 6, -6)]
    eventos += [(dias, condicional, ("ativa",)) for dias in (6, 5, 4)]  # vencidas
    eventos += [
        (dias, condicional, ("ativa", 4)) for dias in (3, 3, 2, 2, 2, 1, 1, 1, 0, 0, 0)
    ]
    formas = ("Vale-troca", "Pix", "Dinheiro", "Vale-troca", "Cartão")
    eventos += [
        (dias, devolucao, (formas[n % 5],))
        for n, dias in enumerate((90, 75, 61, 50, 42, *range(28, 1, -2)))
    ]
    eventos += [(35, usar_vale, ()), (3, venda_cancelada, ())]
    eventos += [
        (50, ajuste, ("saida", 1, "PEÇA COM DEFEITO")),
        (20, ajuste, ("entrada", 2, "SOBRA NO INVENTÁRIO")),
    ]
    for dias, acao, argumentos in sorted(eventos, key=lambda e: -e[0]):
        dia = hoje - timedelta(days=dias)
        antes = ultima_movimentacao()
        acao(dia, *argumentos)
        datar_estoque(antes, dia)

    # ---------- Recebimento das parcelas (algumas ficam vencidas) ----------
    parcelas = sql(
        "SELECT d.id, d.valor_parcela_centavos, d.data_vencimento, v.data_venda "
        "FROM duplicatas d JOIN vendas v ON v.id = d.venda_id "
        "WHERE d.status = 'aberto' AND date(d.data_vencimento) <= ? ORDER BY d.id",
        hoje + timedelta(days=3),
    )
    for duplicata_id, centavos, vencimento, _venda in parcelas:
        if sorteio.random() < 0.15:
            continue
        pago_em = date.fromisoformat(str(vencimento)[:10])
        pago_em += timedelta(days=sorteio.randint(-5, 3))
        Duplicata.marcar_como_paga(
            duplicata_id,
            centavos / 100,
            min(pago_em, hoje),
            sorteio.choice(("Pix", "Dinheiro", "Cartão")),
        )

    tabelas = (
        "clientes", "fornecedores", "produtos", "vendas", "condicionais", "pedidos",
        "duplicatas", "duplicatas_pagas", "devolucoes", "movimentacoes_estoque",
    )  # fmt: skip
    assert sql("PRAGMA integrity_check") == [("ok",)]
    assert sql("PRAGMA foreign_key_check") == []
    return {tabela: sql(f"SELECT COUNT(*) FROM {tabela}")[0][0] for tabela in tabelas}


if __name__ == "__main__":
    destino = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else PASTA_PADRAO
    for tabela, quantidade in gerar(destino).items():
        print(f"{tabela}: {quantidade}")
    print(f"Banco criado em {destino}")
