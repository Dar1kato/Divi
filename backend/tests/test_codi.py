import asyncio
import json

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
    assert r.transaction_id and len(r.codi_id) == 20


def test_simulacion_de_errores(monkeypatch):
    monkeypatch.setenv("PEY_MODO", "simulado")
    with pytest.raises(codi.CodiError) as e:
        pedir(numero="2220009999")
    assert e.value.tipo == "INVALID_PARAMETER"
    with pytest.raises(codi.CodiError) as e:
        pedir(numero="2220008888")
    assert e.value.tipo == "CALL_LIMIT_REACHED"
