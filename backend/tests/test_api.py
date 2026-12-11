import pytest
from fastapi.testclient import TestClient

from app import cobros, db, sesiones
from app.main import app


@pytest.fixture
def cliente(monkeypatch):
    sesiones._SESIONES.clear()
    guardado = {}

    def falso_crear_cuenta(filas):
        guardado["filas"] = filas
        guardado["llamadas"] = guardado.get("llamadas", 0) + 1
        return 42, {f.numero: 100 + i for i, f in enumerate(filas)}

    async def sin_cobros(sesion):  # estas pruebas no ejercitan el cobro con Pey (ver test_cobros.py)
        pass

    monkeypatch.setattr(db, "crear_cuenta", falso_crear_cuenta)
    monkeypatch.setattr(cobros, "cobrar_cuenta", sin_cobros)
    c = TestClient(app)
    c.guardado = guardado
    return c


def nueva_sesion(c):
    r = c.post("/api/sesiones")
    assert r.status_code == 201
    d = r.json()
    return d["id"], {"X-Operador-Token": d["operador_token"]}


def qr(numero="2221234567", monto="100.50", pc=10, conf=None):
    return {
        "numero": numero,
        "numero_confirmacion": conf or numero,
        "monto": monto,
        "pc_propina": pc,
    }


def test_flujo_completo_qr_a_base_de_datos(cliente):
    sid, h = nueva_sesion(cliente)

    r = cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111", "100.00", 10))
    assert r.status_code == 201
    assert r.json()["cliente"]["total"] == "110.00"
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2222222222", "50.00", 0))

    with cliente.websocket_connect(f"/ws/sesiones/{sid}?t={h['X-Operador-Token']}") as ws:
        snap = ws.receive_json()
        assert len(snap["clientes"]) == 2
        assert snap["totales"] == {"monto": "150.00", "propina": "10.00", "total": "160.00"}

        # tiempo real: un tercer comensal aparece sin que el operador pida nada
        cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2223333333", "20.00", 15))
        snap = ws.receive_json()
        assert len(snap["clientes"]) == 3

        r = cliente.post(f"/api/sesiones/{sid}/confirmar", json={"version": snap["version"]}, headers=h)
        assert r.status_code == 200
        assert r.json()["cuenta_id"] == 42
        assert ws.receive_json()["estado"] == "confirmada"

    filas = cliente.guardado["filas"]
    assert [(f.numero, f.monto_centavos, f.propina_pct, f.propina_centavos) for f in filas] == [
        ("2221111111", 10000, 10, 1000),
        ("2222222222", 5000, 0, 0),
        ("2223333333", 2000, 15, 300),
    ]
    # cada cliente conoce su id en la base de datos y arranca en 'pendiente'
    assert [c.db_id for c in sesiones.obtener(sid).clientes.values()] == [100, 101, 102]
    assert all(c["estado_pago"] == "pendiente" for c in r.json()["clientes"])


def test_confirmar_dos_veces_guarda_una_sola_vez(cliente):
    sid, h = nueva_sesion(cliente)
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111"))
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2222222222"))
    v = cliente.post(f"/api/sesiones/{sid}/clientes/manual", json={"numero": "2223333333", "monto": "1"}, headers=h)
    assert v.status_code == 201
    version = sesiones.obtener(sid).version
    for _ in range(2):
        r = cliente.post(f"/api/sesiones/{sid}/confirmar", json={"version": version}, headers=h)
        assert r.status_code == 200
    assert cliente.guardado["llamadas"] == 1


def test_confirmar_con_lista_desactualizada_da_409(cliente):
    sid, h = nueva_sesion(cliente)
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111"))
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2222222222"))
    version_vieja = sesiones.obtener(sid).version
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2223333333"))
    r = cliente.post(f"/api/sesiones/{sid}/confirmar", json={"version": version_vieja}, headers=h)
    assert r.status_code == 409
    assert "llamadas" not in cliente.guardado


def test_confirmar_necesita_minimo_dos(cliente):
    sid, h = nueva_sesion(cliente)
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr())
    r = cliente.post(f"/api/sesiones/{sid}/confirmar", json={"version": sesiones.obtener(sid).version}, headers=h)
    assert r.status_code == 422


def test_error_de_base_de_datos_no_deja_la_cuenta_confirmada(cliente, monkeypatch):
    sid, h = nueva_sesion(cliente)
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111"))
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2222222222"))

    def falla(*a, **k):
        raise RuntimeError("db caída")

    monkeypatch.setattr(db, "crear_cuenta", falla)
    r = cliente.post(f"/api/sesiones/{sid}/confirmar", json={"version": sesiones.obtener(sid).version}, headers=h)
    assert r.status_code == 503
    assert not sesiones.obtener(sid).confirmada  # se puede reintentar


