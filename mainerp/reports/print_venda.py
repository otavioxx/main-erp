"""Comprovante de venda.

O comprovante mostra a venda como foi registrada: itens, desconto, forma de pagamento,
vale-troca, entrada e as parcelas criadas, sem a situação atual das parcelas. As
devoluções aparecem como foram registradas.

Dados e desenho ficam separados: ``buscar_dados_comprovante_venda`` reúne e calcula em
centavos; ``desenhar_comprovante_venda`` só monta o PDF no padrão de ``padrao_pdf``.
"""

import logging
import os
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from mainerp.data.models.cliente import Cliente
from mainerp.data.models.devolucao import Devolucao
from mainerp.data.models.duplicata import PRAZO_ENTRE_PARCELAS, Duplicata
from mainerp.data.models.empresa import Empresa
from mainerp.data.models.vale_troca import ValeTroca
from mainerp.data.models.venda import Venda
from mainerp.data.money import para_centavos
from mainerp.domain.utils.venda_utils import VendaRepository
from mainerp.reports.padrao_pdf import ModeloPdf, data_br, moeda_centavos
from mainerp.reports.print_relat_venda import (
    ROTULOS_PAGAMENTO,
    ROTULOS_SITUACAO,
    SEM_CLIENTE,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ItemComprovanteVenda:
    codigo: int
    descricao: str
    tamanho: str
    cor: str
    quantidade: int
    preco_centavos: int

    @property
    def total_centavos(self) -> int:
        return self.preco_centavos * self.quantidade


@dataclass(frozen=True)
class ParcelaCriada:
    numero: int
    vencimento: str
    valor_centavos: int


@dataclass(frozen=True)
class DevolucaoDaVenda:
    numero: int
    data: str
    valor_centavos: int
    abatido_centavos: int
    ressarcido_centavos: int
    forma: str


@dataclass(frozen=True)
class DadosComprovanteVenda:
    numero: int
    data: str
    cliente: str
    pagamento: str
    crediario: bool
    situacao: str
    itens: tuple[ItemComprovanteVenda, ...]
    desconto_centavos: int
    vale_centavos: int
    entrada_centavos: int
    financiado_centavos: int
    parcelas: tuple[ParcelaCriada, ...]
    devolucoes: tuple[DevolucaoDaVenda, ...]

    @property
    def quantidade(self) -> int:
        return sum(item.quantidade for item in self.itens)

    @property
    def subtotal_centavos(self) -> int:
        return sum(item.total_centavos for item in self.itens)

    @property
    def total_centavos(self) -> int:
        return max(0, self.subtotal_centavos - self.desconto_centavos)


def _parcelas_criadas(
    venda: Venda, financiado_centavos: int
) -> tuple[ParcelaCriada, ...]:
    """Parcelas como foram criadas na venda.

    Recebimentos parciais e devoluções alteram os valores guardados depois; por isso
    os valores são refeitos pela regra de ``Duplicata.criar_parcelas``, a partir do
    valor financiado. Os vencimentos não mudam e vêm das parcelas guardadas; se faltar
    algum, é calculado a partir do vencimento da 1ª parcela.
    """
    quantidade = max(1, int(venda.parcelas or 1))
    vencimentos = Duplicata.vencimentos_por_parcela(venda.id)
    inicio = date.fromisoformat(vencimentos[1]) if 1 in vencimentos else None

    def vencimento(numero: int) -> str:
        if numero in vencimentos:
            return data_br(vencimentos[numero])
        if inicio:
            return data_br(inicio + PRAZO_ENTRE_PARCELAS * (numero - 1))
        return ""

    return tuple(
        ParcelaCriada(indice + 1, vencimento(indice + 1), valor)
        for indice, valor in enumerate(
            Duplicata.dividir_em_parcelas(financiado_centavos, quantidade)
        )
    )


def buscar_dados_comprovante_venda(venda_id: int) -> DadosComprovanteVenda | None:
    """Dados do comprovante da venda, ou ``None`` se a venda não existe."""
    venda = Venda.buscar_por_id(venda_id)
    if not venda or venda.id is None:
        return None
    cliente = Cliente.buscar_por_id(venda.cliente_id) if venda.cliente_id else None
    itens = tuple(
        ItemComprovanteVenda(
            codigo=item[2],
            descricao=item[6] or "",
            tamanho=item[9] or "",
            cor=item[8] or "",
            quantidade=int(item[3] or 0),
            preco_centavos=para_centavos(item[4]),
        )
        for item in VendaRepository.buscar_itens_venda_detalhados(venda.id)
    )
    forma = venda.forma_pagamento or ""
    crediario = "credi" in forma.lower()
    desconto = para_centavos(venda.desconto)
    vale = ValeTroca.pago_ao_registrar_venda(venda.id)
    entrada = para_centavos(venda.valor_entrada)
    financiado = 0
    if crediario:
        financiado = para_centavos(venda.valor_financiado)
        if financiado <= 0:  # bancos antigos sem o valor financiado
            financiado = max(0, para_centavos(venda.total) - vale - entrada)
    pagamento = ROTULOS_PAGAMENTO.get(forma, forma)
    if crediario:
        pagamento = f"{pagamento} em {max(1, int(venda.parcelas or 1))}×"
    return DadosComprovanteVenda(
        numero=venda.id,
        data=data_br(venda.data_venda),
        cliente=cliente.nome if cliente else SEM_CLIENTE,
        pagamento=pagamento,
        crediario=crediario,
        situacao=ROTULOS_SITUACAO.get(venda.status, str(venda.status or "")),
        itens=itens,
        desconto_centavos=desconto,
        vale_centavos=vale,
        entrada_centavos=entrada,
        financiado_centavos=financiado,
        parcelas=_parcelas_criadas(venda, financiado) if crediario else (),
        devolucoes=tuple(
            DevolucaoDaVenda(
                numero=linha[0],
                data=data_br(linha[1]),
                valor_centavos=linha[2] or 0,
                abatido_centavos=linha[3] or 0,
                ressarcido_centavos=linha[4] or 0,
                forma=linha[5] or "",
            )
            for linha in Devolucao.listar_da_venda(venda.id)
        ),
    )


def _totais(dados: DadosComprovanteVenda) -> list[tuple[str, str]]:
    pares = [("Subtotal", moeda_centavos(dados.subtotal_centavos))]
    if dados.desconto_centavos:
        pares.append(("Desconto", moeda_centavos(-dados.desconto_centavos)))
    pares.append(("Total da venda", moeda_centavos(dados.total_centavos)))
    if dados.vale_centavos:
        pares.append(("Pago com vale-troca", moeda_centavos(dados.vale_centavos)))
    if dados.crediario:
        if dados.entrada_centavos:
            pares.append(("Entrada", moeda_centavos(dados.entrada_centavos)))
        pares.append(("Valor financiado", moeda_centavos(dados.financiado_centavos)))
    elif dados.vale_centavos and dados.total_centavos > dados.vale_centavos:
        pares.append(
            (
                f"Pago em {dados.pagamento}",
                moeda_centavos(dados.total_centavos - dados.vale_centavos),
            )
        )
    return pares


def desenhar_comprovante_venda(
    dados: DadosComprovanteVenda,
    destino: str | Path,
    empresa: object = None,
    emitido_em: datetime | None = None,
) -> Path:
    """Gera o PDF do comprovante a partir dos dados já reunidos."""
    modelo = ModeloPdf(
        "Comprovante de venda",
        f"Nº {dados.numero}",
        empresa=empresa,
        emitido_em=emitido_em,
    )
    secoes = [
        modelo.campos(
            "Dados da venda",
            [
                ("Cliente", dados.cliente),
                ("Data da venda", dados.data),
                ("Pagamento", dados.pagamento),
                ("Situação", dados.situacao),
            ],
        ),
        modelo.tabela(
            "Itens",
            ["Cód.", "Descrição", "Tam.", "Cor", "Qtde", "Preço unitário", "Total"],
            [
                [
                    str(item.codigo),
                    item.descricao,
                    item.tamanho,
                    item.cor,
                    str(item.quantidade),
                    moeda_centavos(item.preco_centavos),
                    moeda_centavos(item.total_centavos),
                ]
                for item in dados.itens
            ],
            [12, 72, 12, 26, 12, 24, 24],
            direita=(0, 4, 5, 6),
            centro=(2,),
            total=(
                [
                    "",
                    "Total",
                    "",
                    "",
                    str(dados.quantidade),
                    "",
                    moeda_centavos(dados.subtotal_centavos),
                ]
                if dados.itens
                else None
            ),
            vazio="Nenhum item registrado.",
        ),  # fmt: skip
    ]
    if dados.crediario:
        secoes.append(
            modelo.tabela(
                "Parcelas do crediário",
                ["Parcela", "Vencimento", "Valor"],
                [
                    [
                        f"{parcela.numero}/{len(dados.parcelas)}",
                        parcela.vencimento,
                        moeda_centavos(parcela.valor_centavos),
                    ]
                    for parcela in dados.parcelas
                ],
                [20, 30, 30],
                direita=(2,),
                centro=(0, 1),
            )
        )
    secoes.append(modelo.totais("Totais", _totais(dados)))
    if dados.devolucoes:
        secoes.append(
            modelo.tabela(
                "Devoluções",
                [
                    "Nº",
                    "Data",
                    "Devolvido",
                    "Abatido nas parcelas",
                    "Ressarcido",
                    "Forma",
                ],
                [
                    [
                        str(devolucao.numero),
                        devolucao.data,
                        moeda_centavos(devolucao.valor_centavos),
                        moeda_centavos(devolucao.abatido_centavos),
                        moeda_centavos(devolucao.ressarcido_centavos),
                        devolucao.forma,
                    ]
                    for devolucao in dados.devolucoes
                ],
                [10, 20, 25, 30, 25, 35],
                direita=(0, 2, 3, 4),
                centro=(1,),
            )  # fmt: skip
        )
    return modelo.gerar(destino, *secoes)


def _limpar_nome_arquivo(nome: str) -> str:
    """Nome sem caracteres inválidos em arquivo, com até 50 caracteres."""
    nome_limpo = re.sub(r'[<>:"/\\|?*]', "", nome)
    return re.sub(r"\s+", "_", nome_limpo.strip())[:50]


class PrintVenda:
    @staticmethod
    def gerar_comprovante(venda_id, pasta_destino="relatorios"):
        """Gera o comprovante e devolve o caminho do PDF, ou ``None`` em caso de erro.

        O nome do arquivo leva o número da venda: reimprimir a mesma venda substitui
        o arquivo, e vendas diferentes do mesmo cliente não se sobrescrevem.
        """
        try:
            dados = buscar_dados_comprovante_venda(venda_id)
            if dados is None:
                logger.warning("Venda %s não encontrada para o comprovante", venda_id)
                return None
            nome = f"venda_{dados.numero}_{_limpar_nome_arquivo(dados.cliente)}.pdf"
            caminho = desenhar_comprovante_venda(
                dados, os.path.join(pasta_destino, nome), Empresa.buscar()
            )
            logger.info(f"Comprovante de venda gerado: {caminho}")
            return str(caminho)
        except Exception:
            logger.exception("Erro ao gerar comprovante PDF da venda")
            return None
