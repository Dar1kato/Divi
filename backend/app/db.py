"""Escritura a Supabase (Postgres) con conexión directa.

Se usa psycopg y no supabase-py porque (1) las tablas tienen RLS sin políticas,
así que la clave pública no puede escribir, y (2) cuenta + clientes deben
guardarse en UNA sola transacción (RNF-02): o se guarda todo o nada.
"""

import os
from dataclasses import dataclass
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class ClienteFila:
    numero: str
    monto_centavos: int
    propina_centavos: int


def _conectar() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Falta DATABASE_URL en el .env")
    # prepare_threshold=None: compatible con el pooler de Supabase (pgbouncer).
    return psycopg.connect(url, prepare_threshold=None)


def crear_cuenta(clientes: list[ClienteFila], propina_pct: int) -> int:
    """Inserta la cuenta (ya en estado 'cobrando') y todos sus clientes de forma
    atómica. Devuelve el id de la cuenta."""
    # El `with` de la conexión hace commit al salir bien y rollback si hay error.
    with _conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "insert into public.cuenta (estado, propina_pct) "
                "values ('cobrando', %s) returning id",
                (propina_pct,),
            )
            cuenta_id = cur.fetchone()[0]
            cur.executemany(
                "insert into public.cliente "
                "(cuenta_id, numero, monto_centavos, propina_centavos) "
                "values (%s, %s, %s, %s)",
                [
                    (cuenta_id, c.numero, c.monto_centavos, c.propina_centavos)
                    for c in clientes
                ],
            )
    return cuenta_id
