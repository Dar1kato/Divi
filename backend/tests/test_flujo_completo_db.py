"""Todo junto: app real + Postgres REAL + Pey simulado. Se salta sin TEST_DATABASE_URL."""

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
