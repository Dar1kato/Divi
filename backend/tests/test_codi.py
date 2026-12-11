import asyncio
import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone

import httpx
import pytest

from app import codi


def correr(coro):
    return asyncio.run(coro)


@pytest.fixture
def real(monkeypatch):
    """Modo real, pero con un Pey falso (MockTransport): no sale ninguna llamada a internet."""
    monkeypatch.setenv("PEY_MODO", "real")
    monkeypatch.setenv("PEY_API_KEY", "llave-de-prueba")
    monkeypatch.delenv("PEY_BASE_URL", raising=False)
    monkeypatch.delenv("PEY_BANK_ACCOUNT_ID", raising=False)

    class Pey:
        peticiones = []
        respuesta = httpx.Response(200, json={"transactionId": "01TX", "codiId": "12345678901234567890"})

    def handler(request: httpx.Request):
        Pey.peticiones.append(request)
        if isinstance(Pey.respuesta, Exception):
            raise Pey.respuesta
        return Pey.respuesta

    monkeypatch.setattr(codi, "_TRANSPORT", httpx.MockTransport(handler))
    return Pey


def pedir(**kw):
    args = dict(monto_centavos=11000, numero="2221234567", concepto="DiVi cuenta 7", num_ref="7")
    return correr(codi.generar_notificacion_push(**{**args, **kw}))


def test_la_solicitud_cumple_el_contrato_de_pey(real):
    r = pedir(metadata={"cuentaId": 7, "clienteId": 3})
    assert (r.transaction_id, r.codi_id) == ("01TX", "12345678901234567890")

    req = real.peticiones[0]
    assert (req.method, str(req.url)) == ("POST", "https://api.pey.mx/codi/pn")
    assert req.headers["Authorization"] == "Bearer llave-de-prueba"
    assert json.loads(req.content) == {
        "amount": 110.0,  # pesos, no centavos
        "phoneNumber": "2221234567",
        "concept": "DiVi cuenta 7",
        "expiration": 360,
        "numRef": "7",
        "metadata": {"cuentaId": 7, "clienteId": 3},
    }


@pytest.mark.parametrize("centavos,pesos", [(1, 0.01), (100, 1.0), (27555, 275.55), (100_000_000, 1_000_000.0)])
def test_conversion_de_centavos_a_pesos(real, centavos, pesos):
    pedir(monto_centavos=centavos)
    assert json.loads(real.peticiones[0].content)["amount"] == pesos


def test_cuenta_bancaria_y_url_base_son_opcionales(real, monkeypatch):
    pedir()
    assert "bankAccountId" not in json.loads(real.peticiones[0].content)
    monkeypatch.setenv("PEY_BANK_ACCOUNT_ID", "01BANCO")
    monkeypatch.setenv("PEY_BASE_URL", "https://otro.pey.mx/")
    pedir()
    assert json.loads(real.peticiones[1].content)["bankAccountId"] == "01BANCO"
    assert str(real.peticiones[1].url) == "https://otro.pey.mx/codi/pn"


def test_error_400_de_pey(real):
    real.respuesta = httpx.Response(400, json={"error": {
        "message": "phoneNumber must be a 10-digit string", "type": "INVALID_PARAMETER", "requestId": "abc-123"}})
    with pytest.raises(codi.CodiError) as e:
        pedir()
    err = e.value
    assert (err.tipo, err.request_id, err.status, err.incierto) == ("INVALID_PARAMETER", "abc-123", 400, False)
    assert "abc-123" in str(err)  # el requestId queda en cobro.error: es lo que pide soporte
    assert "teléfono" in err.para_operador()


def test_limite_de_llamadas(real):
    real.respuesta = httpx.Response(429, json={"error": {"message": "x", "type": "CALL_LIMIT_REACHED", "requestId": "r"}})
    with pytest.raises(codi.CodiError) as e:
        pedir()
    assert e.value.tipo == "CALL_LIMIT_REACHED" and not e.value.incierto
    assert "límite" in e.value.para_operador()


