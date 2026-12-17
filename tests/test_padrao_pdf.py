import io
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from auxiliares import textos_pdf
from PIL import Image
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import QApplication

from mainerp.data.money import moeda_centavos
from mainerp.domain.utils.helpers import formatar_data, formatar_moeda
from mainerp.reports import padrao_pdf
from mainerp.reports.padrao_pdf import ModeloPdf, data_br


@pytest.fixture
def sem_fontes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Simula a pasta de fontes ausente; restaura o cache das fontes no fim."""
    padrao_pdf.fontes.cache_clear()
    monkeypatch.setattr(padrao_pdf, "PASTA_FONTES", tmp_path / "inexistente")
    yield
    padrao_pdf.fontes.cache_clear()


def _logo(largura: int, altura: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (largura, altura), "navy").save(buffer, format="PNG")
    return buffer.getvalue()


def _empresa(**extra: object) -> SimpleNamespace:
    dados: dict[str, object] = {
        "nome": "Loja Exemplo Ltda",
        "cnpj": "12.345.678/0001-90",
        "endereco": "Rua das Flores, 100 - Centro - Santos/SP - CEP 11010-000",
        "telefone": "(13) 3333-4444",
        "email": "contato@exemplo.com",
        "logo": _logo(300, 100),
    }
    dados.update(extra)
    return SimpleNamespace(**dados)


@pytest.mark.parametrize(
    ("centavos", "esperado"),
    [
        (0, "R$ 0,00"),
        (5, "R$ 0,05"),
        (99, "R$ 0,99"),
        (123456, "R$ 1.234,56"),
        (100000000, "R$ 1.000.000,00"),
        (-2500, "-R$ 25,00"),
    ],
)
def test_moeda_no_formato_brasileiro(centavos: int, esperado: str) -> None:
    assert moeda_centavos(centavos) == esperado


def test_moeda_aceita_decimal_float_texto_e_none() -> None:
    assert formatar_moeda(Decimal("3411.8")) == "R$ 3.411,80"
    assert formatar_moeda(4234.56) == "R$ 4.234,56"
    assert formatar_moeda("10.005") == "R$ 10,01"
    assert formatar_moeda(None) == "R$ 0,00"


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("2026-11-20", "20/11/2026"),
        ("2026-11-20 14:30:00", "20/11/2026"),
        (date(2026, 1, 2), "02/01/2026"),
        (datetime(2026, 1, 2, 3, 4), "02/01/2026"),
        ("20/11/2026", "20/11/2026"),
        ("", ""),
        (None, ""),
    ],
)
def test_data_br(valor: object, esperado: str) -> None:
    assert data_br(valor) == esperado


def test_registra_a_source_sans() -> None:
    assert padrao_pdf.fontes() == ("SourceSans3", "SourceSans3-Bold")


def test_sem_arquivos_de_fonte_usa_helvetica(
    sem_fontes: None, tmp_path: Path, app: QApplication
) -> None:
    assert padrao_pdf.fontes() == padrao_pdf.FONTES_RESERVA
    caminho = ModeloPdf("Comprovante de venda", "Nº 1").gerar(
        tmp_path / "reserva.pdf", ModeloPdf("x").campos("Dados", [("Cliente", "Ana")])
    )
    assert len(textos_pdf(caminho)) == 1


def test_documento_completo_com_paginacao(tmp_path: Path, app: QApplication) -> None:
    modelo = ModeloPdf(
        "Relatório de vendas",
        "01/11/2026 a 30/11/2026",
        empresa=_empresa(),
        emitido_em=datetime(2026, 12, 3, 12, 1),
    )
    linhas = [
        [str(i), "Cliente <com> & símbolos", moeda_centavos(i * 1000)]
        for i in range(120)
    ]
    caminho = modelo.gerar(
        tmp_path / "sub" / "relatorio.pdf",
        modelo.campos(
            "Filtros", [("Período", "01/11/2026 a 30/11/2026"), ("Cliente", "Todos")]
        ),
        modelo.tabela(
            "Vendas",
            ["Nº", "Cliente", "Total"],
            linhas,
            [10, 60, 25],
            direita=(0, 2),
            total=["", "Total", moeda_centavos(7_140_000)],
        ),
        modelo.totais(
            "Totais", [("Quantidade", "120"), ("Valor total", "R$ 71.400,00")]
        ),
        modelo.texto("Observações", "Linha 1\nLinha 2"),
    )

    textos = textos_pdf(caminho)
    paginas = len(textos)
    assert paginas >= 3
    for numero, texto in enumerate(textos, start=1):
        assert "LOJA EXEMPLO LTDA" in texto
        assert "Relatório de vendas" in texto
        assert f"Página {numero} de {paginas}" in texto
        assert "Emitido em 03/12/2026, 12:01" in texto
        assert "Nº" in texto and "Cliente" in texto  # cabeçalho das colunas repetido
        assert "VENDAS" in texto
    tudo = "\n".join(textos)
    assert "Cliente <com> & símbolos" in tudo
    assert "R$ 71.400,00" in tudo
    assert "Linha 2" in tudo
    conteudo = caminho.read_bytes()
    assert b"SourceSans3" in conteudo


def test_retrato_por_padrao_e_paisagem_opcional(
    tmp_path: Path, app: QApplication
) -> None:
    retrato = ModeloPdf("Comprovante")
    paisagem = ModeloPdf("Relatório", paisagem=True)
    assert retrato.tamanho_pagina[0] < retrato.tamanho_pagina[1]
    assert paisagem.tamanho_pagina[0] > paisagem.tamanho_pagina[1]
    assert paisagem.largura > retrato.largura
    caminho = paisagem.gerar(tmp_path / "p.pdf", paisagem.campos("Dados", [("A", "B")]))
    documento = QPdfDocument(None)
    documento.load(str(caminho))
    tamanho = documento.pagePointSize(0)
    assert tamanho.width() > tamanho.height()
    documento.close()


def test_conteudo_no_pe_da_pagina_nao_gera_pagina_em_branco(
    tmp_path: Path, app: QApplication
) -> None:
    # Com alguma quantidade de linhas, a última seção termina no pé da página;
    # nenhuma quantidade pode deixar a última página só com cabeçalho e rodapé.
    for quantidade in range(20, 70):
        modelo = ModeloPdf("Relatório de vendas")
        caminho = modelo.gerar(
            tmp_path / f"vendas_{quantidade}.pdf",
            modelo.tabela(
                "Vendas",
                ["Nº", "Total"],
                [[str(i), "R$ 1,00"] for i in range(quantidade)],
                [10, 25],
            ),
            modelo.totais("Totais", [("Quantidade", str(quantidade))]),
        )
        assert "TOTAIS" in textos_pdf(caminho)[-1], quantidade


def test_tabela_vazia_mostra_aviso(tmp_path: Path, app: QApplication) -> None:
    modelo = ModeloPdf("Relatório de pedidos")
    caminho = modelo.gerar(
        tmp_path / "vazio.pdf",
        modelo.tabela("Pedidos", ["Nº", "Fornecedor"], [], [10, 50]),
    )
    assert "Nenhum registro." in textos_pdf(caminho)[0]


@pytest.mark.parametrize(
    "empresa",
    [
        None,
        _empresa(logo=None, cnpj="", email=""),
        _empresa(logo=b"isto nao e uma imagem"),
        _empresa(
            logo=_logo(40, 400), nome="Nome muito comprido " * 8, endereco="Rua " * 60
        ),
    ],
    ids=["sem-empresa", "sem-logo", "logo-invalido", "textos-longos"],
)
def test_cabecalho_tolera_dados_ausentes_ou_extremos(
    empresa: SimpleNamespace | None, tmp_path: Path, app: QApplication
) -> None:
    modelo = ModeloPdf(
        "Comprovante de condicional com título bem longo", "Nº 9", empresa=empresa
    )
    caminho = modelo.gerar(
        tmp_path / "c.pdf", modelo.campos("Dados", [("Cliente", "Ana")])
    )
    textos = textos_pdf(caminho)
    paginas = len(textos)
    assert paginas == 1
    assert "Página 1 de 1" in textos[0]


@pytest.mark.parametrize(
    "valor",
    [
        "2026-11-20",
        date(2026, 1, 2),
        datetime(2026, 1, 2, 3, 4),
        "20/11/2026",
        "abc",
        "",
        None,
    ],
)
def test_formatar_data_e_data_br_concordam(valor: object) -> None:
    """Caracterização (F-011): a tela e o PDF mostram a mesma data."""
    assert formatar_data(valor) == data_br(valor)


def test_formatar_data_nao_converte_texto_com_hora() -> None:
    """Caracterização (F-011): texto com hora volta como veio na tela."""
    assert formatar_data("2026-11-20 14:30:00") == "2026-11-20 14:30:00"
