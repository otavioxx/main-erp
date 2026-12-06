"""EAN-13 dos produtos: validação e EAN interno gerado a partir do código.

O EAN interno é ``2`` + código do produto com 11 dígitos + dígito verificador.
Os EANs que começam com 2 são de uso interno (GS1) e ficam reservados aos
gerados pelo PLUMA, para que um EAN digitado nunca coincida com o EAN
automático de outro produto, nem de um produto cadastrado depois.
"""

DIGITOS_EAN13 = 13
PREFIXO_INTERNO = "2"
_MAIOR_CODIGO = 10**11 - 1


def digito_verificador(doze_digitos: str) -> str:
    """Dígito verificador do EAN-13 para os 12 primeiros dígitos."""
    soma = sum(
        int(digito) * (3 if posicao % 2 else 1)
        for posicao, digito in enumerate(doze_digitos)
    )
    return str((10 - soma % 10) % 10)


def ean_interno(codigo: int) -> str:
    """EAN-13 automático do produto com este código."""
    if not 1 <= codigo <= _MAIOR_CODIGO:
        raise ValueError(f"Código de produto fora da faixa do EAN interno: {codigo}")
    base = f"{PREFIXO_INTERNO}{codigo:011d}"
    return base + digito_verificador(base)


def normalizar_ean(texto: str | None) -> str:
    """EAN sem espaços ("" se vazio)."""
    return "".join((texto or "").split())


def ean13_valido(ean: str) -> bool:
    """13 dígitos com o dígito verificador correto."""
    return (
        len(ean) == DIGITOS_EAN13
        and ean.isascii()
        and ean.isdigit()
        and digito_verificador(ean[:12]) == ean[12]
    )


def validar_ean(texto: str | None, codigo: int | None) -> str:
    """EAN digitado, normalizado ("" se vazio), ou ``ValueError``.

    ``codigo`` é o do produto que recebe o EAN (``None`` se ainda não foi
    gravado): o EAN automático dele é aceito; os demais que começam com 2, não.
    """
    ean = normalizar_ean(texto)
    if not ean:
        return ""
    if len(ean) != DIGITOS_EAN13 or not (ean.isascii() and ean.isdigit()):
        raise ValueError("O EAN deve ter 13 dígitos, só números.")
    if not ean13_valido(ean):
        raise ValueError("EAN inválido: o dígito verificador não confere.")
    if ean.startswith(PREFIXO_INTERNO) and (
        codigo is None or ean != ean_interno(codigo)
    ):
        raise ValueError(
            "Os EANs que começam com 2 são reservados aos gerados pelo PLUMA. "
            "Deixe o campo em branco para usar o EAN automático."
        )
    return ean
