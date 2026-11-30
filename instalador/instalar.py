"""Instalador do PLUMA (modelo sem PyInstaller).

Cria, em %LOCALAPPDATA%\\MainERP:
    sistema\\   runtime (Python + bibliotecas), launcher e releases do código
    dados\\     banco, config, backups e relatórios (nunca tocados por atualizações)

e os atalhos "PLUMA" na Área de Trabalho e no Menu Iniciar. Pode ser executado
de novo quando quiser (reinstala o launcher e recria os atalhos, sem apagar dados).

Uso:  instalar.bat      (ou: python instalador/instalar.py [--destino PASTA])
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PROJETO = AQUI.parent
sys.path.insert(0, str(AQUI))

import criar_release

UPDATE_MANIFEST_URL = (
    "https://github.com/otavioxx/main-erp/releases/latest/download/version.json"
)


def base_padrao() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".mainerp")
    return Path(base) / "MainERP"


def python_do_runtime(runtime: Path, gui: bool = False) -> Path:
    if os.name == "nt":
        return runtime / "Scripts" / ("pythonw.exe" if gui else "python.exe")
    return runtime / "bin" / "python"


def garantir_criptografia_launcher(runtime: Path) -> None:
    """Instala no runtime principal a dependência de assinatura do launcher."""
    linhas = (PROJETO / "requirements.txt").read_text(encoding="utf-8").splitlines()
    requisitos = [
        linha.strip()
        for linha in linhas
        if re.match(r"^cryptography(?:[<>=!~;\s]|$)", linha.strip(), re.IGNORECASE)
    ]
    if len(requisitos) != 1:
        raise ValueError("Não foi possível identificar a dependência cryptography.")
    python = str(python_do_runtime(runtime))
    subprocess.run(
        [
            python,
            "-m",
            "pip",
            "install",
            requisitos[0],
            "--disable-pip-version-check",
            "--no-input",
        ],
        check=True,
    )
    subprocess.run(
        [
            python,
            "-c",
            "from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey",
        ],
        check=True,
    )


def configurar_launcher(config_path: Path) -> None:
    """Define o manifesto padrão sem sobrescrever uma URL já configurada."""
    if config_path.exists():
        configuracao = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(configuracao, dict):
            raise ValueError(f"Configuração inválida em {config_path}")
    else:
        configuracao = {}

    if configuracao.get("disable_online_updates") is not True:
        configuracao.setdefault("update_url", UPDATE_MANIFEST_URL)
        if not configuracao["update_url"]:
            configuracao["update_url"] = UPDATE_MANIFEST_URL

    config_path.write_text(
        json.dumps(configuracao, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def criar_atalhos(sistema: Path, launcher: Path, icone: Path):
    if os.name != "nt":
        print("(atalhos só são criados no Windows)")
        return
    alvo = python_do_runtime(sistema / "runtime", gui=True)
    subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(AQUI / "criar_atalhos.ps1"),
            "-Alvo",
            str(alvo),
            "-Launcher",
            str(launcher),
            "-Sistema",
            str(sistema),
            "-Icone",
            str(icone),
            "-AppId",
            "OTCTecnology.MainERP",
        ],
        check=True,
    )


def validar_versao_instalada(sistema: Path, versao_esperada: str) -> None:
    """Confirma que a versão ativa está íntegra e não é anterior ao instalador."""
    atual = (sistema / "current.txt").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", atual):
        raise ValueError(f"Versão ativa inválida: {atual!r}")
    if tuple(map(int, atual.split("."))) < tuple(map(int, versao_esperada.split("."))):
        raise ValueError(f"Versão ativa {atual} é anterior a {versao_esperada}")
    release = sistema / "releases" / atual
    if not (release / "main.py").is_file() or (release / ".ruim").exists():
        raise ValueError(f"Versão ativa {atual} não está disponível")
    if (release / ".runtime-isolado").exists():
        runtime = sistema / "runtimes" / atual
        if (
            not python_do_runtime(runtime).is_file()
            or not python_do_runtime(runtime, gui=True).is_file()
        ):
            raise ValueError(f"Runtime da versão ativa {atual} não está disponível")


def main():
    ap = argparse.ArgumentParser(description="Instala o PLUMA sem PyInstaller.")
    ap.add_argument(
        "--destino",
        type=Path,
        default=base_padrao(),
        help="pasta base; destino alternativo exige --sem-atalhos e MAINERP_DATA de teste",
    )
    ap.add_argument(
        "--sem-atalhos",
        action="store_true",
        help="não criar atalhos (útil para testes em instalações isoladas)",
    )
    args = ap.parse_args()

    if sys.version_info < (3, 10):  # noqa: UP036 - mensagem amigável ao rodar em Python antigo
        sys.exit("É necessário Python 3.10 ou superior (recomendado 3.12).")

    base = args.destino.expanduser().absolute()
    local_appdata = os.environ.get("LOCALAPPDATA")
    dados_padrao = (
        Path(local_appdata) / "MainERP" / "dados"
        if local_appdata
        else Path.home() / ".mainerp" / "dados"
    )
    dados_configurados = os.environ.get("MAINERP_DATA")
    dados = (
        Path(dados_configurados).expanduser().absolute()
        if dados_configurados
        else dados_padrao.absolute()
    )
    sistema = base / "sistema"
    if base.resolve() != base_padrao().expanduser().resolve():
        if not args.sem_atalhos:
            ap.error(
                "destino alternativo exige --sem-atalhos; use-o apenas para testes"
            )
        if (
            not dados_configurados
            or not Path(dados_configurados).expanduser().is_absolute()
        ):
            ap.error(
                "destino alternativo exige MAINERP_DATA com caminho absoluto de teste"
            )
        dados_resolvidos = dados.resolve()
        dados_padrao_resolvidos = dados_padrao.resolve()
        if dados_resolvidos == dados_padrao_resolvidos or (
            dados_padrao_resolvidos in dados_resolvidos.parents
        ):
            ap.error("MAINERP_DATA de teste não pode apontar para os dados padrão")
        sistema_resolvido = sistema.resolve()
        if (
            dados_resolvidos == sistema_resolvido
            or sistema_resolvido in dados_resolvidos.parents
            or dados_resolvidos in sistema_resolvido.parents
        ):
            ap.error("MAINERP_DATA e sistema devem ficar em pastas separadas")

    runtime = sistema / "runtime"
    sistema.mkdir(parents=True, exist_ok=True)
    dados.mkdir(parents=True, exist_ok=True)
    (sistema / "atualizacoes").mkdir(exist_ok=True)

    print(f"Instalando em: {base}")

    # 1) ambiente Python isolado do sistema
    if not python_do_runtime(runtime).exists():
        print("Criando ambiente Python (runtime)...")
        venv.EnvBuilder(with_pip=True).create(runtime)
    else:
        print("Ambiente Python já existe; mantendo.")

    print("Verificando dependência de assinatura do launcher...")
    try:
        garantir_criptografia_launcher(runtime)
    except (OSError, ValueError, subprocess.CalledProcessError) as erro:
        sys.exit(
            "Falha ao preparar a verificação de assinaturas do launcher. "
            f"Confira o Python e a conexão com a internet: {erro}"
        )

    # 2) launcher, ícone e configuração do launcher
    launcher = sistema / "launcher.pyw"
    shutil.copy2(AQUI / "launcher.pyw", launcher)
    icone = sistema / "icon.ico"
    shutil.copy2(PROJETO / "icon.ico", icone)
    cfg = sistema / "launcher.json"
    configurar_launcher(cfg)

    # 3) release atual do código, entregue pelo mesmo caminho das atualizações
    print("Empacotando a versão atual do código...")
    criar_release.construir_zip(sistema / "atualizacoes")

    # 4) o launcher instala a release e as dependências (pip)
    print("Instalando a versão e as dependências (pode levar alguns minutos)...")
    r = subprocess.run(
        [str(python_do_runtime(runtime)), str(launcher), "--somente-atualizar"],
        check=False,
    )
    try:
        if r.returncode != 0:
            raise RuntimeError(f"Launcher retornou código {r.returncode}")
        validar_versao_instalada(sistema, criar_release.ler_versao())
    except (OSError, ValueError, RuntimeError) as erro:
        sys.exit(
            f"Falha na instalação: {erro}. Veja {sistema / 'logs' / 'launcher.log'}"
        )

    # 5) atalhos
    if not args.sem_atalhos:
        criar_atalhos(sistema, launcher, icone)

    print("\nInstalação concluída.")
    print(f"  Dados (banco, backups, relatórios): {dados}")
    print(f"  Sistema (código e atualizações):    {sistema}")
    if not args.sem_atalhos:
        print(
            "Abra o PLUMA pelo atalho. Se necessário, restaure seu backup "
            "pela tela de Configurações."
        )


if __name__ == "__main__":
    main()
