import sqlite3
from datetime import date, datetime, timedelta, timezone

from mainerp.data import database  # noqa: F401


def test_adaptadores_sqlite_preservam_formato_iso_legado():
    data = date(2026, 11, 20)
    data_hora = datetime(
        2026,
        11,
        20,
        13,
        14,
        15,
        123456,
        tzinfo=timezone(timedelta(hours=-3)),
    )
    with sqlite3.connect(":memory:") as conexao:
        conexao.execute("CREATE TABLE registros (data TEXT, data_hora TEXT)")
        conexao.execute(
            "INSERT INTO registros VALUES (?, ?)",
            (data, data_hora),
        )

        assert conexao.execute("SELECT data, data_hora FROM registros").fetchone() == (
            "2026-11-20",
            "2026-11-20 13:14:15.123456-03:00",
        )
