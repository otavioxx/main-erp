import pytest

from mainerp.domain.utils.devolucao_utils import (
    AjusteParcela,
    calcular_abatimento_e_ressarcimento,
    planejar_abatimento,
    ratear_desconto,
    valor_devolucao,
)


@pytest.mark.parametrize(
    ("subtotais", "desconto", "esperado"),
    [
        ([10000, 20000], 3000, [1000, 2000]),
        ([10000, 20000], 0, [0, 0]),
        ([10000, 20000], 30000, [10000, 20000]),
        ([100, 100, 100], 1, [0, 0, 1]),
        ([100, 100, 100], 2, [0, 1, 1]),
        ([3, 3, 3, 1], 2, [0, 1, 1, 0]),
        ([0, 500], 100, [0, 100]),
    ],
)
def test_ratear_desconto_proporcional_sem_perder_centavos(
    subtotais, desconto, esperado
):
    partes = ratear_desconto(subtotais, desconto)

    assert partes == esperado
    assert sum(partes) == desconto
    assert all(
        0 <= parte <= subtotal
        for parte, subtotal in zip(partes, subtotais, strict=True)
    )


def test_ratear_desconto_nunca_excede_o_subtotal_de_um_item():
    subtotais = [999, 1, 1, 1, 1, 7]
    for desconto in range(sum(subtotais) + 1):
        partes = ratear_desconto(subtotais, desconto)
        assert sum(partes) == desconto
        assert all(
            0 <= parte <= subtotal
            for parte, subtotal in zip(partes, subtotais, strict=True)
        )


@pytest.mark.parametrize(
    ("subtotais", "desconto"),
    [([100], 101), ([100], -1), ([-1, 100], 10)],
)
def test_ratear_desconto_recusa_valores_invalidos(subtotais, desconto):
    with pytest.raises(ValueError):
        ratear_desconto(subtotais, desconto)


def test_devolucoes_parciais_somam_o_valor_liquido_da_linha():
    valores = [valor_devolucao(1000, 3, devolvidas, 1) for devolvidas in range(3)]

    assert valores == [333, 334, 333]
    assert sum(valores) == 1000
    assert valor_devolucao(1000, 3, 0, 3) == 1000
    assert valor_devolucao(1000, 3, 1, 2) == 667


@pytest.mark.parametrize(
    ("vendida", "devolvida", "quantidade"),
    [(0, 0, 1), (3, 0, 0), (3, 0, -1), (3, 2, 2), (3, -1, 1)],
)
def test_valor_devolucao_recusa_quantidades_invalidas(vendida, devolvida, quantidade):
    with pytest.raises(ValueError):
        valor_devolucao(1000, vendida, devolvida, quantidade)


PARCELAS = [
    (2, 2, "2026-02-14", 10000),
    (3, 3, "2026-03-16", 10000),
]


def test_abatimento_comeca_pela_ultima_parcela():
    ajustes, ressarcir = planejar_abatimento(PARCELAS, 15000)

    assert ajustes == [
        AjusteParcela(3, 3, 10000, 0),
        AjusteParcela(2, 2, 10000, 5000),
    ]
    assert ressarcir == 0


def test_valor_acima_do_saldo_em_aberto_vira_ressarcimento():
    ajustes, ressarcir = planejar_abatimento(PARCELAS, 25000)

    assert [ajuste.valor_novo_centavos for ajuste in ajustes] == [0, 0]
    assert ressarcir == 5000


def test_sem_parcelas_em_aberto_tudo_e_ressarcido():
    assert planejar_abatimento([], 9000) == ([], 9000)
    assert planejar_abatimento(PARCELAS, 0) == ([], 0)


def test_abatimento_ordena_por_vencimento_e_numero():
    parcelas = [
        (5, 5, "2026-03-01", 100),
        (4, 4, "2026-03-01", 100),
        (9, 6, None, 100),
        (1, 1, "2026-01-01", 100),
    ]

    ajustes, _ = planejar_abatimento(parcelas, 250)

    assert [ajuste.duplicata_id for ajuste in ajustes] == [5, 4, 1]
    assert ajustes[-1].valor_novo_centavos == 50


def test_abatimento_recusa_valor_negativo():
    with pytest.raises(ValueError):
        planejar_abatimento(PARCELAS, -1)


@pytest.mark.parametrize(
    ("devolvido", "restante", "pago", "aberto", "esperado"),
    [
        (10000, 20000, 0, 30000, (10000, 0)),
        (10000, 20000, 10000, 20000, (10000, 0)),
        (30000, 0, 10000, 20000, (20000, 10000)),
        (20000, 10000, 15000, 15000, (15000, 5000)),
        (9400, 0, 9400, 0, (0, 9400)),
        (29000, 0, 0, 29001, (29001, 0)),
        (14000, 0, 22992, 0, (0, 14000)),
        (46990, 0, 24797, 22192, (22192, 24797)),
        (100, 0, -50, 0, (0, 0)),
    ],
)
def test_abatimento_e_ressarcimento_pelo_saldo_real(
    devolvido, restante, pago, aberto, esperado
):
    assert (
        calcular_abatimento_e_ressarcimento(devolvido, restante, pago, aberto)
        == esperado
    )


def test_abatimento_e_ressarcimento_recusa_valores_negativos():
    with pytest.raises(ValueError):
        calcular_abatimento_e_ressarcimento(-1, 0, 0, 0)
