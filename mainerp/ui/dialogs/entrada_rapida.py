"""Entrada rápida de produtos nos diálogos de venda, condicional e pedido.

A linha tem "Código ou EAN", Qtde e o valor unitário (preço na venda e na
condicional, custo no pedido). Enter no código busca o produto e passa à
quantidade; Enter na quantidade passa ao valor; Enter no valor inclui o item e
volta ao código. A descrição do produto encontrado, ou o aviso, aparece ao
lado dos campos. Também altera a quantidade do item selecionado (Enter ou duplo
clique na tabela).
"""

from dataclasses import dataclass

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QShortcut
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.data.models.produto import Produto
from mainerp.data.money import de_centavos, para_centavos_localizado
from mainerp.domain.utils.helpers import calcular_subtotal, formatar_moeda
from mainerp.ui.dialogs.movimento_comum import repolir
from mainerp.ui.dialogs.quantidade_dialog import (
    MAXIMO_QUANTIDADE,
    confirmar_estoque,
    solicitar_quantidade,
)
from mainerp.ui.listagem_modelo import criar_barra
from mainerp.ui.mixins.component_mixin import ComponentMixin

__all__ = [
    "DIGITOS_EAN",
    "EntradaRapida",
    "EntradaRapidaMixin",
    "EntradaRapidaSaidaMixin",
    "buscar_produto_por_texto",
    "criar_entrada_rapida",
]

# Códigos com 8 dígitos ou mais são EAN-8, EAN-13 ou GTIN-14; os códigos
# internos dos produtos são bem menores.
DIGITOS_EAN = 8


@dataclass
class EntradaRapida:
    barra: QFrame
    codigo: QLineEdit
    quantidade: QLineEdit
    valor: QLineEdit
    rotulo_valor: QLabel
    info: QLabel


def criar_entrada_rapida(rotulo_valor: str) -> EntradaRapida:
    """Produto (código ou EAN), Qtde, valor unitário e a informação ao lado."""
    barra = criar_barra("entrada_rapida")
    layout = QHBoxLayout(barra)

    layout.addWidget(QLabel("Produto:"))
    codigo = QLineEdit()
    codigo.setPlaceholderText("Código ou EAN")
    codigo.setToolTip("Código do produto ou código de barras (EAN); Enter busca")
    codigo.setFixedWidth(150)
    layout.addWidget(codigo)

    layout.addWidget(QLabel("Qtde:"))
    quantidade = QLineEdit("1")
    quantidade.setFixedWidth(60)
    layout.addWidget(quantidade)

    rotulo = QLabel(f"{rotulo_valor}:")
    layout.addWidget(rotulo)
    valor = QLineEdit()
    valor.setPlaceholderText("R$ 0,00")
    valor.setFixedWidth(110)
    layout.addWidget(valor)

    info = QLabel("")
    info.setProperty("class", "muted")
    layout.addWidget(info, 1)
    return EntradaRapida(barra, codigo, quantidade, valor, rotulo, info)


def buscar_produto_por_texto(texto: str) -> tuple[Produto | None, str]:
    """Produto ativo com o código ou EAN digitado, ou o aviso do motivo."""
    texto = texto.strip()
    if not texto.isdigit():
        return None, f"Código inválido: {texto}"
    if len(texto) >= DIGITOS_EAN:
        produtos = Produto.buscar_por_ea(texto)
        ativos = [p for p in produtos if p.ativo]
        if not produtos:
            return None, f"Nenhum produto com o EAN {texto}"
        if not ativos:
            return None, f"Produto do EAN {texto} está inativo"
        return ativos[0], ""
    produto = Produto.buscar_por_id(int(texto))
    if produto is None:
        return None, f"Produto {texto} não encontrado"
    if not produto.ativo:
        return None, f"Produto {texto} está inativo"
    return produto, ""


def descrever_produto(produto: Produto) -> str:
    """Nome, cor e tamanho: "BLUSA - AZUL - M"."""
    partes = [produto.nome, produto.cor, produto.tamanho]
    return " - ".join(p for p in partes if p)


