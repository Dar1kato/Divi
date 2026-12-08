"""Funciones de apoyo para las pruebas que usan el fixture `mundo` (ver conftest.py)."""

from app import sesiones


def cuenta(m, *clientes):
    """Abre una sesión, registra clientes [(numero, monto, propina%)] y la confirma."""
    r = m.http.post("/api/sesiones").json()
    sid, h = r["id"], {"X-Operador-Token": r["operador_token"]}
    for numero, monto, pc in clientes:
        assert m.http.post(f"/api/sesiones/{sid}/clientes", json={
            "numero": numero, "numero_confirmacion": numero, "monto": monto, "pc_propina": pc}).status_code == 201
    m.sid, m.h = sid, h
    return m.http.post(f"/api/sesiones/{sid}/confirmar", json={"version": sesiones.obtener(sid).version}, headers=h)


def estados(m):
    return {c.numero: c.estado_pago for c in sesiones.obtener(m.sid).clientes.values()}


def cobro_de(m, cliente_id):
    """El cobro de un cliente (el orden de los cobros no es fijo: se hacen en paralelo)."""
    return next((i, c) for i, c in m.cobros.items() if c["cliente_id"] == cliente_id)
