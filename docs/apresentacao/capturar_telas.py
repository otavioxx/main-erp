"""Captura as telas do Pluma com o banco fictício, para o README.

Na raiz do projeto, depois de ``gerar_banco_demo.py``:

    python docs/apresentacao/capturar_telas.py [pasta do banco]

Grava os PNGs em ``docs/apresentacao/telas``. As janelas aparecem na tela por
alguns segundos. Só aceita o banco da demonstração (empresa LOJA MODELO), para
dados reais nunca irem parar nas imagens publicadas.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
TELAS = Path(__file__).resolve().parent / "telas"
LARGURA, ALTURA = 1366, 768


def _conferir_banco(pasta: Path) -> None:
    banco = pasta / "erp.db"
    if not banco.is_file():
        raise SystemExit(f"Não há banco em {pasta}. Rode gerar_banco_demo.py antes.")
    conexao = sqlite3.connect(banco)
    try:
        empresas = conexao.execute("SELECT nome FROM empresa").fetchall()
    finally:
        conexao.close()
    if empresas != [("LOJA MODELO",)]:
        raise SystemExit("Este não é o banco da demonstração; nada foi capturado.")


def capturar(pasta: Path) -> None:
    _conferir_banco(pasta)
    os.environ["MAINERP_DATA"] = str(pasta)
    sys.path.insert(0, str(RAIZ))

    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication, QWidget

    from mainerp.core import paths
    from mainerp.data.models.cliente import Cliente
    from mainerp.data.models.movimentacao_estoque import MovimentacaoEstoque
    from mainerp.data.models.produto import Produto
    from mainerp.reports.print_relat_venda import PrintRelatVenda
    from mainerp.ui.dialogs.produto_dialog import ProdutoDialog
    from mainerp.ui.dialogs.venda_dialog import ProdutoVendaDialog
    from mainerp.ui.dialogs.visualizador_pdf import VisualizadorPdf
    from mainerp.ui.styles import aplicar_tema
    from mainerp.ui.views.main_window import MainWindow

    paths.preparar_ambiente()
    hoje = date.today()
    app = QApplication([])
    TELAS.mkdir(exist_ok=True)

    def esperar(milissegundos: int) -> None:
        QTest.qWait(milissegundos)  # type: ignore[reportCallIssue]

    def salvar(widget: QWidget, nome: str) -> None:
        esperar(300)
        imagem = widget.grab().toImage()
        assert imagem.save(str(TELAS / f"{nome}.png"), "PNG", 0)
        print(nome, imagem.width(), imagem.height())

    def ajustar(widget: QWidget, largura: int = LARGURA, altura: int = ALTURA) -> None:
        widget.showNormal()
        widget.resize(largura, altura)

    for tema in ("light", "dark"):
        aplicar_tema(app, tema)
        janela = MainWindow()
        ajustar(janela)
        # Espera o backup automático, que aparece na barra de status.
        esperar(1000)
        while janela.backup_automatico.em_execucao:
            esperar(200)
        telas = {
            "vendas": janela.venda_view,
            "condicionais": janela.condicional_view,
            "pedidos": janela.pedido_view,
            "recebimentos": janela.recebimento_view,
            "devolucoes": janela.devolucao_view,
            "clientes": janela.cliente_view,
            "produtos": janela.produto_view,
            "fornecedores": janela.fornecedor_view,
            "configuracoes": janela.config_view,
        }
        if tema == "dark":
            telas = {"vendas-escuro": janela.venda_view}
        for nome, tela in telas.items():
            janela.nav_buttons[janela.stacked_widget.indexOf(tela)].click()
            salvar(janela, nome)

        if tema == "light":
            venda = ProdutoVendaDialog(janela)
            ajustar(venda)
            cliente = Cliente.buscar_por_id(1)
            assert cliente is not None
            venda._definir_cliente(cliente)
            com_estoque = [p for p in Produto.buscar_todos() if p.estoque >= 5]
            for produto, quantidade in zip(
                com_estoque[::5], (1, 2, 1, 1, 1, 2, 1), strict=False
            ):
                venda._adicionar_produto(produto, quantidade)
            salvar(venda, "nova-venda")
            venda._modificacoes_nao_salvas = False
            venda.close()

            com_historico = max(
                Produto.buscar_todos(),
                key=lambda p: len(MovimentacaoEstoque.listar(p.id)),
            )
            cadastro = ProdutoDialog(com_historico, janela)
            cadastro.show()
            salvar(cadastro, "produto")
            cadastro.abas.setCurrentIndex(1)
            salvar(cadastro, "produto-movimentacoes")
            cadastro.reject()

            pdf = PrintRelatVenda.gerar_relatorio_por_periodo(
                f"{hoje - timedelta(days=30):%d/%m/%Y}", f"{hoje:%d/%m/%Y}"
            )
            assert pdf is not None
            visualizador = VisualizadorPdf(str(pdf), "Relatório de vendas", janela)
            ajustar(visualizador)
            visualizador.show()
            esperar(1500)
            salvar(visualizador, "relatorio-pdf")
            visualizador.close()
        janela.backup_automatico.parar()
        janela.hide()


if __name__ == "__main__":
    destino = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else RAIZ / "dist/demo"
    capturar(destino)
