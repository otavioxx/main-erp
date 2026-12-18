"""Relatório de devoluções.

Dados e desenho ficam separados: ``buscar_dados_relatorio_devolucoes`` usa os
mesmos filtros da tela Devoluções e calcula em centavos;
``desenhar_relatorio_devolucoes`` só monta o PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.empresa import Empresa
from mainerp.data.models.vale_troca import FORMA_VALE
from mainerp.data.money import moeda_centavos
from mainerp.domain.utils.helpers import chave_alfabetica, data_br
from mainerp.reports.padrao_pdf import ModeloPdf, descrever_periodo

logger = logging.getLogger(__name__)

SEM_CLIENTE = "Cliente não informado"
FORMAS = ("Dinheiro", "Pix", "Cartão", FORMA_VALE)


@dataclass(frozen=True)
class LinhaDevolucao:
    numero: int
    data: str
    venda: int
    cliente: str
    devolvido_centavos: int
    abatido_centavos: int
    ressarcido_centavos: int
    forma: str
    vale_centavos: int

    def ressarcido_em(self, forma: str) -> int:
        """Parte do ressarcimento paga na forma: o vale e o restante na forma gravada."""
        if forma == FORMA_VALE:
            return self.vale_centavos
        if forma == self.forma:
            return self.ressarcido_centavos - self.vale_centavos
        return 0


@dataclass(frozen=True)
class DadosRelatorioDevolucoes:
    periodo: str
    cliente: str
    devolucoes: tuple[LinhaDevolucao, ...]

    @property
    def quantidade(self) -> int:
        return len(self.devolucoes)

    @property
    def devolvido_centavos(self) -> int:
        return sum(d.devolvido_centavos for d in self.devolucoes)

    @property
    def abatido_centavos(self) -> int:
        return sum(d.abatido_centavos for d in self.devolucoes)

    @property
    def ressarcido_centavos(self) -> int:
        return sum(d.ressarcido_centavos for d in self.devolucoes)

    def ressarcido_em(self, forma: str) -> int:
        return sum(d.ressarcido_em(forma) for d in self.devolucoes)


def _data_filtro(texto: str | None) -> date | None:
    """Data do filtro em dd/mm/aaaa; vazia deixa o período aberto."""
    return datetime.strptime(texto, "%d/%m/%Y").date() if texto else None


def _descrever_forma(forma: str | None, ressarcido: int, vale: int) -> str:
    """Forma como na tela: "Vale-troca + Pix" quando o ressarcimento foi misto."""
    if not ressarcido or not forma:
        return "-"
    if vale and forma != FORMA_VALE:
        return f"{FORMA_VALE} + {forma}"
    return forma


def buscar_dados_relatorio_devolucoes(
    data_inicio: str | None,
    data_fim: str | None,
    cliente_busca: str = "",
    numero: int | None = None,
) -> DadosRelatorioDevolucoes:
    """Devoluções com os filtros da tela, da mais recente para a mais antiga.

    ``cliente_busca`` é o trecho de nome digitado na tela (sem acentos e
    maiúsculas). ``numero`` corresponde à busca pelo número (F3) e ignora os
    demais filtros. Levanta ``ValueError`` para datas inválidas.
    """
    inicio, fim = _data_filtro(data_inicio), _data_filtro(data_fim)
    if numero is not None:
        inicio = fim = None
        cliente_busca = ""
    busca = chave_alfabetica(cliente_busca.strip())

    devolucoes = []
    for (
        devolucao_id,
        data,
        venda_id,
        cliente,
        devolvido,
        abatido,
        ressarcido,
        forma,
        vale,
    ) in Devolucao.listar_para_relatorio(inicio, fim):
        if numero is not None and devolucao_id != numero:
            continue
        if busca not in chave_alfabetica(cliente or ""):
            continue
        devolucoes.append(
            LinhaDevolucao(
                numero=devolucao_id,
                data=data_br(data),
                venda=int(venda_id or 0),
                cliente=cliente or SEM_CLIENTE,
                devolvido_centavos=devolvido or 0,
                abatido_centavos=abatido or 0,
                ressarcido_centavos=ressarcido or 0,
                forma=forma or "",
                vale_centavos=vale or 0,
            )
        )

    return DadosRelatorioDevolucoes(
        periodo=f"Devolução Nº {numero}"
        if numero is not None
        else descrever_periodo(data_inicio, data_fim),
        cliente=cliente_busca.strip() or "Todos",
        devolucoes=tuple(devolucoes),
    )


def desenhar_relatorio_devolucoes(
    dados: DadosRelatorioDevolucoes,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do relatório a partir dos dados já calculados."""
    modelo = ModeloPdf(
        "Relatório de devoluções",
        "Todo o período" if dados.periodo == "Todos" else dados.periodo,
        empresa=empresa,
        emitido_em=emitido_em,
    )
    linhas = [
        [
            str(d.numero),
            d.data,
            d.cliente,
            str(d.venda),
            moeda_centavos(d.devolvido_centavos),
            moeda_centavos(d.abatido_centavos),
            moeda_centavos(d.ressarcido_centavos),
            _descrever_forma(d.forma, d.ressarcido_centavos, d.vale_centavos),
        ]
        for d in dados.devolucoes
    ]
    total = (
        [
            "",
            "",
            "Total",
            "",
            moeda_centavos(dados.devolvido_centavos),
            moeda_centavos(dados.abatido_centavos),
            moeda_centavos(dados.ressarcido_centavos),
            "",
        ]
        if dados.devolucoes
        else None
    )
    return modelo.gerar(
        destino,
        modelo.campos(
            "Filtros",
            [("Período", dados.periodo), ("Cliente", dados.cliente)],
        ),
        modelo.tabela(
            "Devoluções",
            [
                "Nº",
                "Data",
                "Cliente",
                "Venda",
                "Devolvido",
                "Abatido",
                "Ressarcido",
                "Ressarcimento",
            ],
            linhas,
            [11, 18, 47, 13, 23, 23, 23, 32],
            direita=(0, 3, 4, 5, 6),
            centro=(1,),
            total=total,
            vazio="Nenhuma devolução encontrada para os filtros aplicados.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Devoluções", str(dados.quantidade)),
                ("Total devolvido", moeda_centavos(dados.devolvido_centavos)),
                ("Abatido das parcelas", moeda_centavos(dados.abatido_centavos)),
                *(
                    (
                        f"Ressarcido em {forma}",
                        moeda_centavos(dados.ressarcido_em(forma)),
                    )
                    for forma in FORMAS
                ),
                ("Total ressarcido", moeda_centavos(dados.ressarcido_centavos)),
            ],
        ),
    )


class PrintRelatDevolucao:
    @staticmethod
    def gerar_relatorio(
        data_inicio_str,
        data_fim_str,
        cliente_busca="",
        numero=None,
        pasta_destino="relatorios",
    ):
        """Gera o relatório e devolve o caminho do PDF, ou ``None`` em caso de erro."""
        try:
            dados = buscar_dados_relatorio_devolucoes(
                data_inicio_str, data_fim_str, cliente_busca or "", numero
            )
            nome = f"relatorio_devolucoes_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            caminho = desenhar_relatorio_devolucoes(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Relatório de devoluções gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar relatório de devoluções")
            return None
