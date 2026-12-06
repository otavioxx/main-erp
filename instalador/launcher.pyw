# launcher.pyw - ponto de entrada fixo do PLUMA.
#
# O atalho aponta SEMPRE para este arquivo (via runtime\Scripts\pythonw.exe).
# Ele usa apenas a biblioteca padrão e raramente precisa mudar. A cada abertura:
#
#   1. aplica atualizações novas (zips em "atualizacoes\" e/ou servidor);
#   2. escolhe a release atual (releases\<versão>\) e abre o sistema;
#   3. se uma release nova falhar ANTES de abrir a janela principal, volta para a anterior
#      (o sistema avisa que abriu criando o arquivo indicado em MAINERP_OK_FILE);
#   4. reabre o sistema quando ele pede reinício (ex.: após restaurar backup).
#
# Os dados (banco, config, backups, relatórios) NÃO ficam aqui: ficam em
# %LOCALAPPDATA%\MainERP\dados e nenhuma atualização mexe neles.
#
# Parâmetro opcional: --somente-atualizar (aplica atualizações e não abre o sistema).
#
# Durante atualizações, uma janela mínima (fundo em gradiente, símbolo e nome Pluma,
# barra fina, "Atualizando" e o percentual) mostra o andamento real: bytes baixados,
# arquivos extraídos e pacotes processados pelo pip. Ela usa só tkinter e nunca
# bloqueia a atualização.

import ast
import base64
import contextlib
import hashlib
import json
import os
import queue
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RELEASES = ROOT / "releases"
ATUALIZACOES = ROOT / "atualizacoes"
LOGS = ROOT / "logs"
RUNTIME = ROOT / "runtime"
CURRENT = ROOT / "current.txt"
CONFIG = ROOT / "launcher.json"  # {"update_url": ""}
HASH_REQUISITOS = ROOT / ".requirements.sha256"
UPDATE_MANIFEST_URL = (
    "https://github.com/otavioxx/main-erp/releases/latest/download/version.json"
)
CHAVE_PUBLICA_ED25519_B64 = "H9gLoB9JOf7ca1NHIfbGeuCOh71sG/h5CjhoivGz8KA="

EXIT_REINICIAR = 100  # o sistema pediu reinício
EXIT_BANCO_INCOMPATIVEL = 5
CODIGOS_NORMAIS = {0, 3, 4}  # 4 = restauração falhou; não abrir versão anterior
MANTER_RELEASES = 3
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TEMPO_MAXIMO_PIP = 1800  # segundos

# Janela de atualização. O launcher usa só a biblioteca padrão e não importa o
# aplicativo, então as cores ficam aqui, copiadas de ABERTURA em
# mainerp/ui/theme_tokens.py (as mesmas da splash, iguais nos dois temas).
# tests/test_launcher_progresso.py confere que continuam iguais.
JANELA_LARGURA = 320
JANELA_ALTURA = 180
COR_ABERTURA_FUNDO_INICIO = "#0A121B"
COR_ABERTURA_FUNDO_MEIO = "#122A44"
COR_ABERTURA_FUNDO_FIM = "#1F4E79"
COR_ABERTURA_MARCA = "#FFFFFF"
COR_ABERTURA_TRILHO = "#22364C"
COR_ABERTURA_BARRA_INICIO = "#1565A8"
COR_ABERTURA_BARRA_FIM = "#87BDF5"
COR_ABERTURA_TEXTO = "#9DB2C8"
COR_ABERTURA_PERCENTUAL = "#DCE6F0"
PARADA_MEIO_FUNDO = 0.55
SIMBOLO_LARGURA = 34  # largura do PNG embutido (SIMBOLO_PNG_B64)
SIMBOLO_ALTURA = 36
SIMBOLO_TOPO = 50
MARCA_PX = 24
BARRA_LARGURA = 200
BARRA_ALTURA = 2
BARRA_TOPO = 116
FONTE = "Segoe UI"
FONTE_DESTAQUE = "Segoe UI Semibold"

# Progresso (0 a 100) por etapa concluída da atualização. Download, extração e a
# coleta de pacotes do pip avançam conforme o trabalho realmente feito; os valores
# são as faixas de cada etapa, não uma estimativa de tempo.
PROGRESSO_DOWNLOAD_FIM = 30
PROGRESSO_VERIFICADO = 32
PROGRESSO_EXTRACAO_FIM = 42
PROGRESSO_AMBIENTE_FIM = 48
PROGRESSO_COLETA_FIM = 78
PROGRESSO_DEPENDENCIAS_FIM = 96
PROGRESSO_CONCLUIDO = 100

MENSAGEM_FALHA_DEPENDENCIAS = (
    "Não foi possível instalar as dependências da nova versão "
    "(verifique a conexão com a internet). Detalhes em logs\\launcher.log."
)

