"""Confere o conteúdo do pacote de atualização e do instalador antes de publicar.

Uso (na pasta do projeto, depois de gerar os pacotes em dist/):
    python -m publicacao.conferir_pacote

Executado pelos workflows de qualidade (em cada pull request) e de release (antes de
assinar). As funções de conteúdo também são usadas por ``conferir_release`` na
conferência diária da release publicada.
"""

import argparse
import ast
import hashlib
import json
import re
import sys
import zipfile
from collections.abc import Iterable, Mapping
from io import BytesIO
from pathlib import Path, PurePosixPath

from instalador import criar_release

RAIZ_OBRIGATORIA = (
    "release.json",
    *criar_release.ARQUIVOS_RAIZ,
    "mainerp/__init__.py",
    "mainerp/app.py",
    "mainerp/core/config.py",
)
ARQUIVOS_INSTALADOR = (
    "instalador/instalar.py",
    "instalador/criar_release.py",
    "instalador/launcher.pyw",
    "instalador/criar_atalhos.ps1",
)
PROIBIDOS = re.compile(
    r"(^|/)(__pycache__|tests?|\.git|\.venv|dist|publicacao|signing)(/|$)"
    r"|\.(db|sqlite3?|pem|key|pyc|pyo|env|log|bak)$"
    r"|(^|/)\.env",
    re.IGNORECASE,
)


def _abrir(dados: bytes, nome: str) -> zipfile.ZipFile:
    try:
        pacote = zipfile.ZipFile(BytesIO(dados))
    except zipfile.BadZipFile as erro:
        raise ValueError(f"{nome} não é um arquivo ZIP válido.") from erro
    corrompido = pacote.testzip()
    if corrompido is not None:
        raise ValueError(f"{nome}: arquivo corrompido no pacote: {corrompido}.")
    return pacote


def _conferir_nomes(nomes: Iterable[str], pacote: str) -> None:
    for nome in nomes:
        caminho = PurePosixPath(nome)
        if (
            "\\" in nome
            or caminho.is_absolute()
            or ".." in caminho.parts
            or re.match(r"^[A-Za-z]:", nome)
        ):
            raise ValueError(f"{pacote}: caminho inválido no pacote: {nome}.")
        if PROIBIDOS.search(nome):
            raise ValueError(f"{pacote}: arquivo que não deve ser distribuído: {nome}.")


def _modulos(nomes: Iterable[str]) -> set[str]:
    modulos = set()
    for nome in nomes:
        if not nome.endswith(".py"):
            continue
        partes = nome[:-3].split("/")
        if partes[-1] == "__init__":
            partes = partes[:-1]
        modulos.add(".".join(partes))
    return modulos


def _importacoes_internas(nome: str, codigo: str) -> set[str]:
    """Módulos ``mainerp`` importados por um arquivo, com as importações relativas resolvidas."""
    arvore = ast.parse(codigo, filename=nome)
    partes = nome[:-3].split("/")
    pacote = partes[:-1]
    importados = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            importados.update(
                a.name for a in no.names if a.name.split(".")[0] == "mainerp"
            )
        elif isinstance(no, ast.ImportFrom):
            if no.level:
                base = pacote[: len(pacote) - (no.level - 1)]
                modulo = ".".join([*base, *([no.module] if no.module else [])])
            else:
                modulo = no.module or ""
            if modulo.split(".")[0] == "mainerp":
                importados.add(modulo)
    return importados


def _secao_changelog(changelog: str, versao: str) -> list[str]:
    linhas = changelog.splitlines()
    itens: list[str] = []
    dentro = False
    for linha in linhas:
        if linha.startswith((f"## [{versao}] - ", f"## {versao} - ")):
            dentro = True
            continue
        if dentro and linha.startswith("## "):
            break
        if dentro and re.match(r"^[-*] ", linha):
            itens.append(linha)
    return itens


