"""El cobro en segundo plano, con Pey y la base de datos simulados (sin red ni Postgres)."""

import asyncio
import itertools
import threading

import pytest
from fastapi.testclient import TestClient

from app import cobros, codi, db, sesiones
from app.main import app


class Mundo:
    """Un Pey y una base de datos falsos que se comportan como los reales, y guardan lo ocurrido."""

    def __init__(self):
        self.estado = {}  # cliente_id -> estado_pago en la "base de datos"
        self.total = {}  # cliente_id -> monto + propina
        self.cobros = {}  # cobro_id -> dict
        self.ids = itertools.count(1)
        self.candado = threading.Lock()  # los cobros corren en hilos distintos
        self.llamadas = []  # llamadas a Pey: (numero, monto_centavos, metadata)
        self.fallar_guardado = False
        self.activas = self.max_activas = 0


@pytest.fixture
def mundo(monkeypatch):
    sesiones._SESIONES.clear()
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
            m.cobros[cobro_id] = dict(cliente_id=cliente_id, concepto=concepto, num_ref=num_ref)
        return db.CobroIniciado(cobro_id, cliente_id, m.total[cliente_id])

    def marcar_cobro_enviado(cobro_id, tid, codi_id, expira_en):
        if m.fallar_guardado:
            raise RuntimeError("se cayó la base")
        m.estado[m.cobros[cobro_id]["cliente_id"]] = "cobro_enviado"
        m.cobros[cobro_id].update(tid=tid, expira_en=expira_en)

    def marcar_cobro_error(cobro_id, error):
        m.estado[m.cobros[cobro_id]["cliente_id"]] = "error"
        m.cobros[cobro_id]["error"] = error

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

    monkeypatch.setattr(db, "crear_cuenta", crear_cuenta)
    monkeypatch.setattr(db, "iniciar_cobro", iniciar_cobro)
    monkeypatch.setattr(db, "marcar_cobro_enviado", marcar_cobro_enviado)
    monkeypatch.setattr(db, "marcar_cobro_error", marcar_cobro_error)
    monkeypatch.setattr(codi, "generar_notificacion_push", push)
    m.http = TestClient(app)
    return m


def cuenta(m, *clientes):
    """Abre una sesión, registra clientes [(numero, monto, propina%)] y la confirma."""
    r = m.http.post("/api/sesiones").json()
    sid, h = r["id"], {"X-Operador-Token": r["operador_token"]}
    for numero, monto, pc in clientes:
        assert m.http.post(f"/api/sesiones/{sid}/clientes", json={
            "numero": numero, "numero_confirmacion": numero, "monto": monto, "pc_propina": pc}).status_code == 201
    m.sid, m.h = sid, h
    return m.http.post(f"/api/sesiones/{sid}/confirmar", json={"version": sesiones.obtener(sid).version}, headers=h)


def cobro_de(m, cliente_id):
    """El cobro de un cliente (el orden de los cobros no es fijo: se hacen en paralelo)."""
    return next((i, c) for i, c in m.cobros.items() if c["cliente_id"] == cliente_id)


def estados(m):
    return {c.numero: c.estado_pago for c in sesiones.obtener(m.sid).clientes.values()}


def test_al_confirmar_se_cobra_a_cada_cliente(mundo):
    r = cuenta(mundo, ("2221111111", "100.00", 10), ("2222222222", "50.00", 0))
    assert r.status_code == 200
    assert estados(mundo) == {"2221111111": "cobro_enviado", "2222222222": "cobro_enviado"}

    llamadas = {n: (monto, meta) for n, monto, meta in mundo.llamadas}
    assert llamadas["2221111111"][0] == 11000  # monto + propina, en centavos
    assert llamadas["2222222222"][0] == 5000
    cobro_id, cobro = cobro_de(mundo, 100)
    assert llamadas["2221111111"][1] == {"cuentaId": 42, "clienteId": 100, "cobroId": cobro_id}
    assert cobro["concepto"] == "DiVi cuenta 42" and cobro["num_ref"] == "42"
    assert cobro["tid"] == "TX-2221111111"
    assert all(c.expira_en for c in sesiones.obtener(mundo.sid).clientes.values())


