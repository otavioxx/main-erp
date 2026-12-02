"""Cálculos das devoluções em centavos, sem acesso ao banco de dados."""

from collections.abc import Sequence
from datetime import date, datetime
from typing import NamedTuple


def dias_desde_venda(data_venda, hoje: date) -> int:
    """Dias corridos entre a venda e ``hoje``.

    Aceita ``date``, ``datetime`` ou texto iniciado por AAAA-MM-DD.
    """
    if isinstance(data_venda, datetime):
        data = data_venda.date()
    elif isinstance(data_venda, date):
        data = data_venda
    else:
        try:
            data = datetime.strptime(str(data_venda or "")[:10], "%Y-%m-%d").date()
        except ValueError as erro:
            raise ValueError(f"Data da venda inválida: {data_venda!r}") from erro
    return (hoje - data).days


class AjusteParcela(NamedTuple):
    """Redução de uma parcela em aberto causada por uma devolução."""

    duplicata_id: int
    numero_parcela: int
    valor_anterior_centavos: int
    valor_novo_centavos: int


def ratear_desconto(subtotais: list[int], desconto: int) -> list[int]:
    """Divide o desconto da venda proporcionalmente aos subtotais dos itens.

    Usa o método do maior resto: cada item recebe a parte inteira da sua
    proporção e os centavos restantes vão para os itens com maior fração, com
    empate resolvido a favor dos últimos itens. Assim a soma é exatamente o
    desconto e nenhum item recebe desconto maior que o próprio subtotal.
    """
    if desconto < 0 or any(subtotal < 0 for subtotal in subtotais):
        raise ValueError("Desconto e subtotais não podem ser negativos.")
    total = sum(subtotais)
    if desconto > total:
        raise ValueError("O desconto não pode ser maior que o subtotal dos itens.")
    if desconto == 0:
        return [0] * len(subtotais)

    partes = [desconto * subtotal // total for subtotal in subtotais]
    restos = [desconto * subtotal % total for subtotal in subtotais]
    faltam = desconto - sum(partes)
    ordem = sorted(range(len(subtotais)), key=lambda i: (restos[i], i), reverse=True)
    for indice in ordem[:faltam]:
        partes[indice] += 1
    return partes


def valor_devolucao(
    valor_liquido_linha: int,
    quantidade_vendida: int,
    quantidade_ja_devolvida: int,
    quantidade: int,
) -> int:
    """Calcula o valor de devolver ``quantidade`` unidades de um item da venda.

    O valor é calculado pelo acumulado devolvido, com arredondamento comercial,
    para que devoluções parciais sucessivas somem exatamente o valor líquido da
    linha quando todas as unidades forem devolvidas.
    """
    if quantidade_vendida <= 0:
        raise ValueError("Item sem quantidade vendida.")
    if quantidade <= 0 or quantidade_ja_devolvida < 0:
        raise ValueError("Quantidade de devolução inválida.")
    if quantidade_ja_devolvida + quantidade > quantidade_vendida:
        raise ValueError("A quantidade devolvida excede a quantidade vendida.")

    def acumulado(unidades: int) -> int:
        return (2 * valor_liquido_linha * unidades + quantidade_vendida) // (
            2 * quantidade_vendida
        )

    return acumulado(quantidade_ja_devolvida + quantidade) - acumulado(
        quantidade_ja_devolvida
    )


def calcular_abatimento_e_ressarcimento(
    valor_devolvido: int,
    valor_restante: int,
    valor_pago: int,
    saldo_aberto: int,
) -> tuple[int, int]:
    """Calcula quanto abater das parcelas e quanto ressarcir, pelo saldo real.

    - ``valor_devolvido``: valor líquido dos itens desta devolução;
    - ``valor_restante``: valor líquido dos itens que continuam com o cliente;
    - ``valor_pago``: entrada e recebimentos (ou o total, na venda à vista),
      descontado o que já foi ressarcido;
    - ``saldo_aberto``: soma das parcelas em aberto.

    O novo saldo em aberto é o restante menos o pago, nunca negativo. O
    ressarcimento é o menor valor entre o devolvido menos o abatido e o que foi
    pago além do restante, nunca negativo. Com dados consistentes, equivale a
    abater o valor devolvido e ressarcir o excedente; com centavos ou
    recebimentos antigos divergentes, o saldo é corrigido pelo valor real.
    """
    if min(valor_devolvido, valor_restante, saldo_aberto) < 0:
        raise ValueError("Valores da devolução não podem ser negativos.")
    valor_pago = max(0, valor_pago)
    novo_saldo = max(0, valor_restante - valor_pago)
    abatido = max(0, saldo_aberto - novo_saldo)
    ressarcir = max(0, min(valor_devolvido - abatido, valor_pago - valor_restante))
    return abatido, ressarcir


def planejar_abatimento(
    parcelas_abertas: Sequence[tuple[int, int, str | None, int]], valor: int
) -> tuple[list[AjusteParcela], int]:
    """Abate ``valor`` das parcelas em aberto, das últimas para as primeiras.

    ``parcelas_abertas`` contém ``(id, numero_parcela, data_vencimento, valor)``.
    Retorna os ajustes e o valor que excede o saldo em aberto, a ser ressarcido.
    Parcelas com valor novo zero devem ser canceladas por quem aplicar o plano.
    """
    if valor < 0:
        raise ValueError("O valor a abater não pode ser negativo.")

    ordem = sorted(
        parcelas_abertas,
        key=lambda parcela: (parcela[2] or "", parcela[1]),
        reverse=True,
    )
    ajustes = []
    restante = valor
    for duplicata_id, numero, _vencimento, valor_parcela in ordem:
        if restante <= 0:
            break
        abatido = min(valor_parcela, restante)
        if abatido <= 0:
            continue
        ajustes.append(
            AjusteParcela(duplicata_id, numero, valor_parcela, valor_parcela - abatido)
        )
        restante -= abatido
    return ajustes, restante