@pytest.mark.parametrize("status,incierto", [(500, True), (502, True), (503, False)])
def test_errores_5xx_distinguen_si_el_cobro_pudo_crearse(real, status, incierto):
    real.respuesta = httpx.Response(status, text="<html>error</html>")  # ni siquiera es JSON
    with pytest.raises(codi.CodiError) as e:
        pedir()
    assert e.value.incierto is incierto and e.value.tipo == f"HTTP_{status}"


def test_200_sin_transaction_id_es_incierto(real):
    real.respuesta = httpx.Response(200, json={"algo": "raro"})
    with pytest.raises(codi.CodiError) as e:
        pedir()
    assert e.value.incierto is True
    assert "revisa en Pey" in e.value.para_operador()


def test_timeout_es_incierto_pero_no_poder_conectar_no(real):
    real.respuesta = httpx.ReadTimeout("lento")
    with pytest.raises(codi.CodiError) as e:
        pedir()
    assert (e.value.tipo, e.value.incierto) == ("TIMEOUT", True)

    real.respuesta = httpx.ConnectError("sin red")
    with pytest.raises(codi.CodiError) as e:
        pedir()
    assert (e.value.tipo, e.value.incierto) == ("RED", False)


@pytest.mark.parametrize("kw", [
    dict(monto_centavos=0), dict(monto_centavos=100_000_001), dict(numero="123"),
    dict(num_ref="12345678"), dict(num_ref="abc"), dict(expiracion=100),
])
def test_datos_invalidos_ni_siquiera_salen_a_pey(real, kw):
    with pytest.raises(ValueError):
        pedir(**kw)
    assert real.peticiones == []


def test_modo_real_exige_api_key(real, monkeypatch):
    monkeypatch.delenv("PEY_API_KEY")
    with pytest.raises(RuntimeError, match="PEY_API_KEY"):
        pedir()


def test_modo_invalido(monkeypatch):
    monkeypatch.setenv("PEY_MODO", "producción")
    with pytest.raises(RuntimeError, match="PEY_MODO"):
        pedir()


def test_el_modo_por_defecto_es_simulado_y_no_llama_a_pey(monkeypatch):
    monkeypatch.delenv("PEY_MODO", raising=False)

    def explota(request):
        raise AssertionError("el modo simulado no debe llamar a Pey")

    monkeypatch.setattr(codi, "_TRANSPORT", httpx.MockTransport(explota))
    r = pedir()
    assert r.transaction_id.startswith("SIM-") and len(r.codi_id) == 20  # nunca se confunde con uno real


def test_simulacion_de_errores(monkeypatch):
    monkeypatch.setenv("PEY_MODO", "simulado")
    with pytest.raises(codi.CodiError) as e:
        pedir(numero="2220009999")
    assert e.value.tipo == "INVALID_PARAMETER"
    with pytest.raises(codi.CodiError) as e:
        pedir(numero="2220008888")
    assert e.value.tipo == "CALL_LIMIT_REACHED"


# ------------------------------------------------------ consultar transacción


def consultar(tid="01TX"):
    return correr(codi.consultar_transaccion(tid))


def test_consultar_una_transaccion_pendiente(real):
    real.respuesta = httpx.Response(200, json={"id": "01TX", "status": "PENDING", "amount": 110.0})
    t = consultar()
    assert (t.estado, t.monto_centavos, t.pagado_en) == ("PENDING", 11000, None)

    req = real.peticiones[0]
    assert (req.method, str(req.url)) == ("GET", "https://api.pey.mx/transaction/01TX")
    assert req.headers["Authorization"] == "Bearer llave-de-prueba"


