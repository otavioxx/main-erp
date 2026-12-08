import base64
import hashlib
import io
import json
import zipfile
from collections.abc import Mapping
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from instalador import criar_release
from publicacao import conferir_pacote, conferir_release

VERSAO = criar_release.ler_versao()
TAG = f"v{VERSAO}"
ZIP = f"MainERP-{VERSAO}.zip"
PYZ = f"MainERP-Instalador-{VERSAO}.pyz"


def _chave_publica_b64(chave: Ed25519PrivateKey) -> str:
    bruta = chave.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return base64.b64encode(bruta).decode("ascii")


def _assinar(chave: Ed25519PrivateKey, dados: bytes) -> bytes:
    return base64.b64encode(chave.sign(dados)) + b"\n"


def _com_release_json(zip_dados: bytes, versao: str) -> bytes:
    """Copia o ZIP trocando só a versão do ``release.json``."""
    saida = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(zip_dados)) as origem,
        zipfile.ZipFile(saida, "w") as destino,
    ):
        for nome in origem.namelist():
            dados = origem.read(nome)
            if nome == "release.json":
                info = json.loads(dados)
                info["version"] = versao
                dados = json.dumps(info).encode()
            destino.writestr(nome, dados)
    return saida.getvalue()


def _artefatos(
    chave: Ed25519PrivateKey, pacotes: Mapping[str, bytes]
) -> dict[str, bytes]:
    """Os seis artefatos de uma release, a partir dos pacotes reais do repositório."""
    zip_dados, pyz_dados = pacotes[ZIP], pacotes[PYZ]
    return {
        ZIP: zip_dados,
        f"{ZIP}.sig": _assinar(chave, zip_dados),
        PYZ: pyz_dados,
        f"{PYZ}.sig": _assinar(chave, pyz_dados),
        "instalador.sha256": f"{hashlib.sha256(pyz_dados).hexdigest()}  {PYZ}\n".encode(),
        "version.json": pacotes["version.json"],
    }


def _release(tag: str, *, draft: bool = False, prerelease: bool = False) -> dict:
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease, "assets": []}


class _Api:
    """Simula a API do GitHub e os downloads dos artefatos."""

    def __init__(
        self,
        arquivos: Mapping[str, bytes],
        releases: list[dict] | None = None,
        latest: Any = None,
        status_main: str = "ahead",
    ) -> None:
        self.arquivos = dict(arquivos)
        self.latest = latest if latest is not None else _release(TAG)
        if isinstance(self.latest, dict):
            self.latest["assets"] = [
                {"name": nome, "browser_download_url": f"https://github.com/a/{nome}"}
                for nome in self.arquivos
            ]
        self.releases = (
            releases if releases is not None else [_release("v0.14.0"), self.latest]
        )
        self.status_main = status_main
        self.consultas: list[tuple[str, str]] = []

    def consultar(self, recurso: str, endpoint: str) -> Any:
        self.consultas.append((recurso, endpoint))
        if recurso == "compare":
            return {"status": self.status_main}
        if endpoint == "/latest":
            return self.latest
        return self.releases

    def baixar(self, url: str) -> bytes:
        return self.arquivos[url.rsplit("/", 1)[1]]


@pytest.fixture
def chave() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


def test_release_integra_e_conferida(
    chave: Ed25519PrivateKey, pacotes_release: Mapping[str, bytes]
) -> None:
    api = _Api(_artefatos(chave, pacotes_release))

    tag = conferir_release.conferir(
        api.consultar, api.baixar, _chave_publica_b64(chave)
    )

    assert tag == TAG
    assert ("compare", f"/{TAG}...main") in api.consultas


@pytest.mark.parametrize(
    ("tags", "maior"),
    [
        (["v0.14.0", "v0.15.0", "v0.9.0"], "v0.15.0"),
        (["v0.10", "v0.10.0", "v0.09"], "v0.10.0"),
        (["v0.08", "v0.09", "v0.10"], "v0.10"),
        (["v0.10.10", "v0.10.9"], "v0.10.10"),
    ],
)
def test_maior_release_estavel_compara_numeros(tags: list[str], maior: str) -> None:
    releases = [_release(tag) for tag in tags]

    assert conferir_release.maior_release_estavel(releases)["tag_name"] == maior


def test_maior_release_ignora_rascunhos_e_pre_releases() -> None:
    releases = [
        _release("v0.15.0"),
        _release("v0.16.0", draft=True),
        _release("v0.17.0", prerelease=True),
    ]

    assert conferir_release.maior_release_estavel(releases)["tag_name"] == "v0.15.0"


def test_latest_que_nao_e_a_maior_versao_e_recusada(
    chave: Ed25519PrivateKey, pacotes_release: Mapping[str, bytes]
) -> None:
    api = _Api(
        _artefatos(chave, pacotes_release),
        releases=[_release("v99.0.0"), _release(TAG)],
    )

    with pytest.raises(ValueError, match="maior versão publicada é v99.0.0"):
        conferir_release.conferir(api.consultar, api.baixar, _chave_publica_b64(chave))


@pytest.mark.parametrize("status", ["behind", "diverged"])
def test_tag_fora_da_main_e_recusada(
    chave: Ed25519PrivateKey, pacotes_release: Mapping[str, bytes], status: str
) -> None:
    api = _Api(_artefatos(chave, pacotes_release), status_main=status)

    with pytest.raises(ValueError, match="não aponta para um commit da main"):
        conferir_release.conferir(api.consultar, api.baixar, _chave_publica_b64(chave))