# Símbolo da Pluma (PNG com transparência, 34 x 36 px) para a janela de atualização,
# gerado do SVG de mainerp/ui/splash_pluma.py com as cores de ABERTURA.
SIMBOLO_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAACIAAAAkCAYAAADsHujfAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAE"
    "0ElEQVRYhcXWbUyVZRwG8Os8ogJiCVakUxeJqIcCLZX5EuZylmumy9I5X3jR5VvlBJpmtmW11dYX"
    "dblylgE5LesDcyQ0mvMFtblKN62cTIVzVEyR+YJwhHNfVx845zly5OUcFHk+3ed8eP6/+3/973uP"
    "A93wzNl6LkbSOEoTSUyQ1MvxMArP/6bSojRBwmxKkymlkrIkgQIkfdxlkEXbqywKEym9KWk2pYGk"
    "IAGUQAmifGuOfeCQjO9cAyi9S2mRhIH0FZOvOInAWgSpkxRTIx4UIDPfNYzCe0bKkNQrePfNv+0o"
    "QNIP+bo0J1n3DckqcKdS+pDU6xQcLXffehTGNEGwILGW1PcA0GlIdqE7isRHpHIp9bABRLtRXHf/"
    "i8oDBUie+ykoflaWl3Kr05CsAvcUUtsoDA0AOo6i9vxxVB4oROKMXBjyosQt/neGBckuvBAlaTOl"
    "Jc1tDt59m6cCNWeOwX30JyTNXIuIPv1AmmX71oxuCBuSXeh+gtQeSWl2oRCiIIUrf+9H9YlSDJ+1"
    "FlZkX5DcsW/N6OK73x8SJKvAPYLUXgoJoURBEpJg6IWr/AfU/XcWSTPfh9UrEqQ5SmlpcI0O75Gs"
    "Anc6pSJRseFE0eSpR0XJl+jZpx8Gpy+E4AClf0i+cHDdmNqwIJn57lGSDlOKDieKhuvVOFO8EY8n"
    "v4jHkl/y/U83pQkH14250FqtNqPJzHfFU9pDKTqwU18HWtyWgSgo4urpI7jw+24kTFmC/gmpqKu/"
    "DUqXKL58aN3YVhFtdiQj3xUpah+F8SFH0ehB5f58NN6sxchX30bvmDg0NN5Bg8ezV1LmoQ/GXm2v"
    "+612hNRXlMaHGsWt6jM4+9s2xDsnwzl9BQQLhoTX691EMqd8/Ti2h2i1Iwu2V00VVRZKFE2N9XCV"
    "/4i6yxUY+cpyxMQnwLD58vIac6xktTOtI0CrHVnwbWUEqY1tRWEfUWNw7dyfcJfvwsBRU+Gcthhy"
    "WDbCNENzQ0XcA6G0lERye1HcuHgarkM7ERkTi+fmrkfvR+N9gACC5M+lOcnlnYLM23a+v6E+aSuK"
    "2zUuVJXvArweOKctQd8BiSDVjFALxBVDszwcRAsIpcWkYoOj8Ny8CveR3Wi45kbSlIWIeyoVBNpC"
    "yNAsLstLqQkX4gCAOVvPOSSdouT0R3G79hIunyjBDddJJKbPRfzISZAcNtCQLdckDM2qsryUzeEi"
    "7I6Qep6SUyRqq06i+q9f0FR/HQlpr+HZ6W8BDsuO625E82wYf0e+6CzChng8ddk1p4+g+ngpYuLi"
    "NTz9DUfc4GQY+ObF/2VF/yfePYgNhtzQWQQAOIYMmRTrfaRH1aCUyX2eTpthRfV7Mij/IAQFIxtB"
    "Q64oy0vZej8IAHAs23lpkNfrdcvf/g4R/nlgFcn5ZXkph+8XAQCWoRIFywaYoFnwD2IQYgfJ1AeF"
    "AIAIUkMDu753IAMdIkj+YcjVv+Y8E9ZlFcpjUUrsEEGeouECY5jWFQgAiDBUYmAWGATSQZKfG7G0"
    "ZLVTXQGwIaQGUAyOpsJQuRSLi1eN6FJAACJGByE2GWrNnneS7jwMgA0xVLTv2HqMNK9o5bCihwmw"
    "IaSiSNUZaUbRymH7uwMBABapnkaa1Z0IAMCsLRUZ3QrwPf8DCHjY4X+/vnMAAAAASUVORK5CYII="
)


# ----------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------

def log(msg):
    linha = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        arq = LOGS / "launcher.log"
        if arq.exists() and arq.stat().st_size > 512 * 1024:
            arq.replace(LOGS / "launcher.log.1")
        with open(arq, "a", encoding="utf-8") as f:
            f.write(linha + "\n")
    except OSError:
        pass
    if sys.stdout:
        # O próprio log não tem onde registrar a falha de escrita no console.
        with contextlib.suppress(Exception):
            print(linha)


def mensagem(titulo, texto, erro=True):
    """Caixa de mensagem do Windows (pythonw não tem console)."""
    log(f"[{titulo}] {texto}")
    # A mensagem já foi registrada no log; sem a caixa, não há mais o que fazer.
    with contextlib.suppress(Exception):
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, texto, titulo, 0x10 if erro else 0x40)


def _rgb(cor):
    return tuple(int(cor[i:i + 2], 16) for i in (1, 3, 5))


def cor_no_gradiente(paradas, t):
    """Cor "#rrggbb" na posição t (0 a 1) de paradas [(posição, "#rrggbb"), ...]."""
    t = min(1.0, max(0.0, t))
    for (p0, c0), (p1, c1) in zip(paradas, paradas[1:], strict=False):
        if t <= p1:
            f = (t - p0) / (p1 - p0) if p1 > p0 else 0.0
            a, b = _rgb(c0), _rgb(c1)
            return "#%02x%02x%02x" % tuple(round(x + (y - x) * f) for x, y in zip(a, b, strict=True))
    return paradas[-1][1]


def linhas_fundo(largura, altura):
    """Linhas do fundo em gradiente, do canto inferior esquerdo ao superior direito.

    Mesma geometria do QLinearGradient da splash. O resultado vai para
    PhotoImage.put, que recebe uma linha "{#rrggbb ...}" por linha da imagem.
    """
    paradas = [
        (0.0, COR_ABERTURA_FUNDO_INICIO),
        (PARADA_MEIO_FUNDO, COR_ABERTURA_FUNDO_MEIO),
        (1.0, COR_ABERTURA_FUNDO_FIM),
    ]
    norma = largura * largura + altura * altura
    linhas = []
    for y in range(altura):
        base = (altura - y - 0.5) * altura
        cores = [cor_no_gradiente(paradas, ((x + 0.5) * largura + base) / norma)
                 for x in range(largura)]
        linhas.append("{" + " ".join(cores) + "}")
    return linhas


