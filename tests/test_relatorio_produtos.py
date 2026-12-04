from datetime import datetime
from pathlib import Path

import pytest
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.data.models.produto import Produto
from mainerp.reports import print_produto
from mainerp.reports.print_produto import (
    DadosRelatorioProdutos,
    LinhaProduto,
    PrintProduto,
    buscar_dados_relatorio_produtos,
    desenhar_relatorio_produtos,
)


def _produto(
    id_: int, nome: str, custo: float, venda: float, estoque: int, ativo: bool = True
) -> Produto:
    return Produto(
        id=id_, nome=nome, preco_custo=custo, preco_venda=venda, estoque=estoque,
        ativo=ativo, cor="Azul" if id_ % 2 else "", tamanho="M",
        fornecedor_nome="Malharia" if id_ % 2 else "Nenhum",
    )  # fmt: skip


PRODUTOS = [
    _produto(1, "Zíper", 1.10, 3.00, 10),
    _produto(2, "Óculos", 0.0, 50.00, 3),  # custo zero: valor em estoque zero
    _produto(3, "agulha", 0.35, 1.00, 0),
    _produto(4, "Botão", 0.20, 0.50, 7, ativo=False),
    _produto(5, "Écharpe", 19.99, 49.90, 0, ativo=False),
]


@pytest.fixture
def modelo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        print_produto.Produto, "buscar_todos", lambda apenas_ativos=True: PRODUTOS
    )


@pytest.fixture
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


def _textos(caminho: Path) -> list[str]:
    documento = QPdfDocument(None)
    assert documento.load(str(caminho)) == QPdfDocument.Error.None_
    textos = [documento.getAllText(p).text() for p in range(documento.pageCount())]
    documento.close()
    return textos


def _filtros(estoque: str, status: str, ordem: str, direcao: str) -> dict[str, str]:
    return {
        "filtro_estoque": estoque,
        "filtro_status": status,
        "ordenar_por": ordem,
        "direcao": direcao,
    }


def test_padrao_ativos_por_codigo_decrescente(modelo: None) -> None:
    dados = buscar_dados_relatorio_produtos(None)

    assert dados.produtos == (
        LinhaProduto(3, "agulha", "Azul", "M", 35, 100, 0, "Malharia", "Ativo", 0),
        LinhaProduto(2, "Óculos", "", "M", 0, 5000, 3, "Nenhum", "Ativo", 0),
        LinhaProduto(1, "Zíper", "Azul", "M", 110, 300, 10, "Malharia", "Ativo", 1100),
    )
    assert (dados.situacao, dados.estoque, dados.ordem) == (
        "Ativos",
        "Todos",
        "Código (decrescente)",
    )
    assert (dados.quantidade, dados.pecas, dados.valor_estoque_centavos) == (
        3,
        13,
        1100,
    )


@pytest.mark.parametrize(
    ("estoque", "status", "codigos"),
    [
        ("com_estoque", "ambos", [1, 2, 4]),
        ("sem_estoque", "ambos", [3, 5]),
        ("ambos", "inativos", [4, 5]),
        ("sem_estoque", "inativos", [5]),
        ("ambos", "ambos", [1, 2, 3, 4, 5]),
    ],
)
def test_filtros_de_estoque_e_situacao(
    modelo: None, estoque: str, status: str, codigos: list[int]
) -> None:
    dados = buscar_dados_relatorio_produtos(_filtros(estoque, status, "id", "asc"))
    assert [p.codigo for p in dados.produtos] == codigos


def test_ordem_por_nome_ignora_acentos_e_maiusculas(modelo: None) -> None:
    dados = buscar_dados_relatorio_produtos(_filtros("ambos", "ambos", "nome", "asc"))
    assert [p.nome for p in dados.produtos] == [
        "agulha",
        "Botão",
        "Écharpe",
        "Óculos",
        "Zíper",
    ]
    assert dados.ordem == "Nome (crescente)"


def test_ordem_por_preco_e_ordem_invalida(modelo: None) -> None:
    custo = buscar_dados_relatorio_produtos(
        _filtros("ambos", "ambos", "preco_custo", "desc")
    )
    assert [p.codigo for p in custo.produtos] == [5, 1, 3, 4, 2]
    invalida = buscar_dados_relatorio_produtos(_filtros("ambos", "ativos", "x", "asc"))
    assert [p.codigo for p in invalida.produtos] == [3, 2, 1]


def test_sem_produtos_gera_pdf_vazio(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, app: QApplication
) -> None:
    """Antes, sem produtos nos filtros, o relatório não era gerado."""
    monkeypatch.setattr(
        print_produto.Produto, "buscar_todos", lambda apenas_ativos=True: PRODUTOS[:1]
    )
    monkeypatch.setattr(print_produto.Empresa, "buscar", lambda: None)
    filtros = _filtros("sem_estoque", "inativos", "id", "desc")

    arquivo = PrintProduto.gerar_relatorio_com_filtros(filtros, str(tmp_path))

    assert arquivo is not None
    texto = _textos(Path(arquivo))[0]
    assert "Nenhum produto encontrado para os filtros aplicados." in texto


def test_desenho_no_padrao(tmp_path: Path, app: QApplication) -> None:
    produtos = tuple(
        LinhaProduto(
            n, f"Produto {n}", "Vermelho-escuro", "GG", 1050, 2990, 4,
            "Malharia Vale do Itajaí Indústria e Comércio de Roupas Ltda",
            "Ativo", 4200,
        )
        for n in range(70, 0, -1)
    )  # fmt: skip
    dados = DadosRelatorioProdutos("Todos", "Ativos", "Código (decrescente)", produtos)
    caminho = desenhar_relatorio_produtos(
        dados, tmp_path / "produtos.pdf", None, datetime(2026, 12, 3, 9, 30)
    )

    textos = _textos(caminho)
    assert len(textos) >= 2
    assert all("Relatório de produtos" in texto for texto in textos)
    assert all(f"Página {i} de {len(textos)}" in t for i, t in enumerate(textos, 1))
    assert "R$ 10,50" in textos[0] and "R$ 29,90" in textos[0]
    assert "Lucro" not in "".join(textos)
    ultima = textos[-1]
    assert "R$ 2.940,00" in ultima  # 70 x R$ 42,00
    assert "280" in ultima  # peças


def test_desenho_sem_produtos(tmp_path: Path, app: QApplication) -> None:
    dados = DadosRelatorioProdutos(
        "Com estoque", "Inativos", "Código (decrescente)", ()
    )
    texto = _textos(desenhar_relatorio_produtos(dados, tmp_path / "v.pdf"))[0]
    assert "Nenhum produto encontrado para os filtros aplicados." in texto
    assert "Inativos · com estoque" in texto
