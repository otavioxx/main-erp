"""Relatório de condicionais por período.

Dados e desenho ficam separados: ``buscar_dados_relatorio_condicionais`` consulta e
calcula em centavos; ``desenhar_relatorio_condicionais`` só monta o PDF no padrão de
``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from mainerp.data.models.condicional import Condicional
from mainerp.data.models.empresa import Empresa
from mainerp.data.money import moeda_centavos, para_centavos
from mainerp.domain.utils.helpers import data_br
from mainerp.reports.padrao_pdf import ModeloPdf

logger = logging.getLogger(__name__)

# Filtro do diálogo → situação gravada; "todos" (ou vazio) não filtra.
FILTROS_SITUACAO = {
    "ativas": "ativa",
    "convertidas": "convertida",
    "devolvidas": "devolvida",
}
ROTULOS_SITUACAO = {
    "ativa": "Ativa",
    "convertida": "Convertida",
    "devolvida": "Devolvida",
}
SEM_CLIENTE = "Cliente não informado"


@dataclass(frozen=True)
class LinhaCondicional:
    numero: int
    data: str
    cliente: str
    devolucao_prevista: str
    situacao: str
    itens: int
    total_centavos: int


@dataclass(frozen=True)
class DadosRelatorioCondicionais:
    data_inicio: str
    data_fim: str
    cliente: str
    situacao: str
    condicionais: tuple[LinhaCondicional, ...]

    @property
    def quantidade(self) -> int:
        return len(self.condicionais)

    @property
    def itens(self) -> int:
        return sum(condicional.itens for condicional in self.condicionais)

    @property
    def total_centavos(self) -> int:
        return sum(condicional.total_centavos for condicional in self.condicionais)

    def contar(self, situacao: str) -> int:
        rotulo = ROTULOS_SITUACAO[situacao]
        return sum(1 for c in self.condicionais if c.situacao == rotulo)


def _data(valor: object) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return datetime.strptime(str(valor)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _total_centavos(condicional_id: int) -> int:
    """Total com desconto, nunca negativo: a mesma conta da tela de condicionais."""
    condicional = Condicional.buscar_por_id(condicional_id)
    if condicional is None:
        logger.warning(
            "Condicional %s não carregada; total considerado zero", condicional_id
        )
        return 0
    return max(
        0,
        condicional.calcular_subtotal_centavos() - para_centavos(condicional.desconto),
    )


def buscar_dados_relatorio_condicionais(
    data_inicio: str,
    data_fim: str,
    status_filtro: str | None = None,
    cliente_id: int | None = None,
) -> DadosRelatorioCondicionais:
    """Condicionais do período (datas em dd/mm/aaaa), mais recentes primeiro.

    ``status_filtro`` usa os valores do diálogo ("todos", "ativas", "convertidas",
    "devolvidas"). Levanta ``ValueError`` para datas inválidas.
    """
    inicio = datetime.strptime(data_inicio, "%d/%m/%Y").date()
    fim = datetime.strptime(data_fim, "%d/%m/%Y").date()
    situacao_filtrada = FILTROS_SITUACAO.get(status_filtro or "")

    selecionadas: list[tuple[date, int, str, tuple]] = []
    for registro in Condicional.buscar_todas():
        # id, cliente_id, data, devolução prevista, situação, observação, desconto,
        # nome do cliente, quantidade de itens.
        data_condicional = _data(registro[2])
        if data_condicional is None:
            logger.warning(
                "Data inválida na condicional %s: %r", registro[0], registro[2]
            )
            continue
        situacao = str(registro[4] or "ativa").lower()
        if not inicio <= data_condicional <= fim:
            continue
        if situacao_filtrada and situacao != situacao_filtrada:
            continue
        if cliente_id and registro[1] != cliente_id:
            continue
        selecionadas.append((data_condicional, int(registro[0]), situacao, registro))

    selecionadas.sort(key=lambda item: (item[0], item[1]), reverse=True)
    condicionais = tuple(
        LinhaCondicional(
            numero=numero,
            data=data_br(data_condicional),
            cliente=str(registro[7] or SEM_CLIENTE),
            devolucao_prevista=data_br(registro[3]) or "Não definida",
            situacao=ROTULOS_SITUACAO.get(situacao, situacao.capitalize()),
            itens=int(registro[8] or 0),
            total_centavos=_total_centavos(numero),
        )
        for data_condicional, numero, situacao, registro in selecionadas
    )

    nome_cliente = "Todos"
    if cliente_id:
        nome_cliente = Condicional.buscar_nome_cliente(cliente_id) or f"Nº {cliente_id}"

    return DadosRelatorioCondicionais(
        data_inicio=data_inicio,
        data_fim=data_fim,
        cliente=nome_cliente,
        situacao=ROTULOS_SITUACAO[situacao_filtrada] + "s"
        if situacao_filtrada
        else "Todas",
        condicionais=condicionais,
    )


def desenhar_relatorio_condicionais(
    dados: DadosRelatorioCondicionais,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do relatório a partir dos dados já calculados."""
    periodo = f"{dados.data_inicio} a {dados.data_fim}"
    modelo = ModeloPdf(
        "Relatório de condicionais", periodo, empresa=empresa, emitido_em=emitido_em
    )
    linhas = [
        [
            str(condicional.numero),
            condicional.data,
            condicional.cliente,
            condicional.devolucao_prevista,
            condicional.situacao,
            str(condicional.itens),
            moeda_centavos(condicional.total_centavos),
        ]
        for condicional in dados.condicionais
    ]
    total = (
        [
            "",
            "",
            "Total",
            "",
            "",
            str(dados.itens),
            moeda_centavos(dados.total_centavos),
        ]
        if dados.condicionais
        else None
    )
    return modelo.gerar(
        destino,
        modelo.campos(
            "Filtros",
            [
                ("Período", periodo),
                ("Cliente", dados.cliente),
                ("Situação", dados.situacao),
            ],
        ),
        modelo.tabela(
            "Condicionais",
            [
                "Nº",
                "Data",
                "Cliente",
                "Devolução prevista",
                "Situação",
                "Itens",
                "Total",
            ],
            linhas,
            [10, 18, 64, 22, 18, 11, 24],
            direita=(0, 5, 6),
            centro=(1, 3, 4),
            total=total,
            vazio="Nenhuma condicional encontrada para os filtros aplicados.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Quantidade de condicionais", str(dados.quantidade)),
                ("Itens", str(dados.itens)),
                ("Ativas", str(dados.contar("ativa"))),
                ("Convertidas", str(dados.contar("convertida"))),
                ("Devolvidas", str(dados.contar("devolvida"))),
                ("Valor total", moeda_centavos(dados.total_centavos)),
            ],
        ),
    )


class PrintRelatCondicional:
    @staticmethod
    def gerar_relatorio_por_periodo(
        data_inicio,
        data_fim,
        status_filtro=None,
        cliente_id=None,
        pasta_destino="relatorios",
    ):
        """Gera o relatório e devolve o caminho do PDF, ou ``None`` em caso de erro."""
        try:
            dados = buscar_dados_relatorio_condicionais(
                data_inicio, data_fim, status_filtro, cliente_id
            )
            nome = f"relatorio_condicionais_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            caminho = desenhar_relatorio_condicionais(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Relatório de condicionais gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar relatório de condicionais por período")
            return None