def linhas_barra(largura, altura):
    """Preenchimento da barra: gradiente horizontal do azul escuro ao claro."""
    paradas = [(0.0, COR_ABERTURA_BARRA_INICIO), (1.0, COR_ABERTURA_BARRA_FIM)]
    linha = "{" + " ".join(
        cor_no_gradiente(paradas, (x + 0.5) / largura) for x in range(largura)
    ) + "}"
    return [linha] * altura


class Aviso:
    """Janela de atualização: gradiente, símbolo, nome, barra fina e percentual.

    Só aparece quando há algo demorado a fazer. Qualquer falha ao desenhá-la
    desativa a janela, sem interromper a atualização.
    """

    def __init__(self):
        self.root = None
        self.canvas = None
        self.falhou = False
        self.percentual = 0.0
        self._imagens = []
        self._trilho = None
        self._texto_percentual = None
        self._barra_x = 0

    def _criar(self):
        import tkinter as tk
        import tkinter.font as tkfont

        root = tk.Tk()
        root.title("PLUMA")
        root.overrideredirect(True)  # sem barra de título
        root.attributes("-topmost", True)
        root.configure(bg=COR_ABERTURA_FUNDO_INICIO)
        x = (root.winfo_screenwidth() - JANELA_LARGURA) // 2
        y = (root.winfo_screenheight() - JANELA_ALTURA) // 2
        root.geometry(f"{JANELA_LARGURA}x{JANELA_ALTURA}+{x}+{y}")

        canvas = tk.Canvas(
            root, width=JANELA_LARGURA, height=JANELA_ALTURA,
            bg=COR_ABERTURA_FUNDO_INICIO, highlightthickness=0, bd=0,
        )
        canvas.place(x=0, y=0)

        fundo = tk.PhotoImage(width=JANELA_LARGURA, height=JANELA_ALTURA)
        fundo.put(" ".join(linhas_fundo(JANELA_LARGURA, JANELA_ALTURA)))
        canvas.create_image(0, 0, anchor="nw", image=fundo)

        # Símbolo e nome lado a lado, centralizados juntos.
        simbolo = tk.PhotoImage(data=SIMBOLO_PNG_B64)
        fonte_marca = tkfont.Font(family=FONTE_DESTAQUE, size=-MARCA_PX)
        largura_nome = fonte_marca.measure("Pluma")
        intervalo = SIMBOLO_LARGURA // 4
        inicio = (JANELA_LARGURA - (SIMBOLO_LARGURA + intervalo + largura_nome)) // 2
        canvas.create_image(inicio, SIMBOLO_TOPO, anchor="nw", image=simbolo)
        canvas.create_text(
            inicio + SIMBOLO_LARGURA + intervalo, SIMBOLO_TOPO + SIMBOLO_ALTURA / 2,
            anchor="w", text="Pluma", font=fonte_marca, fill=COR_ABERTURA_MARCA,
        )

        # Barra: o gradiente fica embaixo e o trilho cobre a parte não concluída.
        self._barra_x = (JANELA_LARGURA - BARRA_LARGURA) // 2
        barra = tk.PhotoImage(width=BARRA_LARGURA, height=BARRA_ALTURA)
        barra.put(" ".join(linhas_barra(BARRA_LARGURA, BARRA_ALTURA)))
        canvas.create_image(self._barra_x, BARRA_TOPO, anchor="nw", image=barra)
        self._trilho = canvas.create_rectangle(
            self._barra_x, BARRA_TOPO, self._barra_x + BARRA_LARGURA,
            BARRA_TOPO + BARRA_ALTURA, fill=COR_ABERTURA_TRILHO, outline="",
        )

        y_texto = BARRA_TOPO + 19
        canvas.create_text(
            self._barra_x, y_texto, anchor="w", text="Atualizando",
            font=(FONTE, -10), fill=COR_ABERTURA_TEXTO,
        )
        self._texto_percentual = canvas.create_text(
            self._barra_x + BARRA_LARGURA, y_texto, anchor="e", text="0%",
            font=(FONTE_DESTAQUE, -10), fill=COR_ABERTURA_PERCENTUAL,
        )
        self._imagens = [fundo, simbolo, barra]  # referências evitam a coleta das imagens
        self.canvas = canvas
        self.root = root
        self._desenhar_progresso()

    def _desenhar_progresso(self):
        if (
            self.canvas is None
            or self._trilho is None
            or self._texto_percentual is None
        ):
            return
        preenchido = round(BARRA_LARGURA * self.percentual / 100)
        self.canvas.coords(
            self._trilho, self._barra_x + preenchido, BARRA_TOPO,
            self._barra_x + BARRA_LARGURA, BARRA_TOPO + BARRA_ALTURA,
        )
        self.canvas.itemconfigure(self._texto_percentual, text=f"{round(self.percentual)}%")

    def _desativar(self):
        self.falhou = True
        self.fechar()

    def mostrar(self, texto):
        """Exibe a janela. O texto detalhado vai só para o log; a janela é mínima."""
        log(f"[atualização] {' '.join(str(texto).split())}")
        if self.falhou:
            return
        try:
            if self.root is None:
                self._criar()
            root = self.root
            if root is not None:
                root.update()
        except Exception:
            self._desativar()

    def progresso(self, percentual):
        """Atualiza a barra (0 a 100). Ela nunca retrocede dentro de uma instalação."""
        if self.root is None or self.falhou:
            return
        try:
            self.percentual = max(self.percentual, min(100.0, float(percentual)))
            self._desenhar_progresso()
            self.root.update()
        except Exception:
            self._desativar()

    def reiniciar_progresso(self):
        """Zera a barra, para o próximo pacote quando há mais de um a instalar."""
        self.percentual = 0.0
        self.progresso(0)

    def atualizar_janela(self):
        """Processa eventos da janela enquanto uma etapa longa não traz novidades."""
        if self.root is None or self.falhou:
            return
        try:
            self.root.update()
        except Exception:
            self._desativar()

    def fechar(self):
        # Falhar ao destruir a janela não pode interromper a atualização.
        with contextlib.suppress(Exception):
            if self.root is not None:
                self.root.destroy()
        self.root = None


