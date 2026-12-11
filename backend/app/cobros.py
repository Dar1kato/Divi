"""Cobra a cada cliente de una cuenta confirmada y avisa el avance por el WebSocket.

Por cada cliente:
  1. db.iniciar_cobro      reserva el cobro ANTES de llamar a Pey (evita dobles cobros)
  2. codi.generar_notificacion_push   pide el push a Pey
  3. db.marcar_cobro_enviado / marcar_cobro_error   guarda el resultado
Cada paso se refleja en la pantalla del operador. Los clientes son independientes:
el error de uno no frena a los demás.

Después, el cobro termina de una de tres formas:
  - registrar_pago        Pey avisó (webhook) o lo confirmamos consultándolo -> 'pagado'
  - expirar_vencidos      pasó la hora de vencimiento sin pago -> 'expirado'
  - verificar_pagos       el botón del operador: consulta a Pey los cobros pendientes
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from fastapi.concurrency import run_in_threadpool

from . import codi, db, sesiones
from .sesiones import ClienteCaptura, Sesion

logger = logging.getLogger("divi")

CONCURRENCIA = 4  # llamadas a Pey a la vez (Pey tiene límite de llamadas por periodo)
ESPERA_REINTENTO_DB = 1.0  # segundos entre reintentos al guardar un cobro ya enviado
_REINTENTABLES = ("pendiente", "error", "expirado")  # la base de datos decide la última palabra
INTERVALO_BARRIDO = 30  # segundos entre revisiones de cobros vencidos
_TAREAS: set[asyncio.Task] = set()  # referencias para que Python no descarte tareas en vuelo


async def cobrar_cuenta(sesion: Sesion) -> None:
    """Cobra a todos los clientes que aún no tienen un cobro vivo ni han pagado.

    Es seguro llamarla de nuevo (reintentos): la base de datos impide cobrar dos
    veces a quien ya tiene un cobro en curso o ya pagó.
    """
    if not sesion.confirmada:
        return
    limite = asyncio.Semaphore(CONCURRENCIA)

    async def uno(cliente: ClienteCaptura):
        async with limite:
            await _cobrar_cliente(sesion, cliente)

    pendientes = [
        c for c in sesion.clientes.values()
        if c.db_id is not None and c.estado_pago in _REINTENTABLES
    ]
    await asyncio.gather(*(uno(c) for c in pendientes))


async def _actualizar(sesion: Sesion, c: ClienteCaptura, estado: str, error=None, expira_en=None):
    c.estado_pago = estado
    c.error = error
    c.expira_en = expira_en
    await sesion.difundir()


async def _cobrar_cliente(sesion: Sesion, c: ClienteCaptura) -> None:
    concepto = f"DiVi cuenta {sesion.cuenta_id}"  # Pey no documenta máximo; se mantiene corto
    num_ref = str(sesion.cuenta_id % 10_000_000)  # 1 a 7 dígitos

    try:
        cobro = await run_in_threadpool(db.iniciar_cobro, c.db_id, concepto, num_ref)
    except Exception:
        logger.exception("No se pudo reservar el cobro del cliente %s", c.db_id)
        await _actualizar(sesion, c, "error", "Error de base de datos; vuelve a intentar")
        return
    if cobro is None:  # ya hay un cobro en curso, o ya pagó: no se cobra otra vez
        return

    c.simulado = codi.es_simulado(c.numero)
    await _actualizar(sesion, c, "enviando")

    try:
        resultado = await codi.generar_notificacion_push(
            cobro.monto_centavos,
            c.numero,
            concepto,
            num_ref,
            metadata={"cuentaId": sesion.cuenta_id, "clienteId": c.db_id, "cobroId": cobro.id},
        )
    except codi.CodiError as e:
        logger.warning("Pey no aceptó el cobro %s: %s", cobro.id, e)
        await _registrar_error(sesion, c, cobro.id, str(e), e.para_operador())
        return
    except Exception as e:
        logger.exception("Error inesperado al pedir el cobro %s", cobro.id)
        await _registrar_error(sesion, c, cobro.id, f"ERROR_INTERNO: {e}", "Error interno al pedir el cobro")
        return

    expira_en = datetime.now(timezone.utc) + timedelta(seconds=codi.vigencia_segundos(c.numero))
    for intento in range(3):
        try:
            await run_in_threadpool(
                db.marcar_cobro_enviado, cobro.id, resultado.transaction_id, resultado.codi_id, expira_en
            )
            break
        except Exception:
            logger.exception("No se pudo guardar el cobro enviado %s (intento %s)", cobro.id, intento + 1)
            if intento == 2:
                # Pey YA aceptó el cobro pero no quedó registrado. La base lo deja en
                # 'enviando', así que un reintento no cobrará dos veces.
                logger.critical(
                    "COBRO ENVIADO PERO NO REGISTRADO: cobro=%s transactionId=%s cliente=%s",
                    cobro.id, resultado.transaction_id, c.db_id,
                )
                await _actualizar(
                    sesion, c, "error",
                    f"El cobro se envió pero no se pudo registrar (transactionId {resultado.transaction_id}). "
                    "No reintentes sin revisarlo en Pey",
                )
                return
            await asyncio.sleep(ESPERA_REINTENTO_DB)

    await _actualizar(sesion, c, "cobro_enviado", expira_en=expira_en.isoformat())

    espera = codi.simulado_paga_en(c.numero)  # solo en modo simulado
    if espera is not None:
        _lanzar(_simular_pago(resultado.transaction_id, cobro.monto_centavos, espera))


async def _registrar_error(sesion: Sesion, c: ClienteCaptura, cobro_id: int, detalle: str, para_operador: str):
    try:
        await run_in_threadpool(db.marcar_cobro_error, cobro_id, detalle)
    except Exception:
        logger.exception("No se pudo guardar el error del cobro %s", cobro_id)
    await _actualizar(sesion, c, "error", para_operador)


# ---------------------------------------------------------------- pagos


async def registrar_pago(transaction_id: str, pagado_en: datetime, monto_centavos: int | None) -> bool:
    """Marca un cobro como pagado (webhook de Pey o consulta) y avisa al operador.

    Es idempotente: devuelve False si no había nada que cambiar (evento repetido o
    transactionId desconocido). Lanza ValueError si se pagó menos de lo cobrado.
    """
    pago = await run_in_threadpool(db.marcar_cobro_pagado, transaction_id, pagado_en, monto_centavos)
    if pago is None:
        return False

    sesion = sesiones.por_cuenta(pago.cuenta_id)
    if sesion is not None:  # si el servidor se reinició, la base ya quedó bien y no hay a quién avisar
        for c in sesion.clientes.values():
            if c.db_id == pago.cliente_id:
                c.estado_pago, c.error, c.expira_en = "pagado", None, None
        sesion.cuenta_cerrada = pago.cuenta_cerrada
        await sesion.difundir()
    logger.info("Pago registrado: cliente %s de la cuenta %s", pago.cliente_id, pago.cuenta_id)
    return True


async def expirar_vencidos() -> int:
    """Pasa a 'expirado' los cobros cuya hora de vencimiento ya pasó y no se pagaron.

    Antes de expirar uno, le pregunta a Pey si no se pagó (un webhook perdido no debe
    mostrarse como «No pagado»). Si no se puede consultar, lo deja como está y lo
    reintenta en el siguiente barrido. Devuelve cuántos expiró.
    """
    expirados = 0
    for v in await run_in_threadpool(db.cobros_enviados, None, True):
        try:
            transaccion = await codi.consultar_transaccion(v.pey_transaction_id)
        except codi.CodiError as e:
            logger.warning("No se pudo confirmar el cobro %s con Pey: %s", v.cobro_id, e)
            if e.tipo == "CALL_LIMIT_REACHED":
                break  # no insistir: se gastaría más del límite
            continue

        if transaccion.estado == "PAID":
            try:
                await registrar_pago(
                    v.pey_transaction_id, transaccion.pagado_en or datetime.now(timezone.utc), transaccion.monto_centavos
                )
            except ValueError:
                logger.error("Pago de menos monto en el cobro %s (consulta a Pey)", v.cobro_id)
            continue

        resultado = await run_in_threadpool(db.marcar_cobro_expirado, v.cobro_id)
        if resultado is None:
            continue
        expirados += 1
        cliente_id, cuenta_id = resultado
        sesion = sesiones.por_cuenta(cuenta_id)
        if sesion is not None:
            for c in sesion.clientes.values():
                if c.db_id == cliente_id:
                    c.estado_pago, c.expira_en = "expirado", None
                    c.error = "Venció sin pago (la persona no aprobó o rechazó el cobro)"
            await sesion.difundir()
    return expirados


async def verificar_pagos(sesion: Sesion) -> dict:
    """Consulta a Pey los cobros pendientes de la cuenta (respaldo del webhook)."""
    enviados = await run_in_threadpool(db.cobros_enviados, sesion.cuenta_id, False)
    resumen = {"revisados": len(enviados), "pagados": 0, "errores": 0}
    limite = asyncio.Semaphore(CONCURRENCIA)

    async def uno(v):
        async with limite:
            try:
                t = await codi.consultar_transaccion(v.pey_transaction_id)
                if t.estado == "PAID" and await registrar_pago(
                    v.pey_transaction_id, t.pagado_en or datetime.now(timezone.utc), t.monto_centavos
                ):
                    resumen["pagados"] += 1
            except (codi.CodiError, ValueError) as e:
                logger.warning("No se pudo verificar el cobro %s: %s", v.cobro_id, e)
                resumen["errores"] += 1

    await asyncio.gather(*(uno(v) for v in enviados))
    return resumen


async def barrido_vencimientos() -> None:
    """Tarea de fondo: cada INTERVALO_BARRIDO segundos revisa los cobros vencidos."""
    while True:
        await asyncio.sleep(INTERVALO_BARRIDO)
        try:
            await expirar_vencidos()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Falló el barrido de cobros vencidos")


def _lanzar(coro) -> None:
    tarea = asyncio.create_task(coro)
    _TAREAS.add(tarea)
    tarea.add_done_callback(_TAREAS.discard)


async def _simular_pago(transaction_id: str, monto_centavos: int, espera: float) -> None:
    """Solo modo simulado: hace como si la persona aprobara el cobro en su app."""
    await asyncio.sleep(espera)
    try:
        await registrar_pago(transaction_id, datetime.now(timezone.utc), monto_centavos)
    except Exception:
        logger.exception("Falló el pago simulado de %s", transaction_id)
