"""Escritura a Supabase (Postgres) con conexión directa.

Se usa psycopg y no supabase-py porque (1) las tablas tienen RLS sin políticas,
así que la clave pública no puede escribir, y (2) varias escrituras deben ir en
UNA sola transacción (RNF-02): o se guarda todo o nada.

Cada función abre su conexión y la cierra al terminar: el `with` hace commit si
todo salió bien y rollback si hubo un error.

Ciclo de vida de un cobro CoDi (tabla cobro; cliente.estado_pago es su resumen):

    iniciar_cobro          -> cobro 'enviando'   / cliente 'enviando'
    marcar_cobro_enviado   -> cobro 'enviado'    / cliente 'cobro_enviado'   (Pey aceptó)
    marcar_cobro_error     -> cobro 'error'      / cliente 'error'           (Pey rechazó)
    marcar_cobro_pagado    -> cobro 'pagado'     / cliente 'pagado'          (webhook)
    marcar_cobro_expirado  -> cobro 'expirado'   / cliente 'expirado'        (venció sin pago)
"""

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Estados de cliente desde los que se puede (re)intentar el cobro. Nunca desde
# 'enviando', 'cobro_enviado' ni 'pagado': así no se cobra dos veces.
_COBRABLE = ("pendiente", "error", "expirado")


@dataclass(frozen=True)
class ClienteFila:
    numero: str
    monto_centavos: int
    propina_pct: int
    propina_centavos: int


@dataclass(frozen=True)
class CobroIniciado:
    id: int
    cliente_id: int
    monto_centavos: int  # lo que se le pide a Pey: monto + propina


@dataclass(frozen=True)
class PagoRegistrado:
    cliente_id: int
    cuenta_id: int
    cuenta_cerrada: bool  # True si con este pago la cuenta quedó completamente pagada


@dataclass(frozen=True)
class CobroEnviado:
    cobro_id: int
    cliente_id: int
    cuenta_id: int
    pey_transaction_id: str
    monto_centavos: int


def _conectar() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Falta DATABASE_URL en el .env")
    # prepare_threshold=None: compatible con el pooler de Supabase (pgbouncer).
    return psycopg.connect(url, prepare_threshold=None)


# --------------------------------------------------------------- captura


def crear_cuenta(clientes: list[ClienteFila]) -> tuple[int, dict[str, int]]:
    """Guarda la cuenta (ya en 'cobrando') y todos sus clientes, de forma atómica.

    Devuelve (cuenta_id, {numero: cliente_id}) para poder cobrar a cada cliente.
    """
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute("insert into public.cuenta (estado) values ('cobrando') returning id")
        cuenta_id = cur.fetchone()[0]
        ids: dict[str, int] = {}
        for c in clientes:
            cur.execute(
                "insert into public.cliente "
                "(cuenta_id, numero, monto_centavos, propina_pct, propina_centavos) "
                "values (%s, %s, %s, %s, %s) returning id",
                (cuenta_id, c.numero, c.monto_centavos, c.propina_pct, c.propina_centavos),
            )
            ids[c.numero] = cur.fetchone()[0]
    return cuenta_id, ids


# ---------------------------------------------------------------- cobros


def iniciar_cobro(cliente_id: int, concepto: str, num_ref: str) -> CobroIniciado | None:
    """Reserva el cobro de un cliente ANTES de llamar a Pey.

    Devuelve None si no se debe cobrar ahora (ya hay un cobro en curso, ya pagó o
    la cuenta no está en 'cobrando'): así un doble clic o un reintento no genera
    un segundo push. Bloquea la fila del cliente, y además el índice único
    parcial de la tabla cobro lo garantiza a nivel de base de datos.
    """
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            "select c.monto_centavos + c.propina_centavos, c.estado_pago, u.estado "
            "from public.cliente c join public.cuenta u on u.id = c.cuenta_id "
            "where c.id = %s for update of c",
            (cliente_id,),
        )
        fila = cur.fetchone()
        if fila is None:
            raise LookupError(f"El cliente {cliente_id} no existe")
        total, estado_pago, estado_cuenta = fila
        if estado_cuenta != "cobrando" or estado_pago not in _COBRABLE:
            return None

        cur.execute(
            "insert into public.cobro (cliente_id, monto_centavos, concepto, num_ref) "
            "values (%s, %s, %s, %s) returning id",
            (cliente_id, total, concepto, num_ref),
        )
        cobro_id = cur.fetchone()[0]
        cur.execute("update public.cliente set estado_pago = 'enviando' where id = %s", (cliente_id,))
    return CobroIniciado(cobro_id, cliente_id, total)


