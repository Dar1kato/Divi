import asyncio
import itertools
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import cobros, codi, db, sesiones
from app.main import app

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


class Mundo:
    """Un Pey y una base de datos falsos que se comportan como los reales y guardan lo ocurrido."""

    def __init__(self):
        self.estado = {}  # cliente_id -> estado_pago en la "base de datos"
        self.total = {}  # cliente_id -> monto + propina
        self.cobros = {}  # cobro_id -> dict (cliente_id, estado, tid, expira_en...)
        self.llamadas = []  # llamadas a Pey: (numero, monto_centavos, metadata)
        self.pagadas = {}  # transactionId -> (monto_centavos, datetime): lo que "Pey" tiene como PAID
        self.fallar_guardado = False  # simula que la base se cae al guardar un cobro enviado
        self.fallar_pagos = False  # ... o al registrar un pago
        self.fallar_consulta = None  # CodiError que lanza la consulta de transacciones
        self.consultas = []
        self.activas = self.max_activas = 0
        self.ids = itertools.count(1)
        self.candado = threading.Lock()  # los cobros corren en hilos distintos


@pytest.fixture
def mundo(monkeypatch):
    sesiones._SESIONES.clear()
    for nombre in ("PEY_SIMULADO_PAGA_EN", "PEY_SIMULADO_EXPIRA_EN"):
        monkeypatch.delenv(nombre, raising=False)
    monkeypatch.setenv("PEY_MODO", "simulado")
    m = Mundo()
    monkeypatch.setattr(cobros, "ESPERA_REINTENTO_DB", 0)

    def crear_cuenta(filas):
        ids = {}
        for i, f in enumerate(filas):
            ids[f.numero] = 100 + i
            m.estado[100 + i] = "pendiente"
            m.total[100 + i] = f.monto_centavos + f.propina_centavos
        return 42, ids

    def iniciar_cobro(cliente_id, concepto, num_ref):
        with m.candado:
            if m.estado[cliente_id] not in ("pendiente", "error", "expirado"):
                return None
            m.estado[cliente_id] = "enviando"
            cobro_id = next(m.ids)
            m.cobros[cobro_id] = dict(cliente_id=cliente_id, concepto=concepto, num_ref=num_ref, estado="enviando")
        return db.CobroIniciado(cobro_id, cliente_id, m.total[cliente_id])

    def marcar_cobro_enviado(cobro_id, tid, codi_id, expira_en):
        if m.fallar_guardado:
            raise RuntimeError("se cayó la base")
        cobro = m.cobros[cobro_id]
        m.estado[cobro["cliente_id"]] = "cobro_enviado"
        cobro.update(estado="enviado", tid=tid, expira_en=expira_en)

    def marcar_cobro_error(cobro_id, error):
        m.estado[m.cobros[cobro_id]["cliente_id"]] = "error"
        m.cobros[cobro_id].update(estado="error", error=error)

    def marcar_cobro_pagado(tid, pagado_en, monto_centavos=None):
        if m.fallar_pagos:
            raise RuntimeError("se cayó la base")
        with m.candado:
            cobro = next((c for c in m.cobros.values() if c.get("tid") == tid), None)
            if cobro is None or cobro["estado"] not in ("enviado", "expirado"):
                return None
            cobrado = m.total[cobro["cliente_id"]]
            if monto_centavos is not None and monto_centavos < cobrado:
                raise ValueError("monto menor")
            cobro.update(estado="pagado", pagado_en=pagado_en)
            m.estado[cobro["cliente_id"]] = "pagado"
            cerrada = all(e == "pagado" for e in m.estado.values())
        return db.PagoRegistrado(cobro["cliente_id"], 42, cerrada)

    def cobros_enviados(cuenta_id=None, vencidos=False):
        ahora = datetime.now(timezone.utc)
        return [
            db.CobroEnviado(i, c["cliente_id"], 42, c["tid"], m.total[c["cliente_id"]])
            for i, c in m.cobros.items()
            if c["estado"] == "enviado" and (not vencidos or c["expira_en"] <= ahora)
        ]

    def marcar_cobro_expirado(cobro_id):
        with m.candado:
            cobro = m.cobros[cobro_id]
            if cobro["estado"] != "enviado":
                return None
            cobro["estado"] = "expirado"
            m.estado[cobro["cliente_id"]] = "expirado"
        return cobro["cliente_id"], 42

    async def push(monto_centavos, numero, concepto, num_ref="0", expiracion=360, metadata=None):
        m.llamadas.append((numero, monto_centavos, metadata))
        m.activas += 1
        m.max_activas = max(m.max_activas, m.activas)
        await asyncio.sleep(0.02)
        m.activas -= 1
        if numero.endswith("9999"):
            raise codi.CodiError("bad phone", tipo="INVALID_PARAMETER", request_id="req-1", status=400)
        if numero.endswith("7777"):
            raise RuntimeError("boom")
        return codi.CobroPey(f"TX-{numero}", "12345678901234567890")

    async def consultar(transaction_id):
        m.consultas.append(transaction_id)
        if m.fallar_consulta:
            raise m.fallar_consulta
        if transaction_id in m.pagadas:
            monto, cuando = m.pagadas[transaction_id]
            return codi.TransaccionPey("PAID", monto, cuando)
        return codi.TransaccionPey("PENDING", None, None)

    for nombre, funcion in dict(
        crear_cuenta=crear_cuenta, iniciar_cobro=iniciar_cobro, marcar_cobro_enviado=marcar_cobro_enviado,
        marcar_cobro_error=marcar_cobro_error, marcar_cobro_pagado=marcar_cobro_pagado,
        cobros_enviados=cobros_enviados, marcar_cobro_expirado=marcar_cobro_expirado,
    ).items():
        monkeypatch.setattr(db, nombre, funcion)
    monkeypatch.setattr(codi, "generar_notificacion_push", push)
    monkeypatch.setattr(codi, "consultar_transaccion", consultar)
    m.http = TestClient(app)
    return m
