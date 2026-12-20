# \erp\views\config_view.py
"""Tela Configurações: empresa, logo, backup, aparência e devoluções.

Os cartões ficam numa página só, agrupados em seções. À esquerda, um índice
leva a cada seção (e acompanha a rolagem) e uma busca mostra só os cartões que
têm as palavras digitadas.

Os campos ficam sempre editáveis. Qualquer alteração mostra a barra
"Há alterações não salvas", que salva ou descarta tudo de uma vez.
"""

from dataclasses import dataclass

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QImage, QPixmap
from PyQt6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QScrollBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.config import AcessoWeb, Config, obter_config
from mainerp.core.exceptions import DadoInvalido
from mainerp.data.automatic_backup import BACKUP_RETENTION, listar_backups_automaticos
from mainerp.data.models.empresa import Empresa, formatar_cep
from mainerp.data.models.opcao_produto import (
    CLASSIFICACOES,
    Cor,
    OpcaoProduto,
    Tamanho,
)
from mainerp.domain.utils.contatos import formatar_telefone
from mainerp.domain.utils.documentos import formatar_documento, normalizar_documento
from mainerp.domain.utils.helpers import chave_alfabetica
from mainerp.ui.dialogs.backup_dialog import (
    BackupConfig,
    BackupDialog,
    pasta_backups_automaticos,
    ultimo_backup,
)
from mainerp.ui.dialogs.opcoes_produto_dialog import OpcoesProdutoDialog
from mainerp.ui.dialogs.restore_backup_dialog import RestoreBackupDialog
from mainerp.ui.formulario import (
    SelectAllDoubleSpinBox,
    SelectAllLineEdit,
    SelectAllSpinBox,
    ajustar_recuo_campo_numerico,
)
from mainerp.ui.icones import icone
from mainerp.ui.listagem_modelo import apenas_digitos
from mainerp.ui.styles import cores_ativas
from mainerp.ui.theme_tokens import DIMENSOES

UFS = (
    "",
    "AC",
    "AL",
    "AM",
    "AP",
    "BA",
    "CE",
    "DF",
    "ES",
    "GO",
    "MA",
    "MG",
    "MS",
    "MT",
    "PA",
    "PB",
    "PE",
    "PI",
    "PR",
    "RJ",
    "RN",
    "RO",
    "RR",
    "RS",
    "SC",
    "SE",
    "SP",
    "TO",
)

# Área quadrada da logo; a imagem é reduzida sem distorcer.
LOGO_LADO = 120
# Lado maior do logo gravado, em pixels. Nos PDFs ele ocupa até 24 mm (cerca de
# 280 px a 300 dpi); imagens maiores são reduzidas ao salvar.
LOGO_MAXIMO = 600
AJUDA_ENDERECO_ANTIGO = (
    "O endereço cadastrado antes foi colocado em Logradouro. "
    "Separe número, bairro, cidade e CEP nos campos certos e salve."
)


def _juntar(itens: list[str]) -> str:
    """Junta itens de uma frase: a; a e b; a, b e c."""
    if len(itens) <= 1:
        return "".join(itens)
    return f"{', '.join(itens[:-1])} e {itens[-1]}"