# Janela ativa durante atualizar(); None fora dela. Fica em variável do módulo para
# que download, extração e pip informem o progresso sem mudar suas assinaturas.
_aviso_progresso = None


def progresso_ativo():
    aviso = _aviso_progresso
    return aviso is not None and getattr(aviso, "root", None) is not None


# A janela é só informativa: as três funções abaixo são chamadas muitas vezes
# durante a atualização, e uma falha nela não pode interromper nem encher o log.


def informar_progresso(percentual):
    """Informa o andamento real (0 a 100) à janela de atualização, se houver."""
    aviso = _aviso_progresso
    if aviso is None:
        return
    with contextlib.suppress(Exception):
        aviso.progresso(percentual)


def reiniciar_progresso():
    aviso = _aviso_progresso
    if aviso is None:
        return
    with contextlib.suppress(Exception):
        aviso.reiniciar_progresso()


def manter_janela_ativa():
    aviso = _aviso_progresso
    if aviso is None:
        return
    with contextlib.suppress(Exception):
        aviso.atualizar_janela()


def chave_versao(versao):
    return tuple(int(n) for n in re.findall(r"\d+", str(versao))) or (0,)


def sha256_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def python_runtime():
    """Python do ambiente do sistema (runtime\\); cai no atual se não existir."""
    candidatos = [RUNTIME / "Scripts" / "pythonw.exe", RUNTIME / "bin" / "python"]
    for c in candidatos:
        if c.exists():
            return str(c)
    return sys.executable


def python_console():
    c = RUNTIME / "Scripts" / "python.exe"
    return str(c) if c.exists() else python_runtime()


