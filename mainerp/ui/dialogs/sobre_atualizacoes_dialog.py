import logging
import os
import platform
import re
import sqlite3
import tempfile
from datetime import date
from pathlib import Path

from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR, QSize, Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QApplication,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from mainerp.core.config import obter_config
from mainerp.core.paths import CODE_DIR, DATA_DIR
from mainerp.data.database import obter_database
from mainerp.ui.dialog_base import DialogBase
from mainerp.ui.dialogs.backup_dialog import ultimo_backup
from mainerp.ui.icones import icone
from mainerp.ui.splash_pluma import pixmap_simbolo, pixmap_simbolo_navegacao
from mainerp.ui.styles import cores_ativas

logger = logging.getLogger(__name__)

TAMANHO_SIMBOLO = 64

# Aceita o padrão Keep a Changelog e o formato antigo:
# ## [0.10.9] - 2026-11-09
# ## 0.10.9 - 2026-11-09
# ## [Unreleased]
_RELEASE_HEADER = re.compile(
    r"^##\s+(?:\[([^\]]+)\]|(\S+?))"
    r"(?:\s+-\s+(\d{4}-\d{2}-\d{2}))?\s*$",
    re.MULTILINE,
)


def parse_changelog(text: str) -> list[tuple[str, str | None, str]]:
    """Separa o CHANGELOG em versões, datas e respectivos conteúdos."""
    releases: list[tuple[str, str | None, str]] = []
    current: tuple[str, str | None] | None = None
    body: list[str] = []

    for line in text.splitlines():
        match = _RELEASE_HEADER.match(line)

        if match:
            if current is not None:
                releases.append((current[0], current[1], "\n".join(body).strip()))

            nome = match.group(1) or match.group(2)
            if nome is None:
                continue

            current = (nome, match.group(3))
            body = []
        elif current is not None:
            body.append(line)

    if current is not None:
        releases.append((current[0], current[1], "\n".join(body).strip()))

    return releases


def format_release_date(value: str | None) -> str:
    """Converte uma data ISO para o formato brasileiro."""
    if value is None:
        return "Não informada"

    try:
        return date.fromisoformat(value).strftime("%d/%m/%Y")
    except ValueError:
        logger.warning("Data inválida no CHANGELOG.md: %s", value)
        return value


def _chave_versao(versao: str) -> tuple[int, int, int] | None:
    """Converte uma versão numérica em uma chave comparável."""
    if not re.fullmatch(r"\d+(?:\.\d+){0,2}", versao):
        return None

    partes = [int(parte) for parte in versao.split(".")]
    partes.extend([0] * (3 - len(partes)))

    return partes[0], partes[1], partes[2]


def _formatar_cabecalho_release(
    nome: str,
    data: str | None,
) -> str:
    """Formata o título de uma versão para exibição."""
    cabecalho = f"## [{nome}]"

    if data:
        cabecalho += f" - {format_release_date(data)}"

    return cabecalho


def preparar_novidades(
    versao: str,
    codigo: Path,
    dados: Path,
    arquivo_ok: str | None,
) -> tuple[Path, str] | None:
    """Localiza notas de uma atualização ainda não apresentada pelo launcher."""
    atual = _chave_versao(versao)

    if atual is None:
        raise ValueError(f"Versão inválida: {versao!r}")

    if not arquivo_ok or Path(arquivo_ok).resolve() != (codigo / ".ok").resolve():
        return None

    marcador = dados / "novidades" / f"{versao}.lido"

    if marcador.exists():
        return None

    anteriores: list[tuple[int, int, int]] = []

    for pasta in codigo.parent.iterdir():
        chave = _chave_versao(pasta.name)

        if chave is not None and chave > atual and (pasta / "main.py").is_file():
            return None

        if (
            chave is not None
            and chave < atual
            and (pasta / "main.py").is_file()
            and (pasta / ".ok").is_file()
            and not (pasta / ".ruim").exists()
        ):
            anteriores.append(chave)

    if not anteriores:
        return None

    anterior = max(anteriores)
    texto = (codigo / "CHANGELOG.md").read_text(encoding="utf-8")
    releases = parse_changelog(texto)

    notas: list[str] = []
    encontrou_atual = False

    for nome, data, corpo in releases:
        chave = _chave_versao(nome)

        if chave is None or not (anterior < chave <= atual) or not corpo:
            continue

        encontrou_atual = encontrou_atual or chave == atual
        cabecalho = _formatar_cabecalho_release(nome, data)
        notas.append(f"{cabecalho}\n\n{corpo}")

    if not encontrou_atual:
        raise ValueError(f"Não há novidades para a versão {versao} no histórico.")

    return marcador, "\n\n".join(notas)


