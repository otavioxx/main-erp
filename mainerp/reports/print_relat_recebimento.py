"""Relatório de recebimentos (parcelas do crediário).

Dados e desenho ficam separados: ``buscar_dados_relatorio_recebimentos`` usa a mesma
consulta e os mesmos filtros da tela de recebimentos e calcula em centavos;
``desenhar_relatorio_recebimentos`` só monta o PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from mainerp.data.models.duplicata import Duplicata
from mainerp.data.models.empresa import Empresa
from mainerp.data.money import para_centavos
from mainerp.domain.utils.helpers import chave_alfabetica
from mainerp.domain.utils.recebimento_utils import filtrar_recebimentos
from mainerp.reports.padrao_pdf import (
    ModeloPdf,
    data_br,
    descrever_periodo,
    moeda_centavos,
)

logger = logging.getLogger(__name__)

ABERTA = "Aberta"
VENCIDA = "Vencida"
PAGA = "Paga"
SEM_CLIENTE = "Cliente não informado"


@dataclass(frozen=True)
class LinhaRecebimento:
    venda: int
    parcela: str
    cliente: str
    vencimento: str
    valor_centavos: int
    situacao: str
    pagamento: str
    recebido_centavos: int | None
    forma: str


@dataclass(frozen=True)
class DadosRelatorioRecebimentos:
    periodo: str
    situacao: str
    cliente: str
    parcelas: tuple[LinhaRecebimento, ...]

    def _de(self, *situacoes: str) -> list[LinhaRecebimento]:
        return [p for p in self.parcelas if p.situacao in situacoes]

    def contar(self, *situacoes: str) -> int:
        return len(self._de(*situacoes))

    @property
    def valor_centavos(self) -> int:
        return sum(parcela.valor_centavos for parcela in self.parcelas)

    @property
    def aberto_centavos(self) -> int:
        """Em aberto, vencidas incluídas."""
        return sum(p.valor_centavos for p in self._de(ABERTA, VENCIDA))

    @property
    def vencido_centavos(self) -> int:
        return sum(p.valor_centavos for p in self._de(VENCIDA))

    @property
    def recebido_centavos(self) -> int:
        return sum(p.recebido_centavos or 0 for p in self.parcelas)

    @property
    def total_geral_centavos(self) -> int:
        return self.aberto_centavos + self.recebido_centavos


def _data(texto: str | None) -> date | None:
    if not texto:
        return None
    try:
        return datetime.strptime(str(texto)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _data_filtro(texto: str | None) -> date | None:
    """Data do filtro em dd/mm/aaaa; vazia deixa o período aberto."""
    return datetime.strptime(texto, "%d/%m/%Y").date() if texto else None


def buscar_dados_relatorio_recebimentos(
    data_inicio: str | None,
    data_fim: str | None,
    status_filtro: str,
    cliente_busca: str = "",
    hoje: date | None = None,
) -> DadosRelatorioRecebimentos:
    """Parcelas com os filtros da tela, em ordem de data, cliente e parcela.

    A data de referência é o vencimento nas parcelas em aberto e o pagamento nas
    pagas. ``status_filtro``: "Abertas", "Vencidas", "Pagas" ou "Todas".
    Levanta ``ValueError`` para datas inválidas.
    """
    hoje = hoje or date.today()
    registros = filtrar_recebimentos(
        Duplicata.buscar_para_recebimento(),
        status_filtro,
        _data_filtro(data_inicio),
        _data_filtro(data_fim),
        cliente_busca,
        hoje,
    )

    total_parcelas: dict[int, int] = {}
    ordenados: list[tuple[date, str, int, tuple]] = []
    for registro in registros:
        # id, cliente_id, venda_id, parcela, valor, vencimento, pagamento, status,
        # nome do cliente, total da venda, data da venda, forma, paga, recebido.
        paga = registro[7] == "pago"
        referencia = _data(registro[6] if paga else registro[5]) or date.min
        ordenados.append(
            (referencia, chave_alfabetica(registro[8]), int(registro[3] or 0), registro)
        )
        venda_id = registro[2]
        if venda_id and venda_id not in total_parcelas:
            total_parcelas[venda_id] = Duplicata.contar_parcelas_por_venda(venda_id)
    ordenados.sort(key=lambda item: item[:3])

    parcelas = []
    for _, _, numero, registro in ordenados:
        paga = registro[7] == "pago"
        vencimento = _data(registro[5])
        if paga:
            situacao = PAGA
        elif vencimento and vencimento < hoje:
            situacao = VENCIDA
        else:
            situacao = ABERTA
        total = total_parcelas.get(registro[2]) or 1
        parcelas.append(
            LinhaRecebimento(
                venda=int(registro[2] or 0),
                parcela=f"{numero}/{total}",
                cliente=str(registro[8] or SEM_CLIENTE),
                vencimento=data_br(registro[5]) or "-",
                valor_centavos=para_centavos(registro[4] or 0),
                situacao=situacao,
                pagamento=data_br(registro[6]) if paga else "",
                recebido_centavos=para_centavos(registro[13] or 0) if paga else None,
                forma=str(registro[11] or "") if paga else "",
            )
        )

    return DadosRelatorioRecebimentos(
        periodo=descrever_periodo(data_inicio, data_fim),
        situacao=status_filtro,
        cliente=cliente_busca.strip() or "Todos",
        parcelas=tuple(parcelas),
    )


def desenhar_relatorio_recebimentos(
    dados: DadosRelatorioRecebimentos,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do relatório a partir dos dados já calculados."""
    modelo = ModeloPdf(
        "Relatório de recebimentos",
        "Todo o período" if dados.periodo == "Todos" else dados.periodo,
        empresa=empresa,
        emitido_em=emitido_em,
    )
    linhas = [
        [
            str(parcela.venda),
            parcela.parcela,
            parcela.cliente,
            parcela.vencimento,
            moeda_centavos(parcela.valor_centavos),
            parcela.situacao,
            (parcela.pagamento or "-") if parcela.situacao == PAGA else "",
            parcela.forma,
        ]
        for parcela in dados.parcelas
    ]
    total = (
        [
            "",
            "",
            "Total",
            "",
            moeda_centavos(dados.valor_centavos),
            "",
            "",
            "",
        ]
        if dados.parcelas
        else None
    )
    return modelo.gerar(
        destino,
        modelo.campos(
            "Filtros",
            [
                ("Período", dados.periodo),
                ("Situação", dados.situacao),
                ("Cliente", dados.cliente),
            ],
        ),
        modelo.tabela(
            "Parcelas",
            [
                "Venda",
                "Parcela",
                "Cliente",
                "Vencimento",
                "Valor",
                "Situação",
                "Pagamento",
                "Forma",
            ],
            linhas,
            [12, 13, 68, 18, 21, 16, 18, 24],
            direita=(0, 4),
            centro=(1, 3, 5, 6),
            total=total,
            vazio="Nenhuma parcela encontrada para os filtros aplicados.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Parcelas em aberto", str(dados.contar(ABERTA, VENCIDA))),
                ("Em aberto", moeda_centavos(dados.aberto_centavos)),
                ("Parcelas vencidas", str(dados.contar(VENCIDA))),
                ("Vencido", moeda_centavos(dados.vencido_centavos)),
                ("Parcelas pagas", str(dados.contar(PAGA))),
                ("Recebido", moeda_centavos(dados.recebido_centavos)),
                (
                    "Total geral (em aberto + recebido)",
                    moeda_centavos(dados.total_geral_centavos),
                ),
            ],
        ),
    )


class PrintRelatRecebimento:
    @staticmethod
    def gerar_relatorio(
        data_inicio_str,
        data_fim_str,
        status_filtro,
        cliente_busca="",
        pasta_destino="relatorios",
    ):
        """Gera o relatório e devolve o caminho do PDF, ou ``None`` em caso de erro.

        ``cliente_busca`` é o trecho de nome digitado no filtro da tela.
        """
        try:
            dados = buscar_dados_relatorio_recebimentos(
                data_inicio_str, data_fim_str, status_filtro, cliente_busca or ""
            )
            nome = f"relatorio_recebimentos_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            caminho = desenhar_relatorio_recebimentos(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Relatório de recebimentos gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar relatório de recebimentos")
            return None
