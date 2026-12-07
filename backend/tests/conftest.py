import os
from pathlib import Path

import psycopg
import pytest

SCHEMA = (Path(__file__).resolve().parents[1] / "sql" / "schema.sql").read_text()


@pytest.fixture
def url(monkeypatch):
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Define TEST_DATABASE_URL (Postgres local) para correr estas pruebas")
    if not any(h in url for h in ("localhost", "127.0.0.1", "host=/")):
        pytest.skip("TEST_DATABASE_URL debe apuntar a una base LOCAL: el esquema borra las tablas")
    monkeypatch.setenv("DATABASE_URL", url)
    with psycopg.connect(url, autocommit=True) as c:
        c.execute(SCHEMA)
    return url