def registrar_novidades_lidas(marcador: Path) -> None:
    """Registra a leitura após fechar o diálogo, sem gravar arquivos incompletos."""
    marcador.parent.mkdir(parents=True, exist_ok=True)
    temporario: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=marcador.parent,
            delete=False,
        ) as arquivo:
            temporario = Path(arquivo.name)
            arquivo.write("lido\n")

        os.replace(temporario, marcador)
    finally:
        if temporario is not None and temporario.exists():
            temporario.unlink()


# Categoria do CHANGELOG -> etiqueta no singular e no plural.
CATEGORIAS_RESUMO = (
    ("Adicionado", "novidade", "novidades"),
    ("Alterado", "melhoria", "melhorias"),
    ("Corrigido", "correção", "correções"),
)
TAMANHO_SIMBOLO_NOVIDADES = 52


def resumir_novidades(notas: str) -> list[str]:
    """Etiquetas como '1 novidade', '10 melhorias', somando todas as versões."""
    contagem = {categoria: 0 for categoria, _um, _varios in CATEGORIAS_RESUMO}
    categoria: str | None = None
    for linha in notas.splitlines():
        if linha.startswith("### "):
            categoria = linha[4:].strip()
        elif linha.startswith("## "):
            categoria = None
        elif categoria in contagem and linha.startswith("- "):
            contagem[categoria] += 1
    return [
        f"{contagem[categoria]} {um if contagem[categoria] == 1 else varios}"
        for categoria, um, varios in CATEGORIAS_RESUMO
        if contagem[categoria]
    ]


class NovidadesDialog(DialogBase):
    """Exibe as alterações incluídas em uma atualização."""

    def __init__(
        self,
        versao: str,
        notas: str,
        parent=None,
    ) -> None:
        super().__init__(parent)

        self.setWindowTitle("Novidades da atualização")
        self.setFixedSize(650, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self._criar_cabecalho(versao, resumir_novidades(notas)))

        corpo = QVBoxLayout()
        corpo.setContentsMargins(16, 0, 16, 16)
        layout.addLayout(corpo, 1)

        self.novidades = QTextBrowser()
        self.novidades.setOpenExternalLinks(False)
        self.novidades.setMarkdown(notas)
        corpo.addWidget(self.novidades, 1)

        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)

        botao_fechar = botoes.button(QDialogButtonBox.StandardButton.Close)
        if botao_fechar is not None:
            botao_fechar.setText("Fechar")

        botoes.rejected.connect(self.reject)
        botoes.accepted.connect(self.accept)
        corpo.addWidget(botoes)

    def _criar_cabecalho(self, versao: str, etiquetas: list[str]) -> QFrame:
        """Faixa da marca: símbolo, mensagem positiva, versão e resumo."""
        faixa = QFrame()
        faixa.setProperty("class", "novidades-faixa")
        linha = QHBoxLayout(faixa)
        linha.setContentsMargins(24, 18, 24, 18)
        linha.setSpacing(16)

        simbolo = QLabel()
        simbolo.setProperty("class", "novidades-simbolo")
        simbolo.setPixmap(
            pixmap_simbolo_navegacao(
                cores_ativas(), TAMANHO_SIMBOLO_NOVIDADES, self.devicePixelRatioF()
            )
        )
        linha.addWidget(simbolo, 0, Qt.AlignmentFlag.AlignTop)

        textos = QVBoxLayout()
        textos.setSpacing(6)
        self.titulo = QLabel("Tudo pronto! O Pluma está atualizado.")
        self.titulo.setProperty("class", "novidades-titulo")
        textos.addWidget(self.titulo)
        subtitulo = QLabel("Veja o que melhorou para o seu dia a dia.")
        subtitulo.setProperty("class", "novidades-texto")
        textos.addWidget(subtitulo)

        selos = QHBoxLayout()
        selos.setSpacing(8)
        self.selo_versao = QLabel(f"Versão {versao}")
        self.selo_versao.setProperty("class", "novidades-versao")
        selos.addWidget(self.selo_versao)
        self.etiquetas: list[QLabel] = []
        for texto in etiquetas:
            etiqueta = QLabel(texto)
            etiqueta.setProperty("class", "novidades-etiqueta")
            selos.addWidget(etiqueta)
            self.etiquetas.append(etiqueta)
        selos.addStretch()
        textos.addLayout(selos)
        linha.addLayout(textos, 1)
        return faixa


