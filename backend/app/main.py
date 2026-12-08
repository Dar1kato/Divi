import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import cobros, codi, db, sesiones
from .dinero import a_centavos
from .schemas import ClienteIn, ClienteQR, ConfirmarIn

logger = logging.getLogger("divi")



@asynccontextmanager
async def lifespan(app: FastAPI):
    # Mientras el servidor vive, una tarea de fondo expira los cobros que ya vencieron.
    # Sin base de datos configurada (desarrollo sin DATABASE_URL) no hay nada que revisar.
    barrido = asyncio.create_task(cobros.barrido_vencimientos()) if os.environ.get("DATABASE_URL") else None
    yield
    if barrido:
        barrido.cancel()


app = FastAPI(lifespan=lifespan)

# Orígenes de producción por variable de entorno (separados por coma). Además se
# permite localhost y las IP de red local en :5173, para probar el QR desde un
# celular en la misma red durante el desarrollo.
_origenes = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
_REGEX_DEV = (
    r"^http://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+"
    r"|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+):5173$"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origenes or ["http://localhost:5173"],
    allow_origin_regex=_REGEX_DEV,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/salud")
def salud():
    return {"ok": True}


# ---------------------------------------------------------------- sesión / QR


@app.post("/api/sesiones", status_code=201)
def crear_sesion():
    """El operador abre una cuenta nueva. Devuelve el id (para el QR) y su token."""
    sesion = sesiones.crear()
    return {"id": sesion.id, "operador_token": sesion.operador_token}


@app.get("/api/sesiones/{sesion_id}/info")
def info_sesion(sesion_id: str):
    """Público: la página del QR lo usa para saber si todavía se puede registrar."""
    sesion = sesiones.requerir(sesion_id)
    return {"abierta": not sesion.confirmada}


@app.post("/api/sesiones/{sesion_id}/clientes", status_code=201)
async def registrar_desde_qr(sesion_id: str, datos: ClienteQR):
    """Público (QR): un comensal manda sus propios datos."""
    sesion = sesiones.requerir(sesion_id)
    cliente = sesion.agregar(datos.numero, a_centavos(datos.monto), datos.pc_propina, "qr")
    await sesion.difundir()
    return {"cliente": cliente.a_dict()}


# ------------------------------------------------------------------- operador


@app.post("/api/sesiones/{sesion_id}/clientes/manual", status_code=201)
async def agregar_manual(
    sesion_id: str,
    datos: ClienteIn,
    x_operador_token: str | None = Header(default=None),
):
    sesion = sesiones.requerir_operador(sesion_id, x_operador_token)
    cliente = sesion.agregar(datos.numero, a_centavos(datos.monto), datos.pc_propina, "operador")
    await sesion.difundir()
    return {"cliente": cliente.a_dict()}


@app.delete("/api/sesiones/{sesion_id}/clientes/{cliente_id}")
async def eliminar_cliente(
    sesion_id: str,
    cliente_id: str,
    x_operador_token: str | None = Header(default=None),
):
    sesion = sesiones.requerir_operador(sesion_id, x_operador_token)
    sesion.quitar(cliente_id)
    await sesion.difundir()
    return sesion.snapshot()


@app.websocket("/ws/sesiones/{sesion_id}")
async def ws_operador(ws: WebSocket, sesion_id: str, t: str = ""):
    """Tiempo real: manda el estado completo al conectar y en cada cambio."""
    await ws.accept()
    sesion = sesiones.obtener(sesion_id)
    if sesion is None:
        await ws.close(code=4404)
        return
    if not sesiones.token_valido(sesion, t):
        await ws.close(code=4401)
        return

    sesion.suscriptores.add(ws)
    try:
        await ws.send_json(sesion.snapshot())
        while True:
            await ws.receive_text()  # solo mantiene la conexión abierta
    except WebSocketDisconnect:
        pass
    finally:
        sesion.suscriptores.discard(ws)


@app.post("/api/sesiones/{sesion_id}/confirmar")
async def confirmar(
    sesion_id: str,
    datos: ConfirmarIn,
    tareas: BackgroundTasks,
    x_operador_token: str | None = Header(default=None),
):
    """Confirma la cuenta: la guarda en Supabase (cuenta + clientes) en una transacción
    y empieza a cobrar a cada cliente en segundo plano (el avance llega por el WebSocket)."""
    sesion = sesiones.requerir_operador(sesion_id, x_operador_token)

    async with sesion.lock:  # evita doble escritura por doble clic / reintento
        if sesion.confirmada:
            return sesion.snapshot()
        if datos.version != sesion.version:
            raise HTTPException(409, "La lista cambió mientras la revisabas. Revísala de nuevo.")
        if len(sesion.clientes) < sesiones.MIN_CLIENTES:
            raise HTTPException(422, f"Se necesitan al menos {sesiones.MIN_CLIENTES} comensales")

        filas = [
            db.ClienteFila(c.numero, c.monto_centavos, c.pc_propina, c.propina_centavos)
            for c in sesion.clientes.values()
        ]
        try:
            cuenta_id, ids = await run_in_threadpool(db.crear_cuenta, filas)
        except Exception:
            logger.exception("Error al guardar la cuenta en la base de datos")
            raise HTTPException(503, "No se pudo guardar la cuenta. Intenta de nuevo.")
        sesion.cuenta_id = cuenta_id
        for c in sesion.clientes.values():
            c.db_id = ids[c.numero]
        sesion.version += 1
        logger.info("Cuenta %s creada con %s clientes", sesion.cuenta_id, len(filas))

    await sesion.difundir()
    tareas.add_task(cobros.cobrar_cuenta, sesion)
    return sesion.snapshot()


@app.post("/api/sesiones/{sesion_id}/cobros/reintentar")
async def reintentar_cobros(
    sesion_id: str,
    tareas: BackgroundTasks,
    x_operador_token: str | None = Header(default=None),
):
    """Vuelve a cobrar a quienes fallaron o vencieron. Nunca a quien ya pagó o tiene un
    cobro en curso (lo garantiza la base de datos)."""
    sesion = sesiones.requerir_operador(sesion_id, x_operador_token)
    if not sesion.confirmada:
        raise HTTPException(409, "La cuenta aún no está confirmada")
    tareas.add_task(cobros.cobrar_cuenta, sesion)
    return {"ok": True}


@app.post("/api/sesiones/{sesion_id}/cobros/verificar")
async def verificar_cobros(
    sesion_id: str,
    x_operador_token: str | None = Header(default=None),
):
    """Botón «Verificar pagos»: le pregunta a Pey por los cobros que siguen pendientes.
    Es el respaldo por si un webhook no llegó."""
    sesion = sesiones.requerir_operador(sesion_id, x_operador_token)
    if not sesion.confirmada:
        raise HTTPException(409, "La cuenta aún no está confirmada")
    try:
        return await cobros.verificar_pagos(sesion)
    except Exception:
        logger.exception("Error al verificar los pagos de la cuenta %s", sesion.cuenta_id)
        raise HTTPException(503, "No se pudieron verificar los pagos. Intenta de nuevo.")


# ---------------------------------------------------------------- webhook de Pey


@app.post("/api/pey/webhook")
async def webhook_pey(request: Request):
    """Pey avisa aquí cuando alguien paga. Público, pero solo acepta mensajes con la
    firma de Pey (Standard Webhooks). Debe ser idempotente: Pey reintenta si no recibe 2xx.

    Se responde 2xx a todo lo que reintentar no arreglaría (evento de otro tipo, datos
    incompletos, monto menor al cobrado) y 5xx solo si falló algo nuestro, para que Pey
    vuelva a enviarlo.
    """
    cuerpo = await request.body()
    try:
        evento = codi.verificar_webhook(cuerpo, request.headers)
    except codi.WebhookInvalido:
        logger.warning("Webhook de Pey rechazado: firma inválida")
        raise HTTPException(401, "Firma inválida")
    except RuntimeError as e:
        logger.error("No se puede verificar el webhook: %s", e)
        raise HTTPException(503, "Webhook no configurado")

    if evento.get("type") != "codi.pn.payment_received":
        return {"ok": True, "ignorado": str(evento.get("type"))}

    try:
        transaction_id = evento["transactionId"]
        monto_centavos = a_centavos(Decimal(str(evento["amount"])))
        pagado_en = datetime.fromtimestamp(int(evento["datePaid"]), timezone.utc)
    except (KeyError, ValueError, TypeError, InvalidOperation):
        logger.error("Webhook de Pey con datos incompletos: %s", evento)
        return {"ok": True, "ignorado": "datos incompletos"}

    try:
        registrado = await cobros.registrar_pago(transaction_id, pagado_en, monto_centavos)
    except ValueError as e:
        logger.error("Pago ignorado (transactionId %s): %s", transaction_id, e)
        return {"ok": True, "ignorado": "monto menor al cobrado"}
    except Exception:
        logger.exception("Error al registrar el pago %s", transaction_id)
        raise HTTPException(500, "Error al registrar el pago")
    return {"ok": True, "registrado": registrado}


# ------------------------------------------------------------- front compilado
# Si existe el build del front (npm run build -> carpeta dist), el backend lo sirve
# también: una sola app, un solo puerto. En desarrollo (sin dist) no hace nada y el
# front corre aparte con Vite. En Docker la carpeta está en /app/dist.
_DIST = Path(os.environ.get("STATIC_DIR") or Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()

if (_DIST / "index.html").is_file():
    if (_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    # Debe ir al final: lo que no sea /api ni /ws ni un archivo real devuelve
    # index.html, para que rutas como /unirse/<id> las resuelva React Router.
    @app.get("/{ruta:path}", include_in_schema=False)
    def front(ruta: str):
        if ruta.startswith(("api/", "ws/")):
            raise HTTPException(404, "Not Found")
        archivo = (_DIST / ruta).resolve()
        if ruta and archivo.is_file() and _DIST in archivo.parents:
            return FileResponse(archivo)
        return FileResponse(_DIST / "index.html")
