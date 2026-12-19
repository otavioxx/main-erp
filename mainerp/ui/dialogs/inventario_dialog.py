"""Inventário de estoque: escolha dos produtos e janela da contagem."""

from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.app_logging import registrar_excecao
from mainerp.core.exceptions import DadoInvalido, ErroERP
from mainerp.data.models.inventario import (
    ABERTO,
    Inventario,
    InventarioResumo,
    ItemInventario,
)
from mainerp.data.models.produto import Produto
from mainerp.ui.dialogs.entrada_rapida import (
    buscar_produto_por_texto,
    descrever_produto,
)
from mainerp.ui.dialogs.movimento_comum import maximizar, repolir
from mainerp.ui.dialogs.quantidade_dialog import (
    MAXIMO_QUANTIDADE,
    nome_com_variacao,
    solicitar_quantidade,
)
from mainerp.ui.formulario import configurar_botoes_formulario
from mainerp.ui.listagem_modelo import (
    acompanhar_selecao,
    aplicar_icone_botao,
    criar_barra,
    criar_lista_filtro,
    filtrar_pela_lista,
    filtrar_por_nome,
    habilitar,
    ligar_acao_padrao,
    ligar_busca,
    preencher_lista_filtro,
    registro_selecionado,
)
from mainerp.ui.tabela import (
    LARGURA_COLUNA_CODIGO,
    LARGURA_COLUNA_COR,
    configurar_interacao_listagem,
    fixar_altura_linhas,
)
from mainerp.ui.table_items import chave_alfabetica

TODOS_OS_PRODUTOS = "Todos os produtos"
MAXIMO_LISTADOS = 10
FILTROS_ESCOPO = (
    ("Grupo", "grupo"),
    ("Subgrupo", "subgrupo"),
    ("Coleção", "colecao"),
    ("Fornecedor", "fornecedor_nome"),
)
MOSTRAR: dict[str, Callable[[ItemInventario], bool]] = {
    "Todos": lambda item: True,
    "Contados": lambda item: item.contado is not None,
    "Não contados": lambda item: item.contado is None,
    "Com diferença": lambda item: bool(item.diferenca),
}
COLUNAS = (
    ("Código", LARGURA_COLUNA_CODIGO),
    ("Descrição", 0),
    ("Cor", LARGURA_COLUNA_COR),
    ("Tamanho", 80),
    ("Na loja", 80),
    ("Em condicional", 120),
    ("Estoque", 80),
    ("Diferença", 90),
)