def mostrar_novidades_apos_atualizacao(
    parent,
    versao: str,
) -> None:
    """Apresenta as novidades quando uma nova versão é confirmada pelo launcher."""
    try:
        novidades = preparar_novidades(
            versao,
            Path(CODE_DIR),
            Path(DATA_DIR),
            os.environ.get("MAINERP_OK_FILE"),
        )
    except (OSError, UnicodeError, ValueError) as erro:
        logger.exception("Não foi possível carregar as novidades da atualização")
        QMessageBox.warning(
            parent,
            "Novidades da atualização",
            "Não foi possível carregar as novidades. Consulte Sobre "
            "para ver as informações do sistema.\n\n"
            f"Detalhes: {erro}",
        )
        return

    if novidades is None:
        return

    marcador, notas = novidades
    NovidadesDialog(versao, notas, parent).exec()

    try:
        registrar_novidades_lidas(marcador)
    except OSError as erro:
        logger.exception("Não foi possível registrar a leitura das novidades")
        QMessageBox.warning(
            parent,
            "Novidades da atualização",
            "Não foi possível registrar que as novidades foram lidas. "
            "Elas poderão aparecer novamente na próxima abertura.\n\n"
            f"Detalhes: {erro}",
        )


# Funcionalidades apresentadas na Visão geral: (ícone, título, descrição).
FUNCIONALIDADES = (
    (
        "shopping-cart",
        "Vendas e condicionais",
        "Venda em dinheiro, Pix, cartão ou crediário; peças em condicional.",
    ),
    (
        "clipboard-list",
        "Pedidos e estoque",
        "Compras de fornecedores; o recebimento atualiza o estoque.",
    ),
    ("wallet", "Recebimentos", "Parcelas do crediário, vencimentos e baixas."),
    ("rotate-ccw", "Devoluções", "Devolução total ou parcial, com comprovante."),
    (
        "users",
        "Clientes e fornecedores",
        "Cadastros com busca por nome, código e documento.",
    ),
    (
        "hard-drive-download",
        "Backups",
        "Cópias automáticas e restauração do banco de dados.",
    ),
)

APRESENTACAO = (
    "O Pluma reúne a rotina da loja em um só lugar: vendas, condicionais, "
    "compras, estoque, crediário e cadastros. Funciona no próprio computador, "
    "sem internet e sem mensalidade de servidor; os dados ficam com você, com "
    "backups automáticos."
)

EMAIL_SUPORTE = "otaviox@proton.me"
VERSOES_NO_HISTORICO = 5


