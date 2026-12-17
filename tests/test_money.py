from decimal import Decimal

import pytest

from mainerp.data.money import (
    de_centavos,
    para_centavos,
    para_centavos_localizado,
)
from mainerp.domain.utils.helpers import (
    aplicar_desconto_total,
    calcular_subtotal,
    formatar_moeda,
)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (0, 0),
        (1.25, 125),
        (0.1 + 0.2, 30),
        ("1.005", 101),
        ("-1.005", -101),
        (Decimal("12.34"), 1234),
        (None, 0),
    ],
)
def test_para_centavos_arredonda_e_converte_valores(valor, esperado):
    assert para_centavos(valor) == esperado


def test_de_centavos_retorna_decimal_exato():
    assert de_centavos(1234) == Decimal("12.34")
    assert de_centavos(-101) == Decimal("-1.01")


def test_para_centavos_rejeita_valor_invalido():
    with pytest.raises(ValueError, match="Valor monetário inválido"):
        para_centavos("não é dinheiro")


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("12,34", 1234),
        ("12.34", 1234),
        ("1.234,56", 123456),
        ("1,234.56", 123456),
        ("R$ 1.234,56", 123456),
        ("-1.234,56", -123456),
        ("1234", 123400),
    ],
)
def test_para_centavos_localizado_aceita_mascaras_comuns(texto, esperado):
    assert para_centavos_localizado(texto) == esperado


@pytest.mark.parametrize("texto", ["", "R$", "1.23,45", "1,23.45.67", "abc"])
def test_para_centavos_localizado_rejeita_texto_invalido(texto):
    with pytest.raises(ValueError, match="Valor monetário inválido"):
        para_centavos_localizado(texto)


def test_helpers_de_itens_calculam_subtotal_e_desconto_em_centavos():
    assert calcular_subtotal(1.005, 2) == 2.02
    assert aplicar_desconto_total(2.02, 0.01) == 2.01
    assert aplicar_desconto_total(2.02, 3) == 0


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (0, "R$ 0,00"),
        (5.5, "R$ 5,50"),
        (2821.9, "R$ 2.821,90"),
        (1234567.891, "R$ 1.234.567,89"),
        (-25, "R$ -25,00"),
        (-1500, "R$ -1.500,00"),
    ],
)
def test_formatar_moeda_usa_separador_de_milhar(valor: float, esperado: str) -> None:
    assert formatar_moeda(valor) == esperado


def test_formatar_moeda_arredonda_meio_centavo_pelo_float() -> None:
    """Caracterização (F-003): o float 2.675 é 2.67499..., e a tela mostra 2,67."""
    assert formatar_moeda(2.675) == "R$ 2,67"
