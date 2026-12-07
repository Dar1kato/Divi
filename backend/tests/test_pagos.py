"""Pagos: webhook de Pey, consulta de respaldo, vencimientos y pago simulado.

Todo con Pey y la base de datos simulados (fixture `mundo`, ver conftest.py). Las
firmas del webhook se calculan aquí a mano, siguiendo la especificación Standard
Webhooks, para no depender de la misma librería que usa la app.
"""

import asyncio
import base64
import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient

from app import cobros, codi, sesiones
from app.main import app

from .helpers import cuenta, estados

SECRETO = "whsec_" + base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()
DOS = (("2221111111", "100.00", 10), ("2222222222", "50.00", 0))  # deben $110.00 y $50.00


@pytest.fixture(autouse=True)
def secreto(monkeypatch):
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", SECRETO)


def firmar(evento, msg_id="msg_1", ts=None):
    cuerpo = json.dumps(evento).encode()
    ts = str(int(time.time()) if ts is None else ts)
    clave = base64.b64decode(SECRETO[len("whsec_"):])
    firma = base64.b64encode(hmac.new(clave, f"{msg_id}.{ts}.".encode() + cuerpo, hashlib.sha256).digest()).decode()
    return cuerpo, {"webhook-id": msg_id, "webhook-timestamp": ts, "webhook-signature": f"v1,{firma}",
                    "content-type": "application/json"}


def pago(tid, monto=110.0, **extra):
    return {"type": "codi.pn.payment_received", "transactionId": tid, "amount": monto, "apiKeyId": "k",
            "concept": "DiVi cuenta 42", "numRef": "42", "datePaid": int(time.time()), "metadata": {}, **extra}


def enviar(m, evento, **kw):
    cuerpo, headers = firmar(evento, **kw)
    return m.http.post("/api/pey/webhook", content=cuerpo, headers=headers)


# ------------------------------------------------------------------- webhook


def test_el_webhook_marca_pagado_y_avisa_en_vivo(mundo):
    cuenta(mundo, *DOS)
    token = mundo.h["X-Operador-Token"]
    with mundo.http.websocket_connect(f"/ws/sesiones/{mundo.sid}?t={token}") as ws:
        ws.receive_json()  # estado actual

        r = enviar(mundo, pago("TX-2221111111", 110.0))
        assert (r.status_code, r.json()) == (200, {"ok": True, "registrado": True})
        snap = ws.receive_json()
        assert {c["numero"]: c["estado_pago"] for c in snap["clientes"]} == {
            "2221111111": "pagado", "2222222222": "cobro_enviado"}
        assert snap["cuenta_cerrada"] is False

        enviar(mundo, pago("TX-2222222222", 50.0), msg_id="msg_2")
        assert ws.receive_json()["cuenta_cerrada"] is True  # pagaron todos
    assert estados(mundo) == {"2221111111": "pagado", "2222222222": "pagado"}


def test_un_webhook_repetido_no_cambia_nada(mundo):
    cuenta(mundo, *DOS)
    assert enviar(mundo, pago("TX-2221111111")).json()["registrado"] is True
    r = enviar(mundo, pago("TX-2221111111"))  # Pey reintenta: mismo evento
    assert (r.status_code, r.json()["registrado"]) == (200, False)


@pytest.mark.parametrize("que", ["firma_mala", "cuerpo_alterado", "sin_headers", "timestamp_viejo"])
def test_sin_firma_valida_no_se_acepta_nada(mundo, que):
    cuenta(mundo, *DOS)
    cuerpo, headers = firmar(pago("TX-2221111111"), ts=int(time.time()) - 3600 if que == "timestamp_viejo" else None)
    if que == "firma_mala":
        headers["webhook-signature"] = "v1,AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    if que == "cuerpo_alterado":
        cuerpo = cuerpo.replace(b"110.0", b"1.0")
    if que == "sin_headers":
        headers = {"content-type": "application/json"}
    assert mundo.http.post("/api/pey/webhook", content=cuerpo, headers=headers).status_code == 401
    assert estados(mundo)["2221111111"] == "cobro_enviado"  # nadie quedó pagado


def test_sin_secreto_configurado_se_rechaza_todo(mundo, monkeypatch):
    monkeypatch.delenv("PEY_WEBHOOK_SECRET")
    cuenta(mundo, *DOS)
    assert enviar(mundo, pago("TX-2221111111")).status_code == 503
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", "no-es-whsec")
    assert enviar(mundo, pago("TX-2221111111")).status_code == 503


def test_lo_que_no_se_arregla_reintentando_recibe_200_y_no_cambia_nada(mundo):
    cuenta(mundo, *DOS)
    casos = {
        "otro tipo de evento": {**pago("TX-2221111111"), "type": "codi.qr.payment_received"},
        "datos incompletos": {"type": "codi.pn.payment_received", "transactionId": "TX-2221111111"},
        "monto menor al cobrado": pago("TX-2221111111", 109.99),
        "transactionId desconocido": pago("NO-EXISTE"),
    }
    for nombre, evento in casos.items():
        r = enviar(mundo, evento)
        assert r.status_code == 200, nombre
        assert r.json().get("registrado") in (None, False), nombre
    assert estados(mundo)["2221111111"] == "cobro_enviado"


def test_un_monto_mayor_se_acepta_por_si_pey_suma_comision(mundo):
    cuenta(mundo, *DOS)
    assert enviar(mundo, pago("TX-2221111111", 112.5)).json()["registrado"] is True
    assert estados(mundo)["2221111111"] == "pagado"