def icones_e_fontes_do_instalador(pyz_dados: bytes, versao: str) -> set[str]:
    """Lê ``ICONES`` e ``FONTES`` do ``criar_release.py`` que vai no instalador.

    O código do pacote não é executado: só as listas literais são lidas.
    """
    nome_pacote = f"MainERP-Instalador-{versao}.pyz"
    with _abrir(pyz_dados, nome_pacote) as pyz:
        codigo = pyz.read("instalador/criar_release.py").decode("utf-8")
    listas: dict[str, set[str]] = {}
    try:
        for no in ast.parse(codigo).body:
            if not isinstance(no, ast.Assign):
                continue
            for alvo in no.targets:
                if isinstance(alvo, ast.Name) and alvo.id in {"ICONES", "FONTES"}:
                    listas[alvo.id] = set(ast.literal_eval(no.value))
    except (SyntaxError, TypeError, ValueError) as erro:
        raise ValueError(
            f"{nome_pacote}: não foi possível ler a lista de ícones e fontes."
        ) from erro
    if not listas.get("ICONES") or not listas.get("FONTES"):
        raise ValueError(f"{nome_pacote}: lista de ícones ou fontes ausente.")
    return listas["ICONES"] | listas["FONTES"]


def conferir_zip(
    dados: bytes, versao: str, icones_e_fontes: Iterable[str] | None = None
) -> list[str]:
    """Confere o ZIP de atualização; devolve os nomes dos arquivos do aplicativo.

    ``icones_e_fontes`` são os arquivos exigidos além dos ícones citados no código. O
    padrão é a lista deste projeto, que só vale para pacotes gerados por ele: uma
    release já publicada deve ser conferida com a lista dela.
    """
    if icones_e_fontes is None:
        icones_e_fontes = (*criar_release.ICONES, *criar_release.FONTES)
    nome_pacote = f"MainERP-{versao}.zip"
    with _abrir(dados, nome_pacote) as pacote:
        nomes = pacote.namelist()
        _conferir_nomes(nomes, nome_pacote)
        if len(nomes) != len(set(nomes)):
            raise ValueError(f"{nome_pacote}: há arquivos repetidos no pacote.")
        faltam = [n for n in RAIZ_OBRIGATORIA if n not in nomes]
        if faltam:
            raise ValueError(
                f"{nome_pacote}: arquivos obrigatórios ausentes: {faltam}."
            )

        info = json.loads(pacote.read("release.json"))
        if info.get("version") != versao:
            raise ValueError(
                f"{nome_pacote}: release.json indica {info.get('version')!r}, e não {versao}."
            )
        if info.get("files") != len(nomes) - 1:
            raise ValueError(
                f"{nome_pacote}: release.json não confere com o número de arquivos."
            )

        config = pacote.read("mainerp/core/config.py").decode("utf-8")
        encontrada = re.search(r'APP_VERSION\s*=\s*["\']([^"\']+)["\']', config)
        if not encontrada or encontrada.group(1) != versao:
            raise ValueError(f"{nome_pacote}: APP_VERSION do pacote não é {versao}.")

        changelog = pacote.read("CHANGELOG.md").decode("utf-8")
        if not _secao_changelog(changelog, versao):
            raise ValueError(
                f"{nome_pacote}: CHANGELOG.md sem a seção da versão {versao} com itens."
            )

        modulos = _modulos(nomes)
        codigo_total = ""
        for nome in nomes:
            if not nome.endswith(".py"):
                continue
            codigo = pacote.read(nome).decode("utf-8")
            codigo_total += codigo
            try:
                compile(codigo, nome, "exec")
            except SyntaxError as erro:
                raise ValueError(
                    f"{nome_pacote}: erro de sintaxe em {nome}: {erro}."
                ) from erro
            for importado in _importacoes_internas(nome, codigo):
                if importado not in modulos:
                    raise ValueError(
                        f"{nome_pacote}: {nome} importa {importado}, que não está no "
                        "pacote (confira PACOTES em instalador/criar_release.py)."
                    )

        arquivos = {PurePosixPath(n).name for n in nomes}
        icones = set(re.findall(r"""["']([\w-]+\.svg)["']""", codigo_total))
        faltam = sorted(icones.union(icones_e_fontes) - arquivos)
        if faltam:
            raise ValueError(f"{nome_pacote}: ícones ou fontes ausentes: {faltam}.")
        return [n for n in nomes if n != "release.json"]