class EntradaRapidaMixin(ComponentMixin):
    """Fluxo da linha de entrada rápida; as subclasses definem o valor e a inclusão.

    Espera ``entry_codigo``, ``entry_quantidade``, ``entry_valor`` e
    ``label_produto_encontrado`` no diálogo.
    """

    ROTULO_CAMPO = "Valor unit."
    ROTULO_VALOR = "valor unitário"
    CHAVE_PRECO = "preco"

    def _criar_frame_entrada_rapida(self, layout) -> None:
        """Linha de entrada rápida, ligada ao fluxo do Enter."""
        entrada = criar_entrada_rapida(self.ROTULO_CAMPO)
        self.entrada_rapida = entrada
        self.entry_codigo = entrada.codigo
        self.entry_quantidade = entrada.quantidade
        self.entry_valor = entrada.valor
        self.label_produto_encontrado = entrada.info

        self.entry_codigo.returnPressed.connect(self._processar_enter_codigo)
        self.entry_codigo.textChanged.connect(self._buscar_produto_por_codigo)
        self.entry_quantidade.returnPressed.connect(self._processar_enter_quantidade)
        self.entry_valor.returnPressed.connect(self._processar_enter_valor)
        for campo in (self.entry_codigo, self.entry_quantidade, self.entry_valor):
            campo.textChanged.connect(self._marcar_como_modificado)
        layout.addWidget(entrada.barra)

    # ---------- Pontos de ajuste

    def _valor_sugerido(self, produto: Produto) -> float:
        raise NotImplementedError

    def _aviso_produto(self, produto: Produto) -> str:
        """Atenção sobre o produto, na cor de aviso; não impede incluir."""
        return ""

    def _incluir_item_rapido(
        self, produto: Produto, quantidade: int, valor: float
    ) -> bool:
        """Inclui o item; ``False`` mantém os campos para correção."""
        raise NotImplementedError

    def _confirmar_aumento(self, produto_id: int, extra: int, atual: int) -> bool:
        """Confere o aumento da quantidade de um item (no pedido, sempre pode)."""
        return True

    # ---------- Informação ao lado dos campos

    def _mostrar_info_produto(self, texto: str, aviso: bool = False) -> None:
        label = self.label_produto_encontrado
        label.setText(texto)
        label.setProperty("class", "warning" if aviso else "muted")
        repolir(label)

    def _limpar_info_produto(self) -> None:
        self._mostrar_info_produto("")
        self.entry_valor.clear()

    def _exibir_produto_encontrado(self, produto: Produto) -> None:
        """Mostra só a descrição do produto, ou a atenção sobre ele."""
        aviso = self._aviso_produto(produto)
        if aviso:
            texto = f"{descrever_produto(produto)}: {aviso}"
            self._mostrar_info_produto(texto, aviso=True)
            return
        self._mostrar_info_produto(descrever_produto(produto))

    def _buscar_e_validar_produto(self, codigo_texto: str) -> Produto | None:
        """Busca o produto e mostra o resultado; ``None`` se não encontrar."""
        produto, aviso = buscar_produto_por_texto(codigo_texto)
        if produto is None:
            self._mostrar_info_produto(aviso, aviso=True)
            self.entry_valor.clear()
            return None
        self._exibir_produto_encontrado(produto)
        return produto

    # ---------- Campos

    def _buscar_produto_por_codigo(self) -> None:
        """Ao digitar: mostra o produto e sugere o valor unitário."""
        codigo_texto = self.entry_codigo.text().strip()
        if not codigo_texto:
            self._limpar_info_produto()
            return
        produto = self._buscar_e_validar_produto(codigo_texto)
        if produto is None:
            return
        valor = self._valor_sugerido(produto)
        if valor > 0:
            self._preencher_valor(valor)
        else:
            self.entry_valor.clear()

    def _preencher_valor(self, valor: float) -> None:
        self.entry_valor.setText(f"{valor:.2f}".replace(".", ","))

    def _processar_enter_codigo(self) -> None:
        """Enter no código: com produto válido, vai para a quantidade."""
        codigo_texto = self.entry_codigo.text().strip()
        if not codigo_texto:
            return
        if self._buscar_e_validar_produto(codigo_texto) is not None:
            self.entry_quantidade.setFocus()
            self.entry_quantidade.selectAll()
        else:
            self.entry_codigo.selectAll()

    def _ler_quantidade(self) -> int | None:
        texto = self.entry_quantidade.text().strip() or "1"
        self.entry_quantidade.setText(texto)
        try:
            quantidade = int(texto)
        except ValueError:
            QMessageBox.warning(self, "Aviso", "Quantidade deve ser um número inteiro.")
            quantidade = 0
        else:
            if quantidade <= 0:
                QMessageBox.warning(
                    self, "Aviso", "A quantidade deve ser maior que zero."
                )
        if quantidade <= 0:
            self.entry_quantidade.setFocus()
            self.entry_quantidade.selectAll()
            return None
        return quantidade

    def _processar_enter_quantidade(self) -> None:
        """Enter na quantidade: confere e vai para o valor."""
        if self._ler_quantidade() is not None:
            self.entry_valor.setFocus()
            self.entry_valor.selectAll()

    def _processar_enter_valor(self) -> None:
        """Enter no valor: inclui o item e volta para o código."""
        self._adicionar_produto_entrada_rapida()

    def _adicionar_produto_entrada_rapida(self) -> None:
        codigo_texto = self.entry_codigo.text().strip()
        if not codigo_texto:
            QMessageBox.warning(self, "Aviso", "Digite o código do produto.")
            self.entry_codigo.setFocus()
            return
        produto = self._buscar_e_validar_produto(codigo_texto)
        if produto is None:
            self.entry_codigo.setFocus()
            self.entry_codigo.selectAll()
            return
        quantidade = self._ler_quantidade()
        if quantidade is None:
            return
        valor_texto = self.entry_valor.text().strip()
        try:
            valor = float(de_centavos(para_centavos_localizado(valor_texto)))
        except ValueError:
            valor = 0.0
        if valor <= 0:
            QMessageBox.warning(
                self, "Aviso", f"O {self.ROTULO_VALOR} deve ser maior que zero."
            )
            self.entry_valor.setFocus()
            self.entry_valor.selectAll()
            return
        try:
            incluido = self._incluir_item_rapido(produto, quantidade, valor)
        except Exception as e:
            registrar_excecao(
                __name__,
                "Exception handled in EntradaRapidaMixin._adicionar_produto_entrada_rapida",
            )
            QMessageBox.warning(self, "Erro", f"Erro ao adicionar produto: {e!s}")
            return
        if incluido:
            self._limpar_entrada_rapida()

    def _limpar_entrada_rapida(self) -> None:
        """Limpa os campos e volta ao código para o próximo item."""
        self.entry_codigo.clear()
        self.entry_quantidade.setText("1")
        self.entry_valor.clear()
        self._mostrar_info_produto("")
        self.entry_codigo.setFocus()

    # ---------- Quantidade do item selecionado

    def _alterar_quantidade(self) -> None:
        """Alterar qtde (Enter ou duplo clique): nova quantidade do item."""
        linha = self.tabela_produtos.currentRow()
        if not 0 <= linha < len(self.produtos_selecionados):
            QMessageBox.warning(self, "Seleção", "Selecione um item.")
            return
        item = self.produtos_selecionados[linha]
        atual = int(item["quantidade"])
        nova = solicitar_quantidade(self, item["nome"], MAXIMO_QUANTIDADE, valor=atual)
        if nova is None or nova == atual:
            return
        if nova > atual and not self._confirmar_aumento(
            int(item["id"]), nova - atual, atual
        ):
            return
        item["quantidade"] = nova
        item["subtotal"] = calcular_subtotal(item[self.CHAVE_PRECO], nova)
        self._atualizar_tabela()
        self.tabela_produtos.selectRow(linha)
        self._marcar_como_modificado()

    def _configurar_comportamento_enter(self) -> None:
        """Nenhum botão padrão: o Enter fica com os campos."""
        for botao in self.findChildren(QPushButton):
            botao.setAutoDefault(False)
            botao.setDefault(False)