def notas_da_versao(
    releases: list[tuple[str, str | None, str]], versao: str
) -> str | None:
    """Notas da versão informada, com título, ou ``None`` se não houver."""
    for nome, _data, corpo in releases:
        if nome == versao and corpo:
            return f"### O que mudou na versão {versao}\n\n{corpo}"
    return None


def historico_recente(
    releases: list[tuple[str, str | None, str]],
    quantidade: int = VERSOES_NO_HISTORICO,
) -> str:
    """As últimas versões publicadas, da mais nova para a mais antiga.

    Ignora a seção [Unreleased] e versões sem notas.
    """
    publicadas = [
        (nome, data, corpo)
        for nome, data, corpo in releases
        if _chave_versao(nome) is not None and corpo
    ]
    publicadas.sort(key=lambda release: _chave_versao(release[0]) or (0, 0, 0))
    recentes = list(reversed(publicadas))[:quantidade]
    return "\n\n".join(
        f"### Versão {nome} · {format_release_date(data)}\n\n{corpo}"
        for nome, data, corpo in recentes
    )


def _ultimo_backup() -> str:
    """Backup mais recente entre o manual e o automático."""
    ultimo = ultimo_backup()
    if ultimo is None:
        return "Nenhum registro"
    data, tipo = ultimo
    return f"{data.strftime('%d/%m/%Y %H:%M')} · {tipo}"


def _esquema_banco() -> str:
    try:
        return f"Esquema {obter_database().versao_esquema()}"
    except sqlite3.Error:
        logger.exception("Não foi possível consultar a versão do banco")
        return "Não disponível"


def coletar_informacoes(versao: str, data_versao: str) -> list[tuple[str, str]]:
    """Informações do sistema para a aba técnica e para o suporte.

    Não inclui a pasta de dados: o caminho contém o nome do usuário do Windows
    e não vai no texto copiado para o suporte.
    """
    return [
        ("Versão", f"{versao} ({data_versao})"),
        ("Banco de dados", _esquema_banco()),
        ("Último backup", _ultimo_backup()),
        (
            "Sistema operacional",
            f"{platform.system()} {platform.release()} ({platform.version()})",
        ),
        (
            "Componentes",
            f"Python {platform.python_version()} · Qt {QT_VERSION_STR} "
            f"· PyQt {PYQT_VERSION_STR}",
        ),
    ]


def texto_para_suporte(informacoes: list[tuple[str, str]]) -> str:
    linhas = ["Pluma - informações para o suporte"]
    linhas.extend(f"{rotulo}: {valor}" for rotulo, valor in informacoes)
    return "\n".join(linhas)