def test_consultar_una_transaccion_pagada_usa_el_monto_base_y_la_fecha(real):
    real.respuesta = httpx.Response(200, json={
        "id": "01TX", "status": "PAID", "amount": 112.5,
        "amountBreakdown": {"base": 110.0, "fee": 2.5}, "datePaid": 1790724758})
    t = consultar()
    assert t.estado == "PAID"
    assert t.monto_centavos == 11000  # sin la comisión
    assert t.pagado_en == datetime.fromtimestamp(1790724758, timezone.utc)


def test_consultar_con_errores_de_pey(real):
    real.respuesta = httpx.Response(404, json={"error": {"message": "Transaction not found", "type": "TRANSACTION_NOT_FOUND", "requestId": "r-9"}})
    with pytest.raises(codi.CodiError) as e:
        consultar()
    assert (e.value.tipo, e.value.status, e.value.request_id) == ("TRANSACTION_NOT_FOUND", 404, "r-9")

    real.respuesta = httpx.Response(200, json={"status": "ALGO_NUEVO"})  # un estado que no conocemos
    with pytest.raises(codi.CodiError):
        consultar()

    real.respuesta = httpx.ReadTimeout("lento")
    with pytest.raises(codi.CodiError) as e:
        consultar()
    assert e.value.tipo == "TIMEOUT"


def test_consultar_en_modo_simulado_siempre_esta_pendiente(monkeypatch):
    monkeypatch.setenv("PEY_MODO", "simulado")
    assert consultar().estado == "PENDING"


# --------------------------------------------------------- vigencia y simulador


def test_vigencia_y_pago_simulados_solo_existen_en_modo_simulado(monkeypatch):
    monkeypatch.setenv("PEY_SIMULADO_EXPIRA_EN", "5")
    monkeypatch.setenv("PEY_SIMULADO_PAGA_EN", "2")
    monkeypatch.setenv("PEY_MODO", "simulado")
    assert codi.vigencia_segundos() == 5
    assert codi.simulado_paga_en("2221111111") == 2
    assert codi.simulado_paga_en("2221110000") is None  # los 0000 nunca pagan

    monkeypatch.setenv("PEY_MODO", "real")  # en real esas perillas no hacen nada
    assert codi.vigencia_segundos() == codi.EXPIRACION_MIN
    assert codi.simulado_paga_en("2221111111") is None

    monkeypatch.setenv("PEY_MODO", "simulado")
    monkeypatch.setenv("PEY_SIMULADO_EXPIRA_EN", "basura")
    monkeypatch.delenv("PEY_SIMULADO_PAGA_EN")
    assert codi.vigencia_segundos() == codi.EXPIRACION_MIN  # un valor inválido se ignora
    assert codi.simulado_paga_en("2221111111") is None


# ----------------------------------------------------------- verificar webhook

SECRETO = "whsec_" + base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()


def firmado(cuerpo: bytes, ts=None, msg_id="m1"):
    ts = str(int(time.time()) if ts is None else ts)
    clave = base64.b64decode(SECRETO[6:])
    firma = base64.b64encode(hmac.new(clave, f"{msg_id}.{ts}.".encode() + cuerpo, hashlib.sha256).digest()).decode()
    return {"webhook-id": msg_id, "webhook-timestamp": ts, "webhook-signature": f"v1,{firma}"}


def test_verificar_webhook_devuelve_el_evento(monkeypatch):
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", SECRETO)
    cuerpo = json.dumps({"type": "codi.pn.payment_received", "transactionId": "01TX"}).encode()
    assert codi.verificar_webhook(cuerpo, firmado(cuerpo)) == {"type": "codi.pn.payment_received", "transactionId": "01TX"}
    # los nombres de los encabezados no distinguen mayúsculas
    mayus = {k.title(): v for k, v in firmado(cuerpo).items()}
    assert codi.verificar_webhook(cuerpo, mayus)["transactionId"] == "01TX"


