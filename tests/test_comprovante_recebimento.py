from datetime import date, datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.core.exceptions import ErroERP
from mainerp.data.database import Database
from mainerp.data.models.duplicata import Duplicata
from mainerp.reports.print_comprovante_recebimento import (
    DadosComprovanteRecebimento,
    PrintComprovanteRecebimento,
    buscar_dados_comprovante_recebimento,
    desenhar_comprovante_recebimento,
)
from mainerp.ui.views.recebimento_view_actions import _RecebimentoViewActions

PAGAMENTO = date(2026, 12, 3)


@pytest.fixture
def banco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    banco = Database(str(tmp_path / "recebimentos.db"))
    for alvo in (
        "mainerp.data.models.duplicata.obter_database",
        "mainerp.data.models.empresa.obter_database",
    ):
        monkeypatch.setattr(alvo, lambda: banco)
    with banco.transacao() as cursor:
        cursor.execute(
            "INSERT INTO clientes (id, nome, cpf_cnpj, endereco) "
            "VALUES (7, 'Maria Souza', '123.456.789-00', 'Rua A, 10')"
        )
        cursor.execute(
            "INSERT INTO vendas (id, cliente_id, total_centavos, data_venda) "
            "VALUES (42, 7, 30000, '2026-11-01')"
        )
        cursor.executemany(
            "INSERT INTO duplicatas (id, venda_id, cliente_id, numero_parcela, "
            "valor_parcela_centavos, data_vencimento, status) "
            "VALUES (?, 42, 7, ?, 10000, ?, 'aberto')",
            [(1, 1, "2026-12-01"), (2, 2, "2026-12-31"), (3, 3, "2027-01-30")],
        )
    yield banco
    banco.close_connection()


@pytest.fixture
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


def _texto(caminho: Path) -> str:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    texto = "".join(
        documento.getAllText(p).text() for p in range(documento.pageCount())
    )
    documento.close()
    return texto


def test_pagamento_normal_mostra_o_saldo_da_venda(banco: Database) -> None:
    pagamento_id = Duplicata.marcar_como_paga(1, 100.0, PAGAMENTO, "Pix")

    dados = buscar_dados_comprovante_recebimento(pagamento_id)

    assert dados == DadosComprovanteRecebimento(
        numero=pagamento_id, venda=42, data_venda="01/11/2026", cliente="Maria Souza",
        cpf_cnpj="123.456.789-00", endereco="Rua A, 10", parcela=1,
        vencimento="01/12/2026", pagamento="03/12/2026", forma="Pix",
        valor_parcela_centavos=10000, recebido_centavos=10000,
        saldo_aberto_centavos=20000,
    )  # fmt: skip


def test_tela_recebe_e_devolve_o_numero_do_pagamento(banco: Database) -> None:
    duplicata = (2, 7, 42, 2, 100.0, "2026-12-31")

    pagamento_id = _RecebimentoViewActions()._processar_recebimento_com_retorno(
        duplicata, 100.0, PAGAMENTO, "Pix"
    )

    dados = buscar_dados_comprovante_recebimento(pagamento_id)
    assert dados is not None
    assert (dados.parcela, dados.recebido_centavos) == (2, 10000)


def test_excedente_mostra_o_valor_informado(banco: Database) -> None:
    """O excedente quita a parcela 2 e fica registrado nela; o comprovante mostra o
    valor que o cliente pagou."""
    pagamento_id = Duplicata.marcar_como_paga(1, 250.0, PAGAMENTO, "Dinheiro")

    registrado = buscar_dados_comprovante_recebimento(pagamento_id)
    informado = buscar_dados_comprovante_recebimento(pagamento_id, 25000)

    assert registrado is not None and informado is not None
    assert registrado.recebido_centavos == 15000
    assert informado.recebido_centavos == 25000
    assert informado.saldo_aberto_centavos == 5000


def test_pagamento_parcial_e_pdf(
    banco: Database, tmp_path: Path, app: QApplication
) -> None:
    pagamento_id = Duplicata.marcar_como_paga(1, 40.0, PAGAMENTO, "Pix")

    arquivo = PrintComprovanteRecebimento.gerar_comprovante(
        pagamento_id, 4000, str(tmp_path)
    )

    assert Path(arquivo).name.startswith(f"comprovante_recebimento_{pagamento_id}_")
    texto = _texto(Path(arquivo))
    for trecho in (
        "Comprovante de recebimento",
        f"Nº {pagamento_id}",
        "Maria Souza",
        "Valor da parcela R$ 100,00",
        "Valor recebido R$ 40,00",
        "Saldo em aberto da venda R$ 260,00",
    ):
        assert trecho in texto


def test_pagamento_inexistente_continua_com_erro_erp(
    banco: Database, tmp_path: Path
) -> None:
    assert buscar_dados_comprovante_recebimento(999) is None
    with pytest.raises(ErroERP, match="Pagamento não encontrado."):
        PrintComprovanteRecebimento.gerar_comprovante(999, None, str(tmp_path))


def test_desenho_sem_dados_do_cliente(tmp_path: Path, app: QApplication) -> None:
    dados = DadosComprovanteRecebimento(
        numero=5, venda=42, data_venda="", cliente="Não informado",
        cpf_cnpj="Não informado", endereco="Não informado", parcela=2,
        vencimento="", pagamento="03/12/2026", forma="Não informada",
        valor_parcela_centavos=10000, recebido_centavos=10000,
        saldo_aberto_centavos=0,
    )  # fmt: skip

    texto = _texto(
        desenhar_comprovante_recebimento(
            dados, tmp_path / "r.pdf", None, datetime(2026, 12, 3, 9, 30)
        )
    )

    assert "Não informada" in texto
    assert "Saldo em aberto da venda R$ 0,00" in texto