class EntradaRapidaSaidaMixin(EntradaRapidaMixin):
    """Venda e condicional: preço de venda, promoção e estoque disponível.

    O preço normal vem preenchido; com promoção válida no dia, o botão ao lado
    do valor (F7) troca para o promocional.
    """

    ROTULO_CAMPO = "Preço unit."
    ROTULO_VALOR = "valor de venda"
    _preco_promocional: float | None = None

    def _criar_frame_entrada_rapida(self, layout) -> None:
        super()._criar_frame_entrada_rapida(layout)
        self.btn_promocao = QPushButton()
        self.btn_promocao.setProperty("class", "secondary")
        self.btn_promocao.setToolTip("Usar o preço promocional neste item (F7)")
        # O clique não tira o cursor do campo em que o usuário está.
        self.btn_promocao.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_promocao.clicked.connect(self._usar_preco_promocional)
        self.btn_promocao.hide()
        barra_layout = self.entrada_rapida.barra.layout()
        if isinstance(barra_layout, QHBoxLayout):
            barra_layout.insertWidget(barra_layout.count() - 1, self.btn_promocao)
        self.shortcut_f7 = QShortcut("F7", self)
        self.shortcut_f7.activated.connect(self._usar_preco_promocional)

    def _mostrar_promocao(self, preco: float | None) -> None:
        """Mostra o botão com o preço promocional, ou o esconde sem promoção."""
        self._preco_promocional = preco
        if preco is not None:
            self.btn_promocao.setText(f"Promoção: {formatar_moeda(preco)} (F7)")
        self.btn_promocao.setVisible(preco is not None)

    def _usar_preco_promocional(self) -> None:
        if self._preco_promocional is not None:
            self._preencher_valor(self._preco_promocional)

    def _buscar_produto_por_codigo(self) -> None:
        self._mostrar_promocao(None)
        super()._buscar_produto_por_codigo()

    def _exibir_produto_encontrado(self, produto: Produto) -> None:
        super()._exibir_produto_encontrado(produto)
        self._mostrar_promocao(
            produto.preco_promocional if produto.promocao_vigente() else None
        )

    def _valor_sugerido(self, produto: Produto) -> float:
        return produto.preco_venda

    def _aviso_produto(self, produto: Produto) -> str:
        if produto.preco_venda <= 0:
            return "sem preço de venda"
        if self._calcular_estoque_disponivel(produto) <= 0:
            return "sem estoque disponível"
        return ""

    def _confirmar_aumento(self, produto_id: int, extra: int, atual: int) -> bool:
        produto = Produto.buscar_por_id(produto_id)
        if produto is None:
            return False
        return confirmar_estoque(
            self,
            produto,
            extra,
            ja_selecionada=atual,
            ignorar_condicional_id=self._reserva_ignorada(),
        )

    def _incluir_item_rapido(
        self, produto: Produto, quantidade: int, valor: float
    ) -> bool:
        # Com estoque negativo permitido, a confirmação fica em _adicionar_produto.
        disponivel = self._calcular_estoque_disponivel(produto)
        if not Produto.estoque_negativo_permitido():
            if disponivel <= 0:
                self._avisar_sem_estoque(produto)
                return False
            if quantidade > disponivel:
                QMessageBox.warning(
                    self,
                    "Estoque insuficiente",
                    f"Quantidade solicitada ({quantidade}) maior que o estoque "
                    f"disponível ({disponivel}).",
                )
                self.entry_quantidade.setFocus()
                self.entry_quantidade.selectAll()
                return False
        # Cópia com o preço digitado, só para este movimento.
        item = Produto(
            id=produto.id,
            nome=produto.nome,
            preco_custo=produto.preco_custo,
            preco_venda=valor,
            estoque=produto.estoque,
            fornecedor_id=produto.fornecedor_id,
            ativo=produto.ativo,
            tamanho=produto.tamanho,
            cor=produto.cor,
            ea=produto.ea,
            referencia=produto.referencia,
        )
        self._adicionar_produto(item, quantidade)
        return True
