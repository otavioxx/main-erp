"""
Dialog de Produto - Otimizado para novo sistema de estilos com Cadastro em Lote
"""

import logging
from datetime import date

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.exceptions import DadoInvalido
from mainerp.data.database import normalizar_opcao
from mainerp.data.models.fornecedor import Fornecedor
from mainerp.data.models.movimentacao_estoque import TIPOS, MovimentacaoEstoque
from mainerp.data.models.opcao_produto import (
    CLASSIFICACOES,
    Colecao,
    Cor,
    Grupo,
    OpcaoProduto,
    Subgrupo,
    Tamanho,
)
from mainerp.data.models.produto import Produto
from mainerp.data.money import de_centavos, para_centavos
from mainerp.domain.utils.helpers import (
    converter_data_string,
    data_br,
    formatar_moeda,
)
from mainerp.domain.utils.produto_utils import (
    calcular_markup,
    centavos_por_markup,
    formatar_percentual,
    preco_por_markup,
)
from mainerp.ui.dialogs.ajuste_estoque_dialog import AjusteEstoqueDialog
from mainerp.ui.dialogs.opcoes_produto_dialog import OpcoesProdutoDialog
from mainerp.ui.formulario import (
    BotaoCampo,
    CampoData,
    NavegacaoEnter,
    SelectAllDoubleSpinBox,
    SelectAllLineEdit,
    ajustar_recuo_campo_numerico,
    aplicar_maiuscula_formulario,
    configurar_botoes_formulario,
)
from mainerp.ui.icones import icone
from mainerp.ui.listagem_modelo import LINHAS_VISIVEIS_FILTRO
from mainerp.ui.styles import cores_ativas
from mainerp.ui.tabela import configurar_interacao_listagem, fixar_altura_linhas

logger = logging.getLogger(__name__)

TECLAS_APAGAR = (Qt.Key.Key_Backspace, Qt.Key.Key_Delete)


