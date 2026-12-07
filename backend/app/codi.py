"""Cliente de la API de Pey para pedir cobros push de CoDi (POST /codi/pn).

Dos modos, según PEY_MODO en el .env:
  - "simulado" (por defecto): NO llama a Pey ni cobra nada. Para desarrollar y
    hacer demos. Un teléfono que termine en 9999 simula un error de Pey, y uno
    que termine en 8888 simula el límite de llamadas.
  - "real": llama a Pey con PEY_API_KEY. ¡Cobra de verdad! Prueba con $0.01.

Otras variables: PEY_BASE_URL (por defecto https://api.pey.mx) y, opcional,
PEY_BANK_ACCOUNT_ID (cuenta que recibe el pago; sin ella, la ligada a tu API key).
"""

import asyncio
import os
import random
import re
import uuid
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import httpx
from dotenv import load_dotenv

from .dinero import MAX_COBRO_CENTAVOS

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

EXPIRACION_MIN = 360  # segundos: mínimo que permite Pey (6 minutos)
_TELEFONO = re.compile(r"^[0-9]{10}$")
_NUM_REF = re.compile(r"^[0-9]{1,7}$")
_TRANSPORT: httpx.AsyncBaseTransport | None = None  # solo para pruebas (MockTransport)

# Mensajes para el operador, por tipo de error de Pey.
_MENSAJES = {
    "CALL_LIMIT_REACHED": "Pey: se alcanzó el límite de llamadas del periodo",
    "INVALID_STATE": "Pey: la API key no tiene CoDi habilitado",
    "INVALID_PARAMETER": "Pey rechazó los datos (teléfono o monto inválido)",
    "INVALID_AMOUNT": "Pey rechazó el monto",
    "SERVICE_UNAVAILABLE": "Pey está en mantenimiento, intenta en unos minutos",
    "INTERNAL_SERVER_ERROR": "Error interno de Pey",
    "RED": "No se pudo conectar con Pey",
}


@dataclass(frozen=True)
class CobroPey:
    transaction_id: str  # llave para correlacionar el webhook
    codi_id: str | None  # folio CoDi de Banxico


class CodiError(Exception):
    """Pey no aceptó el cobro (o no pudimos saberlo)."""

    def __init__(self, mensaje, *, tipo="ERROR", request_id=None, status=None, incierto=False):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.tipo = tipo
        self.request_id = request_id
        self.status = status
        # True si Pey pudo haber creado el cobro aunque no lo sepamos (timeout, error 500).
        self.incierto = incierto

    def __str__(self):  # es lo que se guarda en cobro.error
        texto = f"{self.tipo}: {self.mensaje}"
        if self.request_id:
            texto += f" (requestId {self.request_id})"
        if self.incierto:
            texto += " [resultado incierto: revisa en el portal de Pey antes de reintentar]"
        return texto

    def para_operador(self) -> str:
        texto = _MENSAJES.get(self.tipo, f"Pey rechazó el cobro: {self.mensaje}")
        if self.incierto:
            texto += ". El cobro pudo haberse enviado: revisa en Pey antes de reintentar"
        return texto


def _modo() -> str:
    modo = os.environ.get("PEY_MODO", "simulado").strip().lower()
    if modo not in ("real", "simulado"):
        raise RuntimeError("PEY_MODO debe ser 'real' o 'simulado'")
    return modo


async def generar_notificacion_push(
    monto_centavos: int,
    numero: str,
    concepto: str,
    num_ref: str = "0",
    expiracion: int = EXPIRACION_MIN,
    metadata: dict | None = None,
) -> CobroPey:
    """Pide un cobro push CoDi. Recibe CENTAVOS (Pey lo quiere en pesos: se convierte aquí).

    Devuelve el transactionId/codiId de Pey, o lanza CodiError si no lo aceptó.
    """
    if not 0 < monto_centavos <= MAX_COBRO_CENTAVOS:
        raise ValueError(f"monto_centavos fuera de rango: {monto_centavos}")
    if not _TELEFONO.match(numero):
        raise ValueError("El teléfono debe tener 10 dígitos")
    if not _NUM_REF.match(num_ref):
        raise ValueError("num_ref debe tener de 1 a 7 dígitos")
    if expiracion < EXPIRACION_MIN:
        raise ValueError(f"La expiración mínima de Pey es {EXPIRACION_MIN} segundos")

    if _modo() == "simulado":
        return await _simular(numero)

    api_key = os.environ.get("PEY_API_KEY")
    if not api_key:
        raise RuntimeError("Falta PEY_API_KEY en el .env (o usa PEY_MODO=simulado)")
    base = os.environ.get("PEY_BASE_URL", "https://api.pey.mx").rstrip("/")

    cuerpo = {
        "amount": float(Decimal(monto_centavos) / 100),
        "phoneNumber": numero,
        "concept": concepto,
        "expiration": expiracion,
        "numRef": num_ref,
    }
    if banco := os.environ.get("PEY_BANK_ACCOUNT_ID"):
        cuerpo["bankAccountId"] = banco
    if metadata:
        cuerpo["metadata"] = metadata

    try:
        async with httpx.AsyncClient(
            transport=_TRANSPORT, timeout=httpx.Timeout(15.0, connect=5.0)
        ) as http:
            r = await http.post(
                f"{base}/codi/pn",
                json=cuerpo,
                headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            )
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as e:
        # Nunca llegó a Pey: es seguro reintentar.
        raise CodiError("No se pudo conectar con Pey", tipo="RED") from e
    except httpx.HTTPError as e:
        # Se envió pero no hubo respuesta: Pey pudo haber creado el cobro.
        raise CodiError(
            f"Sin respuesta de Pey ({type(e).__name__})", tipo="TIMEOUT", incierto=True
        ) from e

    try:
        datos = r.json()
    except ValueError:
        datos = {}
    if not isinstance(datos, dict):
        datos = {}

    if r.status_code == 200 and datos.get("transactionId"):
        return CobroPey(datos["transactionId"], datos.get("codiId"))

    error = datos.get("error") if isinstance(datos.get("error"), dict) else {}
    raise CodiError(
        error.get("message") or f"Respuesta inesperada de Pey (HTTP {r.status_code})",
        tipo=error.get("type") or f"HTTP_{r.status_code}",
        request_id=error.get("requestId"),
        status=r.status_code,
        # 503 = mantenimiento: seguro que no se creó. Otros 5xx (o un 200 raro): quién sabe.
        incierto=(r.status_code >= 500 and r.status_code != 503) or r.status_code == 200,
    )


async def _simular(numero: str) -> CobroPey:
    await asyncio.sleep(0.3)  # lo que tardaría la llamada
    if numero.endswith("9999"):
        raise CodiError("Simulación: teléfono inválido", tipo="INVALID_PARAMETER",
                        request_id="simulado", status=400)
    if numero.endswith("8888"):
        raise CodiError("Simulación: límite de llamadas", tipo="CALL_LIMIT_REACHED",
                        request_id="simulado", status=429)
    return CobroPey(
        uuid.uuid4().hex[:26].upper(),
        "".join(random.choices("0123456789", k=20)),
    )