class NovoInventarioDialog(QDialog):
    """Escolhe os produtos a contar: todos ou só parte deles."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._produtos = Produto.buscar_todos()
        self.setWindowTitle("Novo inventário")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.addWidget(QLabel("Quais produtos serão contados?"))
        formulario = QFormLayout()
        self.listas: dict[str, QComboBox] = {}
        for rotulo, atributo in FILTROS_ESCOPO:
            lista = criar_lista_filtro("Todos", 240)
            preencher_lista_filtro(lista, self._produtos, atributo, chave_alfabetica)
            lista.currentIndexChanged.connect(self._atualizar)
            self.listas[atributo] = lista
            formulario.addRow(f"{rotulo}:", lista)
        layout.addLayout(formulario)
        self.label_total = QLabel()
        self.label_total.setProperty("class", "muted")
        layout.addWidget(self.label_total)
        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.btn_iniciar = configurar_botoes_formulario(botoes, "Iniciar contagem")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)
        self._atualizar()

    def produto_ids(self) -> list[int]:
        produtos = self._produtos
        for atributo, lista in self.listas.items():
            produtos = filtrar_pela_lista(produtos, lista, atributo)
        return [produto.id for produto in produtos if produto.id is not None]

    def escopo(self) -> str:
        """Descrição gravada: "Grupo: CALÇAS, Fornecedor: X"."""
        escolhas = [
            f"{rotulo}: {self.listas[atributo].currentText()}"
            for rotulo, atributo in FILTROS_ESCOPO
            if self.listas[atributo].currentIndex() > 0
        ]
        return ", ".join(escolhas) or TODOS_OS_PRODUTOS

    def _atualizar(self) -> None:
        total = len(self.produto_ids())
        self.label_total.setText(f"Produtos ativos a contar: {total}")
        self.btn_iniciar.setEnabled(total > 0)


class InventarioDialog(QDialog):
    """Contagem do inventário. Cada contagem é gravada na hora: fechar a janela
    só pausa. Um inventário encerrado abre para consulta."""

    def __init__(
        self, inventario: InventarioResumo, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._id = inventario.id
        self._aberto = inventario.status == ABERTO
        self.itens: list[ItemInventario] = []
        self.setWindowTitle(f"Inventário nº {inventario.id} - {inventario.escopo}")
        self._init_ui()
        acompanhar_selecao(self.tabela, self._atualizar_acoes)
        self._recarregar()
        maximizar(self)
        (self.entry_codigo if self._aberto else self.tabela).setFocus()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 12, 12, 12)
        self.barra_entrada = self._criar_entrada()
        self.barra_entrada.setVisible(self._aberto)
        layout.addWidget(self.barra_entrada)
        barra_lista = self._criar_barra_lista()
        self._criar_tabela()
        ligar_busca(self, self.tabela, self.busca_edit)
        layout.addWidget(barra_lista)
        layout.addWidget(self.tabela, 1)
        layout.addLayout(self._criar_rodape())

    def _criar_entrada(self) -> QWidget:
        barra = criar_barra("entrada_rapida")
        layout = QHBoxLayout(barra)
        layout.addWidget(QLabel("Produto:"))
        self.entry_codigo = QLineEdit()
        self.entry_codigo.setPlaceholderText("Código ou EAN")
        self.entry_codigo.setFixedWidth(150)
        self.entry_codigo.returnPressed.connect(self._processar_codigo)
        layout.addWidget(self.entry_codigo)
        self.label_quantidade = QLabel("Total na loja:")
        layout.addWidget(self.label_quantidade)
        self.entry_quantidade = QLineEdit()
        self.entry_quantidade.setFixedWidth(60)
        self.entry_quantidade.returnPressed.connect(self._contar_total)
        layout.addWidget(self.entry_quantidade)
        self.check_leitura = QCheckBox("Somar 1 a cada leitura (F6)")
        self.check_leitura.setToolTip(
            "Marcado: cada leitura ou Enter no código soma uma peça.\n"
            "Desmarcado: informe o total de peças que está na loja."
        )
        self.check_leitura.toggled.connect(self._trocar_modo)
        layout.addWidget(self.check_leitura)
        self.label_info = QLabel("")
        self.label_info.setProperty("class", "muted")
        layout.addWidget(self.label_info, 1)
        self.check_leitura.setChecked(True)
        atalho = QShortcut(QKeySequence("F6"), self)
        atalho.activated.connect(self.check_leitura.toggle)
        return barra

    def _criar_barra_lista(self) -> QWidget:
        barra = criar_barra("barra_itens")
        layout = QHBoxLayout(barra)
        self.busca_edit = QLineEdit()
        self.busca_edit.setPlaceholderText("Buscar por nome...")
        self.busca_edit.setMaximumWidth(260)
        self.busca_edit.textChanged.connect(self._exibir)
        layout.addWidget(self.busca_edit)
        layout.addWidget(QLabel("Mostrar:"))
        self.combo_mostrar = QComboBox()
        self.combo_mostrar.addItems(list(MOSTRAR))
        self.combo_mostrar.currentIndexChanged.connect(self._exibir)
        layout.addWidget(self.combo_mostrar)
        layout.addStretch()
        self.btn_alterar = QPushButton("Alterar contagem (Enter)")
        self.btn_alterar.setProperty("class", "secondary")
        self.btn_alterar.clicked.connect(self._alterar)
        self.btn_limpar = QPushButton("Limpar contagem (Delete)")
        self.btn_limpar.setProperty("class", "danger")
        self.btn_limpar.clicked.connect(self._limpar)
        for botao, nome in ((self.btn_alterar, "pencil"), (self.btn_limpar, "trash-2")):
            botao.setProperty("icone_listagem", nome)
            aplicar_icone_botao(botao, nome)
            botao.setAutoDefault(False)
            # O clique não tira o foco da tabela nem dos campos.
            botao.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            botao.setVisible(self._aberto)
            layout.addWidget(botao)
        return barra

    def _criar_tabela(self) -> None:
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels([nome for nome, _ in COLUNAS])
        fixar_altura_linhas(self.tabela)
        configurar_interacao_listagem(self.tabela, ordenar=False)
        self.tabela.setTabKeyNavigation(False)
        cabecalho = self.tabela.horizontalHeader()
        if cabecalho is not None:
            cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            cabecalho.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for coluna, (_, largura) in enumerate(COLUNAS):
            if largura:
                self.tabela.setColumnWidth(coluna, largura)
        ligar_acao_padrao(self.tabela, self.btn_alterar)
        # Só com a tabela em foco, para não agir ao apagar texto nos campos.
        atalho = QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self.tabela)
        atalho.setContext(Qt.ShortcutContext.WidgetShortcut)
        atalho.activated.connect(self.btn_limpar.click)

    def _criar_rodape(self) -> QHBoxLayout:
        rodape = QHBoxLayout()
        self.label_resumo = QLabel()
        self.label_resumo.setProperty("class", "muted")
        rodape.addWidget(self.label_resumo)
        rodape.addStretch()
        self.btn_finalizar = QPushButton("F5 - Finalizar Inventário")
        self.btn_finalizar.setProperty("class", "primary")
        self.btn_finalizar.setVisible(self._aberto)
        self.btn_finalizar.clicked.connect(self._finalizar)
        btn_fechar = QPushButton("Fechar")
        btn_fechar.setProperty("class", "secondary")
        btn_fechar.setToolTip("As contagens já estão salvas")
        btn_fechar.clicked.connect(self.reject)
        for botao in (self.btn_finalizar, btn_fechar):
            botao.setAutoDefault(False)
            rodape.addWidget(botao)
        atalho = QShortcut(QKeySequence("F5"), self)
        atalho.activated.connect(self.btn_finalizar.click)
        return rodape

    # ---------- Lista

    def _recarregar(self, produto_id: int | None = None) -> None:
        """Lê os itens do banco; ``produto_id`` é a linha a selecionar."""
        try:
            self.itens = Inventario.itens(self._id)
        except Exception as erro:
            registrar_excecao(__name__, "Erro ao carregar o inventário")
            QMessageBox.critical(self, "Erro ao carregar o inventário", str(erro))
            return
        contados = sum(item.contado is not None for item in self.itens)
        diferencas = [item.diferenca or 0 for item in self.itens]
        sobras = sum(d for d in diferencas if d > 0)
        faltas = -sum(d for d in diferencas if d < 0)
        self.label_resumo.setText(
            f"Contados: {contados} de {len(self.itens)}   ·   "
            f"Sobras: {sobras}   ·   Faltas: {faltas}"
        )
        self.btn_finalizar.setEnabled(self._aberto and contados > 0)
        self._exibir()
        if produto_id is not None:
            self._selecionar(produto_id)

    def _exibir(self) -> None:
        """Mostra os itens filtrados; também é o slot dos sinais dos filtros."""
        visiveis = [
            item
            for item in filtrar_por_nome(self.itens, self.busca_edit.text())
            if MOSTRAR[self.combo_mostrar.currentText()](item)
        ]
        self.tabela.setRowCount(len(visiveis))
        for linha, item in enumerate(visiveis):
            # Cancelado, o estoque de agora não diz nada sobre quem não foi contado.
            sem_dados = item.diferenca is None and not self._aberto
            if item.diferenca is None:
                diferenca = ""
            else:
                diferenca = f"{item.diferenca:+d}" if item.diferenca else "0"
            celulas = (
                str(item.produto_id),
                item.nome,
                item.cor,
                item.tamanho,
                "" if item.contado is None else str(item.contado),
                "" if sem_dados else str(item.em_condicional),
                "" if sem_dados else str(item.estoque),
                diferenca,
            )
            for coluna, texto in enumerate(celulas):
                celula = QTableWidgetItem(texto)
                if coluna not in (1, 2):
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabela.setItem(linha, coluna, celula)
        self._atualizar_acoes()

    def _selecionar(self, produto_id: int) -> None:
        for linha in range(self.tabela.rowCount()):
            item = self.tabela.item(linha, 0)
            if item is not None and item.text() == str(produto_id):
                self.tabela.selectRow(linha)
                self.tabela.scrollToItem(item)
                self._atualizar_acoes()
                return

    def _selecionado(self) -> ItemInventario | None:
        return registro_selecionado(
            self.tabela, self.itens, lambda item: item.produto_id
        )

    def _atualizar_acoes(self) -> None:
        item = self._selecionado()
        habilitar(self._aberto and item is not None, self.btn_alterar)
        habilitar(
            self._aberto and item is not None and item.contado is not None,
            self.btn_limpar,
        )

    # ---------- Contagem

    def _mostrar_info(self, texto: str, aviso: bool = False) -> None:
        self.label_info.setText(texto)
        self.label_info.setProperty("class", "warning" if aviso else "muted")
        repolir(self.label_info)

    def _trocar_modo(self, leitura: bool) -> None:
        self.label_quantidade.setVisible(not leitura)
        self.entry_quantidade.setVisible(not leitura)
        self.entry_codigo.setFocus()
        self.entry_codigo.selectAll()

    def _produto_digitado(self) -> Produto | None:
        """Produto do código; um de fora do inventário entra se confirmado."""
        texto = self.entry_codigo.text().strip()
        if not texto:
            return None
        produto, aviso = buscar_produto_por_texto(texto)
        if produto is None:
            self._mostrar_info(aviso, aviso=True)
        elif any(item.produto_id == produto.id for item in self.itens):
            return produto
        else:
            resposta = QMessageBox.question(
                self,
                "Produto fora do inventário",
                f"{descrever_produto(produto)} não faz parte deste inventário.\n\n"
                "Deseja incluir?",
            )
            if resposta == QMessageBox.StandardButton.Yes:
                return produto
        self.entry_codigo.setFocus()
        self.entry_codigo.selectAll()
        return None

    def _processar_codigo(self) -> None:
        """Enter no código: soma 1, ou passa ao total de peças."""
        if not self.check_leitura.isChecked():
            # A inclusão de um produto de fora só é perguntada ao gravar.
            produto, aviso = buscar_produto_por_texto(self.entry_codigo.text())
            if produto is None:
                self._mostrar_info(aviso, aviso=True)
                self.entry_codigo.selectAll()
                return
            self._mostrar_info(descrever_produto(produto))
            self.entry_quantidade.setFocus()
            self.entry_quantidade.selectAll()
            return
        produto = self._produto_digitado()
        if produto is not None:
            self._contar(produto, 1, somar=True)

    def _contar_total(self) -> None:
        texto = self.entry_quantidade.text().strip()
        if not texto.isdecimal() or int(texto) > MAXIMO_QUANTIDADE:
            self._mostrar_info("Informe o total de peças na loja", aviso=True)
            self.entry_quantidade.selectAll()
            return
        produto = self._produto_digitado()
        if produto is not None:
            self._contar(produto, int(texto))

    def _contar(self, produto: Produto, quantidade: int, somar: bool = False) -> None:
        if produto.id is None:
            return
        total = self._gravar(produto.id, quantidade, somar)
        if total is None:
            self.entry_codigo.selectAll()
            return
        self._mostrar_info(f"{descrever_produto(produto)}: {total} na loja")
        self.entry_codigo.clear()
        self.entry_quantidade.clear()
        self.entry_codigo.setFocus()

    def _gravar(
        self, produto_id: int, quantidade: int, somar: bool = False
    ) -> int | None:
        """Grava e atualiza a lista; ``None`` depois de mostrar a recusa."""
        try:
            total = Inventario.contar(self._id, produto_id, quantidade, somar=somar)
        except (DadoInvalido, ErroERP) as erro:
            QMessageBox.warning(self, "Inventário", str(erro))
            total = None
        self._recarregar(produto_id)
        return total

    def _alterar(self) -> None:
        """Informa o total de peças na loja do produto selecionado."""
        item = self._selecionado()
        if item is None or not self._aberto:
            return
        nome = nome_com_variacao(item.nome, item.cor, item.tamanho)
        quantidade = solicitar_quantidade(
            self,
            f"Total na loja: {nome}",
            MAXIMO_QUANTIDADE,
            minimo=0,
            valor=item.contado or 0,
        )
        if quantidade is not None:
            self._gravar(item.produto_id, quantidade)

    def _limpar(self) -> None:
        item = self._selecionado()
        if item is None or item.contado is None:
            return
        resposta = QMessageBox.question(
            self,
            "Limpar contagem",
            f"{item.nome}: apagar a contagem de {item.contado} peça(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return
        try:
            Inventario.limpar_contagem(self._id, item.produto_id)
        except ErroERP as erro:
            QMessageBox.warning(self, "Inventário", str(erro))
        self._recarregar(item.produto_id)

    # ---------- Encerramento

    def _texto_confirmacao(self) -> str:
        """Resumo do que muda e aviso dos produtos que não foram contados."""
        faltando = [item for item in self.itens if item.contado is None]
        # Só muda quem tem no estoque algo além do que está em condicional.
        zerar = [item for item in faltando if item.estoque != item.em_condicional]
        com_diferenca = sum(bool(item.diferenca) for item in self.itens)
        linhas = [
            self.label_resumo.text(),
            f"Produtos com o estoque alterado: {com_diferenca + len(zerar)}",
        ]
        if zerar:
            pecas = sum(max(item.estoque - item.em_condicional, 0) for item in zerar)
            linhas.append(
                f"\nATENÇÃO: {len(zerar)} produto(s) não contado(s) ficarão com "
                f"estoque 0 ({pecas} peça(s) a menos):"
            )
            linhas.extend(
                f"• {item.produto_id} - "
                f"{nome_com_variacao(item.nome, item.cor, item.tamanho)}"
                for item in zerar[:MAXIMO_LISTADOS]
            )
            if len(zerar) > MAXIMO_LISTADOS:
                linhas.append(
                    f"• e mais {len(zerar) - MAXIMO_LISTADOS} "
                    '(veja em Mostrar: "Não contados")'
                )
            if any(item.em_condicional for item in zerar):
                linhas.append("As peças em condicional continuam no estoque.")
        linhas.append("\nDepois de finalizar, a contagem não pode ser alterada.")
        linhas.append("Deseja finalizar?")
        return "\n".join(linhas)

    def _finalizar(self) -> None:
        resposta = QMessageBox.question(
            self,
            "Finalizar inventário",
            self._texto_confirmacao(),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return
        try:
            alterados = Inventario.finalizar(self._id)
        except (DadoInvalido, ErroERP) as erro:
            QMessageBox.warning(self, "Finalizar inventário", str(erro))
            return
        QMessageBox.information(
            self,
            "Inventário finalizado",
            f"Estoque atualizado em {alterados} produto(s).",
        )
        self.accept()