def test_si_falla_nuestra_base_se_responde_500_para_que_pey_reintente(mundo):
    cuenta(mundo, *DOS)
    mundo.fallar_pagos = True
    assert enviar(mundo, pago("TX-2221111111")).status_code == 500
    mundo.fallar_pagos = False
    assert enviar(mundo, pago("TX-2221111111")).json()["registrado"] is True  # el reintento sí entra


# ------------------------------------------------------------ verificar pagos


def test_verificar_pagos_encuentra_lo_que_el_webhook_no_trajo(mundo):
    cuenta(mundo, *DOS)
    mundo.pagadas["TX-2221111111"] = (11000, None)  # Pey dice PAID, pero el webhook se perdió
    r = mundo.http.post(f"/api/sesiones/{mundo.sid}/cobros/verificar", headers=mundo.h)
    assert r.json() == {"revisados": 2, "pagados": 1, "errores": 0}
    assert estados(mundo) == {"2221111111": "pagado", "2222222222": "cobro_enviado"}

    mundo.fallar_consulta = codi.CodiError("x", tipo="CALL_LIMIT_REACHED", status=429)
    r = mundo.http.post(f"/api/sesiones/{mundo.sid}/cobros/verificar", headers=mundo.h)
    assert r.json() == {"revisados": 1, "pagados": 0, "errores": 1}


def test_verificar_exige_token_y_cuenta_confirmada(mundo):
    r = mundo.http.post("/api/sesiones").json()
    h = {"X-Operador-Token": r["operador_token"]}
    assert mundo.http.post(f"/api/sesiones/{r['id']}/cobros/verificar", headers=h).status_code == 409
    assert mundo.http.post(f"/api/sesiones/{r['id']}/cobros/verificar").status_code == 401


# -------------------------------------------------------------- vencimientos


@pytest.fixture
def vencidos(mundo, monkeypatch):
    """Cobros que nacen ya vencidos (vigencia de 0 segundos; solo existe en modo simulado)."""
    monkeypatch.setenv("PEY_SIMULADO_EXPIRA_EN", "0")
    cuenta(mundo, *DOS)
    assert estados(mundo) == {"2221111111": "cobro_enviado", "2222222222": "cobro_enviado"}
    return mundo


def test_un_cobro_vencido_sin_pago_pasa_a_expirado(vencidos):
    assert asyncio.run(cobros.expirar_vencidos()) == 2
    assert estados(vencidos) == {"2221111111": "expirado", "2222222222": "expirado"}
    assert all("Venció" in c.error for c in sesiones.obtener(vencidos.sid).clientes.values())
    assert asyncio.run(cobros.expirar_vencidos()) == 0  # ya no hay más

    # un expirado se puede volver a cobrar
    vencidos.http.post(f"/api/sesiones/{vencidos.sid}/cobros/reintentar", headers=vencidos.h)
    assert len(vencidos.llamadas) == 4


def test_antes_de_expirar_se_le_pregunta_a_pey_si_no_pago(vencidos):
    vencidos.pagadas["TX-2221111111"] = (11000, None)  # pagó, pero el webhook no llegó
    assert asyncio.run(cobros.expirar_vencidos()) == 1
    assert estados(vencidos) == {"2221111111": "pagado", "2222222222": "expirado"}


def test_si_no_se_puede_consultar_a_pey_no_se_expira_a_ciegas(vencidos):
    vencidos.fallar_consulta = codi.CodiError("sin red", tipo="RED")
    assert asyncio.run(cobros.expirar_vencidos()) == 0
    assert set(estados(vencidos).values()) == {"cobro_enviado"}
    assert len(vencidos.consultas) == 2  # intentó con los dos

    vencidos.consultas.clear()
    vencidos.fallar_consulta = codi.CodiError("limite", tipo="CALL_LIMIT_REACHED", status=429)
    assert asyncio.run(cobros.expirar_vencidos()) == 0
    assert len(vencidos.consultas) == 1  # con el límite alcanzado no insiste


def test_un_pago_tardio_se_acepta_aunque_ya_se_haya_marcado_expirado(vencidos):
    asyncio.run(cobros.expirar_vencidos())
    assert enviar(vencidos, pago("TX-2221111111")).json()["registrado"] is True
    assert estados(vencidos)["2221111111"] == "pagado"


def test_el_barrido_de_fondo_expira_solo(vencidos, monkeypatch):
    monkeypatch.setattr(cobros, "INTERVALO_BARRIDO", 0.01)

    async def correr():
        tarea = asyncio.create_task(cobros.barrido_vencimientos())
        await asyncio.sleep(0.2)
        tarea.cancel()

    asyncio.run(correr())
    assert set(estados(vencidos).values()) == {"expirado"}


# ------------------------------------------------------------- pago simulado


def test_el_simulador_puede_pagar_solo(mundo, monkeypatch):
    monkeypatch.setenv("PEY_SIMULADO_PAGA_EN", "0.05")
    with TestClient(app) as http:  # con `with` el servidor sigue vivo entre peticiones
        mundo.http = http
        cuenta(mundo, ("2221111111", "10", 0), ("2222220000", "10", 0), ("2223333333", "10", 0))
        for _ in range(40):
            time.sleep(0.05)
            if estados(mundo)["2221111111"] == "pagado" and estados(mundo)["2223333333"] == "pagado":
                break
    assert estados(mundo) == {"2221111111": "pagado", "2222220000": "cobro_enviado", "2223333333": "pagado"}
    assert sesiones.obtener(mundo.sid).cuenta_cerrada is False  # falta el que termina en 0000


def test_sin_configurar_el_simulador_nadie_paga_solo(mundo):
    cuenta(mundo, *DOS)
    time.sleep(0.2)
    assert set(estados(mundo).values()) == {"cobro_enviado"}
