"""CPF e CNPJ: normalização, validação e formatação.

Os documentos são gravados sem pontuação (só números e, no CNPJ, letras
maiúsculas) e formatados apenas para exibição. O CNPJ alfanumérico, emitido
pela Receita Federal desde julho de 2026, tem letras ou números nas 12
primeiras posições e números nos 2 dígitos verificadores.
"""

import re

_NAO_ALFANUMERICO = re.compile(r"[^0-9A-Za-z]")
_CNPJ = re.compile(r"[0-9A-Z]{12}[0-9]{2}")
_PESOS_CNPJ = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def normalizar_documento(texto: str | None) -> str:
    """Remove pontuação e espaços; letras ficam em maiúsculas."""
    return _NAO_ALFANUMERICO.sub("", texto or "").upper()


def _digito_cpf(numeros: str) -> str:
    peso = len(numeros) + 1
    soma = sum(int(numero) * (peso - indice) for indice, numero in enumerate(numeros))
    resto = soma * 10 % 11
    return "0" if resto == 10 else str(resto)


def cpf_valido(documento: str) -> bool:
    """CPF normalizado com 11 dígitos e dígitos verificadores corretos."""
    if len(documento) != 11 or not documento.isdigit() or len(set(documento)) == 1:
        return False
    return (
        _digito_cpf(documento[:9]) == documento[9]
        and _digito_cpf(documento[:10]) == documento[10]
    )


def _digito_cnpj(caracteres: str) -> str:
    pesos = _PESOS_CNPJ[-len(caracteres) :]
    soma = sum(
        (ord(caractere) - 48) * peso
        for caractere, peso in zip(caracteres, pesos, strict=True)
    )
    resto = soma % 11
    return "0" if resto < 2 else str(11 - resto)


def cnpj_valido(documento: str) -> bool:
    """CNPJ normalizado, numérico ou alfanumérico, com dígitos verificadores corretos."""
    if not _CNPJ.fullmatch(documento) or len(set(documento)) == 1:
        return False
    return (
        _digito_cnpj(documento[:12]) == documento[12]
        and _digito_cnpj(documento[:13]) == documento[13]
    )


def validar_cpf_cnpj(texto: str | None, *, aceita_cpf: bool = True) -> str:
    """Devolve o documento normalizado ("" se vazio) ou lança ValueError.

    Com ``aceita_cpf=False``, só o CNPJ é aceito (fornecedores e empresa).
    """
    documento = normalizar_documento(texto)
    if not documento:
        return ""
    if aceita_cpf and len(documento) == 11:
        if cpf_valido(documento):
            return documento
        raise ValueError("CPF inválido. Confira os números digitados.")
    if len(documento) == 14:
        if cnpj_valido(documento):
            return documento
        raise ValueError("CNPJ inválido. Confira os caracteres digitados.")
    if aceita_cpf:
        raise ValueError(
            "CPF/CNPJ inválido: o CPF tem 11 números e o CNPJ, 14 caracteres."
        )
    raise ValueError("CNPJ inválido: o CNPJ tem 14 caracteres.")


def formatar_documento(texto: str | None) -> str:
    """000.000.000-00 ou 00.000.000/0000-00; outro conteúdo volta como está."""
    documento = normalizar_documento(texto)
    if len(documento) == 11 and documento.isdigit():
        return f"{documento[:3]}.{documento[3:6]}.{documento[6:9]}-{documento[9:]}"
    if _CNPJ.fullmatch(documento):
        return (
            f"{documento[:2]}.{documento[2:5]}.{documento[5:8]}/"
            f"{documento[8:12]}-{documento[12:]}"
        )
    return (texto or "").strip()
