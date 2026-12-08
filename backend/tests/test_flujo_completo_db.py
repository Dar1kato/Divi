"""Todo junto: app real + Postgres REAL + Pey simulado. Se salta sin TEST_DATABASE_URL."""

import base64
import hashlib
import hmac
import json
import time

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import sesiones
from app.main import app


def filas(url, sql):
    with psycopg.connect(url) as c:
        return c.execute(sql).fetchall()


def test_de_la_captura_al_cobro_en_la_base_de_datos(url, monkeypatch):
    monkeypatch.setenv("PEY_MODO", "simulado")
    sesiones._SESIONES.clear()
    http = TestClient(app)

    r = http.post("/api/sesiones").json()
    sid, h = r["id"], {"X-Operador-Token": r["operador_token"]}
    for numero, monto, pc in [("2221111111", "100.00", 10), ("2220009999", "50.00", 0), ("2223333333", "20.00", 15)]:
        http.post(f"/api/sesiones/{sid}/clientes", json={
            "numero": numero, "numero_confirmacion": numero, "monto": monto, "pc_propina": pc})
    assert http.post(f"/api/sesiones/{sid}/confirmar", json={"version": 3}, headers=h).status_code == 200

    assert filas(url, "select numero, estado_pago from cliente order by id") == [
        ("2221111111", "cobro_enviado"), ("2220009999", "error"), ("2223333333", "cobro_enviado")]
    assert filas(url, "select c.numero, o.estado, o.monto_centavos, o.pey_transaction_id is not null, "
                      "o.codi_id is not null, o.expira_en is not null "
                      "from cobro o join cliente c on c.id = o.cliente_id order by c.id") == [
        ("2221111111", "enviado", 11000, True, True, True),
        ("2220009999", "error", 5000, False, False, False),
        ("2223333333", "enviado", 2300, True, True, True)]
    (error,) = filas(url, "select error from cobro where estado = 'error'")[0]
    assert "INVALID_PARAMETER" in error and "simulado" in error  # el motivo y el requestId

    # Reintentar: el que ya se envió no se vuelve a cobrar; el fallido sí se intenta (y vuelve a fallar)
    http.post(f"/api/sesiones/{sid}/cobros/reintentar", headers=h)
    assert filas(url, "select count(*) from cobro") == [(4,)]  # solo un intento nuevo
    assert filas(url, "select count(*) from cobro where estado = 'enviado'") == [(2,)]
    assert filas(url, "select estado from cuenta") == [("cobrando",)]


SECRETO = "whsec_" + base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()


def webhook(http, transaction_id, monto, msg_id):
    """Un webhook de Pey firmado, como el que llegaría de verdad."""
    cuerpo = json.dumps({"type": "codi.pn.payment_received", "transactionId": transaction_id,
                         "amount": monto, "datePaid": int(time.time())}).encode()
    ts = str(int(time.time()))
    firma = base64.b64encode(hmac.new(base64.b64decode(SECRETO[6:]), f"{msg_id}.{ts}.".encode() + cuerpo,
                                      hashlib.sha256).digest()).decode()
    return http.post("/api/pey/webhook", content=cuerpo, headers={
        "webhook-id": msg_id, "webhook-timestamp": ts, "webhook-signature": f"v1,{firma}"})


def test_del_cobro_al_pago_por_webhook_con_cierre_de_cuenta(url, monkeypatch):
    monkeypatch.setenv("PEY_MODO", "simulado")
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", SECRETO)
    monkeypatch.delenv("PEY_SIMULADO_PAGA_EN", raising=False)
    sesiones._SESIONES.clear()
    http = TestClient(app)

    r = http.post("/api/sesiones").json()
    sid, h = r["id"], {"X-Operador-Token": r["operador_token"]}
    for numero, monto in [("2221111111", "100.00"), ("2223333333", "20.00")]:
        http.post(f"/api/sesiones/{sid}/clientes", json={
            "numero": numero, "numero_confirmacion": numero, "monto": monto, "pc_propina": 10})
    http.post(f"/api/sesiones/{sid}/confirmar", json={"version": 2}, headers=h)

    tids = dict(filas(url, "select c.numero, o.pey_transaction_id from cobro o join cliente c on c.id = o.cliente_id"))
    assert webhook(http, tids["2221111111"], 110.0, "m1").json() == {"ok": True, "registrado": True}
    assert webhook(http, tids["2221111111"], 110.0, "m1").json() == {"ok": True, "registrado": False}  # repetido
    assert filas(url, "select estado from cuenta") == [("cobrando",)]  # falta uno

    webhook(http, tids["2223333333"], 22.0, "m2")
    assert filas(url, "select estado, cerrada_en is not null from cuenta") == [("cerrada", True)]
    assert filas(url, "select c.numero, c.estado_pago, o.estado, o.pagado_en is not null "
                      "from cobro o join cliente c on c.id = o.cliente_id order by c.id") == [
        ("2221111111", "pagado", "pagado", True), ("2223333333", "pagado", "pagado", True)]


def test_vencimiento_real_en_la_base(url, monkeypatch):
    import asyncio
    from app import cobros

    monkeypatch.setenv("PEY_MODO", "simulado")
    monkeypatch.setenv("PEY_SIMULADO_EXPIRA_EN", "0")  # nacen vencidos
    monkeypatch.delenv("PEY_SIMULADO_PAGA_EN", raising=False)
    sesiones._SESIONES.clear()
    http = TestClient(app)

    r = http.post("/api/sesiones").json()
    sid, h = r["id"], {"X-Operador-Token": r["operador_token"]}
    for numero in ("2221111111", "2223333333"):
        http.post(f"/api/sesiones/{sid}/clientes", json={
            "numero": numero, "numero_confirmacion": numero, "monto": "10", "pc_propina": 0})
    http.post(f"/api/sesiones/{sid}/confirmar", json={"version": 2}, headers=h)

    assert asyncio.run(cobros.expirar_vencidos()) == 2
    assert filas(url, "select estado_pago from cliente order by id") == [("expirado",), ("expirado",)]
    assert filas(url, "select estado from cobro order by id") == [("expirado",), ("expirado",)]
    assert filas(url, "select estado from cuenta") == [("cobrando",)]  # sigue abierta: se puede reintentar