@pytest.mark.parametrize(
    "cuerpo",
    [
        qr(numero="123", conf="123"),                      # no son 10 dígitos
        qr(conf="9999999999"),                             # confirmación distinta
        qr(monto="0"),                                     # monto 0
        qr(monto="10.555"),                                # 3 decimales
        qr(monto="99999999"),                              # no cabe en int4 de centavos
        qr(pc=100),                                        # propina fuera de rango
        qr(pc=-1),
    ],
)
def test_validaciones_del_qr(cliente, cuerpo):
    sid, _ = nueva_sesion(cliente)
    assert cliente.post(f"/api/sesiones/{sid}/clientes", json=cuerpo).status_code == 422


def test_total_por_comensal_no_puede_pasar_el_tope_de_pey(cliente):
    sid, _ = nueva_sesion(cliente)
    # 999,999.00 + 10% de propina = 1,099,998.90 > 1,000,000
    r = cliente.post(f"/api/sesiones/{sid}/clientes", json=qr(monto="999999.00", pc=10))
    assert r.status_code == 422
    # sin propina, 999,999.00 sí cabe
    assert cliente.post(f"/api/sesiones/{sid}/clientes", json=qr(monto="999999.00", pc=0)).status_code == 201


def test_numero_duplicado_y_limite(cliente):
    sid, _ = nueva_sesion(cliente)
    assert cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111")).status_code == 201
    assert cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111")).status_code == 409
    for i in range(sesiones.MAX_CLIENTES - 1):
        assert cliente.post(f"/api/sesiones/{sid}/clientes", json=qr(f"55{i:08d}")).status_code == 201
    assert cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2229999999")).status_code == 409


def test_el_qr_no_da_acceso_de_operador(cliente):
    sid, h = nueva_sesion(cliente)
    r = cliente.post(f"/api/sesiones/{sid}/clientes", json=qr())
    cid = r.json()["cliente"]["id"]
    # sin token, o con token ajeno
    assert cliente.delete(f"/api/sesiones/{sid}/clientes/{cid}").status_code == 401
    assert cliente.delete(f"/api/sesiones/{sid}/clientes/{cid}", headers={"X-Operador-Token": "x"}).status_code == 401
    assert cliente.post(f"/api/sesiones/{sid}/confirmar", json={"version": 1}).status_code == 401
    # el websocket también exige el token (el id del QR no basta)
    with cliente.websocket_connect(f"/ws/sesiones/{sid}?t={sid}") as ws:
        assert ws.receive()["code"] == 4401
    # con token sí se puede borrar
    assert cliente.delete(f"/api/sesiones/{sid}/clientes/{cid}", headers=h).status_code == 200


def test_no_se_registran_clientes_despues_de_confirmar(cliente):
    sid, h = nueva_sesion(cliente)
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111"))
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2222222222"))
    cliente.post(f"/api/sesiones/{sid}/confirmar", json={"version": sesiones.obtener(sid).version}, headers=h)
    assert cliente.get(f"/api/sesiones/{sid}/info").json() == {"abierta": False}
    assert cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2223333333")).status_code == 409


def test_sesion_inexistente(cliente):
    assert cliente.get("/api/sesiones/nope/info").status_code == 404
    with cliente.websocket_connect("/ws/sesiones/nope?t=x") as ws:
        assert ws.receive()["code"] == 4404


def test_el_snapshot_informa_el_modo_de_pey_y_si_cada_cliente_es_simulado(cliente):
    sid, h = nueva_sesion(cliente)
    cliente.post(f"/api/sesiones/{sid}/clientes", json=qr("2221111111"))
    with cliente.websocket_connect(f"/ws/sesiones/{sid}?t={h['X-Operador-Token']}") as ws:
        snap = ws.receive_json()
    assert snap["modo_pey"] == "simulado"
    assert snap["cuenta_cerrada"] is False
    assert snap["clientes"][0]["simulado"] is False  # se decide al cobrar, no antes


def test_hay_un_tope_de_cuentas_abiertas_a_la_vez(cliente, monkeypatch):
    monkeypatch.setattr(sesiones, "MAX_SESIONES", 3)
    for _ in range(3):
        assert cliente.post("/api/sesiones").status_code == 201
    r = cliente.post("/api/sesiones")
    assert r.status_code == 503 and "muchas cuentas" in r.json()["detail"]
