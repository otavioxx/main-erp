"""E-mail e telefone: validação quando informados e formatação do telefone.

O telefone é gravado só com os dígitos (DDD e número) e formatado apenas
para exibição, como o CPF/CNPJ.
"""

import re

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s.]+")
_CARACTERES_TELEFONE = re.compile(r"[\d\s().+-]*")


def validar_email(texto: str | None) -> str:
    """Devolve o e-mail sem espaços nas pontas ("" se vazio) ou lança ValueError."""
    email = (texto or "").strip()
    if email and not _EMAIL.fullmatch(email):
        raise ValueError("E-mail inválido. Use o formato nome@dominio.com.")
    return email


def validar_telefone(texto: str | None) -> str:
    """Devolve só os dígitos do telefone ("" se vazio) ou lança ValueError.

    Aceita DDD e número, com 10 (fixo) ou 11 dígitos (celular, que começa com
    9 depois do DDD), com ou sem pontuação e com ou sem o +55 na frente.
    """
    telefone = (texto or "").strip()
    if not telefone:
        return ""
    digitos = re.sub(r"\D", "", telefone)
    if telefone.startswith("+55"):
        digitos = digitos[2:]
    if (
        not _CARACTERES_TELEFONE.fullmatch(telefone)
        or len(digitos) not in (10, 11)
        or digitos[0] == "0"
    ):
        raise ValueError(
            "Telefone inválido: informe o DDD e o número, com 10 ou 11 dígitos."
        )
    if len(digitos) == 11 and digitos[2] != "9":
        raise ValueError(
            "Telefone inválido: o celular, com 11 dígitos, começa com 9 depois do DDD."
        )
    return digitos


def formatar_telefone(texto: str | None) -> str:
    """(11) 99999-9999 ou (11) 9999-9999; outro conteúdo volta como está."""
    digitos = re.sub(r"\D", "", texto or "")
    if len(digitos) == 11:
        return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
    if len(digitos) == 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
    return (texto or "").strip()
