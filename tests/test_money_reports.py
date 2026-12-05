from contextlib import closing, nullcontext
from datetime import date
from pathlib import Path

import pytest
from test_database_migrations import DatabaseEsquema3, remover_colunas_reais_em_memoria

from mainerp.data import database_utils
from mainerp.data.models import base_model
from mainerp.data.models import cliente as cliente_model
from mainerp.data.models import condicional as condicional_model
from mainerp.data.models import devolucao as devolucao_model
from mainerp.data.models import duplicata as duplicata_model
from mainerp.data.models import empresa as empresa_model
from mainerp.data.models import pedido as pedido_model
from mainerp.data.models import vale_troca as vale_troca_model
from mainerp.domain.utils.venda_utils import VendaUtils
from mainerp.reports import (
    print_condicional,
    print_pedido,
    print_relat_condicional,
    print_relat_pedido,
    print_relat_recebimento,
    print_relat_venda,
    print_venda,
)


@pytest.fixture
def database(tmp_path, monkeypatch):
    database = DatabaseEsquema3(str(tmp_path / "money-reports.db"))
    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    monkeypatch.setattr(base_model, "obter_database", lambda: database)
    monkeypatch.setattr(empresa_model, "obter_database", lambda: database)
    monkeypatch.setattr(cliente_model, "obter_database", lambda: database)
    monkeypatch.setattr(pedido_model, "obter_database", lambda: database)
    monkeypatch.setattr(condicional_model, "obter_database", lambda: database)
    monkeypatch.setattr(duplicata_model, "obter_database", lambda: database)
    monkeypatch.setattr(devolucao_model, "obter_database", lambda: database)
    monkeypatch.setattr(vale_troca_model, "obter_database", lambda: database)

    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (1, 'Cliente')")
        cursor.execute("INSERT INTO fornecedores (id, nome) VALUES (1, 'Fornecedor')")
        cursor.execute(
            """
            INSERT INTO produtos
                (id, nome, preco_custo, preco_venda, cor, tamanho, referencia)
            VALUES (1, 'Produto', 3.21, 4.32, 'Azul', 'M', 'REF-1')
            """
        )
        cursor.execute(
            """
            INSERT INTO vendas
                (id, cliente_id, data_venda, total, desconto, forma_pagamento, status)
            VALUES (1, 1, '2026-03-01', 10.02, 0.34, 'Pix', 'concluida')
            """
        )
        cursor.execute(
            """
            INSERT INTO itens_venda
                (venda_id, produto_id, quantidade, preco_unitario, desconto)
            VALUES (1, 1, 2, 5.01, 0)
            """
        )
        cursor.execute(
            """
            INSERT INTO duplicatas
                (venda_id, cliente_id, numero_parcela, valor_parcela, data_vencimento)
            VALUES (1, 1, 1, 5.01, '2026-04-01')
            """
        )
        cursor.execute(
            """
            INSERT INTO duplicatas_pagas
                (venda_id, cliente_id, numero_parcela, valor_original,
                 valor_recebido, data_vencimento, data_pagamento, forma_pagamento)
            VALUES (1, 1, 2, 5.01, 5.02, '2026-04-01', '2026-04-02', 'Pix')
            """
        )
        cursor.execute(
            """
            INSERT INTO pedidos
                (id, fornecedor_id, data_pedido, valor_total, valor_frete, desconto)
            VALUES (1, 1, '2026-03-01', 8.64, 1.23, 0.45)
            """
        )
        cursor.execute(
            """
            INSERT INTO itens_pedido
                (pedido_id, produto_id, quantidade, preco_custo, preco_venda, subtotal)
            VALUES (1, 1, 2, 3.21, 4.32, 6.42)
            """
        )
        cursor.execute(
            """
            INSERT INTO condicionais
                (id, cliente_id, data_condicional, desconto)
            VALUES (1, 1, '2026-03-01', 0.12)
            """
        )
        cursor.execute(
            """
            INSERT INTO itens_condicional
                (condicional_id, produto_id, quantidade, preco_unitario)
            VALUES (1, 1, 3, 2.14)
            """
        )

    yield database
    database.close_connection()


