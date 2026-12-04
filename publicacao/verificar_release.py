"""Verifica se a tag pode ser publicada como a release mais recente."""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

from instalador import criar_release


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def _consultar_api(
    repositorio: str, token: str, endpoint: str, recurso: str = "releases"
):
    requisicao = urllib.request.Request(
        f"https://api.github.com/repos/{repositorio}/{recurso}{endpoint}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Cache-Control": "no-cache",
            "User-Agent": "PLUMA-release",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.build_opener(_SemRedirecionamento()).open(
            requisicao, timeout=30
        ) as resposta:
            dados = json.load(resposta)
    except urllib.error.HTTPError as erro:
        if erro.code == 404 and recurso == "releases" and endpoint == "/latest":
            return None
        raise RuntimeError(f"Consulta ao GitHub falhou: HTTP {erro.code}.") from erro
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        raise RuntimeError("Não foi possível consultar a API do GitHub.") from erro
    except (json.JSONDecodeError, UnicodeDecodeError) as erro:
        raise RuntimeError("Resposta inválida da API do GitHub.") from erro
    if dados is None:
        raise RuntimeError("Resposta inválida da API do GitHub.")
    return dados


def _confirmar_primeira_release(repositorio: str, token: str) -> None:
    pagina = 1
    while True:
        releases = _consultar_api(repositorio, token, f"?per_page=100&page={pagina}")
        if not isinstance(releases, list):
            raise RuntimeError("Lista de releases inválida na API do GitHub.")
        for release in releases:
            if not isinstance(release, dict) or not (
                isinstance(release.get("draft"), bool)
                and isinstance(release.get("prerelease"), bool)
            ):
                raise RuntimeError("Lista de releases inválida na API do GitHub.")
            if not release["draft"] and not release["prerelease"]:
                raise RuntimeError(
                    "O GitHub não retornou latest, mas há uma release publicada."
                )
        if len(releases) < 100:
            return
        pagina += 1


def ultima_release(repositorio: str, token: str) -> str | None:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repositorio) or any(
        parte in {".", ".."} for parte in repositorio.split("/")
    ):
        raise ValueError("GITHUB_REPOSITORY ausente ou inválido.")
    if not token or any(not 33 <= ord(caractere) <= 126 for caractere in token):
        raise ValueError("GH_TOKEN ausente ou inválido.")

    release = _consultar_api(repositorio, token, "/latest")
    if release is None:
        _confirmar_primeira_release(repositorio, token)
        return None
    if (
        not isinstance(release, dict)
        or release.get("draft") is not False
        or release.get("prerelease") is not False
        or not isinstance(release.get("tag_name"), str)
    ):
        raise RuntimeError("Dados da release latest inválidos na API do GitHub.")
    return release["tag_name"]


def verificar_versao_superior(tag: str, tag_anterior: str) -> None:
    if not tag.startswith("v") or not criar_release.VERSAO_ESTAVEL.fullmatch(tag[1:]):
        raise ValueError(f"Tag candidata inválida: {tag!r}.")
    if not tag_anterior.startswith("v") or not (
        criar_release.VERSAO_ESTAVEL.fullmatch(tag_anterior[1:])
        or re.fullmatch(r"[0-9]+\.[0-9]+", tag_anterior[1:])
    ):
        raise ValueError(f"Tag da release latest não reconhecida: {tag_anterior!r}.")
    candidata = tuple(map(int, tag[1:].split(".")))
    anterior = tuple(map(int, tag_anterior[1:].split(".")))
    if candidata <= anterior:
        raise ValueError(
            f"A tag {tag} deve ser superior à release latest {tag_anterior}."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="tag da release a publicar")
    args = parser.parse_args()
    criar_release.verificar_tag(args.tag)
    try:
        anterior = ultima_release(
            os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
        )
        if anterior is not None:
            verificar_versao_superior(args.tag, anterior)
    except (RuntimeError, ValueError) as erro:
        sys.exit(f"Publicação recusada: {erro}")
    if anterior is None:
        print(f"Tag {args.tag} válida para a primeira release publicada.")
    else:
        print(f"Tag {args.tag} é superior à release latest {anterior}.")


if __name__ == "__main__":
    main()