def test_verificar_webhook_rechaza_lo_que_no_es_de_pey(monkeypatch):
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", SECRETO)
    cuerpo = b'{"transactionId":"01TX"}'
    for headers, body in [
        (firmado(cuerpo), b'{"transactionId":"OTRA"}'),  # cuerpo alterado
        (firmado(cuerpo, ts=int(time.time()) - 600), cuerpo),  # más de 5 minutos de antigüedad
        ({}, cuerpo),  # sin encabezados
        (firmado(cuerpo, msg_id="m1") | {"webhook-signature": "v1,AAAA"}, cuerpo),  # firma falsa
        (firmado(b"\xff\xfe"), b"\xff\xfe"),  # ni siquiera es texto
    ]:
        with pytest.raises(codi.WebhookInvalido):
            codi.verificar_webhook(body, headers)


def test_verificar_webhook_exige_un_secreto_valido(monkeypatch):
    for valor in ("", "no-es-un-secreto"):
        monkeypatch.setenv("PEY_WEBHOOK_SECRET", valor)
        with pytest.raises(RuntimeError, match="PEY_WEBHOOK_SECRET"):
            codi.verificar_webhook(b"{}", {})


# ---------------------------------------------------------------- modo demo

REAL = "8331746491"  # un número autorizado para cobros reales
AJENO = "2221234567"


@pytest.fixture
def demo(real, monkeypatch):
    """Modo demo: solo REAL recibe cobros de verdad. (Reutiliza el Pey falso de `real`.)"""
    monkeypatch.setenv("PEY_MODO", "demo")
    monkeypatch.setenv("PEY_NUMEROS_REALES", f" {REAL} , 833-174-6492,basura,123 ")
    return real


def test_en_modo_demo_solo_los_numeros_autorizados_llaman_a_pey(demo):
    r = pedir(numero=AJENO)  # no autorizado: se simula, no sale ninguna llamada
    assert r.transaction_id.startswith("SIM-")
    assert demo.peticiones == []

    r = pedir(numero=REAL)  # autorizado: cobro real
    assert r.transaction_id == "01TX"
    assert len(demo.peticiones) == 1 and json.loads(demo.peticiones[0].content)["phoneNumber"] == REAL


def test_la_lista_de_numeros_reales_se_limpia(demo):
    assert codi.numeros_reales() == {REAL, "8331746492"}  # sin espacios ni guiones; descarta lo inválido


def test_modo_demo_sin_lista_simula_todo(demo, monkeypatch):
    monkeypatch.delenv("PEY_NUMEROS_REALES")
    assert not any(not codi.es_simulado(n) for n in (REAL, AJENO))
    pedir(numero=REAL)
    assert demo.peticiones == []  # ni siquiera el del equipo: sin lista no se cobra nada real


def test_es_simulado_segun_el_modo(monkeypatch):
    monkeypatch.setenv("PEY_NUMEROS_REALES", REAL)
    for modo, esperado in {"simulado": (True, True), "demo": (False, True), "real": (False, False)}.items():
        monkeypatch.setenv("PEY_MODO", modo)
        assert (codi.es_simulado(REAL), codi.es_simulado(AJENO)) == esperado, modo
        assert codi.modo() == modo


def test_las_perillas_del_simulador_no_tocan_los_cobros_reales(demo, monkeypatch):
    monkeypatch.setenv("PEY_SIMULADO_PAGA_EN", "2")
    monkeypatch.setenv("PEY_SIMULADO_EXPIRA_EN", "5")
    assert (codi.vigencia_segundos(AJENO), codi.simulado_paga_en(AJENO)) == (5, 2)
    assert (codi.vigencia_segundos(REAL), codi.simulado_paga_en(REAL)) == (codi.EXPIRACION_MIN, None)


def test_un_cobro_simulado_nunca_se_consulta_en_pey(demo):
    assert consultar("SIM-ABC123").estado == "PENDING"
    assert demo.peticiones == []  # no hubo llamada: ese id no existe en Pey
    demo.respuesta = httpx.Response(200, json={"id": "01TX", "status": "PENDING", "amount": 1.0})
    consultar("01TX")  # uno real sí se consulta
    assert len(demo.peticiones) == 1
