# \erp\utils\helpers.py
import os
import unicodedata
from datetime import datetime

from mainerp.data.money import de_centavos, moeda_centavos, para_centavos


def formatar_moeda(valor):
    """Formata valor para formato monetário brasileiro ("R$ 1.234,56")."""
    return moeda_centavos(para_centavos(valor))


def formatar_data(data, formato_origem="%Y-%m-%d", formato_destino="%d/%m/%Y"):
    """Formata data entre diferentes formatos"""
    if data is None:
        return ""

    if hasattr(data, "strftime"):
        return data.strftime(formato_destino)

    if isinstance(data, str):
        try:
            data_obj = datetime.strptime(data, formato_origem)
            return data_obj.strftime(formato_destino)
        except ValueError:
            return data

    return str(data)


def chave_alfabetica(texto: str | None) -> str:
    """Chave de ordem alfabética que ignora acentos e maiúsculas/minúsculas.

    A comparação padrão (Qt e SQLite) usa o código do caractere: "ÁGUA" ficaria
    depois de "ZEBRA". Aqui "Á" é comparado como "A".
    """
    decomposto = unicodedata.normalize("NFKD", texto or "")
    sem_acentos = "".join(c for c in decomposto if not unicodedata.combining(c))
    return sem_acentos.casefold()


def validar_data(data_str, formato="%d/%m/%Y"):
    """Valida se a string está no formato especificado"""
    if not data_str:
        return False
    try:
        datetime.strptime(data_str, formato)
        return True
    except ValueError:
        return False


def validar_quantidade(quantidade, estoque_disponivel):
    """Valida se a quantidade é válida para o estoque"""
    try:
        quantidade = int(quantidade)
        return 1 <= quantidade <= estoque_disponivel
    except (ValueError, TypeError):
        return False


def calcular_subtotal(preco, quantidade):
    """Calcula subtotal de um item"""
    subtotal_centavos = para_centavos(preco) * int(quantidade)
    return float(de_centavos(subtotal_centavos))


def aplicar_desconto_total(subtotal, desconto):
    """Aplica desconto ao subtotal"""
    total_centavos = max(0, para_centavos(subtotal) - para_centavos(desconto))
    return float(de_centavos(total_centavos))


def criar_pasta_se_nao_existir(caminho):
    """Cria pasta se não existir"""
    if not os.path.exists(caminho):
        os.makedirs(caminho)
    return caminho


def converter_data_string(data_str, formato_origem="%Y-%m-%d"):
    """Converte string para objeto date"""
    if not data_str:
        return None

    try:
        if hasattr(data_str, "strftime"):
            return data_str

        if isinstance(data_str, str):
            return datetime.strptime(data_str, formato_origem).date()

        return None
    except ValueError:
        return None
