"""Abre as consultas no navegador, com um banco de teste.

    $env:MAINERP_DATA = "<pasta do banco fictício>"
    python -m mainerp.web

Sem ``MAINERP_DATA`` não abre, para nunca usar o banco da loja por engano.
"""

import os
import sys
from pathlib import Path

from waitress import serve

from mainerp.core.config import obter_config
from mainerp.data.database import obter_database
from mainerp.web.servidor import ENDERECO, PORTA, criar_app


def main() -> None:
    if not os.environ.get("MAINERP_DATA"):
        sys.exit("Defina MAINERP_DATA com a pasta do banco de teste.")
    banco = Path(obter_config().obter_caminho_banco())
    if not banco.is_file():
        sys.exit(f"Banco não encontrado: {banco}")
    obter_database()  # confere o banco antes de atender
    print(f"Consultas em http://{ENDERECO}:{PORTA} (Ctrl+C encerra)", flush=True)
    serve(criar_app(), host=ENDERECO, port=PORTA)


if __name__ == "__main__":
    main()