def test_relatorios_leem_centavos_e_preservam_valores_em_reais(database, tmp_path):
    comprovante_pedido = print_pedido.buscar_dados_comprovante_pedido(1)
    pedido = print_relat_pedido.buscar_dados_relatorio_pedidos(None, None).pedidos[0]
    dados_condicional = print_relat_condicional.buscar_dados_relatorio_condicionais(
        "01/03/2026", "01/03/2026"
    ).condicionais[0]
    comprovante_condicional = print_condicional.buscar_dados_comprovante_condicional(1)

    assert comprovante_pedido is not None
    item_pedido = comprovante_pedido.itens[0]
    assert (item_pedido.preco_centavos, item_pedido.subtotal_centavos) == (321, 642)
    assert comprovante_pedido.total_centavos == 864
    assert (pedido.total_centavos, pedido.frete_centavos) == (864, 123)
    assert pedido.desconto_centavos == 45
    assert dados_condicional.itens == 1
    assert dados_condicional.total_centavos == 630  # 3 x 2,14 - 0,12
    assert comprovante_condicional is not None
    assert comprovante_condicional.itens[0].preco_centavos == 214
    assert comprovante_condicional.total_centavos == 630  # com o desconto

    recebimentos = print_relat_recebimento.buscar_dados_relatorio_recebimentos(
        None, None, "Todas", hoje=date(2026, 4, 1)
    )
    assert [p.valor_centavos for p in recebimentos.parcelas] == [501, 501]
    assert (recebimentos.aberto_centavos, recebimentos.recebido_centavos) == (501, 502)
    assert [p.parcela for p in recebimentos.parcelas] == ["1/2", "2/2"]

    arquivo = print_relat_recebimento.PrintRelatRecebimento.gerar_relatorio(
        None, None, "Todas", pasta_destino=str(tmp_path)
    )
    assert arquivo is not None and Path(arquivo).exists()


@pytest.mark.parametrize("sem_real", [False, True], ids=["esquema-3", "esquema-4"])
def test_listagem_filtros_e_pdfs_de_venda(database, monkeypatch, tmp_path, sem_real):
    hoje = date.today()
    with database.transacao() as cursor:
        cursor.execute("INSERT INTO clientes (id, nome) VALUES (2, 'Outro')")
        cursor.execute(
            "UPDATE vendas SET data_venda = ?, total_centavos = 1234, "
            "desconto_centavos = 56 WHERE id = 1",
            (hoje.isoformat(),),
        )
        cursor.execute(
            "INSERT INTO vendas (id, cliente_id, data_venda, total, forma_pagamento) "
            "VALUES (2, 2, ?, 99.99, 'Dinheiro'), (3, 1, '2000-01-01', 42, 'Pix')",
            (hoje.isoformat(),),
        )

    monkeypatch.setattr(database_utils, "obter_database", lambda: database)
    # Esquema 3 não tem vale-troca nem devoluções; o comprovante só lê os centavos.
    monkeypatch.setattr(
        vale_troca_model.ValeTroca, "pago_ao_registrar_venda", lambda _: 0
    )
    monkeypatch.setattr(devolucao_model.Devolucao, "listar_da_venda", lambda _: [])
    monkeypatch.setattr(
        devolucao_model.Devolucao, "total_devolvido_por_venda", lambda: {}
    )
    conexao = (
        closing(remover_colunas_reais_em_memoria(database.get_connection()))
        if sem_real
        else nullcontext()
    )
    with conexao as copia, monkeypatch.context() as ajustes:
        if copia is not None:
            ajustes.setattr(database, "get_connection", lambda: copia)
        hoje_br = hoje.strftime("%d/%m/%Y")
        assert [v[0] for v in VendaUtils.filtrar_vendas(hoje_br, hoje_br)] == [2, 1]
        assert VendaUtils.filtrar_vendas(hoje_br, hoje_br, 1) == [
            (
                1,
                1,
                hoje.isoformat(),
                12.34,
                "Pix",
                "concluida",
                1,
                0.56,
                0.0,
                0.0,
                "",
                1234,
                56,
                0,
                0,
                "Cliente",
            )
        ]
        comprovante = print_venda.buscar_dados_comprovante_venda(1)
        assert comprovante is not None
        assert comprovante.itens[0].preco_centavos == 501
        assert comprovante.total_centavos == 946  # 2 x 5,01 - 0,56
        relatorio = print_relat_venda.PrintRelatVenda
        dados = print_relat_venda.buscar_dados_relatorio_vendas(hoje_br, hoje_br, 1)
        assert dados.vendas == (
            print_relat_venda.LinhaVenda(1, hoje_br, "Cliente", "Pix", 1, 56, 1234),
        )
        assert dados.cliente == "Cliente"
        pdfs = (
            relatorio.gerar_relatorio_por_periodo(
                hoje_br, hoje_br, 1, "concluida", "Pix", str(tmp_path)
            ),
            print_venda.PrintVenda.gerar_comprovante(1, str(tmp_path)),
        )
        for pdf in pdfs:
            assert pdf is not None
            assert Path(pdf).read_bytes().startswith(b"%PDF-")
