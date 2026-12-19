"""Entrada rápida, modo Retirar e atalhos de CondicionalDialog."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QButtonGroup, QHBoxLayout, QMessageBox, QPushButton, QWidget

from mainerp.data.models.produto import Produto
from mainerp.domain.utils.helpers import calcular_subtotal
from mainerp.ui.dialogs.entrada_rapida import (
    DIGITOS_EAN,
    EntradaRapidaSaidaMixin,
    descrever_produto,
)
from mainerp.ui.dialogs.movimento_comum import repolir

__all__ = ["_CondicionalDialogQuickEntry"]


def _segmento(texto: str, dica: str) -> QPushButton:
    botao = QPushButton(texto)
    botao.setProperty("class", "segmento")
    botao.setCheckable(True)
    botao.setAutoDefault(False)
    botao.setToolTip(dica)
    # O F6 alterna; o Tab segue do código do cliente aos campos.
    botao.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return botao


class _CondicionalDialogQuickEntry(EntradaRapidaSaidaMixin):
    """Incluir (padrão) ou Retirar (F6): no Retirar, o Enter na quantidade
    tira as peças do item, que sai da condicional ao chegar a zero. O modo
    fica até o F6 ou o clique em Incluir."""

    _modo_retirar = False

    def _configurar_atalhos(self):
        """F2 cliente, F3 produto, F4 observação, F5 salvar, F6 modo, F10 desconto."""
        self.shortcut_f2 = QShortcut("F2", self)
        self.shortcut_f2.activated.connect(self._selecionar_cliente)

        self.shortcut_f3 = QShortcut("F3", self)
        self.shortcut_f3.activated.connect(self._selecionar_produto)

        self.shortcut_f4 = QShortcut("F4", self)
        self.shortcut_f4.activated.connect(self._abrir_observacao)

        self.shortcut_f5 = QShortcut("F5", self)
        self.shortcut_f5.activated.connect(self._salvar_condicional)

        self.shortcut_f6 = QShortcut("F6", self)
        self.shortcut_f6.activated.connect(
            lambda: self._definir_modo_retirar(not self._modo_retirar)
        )

        self.shortcut_f10 = QShortcut("F10", self)
        self.shortcut_f10.activated.connect(self._aplicar_desconto)

        self.shortcut_delete = QShortcut(
            QKeySequence(QKeySequence.StandardKey.Delete), self
        )
        self.shortcut_delete.activated.connect(self._remover_produto)

    def _criar_frame_entrada_rapida(self, layout) -> None:
        super()._criar_frame_entrada_rapida(layout)
        alternador = QWidget()
        alternador_layout = QHBoxLayout(alternador)
        alternador_layout.setContentsMargins(0, 0, 0, 0)
        alternador_layout.setSpacing(0)
        self.btn_incluir = _segmento("Incluir", "Incluir produtos na condicional")
        self.btn_retirar = _segmento(
            "Retirar (F6)", "Retirar peças da condicional pelo código (F6)"
        )
        self.btn_retirar.setProperty("modo", "retirar")
        grupo = QButtonGroup(alternador)
        grupo.setExclusive(True)
        for botao in (self.btn_incluir, self.btn_retirar):
            grupo.addButton(botao)
            alternador_layout.addWidget(botao)
        self.btn_incluir.setChecked(True)
        self.btn_incluir.clicked.connect(lambda: self._definir_modo_retirar(False))
        self.btn_retirar.clicked.connect(lambda: self._definir_modo_retirar(True))
        barra_layout = self.entrada_rapida.barra.layout()
        if isinstance(barra_layout, QHBoxLayout):
            barra_layout.insertWidget(0, alternador)
            barra_layout.insertSpacing(1, 8)

    def _definir_modo_retirar(self, retirar: bool) -> None:
        self._modo_retirar = retirar
        (self.btn_retirar if retirar else self.btn_incluir).setChecked(True)
        barra = self.entrada_rapida.barra
        barra.setProperty("modo", "retirar" if retirar else None)
        repolir(barra)
        self.entrada_rapida.rotulo_valor.setVisible(not retirar)
        self.entry_valor.setVisible(not retirar)
        self._buscar_produto_por_codigo()
        self.entry_codigo.setFocus()
        self.entry_codigo.selectAll()

    # ---------- Retirar

    def _item_para_retirar(self, texto: str) -> tuple[int | None, str]:
        """Linha do item com o código ou EAN digitado, ou o aviso do motivo."""
        texto = texto.strip()
        if not texto.isdigit():
            return None, f"Código inválido: {texto}"
        if len(texto) >= DIGITOS_EAN:
            ids = {p.id for p in Produto.buscar_por_ea(texto)}
        else:
            ids = {int(texto)}
        for linha, item in enumerate(self.produtos_selecionados):
            if item["id"] in ids:
                return linha, ""
        return None, f"Produto {texto} não está na condicional"

    def _buscar_produto_por_codigo(self) -> None:
        if not self._modo_retirar:
            super()._buscar_produto_por_codigo()
            return
        self._mostrar_promocao(None)
        self.entry_valor.clear()
        texto = self.entry_codigo.text().strip()
        if not texto:
            self._mostrar_info_produto("")
            return
        linha, aviso = self._item_para_retirar(texto)
        if linha is None:
            self._mostrar_info_produto(aviso, aviso=True)
            return
        item = self.produtos_selecionados[linha]
        produto = Produto.buscar_por_id(item["id"])
        descricao = descrever_produto(produto) if produto else item["nome"]
        self._mostrar_info_produto(
            f"Retira da condicional: {descricao} (na condicional: {item['quantidade']})",
            aviso=True,
        )

    def _processar_enter_codigo(self) -> None:
        if not self._modo_retirar:
            super()._processar_enter_codigo()
            return
        texto = self.entry_codigo.text().strip()
        if not texto:
            return
        if self._item_para_retirar(texto)[0] is not None:
            self.entry_quantidade.setFocus()
            self.entry_quantidade.selectAll()
        else:
            self.entry_codigo.selectAll()

    def _processar_enter_quantidade(self) -> None:
        if self._modo_retirar:
            self._retirar_item()
        else:
            super()._processar_enter_quantidade()

    def _retirar_item(self) -> None:
        """Tira a Qtde do item; o item sai da condicional ao chegar a zero."""
        linha, aviso = self._item_para_retirar(self.entry_codigo.text())
        if linha is None:
            self._mostrar_info_produto(aviso, aviso=True)
            self.entry_codigo.setFocus()
            self.entry_codigo.selectAll()
            return
        quantidade = self._ler_quantidade()
        if quantidade is None:
            return
        item = self.produtos_selecionados[linha]
        atual = int(item["quantidade"])
        if quantidade > atual:
            QMessageBox.warning(
                self,
                "Aviso",
                f"A condicional tem {atual} peça(s) de {item['nome']}.",
            )
            self.entry_quantidade.setFocus()
            self.entry_quantidade.selectAll()
            return
        if quantidade == atual:
            self.produtos_selecionados.pop(linha)
        else:
            item["quantidade"] = atual - quantidade
            item["subtotal"] = calcular_subtotal(item["preco"], atual - quantidade)
        self._atualizar_tabela()
        self._marcar_como_modificado()
        self._limpar_entrada_rapida()
