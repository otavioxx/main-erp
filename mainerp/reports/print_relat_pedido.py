"""Relatório de pedidos de compra.

Dados e desenho ficam separados: ``buscar_dados_relatorio_pedidos`` consulta e calcula
em centavos; ``desenhar_relatorio_pedidos`` só monta o PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from mainerp.data.models.empresa import Empresa
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.pedido import Pedido
from mainerp.data.money import para_centavos
from mainerp.reports.padrao_pdf import ModeloPdf, data_br, moeda_centavos

logger = logging.getLogger(__name__)

ROTULOS_SITUACAO = {
    "pendente": "Pendente",
    "recebido": "Recebido",
    "cancelado": "Cancelado",
}
SEM_FORNECEDOR = "Fornecedor não informado"


@dataclass(frozen=True)
class LinhaPedido:
    numero: int
    data: str
    fornecedor: str
    situacao: str
    recebimento: str
    total_centavos: int
    frete_centavos: int
    desconto_centavos: int
    observacao: str

    @property
    def subtotal_centavos(self) -> int:
        """Valor dos produtos: total + desconto - frete."""
        return self.total_centavos + self.desconto_centavos - self.frete_centavos


@dataclass(frozen=True)
class DadosRelatorioPedidos:
    periodo: str
    fornecedor: str
    situacao: str
    pedidos: tuple[LinhaPedido, ...]

    @property
    def quantidade(self) -> int:
        return len(self.pedidos)

    def _soma(self, campo: str) -> int:
        return sum(getattr(pedido, campo) for pedido in self.pedidos)

    @property
    def total_centavos(self) -> int:
        return self._soma("total_centavos")

    @property
    def frete_centavos(self) -> int:
        return self._soma("frete_centavos")

    @property
    def desconto_centavos(self) -> int:
        return self._soma("desconto_centavos")

    @property
    def subtotal_centavos(self) -> int:
        return self._soma("subtotal_centavos")

    def contar(self, situacao: str) -> int:
        rotulo = ROTULOS_SITUACAO[situacao]
        return sum(1 for pedido in self.pedidos if pedido.situacao == rotulo)


def _data_iso(data: str | None) -> str | None:
    """dd/mm/aaaa → aaaa-mm-dd; vazio significa sem limite."""
    if not data:
        return None
    return datetime.strptime(data, "%d/%m/%Y").strftime("%Y-%m-%d")


def _descrever_periodo(data_inicio: str | None, data_fim: str | None) -> str:
    if data_inicio and data_fim:
        return f"{data_inicio} a {data_fim}"
    if data_inicio:
        return f"A partir de {data_inicio}"
    if data_fim:
        return f"Até {data_fim}"
    return "Todos"


def buscar_dados_relatorio_pedidos(
    data_inicio: str | None,
    data_fim: str | None,
    fornecedor_id: int | None = None,
    status: str | None = None,
) -> DadosRelatorioPedidos:
    """Pedidos do período (dd/mm/aaaa; vazio = sem limite), mais recentes primeiro.

    Usa a mesma consulta da tela de pedidos. Levanta ``ValueError`` para datas
    inválidas.
    """
    registros = Pedido.buscar_para_listagem(
        _data_iso(data_inicio), _data_iso(data_fim), fornecedor_id, status
    )
    pedidos = []
    for registro in registros:
        # id, fornecedor_id, data, recebimento, total, frete, observação, situação,
        # desconto, nome do fornecedor; valores em reais.
        situacao = str(registro[7] or "pendente")
        pedidos.append(
            LinhaPedido(
                numero=int(registro[0]),
                data=data_br(registro[2]),
                fornecedor=str(registro[9] or SEM_FORNECEDOR),
                situacao=ROTULOS_SITUACAO.get(situacao.lower(), situacao),
                recebimento=data_br(registro[3]),
                total_centavos=para_centavos(registro[4]),
                frete_centavos=para_centavos(registro[5]),
                desconto_centavos=para_centavos(registro[8]),
                observacao=str(registro[6] or "").strip(),
            )
        )

    nome_fornecedor = "Todos"
    if fornecedor_id:
        fornecedor = Fornecedor.buscar_por_id(fornecedor_id)
        nome_fornecedor = fornecedor.nome if fornecedor else f"Nº {fornecedor_id}"

    return DadosRelatorioPedidos(
        periodo=_descrever_periodo(data_inicio, data_fim),
        fornecedor=nome_fornecedor,
        situacao=ROTULOS_SITUACAO.get(status, status) if status else "Todas",
        pedidos=tuple(pedidos),
    )


def _valor_ou_traco(centavos: int) -> str:
    return moeda_centavos(centavos) if centavos else "-"


def desenhar_relatorio_pedidos(
    dados: DadosRelatorioPedidos,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do relatório a partir dos dados já calculados."""
    modelo = ModeloPdf(
        "Relatório de pedidos", dados.periodo, empresa=empresa, emitido_em=emitido_em
    )
    linhas = [
        [
            str(pedido.numero),
            pedido.data,
            pedido.fornecedor,
            pedido.situacao,
            pedido.recebimento or "-",
            moeda_centavos(pedido.subtotal_centavos),
            _valor_ou_traco(pedido.desconto_centavos),
            _valor_ou_traco(pedido.frete_centavos),
            moeda_centavos(pedido.total_centavos),
        ]
        for pedido in dados.pedidos
    ]
    total = (
        [
            "",
            "",
            "Total",
            "",
            "",
            moeda_centavos(dados.subtotal_centavos),
            _valor_ou_traco(dados.desconto_centavos),
            _valor_ou_traco(dados.frete_centavos),
            moeda_centavos(dados.total_centavos),
        ]
        if dados.pedidos
        else None
    )
    secoes = [
        modelo.campos(
            "Filtros",
            [
                ("Período", dados.periodo),
                ("Fornecedor", dados.fornecedor),
                ("Situação", dados.situacao),
            ],
        ),
        modelo.tabela(
            "Pedidos",
            [
                "Nº",
                "Data",
                "Fornecedor",
                "Situação",
                "Recebido em",
                "Produtos",
                "Desconto",
                "Frete",
                "Total",
            ],
            linhas,
            [9, 16, 46, 15, 16, 20, 17, 16, 20],
            direita=(0, 5, 6, 7, 8),
            centro=(1, 3, 4),
            total=total,
            vazio="Nenhum pedido encontrado para os filtros aplicados.",
        ),
        modelo.totais(
            "Totais",
            [
                ("Quantidade de pedidos", str(dados.quantidade)),
                ("Valor dos produtos", moeda_centavos(dados.subtotal_centavos)),
                ("Pendentes", str(dados.contar("pendente"))),
                ("Descontos", moeda_centavos(dados.desconto_centavos)),
                ("Recebidos", str(dados.contar("recebido"))),
                ("Frete", moeda_centavos(dados.frete_centavos)),
                ("Cancelados", str(dados.contar("cancelado"))),
                ("Valor total", moeda_centavos(dados.total_centavos)),
            ],
        ),
    ]
    observacoes = [
        f"Pedido {pedido.numero} ({pedido.fornecedor}): {pedido.observacao}"
        for pedido in dados.pedidos
        if pedido.observacao
    ]
    if observacoes:
        secoes.append(modelo.texto("Observações", "\n".join(observacoes)))
    return modelo.gerar(destino, *secoes)


class PrintRelatPedido:
    @staticmethod
    def gerar_relatorio_por_periodo(
        data_inicio,
        data_fim,
        fornecedor_id=None,
        status=None,
        pasta_destino="relatorios",
    ):
        """Gera o relatório e devolve o caminho do PDF, ou ``None`` em caso de erro."""
        try:
            dados = buscar_dados_relatorio_pedidos(
                data_inicio, data_fim, fornecedor_id, status
            )
            nome = f"relatorio_pedidos_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            caminho = desenhar_relatorio_pedidos(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Relatório de pedidos gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar relatório de pedidos por período")
            return None
