"""Cliente de la API de Pey (CoDi): pedir cobros push, consultar su estado y verificar webhooks.

Tres modos, según PEY_MODO en el .env:
  - "simulado" (por defecto): NO llama a Pey ni cobra nada. Para desarrollar y
    hacer demos. Un teléfono que termine en 9999 simula un error de Pey, y uno
    que termine en 8888 simula el límite de llamadas. Además:
      PEY_SIMULADO_PAGA_EN=<segundos>   los cobros se "pagan" solos tras ese tiempo
                                        (salvo teléfonos que terminen en 0000)
      PEY_SIMULADO_EXPIRA_EN=<segundos> vigencia corta, para probar vencimientos
  - "demo": para una demo PÚBLICA con CoDi en vivo. Solo los teléfonos de
    PEY_NUMEROS_REALES reciben cobros reales de Pey; a todos los demás se les
    simula el cobro. Así nadie puede usar la demo para mandar cobros a números ajenos.
  - "real": llama a Pey con PEY_API_KEY para TODOS los números. ¡Cobra de verdad!
    Es el modo del producto final; prueba primero con $0.01.

Otras variables: PEY_BASE_URL (por defecto https://api.pey.mx), PEY_WEBHOOK_SECRET
(el whsec_... que da el portal de Pey) y, opcional, PEY_BANK_ACCOUNT_ID.
"""

import asyncio
import logging
import os
import random
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import httpx
from dotenv import load_dotenv
from standardwebhooks.webhooks import Webhook, WebhookVerificationError

from .dinero import MAX_COBRO_CENTAVOS, a_centavos

logger = logging.getLogger("divi")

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


@dataclass(frozen=True)
class TransaccionPey:
    estado: str  # "PENDING" | "PAID"
    monto_centavos: int | None  # solo si Pey lo informó
    pagado_en: datetime | None  # solo si ya está pagada


class CodiError(Exception):
    """Pey no aceptó la solicitud (o no pudimos saberlo)."""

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


class WebhookInvalido(Exception):
    """El webhook no trae una firma válida de Pey."""


PREFIJO_SIMULADO = "SIM-"  # los transactionId simulados empiezan así; nunca existen en Pey


def modo() -> str:
    """'simulado', 'demo' o 'real' (PEY_MODO). Lo muestra la pantalla de Cobros."""
    valor = os.environ.get("PEY_MODO", "simulado").strip().lower()
    if valor not in ("real", "simulado", "demo"):
        raise RuntimeError("PEY_MODO debe ser 'simulado', 'demo' o 'real'")
    return valor


_modo = modo  # nombre anterior, por compatibilidad


def numeros_reales() -> frozenset[str]:
    """Teléfonos que reciben cobros reales en modo demo (PEY_NUMEROS_REALES, separados por coma)."""
    crudo = os.environ.get("PEY_NUMEROS_REALES", "")
    return frozenset(n for n in (re.sub(r"\D", "", x) for x in crudo.split(",")) if len(n) == 10)


def es_simulado(numero: str) -> bool:
    """¿A este teléfono se le simula el cobro (en vez de llamar a Pey)?"""
    actual = modo()
    if actual == "simulado":
        return True
    if actual == "demo":
        return numero not in numeros_reales()
    return False


def _segundos(nombre: str) -> float | None:
    try:
        valor = float(os.environ.get(nombre, ""))
    except ValueError:
        return None
    return valor if valor >= 0 else None


def vigencia_segundos(numero: str | None = None) -> float:
    """Cuánto dura un cobro enviado. A los cobros simulados se les puede acortar para
    probar vencimientos; los reales siempre duran lo que dice Pey."""
    simulado = modo() == "simulado" if numero is None else es_simulado(numero)
    if simulado:
        corto = _segundos("PEY_SIMULADO_EXPIRA_EN")
        if corto is not None:
            return corto
    return EXPIRACION_MIN


def simulado_paga_en(numero: str) -> float | None:
    """Segundos tras los que el simulador 'paga' este cobro; None si no lo paga."""
    if not es_simulado(numero) or numero.endswith("0000"):
        return None
    return _segundos("PEY_SIMULADO_PAGA_EN")


# ------------------------------------------------------------------ HTTP


def _credenciales() -> tuple[str, str]:
    api_key = os.environ.get("PEY_API_KEY")
    if not api_key:
        raise RuntimeError("Falta PEY_API_KEY en el .env (o usa PEY_MODO=simulado)")
    return os.environ.get("PEY_BASE_URL", "https://api.pey.mx").rstrip("/"), api_key


