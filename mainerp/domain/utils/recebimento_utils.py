"""Filtros de parcelas usados pela tela e pelo relatório de recebimentos.

Os registros seguem o formato de ``Duplicata.buscar_para_recebimento``: status em
``[7]`` ("aberto" ou "pago"), nome do cliente em ``[8]``, vencimento em ``[5]`` e
pagamento em ``[6]`` (datas ISO). Parcelas em aberto são filtradas pelo vencimento;
pagas, pela data do pagamento.
"""

from collections.abc import Iterable, Sequence
from datetime import date, datetime

from mainerp.domain.utils.helpers import chave_alfabetica

FILTROS_STATUS = ("Abertas", "Vencidas", "Pagas", "Todas")


def _data_iso(valor: object) -> date:
    return datetime.strptime(str(valor), "%Y-%m-%d").date()


def passa_filtro_status(
    status_filtro: str, status: str, data_vencimento: str | None, hoje: date
) -> bool:
    if status_filtro == "Abertas":
        return status == "aberto"
    if status_filtro == "Vencidas":
        if status != "aberto" or not data_vencimento:
            return False
        try:
            return _data_iso(data_vencimento) < hoje
        except ValueError:
            return False
    if status_filtro == "Pagas":
        return status == "pago"
    return status_filtro == "Todas"


def passa_filtro_data(
    status: str,
    data_vencimento: str | None,
    data_pagamento: str | None,
    data_inicio: date | None,
    data_fim: date | None,
) -> bool:
    data_referencia = data_vencimento if status == "aberto" else data_pagamento
    if not data_referencia:
        return not data_inicio and not data_fim
    try:
        data = _data_iso(data_referencia)
    except ValueError:
        return False
    if data_inicio and data < data_inicio:
        return False
    return not (data_fim and data > data_fim)


def filtrar_recebimentos(
    registros: Iterable[Sequence],
    status_filtro: str,
    data_inicio: date | None,
    data_fim: date | None,
    cliente_busca: str = "",
    hoje: date | None = None,
) -> list:
    """Parcelas que passam nos filtros, na ordem recebida.

    ``cliente_busca`` é um trecho do nome, sem diferenciar acentos e maiúsculas.
    """
    hoje = hoje or date.today()
    busca = chave_alfabetica(cliente_busca.strip())
    filtradas = []
    for registro in registros:
        status, vencimento, pagamento = registro[7], registro[5], registro[6]
        if not passa_filtro_status(status_filtro, status, vencimento, hoje):
            continue
        if busca and busca not in chave_alfabetica(str(registro[8] or "")):
            continue
        if not passa_filtro_data(status, vencimento, pagamento, data_inicio, data_fim):
            continue
        filtradas.append(registro)
    return filtradas
