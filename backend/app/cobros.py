"""Cobra a cada cliente de una cuenta confirmada y avisa el avance por el WebSocket.

Por cada cliente:
  1. db.iniciar_cobro      reserva el cobro ANTES de llamar a Pey (evita dobles cobros)
  2. codi.generar_notificacion_push   pide el push a Pey
  3. db.marcar_cobro_enviado / marcar_cobro_error   guarda el resultado
Cada paso se refleja en la pantalla del operador. Los clientes son independientes:
el error de uno no frena a los demás.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from fastapi.concurrency import run_in_threadpool

from . import codi, db
from .sesiones import ClienteCaptura, Sesion

logger = logging.getLogger("divi")

CONCURRENCIA = 4  # llamadas a Pey a la vez (Pey tiene límite de llamadas por periodo)
ESPERA_REINTENTO_DB = 1.0  # segundos entre reintentos al guardar un cobro ya enviado
_REINTENTABLES = ("pendiente", "error", "expirado")  # la base de datos decide la última palabra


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

    expira_en = datetime.now(timezone.utc) + timedelta(seconds=codi.EXPIRACION_MIN)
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


async def _registrar_error(sesion: Sesion, c: ClienteCaptura, cobro_id: int, detalle: str, para_operador: str):
    try:
        await run_in_threadpool(db.marcar_cobro_error, cobro_id, detalle)
    except Exception:
        logger.exception("No se pudo guardar el error del cobro %s", cobro_id)
    await _actualizar(sesion, c, "error", para_operador)