async def _llamar(metodo: str, ruta: str, cuerpo: dict | None = None) -> tuple[httpx.Response, dict]:
    """Llama a Pey. Devuelve la respuesta y su JSON (o {} si no es JSON)."""
    base, api_key = _credenciales()
    try:
        async with httpx.AsyncClient(
            transport=_TRANSPORT, timeout=httpx.Timeout(15.0, connect=5.0)
        ) as http:
            r = await http.request(
                metodo,
                f"{base}{ruta}",
                json=cuerpo,
                headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            )
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as e:
        # Nunca llegó a Pey: es seguro reintentar.
        raise CodiError("No se pudo conectar con Pey", tipo="RED") from e
    except httpx.HTTPError as e:
        # Se envió pero no hubo respuesta: Pey pudo haber hecho lo que se le pidió.
        raise CodiError(
            f"Sin respuesta de Pey ({type(e).__name__})", tipo="TIMEOUT", incierto=True
        ) from e

    try:
        datos = r.json()
    except ValueError:
        datos = {}
    return r, datos if isinstance(datos, dict) else {}


def _error_de(r: httpx.Response, datos: dict) -> CodiError:
    error = datos.get("error") if isinstance(datos.get("error"), dict) else {}
    return CodiError(
        error.get("message") or f"Respuesta inesperada de Pey (HTTP {r.status_code})",
        tipo=error.get("type") or f"HTTP_{r.status_code}",
        request_id=error.get("requestId"),
        status=r.status_code,
        # 503 = mantenimiento: seguro que no se creó. Otros 5xx (o un 200 raro): quién sabe.
        incierto=(r.status_code >= 500 and r.status_code != 503) or r.status_code == 200,
    )


# --------------------------------------------------------------- cobros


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

    if es_simulado(numero):
        return await _simular(numero)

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

    r, datos = await _llamar("POST", "/codi/pn", cuerpo)
    if r.status_code == 200 and datos.get("transactionId"):
        return CobroPey(datos["transactionId"], datos.get("codiId"))

    logger.warning("Pey respondió HTTP %s a POST /codi/pn. Cuerpo enviado: %s | Respuesta: %s",
                   r.status_code, cuerpo, r.text[:500])
    raise _error_de(r, datos)


async def consultar_transaccion(transaction_id: str) -> TransaccionPey:
    """GET /transaction/{id}: ¿ya se pagó? Es el respaldo si un webhook no llega."""
    if modo() == "simulado" or transaction_id.startswith(PREFIJO_SIMULADO):
        return TransaccionPey("PENDING", None, None)  # un cobro simulado nunca existe en Pey

    r, datos = await _llamar("GET", f"/transaction/{transaction_id}")
    estado = datos.get("status")
    if r.status_code != 200 or estado not in ("PENDING", "PAID"):
        raise _error_de(r, datos)

    desglose = datos.get("amountBreakdown") if isinstance(datos.get("amountBreakdown"), dict) else {}
    monto = desglose.get("base", datos.get("amount"))  # sin comisiones, si Pey las separa
    pagado = datos.get("datePaid")
    return TransaccionPey(
        estado,
        a_centavos(Decimal(str(monto))) if monto is not None else None,
        datetime.fromtimestamp(int(pagado), timezone.utc) if pagado is not None else None,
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
        PREFIJO_SIMULADO + uuid.uuid4().hex[:22].upper(),
        "".join(random.choices("0123456789", k=20)),
    )


# -------------------------------------------------------------- webhook


def verificar_webhook(cuerpo: bytes, headers) -> dict:
    """Comprueba la firma Standard Webhooks de Pey y devuelve el evento ya interpretado.

    `cuerpo` debe ser el cuerpo CRUDO de la petición (sin parsear): la firma se calcula
    sobre esos bytes exactos. Lanza WebhookInvalido si la firma, el timestamp (más de 5
    minutos de diferencia) o los encabezados no cuadran, y RuntimeError si falta o está
    mal puesto PEY_WEBHOOK_SECRET.
    """
    secreto = os.environ.get("PEY_WEBHOOK_SECRET", "").strip()
    if not secreto:
        raise RuntimeError("Falta PEY_WEBHOOK_SECRET en el .env")
    try:
        webhook = Webhook(secreto)
    except Exception as e:
        raise RuntimeError("PEY_WEBHOOK_SECRET no tiene el formato whsec_...") from e
    try:
        return webhook.verify(cuerpo.decode("utf-8"), {k.lower(): v for k, v in headers.items()})
    except (WebhookVerificationError, UnicodeDecodeError, ValueError) as e:
        raise WebhookInvalido(str(e)) from e
