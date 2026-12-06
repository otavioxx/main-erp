"""Partes comuns dos diálogos de venda, condicional e pedido.

Os três diálogos abrem maximizados e seguem o mesmo desenho: a linha do cliente
(ou fornecedor), com código, lupa, nome e documento; a linha de entrada rápida
do produto; a barra com as ações dos itens; a tabela; e o rodapé com os totais
e os botões de confirmar e cancelar.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from mainerp.domain.utils.documentos import formatar_documento, normalizar_documento
from mainerp.ui.formulario import BotaoCampo
from mainerp.ui.listagem_modelo import aplicar_icone_botao, criar_barra

LARGURA_MINIMA = 700
ALTURA_MINIMA = 500
NOME_RODAPE = "resumo_financeiro"


class _Cadastro(Protocol):
    ativo: bool


C = TypeVar("C", bound=_Cadastro)


def maximizar(dialogo: QDialog) -> None:
    """Abre maximizado sobre o sistema; o tamanho mínimo vale ao restaurar."""
    dialogo.setMinimumSize(LARGURA_MINIMA, ALTURA_MINIMA)
    dialogo.setWindowState(dialogo.windowState() | Qt.WindowState.WindowMaximized)


def repolir(widget: QWidget) -> None:
    """Reaplica o estilo depois de mudar a classe do widget."""
    estilo = widget.style()
    if estilo is not None:
        estilo.unpolish(widget)
        estilo.polish(widget)


def _botao_acao(
    texto: str, nome_icone: str, dica: str, classe: str = "secondary"
) -> QPushButton:
    botao = QPushButton(texto)
    botao.setProperty("class", classe)
    botao.setProperty("icone_listagem", nome_icone)
    aplicar_icone_botao(botao, nome_icone)
    botao.setIconSize(QSize(16, 16))
    botao.setToolTip(dica)
    botao.setAutoDefault(False)
    # Foco só pelo Tab: o clique não tira o foco da tabela nem dos campos.
    botao.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    return botao


# ---------- Cliente ou fornecedor


@dataclass
class LinhaPessoa:
    """Código, lupa, nome e documento do cliente ou fornecedor."""

    barra: QFrame
    layout: QHBoxLayout
    codigo: QLineEdit
    lupa: QPushButton
    nome: QLabel
    documento: QLabel


def criar_linha_pessoa(titulo: str) -> LinhaPessoa:
    """Linha com o código digitável (Enter seleciona) e a lupa (F2)."""
    barra = criar_barra(f"linha_{titulo.lower()}")
    layout = QHBoxLayout(barra)
    layout.addWidget(QLabel(f"{titulo}:"))
    codigo = QLineEdit()
    codigo.setPlaceholderText("Código")
    codigo.setFixedWidth(80)
    codigo.setToolTip(f"Digite o código do {titulo.lower()} e tecle Enter")
    layout.addWidget(codigo)
    lupa = BotaoCampo(codigo)
    lupa.setProperty("icone_listagem", "search")
    aplicar_icone_botao(lupa, "search")
    lupa.setToolTip(f"Selecionar {titulo.lower()} (F2)")
    lupa.setAutoDefault(False)
    # A lupa tem o F2; o Tab vai do código direto ao campo seguinte.
    lupa.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    layout.addWidget(lupa)
    layout.addSpacing(6)
    nome = QLabel("Não selecionado")
    nome.setProperty("estiloVisual", "destaque")
    layout.addWidget(nome)
    documento = QLabel("")
    documento.setProperty("class", "muted")
    layout.addWidget(documento)
    layout.addStretch()
    return LinhaPessoa(barra, layout, codigo, lupa, nome, documento)


def descrever_documento(documento: str | None) -> str:
    """ "CPF 000.000.000-00" ou "CNPJ 00.000.000/0000-00"; vazio sem documento."""
    numeros = normalizar_documento(documento)
    if not numeros:
        return ""
    tipo = "CPF" if len(numeros) == 11 else "CNPJ"
    return f"{tipo} {formatar_documento(documento)}"


def mostrar_pessoa(
    linha: LinhaPessoa, codigo: int | None, nome: str, documento: str | None
) -> None:
    linha.codigo.setText("" if codigo is None else str(codigo))
    linha.nome.setText(nome)
    linha.documento.setText(descrever_documento(documento))
    linha.documento.setProperty("class", "muted")
    repolir(linha.documento)


def mostrar_aviso_pessoa(linha: LinhaPessoa, aviso: str, codigo: int | None) -> None:
    """Aviso no lugar do documento; o código volta ao da seleção atual."""
    linha.codigo.setText("" if codigo is None else str(codigo))
    linha.codigo.selectAll()
    linha.documento.setText(aviso)
    linha.documento.setProperty("class", "warning")
    repolir(linha.documento)


def buscar_por_codigo(
    texto: str, buscar: Callable[[int], C | None], tipo: str
) -> tuple[C | None, str]:
    """Cadastro ativo com o código digitado, ou o aviso do motivo."""
    texto = texto.strip()
    if not texto.isdigit():
        return None, f"Código inválido: {texto}"
    registro = buscar(int(texto))
    if registro is None:
        return None, f"{tipo} {texto} não encontrado"
    if not registro.ativo:
        return None, f"{tipo} {texto} está inativo"
    return registro, ""


# ---------- Ações dos itens


@dataclass
class BarraItens:
    barra: QFrame
    adicionar: QPushButton
    alterar: QPushButton
    remover: QPushButton
    observacao: QPushButton


def criar_barra_itens() -> BarraItens:
    """Adicionar (F3), Alterar qtde (Enter), Remover (Delete) e Observação (F4)."""
    barra = criar_barra("barra_itens")
    layout = QHBoxLayout(barra)
    adicionar = _botao_acao("Adicionar (F3)", "plus", "Buscar e adicionar produto (F3)")
    alterar = _botao_acao(
        "Alterar qtde (Enter)",
        "pencil",
        "Alterar a quantidade do item selecionado (Enter ou duplo clique)",
    )
    remover = _botao_acao(
        "Remover (Delete)",
        "trash-2",
        "Remover o item selecionado (Delete)",
        "danger",
    )
    observacao = _botao_acao("Observação (F4)", "file-text", "Observação (F4)")
    separador = QFrame()
    separador.setProperty("class", "separador-acoes")
    separador.setFixedSize(1, 22)
    layout.addWidget(adicionar)
    layout.addWidget(alterar)
    layout.addWidget(separador)
    layout.addWidget(remover)
    layout.addStretch()
    layout.addWidget(observacao)
    return BarraItens(barra, adicionar, alterar, remover, observacao)


def marcar_observacao(botao: QPushButton, observacao: str) -> None:
    """O botão mostra ✓ quando há observação; a dica traz o texto."""
    texto = observacao.strip()
    botao.setText("Observação (F4) ✓" if texto else "Observação (F4)")
    botao.setToolTip(texto or "Observação (F4)")


# ---------- Rodapé


@dataclass
class Rodape:
    widget: QWidget
    modificacoes: QLabel
    contagem: QLabel


def texto_contagem(itens: Iterable[Mapping[str, Any]]) -> str:
    """ "3 itens · 5 peças": linhas da tabela e soma das quantidades."""
    lista = list(itens)
    pecas = sum(int(item["quantidade"]) for item in lista)
    rotulo_itens = "item" if len(lista) == 1 else "itens"
    rotulo_pecas = "peça" if pecas == 1 else "peças"
    return f"{len(lista)} {rotulo_itens} · {pecas} {rotulo_pecas}"


def criar_rodape(
    acao: QPushButton,
    valores: Sequence[tuple[str, QLabel]],
    total: QLabel,
    confirmar: QPushButton,
    cancelar: QPushButton,
) -> Rodape:
    """Ação do fluxo e aviso à esquerda; contagem, totais e botões à direita."""
    widget = QWidget()
    widget.setObjectName(NOME_RODAPE)
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(acao)
    modificacoes = QLabel("")
    modificacoes.setProperty("class", "warning")
    modificacoes.setVisible(False)
    layout.addWidget(modificacoes)
    layout.addStretch()
    contagem = QLabel(texto_contagem([]))
    contagem.setProperty("class", "muted")
    layout.addWidget(contagem)
    for rotulo, valor in valores:
        layout.addSpacing(12)
        layout.addWidget(QLabel(rotulo))
        layout.addWidget(valor)
    layout.addSpacing(12)
    layout.addWidget(QLabel("Total:"))
    total.setProperty("class", "valor-total")
    layout.addWidget(total)
    layout.addSpacing(16)
    layout.addWidget(confirmar)
    layout.addWidget(cancelar)
    return Rodape(widget, modificacoes, contagem)