def marcar_cobro_enviado(
    cobro_id: int, pey_transaction_id: str, codi_id: str | None, expira_en: datetime
) -> None:
    """Pey aceptó la solicitud: guarda su transactionId y cuándo vence el cobro."""
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            "update public.cobro set estado = 'enviado', pey_transaction_id = %s, "
            "codi_id = %s, expira_en = %s where id = %s and estado = 'enviando' "
            "returning cliente_id",
            (pey_transaction_id, codi_id, expira_en, cobro_id),
        )
        fila = cur.fetchone()
        if fila is None:
            raise LookupError(f"El cobro {cobro_id} no está en estado 'enviando'")
        cur.execute(
            "update public.cliente set estado_pago = 'cobro_enviado' where id = %s", (fila[0],)
        )


def marcar_cobro_error(cobro_id: int, error: str) -> None:
    """Pey rechazó la solicitud (o falló el envío). Guarda el motivo; se puede reintentar."""
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            "update public.cobro set estado = 'error', error = %s "
            "where id = %s and estado = 'enviando' returning cliente_id",
            (error[:500], cobro_id),
        )
        fila = cur.fetchone()
        if fila is None:
            raise LookupError(f"El cobro {cobro_id} no está en estado 'enviando'")
        cur.execute("update public.cliente set estado_pago = 'error' where id = %s", (fila[0],))


def marcar_cobro_pagado(
    pey_transaction_id: str, pagado_en: datetime, monto_centavos: int | None = None
) -> PagoRegistrado | None:
    """Registra un pago (webhook de Pey). Es idempotente.

    Devuelve None si no hay nada que cambiar: transactionId desconocido o evento
    repetido (Pey reintenta los webhooks). Si `monto_centavos` viene y es MENOR que
    lo cobrado, lanza ValueError y no registra nada. Un monto mayor se acepta:
    Pey puede reportar el monto con alguna comisión incluida.
    Un pago que llega después de marcar el cobro como 'expirado' sí se acepta.
    """
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            "select id, cliente_id, monto_centavos, estado from public.cobro "
            "where pey_transaction_id = %s for update",
            (pey_transaction_id,),
        )
        fila = cur.fetchone()
        if fila is None:
            return None
        cobro_id, cliente_id, cobrado, estado = fila
        if estado not in ("enviado", "expirado"):
            return None
        if monto_centavos is not None and monto_centavos < cobrado:
            raise ValueError(
                f"El monto pagado ({monto_centavos}) es menor que el cobrado ({cobrado})"
            )

        cur.execute(
            "update public.cobro set estado = 'pagado', pagado_en = %s where id = %s",
            (pagado_en, cobro_id),
        )
        cur.execute(
            "update public.cliente set estado_pago = 'pagado' where id = %s returning cuenta_id",
            (cliente_id,),
        )
        cuenta_id = cur.fetchone()[0]
        # Si ya pagaron todos, la cuenta se cierra sola.
        cur.execute(
            "update public.cuenta set estado = 'cerrada', cerrada_en = now() "
            "where id = %s and estado = 'cobrando' "
            "and not exists (select 1 from public.cliente "
            "                where cuenta_id = %s and estado_pago <> 'pagado') "
            "returning id",
            (cuenta_id, cuenta_id),
        )
        cerrada = cur.fetchone() is not None
    return PagoRegistrado(cliente_id, cuenta_id, cerrada)


def cobros_enviados(cuenta_id: int | None = None, vencidos: bool = False) -> list[CobroEnviado]:
    """Cobros que Pey aceptó y siguen sin pagarse. Solo lee, no cambia nada.

    `cuenta_id`: solo los de esa cuenta. `vencidos=True`: solo los que ya pasaron
    de su hora de vencimiento.
    """
    condiciones = ["o.estado = 'enviado'"]
    params: list = []
    if cuenta_id is not None:
        condiciones.append("c.cuenta_id = %s")
        params.append(cuenta_id)
    if vencidos:
        condiciones.append("o.expira_en <= now()")
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            "select o.id, o.cliente_id, c.cuenta_id, o.pey_transaction_id, o.monto_centavos "
            "from public.cobro o join public.cliente c on c.id = o.cliente_id "
            f"where {' and '.join(condiciones)} order by o.id",
            params,
        )
        return [CobroEnviado(*fila) for fila in cur.fetchall()]


def marcar_cobro_expirado(cobro_id: int) -> tuple[int, int] | None:
    """Vencimiento sin pago. Devuelve (cliente_id, cuenta_id), o None si el cobro ya no
    estaba 'enviado' (por ejemplo, el pago llegó justo antes).

    Pey no avisa cuando un cobro vence o se rechaza: lo marcamos nosotros, y solo
    después de confirmar con Pey que no se pagó (ver cobros.expirar_vencidos).
    """
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            "update public.cobro set estado = 'expirado' "
            "where id = %s and estado = 'enviado' returning cliente_id",
            (cobro_id,),
        )
        fila = cur.fetchone()
        if fila is None:
            return None
        cur.execute(
            "update public.cliente set estado_pago = 'expirado' "
            "where id = %s returning cuenta_id",
            (fila[0],),
        )
        return fila[0], cur.fetchone()[0]