def python_da_release(versao):
    pasta = RELEASES / versao
    if not (pasta / ".runtime-isolado").exists():
        return python_runtime()
    runtime = ROOT / "runtimes" / versao
    python = runtime / ("Scripts/pythonw.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        raise RuntimeError(f"Runtime isolado da versão {versao} não encontrado: {python}")
    return str(python)


# ----------------------------------------------------------------------
# Releases
# ----------------------------------------------------------------------

def releases_conhecidas():
    """Todas as versões presentes em releases\\, inclusive as marcadas como ruins."""
    if not RELEASES.is_dir():
        return []
    return sorted(
        (p.name for p in RELEASES.iterdir() if p.is_dir() and not p.name.startswith(".")),
        key=chave_versao,
    )


def release_valida(versao):
    pasta = RELEASES / versao
    return (pasta / "main.py").is_file() and not (pasta / ".ruim").exists()


def releases_validas():
    return [v for v in releases_conhecidas() if release_valida(v)]


def pasta_dados() -> Path:
    if destino := os.environ.get("MAINERP_DATA"):
        return Path(destino).expanduser().absolute()
    if local := os.environ.get("LOCALAPPDATA"):
        return Path(local).absolute() / "MainERP" / "dados"
    return Path.home() / ".mainerp" / "dados"


def esquema_necessario() -> int:
    dados = pasta_dados()
    try:
        config = json.loads((dados / "config.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        config = {}
    banco = config.get("database", {}) if isinstance(config, dict) else {}
    nome = banco.get("name", "erp.db") if isinstance(banco, dict) else "erp.db"
    caminho = (dados / nome).resolve()
    pendente = caminho.with_name(caminho.name + ".restauracao-pendente.db")

    esquema = 0
    for arquivo in (caminho, pendente):
        try:
            arquivo.stat()
        except FileNotFoundError:
            continue
        uri = arquivo.as_uri() + "?mode=ro"
        with contextlib.closing(sqlite3.connect(uri, uri=True)) as conn:
            versao = conn.execute("PRAGMA user_version").fetchone()[0]
            if versao < 0:
                raise ValueError(f"Versão de esquema inválida: {versao}")
            esquema = max(esquema, versao)
    return esquema


def suporta_esquema(versao: str, esquema: int) -> bool:
    codigo = RELEASES / versao / "mainerp" / "data" / "database.py"
    try:
        arvore = ast.parse(codigo.read_text(encoding="utf-8"))
        for classe in arvore.body:
            if not isinstance(classe, ast.ClassDef) or classe.name != "Database":
                continue
            for item in classe.body:
                if (
                    isinstance(item, ast.AnnAssign)
                    and isinstance(item.target, ast.Name)
                    and item.target.id == "MIGRACOES"
                    and item.value is not None
                ):
                    migracoes = ast.literal_eval(item.value)
                    numeros = [numero for numero, _ in migracoes]
                    if any(type(n) is not int for n in numeros) or numeros != list(
                        range(1, len(numeros) + 1)
                    ):
                        raise ValueError("Registro de migrações inválido")
                    return esquema <= len(numeros)
    except FileNotFoundError:
        pass  # release anterior ao esquema versionado
    except (OSError, SyntaxError, TypeError, ValueError) as erro:
        log(f"Não foi possível verificar as migrações da versão {versao}: {erro}")
        return False
    return esquema == 0


def definir_atual(versao):
    tmp = ROOT / "current.txt.tmp"
    tmp.write_text(versao, encoding="utf-8")
    os.replace(tmp, CURRENT)


def escolher_versao(esquema=0):
    validas = releases_validas()
    if not validas:
        # último recurso: se tudo foi marcado como ruim, reabilita a mais nova
        for v in reversed(releases_conhecidas()):
            ruim = RELEASES / v / ".ruim"
            if (
                (RELEASES / v / "main.py").is_file()
                and ruim.exists()
                and suporta_esquema(v, esquema)
            ):
                log(f"Nenhuma versão válida; reabilitando {v}.")
                ruim.unlink()
                validas = [v]
                break
    compativeis = [v for v in validas if suporta_esquema(v, esquema)]
    if not compativeis:
        return None
    atual = CURRENT.read_text(encoding="utf-8").strip() if CURRENT.exists() else ""
    if atual in compativeis:
        return atual
    definir_atual(compativeis[-1])
    return compativeis[-1]


def confirmada(versao):
    return (RELEASES / versao / ".ok").exists()


def marcar_ok(versao):
    try:
        (RELEASES / versao / ".ok").write_text(datetime.now().isoformat(), encoding="utf-8")
    except OSError:
        pass


def marcar_ruim_e_voltar(versao, esquema=0):
    """Desativa a release e devolve a melhor outra (ou None, sem desativar nada).

    Se não houver outra versão válida para onde voltar, a release NÃO é marcada:
    desativar a única versão deixaria o sistema inutilizável por um erro que pode
    ser passageiro (ex.: processo encerrado à força durante a abertura).
    """
    outras = [
        v for v in releases_validas() if v != versao and suporta_esquema(v, esquema)
    ]
    if not outras:
        return None
    try:
        (RELEASES / versao / ".ruim").write_text(
            f"Falhou ao iniciar em {datetime.now().isoformat()}", encoding="utf-8"
        )
    except OSError:
        pass
    definir_atual(outras[-1])
    return outras[-1]


def limpar_releases():
    """Mantém as últimas releases válidas (e a atual); apaga sobras temporárias."""
    validas = releases_validas()
    manter = set(validas[-MANTER_RELEASES:])
    if CURRENT.exists():
        manter.add(CURRENT.read_text(encoding="utf-8").strip())
    if any(v not in manter for v in validas):
        esquema = esquema_necessario()
        compativel = next(
            (v for v in reversed(validas) if suporta_esquema(v, esquema)), None
        )
        if compativel is not None:
            manter.add(compativel)
    for v in validas:
        if v not in manter:
            pasta_release = RELEASES / v
            shutil.rmtree(pasta_release)
            runtime = ROOT / "runtimes" / v
            if runtime.exists():
                shutil.rmtree(runtime)
    if RELEASES.is_dir():
        for p in RELEASES.glob(".tmp-*"):
            shutil.rmtree(p, ignore_errors=True)


# ----------------------------------------------------------------------
# Instalação de pacotes de release (.zip gerado por criar_release.py)
# ----------------------------------------------------------------------

def ler_versao_do_zip(zf):
    info = json.loads(zf.read("release.json").decode("utf-8"))
    versao = str(info["version"])
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", versao):
        raise ValueError(f"versão inválida no pacote: {versao!r}")
    return versao


def extrair_seguro(zf, destino):
    base = destino.resolve()
    for membro in zf.infolist():
        alvo = (destino / membro.filename).resolve()
        if alvo != base and base not in alvo.parents:
            raise ValueError(f"pacote com caminho inválido: {membro.filename}")
    if not progresso_ativo():
        zf.extractall(destino)
        return
    membros = zf.infolist()
    faixa = PROGRESSO_EXTRACAO_FIM - PROGRESSO_VERIFICADO
    for i, membro in enumerate(membros, 1):
        zf.extract(membro, destino)
        informar_progresso(PROGRESSO_VERIFICADO + faixa * i / len(membros))


def garantir_dependencias(pasta_release, versao=None):
    """Instala atualizações em runtime isolado, preservando versões anteriores."""
    req = pasta_release / "requirements.txt"
    if not req.is_file():
        raise RuntimeError("Pacote sem requirements.txt; instalação recusada.")
    if CURRENT.exists():
        versao_atual = CURRENT.read_text(encoding="utf-8").strip()
        if versao_atual not in releases_validas() or versao is None:
            raise RuntimeError("Versão ativa inválida; instalação recusada.")
        runtime = ROOT / "runtimes" / versao
        if runtime.exists():
            shutil.rmtree(runtime)
        runtime.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(
                [python_console(), "-m", "venv", str(runtime)],
                check=True, capture_output=True, encoding="utf-8", errors="replace",
                stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=300,
            )
            informar_progresso(PROGRESSO_AMBIENTE_FIM)
            python = runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            instalar_dependencias(str(python), req)
            (pasta_release / ".runtime-isolado").write_text("1", encoding="ascii")
        except Exception:
            if runtime.exists():
                shutil.rmtree(runtime)
            raise
        return
    atual = sha256_arquivo(req)
    if HASH_REQUISITOS.exists() and HASH_REQUISITOS.read_text(encoding="utf-8").strip() == atual:
        return
    instalar_dependencias(python_console(), req)
    HASH_REQUISITOS.write_text(atual, encoding="utf-8")


def contar_requisitos(req):
    """Quantidade de pacotes diretos em requirements.txt (base da estimativa do pip)."""
    total = 0
    for linha in req.read_text(encoding="utf-8", errors="replace").splitlines():
        linha = linha.split("#", 1)[0].strip()
        if linha and not linha.startswith("-"):
            total += 1
    return max(total, 1)


def instalar_dependencias_com_progresso(python, req):
    """Roda o pip lendo a saída linha a linha para informar o andamento.

    O pip anuncia cada pacote ao coletá-lo ("Collecting ..."), mas só confirma a
    instalação no fim ("Successfully installed ..."). Por isso a barra avança a cada
    pacote coletado (o total real só é conhecido depois) e conclui ao final.
    """
    comando = [python, "-m", "pip", "install", "-r", str(req),
               "--disable-pip-version-check", "--no-input"]
    previstos = contar_requisitos(req)
    processo = subprocess.Popen(
        comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
        creationflags=NO_WINDOW,
    )
    fila = queue.Queue()

    def ler_saida():
        try:
            # stdout=PIPE garante o fluxo; "or ()" só estreita o tipo.
            for linha in processo.stdout or ():
                fila.put(linha)
        finally:
            fila.put(None)

    threading.Thread(target=ler_saida, daemon=True).start()
    inicio = time.time()
    saida = []
    coletados = 0
    faixa = PROGRESSO_COLETA_FIM - PROGRESSO_AMBIENTE_FIM
    try:
        while True:
            if time.time() - inicio > TEMPO_MAXIMO_PIP:
                raise subprocess.TimeoutExpired(comando, TEMPO_MAXIMO_PIP)
            try:
                linha = fila.get(timeout=0.2)
            except queue.Empty:
                manter_janela_ativa()
                continue
            if linha is None:
                break
            saida.append(linha)
            if linha.startswith("Collecting "):
                coletados += 1
                fracao = coletados / max(previstos, coletados + 1)
                informar_progresso(PROGRESSO_AMBIENTE_FIM + faixa * fracao)
            elif linha.startswith("Successfully installed"):
                informar_progresso(PROGRESSO_DEPENDENCIAS_FIM)
        codigo = processo.wait()
    finally:
        if processo.poll() is None:
            processo.kill()
            processo.wait()
    if codigo != 0:
        log("".join(saida)[-4000:])
        raise RuntimeError(MENSAGEM_FALHA_DEPENDENCIAS)
    informar_progresso(PROGRESSO_DEPENDENCIAS_FIM)


def instalar_dependencias(python, req):
    log("Instalando dependências (pip)...")
    if progresso_ativo():
        instalar_dependencias_com_progresso(python, req)
        return
    r = subprocess.run(
        [python, "-m", "pip", "install", "-r", str(req),
         "--disable-pip-version-check", "--no-input"],
        check=False, capture_output=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=1800,
    )
    if r.returncode != 0:
        log((r.stdout or "")[-2000:] + (r.stderr or "")[-2000:])
        raise RuntimeError(MENSAGEM_FALHA_DEPENDENCIAS)


def instalar_zip(caminho, sha256=None):
    """Instala um pacote em releases\\<versão>. Retorna a versão ou None se já existia."""
    if sha256 and sha256_arquivo(caminho).lower() != str(sha256).lower():
        raise ValueError("o SHA256 do pacote não confere; atualização recusada")

    with zipfile.ZipFile(caminho) as zf:
        if zf.testzip() is not None:
            raise ValueError("pacote corrompido")
        if "main.py" not in zf.namelist():
            raise ValueError("pacote sem main.py na raiz")
        versao = ler_versao_do_zip(zf)

        destino = RELEASES / versao
        if destino.exists():
            log(f"Versão {versao} já existe; ignorando pacote.")
            return None

        informar_progresso(PROGRESSO_VERIFICADO)
        RELEASES.mkdir(parents=True, exist_ok=True)
        tmp = RELEASES / f".tmp-{versao}-{os.getpid()}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        instalada = False
        try:
            extrair_seguro(zf, tmp)
            garantir_dependencias(tmp, versao)
            os.replace(tmp, destino)
            instalada = True
            definir_atual(versao)
            informar_progresso(PROGRESSO_CONCLUIDO)
        except Exception:
            runtime_isolado = (tmp / ".runtime-isolado").exists() or (
                instalada and (destino / ".runtime-isolado").exists()
            )
            shutil.rmtree(tmp, ignore_errors=True)
            if instalada:
                shutil.rmtree(destino)
            if runtime_isolado:
                runtime = ROOT / "runtimes" / versao
                if runtime.exists():
                    shutil.rmtree(runtime)
            raise

    log(f"Versão {versao} instalada e definida como atual.")
    return versao


def mover_zip(zip_path, subpasta):
    destino = ATUALIZACOES / subpasta
    destino.mkdir(parents=True, exist_ok=True)
    alvo = destino / zip_path.name
    if alvo.exists():
        alvo = destino / f"{zip_path.stem}-{int(time.time())}{zip_path.suffix}"
    shutil.move(str(zip_path), str(alvo))


def aplicar_atualizacoes_locais(aviso):
    """Instala os .zip colocados em atualizacoes\\ (do mais antigo ao mais novo)."""
    if not ATUALIZACOES.is_dir():
        return
    pacotes = []
    for z in list(ATUALIZACOES.glob("*.zip")):
        try:
            with zipfile.ZipFile(z) as zf:
                pacotes.append((chave_versao(ler_versao_do_zip(zf)), z))
        except Exception as e:
            log(f"Pacote inválido {z.name}: {e}")
            mover_zip(z, "invalidas")
            mensagem("PLUMA - atualização", f"O pacote {z.name} é inválido e foi ignorado.\n\n{e}")

    for chave, z in sorted(pacotes, key=lambda t: t[0]):
        conhecidas = releases_conhecidas()
        if conhecidas and chave <= chave_versao(conhecidas[-1]):
            log(f"{z.name}: versão não é mais nova que a instalada; arquivando.")
            mover_zip(z, "aplicadas")
            continue
        aviso.mostrar("Instalando atualização do PLUMA...\nAguarde.")
        reiniciar_progresso()
        try:
            instalar_zip(z)
            mover_zip(z, "aplicadas")
        except Exception as e:
            mover_zip(z, "invalidas")
            mensagem("PLUMA - atualização",
                     f"Não foi possível instalar {z.name}. O sistema continuará na "
                     f"versão atual.\n\n{e}")


# ----------------------------------------------------------------------
# Atualização automática (GitHub Releases por padrão; URL pode ser personalizada)
#   launcher.json: {"update_url": "https://servidor/mainerp/version.json"}
#   version.json:  {"version": "0.07", "url": "MainERP-0.07.zip", "sha256": "..."}
# ----------------------------------------------------------------------

def _eh_http(origem):
    return re.match(r"https?://", origem, re.I) is not None


def ler_manifesto(origem):
    if _eh_http(origem):
        with urllib.request.urlopen(origem, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))
    caminho = Path(origem)
    if caminho.is_dir():
        caminho = caminho / "version.json"
    return json.loads(caminho.read_text(encoding="utf-8"))


def resolver_url(origem, url):
    if _eh_http(origem) or _eh_http(url):
        return urllib.parse.urljoin(origem, url)
    base = Path(origem)
    base = base if base.is_dir() else base.parent
    return str(base / url)


def copiar_com_progresso(resposta, arquivo):
    """Copia o download informando os bytes recebidos (quando o tamanho é conhecido)."""
    try:
        total = int(resposta.headers.get("Content-Length") or 0)
    except (AttributeError, TypeError, ValueError):
        total = 0
    lido = 0
    while True:
        bloco = resposta.read(64 * 1024)
        if not bloco:
            break
        arquivo.write(bloco)
        lido += len(bloco)
        if total > 0:
            informar_progresso(PROGRESSO_DOWNLOAD_FIM * min(lido, total) / total)


def baixar(origem, destino):
    parcial = destino.with_suffix(destino.suffix + ".part")
    if _eh_http(origem):
        with urllib.request.urlopen(origem, timeout=30) as r, open(parcial, "wb") as f:
            if progresso_ativo():
                copiar_com_progresso(r, f)
            else:
                shutil.copyfileobj(r, f)
    else:
        shutil.copy2(origem, parcial)
    os.replace(parcial, destino)


def verificar_pacote_assinado(caminho, assinatura_path, sha256, versao):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(sha256)):
        raise ValueError("SHA256 inválido no manifesto")
    if sha256_arquivo(caminho).lower() != str(sha256).lower():
        raise ValueError("o SHA256 do pacote não confere; atualização recusada")

    with zipfile.ZipFile(caminho) as zf:
        versao_pacote = ler_versao_do_zip(zf)
    if versao_pacote != versao:
        raise ValueError(
            f"versão do manifesto ({versao}) não corresponde ao pacote "
            f"({versao_pacote})"
        )

    try:
        chave_publica = Ed25519PublicKey.from_public_bytes(
            base64.b64decode(CHAVE_PUBLICA_ED25519_B64, validate=True)
        )
        assinatura_texto = assinatura_path.read_text(encoding="ascii").strip()
        assinatura = base64.b64decode(assinatura_texto, validate=True)
        if len(assinatura) != 64:
            raise ValueError("assinatura Ed25519 inválida")
        chave_publica.verify(assinatura, caminho.read_bytes())
    except InvalidSignature as error:
        raise ValueError("assinatura Ed25519 inválida; atualização recusada") from error


def atualizar_online(aviso):
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
    except (OSError, ValueError):
        cfg = {}
    if not isinstance(cfg, dict):
        log("Configuração do launcher inválida; usando o manifesto padrão.")
        cfg = {}
    if cfg.get("disable_online_updates") is True:
        return
    origem = str(cfg.get("update_url") or UPDATE_MANIFEST_URL).strip()
    if not origem:
        return
    try:
        manifesto = ler_manifesto(origem)
        versao = str(manifesto["version"])
        if not re.fullmatch(r"[0-9A-Za-z._-]+", versao):
            raise ValueError(f"versão inválida no manifesto: {versao!r}")
        conhecidas = releases_conhecidas()
        if conhecidas and chave_versao(versao) <= chave_versao(conhecidas[-1]):
            return
        sha = manifesto["sha256"]  # obrigatório
        url_zip = resolver_url(origem, manifesto["url"])
        url_assinatura = f"{url_zip}.sig"
        aviso.mostrar(f"Baixando atualização {versao} do PLUMA...\nAguarde.")
        ATUALIZACOES.mkdir(parents=True, exist_ok=True)
        zip_path = ATUALIZACOES / f"MainERP-{versao}.zip"
        assinatura_path = ATUALIZACOES / f"MainERP-{versao}.zip.sig"
        try:
            baixar(url_zip, zip_path)
            baixar(url_assinatura, assinatura_path)
            verificar_pacote_assinado(zip_path, assinatura_path, sha, versao)
            instalar_zip(zip_path, sha256=sha)
            mover_zip(zip_path, "aplicadas")
            mover_zip(assinatura_path, "aplicadas")
        except Exception as erro:
            if zip_path.exists():
                mover_zip(zip_path, "invalidas")
            if assinatura_path.exists():
                mover_zip(assinatura_path, "invalidas")
            mensagem(
                "PLUMA - atualização",
                f"Não foi possível instalar a atualização {versao}. "
                f"A versão atual será mantida.\n\n{erro}",
            )
            raise
    except Exception as e:
        # sem rede ou servidor fora do ar é normal: segue com a versão instalada
        log(f"Atualização online ignorada: {e}")


@contextlib.contextmanager
def trava_atualizacao():
    """Usa trava liberada pelo sistema operacional mesmo após falha do processo."""
    if (ROOT / ".update.lock").exists():
        log("Trava de launcher antigo encontrada; atualização adiada.")
        yield False
        return
    with open(ROOT / ".update.lockfile", "a+b") as arquivo:
        arquivo.seek(0, os.SEEK_END)
        if arquivo.tell() == 0:
            arquivo.write(b"\0")
            arquivo.flush()
        arquivo.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            if os.name == "nt":
                arquivo.seek(0)
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(arquivo.fileno(), fcntl.LOCK_UN)


def atualizar(aviso):
    global _aviso_progresso
    with trava_atualizacao() as obtida:
        if not obtida:
            return
        # Só janelas que informam progresso (a Aviso real) usam os caminhos com andamento.
        _aviso_progresso = aviso if hasattr(aviso, "progresso") else None
        try:
            aplicar_atualizacoes_locais(aviso)
            atualizar_online(aviso)
            limpar_releases()
        finally:
            _aviso_progresso = None
            aviso.fechar()


# ----------------------------------------------------------------------
# Execução do sistema
# ----------------------------------------------------------------------

def executar(versao):
    """Abre o sistema e espera terminar. Retorna (código de saída, segundos)."""
    pasta = RELEASES / versao
    LOGS.mkdir(parents=True, exist_ok=True)
    saida_log = LOGS / "sistema.log"
    if saida_log.exists() and saida_log.stat().st_size > 2 * 1024 * 1024:
        saida_log.replace(LOGS / "sistema.log.1")

    env = dict(os.environ)
    env["MAINERP_DATA"] = str(pasta_dados())
    env["MAINERP_LAUNCHER"] = "1"
    env["MAINERP_SCHEMA_PROTOCOL"] = "1"
    env["MAINERP_RESTORE_PROTOCOL"] = "1"
    env["MAINERP_OK_FILE"] = str(pasta / ".ok")  # o sistema cria ao abrir a janela
    env["PYTHONIOENCODING"] = "utf-8:backslashreplace"  # prints com emoji no log

    inicio = time.time()
    with open(saida_log, "a", encoding="utf-8") as saida:
        saida.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} - iniciando {versao} =====\n")
        saida.flush()
        proc = subprocess.Popen(
            [python_da_release(versao), "main.py"], cwd=str(pasta), env=env,
            stdin=subprocess.DEVNULL, stdout=saida, stderr=saida,
        )
        codigo = proc.wait()
    if codigo == 0:
        marcar_ok(versao)
    return codigo, time.time() - inicio


