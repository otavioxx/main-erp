"""Janela padrão para informar quantidades inteiras."""

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QAbstractSpinBox, QDialog, QInputDialog, QLineEdit

from mainerp.data.models.produto import Produto
from mainerp.domain.utils.helpers import configurar_digitacao_numerica, formatar_data
from mainerp.ui.theme_tokens import DIMENSOES

JANELA_FIXA = (
    Qt.WindowType.Dialog
    | Qt.WindowType.CustomizeWindowHint
    | Qt.WindowType.WindowTitleHint
    | Qt.WindowType.WindowCloseButtonHint
    | Qt.WindowType.MSWindowsFixedSizeDialogHint
)


def nome_com_variacao(nome: str, cor: str | None = None, tamanho: str | None = None):
    """Nome do produto seguido da cor e do tamanho, quando informados."""
    return " ".join(parte for parte in (nome, cor, tamanho) if parte)


MAXIMO_RESERVAS_LISTADAS = 5


def mensagem_sem_estoque(
    produto: Produto, acao: str, ignorar_condicional_id: int | None = None
) -> str:
    """Explica por que o produto não tem unidades livres.

    Quando o estoque está todo reservado, lista as condicionais ativas que o
    reservam, para o usuário encerrar a condicional em vez de mexer no estoque.
    `acao` completa a frase: "vendido" ou "incluído na condicional".
    """
    sem_estoque = f"O produto '{produto.nome}' está sem estoque e não pode ser {acao}."
    if int(produto.estoque or 0) <= 0 or produto.id is None:
        return sem_estoque
    reservas = produto.listar_reservas_em_condicionais(
        produto.id, ignorar_condicional_id
    )
    if not reservas:
        return sem_estoque

    hoje = date.today().isoformat()
    linhas = []
    for condicional_id, cliente, prevista, quantidade in reservas[
        :MAXIMO_RESERVAS_LISTADAS
    ]:
        unidades = "1 unidade" if quantidade == 1 else f"{quantidade} unidades"
        detalhes = [f"cliente {cliente}"] if cliente else []
        if prevista:
            atraso = ", atrasada" if str(prevista) < hoje else ""
            detalhes.append(f"devolução prevista em {formatar_data(prevista)}{atraso}")
        complemento = f" ({', '.join(detalhes)})" if detalhes else ""
        linhas.append(f"• {unidades} na condicional #{condicional_id}{complemento}")
    restantes = len(reservas) - MAXIMO_RESERVAS_LISTADAS
    if restantes > 0:
        linhas.append(f"• e mais {restantes} condicional(is)")

    return (
        f"O produto '{produto.nome}' não pode ser {acao}: todo o estoque "
        "está reservado em condicionais.\n\n"
        + "\n".join(linhas)
        + '\n\nPara liberar, use "Marcar Devolvida" ou "Converter em Venda" '
        "na tela Condicionais."
    )


def ajustar_recuo_campo_numerico(dialogo: QInputDialog) -> None:
    """Aplica ao campo numérico do diálogo o recuo interno padrão."""
    campo = dialogo.findChild(QAbstractSpinBox)
    editor = campo.findChild(QLineEdit) if campo is not None else None
    if editor is None:
        raise RuntimeError("Campo numérico sem editor de texto.")
    editor.setTextMargins(DIMENSOES.espacamento, 0, DIMENSOES.espacamento, 0)


def digitar_valor_no_dialogo(dialogo: QInputDialog) -> None:
    """Faz o campo numérico do diálogo aceitar o valor só pela digitação.

    Chame depois de configurar o diálogo: ``setIntStep``/``setDoubleStep``
    redefinem o passo.
    """
    for campo in dialogo.findChildren(QAbstractSpinBox):
        configurar_digitacao_numerica(campo)


def solicitar_quantidade(
    parent, rotulo: str, maximo: int, *, minimo: int = 1, valor: int = 1
) -> int | None:
    """Pede uma quantidade entre ``minimo`` e ``maximo``.

    Retorna ``None`` se o usuário cancelar.
    """
    dialogo = QInputDialog(parent)
    dialogo.setWindowTitle("Quantidade")
    dialogo.setLabelText(rotulo)
    dialogo.setIntRange(minimo, maximo)
    dialogo.setIntValue(min(max(valor, minimo), maximo))
    ajustar_recuo_campo_numerico(dialogo)
    digitar_valor_no_dialogo(dialogo)
    dialogo.setWindowFlags(JANELA_FIXA)
    dialogo.setFixedSize(400, 150)
    if dialogo.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialogo.intValue()
