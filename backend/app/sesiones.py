"""Sesiones de captura en memoria.

Una sesión es la "mesa abierta" mientras el operador junta los datos (por QR o a
mano), ANTES de guardar nada en la base de datos. Al confirmar, la sesión se
escribe en Supabase y queda marcada con su cuenta_id.

Ojo: vive en la memoria del proceso. Con un solo worker de uvicorn funciona
perfecto; si el servidor se reinicia, las sesiones abiertas se pierden.
"""

import asyncio
import secrets
import time
import uuid
from dataclasses import dataclass, field

from fastapi import HTTPException, WebSocket

from . import codi, dinero

MIN_CLIENTES = 2
MAX_CLIENTES = 20
TTL_SEGUNDOS = 12 * 3600
MAX_SESIONES = 300  # tope de mesas abiertas a la vez: protege la memoria de una demo pública


@dataclass
class ClienteCaptura:
    id: str
    numero: str
    monto_centavos: int
    pc_propina: int
    origen: str  # "qr" | "operador"
    db_id: int | None = None  # id en la tabla cliente, una vez confirmada la cuenta
    estado_pago: str = "pendiente"  # espejo de cliente.estado_pago, para mostrarlo en vivo
    simulado: bool = False  # True si a este cobro se le simuló Pey (modo demo)
    error: str | None = None  # motivo legible si el cobro falló
    expira_en: str | None = None  # ISO 8601: cuándo vence el cobro enviado

    @property
    def propina_centavos(self) -> int:
        return dinero.propina_total(self.monto_centavos, self.pc_propina)

    def a_dict(self) -> dict:
        # Todo el dinero sale como texto calculado aquí: el front solo lo muestra.
        return {
            "id": self.id,
            "numero": self.numero,
            "monto": dinero.a_pesos(self.monto_centavos),
            "propina_pct": self.pc_propina,
            "propina": dinero.a_pesos(self.propina_centavos),
            "total": dinero.a_pesos(self.monto_centavos + self.propina_centavos),
            "origen": self.origen,
            "estado_pago": self.estado_pago,
            "simulado": self.simulado,
            "error": self.error,
            "expira_en": self.expira_en,
        }


@dataclass
class Sesion:
    id: str  # público: va en el QR, solo permite registrarse
    operador_token: str  # secreto: ver la lista, borrar y confirmar
    creada: float = field(default_factory=time.time)
    clientes: dict[str, ClienteCaptura] = field(default_factory=dict)
    version: int = 0
    cuenta_id: int | None = None
    cuenta_cerrada: bool = False  # True cuando todos los clientes ya pagaron
    suscriptores: set[WebSocket] = field(default_factory=set)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def confirmada(self) -> bool:
        return self.cuenta_id is not None

    def agregar(self, numero: str, monto_centavos: int, pc_propina: int, origen: str) -> ClienteCaptura:
        if self.confirmada:
            raise HTTPException(409, "Esta cuenta ya fue confirmada")
        if any(c.numero == numero for c in self.clientes.values()):
            raise HTTPException(409, "Ese número ya está registrado en esta cuenta")
        if len(self.clientes) >= MAX_CLIENTES:
            raise HTTPException(409, f"La cuenta ya tiene el máximo de {MAX_CLIENTES} comensales")
        if monto_centavos + dinero.propina_total(monto_centavos, pc_propina) > dinero.MAX_COBRO_CENTAVOS:
            raise HTTPException(422, "El total a cobrar por comensal no puede pasar de $1,000,000.00")
        cliente = ClienteCaptura(uuid.uuid4().hex[:12], numero, monto_centavos, pc_propina, origen)
        self.clientes[cliente.id] = cliente
        self.version += 1
        return cliente

    def quitar(self, cliente_id: str) -> None:
        if self.confirmada:
            raise HTTPException(409, "Esta cuenta ya fue confirmada")
        if self.clientes.pop(cliente_id, None) is None:
            raise HTTPException(404, "Cliente no encontrado")
        self.version += 1

    def snapshot(self) -> dict:
        cs = list(self.clientes.values())
        monto = sum(c.monto_centavos for c in cs)
        propina = sum(c.propina_centavos for c in cs)
        return {
            "id": self.id,
            "version": self.version,
            "estado": "confirmada" if self.confirmada else "capturando",
            "cuenta_id": self.cuenta_id,
            "cuenta_cerrada": self.cuenta_cerrada,
            "modo_pey": codi.modo(),
            "min_clientes": MIN_CLIENTES,
            "max_clientes": MAX_CLIENTES,
            "clientes": [c.a_dict() for c in cs],
            "totales": {
                "monto": dinero.a_pesos(monto),
                "propina": dinero.a_pesos(propina),
                "total": dinero.a_pesos(monto + propina),
            },
        }

    async def difundir(self) -> None:
        """Manda el estado actual a todas las pantallas del operador conectadas."""
        datos = self.snapshot()
        for ws in list(self.suscriptores):
            try:
                await ws.send_json(datos)
            except Exception:
                self.suscriptores.discard(ws)


_SESIONES: dict[str, Sesion] = {}


def crear() -> Sesion:
    ahora = time.time()
    for sid in [s.id for s in _SESIONES.values() if ahora - s.creada > TTL_SEGUNDOS]:
        _SESIONES.pop(sid, None)
    if len(_SESIONES) >= MAX_SESIONES:
        raise HTTPException(503, "El servidor tiene muchas cuentas abiertas. Intenta en unos minutos.")
    sesion = Sesion(id=secrets.token_urlsafe(9), operador_token=secrets.token_urlsafe(24))
    _SESIONES[sesion.id] = sesion
    return sesion


def obtener(sesion_id: str) -> Sesion | None:
    return _SESIONES.get(sesion_id)


def por_cuenta(cuenta_id: int) -> Sesion | None:
    """La sesión en memoria de una cuenta ya guardada (None si el servidor se reinició)."""
    return next((s for s in _SESIONES.values() if s.cuenta_id == cuenta_id), None)


def requerir(sesion_id: str) -> Sesion:
    sesion = obtener(sesion_id)
    if sesion is None:
        raise HTTPException(404, "La sesión no existe o ya expiró")
    return sesion


def token_valido(sesion: Sesion, token: str | None) -> bool:
    return bool(token) and secrets.compare_digest(token.encode(), sesion.operador_token.encode())


def requerir_operador(sesion_id: str, token: str | None) -> Sesion:
    sesion = requerir(sesion_id)
    if not token_valido(sesion, token):
        raise HTTPException(401, "Token de operador inválido")
    return sesion