def test_el_avance_llega_por_el_websocket(mundo):
    r = mundo.http.post("/api/sesiones").json()
    sid, h = r["id"], {"X-Operador-Token": r["operador_token"]}
    for n in ("2221111111", "2222222222"):
        mundo.http.post(f"/api/sesiones/{sid}/clientes", json={
            "numero": n, "numero_confirmacion": n, "monto": "10", "pc_propina": 0})
    mundo.sid = sid
    with mundo.http.websocket_connect(f"/ws/sesiones/{sid}?t={h['X-Operador-Token']}") as ws:
        ws.receive_json()  # estado inicial
        mundo.http.post(f"/api/sesiones/{sid}/confirmar", json={"version": 2}, headers=h)
        # 1 aviso de confirmada + 2 por cliente (enviando, cobro_enviado)
        mensajes = [ws.receive_json() for _ in range(5)]
    vistos = {c["estado_pago"] for m in mensajes for c in m["clientes"]}
    assert {"pendiente", "enviando", "cobro_enviado"} <= vistos
    assert all(c["estado_pago"] == "cobro_enviado" for c in mensajes[-1]["clientes"])


def test_el_error_de_un_cliente_no_frena_a_los_demas(mundo):
    cuenta(mundo, ("2221111111", "10", 0), ("2220009999", "10", 0), ("2223333333", "10", 0))
    assert estados(mundo) == {"2221111111": "cobro_enviado", "2220009999": "error", "2223333333": "cobro_enviado"}
    malo = next(c for c in sesiones.obtener(mundo.sid).clientes.values() if c.numero.endswith("9999"))
    assert "teléfono" in malo.error  # mensaje para el operador
    assert "req-1" in cobro_de(mundo, 101)[1]["error"]  # el requestId queda en la base


def test_un_error_inesperado_tampoco_tumba_la_cuenta(mundo):
    cuenta(mundo, ("2221111111", "10", 0), ("2227777777", "10", 0))
    assert estados(mundo) == {"2221111111": "cobro_enviado", "2227777777": "error"}


def test_reintentar_solo_cobra_a_quien_fallo(mundo):
    cuenta(mundo, ("2221111111", "10", 0), ("2220009999", "10", 0))
    assert len(mundo.llamadas) == 2

    r = mundo.http.post(f"/api/sesiones/{mundo.sid}/cobros/reintentar", headers=mundo.h)
    assert r.status_code == 200
    assert [n for n, *_ in mundo.llamadas[2:]] == ["2220009999"]  # al que ya se le envió, no
    assert estados(mundo)["2221111111"] == "cobro_enviado"

    # el teléfono se "arregla" y el reintento sí funciona
    sesiones.obtener(mundo.sid)  # (mismo cliente, misma cuenta)
    for c in sesiones.obtener(mundo.sid).clientes.values():
        if c.numero.endswith("9999"):
            c.numero = "2220001111"
    mundo.http.post(f"/api/sesiones/{mundo.sid}/cobros/reintentar", headers=mundo.h)
    assert estados(mundo) == {"2221111111": "cobro_enviado", "2220001111": "cobro_enviado"}
    assert mundo.estado[101] == "cobro_enviado"


def test_reintentar_dos_veces_seguidas_no_cobra_doble(mundo):
    cuenta(mundo, ("2221111111", "10", 0), ("2222222222", "10", 0))
    for _ in range(3):
        mundo.http.post(f"/api/sesiones/{mundo.sid}/cobros/reintentar", headers=mundo.h)
    assert len(mundo.llamadas) == 2  # un push por cliente, no más


def test_reintentar_exige_token_y_cuenta_confirmada(mundo):
    r = mundo.http.post("/api/sesiones").json()
    h = {"X-Operador-Token": r["operador_token"]}
    assert mundo.http.post(f"/api/sesiones/{r['id']}/cobros/reintentar", headers=h).status_code == 409
    assert mundo.http.post(f"/api/sesiones/{r['id']}/cobros/reintentar").status_code == 401


def test_si_pey_cobra_pero_no_se_puede_guardar_nunca_se_cobra_doble(mundo):
    mundo.fallar_guardado = True
    cuenta(mundo, ("2221111111", "10", 0), ("2222222222", "10", 0))
    cs = sesiones.obtener(mundo.sid).clientes.values()
    assert all(c.estado_pago == "error" and "TX-" in c.error for c in cs)  # el operador ve el transactionId
    assert set(mundo.estado.values()) == {"enviando"}  # la base queda bloqueada para reintentos
    assert len(mundo.llamadas) == 2

    mundo.fallar_guardado = False
    mundo.http.post(f"/api/sesiones/{mundo.sid}/cobros/reintentar", headers=mundo.h)
    assert len(mundo.llamadas) == 2  # no se vuelve a llamar a Pey


def test_pocas_llamadas_a_pey_a_la_vez(mundo):
    cuenta(mundo, *[(f"22211100{i:02d}", "10", 0) for i in range(10)])
    assert len(mundo.llamadas) == 10
    assert 1 < mundo.max_activas <= cobros.CONCURRENCIA