def verificar_esquema_para_abertura() -> int | None:
    try:
        return esquema_necessario()
    except (OSError, ValueError, TypeError, sqlite3.Error) as erro:
        log(f"Não foi possível determinar o esquema do banco: {erro}")
        mensagem(
            "PLUMA - banco de dados",
            "Não foi possível verificar a versão do banco ou da restauração pendente. "
            "O sistema não foi aberto. Não altere os arquivos de dados e procure suporte.",
        )
        return None


def orientar_recuperacao(esquema: int) -> int:
    log(f"Nenhuma outra versão disponível para abrir o esquema {esquema}.")
    mensagem(
        "PLUMA - recuperação",
        f"Para abrir o banco no esquema {esquema}, é necessária uma versão compatível.\n\n"
        "Instale uma atualização compatível ou solicite ao suporte um pacote mais "
        "recente para a pasta atualizacoes. Depois, abra o PLUMA novamente.\n\n"
        "Não altere o banco nem restaure um backup antigo para tentar abrir o sistema.",
    )
    return EXIT_BANCO_INCOMPATIVEL


def main(argv):
    somente_atualizar = "--somente-atualizar" in argv
    aviso = Aviso()
    try:
        atualizar(aviso)
    except Exception as e:
        log(f"Erro ao atualizar: {e}")
        aviso.fechar()

    if somente_atualizar:
        return 0

    quedas = 0
    while quedas < 3:
        esquema = verificar_esquema_para_abertura()
        if esquema is None:
            return EXIT_BANCO_INCOMPATIVEL
        versao = escolher_versao(esquema)
        if not versao:
            if releases_conhecidas():
                return orientar_recuperacao(esquema)
            mensagem("PLUMA",
                     "Nenhuma versão do sistema está instalada.\n"
                     "Execute o instalador novamente (instalador\\instalar.bat).")
            return 1

        try:
            codigo, duracao = executar(versao)
        except (OSError, RuntimeError) as erro:
            log(f"Não foi possível iniciar a versão {versao}: {erro}")
            codigo, duracao = 1, 0
        log(f"Versão {versao} terminou com código {codigo} após {duracao:.0f}s.")

        if codigo == EXIT_REINICIAR:
            continue

        if codigo in CODIGOS_NORMAIS:
            return codigo

        if not confirmada(versao):  # nunca chegou a abrir a janela principal
            quedas += 1
            esquema_atual = verificar_esquema_para_abertura()
            if esquema_atual is None:
                return EXIT_BANCO_INCOMPATIVEL
            anterior = marcar_ruim_e_voltar(versao, esquema_atual)
            if anterior:
                mensagem("PLUMA - atualização",
                         f"A versão {versao} falhou ao iniciar e foi desativada.\n"
                         f"O sistema vai abrir na versão {anterior}.\n\n"
                         f"Detalhes: {LOGS / 'sistema.log'}")
                continue
            if esquema_atual > 0:
                return orientar_recuperacao(esquema_atual)
            mensagem("PLUMA",
                     f"O sistema não conseguiu iniciar (código {codigo}).\n\n"
                     f"Detalhes: {LOGS / 'sistema.log'}")
            return codigo

        return codigo  # caiu depois de ter aberto: sem rollback automático
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
