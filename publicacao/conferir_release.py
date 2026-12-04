"""Confere a release latest publicada no GitHub.

Executado pelo workflow "Conferir release" diariamente e quando uma release é
publicada ou alterada fora do workflow de release. Falha, e o GitHub avisa por
e-mail, se a latest não for a maior versão estável, não estiver na main ou tiver
artefatos ausentes, divergentes ou sem assinatura válida.
"""

import base64
import hashlib
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from instalador import criar_release
from publicacao import verificar_release

LAUNCHER = Path(__file__).resolve().parents[1] / "instalador" / "launcher.pyw"
# Versão estável atual ou tag histórica de dois componentes (v0.09, v0.10).
TAG_RELEASE = re.compile(rf"v({criar_release.VERSAO_ESTAVEL.pattern}|[0-9]+\.[0-9]+)")

ConsultarApi = Callable[[str, str], Any]
Baixar = Callable[[str], bytes]


def chave_versao(tag: str) -> tuple[int, ...]:
    """Converte ``vX.Y.Z`` (ou as tags históricas ``vX.Y``) em tupla comparável."""
    encontrada = TAG_RELEASE.fullmatch(tag)
    if not encontrada:
        raise ValueError(f"Tag de release não reconhecida: {tag!r}.")
    return tuple(int(parte) for parte in encontrada.group(1).split("."))


def maior_release_estavel(releases: Iterable[Mapping[str, Any]]) -> Mapping[str, Any]:
    estaveis = [
        release
        for release in releases
        if release.get("draft") is False and release.get("prerelease") is False
    ]
    if not estaveis:
        raise ValueError("Nenhuma release estável publicada.")
    return max(estaveis, key=lambda release: chave_versao(str(release["tag_name"])))


def artefatos_esperados(versao: str) -> set[str]:
    return {
        f"MainERP-{versao}.zip",
        f"MainERP-{versao}.zip.sig",
        f"MainERP-Instalador-{versao}.pyz",
        f"MainERP-Instalador-{versao}.pyz.sig",
        "instalador.sha256",
        "version.json",
    }


def ler_chave_publica(launcher: Path = LAUNCHER) -> str:
    texto = launcher.read_text(encoding="utf-8")
    encontrada = re.search(r'^CHAVE_PUBLICA_ED25519_B64 = "([^"]+)"$', texto, re.M)
    if not encontrada:
        raise ValueError("Chave pública Ed25519 não encontrada no launcher.")
    return encontrada.group(1)