class ListaSuspensa(QComboBox):
    """Lista sem digitação livre; Backspace ou Delete deixam o campo em branco.

    O clique abre a lista; digitar o começo de um nome, com o campo em foco ou a
    lista aberta, vai ao item correspondente sem alterar o texto. O apagar vale
    com a lista fechada ou aberta. A primeira opção é a vazia.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setMaxVisibleItems(LINHAS_VISIVEIS_FILTRO)
        self.setMinimumHeight(35)
        lista = self.view()
        if lista is not None:
            lista.installEventFilter(self)

    def _apagar(self, evento: QKeyEvent) -> bool:
        if evento.key() not in TECLAS_APAGAR:
            return False
        self.hidePopup()
        self.setCurrentIndex(0)
        return True

    def keyPressEvent(self, e: QKeyEvent | None) -> None:
        if e is None or not self._apagar(e):
            super().keyPressEvent(e)

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if (
            a0 is not None
            and a0 is self.view()
            and isinstance(a1, QKeyEvent)
            and a1.type() == QEvent.Type.KeyPress
            and self._apagar(a1)
        ):
            return True
        return super().eventFilter(a0, a1)


class ProdutoDialog(QDialog):
    """Dialog para cadastro/edição de produtos"""

    def __init__(self, produto=None, parent=None):
        super().__init__(parent)
        self.produto = produto or Produto()
        self.produto_original = None  # Para armazenar dados do produto original
        self.ultimo_produto_salvo_id = (
            None  # Para armazenar ID do último produto salvo no lote
        )
        # Algo já foi gravado sem o Salvar: nome de lista trocado pelo "+" ou
        # estoque ajustado. A tela Produtos recarrega mesmo se cancelar.
        self.dados_alterados = False
        self.campos_navegacao = []  # Lista de campos para navegação com Tab/Enter
        self._init_ui()

        aplicar_maiuscula_formulario(self)
        self._configurar_navegacao()
        # Sem isto, na edição o foco inicial ficaria na barra de abas.
        self.nome_edit.setFocus()
        self.nome_edit.selectAll()

    def _init_ui(self):
        """Inicializa interface otimizada"""
        self.setWindowTitle("Cadastro de Produto")
        self.setMinimumWidth(1040 if self.produto.id is not None else 720)

        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        conteudo_layout = QHBoxLayout()
        conteudo_layout.setSpacing(12)

        if self.produto.id is not None:
            self._criar_grupo_entradas(conteudo_layout)

        formulario_layout = QVBoxLayout()
        formulario_layout.setSpacing(12)

        # Informações básicas
        self._criar_grupo_info(formulario_layout)

        # Valores e estoque
        self._criar_grupo_valores(formulario_layout)

        # Status e opções
        self._criar_status_e_opcoes(formulario_layout)

        if self.produto.id is not None:
            self._criar_abas(conteudo_layout, formulario_layout)
        else:
            conteudo_layout.addLayout(formulario_layout, 1)
        layout.addLayout(conteudo_layout)

        # Botões
        self._criar_botoes(layout)

        self.setLayout(layout)

    def _criar_grupo_info(self, layout):
        """Cria grupo de informações básicas"""
        grupo_info = QGroupBox("Informações do Produto")

        info_layout = QVBoxLayout()
        info_layout.setSpacing(6)

        # Nome
        info_layout.addWidget(QLabel("Nome*:"))
        self.nome_edit = SelectAllLineEdit(self.produto.nome)
        self.nome_edit.setPlaceholderText("Nome completo do produto")
        self.nome_edit.setMinimumHeight(35)
        self.campos_navegacao.append(self.nome_edit)
        info_layout.addWidget(self.nome_edit)

        # Layout horizontal para campos menores
        row1_layout = QHBoxLayout()

        # Cor antes de Tamanho, na mesma ordem das tabelas de produtos
        cor_layout = QVBoxLayout()
        exigidos = Produto.campos_obrigatorios()
        cor_layout.addWidget(QLabel("Cor*:" if "cor" in exigidos else "Cor:"))
        self.cor_combo, self.btn_cores = self._criar_lista_opcoes(
            cor_layout, Cor, self.produto.cor
        )

        # Tamanho
        tamanho_layout = QVBoxLayout()
        tamanho_layout.addWidget(
            QLabel("Tamanho*:" if "tamanho" in exigidos else "Tamanho:")
        )
        self.tamanho_combo, self.btn_tamanhos = self._criar_lista_opcoes(
            tamanho_layout, Tamanho, self.produto.tamanho
        )

        row1_layout.addLayout(cor_layout)
        row1_layout.addLayout(tamanho_layout)
        info_layout.addLayout(row1_layout)

        # Layout horizontal para segunda linha
        row2_layout = QHBoxLayout()

        # EA
        ea_layout = QVBoxLayout()
        ea_layout.addWidget(QLabel("EAN:"))
        self.ea_edit = SelectAllLineEdit(self.produto.ea or "")
        self.ea_edit.setPlaceholderText("Em branco: gerado ao salvar")
        self.ea_edit.setToolTip(
            "EAN de 13 dígitos. Em branco, o PLUMA gera um EAN único a partir "
            "do código do produto."
        )
        self.ea_edit.setMinimumHeight(35)
        self.campos_navegacao.append(self.ea_edit)
        ea_layout.addWidget(self.ea_edit)

        # Referência
        ref_layout = QVBoxLayout()
        ref_layout.addWidget(QLabel("Referência:"))
        self.referencia_edit = SelectAllLineEdit(self.produto.referencia or "")
        self.referencia_edit.setPlaceholderText("Código do fornecedor")
        self.referencia_edit.setMinimumHeight(35)
        self.campos_navegacao.append(self.referencia_edit)
        ref_layout.addWidget(self.referencia_edit)

        row2_layout.addLayout(ea_layout)
        row2_layout.addLayout(ref_layout)
        info_layout.addLayout(row2_layout)

        # Duas colunas: Grupo e Subgrupo; Coleção e Fornecedor.
        self.classificacao_combos: dict[str, ListaSuspensa] = {}
        row3_layout = QHBoxLayout()
        for modelo in (Grupo, Subgrupo):
            self._criar_campo_classificacao(row3_layout, modelo)
        info_layout.addLayout(row3_layout)

        row4_layout = QHBoxLayout()
        self._criar_campo_classificacao(row4_layout, Colecao)
        fornecedor_layout = QVBoxLayout()
        self._criar_campo_fornecedor(fornecedor_layout)
        row4_layout.addLayout(fornecedor_layout, 1)
        info_layout.addLayout(row4_layout)

        grupo_info.setLayout(info_layout)
        layout.addWidget(grupo_info)

    def _criar_grupo_valores(self, layout):
        """Cria grupo de valores e estoque"""
        grupo_valores = QGroupBox("Valores e Estoque")

        valores_layout = QVBoxLayout()
        valores_layout.setSpacing(6)

        # Custo, markup e venda lado a lado: o cadastro precisa caber na tela
        # em 150%.
        precos_layout = QHBoxLayout()
        custo_layout = QVBoxLayout()
        markup_layout = QVBoxLayout()
        venda_layout = QVBoxLayout()
        for coluna in (custo_layout, markup_layout, venda_layout):
            precos_layout.addLayout(coluna, 1)
        valores_layout.addLayout(precos_layout)

        # Preço custo
        custo_layout.addWidget(QLabel("Preço de Custo:"))
        self.preco_custo_spin = SelectAllDoubleSpinBox()
        self.preco_custo_spin.setMaximum(999999.99)
        self.preco_custo_spin.setValue(self.produto.preco_custo)
        ajustar_recuo_campo_numerico(self.preco_custo_spin)
        # NoButtons com o QSS do Qt reduz o editor interno a um pixel;
        # o tema já oculta os botões sem alterar o modo do controle.
        self.preco_custo_spin.setMinimumHeight(35)
        self.campos_navegacao.append(self.preco_custo_spin)
        custo_layout.addWidget(self.preco_custo_spin)

        # Markup: calcula a venda a partir do custo, e é recalculado pela venda.
        rotulo_markup = QLabel("Markup (% sobre o custo):")
        rotulo_markup.setMinimumWidth(1)  # o rótulo não alarga a coluna do markup
        markup_layout.addWidget(rotulo_markup)
        self.markup_spin = SelectAllDoubleSpinBox()
        self.markup_spin.setRange(-100, 99999.99)
        self.markup_spin.setDecimals(2)
        ajustar_recuo_campo_numerico(self.markup_spin)
        self.markup_spin.setMinimumHeight(35)
        self.campos_navegacao.append(self.markup_spin)
        markup_layout.addWidget(self.markup_spin)

        # Preço venda
        venda_layout.addWidget(QLabel("Preço de Venda:"))
        self.preco_venda_spin = SelectAllDoubleSpinBox()
        self.preco_venda_spin.setMaximum(999999.99)
        self.preco_venda_spin.setValue(self.produto.preco_venda)
        ajustar_recuo_campo_numerico(self.preco_venda_spin)
        self.preco_venda_spin.setMinimumHeight(35)
        self.campos_navegacao.append(self.preco_venda_spin)
        venda_layout.addWidget(self.preco_venda_spin)
        self.preco_minimo_label = QLabel()
        self.preco_minimo_label.setWordWrap(True)
        valores_layout.addWidget(self.preco_minimo_label)

        self._sincronizando_precos = False
        self.preco_custo_spin.valueChanged.connect(self._precos_alterados)
        self.preco_venda_spin.valueChanged.connect(self._precos_alterados)
        self.markup_spin.valueChanged.connect(self._markup_alterado)
        self._precos_alterados()

        # Grade: campos de alturas diferentes ficam alinhados com os rótulos.
        promocao_layout = QGridLayout()
        self._criar_campos_promocao(promocao_layout)
        valores_layout.addLayout(promocao_layout)

        # Estoque (apenas para edição), ao lado da promoção
        if self.produto.id is not None:
            promocao_layout.addWidget(QLabel("Estoque:"), 0, 3)
            promocao_layout.addLayout(self._criar_campo_estoque(), 1, 3)
            promocao_layout.setColumnStretch(3, 1)

        grupo_valores.setLayout(valores_layout)
        layout.addWidget(grupo_valores)

    def _criar_campos_promocao(self, grade: QGridLayout) -> None:
        """Preço promocional e período, opcionais; zero é sem promoção."""
        self.preco_promocional_spin = SelectAllDoubleSpinBox()
        self.preco_promocional_spin.setMaximum(999999.99)
        self.preco_promocional_spin.setValue(self.produto.preco_promocional or 0)
        self.preco_promocional_spin.setToolTip("Zero: produto sem promoção.")
        ajustar_recuo_campo_numerico(self.preco_promocional_spin)
        self.promocao_inicio_edit = CampoData(data_br(self.produto.promocao_inicio))
        self.promocao_inicio_edit.setToolTip("Em branco: já vale.")
        self.promocao_fim_edit = CampoData(data_br(self.produto.promocao_fim))
        self.promocao_fim_edit.setToolTip("Em branco: vale até ser removida.")
        campos = (
            ("Preço promocional:", self.preco_promocional_spin),
            ("Início:", self.promocao_inicio_edit),
            ("Fim:", self.promocao_fim_edit),
        )
        for coluna, (rotulo, campo) in enumerate(campos):
            campo.setMinimumHeight(35)
            self.campos_navegacao.append(campo)
            grade.addWidget(QLabel(rotulo), 0, coluna)
            grade.addWidget(campo, 1, coluna)
            grade.setColumnStretch(coluna, 1)

    @staticmethod
    def _data_promocao(campo: CampoData, nome: str, rotulo: str) -> date | None:
        """Data digitada, ``None`` se em branco, ou ``DadoInvalido``."""
        texto = campo.text().strip()
        data = converter_data_string(texto, "%d/%m/%Y")
        if texto and data is None:
            raise DadoInvalido(
                nome, f"A data de {rotulo} da promoção é inválida. Use DD/MM/AAAA."
            )
        return data

    def _precos_alterados(self, *_args) -> None:
        """Custo ou venda mudou: recalcula o markup (a venda é mantida)."""
        if self._sincronizando_precos:
            return
        markup = calcular_markup(
            self.preco_custo_spin.value(), self.preco_venda_spin.value()
        )
        # Sem custo, o markup não se aplica.
        self.markup_spin.setEnabled(markup is not None)
        self.markup_spin.setToolTip(
            "" if markup is not None else "Informe o preço de custo para usar o markup."
        )
        self._sincronizando_precos = True
        try:
            self.markup_spin.setValue(markup if markup is not None else 0)
        finally:
            self._sincronizando_precos = False
        self._atualizar_preco_minimo()

    def _markup_alterado(self, markup: float) -> None:
        """Markup mudou: calcula o preço de venda a partir do custo."""
        custo = self.preco_custo_spin.value()
        if self._sincronizando_precos or custo <= 0:
            return
        self._sincronizando_precos = True
        try:
            self.preco_venda_spin.setValue(preco_por_markup(custo, markup))
        finally:
            self._sincronizando_precos = False
        self._atualizar_preco_minimo()

    def _atualizar_preco_minimo(self) -> None:
        """Mostra o preço mínimo quando há markup mínimo em Configurações."""
        markup_minimo = Produto.markup_minimo()
        self.preco_minimo_label.setVisible(markup_minimo is not None)
        if markup_minimo is None:
            return
        minimo = centavos_por_markup(
            para_centavos(self.preco_custo_spin.value()), markup_minimo
        )
        self.preco_minimo_label.setText(
            f"Preço mínimo: {formatar_moeda(de_centavos(minimo))} "
            f"(markup mínimo de {formatar_percentual(markup_minimo)})"
        )

    def _criar_campo_estoque(self) -> QHBoxLayout:
        """Estoque só para leitura, com o botão que abre o ajuste."""
        linha = QHBoxLayout()
        self.estoque_edit = QLineEdit(str(int(self.produto.estoque or 0)))
        self.estoque_edit.setEnabled(False)
        self.estoque_edit.setMinimumHeight(35)
        self.btn_ajustar_estoque = QPushButton("Ajustar estoque…")
        self.btn_ajustar_estoque.setProperty("class", "secondary")
        self.btn_ajustar_estoque.setAutoDefault(False)
        self.btn_ajustar_estoque.setMinimumHeight(35)
        self.btn_ajustar_estoque.clicked.connect(self._ajustar_estoque)
        linha.addWidget(self.estoque_edit, 1)
        linha.addWidget(self.btn_ajustar_estoque)
        return linha

    def _ajustar_estoque(self) -> None:
        """Abre o ajuste, que é gravado na hora, e mostra o novo estoque."""
        janela = AjusteEstoqueDialog(self.produto, self)
        janela.exec()
        if janela.novo_estoque is not None:
            self.dados_alterados = True
            self.produto.estoque = janela.novo_estoque
            self.estoque_edit.setText(str(janela.novo_estoque))
            self._carregar_movimentacoes()
        janela.deleteLater()

    def _criar_abas(self, layout: QHBoxLayout, formulario: QVBoxLayout) -> None:
        """Abas Produto (o cadastro, que abre primeiro) e Movimentações."""
        aba_produto = QWidget()
        formulario.setContentsMargins(8, 8, 8, 8)
        aba_produto.setLayout(formulario)
        self.abas = QTabWidget()
        self.abas.addTab(aba_produto, "Produto")
        self.abas.addTab(self._criar_aba_movimentacoes(), "Movimentações")
        layout.addWidget(self.abas, 1)

    def _criar_aba_movimentacoes(self) -> QWidget:
        aba = QWidget()
        layout = QVBoxLayout(aba)
        layout.setContentsMargins(8, 8, 8, 8)
        self.sem_movimentacoes_label = QLabel("Nenhuma movimentação registrada.")
        layout.addWidget(self.sem_movimentacoes_label)
        self.tabela_movimentacoes = QTableWidget(0, 5)
        self.tabela_movimentacoes.setHorizontalHeaderLabels(
            ["Data", "Tipo", "Qtde", "Saldo", "Origem"]
        )
        configurar_interacao_listagem(self.tabela_movimentacoes, ordenar=False)
        fixar_altura_linhas(self.tabela_movimentacoes)
        cabecalho = self.tabela_movimentacoes.horizontalHeader()
        if cabecalho is not None:
            for coluna in range(4):
                cabecalho.setSectionResizeMode(
                    coluna, QHeaderView.ResizeMode.ResizeToContents
                )
            cabecalho.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.tabela_movimentacoes)
        self._carregar_movimentacoes()
        return aba

    def _carregar_movimentacoes(self) -> None:
        """Da mais recente para a mais antiga."""
        movimentacoes = MovimentacaoEstoque.listar(self.produto.id)
        tabela = self.tabela_movimentacoes
        self.sem_movimentacoes_label.setVisible(not movimentacoes)
        tabela.setVisible(bool(movimentacoes))
        tabela.setRowCount(len(movimentacoes))
        direita = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        for linha, mov in enumerate(movimentacoes):
            data, _, hora = mov.data_hora.partition(" ")
            celulas = (
                (data_br(data), f"{data_br(data)} {hora}", None),
                (mov.tipo, TIPOS.get(mov.tipo, ""), Qt.AlignmentFlag.AlignCenter),
                (f"{mov.quantidade:+d}", "", direita),
                (str(mov.saldo), "", direita),
                (mov.origem, mov.origem, None),
            )
            for coluna, (texto, dica, alinhamento) in enumerate(celulas):
                item = QTableWidgetItem(texto)
                item.setToolTip(dica)
                if alinhamento is not None:
                    item.setTextAlignment(alinhamento)
                tabela.setItem(linha, coluna, item)

    def _criar_grupo_entradas(self, layout):
        """Exibe as entradas de compra do produto em modo de somente leitura."""
        self.grupo_entradas = QGroupBox("Histórico de entradas")
        self.grupo_entradas.setFixedWidth(280)
        grupo_layout = QVBoxLayout()
        grupo_layout.setSpacing(6)

        entradas = self.produto.buscar_entradas()
        if not entradas:
            grupo_layout.addWidget(QLabel("Nenhuma entrada registrada."))
        else:
            self.tabela_entradas = QTableWidget(len(entradas), 3)
            self.tabela_entradas.setHorizontalHeaderLabels(
                ["Data", "Qtde", "Custo unit."]
            )
            configurar_interacao_listagem(self.tabela_entradas, ordenar=False)
            fixar_altura_linhas(self.tabela_entradas)

            alinhamento_numerico = (
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            for linha, entrada in enumerate(reversed(entradas)):
                valores = (
                    data_br(entrada["data"]),
                    str(entrada["quantidade"]),
                    formatar_moeda(entrada["valor_unitario"]),
                )
                for coluna, valor in enumerate(valores):
                    item = QTableWidgetItem(valor)
                    if coluna > 0:
                        item.setTextAlignment(alinhamento_numerico)
                    self.tabela_entradas.setItem(linha, coluna, item)

            cabecalho = self.tabela_entradas.horizontalHeader()
            if cabecalho is not None:
                cabecalho.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
                cabecalho.setSectionResizeMode(
                    1, QHeaderView.ResizeMode.ResizeToContents
                )
                cabecalho.setSectionResizeMode(
                    2, QHeaderView.ResizeMode.ResizeToContents
                )
            grupo_layout.addWidget(self.tabela_entradas)

        self.grupo_entradas.setLayout(grupo_layout)
        layout.addWidget(self.grupo_entradas)

    def _criar_campo_classificacao(
        self, linha: QHBoxLayout, modelo: type[OpcaoProduto]
    ) -> None:
        """Grupo, subgrupo ou coleção: lista opcional, como Cor e Tamanho."""
        coluna = modelo.COLUNA_PRODUTO
        campo_layout = QVBoxLayout()
        campo_layout.addWidget(QLabel(f"{modelo.NOME.capitalize()}:"))
        combo, _botao = self._criar_lista_opcoes(
            campo_layout, modelo, getattr(self.produto, coluna)
        )
        self.classificacao_combos[coluna] = combo
        linha.addLayout(campo_layout, 1)

    def _criar_lista_opcoes(
        self, layout: QVBoxLayout, modelo: type[OpcaoProduto], valor: str | None
    ) -> tuple[ListaSuspensa, QPushButton]:
        """Lista suspensa de cores, tamanhos, grupos etc. com o botão "+" à direita.

        O "+" abre a janela que inclui, renomeia e exclui itens da lista.
        """
        linha = QHBoxLayout()
        combo = ListaSuspensa()
        self._preencher_opcoes(combo, modelo, valor)
        self.campos_navegacao.append(combo)
        botao = BotaoCampo(combo)
        botao.setIcon(icone("plus", cores_ativas().text_primary))
        # A troca de tema com o cadastro aberto recolore o ícone.
        botao.setProperty("icone_listagem", "plus")
        botao.setAutoDefault(False)
        botao.setToolTip(f"Gerenciar {modelo.PLURAL}")
        botao.clicked.connect(lambda: self._gerenciar_opcoes(combo, modelo))
        linha.addWidget(combo, 1)
        linha.addWidget(botao)
        layout.addLayout(linha)
        return combo, botao

    def _preencher_opcoes(
        self, combo: QComboBox, modelo: type[OpcaoProduto], valor: str | None
    ) -> None:
        """Opção vazia e a lista do modelo; seleciona ``valor`` ou a vazia.

        O valor gravado no produto fica disponível mesmo fora da lista (nome
        excluído ou cadastrado antes das listas), para não se perder ao salvar.
        """
        combo.clear()
        combo.addItem("")
        combo.addItems(modelo.listar())
        gravado = getattr(self.produto, modelo.COLUNA_PRODUTO, None)
        if gravado and gravado.strip() and self._indice_opcao(combo, gravado) < 0:
            combo.addItem(gravado.strip())
        indice = self._indice_opcao(combo, valor) if valor and valor.strip() else 0
        combo.setCurrentIndex(max(indice, 0))

    @staticmethod
    def _indice_opcao(combo: QComboBox, valor: str) -> int:
        """Índice do item igual a ``valor``, sem diferenciar maiúsculas nem
        espaços sobrando; -1 se não houver."""
        procurado = normalizar_opcao(valor).casefold()
        return next(
            (
                i
                for i in range(combo.count())
                if normalizar_opcao(combo.itemText(i)).casefold() == procurado
            ),
            -1,
        )

    @staticmethod
    def _opcao_escolhida(combo: QComboBox, gravado: str | None) -> str:
        """Texto escolhido na lista; se for o valor já gravado, devolve o gravado.

        Cadastros antigos podem ter espaços sobrando ("AMARELO "): abrir e salvar
        o produto sem mudar a cor ou o tamanho não altera o texto gravado.
        """
        texto = combo.currentText()
        if gravado and (
            normalizar_opcao(texto).casefold() == normalizar_opcao(gravado).casefold()
        ):
            return gravado
        return texto

    def _mostrar_opcao(self, combo: QComboBox, valor: str | None) -> None:
        indice = self._indice_opcao(combo, valor) if valor and valor.strip() else 0
        if indice < 0 and valor:
            combo.addItem(valor.strip())
            indice = combo.count() - 1
        combo.setCurrentIndex(indice)

    def _gerenciar_opcoes(self, combo: QComboBox, modelo: type[OpcaoProduto]) -> None:
        """Abre a janela da lista (cores, grupos etc.) e recarrega a lista ao fechar.

        Um item incluído na janela fica selecionado; senão, mantém a escolha,
        se ela ainda existir. Um nome trocado na janela já foi trocado no banco:
        o produto aberto e a escolha acompanham, para não voltar ao nome antigo.
        """
        janela = OpcoesProdutoDialog(modelo, self)
        janela.exec()
        escolha = combo.currentText()
        coluna = modelo.COLUNA_PRODUTO
        for antigo, novo in janela.renomeadas:
            self.dados_alterados = True
            chave = normalizar_opcao(antigo).casefold()
            if normalizar_opcao(escolha).casefold() == chave:
                escolha = novo
            gravado = getattr(self.produto, coluna)
            if normalizar_opcao(gravado).casefold() == chave:
                setattr(self.produto, coluna, novo)
        self._preencher_opcoes(combo, modelo, janela.adicionada or escolha)
        janela.deleteLater()
        combo.setFocus()

    def _criar_campo_fornecedor(self, layout):
        """Lista suspensa de fornecedores, sem digitação livre (``ListaSuspensa``)."""
        layout.addWidget(QLabel("Fornecedor:"))
        self.fornecedor_combo = ListaSuspensa()
        self._carregar_fornecedores()
        self._mostrar_fornecedor(self.produto.fornecedor_id)
        self.campos_navegacao.append(self.fornecedor_combo)
        layout.addWidget(self.fornecedor_combo)

    def _carregar_fornecedores(self) -> None:
        """Opção vazia, fornecedores ativos e, se inativo, o atual do produto."""
        self.fornecedor_combo.addItem("", None)
        fornecedores = Fornecedor.buscar_todos()
        atual = self.produto.fornecedor_id
        if atual and all(f.id != atual for f in fornecedores):
            inativo = Fornecedor.buscar_por_id(atual)
            if inativo:
                fornecedores.append(inativo)
        for fornecedor in fornecedores:
            self.fornecedor_combo.addItem(fornecedor.nome, fornecedor.id)

    def _mostrar_fornecedor(self, fornecedor_id) -> None:
        indice = self.fornecedor_combo.findData(fornecedor_id) if fornecedor_id else 0
        self.fornecedor_combo.setCurrentIndex(max(indice, 0))

    def _criar_status_e_opcoes(self, layout):
        """Cria a opção de cadastro em lote."""
        opcoes_frame = QFrame()
        opcoes_layout = QVBoxLayout()
        opcoes_layout.setContentsMargins(0, 0, 0, 0)
        opcoes_layout.setSpacing(8)

        # Cadastro em Lote (apenas para novos produtos). A inativação fica no
        # botão Inativar da listagem de produtos.
        if self.produto.id is None:
            linha_layout = QHBoxLayout()
            self.cadastro_lote_checkbox = QCheckBox("Cadastro em lote")
            self.cadastro_lote_checkbox.setChecked(False)
            self.cadastro_lote_checkbox.setToolTip(
                "Manter janela aberta após cadastrar, preservando todos os dados para facilitar cadastro de produtos similares"
            )
            linha_layout.addWidget(self.cadastro_lote_checkbox)
            linha_layout.addStretch()
            opcoes_layout.addLayout(linha_layout)

        opcoes_frame.setLayout(opcoes_layout)
        layout.addWidget(opcoes_frame)

    def _criar_botoes(self, layout):
        """Cria botões do dialog"""
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.btn_salvar = configurar_botoes_formulario(buttons, "Salvar")
        buttons.accepted.connect(self._salvar_produto)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _configurar_navegacao(self):
        """Enter leva ao campo seguinte; do último, ao botão Salvar."""
        self.navegacao = NavegacaoEnter(self, self.campos_navegacao, self.btn_salvar)

    def get_data(self):
        """Retorna dados do produto preenchidos"""
        self.produto.nome = self.nome_edit.text()
        self.produto.preco_custo = self.preco_custo_spin.value()
        self.produto.preco_venda = self.preco_venda_spin.value()
        self.produto.preco_promocional = self.preco_promocional_spin.value() or None
        self.produto.promocao_inicio = self._data_promocao(
            self.promocao_inicio_edit, "promocao_inicio", "início"
        )
        self.produto.promocao_fim = self._data_promocao(
            self.promocao_fim_edit, "promocao_fim", "fim"
        )
        self.produto.tamanho = self._opcao_escolhida(
            self.tamanho_combo, self.produto.tamanho
        )
        self.produto.cor = self._opcao_escolhida(self.cor_combo, self.produto.cor)
        for modelo in CLASSIFICACOES:
            coluna = modelo.COLUNA_PRODUTO
            escolhida = self._opcao_escolhida(
                self.classificacao_combos[coluna], getattr(self.produto, coluna)
            )
            setattr(self.produto, coluna, escolhida)
        self.produto.ea = self.ea_edit.text()
        self.produto.referencia = self.referencia_edit.text()
        return self.produto

    def _preparar_proximo_produto(self):
        """Prepara os dados para o próximo produto no cadastro em lote"""
        try:
            # Busca o último produto salvo do banco de dados
            if self.ultimo_produto_salvo_id:
                produto_template = Produto.buscar_por_id(self.ultimo_produto_salvo_id)

                if produto_template:
                    # Cria um novo produto copiando TODOS os dados do último produto salvo
                    self.produto = Produto()
                    self.produto.nome = produto_template.nome
                    self.produto.preco_custo = produto_template.preco_custo
                    self.produto.preco_venda = produto_template.preco_venda
                    self.produto.tamanho = produto_template.tamanho
                    self.produto.cor = produto_template.cor
                    self.produto.referencia = produto_template.referencia
                    self.produto.fornecedor_id = produto_template.fornecedor_id
                    self.produto.ativo = produto_template.ativo
                    # Não copia o ID (para criar um novo produto) nem o estoque

                    # Atualiza todos os campos da interface com os dados do produto template
                    self.nome_edit.setText(produto_template.nome)
                    self.preco_custo_spin.setValue(produto_template.preco_custo)
                    self.preco_venda_spin.setValue(produto_template.preco_venda)
                    self._mostrar_opcao(self.tamanho_combo, produto_template.tamanho)
                    self._mostrar_opcao(self.cor_combo, produto_template.cor)
                    for coluna, combo in self.classificacao_combos.items():
                        valor = getattr(produto_template, coluna)
                        setattr(self.produto, coluna, valor)
                        self._mostrar_opcao(combo, valor)
                    # O EAN é de cada produto: o próximo recebe o automático.
                    self.ea_edit.clear()
                    self.referencia_edit.setText(produto_template.referencia or "")

                    self._mostrar_fornecedor(produto_template.fornecedor_id)

                    # Coloca foco no nome e seleciona todo o texto para facilitar edição
                    self.nome_edit.setFocus()
                    self.nome_edit.selectAll()

                    return

            # Fallback: se não conseguiu buscar o produto, mantém os dados atuais
            self.nome_edit.setFocus()
            self.nome_edit.selectAll()

        except Exception:
            logger.exception("Erro ao preparar próximo produto")
            # Em caso de erro, apenas coloca foco no nome
            self.nome_edit.setFocus()
            self.nome_edit.selectAll()

    def _salvar_produto(self):
        """Salva o produto - chamado apenas pelo botão Salvar"""
        if self.produto.id is not None:
            # Um campo recusado precisa estar visível para receber o foco.
            self.abas.setCurrentIndex(0)
        try:
            # Valida se o nome foi preenchido
            if not self.nome_edit.text().strip():
                QMessageBox.warning(self, "Erro", "O nome do produto é obrigatório!")
                self.nome_edit.setFocus()
                return

            self.produto.fornecedor_id = self.fornecedor_combo.currentData()

            # Obtém os dados do formulário
            produto_atualizado = self.get_data()
            # Cor e tamanho, se exigidos em Configurações.
            produto_atualizado.conferir_obrigatorios()

            # Salva no banco de dados
            produto_atualizado.salvar()

            # Verifica se é cadastro em lote E é um produto novo
            eh_novo_produto = self.produto.id is None or (
                hasattr(self, "produto_original") and self.produto_original is None
            )
            eh_cadastro_lote = (
                hasattr(self, "cadastro_lote_checkbox")
                and self.cadastro_lote_checkbox.isChecked()
            )

            if eh_novo_produto and eh_cadastro_lote:
                # Armazena o ID do produto recém-salvo para usar como template
                self.ultimo_produto_salvo_id = produto_atualizado.id

                # Mostra confirmação
                QMessageBox.information(
                    self,
                    "Produto Cadastrado",
                    f"Produto '{produto_atualizado.nome}' cadastrado com sucesso!\n\n"
                    "A janela permanecerá aberta com todos os dados mantidos para cadastrar o próximo produto.",
                )

                # Prepara para o próximo produto
                self._preparar_proximo_produto()

                # Não fecha a janela - apenas retorna
                return
            else:
                # Comportamento normal - fecha a janela
                super().accept()

        except ValueError as e:
            # Regra do cadastro (preço abaixo do mínimo, estoque negativo etc.).
            QMessageBox.warning(self, "Dados do produto", str(e))
            if isinstance(e, DadoInvalido):
                campo = {
                    "ea": self.ea_edit,
                    "cor": self.cor_combo,
                    "tamanho": self.tamanho_combo,
                    "preco_promocional": self.preco_promocional_spin,
                    "promocao_inicio": self.promocao_inicio_edit,
                    "promocao_fim": self.promocao_fim_edit,
                }.get(e.campo)
                if campo is not None:
                    campo.setFocus()
                if campo is self.ea_edit:
                    self.ea_edit.selectAll()
        except Exception as e:
            QMessageBox.critical(
                self, "Erro ao salvar", f"Erro ao salvar produto:\n{e!s}"
            )

    def reject(self):
        """Override do método reject para confirmar cancelamento se houver alterações"""
        # Verifica se está em modo de cadastro em lote e há dados preenchidos
        eh_cadastro_lote = (
            hasattr(self, "cadastro_lote_checkbox")
            and self.cadastro_lote_checkbox.isChecked()
        )
        tem_dados = (
            self.nome_edit.text().strip()
            or self.preco_custo_spin.value() > 0
            or self.preco_venda_spin.value() > 0
        )

        if eh_cadastro_lote and tem_dados:
            resposta = QMessageBox.question(
                self,
                "Confirmar Cancelamento",
                "Você está no modo de cadastro em lote e há dados preenchidos.\n"
                "Deseja realmente cancelar e fechar a janela?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if resposta == QMessageBox.StandardButton.No:
                return

        super().reject()

    # ========== MÉTODOS PÚBLICOS ==========

    def init_ui(self):
        """Método público para compatibilidade"""
        self._init_ui()