class SobreAtualizacoesDialog(DialogBase):
    """Tela Sobre: apresentação, novidades da versão e informações técnicas."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.setWindowTitle("Sobre o Pluma")
        self.setFixedSize(700, 580)

        self.versao = obter_config().APP_VERSION
        self._releases = self._ler_changelog()
        data = next(
            (data for nome, data, _ in self._releases if nome == self.versao), None
        )
        self.data_versao = format_release_date(data)
        self.informacoes = coletar_informacoes(self.versao, self.data_versao)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._criar_cabecalho())

        self.abas = QTabWidget()
        self.abas.addTab(self._criar_visao_geral(), "Visão geral")
        self.abas.addTab(self._criar_novidades(), "Novidades")
        self.abas.addTab(self._criar_informacoes_tecnicas(), "Informações técnicas")
        conteudo = QVBoxLayout()
        conteudo.setContentsMargins(16, 12, 16, 8)
        conteudo.addWidget(self.abas)
        layout.addLayout(conteudo, 1)

        rodape = QHBoxLayout()
        rodape.setContentsMargins(24, 4, 16, 14)
        direitos = QLabel(f"© {date.today().year} Pluma · Todos os direitos reservados")
        direitos.setProperty("class", "sobre-secundario")
        rodape.addWidget(direitos)
        rodape.addStretch()
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.reject)
        rodape.addWidget(botoes)
        layout.addLayout(rodape)

    def _ler_changelog(self) -> list[tuple[str, str | None, str]]:
        caminho = Path(CODE_DIR) / "CHANGELOG.md"
        try:
            return parse_changelog(caminho.read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            logger.exception("Não foi possível ler o histórico em %s", caminho)
            return []

    def _criar_cabecalho(self) -> QFrame:
        cabecalho = QFrame()
        cabecalho.setProperty("class", "sobre-cabecalho")
        linha = QHBoxLayout(cabecalho)
        linha.setContentsMargins(24, 20, 24, 18)
        linha.setSpacing(16)

        simbolo = QLabel()
        simbolo.setPixmap(
            pixmap_simbolo(cores_ativas(), TAMANHO_SIMBOLO, self.devicePixelRatioF())
        )
        linha.addWidget(simbolo, 0, Qt.AlignmentFlag.AlignTop)

        textos = QVBoxLayout()
        textos.setSpacing(2)
        nome = QLabel("Pluma")
        nome.setProperty("class", "sobre-nome")
        textos.addWidget(nome)
        lema = QLabel("Gestão simples para lojas e pequenos comércios")
        lema.setProperty("class", "sobre-lema")
        textos.addWidget(lema)
        textos.addSpacing(6)

        versao = QHBoxLayout()
        versao.setSpacing(8)
        self.selo_versao = QLabel(f"Versão {self.versao}")
        self.selo_versao.setProperty("class", "sobre-selo")
        versao.addWidget(self.selo_versao)
        lancamento = QLabel(f"lançada em {self.data_versao}")
        lancamento.setProperty("class", "sobre-secundario")
        versao.addWidget(lancamento)
        versao.addStretch()
        textos.addLayout(versao)

        linha.addLayout(textos, 1)
        return cabecalho

    def _criar_visao_geral(self) -> QWidget:
        aba = QWidget()
        layout = QVBoxLayout(aba)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(10)

        apresentacao = QLabel(APRESENTACAO)
        apresentacao.setWordWrap(True)
        apresentacao.setProperty("class", "sobre-texto")
        layout.addWidget(apresentacao)

        cores = cores_ativas()
        grade = QGridLayout()
        grade.setHorizontalSpacing(18)
        grade.setVerticalSpacing(10)
        for indice, (nome_icone, titulo, descricao) in enumerate(FUNCIONALIDADES):
            celula = QHBoxLayout()
            celula.setSpacing(10)
            figura = QLabel()
            figura.setPixmap(icone(nome_icone, cores.accent).pixmap(QSize(20, 20)))
            celula.addWidget(figura, 0, Qt.AlignmentFlag.AlignTop)
            texto = QVBoxLayout()
            texto.setSpacing(0)
            texto.addWidget(QLabel(f"<b>{titulo}</b>"))
            detalhe = QLabel(descricao)
            detalhe.setWordWrap(True)
            detalhe.setProperty("class", "sobre-secundario")
            texto.addWidget(detalhe)
            celula.addLayout(texto, 1)
            grade.addLayout(celula, indice // 2, indice % 2)
        layout.addLayout(grade)

        layout.addSpacing(8)
        suporte = QLabel("Suporte")
        suporte.setProperty("class", "sobre-secao")
        layout.addWidget(suporte)
        contato = QHBoxLayout()
        email = QLabel(
            "Dúvidas, problemas ou sugestões: "
            f'<a style="color: {cores.accent_text};" '
            f'href="mailto:{EMAIL_SUPORTE}">{EMAIL_SUPORTE}</a>'
        )
        email.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        email.setOpenExternalLinks(True)
        contato.addWidget(email, 1)
        layout.addLayout(contato)
        layout.addLayout(self._criar_copia_suporte("Copiar dados para o suporte"))
        layout.addStretch()
        return aba

    def _criar_novidades(self) -> QWidget:
        aba = QWidget()
        layout = QVBoxLayout(aba)
        layout.setContentsMargins(12, 12, 12, 8)

        self.novidades = QTextBrowser()
        self.novidades.setOpenExternalLinks(False)
        layout.addWidget(self.novidades, 1)

        botoes = QHBoxLayout()
        botoes.addStretch()
        self.btn_historico = QPushButton()
        self.btn_historico.clicked.connect(self._alternar_historico)
        botoes.addWidget(self.btn_historico)
        layout.addLayout(botoes)

        self._mostrando_historico = False
        self._exibir_novidades()
        return aba

    def _exibir_novidades(self) -> None:
        if self._mostrando_historico:
            texto = historico_recente(self._releases)
            self.btn_historico.setText("Ver só esta versão")
        else:
            texto = notas_da_versao(self._releases, self.versao)
            self.btn_historico.setText("Ver histórico de versões")
        self.novidades.setMarkdown(
            texto or "Não há notas registradas para esta versão."
        )

    def _alternar_historico(self) -> None:
        self._mostrando_historico = not self._mostrando_historico
        self._exibir_novidades()

    def _criar_informacoes_tecnicas(self) -> QWidget:
        aba = QWidget()
        layout = QVBoxLayout(aba)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(10)

        grade = QGridLayout()
        grade.setHorizontalSpacing(16)
        grade.setVerticalSpacing(8)
        linhas = [*self.informacoes, ("Pasta de dados", str(DATA_DIR))]
        for indice, (rotulo, valor) in enumerate(linhas):
            nome = QLabel(rotulo)
            nome.setProperty("class", "sobre-secundario")
            grade.addWidget(nome, indice, 0, Qt.AlignmentFlag.AlignTop)
            conteudo = QLabel(valor)
            conteudo.setWordWrap(True)
            conteudo.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            grade.addWidget(conteudo, indice, 1)
        grade.setColumnStretch(1, 1)
        layout.addLayout(grade)

        btn_pasta = QPushButton("Abrir pasta de dados")
        btn_pasta.setIcon(icone("folder-open", cores_ativas().text_primary))
        btn_pasta.clicked.connect(self._abrir_pasta_dados)
        acoes = self._criar_copia_suporte("Copiar informações", principal=True)
        acoes.insertWidget(0, btn_pasta)
        layout.addLayout(acoes)

        dica = QLabel(
            "Ao pedir suporte, use “Copiar informações” e cole no e-mail. A pasta "
            "de dados não é copiada, porque o caminho contém o nome do usuário."
        )
        dica.setWordWrap(True)
        dica.setProperty("class", "sobre-secundario")
        layout.addWidget(dica)
        layout.addStretch()
        return aba

    def _criar_copia_suporte(self, texto: str, principal: bool = False) -> QHBoxLayout:
        """Botão que copia as informações, com a confirmação ao lado."""
        linha = QHBoxLayout()
        botao = QPushButton(texto)
        if principal:
            botao.setProperty("class", "primary")
        confirmacao = QLabel("")
        confirmacao.setProperty("class", "sobre-secundario")
        botao.clicked.connect(lambda: self._copiar_informacoes(confirmacao))
        linha.addWidget(botao)
        linha.addWidget(confirmacao)
        linha.addStretch()
        return linha

    def _copiar_informacoes(self, confirmacao: QLabel) -> None:
        area = QApplication.clipboard()
        if area is None:
            QMessageBox.warning(
                self, "Sobre o Pluma", "Área de transferência indisponível."
            )
            return
        area.setText(texto_para_suporte(self.informacoes))
        confirmacao.setText("Copiado. Cole no e-mail de suporte.")

    def _abrir_pasta_dados(self) -> None:
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA_DIR))):
            QMessageBox.warning(
                self,
                "Sobre o Pluma",
                f"Não foi possível abrir a pasta de dados:\n{DATA_DIR}",
            )