def _sha256(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _verificar_assinatura(
    chave: Ed25519PublicKey, nome: str, dados: bytes, assinatura: bytes
) -> None:
    try:
        bruta = base64.b64decode(assinatura.decode("ascii").strip(), validate=True)
        if len(bruta) != 64:
            raise ValueError
        chave.verify(bruta, dados)
    except (InvalidSignature, ValueError, UnicodeDecodeError) as erro:
        raise ValueError(f"Assinatura Ed25519 inválida: {nome}.") from erro


def conferir_artefatos(
    versao: str, arquivos: Mapping[str, bytes], chave_publica_b64: str
) -> None:
    """Confere manifesto, hashes, versão do pacote e assinaturas da release."""
    zip_nome = f"MainERP-{versao}.zip"
    pyz_nome = f"MainERP-Instalador-{versao}.pyz"
    ausentes = sorted(artefatos_esperados(versao) - set(arquivos))
    if ausentes:
        raise ValueError(f"Artefatos ausentes: {', '.join(ausentes)}.")

    try:
        manifesto = json.loads(arquivos["version.json"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise ValueError("version.json inválido.") from erro
    if not isinstance(manifesto, dict):
        raise ValueError("version.json inválido.")
    if manifesto.get("version") != versao:
        raise ValueError(
            f"version.json indica {manifesto.get('version')!r}, e não {versao}."
        )
    if manifesto.get("url") != zip_nome:
        raise ValueError(f"version.json aponta para {manifesto.get('url')!r}.")
    if str(manifesto.get("sha256", "")).lower() != _sha256(arquivos[zip_nome]):
        raise ValueError("O SHA-256 do version.json não confere com o ZIP.")

    linha = arquivos["instalador.sha256"].decode("utf-8", "replace").split()
    if len(linha) != 2 or linha[1].lstrip("*") != pyz_nome:
        raise ValueError("instalador.sha256 inválido.")
    if linha[0].lower() != _sha256(arquivos[pyz_nome]):
        raise ValueError("O SHA-256 do instalador.sha256 não confere com o .pyz.")

    try:
        with zipfile.ZipFile(io.BytesIO(arquivos[zip_nome])) as pacote:
            versao_pacote = json.loads(pacote.read("release.json")).get("version")
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as erro:
        raise ValueError("ZIP da release inválido.") from erro
    if versao_pacote != versao:
        raise ValueError(f"O ZIP contém a versão {versao_pacote!r}, e não {versao}.")

    chave = Ed25519PublicKey.from_public_bytes(
        base64.b64decode(chave_publica_b64, validate=True)
    )
    for nome in (zip_nome, pyz_nome):
        _verificar_assinatura(chave, nome, arquivos[nome], arquivos[f"{nome}.sig"])


def _listar_releases(consultar: ConsultarApi) -> list[Mapping[str, Any]]:
    releases: list[Mapping[str, Any]] = []
    pagina = 1
    while True:
        lote = consultar("releases", f"?per_page=100&page={pagina}")
        if not isinstance(lote, list) or not all(isinstance(r, dict) for r in lote):
            raise RuntimeError("Lista de releases inválida na API do GitHub.")
        releases.extend(lote)
        if len(lote) < 100:
            return releases
        pagina += 1


def conferir(
    consultar: ConsultarApi, baixar: Baixar, chave_publica_b64: str
) -> str | None:
    """Confere a latest; devolve a tag conferida ou ``None`` se não houver release."""
    releases = _listar_releases(consultar)
    latest = consultar("releases", "/latest")
    if latest is None:
        if any(
            r.get("draft") is False and r.get("prerelease") is False for r in releases
        ):
            raise RuntimeError(
                "O GitHub não retornou latest, mas há release publicada."
            )
        return None
    if (
        not isinstance(latest, dict)
        or latest.get("draft") is not False
        or latest.get("prerelease") is not False
        or not isinstance(latest.get("tag_name"), str)
    ):
        raise RuntimeError("Dados da release latest inválidos na API do GitHub.")

    tag = latest["tag_name"]
    maior = maior_release_estavel(releases)["tag_name"]
    if chave_versao(tag) != chave_versao(maior):
        raise ValueError(f"A latest é {tag}, mas a maior versão publicada é {maior}.")
    if not criar_release.VERSAO_ESTAVEL.fullmatch(tag[1:]):
        raise ValueError(f"A latest {tag} não segue o formato vMAJOR.MINOR.PATCH.")

    comparacao = consultar("compare", f"/{tag}...main")
    if not isinstance(comparacao, dict) or comparacao.get("status") not in {
        "ahead",
        "identical",
    }:
        raise ValueError(f"A tag {tag} não aponta para um commit da main.")

    versao = tag[1:]
    ativos = latest.get("assets")
    if not isinstance(ativos, list):
        raise RuntimeError("Lista de artefatos inválida na API do GitHub.")
    nomes = {str(ativo.get("name")) for ativo in ativos if isinstance(ativo, dict)}
    esperados = artefatos_esperados(versao)
    if nomes != esperados:
        faltam = sorted(esperados - nomes)
        sobram = sorted(nomes - esperados)
        raise ValueError(
            f"Artefatos da {tag} divergentes. Faltam: {faltam or '-'}; "
            f"inesperados: {sobram or '-'}."
        )
    arquivos = {
        str(ativo["name"]): baixar(str(ativo["browser_download_url"]))
        for ativo in ativos
    }
    conferir_artefatos(versao, arquivos, chave_publica_b64)
    return tag


def _baixar(url: str) -> bytes:
    if not url.startswith("https://github.com/"):
        raise RuntimeError(f"Endereço de artefato inesperado: {url}")
    requisicao = urllib.request.Request(url, headers={"User-Agent": "PLUMA-release"})
    try:
        with urllib.request.urlopen(requisicao, timeout=60) as resposta:
            return resposta.read()
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        raise RuntimeError(f"Não foi possível baixar {url}.") from erro


def main() -> None:
    repositorio = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GH_TOKEN", "")

    def consultar(recurso: str, endpoint: str) -> Any:
        return verificar_release._consultar_api(
            repositorio, token, endpoint, recurso=recurso
        )

    try:
        if not repositorio or not token:
            raise ValueError("GITHUB_REPOSITORY e GH_TOKEN são obrigatórios.")
        tag = conferir(consultar, _baixar, ler_chave_publica())
    except (RuntimeError, ValueError) as erro:
        sys.exit(f"Release com problema: {erro}")
    if tag is None:
        print("Nenhuma release publicada.")
    else:
        print(
            f"Release latest {tag} conferida: maior versão, na main, artefatos íntegros."
        )


if __name__ == "__main__":
    main()
