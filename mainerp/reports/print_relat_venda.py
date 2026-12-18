"""Relatório de vendas por período.

Dados e desenho ficam separados: ``buscar_dados_relatorio_vendas`` consulta e calcula
em centavos; ``desenhar_relatorio_vendas`` só monta o PDF no padrão de ``padrao_pdf``.
O total de cada venda é o original; o valor já devolvido aparece à parte e é
descontado só no total líquido.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from mainerp.data.models.cliente import Cliente
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.empresa import Empresa
from mainerp.data.money import moeda_centavos
from mainerp.domain.utils.helpers import data_br
from mainerp.domain.utils.venda_utils import VendaRepository
from mainerp.reports.padrao_pdf import ModeloPdf

logger = logging.getLogger(__name__)

ROTULOS_PAGAMENTO = {"Crediario": "Crediário"}
ROTULOS_SITUACAO = {
    "pendente": "Pendente",
    "concluida": "Concluída",
    "parcelada": "Parcelada",
    "cancelada": "Cancelada",
    "pago": "Paga",
}
SEM_CLIENTE = "Cliente não informado"


@dataclass(frozen=True)
class LinhaVenda:
    numero: int
    data: str
    cliente: str
    pagamento: str
    parcelas: int
    desconto_centavos: int
    total_centavos: int
    devolvido_centavos: int = 0


@dataclass(frozen=True)
class DadosRelatorioVendas:
    data_inicio: str
    data_fim: str
    cliente: str
    situacao: str
    pagamento: str
    vendas: tuple[LinhaVenda, ...]

    @property
    def quantidade(self) -> int:
        return len(self.vendas)

    @property
    def total_centavos(self) -> int:
        return sum(venda.total_centavos for venda in self.vendas)

    @property
    def desconto_centavos(self) -> int:
        return sum(venda.desconto_centavos for venda in self.vendas)

    @property
    def devolvido_centavos(self) -> int:
        """Valor já devolvido das vendas listadas, em qualquer data."""
        return sum(venda.devolvido_centavos for venda in self.vendas)

    @property
    def liquido_centavos(self) -> int:
        return self.total_centavos - self.devolvido_centavos

    @property
    def ticket_medio_centavos(self) -> int:
        if not self.vendas:
            return 0
        return (self.total_centavos + self.quantidade // 2) // self.quantidade


def buscar_dados_relatorio_vendas(
    data_inicio: str,
    data_fim: str,
    cliente_id: int | None = None,
    status: str | None = None,
    forma_pagamento: str | None = None,
) -> DadosRelatorioVendas:
    """Vendas do período (datas em dd/mm/aaaa), mais recentes primeiro.

    Os filtros de situação e de forma de pagamento comparam o valor gravado; sem
    filtro, entram todas as vendas, inclusive as canceladas. Levanta ``ValueError``
    para datas inválidas.
    """
    for data in (data_inicio, data_fim):
        datetime.strptime(data, "%d/%m/%Y")

    devolvidos = Devolucao.total_devolvido_por_venda()
    vendas = []
    for registro in VendaRepository.buscar_vendas_com_filtros(
        data_inicio, data_fim, cliente_id
    ):
        numero, _, data_venda, _, forma, situacao, parcelas = registro[:7]
        total_centavos, desconto_centavos = registro[11], registro[12]
        if status and situacao != status:
            continue
        if forma_pagamento and forma != forma_pagamento:
            continue
        vendas.append(
            LinhaVenda(
                numero=numero,
                data=data_br(data_venda),
                cliente=registro[15] or SEM_CLIENTE,
                pagamento=ROTULOS_PAGAMENTO.get(forma, forma or ""),
                parcelas=parcelas or 1,
                desconto_centavos=desconto_centavos or 0,
                total_centavos=total_centavos or 0,
                devolvido_centavos=devolvidos.get(numero, 0),
            )
        )

    nome_cliente = "Todos"
    if cliente_id:
        cliente = Cliente.buscar_por_id(cliente_id)
        nome_cliente = cliente.nome if cliente else f"Nº {cliente_id}"

    return DadosRelatorioVendas(
        data_inicio=data_inicio,
        data_fim=data_fim,
        cliente=nome_cliente,
        situacao=ROTULOS_SITUACAO.get(status, status) if status else "Todas",
        pagamento=ROTULOS_PAGAMENTO.get(forma_pagamento, forma_pagamento)
        if forma_pagamento
        else "Todos",
        vendas=tuple(vendas),
    )


def desenhar_relatorio_vendas(
    dados: DadosRelatorioVendas,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do relatório a partir dos dados já calculados."""
    periodo = f"{dados.data_inicio} a {dados.data_fim}"
    modelo = ModeloPdf(
        "Relatório de vendas", periodo, empresa=empresa, emitido_em=emitido_em
    )
    linhas = [
        [
            str(venda.numero),
            venda.data,
            venda.cliente,
            venda.pagamento,
            str(venda.parcelas),
            moeda_centavos(venda.desconto_centavos),
            moeda_centavos(venda.total_centavos),
            moeda_centavos(venda.devolvido_centavos),
        ]
        for venda in dados.vendas
    ]
    total = (
        [
            "",
            "",
            "Total",
            "",
            "",
            moeda_centavos(dados.desconto_centavos),
            moeda_centavos(dados.total_centavos),
            moeda_centavos(dados.devolvido_centavos),
        ]
        if dados.vendas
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
                ("Pagamento", dados.pagamento),
            ],
        ),
        modelo.tabela(
            "Vendas",
            [
                "Nº",
                "Data",
                "Cliente",
                "Pagamento",
                "Parc.",
                "Desconto",
                "Total",
                "Devolvido",
            ],
            linhas,
            [10, 19, 52, 26, 10, 21, 24, 23],
            direita=(0, 4, 5, 6, 7),
            centro=(1,),
            total=total,
            vazio="Nenhuma venda encontrada para os filtros aplicados.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Quantidade de vendas", str(dados.quantidade)),
                ("Descontos", moeda_centavos(dados.desconto_centavos)),
                ("Ticket médio", moeda_centavos(dados.ticket_medio_centavos)),
                ("Valor total", moeda_centavos(dados.total_centavos)),
                ("Devoluções", moeda_centavos(dados.devolvido_centavos)),
                ("Total líquido", moeda_centavos(dados.liquido_centavos)),
            ],
        ),
    )


class PrintRelatVenda:
    @staticmethod
    def gerar_relatorio_por_periodo(
        data_inicio,
        data_fim,
        cliente_id=None,
        status=None,
        forma_pagamento=None,
        pasta_destino="relatorios",
    ):
        """Gera o relatório e devolve o caminho do PDF, ou ``None`` em caso de erro."""
        try:
            dados = buscar_dados_relatorio_vendas(
                data_inicio, data_fim, cliente_id, status, forma_pagamento
            )
            nome = f"relatorio_vendas_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            caminho = desenhar_relatorio_vendas(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Relatório de vendas gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar relatório de vendas por período")
            return None