def test_artefato_ausente_e_recusado(
    chave: Ed25519PrivateKey, pacotes_release: Mapping[str, bytes]
) -> None:
    arquivos = _artefatos(chave, pacotes_release)
    del arquivos[f"{ZIP}.sig"]
    api = _Api(arquivos)

    with pytest.raises(ValueError, match="Faltam"):
        conferir_release.conferir(api.consultar, api.baixar, _chave_publica_b64(chave))


def test_assinatura_de_outra_chave_e_recusada(
    chave: Ed25519PrivateKey, pacotes_release: Mapping[str, bytes]
) -> None:
    outra = Ed25519PrivateKey.generate()
    api = _Api(_artefatos(outra, pacotes_release))

    with pytest.raises(ValueError, match="Assinatura Ed25519 inválida"):
        conferir_release.conferir(api.consultar, api.baixar, _chave_publica_b64(chave))


@pytest.mark.parametrize(
    ("alterar", "mensagem"),
    [
        (
            lambda a: a.__setitem__("version.json", b'{"version": "0.14.0"}'),
            "version.json indica",
        ),
        (
            lambda a: a.__setitem__(ZIP, a[ZIP] + b"x"),
            "SHA-256 do version.json",
        ),
        (
            lambda a: a.__setitem__("instalador.sha256", b"0" * 64 + b"  outro.pyz\n"),
            "instalador.sha256 inválido",
        ),
    ],
)
def test_artefatos_divergentes_sao_recusados(
    chave: Ed25519PrivateKey,
    pacotes_release: Mapping[str, bytes],
    alterar: Any,
    mensagem: str,
) -> None:
    arquivos = _artefatos(chave, pacotes_release)
    alterar(arquivos)

    with pytest.raises(ValueError, match=mensagem):
        conferir_release.conferir_artefatos(VERSAO, arquivos, _chave_publica_b64(chave))


def test_zip_com_outra_versao_e_recusado(
    chave: Ed25519PrivateKey, pacotes_release: Mapping[str, bytes]
) -> None:
    arquivos = _artefatos(chave, pacotes_release)
    arquivos[ZIP] = _com_release_json(arquivos[ZIP], "0.9.0")
    arquivos[f"{ZIP}.sig"] = _assinar(chave, arquivos[ZIP])
    manifesto = json.loads(arquivos["version.json"])
    manifesto["sha256"] = hashlib.sha256(arquivos[ZIP]).hexdigest()
    arquivos["version.json"] = json.dumps(manifesto).encode()

    with pytest.raises(ValueError, match="release.json indica '0.9.0'"):
        conferir_release.conferir_artefatos(VERSAO, arquivos, _chave_publica_b64(chave))


def test_icone_incluido_na_main_depois_da_release_nao_e_exigido(
    chave: Ed25519PrivateKey,
    pacotes_release: Mapping[str, bytes],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    arquivos = _artefatos(chave, pacotes_release)
    monkeypatch.setattr(
        criar_release, "ICONES", (*criar_release.ICONES, "icone-novo.svg")
    )

    conferir_release.conferir_artefatos(VERSAO, arquivos, _chave_publica_b64(chave))

    # Ao gerar um pacote novo, a lista do projeto continua sendo exigida.
    with pytest.raises(ValueError, match=r"icone-novo\.svg"):
        conferir_pacote.conferir_zip(arquivos[ZIP], VERSAO)


def _instalador_com(codigo: str) -> bytes:
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as pyz:
        pyz.writestr("instalador/criar_release.py", codigo)
    return saida.getvalue()


def test_icone_da_lista_da_propria_release_e_exigido(
    pacotes_release: Mapping[str, bytes],
) -> None:
    pyz = _instalador_com('ICONES = ("so-na-release.svg",)\nFONTES = ("a.ttf",)\n')
    exigidos = conferir_pacote.icones_e_fontes_do_instalador(pyz, VERSAO)

    assert exigidos == {"so-na-release.svg", "a.ttf"}
    with pytest.raises(ValueError, match=r"so-na-release\.svg"):
        conferir_pacote.conferir_zip(pacotes_release[ZIP], VERSAO, exigidos)


@pytest.mark.parametrize(
    ("codigo", "mensagem"),
    [
        ('ICONES = ("a.svg",)\n', "ausente"),
        ('ICONES = listar()\nFONTES = ("a.ttf",)\n', "não foi possível ler"),
        ("ICONES = (\n", "não foi possível ler"),
    ],
)
def test_instalador_sem_lista_de_icones_valida_e_recusado(
    codigo: str, mensagem: str
) -> None:
    with pytest.raises(ValueError, match=mensagem):
        conferir_pacote.icones_e_fontes_do_instalador(_instalador_com(codigo), VERSAO)


def test_sem_releases_publicadas_nao_ha_o_que_conferir(
    chave: Ed25519PrivateKey,
) -> None:
    api = _Api({}, releases=[_release("v0.1.0", draft=True)])
    api.latest = None

    assert (
        conferir_release.conferir(api.consultar, api.baixar, _chave_publica_b64(chave))
        is None
    )


def test_sem_latest_com_release_publicada_e_recusado(chave: Ed25519PrivateKey) -> None:
    api = _Api({}, releases=[_release(TAG)])
    api.latest = None

    with pytest.raises(RuntimeError, match="não retornou latest"):
        conferir_release.conferir(api.consultar, api.baixar, _chave_publica_b64(chave))


def test_chave_publica_e_lida_do_launcher() -> None:
    chave = conferir_release.ler_chave_publica()

    assert len(base64.b64decode(chave, validate=True)) == 32


def test_main_sem_token_falha_sem_consultar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.setenv("GITHUB_REPOSITORY", "otavioxx/main-erp")

    with pytest.raises(SystemExit, match="GH_TOKEN"):
        conferir_release.main()