def conferir_pyz(dados: bytes, versao: str, zip_dados: bytes) -> None:
    """Confere o instalador: bootstrap, arquivos de instalação e o mesmo código do ZIP."""
    nome_pacote = f"MainERP-Instalador-{versao}.pyz"
    with _abrir(dados, nome_pacote) as pyz, _abrir(zip_dados, "ZIP") as zip_release:
        nomes = pyz.namelist()
        _conferir_nomes(nomes, nome_pacote)
        faltam = [n for n in ("__main__.py", *ARQUIVOS_INSTALADOR) if n not in nomes]
        if faltam:
            raise ValueError(
                f"{nome_pacote}: arquivos de instalação ausentes: {faltam}."
            )
        aplicativo = set(nomes) - {"__main__.py", *ARQUIVOS_INSTALADOR}
        esperado = set(zip_release.namelist()) - {"release.json"}
        if aplicativo != esperado:
            raise ValueError(
                f"{nome_pacote}: código diferente do ZIP. Só no instalador: "
                f"{sorted(aplicativo - esperado) or '-'}; só no ZIP: "
                f"{sorted(esperado - aplicativo) or '-'}."
            )
        diferentes = [n for n in sorted(esperado) if pyz.read(n) != zip_release.read(n)]
        if diferentes:
            raise ValueError(
                f"{nome_pacote}: conteúdo diferente do ZIP em {diferentes}."
            )
        for nome in ("__main__.py", *ARQUIVOS_INSTALADOR):
            if nome.endswith((".py", ".pyw")):
                try:
                    compile(pyz.read(nome).decode("utf-8"), nome, "exec")
                except SyntaxError as erro:
                    raise ValueError(
                        f"{nome_pacote}: erro de sintaxe em {nome}: {erro}."
                    ) from erro


def conferir_manifesto(versao: str, manifesto: bytes, zip_dados: bytes) -> None:
    try:
        dados = json.loads(manifesto.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise ValueError("version.json inválido.") from erro
    if not isinstance(dados, dict):
        raise ValueError("version.json inválido.")
    if dados.get("version") != versao:
        raise ValueError(
            f"version.json indica {dados.get('version')!r}, e não {versao}."
        )
    if dados.get("url") != f"MainERP-{versao}.zip":
        raise ValueError(f"version.json aponta para {dados.get('url')!r}.")
    if str(dados.get("sha256", "")).lower() != hashlib.sha256(zip_dados).hexdigest():
        raise ValueError("O SHA-256 do version.json não confere com o ZIP.")


def conferir_com_projeto(pyz_dados: bytes, versao: str, projeto: Path) -> None:
    """Antes de publicar: o instalador leva os arquivos de instalação deste checkout."""
    nome_pacote = f"MainERP-Instalador-{versao}.pyz"
    origens: Mapping[str, Path] = {
        "__main__.py": projeto / "publicacao" / "instalador_bootstrap.py",
        **{nome: projeto / nome for nome in ARQUIVOS_INSTALADOR},
    }
    with _abrir(pyz_dados, nome_pacote) as pyz:
        for nome, origem in origens.items():
            if pyz.read(nome) != origem.read_bytes():
                raise ValueError(
                    f"{nome_pacote}: {nome} difere de {origem.name} do projeto."
                )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pasta",
        type=Path,
        default=criar_release.PROJETO / "dist",
        help="pasta com os pacotes gerados (padrão: dist)",
    )
    args = parser.parse_args()
    versao = criar_release.ler_versao()
    pasta: Path = args.pasta
    try:
        zip_dados = (pasta / f"MainERP-{versao}.zip").read_bytes()
        pyz_dados = (pasta / f"MainERP-Instalador-{versao}.pyz").read_bytes()
        manifesto = (pasta / "version.json").read_bytes()
    except OSError as erro:
        sys.exit(f"Pacote incompleto em {pasta}: {erro}")
    try:
        arquivos = conferir_zip(zip_dados, versao)
        conferir_pyz(pyz_dados, versao, zip_dados)
        conferir_manifesto(versao, manifesto, zip_dados)
        conferir_com_projeto(pyz_dados, versao, criar_release.PROJETO)
    except (ValueError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as erro:
        sys.exit(f"Pacote recusado: {erro}")
    print(
        f"Pacote {versao} conferido: {len(arquivos)} arquivos do aplicativo, "
        "instalador e manifesto consistentes."
    )


if __name__ == "__main__":
    main()