def preparar_logo(caminho: str) -> bytes:
    """Lê o logo escolhido e devolve os bytes a gravar.

    Imagens com o lado maior acima de ``LOGO_MAXIMO`` são reduzidas,
    mantendo a proporção (PNG se tiver transparência, senão JPEG); as demais
    são gravadas como estão. Levanta ``ValueError`` se o arquivo não puder
    ser lido ou não for mais uma imagem.
    """
    try:
        with open(caminho, "rb") as arquivo:
            dados = arquivo.read()
    except OSError as erro:
        raise ValueError(
            f"Não foi possível ler o arquivo do logo ({erro.strerror or erro}). "
            "Escolha o logo novamente."
        ) from erro
    imagem = QImage()
    if not imagem.loadFromData(dados):
        raise ValueError(
            "O arquivo do logo não é mais uma imagem válida. Escolha o logo novamente."
        )
    if max(imagem.width(), imagem.height()) <= LOGO_MAXIMO:
        return dados

    reduzida = imagem.scaled(
        LOGO_MAXIMO,
        LOGO_MAXIMO,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    transparente = reduzida.hasAlphaChannel()
    saida = QByteArray()
    buffer = QBuffer(saida)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    gravou = reduzida.save(
        buffer, "PNG" if transparente else "JPG", -1 if transparente else 90
    )
    buffer.close()
    if not gravou:
        raise ValueError("Não foi possível reduzir a imagem do logo.")
    return bytes(saida.data())


def perguntar_saida(pai: QWidget) -> str:
    """Pergunta o que fazer com alterações pendentes.

    Retorna "salvar", "descartar" ou "cancelar".
    """
    caixa = QMessageBox(pai)
    caixa.setIcon(QMessageBox.Icon.Question)
    caixa.setWindowTitle("Alterações não salvas")
    caixa.setText("Há alterações não salvas nas configurações.")
    caixa.setInformativeText("Deseja salvar antes de sair?")
    salvar = caixa.addButton("Salvar", QMessageBox.ButtonRole.AcceptRole)
    descartar = caixa.addButton("Descartar", QMessageBox.ButtonRole.DestructiveRole)
    caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    caixa.setDefaultButton(salvar)
    caixa.exec()
    clicado = caixa.clickedButton()
    if clicado is salvar:
        return "salvar"
    if clicado is descartar:
        return "descartar"
    return "cancelar"


# Largura máxima da coluna de cartões: em telas largas, linhas de texto muito
# compridas ficam difíceis de ler.
LARGURA_MAXIMA_CARTOES = 880
# Distância, em pixels, para considerar que a rolagem chegou a uma seção.
FOLGA_SECAO = 8


@dataclass
class _Secao:
    titulo: QLabel
    cartoes: tuple[QFrame, ...]
    item: QListWidgetItem


def _texto_pesquisavel(cartao: QWidget) -> str:
    """Textos de rótulos e botões do cartão, sem acentos e em minúsculas."""
    textos = [rotulo.text() for rotulo in cartao.findChildren(QLabel)]
    textos += [botao.text() for botao in cartao.findChildren(QAbstractButton)]
    return chave_alfabetica(" ".join(textos))


class ConfigView(QWidget):
    empresa_alterada = pyqtSignal(str)
    acesso_web_alterado = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.empresa = Empresa.buscar()
        self.logo_path = None
        self._logo_removido = False
        self._estado_salvo: dict[str, object] = {}
        self.initUI()
        self.carregar_configuracoes()

    # ========== MONTAGEM ==========

    def initUI(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        # Mesma margem das listagens, para o título ficar na mesma posição
        layout.setContentsMargins(12, 12, 12, 12)

        titulo = QLabel("Configurações")
        titulo.setProperty("class", "title")
        layout.addWidget(titulo)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)
        lateral = QVBoxLayout()
        lateral.setSpacing(8)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar configuração")
        self.busca.setClearButtonEnabled(True)
        self.busca.addAction(
            icone("search", cores_ativas().text_secondary),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.busca.textChanged.connect(self._filtrar)
        lateral.addWidget(self.busca)
        self.indice = QListWidget()
        self.indice.setIconSize(QSize(18, 18))
        self.indice.currentRowChanged.connect(self._ir_para_secao)
        lateral.addWidget(self.indice, 1)
        corpo.addLayout(lateral)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setProperty("estiloVisual", "config-page-scroll")
        conteudo = QWidget()
        conteudo.setMaximumWidth(LARGURA_MAXIMA_CARTOES)
        self._coluna = QVBoxLayout(conteudo)
        self._coluna.setContentsMargins(0, 0, 8, 0)
        self._coluna.setSpacing(12)

        self._secoes: list[_Secao] = []
        # Evita que índice e rolagem fiquem se corrigindo um ao outro.
        self._sincronizando = False
        self._adicionar_secao(
            "Empresa",
            "building-2",
            self._criar_cartao_empresa(),
            self._criar_cartao_logo(),
        )
        self._adicionar_secao(
            "Produtos e estoque",
            "package",
            self._criar_cartao_produtos(),
            self._criar_cartao_estoque(),
            self._criar_cartao_precos(),
        )
        self._adicionar_secao(
            "Clientes e vendas",
            "users",
            self._criar_cartao_clientes(),
            self._criar_cartao_devolucoes(),
        )
        self._adicionar_secao("Aparência", "settings", self._criar_cartao_aparencia())
        self._adicionar_secao(
            "Acesso pelo navegador",
            "external-link",
            self._criar_cartao_acesso_web(),
        )
        self._adicionar_secao(
            "Backup", "hard-drive-download", self._criar_cartao_backup()
        )
        self.sem_resultado = self._criar_ajuda("Nenhuma configuração encontrada.")
        self.sem_resultado.setVisible(False)
        self._coluna.addWidget(self.sem_resultado)
        self._coluna.addStretch()

        self.scroll_area.setWidget(conteudo)
        barra = self._barra_rolagem()
        if barra is not None:
            barra.valueChanged.connect(self._sincronizar_indice)
        corpo.addWidget(self.scroll_area, 1)
        layout.addLayout(corpo, 1)
        layout.addWidget(self._criar_barra_salvar())

        # Largura do índice pelo nome mais longo, para caber em qualquer escala.
        self.indice.ensurePolished()
        metricas = self.indice.fontMetrics()
        largura = max(
            metricas.horizontalAdvance(secao.item.text()) for secao in self._secoes
        )
        largura += self.indice.iconSize().width() + 56  # ícone, recuos e bordas
        self.indice.setFixedWidth(largura)
        # Itens altos o bastante para o clique, como os botões da navegação.
        altura = metricas.height() + 2 * DIMENSOES.espacamento + 2
        for secao in self._secoes:
            secao.item.setSizeHint(QSize(largura - 8, altura))
        self.indice.setSpacing(1)
        self.busca.setFixedWidth(largura)
        self.indice.setCurrentRow(0)

    # ========== ÍNDICE E BUSCA ==========

    def _adicionar_secao(self, titulo: str, icone_nome: str, *cartoes: QFrame) -> None:
        if self._secoes:
            self._coluna.addSpacing(8)
        rotulo = QLabel(titulo)
        rotulo.setProperty("class", "config-section-title")
        self._coluna.addWidget(rotulo)
        for cartao in cartoes:
            self._coluna.addWidget(cartao)
        item = QListWidgetItem(icone(icone_nome, cores_ativas().accent), titulo)
        self.indice.addItem(item)
        self._secoes.append(_Secao(rotulo, cartoes, item))

    def _barra_rolagem(self) -> QScrollBar | None:
        return self.scroll_area.verticalScrollBar()

    def _ir_para_secao(self, linha: int) -> None:
        """Rola a página até a seção escolhida no índice."""
        barra = self._barra_rolagem()
        if self._sincronizando or linha < 0 or barra is None:
            return
        self._sincronizando = True
        try:
            barra.setValue(self._secoes[linha].titulo.y())
        finally:
            self._sincronizando = False

    def _sincronizar_indice(self, valor: int) -> None:
        """Marca no índice a seção que está no topo da página."""
        barra = self._barra_rolagem()
        visiveis = [
            linha
            for linha, secao in enumerate(self._secoes)
            if not secao.item.isHidden()
        ]
        if self._sincronizando or barra is None or not visiveis:
            return
        atual = visiveis[0]
        for linha in visiveis:
            if self._secoes[linha].titulo.y() <= valor + FOLGA_SECAO:
                atual = linha
        # No fim da página, a última seção pode ser curta demais para chegar ao
        # topo; ela fica marcada assim mesmo.
        if 0 < barra.maximum() <= valor:
            atual = visiveis[-1]
        self._sincronizando = True
        try:
            self.indice.setCurrentRow(atual)
        finally:
            self._sincronizando = False

    def _filtrar(self, texto: str) -> None:
        """Mostra só os cartões que têm todas as palavras buscadas."""
        palavras = chave_alfabetica(texto).split()
        encontrou = False
        for secao in self._secoes:
            nome = chave_alfabetica(secao.titulo.text())
            quantos = 0
            for cartao in secao.cartoes:
                alvo = f"{nome} {_texto_pesquisavel(cartao)}"
                mostrar = all(palavra in alvo for palavra in palavras)
                cartao.setVisible(mostrar)
                quantos += mostrar
            secao.titulo.setVisible(quantos > 0)
            secao.item.setHidden(quantos == 0)
            encontrou = encontrou or quantos > 0
        self.sem_resultado.setVisible(not encontrou)
        self._coluna.activate()
        barra = self._barra_rolagem()
        if barra is not None:
            barra.setValue(0)
        self._sincronizar_indice(0)

    def _criar_cartao(self, titulo, icone_nome, descricao=None):
        cartao = QFrame()
        cartao.setProperty("class", "config-cartao")
        cartao.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(cartao)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(8)

        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(8)
        simbolo = QLabel()
        simbolo.setPixmap(
            icone(icone_nome, cores_ativas().accent).pixmap(QSize(18, 18))
        )
        cabecalho.addWidget(simbolo)
        titulo_label = QLabel(titulo)
        titulo_label.setProperty("class", "config-cartao-titulo")
        cabecalho.addWidget(titulo_label)
        cabecalho.addStretch()
        layout.addLayout(cabecalho)

        if descricao:
            layout.addWidget(self._criar_ajuda(descricao))
        return cartao, layout

    @staticmethod
    def _criar_rotulo(texto):
        rotulo = QLabel(texto)
        rotulo.setProperty("class", "config-field-label")
        return rotulo

    @staticmethod
    def _criar_ajuda(texto):
        ajuda = QLabel(texto)
        ajuda.setWordWrap(True)
        ajuda.setProperty("class", "muted")
        return ajuda

    def _adicionar_campo(self, grade, rotulo, campo, linha, coluna, colunas=1):
        grade.addWidget(self._criar_rotulo(rotulo), linha, coluna, 1, colunas)
        grade.addWidget(campo, linha + 1, coluna, 1, colunas)

    def _criar_cartao_empresa(self):
        cartao, layout = self._criar_cartao(
            "Empresa",
            "building-2",
            "Dados impressos nos comprovantes e relatórios.",
        )
        grade = QGridLayout()
        grade.setHorizontalSpacing(12)
        grade.setVerticalSpacing(4)

        self.nome_edit = SelectAllLineEdit()
        self.nome_edit.setPlaceholderText("Nome completo da empresa")
        self.cnpj_edit = SelectAllLineEdit()
        self.cnpj_edit.setPlaceholderText("00.000.000/0000-00")
        self.telefone_edit = SelectAllLineEdit()
        self.telefone_edit.setPlaceholderText("(00) 00000-0000")
        self.email_edit = SelectAllLineEdit()
        self.email_edit.setPlaceholderText("contato@empresa.com")
        self._adicionar_campo(grade, "Nome da empresa", self.nome_edit, 0, 0, 3)
        self._adicionar_campo(grade, "CNPJ", self.cnpj_edit, 0, 3)
        self._adicionar_campo(grade, "Telefone", self.telefone_edit, 2, 0)
        self._adicionar_campo(grade, "E-mail", self.email_edit, 2, 1, 3)

        self.cep_edit = SelectAllLineEdit()
        self.cep_edit.setPlaceholderText("00000-000")
        self.logradouro_edit = SelectAllLineEdit()
        self.logradouro_edit.setPlaceholderText("Rua, avenida...")
        self.numero_edit = SelectAllLineEdit()
        self.complemento_edit = SelectAllLineEdit()
        self.complemento_edit.setPlaceholderText("Sala, loja...")
        self.bairro_edit = SelectAllLineEdit()
        self.cidade_edit = SelectAllLineEdit()
        self.uf_combo = QComboBox()
        for uf in UFS:
            self.uf_combo.addItem(uf, uf)
        self._adicionar_campo(grade, "CEP", self.cep_edit, 4, 0)
        self._adicionar_campo(grade, "Logradouro", self.logradouro_edit, 4, 1, 2)
        self._adicionar_campo(grade, "Número", self.numero_edit, 4, 3)
        self._adicionar_campo(grade, "Complemento", self.complemento_edit, 6, 0, 2)
        self._adicionar_campo(grade, "Bairro", self.bairro_edit, 6, 2, 2)
        self._adicionar_campo(grade, "Cidade", self.cidade_edit, 8, 0, 3)
        self._adicionar_campo(grade, "UF", self.uf_combo, 8, 3)
        grade.setColumnStretch(1, 1)
        grade.setColumnStretch(2, 1)
        # Telefone/CEP e CNPJ/Número/UF precisam caber inteiros em qualquer escala.
        metricas = self.cnpj_edit.fontMetrics()
        folga = 28  # bordas e margens internas do campo
        grade.setColumnMinimumWidth(
            0, metricas.horizontalAdvance("(00) 00000-0000") + folga
        )
        grade.setColumnMinimumWidth(
            3, metricas.horizontalAdvance("00.000.000/0000-00") + folga
        )
        layout.addLayout(grade)

        self.ajuda_endereco = self._criar_ajuda(AJUDA_ENDERECO_ANTIGO)
        self.ajuda_endereco.setVisible(False)
        layout.addWidget(self.ajuda_endereco)

        self.cnpj_edit.editingFinished.connect(
            lambda: self.cnpj_edit.setText(formatar_documento(self.cnpj_edit.text()))
        )
        self.telefone_edit.editingFinished.connect(
            lambda: self.telefone_edit.setText(
                formatar_telefone(self.telefone_edit.text())
            )
        )
        self.cep_edit.editingFinished.connect(
            lambda: self.cep_edit.setText(formatar_cep(self.cep_edit.text()))
        )
        for campo in self._campos_empresa():
            campo.textChanged.connect(self._atualizar_barra)
        self.uf_combo.currentIndexChanged.connect(self._atualizar_barra)
        return cartao

    def _criar_cartao_logo(self):
        cartao, layout = self._criar_cartao("Logo", "file-text")
        linha = QHBoxLayout()
        linha.setSpacing(12)

        self.logo_label = QLabel()
        self.logo_label.setFixedSize(LOGO_LADO, LOGO_LADO)
        self.logo_label.setProperty("estiloVisual", "configuracao-logo")
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.logo_label.setToolTip("Clique para escolher a imagem")
        self.logo_label.mousePressEvent = self.selecionar_logo
        linha.addWidget(self.logo_label)

        botoes = QVBoxLayout()
        botoes.setSpacing(8)
        self.btn_selecionar_logo = QPushButton("Escolher imagem…")
        self.btn_selecionar_logo.setProperty("class", "secondary")
        self.btn_selecionar_logo.clicked.connect(self.selecionar_logo)
        self.btn_remover_logo = QPushButton("Remover")
        # Reversível na hora (basta escolher a imagem de novo): neutro.
        self.btn_remover_logo.setProperty("class", "secondary")
        self.btn_remover_logo.clicked.connect(self.remover_logo)
        botoes.addWidget(self.btn_selecionar_logo)
        botoes.addWidget(self.btn_remover_logo)
        botoes.addStretch()
        linha.addLayout(botoes)
        linha.addWidget(
            self._criar_ajuda(
                "Aparece nos comprovantes e relatórios em PDF. Use PNG ou JPG."
            ),
            1,
        )
        layout.addLayout(linha)
        return cartao

    def _criar_cartao_backup(self):
        cartao, layout = self._criar_cartao(
            "Backup e restauração", "hard-drive-download"
        )
        grade = QGridLayout()
        grade.setHorizontalSpacing(12)
        grade.setVerticalSpacing(4)
        self.ultimo_backup_label = QLabel()
        self.copias_automaticas_label = QLabel()
        self.copias_automaticas_label.setWordWrap(True)
        self.ultimo_manual_label = QLabel()
        for linha, (rotulo, valor) in enumerate(
            (
                ("Último backup", self.ultimo_backup_label),
                ("Cópias automáticas", self.copias_automaticas_label),
                ("Último backup manual", self.ultimo_manual_label),
            )
        ):
            grade.addWidget(self._criar_rotulo(rotulo), linha, 0)
            grade.addWidget(valor, linha, 1)
        grade.setColumnStretch(1, 1)
        layout.addLayout(grade)

        cores = cores_ativas()
        botoes = QHBoxLayout()
        botoes.setSpacing(8)
        self.btn_backup = QPushButton("Fazer backup agora")
        self.btn_backup.setProperty("class", "primary")
        self.btn_backup.setIcon(
            icone("hard-drive-download", cores.button_semantic_text)
        )
        self.btn_backup.clicked.connect(self._criar_backup)
        self.btn_restore = QPushButton("Restaurar…")
        # Só abre a janela de restauração: neutro. O vermelho fica no
        # "Restaurar este backup", que de fato substitui os dados.
        self.btn_restore.setProperty("class", "secondary")
        self.btn_restore.setIcon(icone("rotate-ccw", cores.text_primary))
        self.btn_restore.clicked.connect(self._restaurar_backup)
        self.btn_pasta_backups = QPushButton("Abrir pasta de backups")
        self.btn_pasta_backups.setProperty("class", "secondary")
        self.btn_pasta_backups.setIcon(icone("folder-open", cores.text_primary))
        self.btn_pasta_backups.setToolTip("Pasta onde ficam as cópias automáticas")
        self.btn_pasta_backups.clicked.connect(self._abrir_pasta_backups)
        for botao in (self.btn_backup, self.btn_restore, self.btn_pasta_backups):
            botao.setIconSize(QSize(16, 16))
            # Largura pelo texto: sem espaço, a coluna cresce em vez de cortar.
            botao.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            botoes.addWidget(botao)
        botoes.addStretch()
        layout.addLayout(botoes)
        return cartao

    def _criar_cartao_aparencia(self):
        cartao, layout = self._criar_cartao("Aparência", "settings")
        linha = QHBoxLayout()
        linha.setSpacing(16)
        self.tema_grupo = QButtonGroup(self)
        self.tema_claro = QRadioButton("Claro")
        self.tema_escuro = QRadioButton("Escuro")
        for botao in (self.tema_claro, self.tema_escuro):
            self.tema_grupo.addButton(botao)
            linha.addWidget(botao)
            botao.toggled.connect(self._atualizar_barra)
        linha.addStretch()
        layout.addLayout(linha)
        layout.addWidget(
            self._criar_ajuda("Ao salvar outro tema, o Pluma reinicia para aplicá-lo.")
        )
        return cartao

    def _criar_cartao_acesso_web(self):
        cartao, layout = self._criar_cartao("Acesso pelo navegador", "external-link")
        self.acesso_web_check = QCheckBox("Permitir acesso pelo navegador")
        self.acesso_web_check.toggled.connect(self._atualizar_barra)
        layout.addWidget(self.acesso_web_check)
        ajuda = self._criar_ajuda(
            "Consulta de clientes, condicionais, vendas e produtos e recebimento de "
            "parcelas, enquanto o Pluma estiver aberto. Neste computador: "
            f'<a style="color: {cores_ativas().accent_text}" '
            'href="http://127.0.0.1:8000">http://127.0.0.1:8000</a>'
        )
        ajuda.setOpenExternalLinks(True)
        layout.addWidget(ajuda)

        layout.addWidget(
            self._criar_rotulo("Login para usar fora da loja (Cloudflare)")
        )
        grade = QGridLayout()
        grade.setHorizontalSpacing(12)
        grade.setVerticalSpacing(4)
        self.web_endereco_edit = SelectAllLineEdit()
        self.web_endereco_edit.setPlaceholderText("pluma.suaempresa.com.br")
        self.web_equipe_edit = SelectAllLineEdit()
        self.web_equipe_edit.setPlaceholderText("equipe.cloudflareaccess.com")
        self.web_codigo_edit = SelectAllLineEdit()
        self.web_codigo_edit.setPlaceholderText("Application Audience (AUD) Tag")
        self._adicionar_campo(grade, "Endereço do site", self.web_endereco_edit, 0, 0)
        self._adicionar_campo(grade, "Equipe", self.web_equipe_edit, 0, 1)
        self._adicionar_campo(
            grade, "Código do aplicativo", self.web_codigo_edit, 2, 0, 2
        )
        grade.setColumnStretch(0, 1)
        grade.setColumnStretch(1, 1)
        layout.addLayout(grade)
        for campo in self._campos_acesso_web().values():
            campo.textChanged.connect(self._atualizar_barra)
        layout.addWidget(
            self._criar_ajuda(
                "Em branco, o acesso funciona só neste computador. De fora, o Pluma "
                "confere o login da Cloudflare em cada página."
            )
        )
        return cartao

    def _campos_acesso_web(self) -> dict[str, SelectAllLineEdit]:
        return {
            "endereco": self.web_endereco_edit,
            "equipe": self.web_equipe_edit,
            "codigo": self.web_codigo_edit,
        }

    def _acesso_web_escolhido(self) -> AcessoWeb:
        # O sistema digita em maiúsculas; site e código são em minúsculas.
        textos = {
            chave: campo.text().strip().lower()
            for chave, campo in self._campos_acesso_web().items()
        }
        # Aceita o endereço copiado do navegador.
        for chave in ("endereco", "equipe"):
            textos[chave] = textos[chave].removeprefix("https://").rstrip("/")
        textos["equipe"] = textos["equipe"].removesuffix(".cloudflareaccess.com")
        return AcessoWeb(self.acesso_web_check.isChecked(), **textos)

    def _mostrar_acesso_web(self, acesso: AcessoWeb) -> None:
        self.acesso_web_check.setChecked(acesso.ligado)
        for chave, campo in self._campos_acesso_web().items():
            campo.setText(getattr(acesso, chave))
            campo.setCursorPosition(0)

    def _criar_cartao_devolucoes(self):
        cartao, layout = self._criar_cartao("Devoluções", "rotate-ccw")
        linha = QHBoxLayout()
        linha.setSpacing(8)
        linha.addWidget(self._criar_rotulo("Prazo para devolução"))
        self.prazo_devolucao_spin = SelectAllSpinBox()
        self.prazo_devolucao_spin.setRange(
            Config.PRAZO_DEVOLUCAO_MINIMO, Config.PRAZO_DEVOLUCAO_MAXIMO
        )
        ajustar_recuo_campo_numerico(self.prazo_devolucao_spin)
        # Três dígitos (até 365) + recuo do texto (2x), padding do QSS (2x) e bordas.
        # ensurePolished aplica a fonte do tema antes de medir.
        self.prazo_devolucao_spin.ensurePolished()
        self.prazo_devolucao_spin.setFixedWidth(
            self.prazo_devolucao_spin.fontMetrics().horizontalAdvance("000")
            + 4 * DIMENSOES.espacamento
            + 6
        )
        self.prazo_devolucao_spin.valueChanged.connect(self._atualizar_barra)
        linha.addWidget(self.prazo_devolucao_spin)
        linha.addWidget(self._criar_rotulo("dias"))
        linha.addStretch()
        layout.addLayout(linha)
        layout.addWidget(
            self._criar_ajuda(
                "Depois do prazo, a devolução pede confirmação antes de ser registrada."
            )
        )
        return cartao

    def _criar_cartao_produtos(self):
        cartao, layout = self._criar_cartao("Produtos", "tag")
        layout.addWidget(self._criar_rotulo("Campos obrigatórios no cadastro"))
        linha = QHBoxLayout()
        linha.setSpacing(16)
        self.produto_obrigatorio_checks: dict[str, QCheckBox] = {}
        for campo, texto in (("cor", "Cor"), ("tamanho", "Tamanho")):
            check = QCheckBox(texto)
            check.toggled.connect(self._atualizar_barra)
            self.produto_obrigatorio_checks[campo] = check
            linha.addWidget(check)
        linha.addStretch()
        layout.addLayout(linha)
        layout.addWidget(
            self._criar_ajuda(
                "O nome é sempre obrigatório. Os campos marcados passam a ser "
                "exigidos ao cadastrar ou editar um produto; produtos já "
                "cadastrados sem eles continuam sendo vendidos."
            )
        )

        layout.addWidget(self._criar_rotulo("Listas do cadastro"))
        listas = QHBoxLayout()
        listas.setSpacing(8)
        self.botoes_listas: dict[str, QPushButton] = {}
        for modelo in (Cor, Tamanho, *CLASSIFICACOES):
            botao = QPushButton(modelo.PLURAL.capitalize())
            botao.setProperty("class", "secondary")
            botao.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            botao.clicked.connect(lambda _=False, m=modelo: self._abrir_lista(m))
            self.botoes_listas[modelo.COLUNA_PRODUTO] = botao
            listas.addWidget(botao)
        listas.addStretch()
        layout.addLayout(listas)
        layout.addWidget(
            self._criar_ajuda(
                "Incluir, renomear e excluir. Renomear muda também os produtos que "
                "usam o nome; um item em uso por produto ativo não é excluído. "
                "Essas mudanças valem na hora, sem precisar salvar."
            )
        )
        return cartao

    def _abrir_lista(self, modelo: type[OpcaoProduto]) -> None:
        """Abre a mesma janela do botão "+" do cadastro de produtos."""
        janela = OpcoesProdutoDialog(modelo, self)
        janela.exec()
        janela.deleteLater()

    def _campos_obrigatorios_produto_escolhidos(self) -> tuple[str, ...]:
        return tuple(
            campo
            for campo, check in self.produto_obrigatorio_checks.items()
            if check.isChecked()
        )

    def _criar_cartao_estoque(self):
        cartao, layout = self._criar_cartao("Estoque", "package")
        self.estoque_negativo_check = QCheckBox("Permitir estoque negativo")
        self.estoque_negativo_check.toggled.connect(self._atualizar_barra)
        layout.addWidget(self.estoque_negativo_check)
        layout.addWidget(
            self._criar_ajuda(
                "Marcada, vendas e condicionais podem passar do estoque disponível "
                "depois de uma confirmação, e o cadastro aceita estoque negativo. "
                "Desmarcada, o estoque não fica mais negativo; o que já está "
                "negativo permanece."
            )
        )
        return cartao

    def _criar_cartao_precos(self):
        cartao, layout = self._criar_cartao("Preços", "wallet")
        linha = QHBoxLayout()
        linha.setSpacing(8)
        self.markup_minimo_check = QCheckBox("Exigir markup mínimo de")
        linha.addWidget(self.markup_minimo_check)
        self.markup_minimo_spin = SelectAllDoubleSpinBox()
        self.markup_minimo_spin.setRange(0, Config.MARKUP_MINIMO_MAXIMO)
        self.markup_minimo_spin.setDecimals(2)
        ajustar_recuo_campo_numerico(self.markup_minimo_spin)
        self.markup_minimo_spin.ensurePolished()
        self.markup_minimo_spin.setFixedWidth(
            self.markup_minimo_spin.fontMetrics().horizontalAdvance("0000,00")
            + 4 * DIMENSOES.espacamento
            + 6
        )
        linha.addWidget(self.markup_minimo_spin)
        linha.addWidget(self._criar_rotulo("% sobre o custo"))
        linha.addStretch()
        layout.addLayout(linha)
        self.markup_minimo_check.toggled.connect(self.markup_minimo_spin.setEnabled)
        self.markup_minimo_check.toggled.connect(self._atualizar_barra)
        self.markup_minimo_spin.valueChanged.connect(self._atualizar_barra)
        layout.addWidget(
            self._criar_ajuda(
                "Marcada, o preço de venda de um produto não pode ficar abaixo do "
                "custo mais esse percentual. É conferido ao cadastrar um produto ou "
                "ao mudar o custo ou o preço; produtos já cadastrados abaixo do "
                "mínimo continuam sendo vendidos."
            )
        )
        return cartao

    def _markup_minimo_escolhido(self) -> float | None:
        if not self.markup_minimo_check.isChecked():
            return None
        return round(self.markup_minimo_spin.value(), 2)

    def _criar_cartao_clientes(self):
        cartao, layout = self._criar_cartao("Clientes", "users")
        layout.addWidget(self._criar_rotulo("Campos obrigatórios no cadastro"))
        linha = QHBoxLayout()
        linha.setSpacing(16)
        self.obrigatorio_checks: dict[str, QCheckBox] = {}
        for campo, texto in (
            ("cpf_cnpj", "CPF/CNPJ"),
            ("email", "E-mail"),
            ("telefone", "Telefone"),
        ):
            check = QCheckBox(texto)
            check.toggled.connect(self._atualizar_barra)
            self.obrigatorio_checks[campo] = check
            linha.addWidget(check)
        linha.addStretch()
        layout.addLayout(linha)
        layout.addWidget(
            self._criar_ajuda(
                "O nome é sempre obrigatório. Os campos marcados passam a ser "
                "exigidos ao cadastrar ou editar um cliente; quem já está "
                "cadastrado sem eles só precisa completá-los ao ser editado."
            )
        )
        return cartao

    def _campos_obrigatorios_escolhidos(self) -> tuple[str, ...]:
        return tuple(
            campo
            for campo, check in self.obrigatorio_checks.items()
            if check.isChecked()
        )

    def _criar_barra_salvar(self):
        self.barra_salvar = QFrame()
        self.barra_salvar.setProperty("class", "config-barra-salvar")
        layout = QHBoxLayout(self.barra_salvar)
        layout.setContentsMargins(12, 6, 8, 6)
        layout.setSpacing(8)
        aviso = QLabel("Há alterações não salvas.")
        aviso.setProperty("class", "config-barra-texto")
        layout.addWidget(aviso)
        layout.addStretch()
        self.btn_descartar = QPushButton("Descartar")
        self.btn_descartar.setProperty("class", "secondary")
        self.btn_descartar.clicked.connect(self.descartar_alteracoes)
        self.btn_salvar = QPushButton("Salvar alterações")
        self.btn_salvar.setProperty("class", "primary")
        self.btn_salvar.setIcon(icone("check", cores_ativas().button_semantic_text))
        self.btn_salvar.setIconSize(QSize(16, 16))
        self.btn_salvar.clicked.connect(self.salvar_configuracoes)
        # Padrão dos diálogos: confirmar à esquerda de Descartar.
        layout.addWidget(self.btn_salvar)
        layout.addWidget(self.btn_descartar)
        self.setTabOrder(self.btn_salvar, self.btn_descartar)
        self.barra_salvar.setVisible(False)
        return self.barra_salvar

    def showEvent(self, event):
        super().showEvent(event)
        # Backups automáticos acontecem em segundo plano: atualiza ao exibir.
        self.atualizar_informacoes_backup()

    # ========== ESTADO ==========

    def _campos_endereco(self):
        return {
            "logradouro": self.logradouro_edit,
            "numero": self.numero_edit,
            "complemento": self.complemento_edit,
            "bairro": self.bairro_edit,
            "cidade": self.cidade_edit,
            "cep": self.cep_edit,
        }

    def _campos_empresa(self):
        return [
            self.nome_edit,
            self.cnpj_edit,
            self.telefone_edit,
            self.email_edit,
            *self._campos_endereco().values(),
        ]

    def _tema_escolhido(self) -> str:
        return "dark" if self.tema_escuro.isChecked() else "light"

    def _estado_empresa(self) -> dict[str, object]:
        estado: dict[str, object] = {
            "nome": self.nome_edit.text().strip(),
            "cnpj": normalizar_documento(self.cnpj_edit.text()),
            "telefone": apenas_digitos(self.telefone_edit.text()),
            "email": self.email_edit.text().strip(),
            "uf": self.uf_combo.currentData() or "",
            "logo": self.logo_path or ("removido" if self._logo_removido else ""),
        }
        for chave, campo in self._campos_endereco().items():
            estado[chave] = campo.text().strip()
        estado["cep"] = apenas_digitos(self.cep_edit.text())
        return estado

    def _estado_atual(self) -> dict[str, object]:
        return {
            "empresa": self._estado_empresa(),
            "tema": self._tema_escolhido(),
            "prazo": self.prazo_devolucao_spin.value(),
            "estoque_negativo": self.estoque_negativo_check.isChecked(),
            "obrigatorios": self._campos_obrigatorios_escolhidos(),
            "obrigatorios_produto": self._campos_obrigatorios_produto_escolhidos(),
            "markup_minimo": self._markup_minimo_escolhido(),
            "acesso_web": self._acesso_web_escolhido(),
        }

    def ha_alteracoes_pendentes(self) -> bool:
        return self._estado_atual() != self._estado_salvo

    def _atualizar_barra(self, *_args):
        if self._estado_salvo:
            self.barra_salvar.setVisible(self.ha_alteracoes_pendentes())

    def carregar_configuracoes(self):
        """Mostra os valores salvos e descarta o que não foi salvo."""
        self._estado_salvo = {}  # evita atualizar a barra campo a campo
        self.nome_edit.setText(self.empresa.nome or "")
        self.cnpj_edit.setText(formatar_documento(self.empresa.cnpj))
        self.telefone_edit.setText(formatar_telefone(self.empresa.telefone))
        self.email_edit.setText(self.empresa.email or "")
        for chave, campo in self._campos_endereco().items():
            campo.setText(getattr(self.empresa, chave) or "")
        self.cep_edit.setText(formatar_cep(self.empresa.cep))
        indice_uf = self.uf_combo.findData((self.empresa.uf or "").upper())
        self.uf_combo.setCurrentIndex(max(indice_uf, 0))

        # Endereço de antes da separação em partes: vai para o logradouro.
        endereco_antigo = (self.empresa.endereco or "").strip()
        antigo = bool(endereco_antigo) and not self.empresa.endereco_em_partes()
        if antigo:
            self.logradouro_edit.setText(endereco_antigo)
        self.ajuda_endereco.setVisible(antigo)
        # setText deixa o cursor no fim: num campo estreito (150%) apareceria só o
        # final do texto. O cursor no início mostra o começo.
        for campo in (
            self.nome_edit,
            self.email_edit,
            *self._campos_endereco().values(),
        ):
            campo.setCursorPosition(0)

        config = obter_config()
        tema = config.obter_tema()
        self.tema_claro.setChecked(tema == "light")
        self.tema_escuro.setChecked(tema != "light")
        self.prazo_devolucao_spin.setValue(config.obter_prazo_devolucao())
        self.estoque_negativo_check.setChecked(config.obter_permitir_estoque_negativo())
        markup_minimo = config.obter_markup_minimo()
        self.markup_minimo_check.setChecked(markup_minimo is not None)
        self.markup_minimo_spin.setEnabled(markup_minimo is not None)
        self.markup_minimo_spin.setValue(markup_minimo or 0)
        exigidos = config.obter_campos_obrigatorios_cliente()
        for campo, check in self.obrigatorio_checks.items():
            check.setChecked(campo in exigidos)
        exigidos_produto = config.obter_campos_obrigatorios_produto()
        for campo, check in self.produto_obrigatorio_checks.items():
            check.setChecked(campo in exigidos_produto)
        self._mostrar_acesso_web(config.obter_acesso_web())

        self.logo_path = None
        self._logo_removido = False
        self.atualizar_logo()
        self._estado_salvo = self._estado_atual()
        self.barra_salvar.setVisible(False)

    def descartar_alteracoes(self):
        self.carregar_configuracoes()

    def confirmar_saida(self) -> bool:
        """Pergunta o que fazer com alterações pendentes. False cancela a saída."""
        if not self.ha_alteracoes_pendentes():
            return True
        resposta = perguntar_saida(self)
        if resposta == "salvar":
            return self.salvar_configuracoes()
        if resposta == "descartar":
            self.descartar_alteracoes()
            return True
        return False

    # ========== LOGO ==========

    def _pixmap_logo(self) -> QPixmap | None:
        if self.logo_path:
            pixmap = QPixmap(self.logo_path)
        elif self.empresa.logo and not self._logo_removido:
            pixmap = QPixmap()
            pixmap.loadFromData(self.empresa.logo)
        else:
            return None
        return pixmap

    def atualizar_logo(self):
        pixmap = self._pixmap_logo()
        self.btn_remover_logo.setEnabled(pixmap is not None)
        self.logo_label.clear()
        if pixmap is None:
            self.logo_label.setText("Sem logo")
        elif pixmap.isNull():
            self.logo_label.setText("Imagem inválida")
        else:
            self.logo_label.setPixmap(
                pixmap.scaled(
                    LOGO_LADO - 10,
                    LOGO_LADO - 10,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def selecionar_logo(self, event=None):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher logo",
            "",
            "Imagens (*.png *.jpg *.jpeg *.bmp *.gif);;Todos os arquivos (*)",
        )
        if not file_path:
            return
        if QPixmap(file_path).isNull():
            QMessageBox.warning(
                self,
                "Imagem inválida",
                "Não foi possível abrir este arquivo como imagem. Use PNG ou JPG.",
            )
            return
        self.logo_path = file_path
        self._logo_removido = False
        self.atualizar_logo()
        self._atualizar_barra()

    def remover_logo(self):
        self.logo_path = None
        self._logo_removido = bool(self.empresa.logo)
        self.atualizar_logo()
        self._atualizar_barra()

    # ========== SALVAR ==========

    def _salvar_empresa(self, logo: bytes | None):
        """Grava a empresa; ``logo`` são os bytes de um logo novo, se houver."""
        empresa = self.empresa
        empresa.nome = self.nome_edit.text().strip()
        empresa.cnpj = normalizar_documento(self.cnpj_edit.text())
        empresa.telefone = self.telefone_edit.text()
        empresa.email = self.email_edit.text().strip()
        for chave, campo in self._campos_endereco().items():
            setattr(empresa, chave, campo.text().strip())
        empresa.cep = formatar_cep(self.cep_edit.text())
        empresa.uf = self.uf_combo.currentData() or ""
        empresa.endereco = empresa.endereco_montado()
        if logo is not None:
            empresa.logo = logo
        elif self._logo_removido:
            empresa.logo = None
        empresa.salvar()

    def salvar_configuracoes(self) -> bool:
        """Salva tudo o que mudou. Retorna False se algo não foi salvo."""
        if not self.nome_edit.text().strip():
            QMessageBox.warning(self, "Aviso", "O nome da empresa é obrigatório.")
            self.nome_edit.setFocus()
            return False

        acesso_web = self._acesso_web_escolhido()
        campo_invalido = acesso_web.campo_invalido()
        if campo_invalido is not None:
            QMessageBox.warning(
                self,
                "Acesso pelo navegador",
                {
                    "endereco": "Informe o endereço do site, como pluma.suaempresa.com.br.",
                    "equipe": "Informe a equipe da Cloudflare, como "
                    "equipe.cloudflareaccess.com.",
                    "codigo": "Informe o código do aplicativo: são 64 letras e números, "
                    "na página do aplicativo no Cloudflare Access.",
                }[campo_invalido]
                + "\n\nPara usar só neste computador, deixe os três campos em branco.",
            )
            self._campos_acesso_web()[campo_invalido].setFocus()
            return False

        atual = self._estado_atual()
        salvo = self._estado_salvo
        estoque_negativo = self.estoque_negativo_check.isChecked()
        estoque_negativo_mudou = atual["estoque_negativo"] != salvo.get(
            "estoque_negativo"
        )

        if atual["empresa"] != salvo.get("empresa"):
            logo = None
            if self.logo_path:
                try:
                    logo = preparar_logo(self.logo_path)
                except ValueError as erro:
                    QMessageBox.warning(self, "Logo inválido", str(erro))
                    return False
            original = dict(vars(self.empresa))
            try:
                self._salvar_empresa(logo)
            except DadoInvalido as erro:
                vars(self.empresa).update(original)
                QMessageBox.warning(self, "Dados da empresa", str(erro))
                campo = {
                    "cnpj": self.cnpj_edit,
                    "telefone": self.telefone_edit,
                    "email": self.email_edit,
                }[erro.campo]
                campo.setFocus()
                campo.selectAll()
                return False
            except Exception as e:
                vars(self.empresa).update(original)
                QMessageBox.critical(
                    self, "Erro", f"Erro ao salvar os dados da empresa: {e!s}"
                )
                return False
            self.empresa_alterada.emit(self.empresa.nome)

        config = obter_config()
        prazo = self.prazo_devolucao_spin.value()
        tema = self._tema_escolhido()
        falhas = []
        prazo_falhou = atual["prazo"] != salvo.get(
            "prazo"
        ) and not config.salvar_prazo_devolucao(prazo)
        if prazo_falhou:
            falhas.append("o prazo de devolução")
        estoque_negativo_falhou = (
            estoque_negativo_mudou
            and not config.salvar_permitir_estoque_negativo(estoque_negativo)
        )
        if estoque_negativo_falhou:
            falhas.append("a opção de estoque negativo")
        obrigatorios = self._campos_obrigatorios_escolhidos()
        obrigatorios_falhou = atual["obrigatorios"] != salvo.get(
            "obrigatorios"
        ) and not config.salvar_campos_obrigatorios_cliente(obrigatorios)
        if obrigatorios_falhou:
            falhas.append("os campos obrigatórios de clientes")
        obrigatorios_produto = self._campos_obrigatorios_produto_escolhidos()
        obrigatorios_produto_falhou = atual["obrigatorios_produto"] != salvo.get(
            "obrigatorios_produto"
        ) and not config.salvar_campos_obrigatorios_produto(obrigatorios_produto)
        if obrigatorios_produto_falhou:
            falhas.append("os campos obrigatórios de produtos")
        markup_minimo = self._markup_minimo_escolhido()
        markup_falhou = atual["markup_minimo"] != salvo.get(
            "markup_minimo"
        ) and not config.salvar_markup_minimo(markup_minimo)
        if markup_falhou:
            falhas.append("o markup mínimo")
        acesso_web_mudou = acesso_web != salvo.get("acesso_web")
        acesso_web_falhou = acesso_web_mudou and not config.salvar_acesso_web(
            acesso_web
        )
        if acesso_web_falhou:
            falhas.append("o acesso pelo navegador")
        tema_mudou = atual["tema"] != salvo.get("tema")
        tema_falhou = tema_mudou and not config.salvar_tema(tema)
        if tema_falhou:
            falhas.append("o tema")

        self.carregar_configuracoes()
        if acesso_web_mudou and not acesso_web_falhou:
            self.acesso_web_alterado.emit()
        if falhas:
            # O que não foi salvo continua na tela e mantém a barra visível.
            if prazo_falhou:
                self.prazo_devolucao_spin.setValue(prazo)
            if estoque_negativo_falhou:
                self.estoque_negativo_check.setChecked(estoque_negativo)
            if obrigatorios_falhou:
                for campo, check in self.obrigatorio_checks.items():
                    check.setChecked(campo in obrigatorios)
            if obrigatorios_produto_falhou:
                for campo, check in self.produto_obrigatorio_checks.items():
                    check.setChecked(campo in obrigatorios_produto)
            if markup_falhou:
                self.markup_minimo_check.setChecked(markup_minimo is not None)
                self.markup_minimo_spin.setValue(markup_minimo or 0)
            if acesso_web_falhou:
                self._mostrar_acesso_web(acesso_web)
            if tema_falhou:
                self.tema_escuro.setChecked(tema == "dark")
                self.tema_claro.setChecked(tema != "dark")
            QMessageBox.warning(
                self,
                "Configurações não salvas",
                f"Não foi possível salvar {_juntar(falhas)}. "
                "Verifique o acesso à pasta de dados.",
            )
            return False

        if tema_mudou:
            resposta = QMessageBox.question(
                self,
                "Tema salvo",
                "O novo tema é aplicado ao reiniciar o Pluma.\n\nReiniciar agora?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if resposta == QMessageBox.StandardButton.Yes:
                self._reiniciar_sistema()
            else:
                QMessageBox.information(
                    self,
                    "Tema salvo",
                    "O novo tema será aplicado na próxima abertura do Pluma.",
                )
            return True

        QMessageBox.information(self, "Configurações salvas", "Alterações salvas.")
        return True

    # ========== BACKUP E RESTAURAÇÃO ==========

    def atualizar_informacoes_backup(self):
        ultimo = ultimo_backup()
        if ultimo is None:
            self.ultimo_backup_label.setText("Nenhum backup encontrado")
        else:
            data, tipo = ultimo
            self.ultimo_backup_label.setText(
                f"{data.strftime('%d/%m/%Y %H:%M')} · {tipo}"
            )

        quantidade = len(listar_backups_automaticos(pasta_backups_automaticos()))
        guardadas = "1 guardada" if quantidade == 1 else f"{quantidade} guardadas"
        self.copias_automaticas_label.setText(
            f"{guardadas} · uma por dia, mantidas por {BACKUP_RETENTION.days} dias"
        )

        manual = BackupConfig.get_last_backup_date()
        self.ultimo_manual_label.setText(
            manual.strftime("%d/%m/%Y %H:%M") if manual else "Nenhum"
        )

    def _criar_backup(self):
        """Abre diálogo para criar backup manual"""
        try:
            dialog = BackupDialog(self)
            dialog.setWindowTitle("Fazer backup agora")
            dialog.backup_realizado.connect(self._backup_concluido)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Erro ao abrir diálogo de backup: {e!s}"
            )

    def _restaurar_backup(self):
        """Abre diálogo para restaurar backup"""
        try:
            dialog = RestoreBackupDialog(self)
            dialog.setWindowTitle("Restaurar backup")
            dialog.restore_completed.connect(self._restauracao_concluida)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Erro ao abrir diálogo de restauração: {e!s}"
            )

    def _abrir_pasta_backups(self):
        pasta = pasta_backups_automaticos()
        try:
            pasta.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(
                self, "Pasta indisponível", f"Não foi possível abrir {pasta}: {e!s}"
            )
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta)))

    def _backup_concluido(self, backup_path):
        """Chamado quando backup é criado com sucesso"""
        if backup_path:  # Pode ser string vazia
            self.atualizar_informacoes_backup()

    def _restauracao_concluida(self):
        """Fecha o sistema para aplicar a restauração na próxima inicialização."""
        self._reiniciar_sistema()

    def _reiniciar_sistema(self):
        """Encerra com o código de reinício (100); o launcher abre de novo."""
        QApplication.exit(100)
