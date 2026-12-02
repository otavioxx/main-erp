"""Convenções visuais dos formulários."""

from PyQt6.QtWidgets import QDialogButtonBox, QWidget

DICA_DATA_INVALIDA = "Data inválida. Use DD/MM/AAAA."


def configurar_botoes_formulario(botoes: QDialogButtonBox) -> None:
    confirmar = botoes.button(QDialogButtonBox.StandardButton.Ok)
    cancelar = botoes.button(QDialogButtonBox.StandardButton.Cancel)
    if confirmar is None or cancelar is None:
        raise RuntimeError("Não foi possível criar os botões do formulário.")
    confirmar.setProperty("class", "primary")
    cancelar.setProperty("class", "secondary")


def marcar_campo_invalido(campo: QWidget, dica: str | None) -> None:
    """Destaca o campo como inválido e explica o motivo na dica; ``None`` limpa.

    A dica evita que o erro dependa apenas da cor. A dica anterior do campo é
    restaurada quando o erro é removido.
    """
    invalido = dica is not None
    marcado = campo.property("class") == "error"
    if not invalido and not marcado:
        return
    if invalido and not marcado:
        campo.setProperty("dicaOriginal", campo.toolTip())
    campo.setProperty("class", "error" if invalido else "")
    campo.setToolTip(dica if invalido else str(campo.property("dicaOriginal") or ""))
    style = campo.style()
    if style is not None:
        style.unpolish(campo)
        style.polish(campo)
    campo.update()
