"""Pruebas de integración de db.py contra un Postgres REAL.

Se saltan solas si no hay base de pruebas. Para correrlas, levanta una local:

    docker run --rm -d -e POSTGRES_PASSWORD=x -p 5433:5432 postgres:17
    TEST_DATABASE_URL=postgresql://postgres:x@localhost:5433/postgres uv run pytest

OJO: cada prueba ejecuta sql/schema.sql, que BORRA las tablas. Por eso solo se
aceptan bases locales (nunca Supabase).
"""

from datetime import datetime, timedelta, timezone
import psycopg
import pytest

from app import db

AHORA = lambda: datetime.now(timezone.utc)


def consulta(url, sql, *args):
    with psycopg.connect(url) as c:
        return c.execute(sql, args).fetchall()


def fila(numero, monto=10000, pct=10):
    return db.ClienteFila(numero, monto, pct, (monto * pct + 50) // 100)


def cuenta_de_dos(url):
    cuenta_id, ids = db.crear_cuenta([fila("2221111111"), fila("2222222222", 5000, 0)])
    return cuenta_id, ids["2221111111"], ids["2222222222"]


def cobrar(cliente_id, tid, minutos=6):
    """Reserva el cobro y lo deja 'enviado', como haría el backend al hablar con Pey."""
    cobro = db.iniciar_cobro(cliente_id, "DiVi cuenta", "1")
    db.marcar_cobro_enviado(cobro.id, tid, "codi-" + tid, AHORA() + timedelta(minutes=minutos))
    return cobro


def test_crear_cuenta_guarda_todo(url):
    cuenta_id, ids = db.crear_cuenta([fila("2221111111"), fila("2222222222", 5000, 0)])
    assert consulta(url, "select estado, cerrada_en from cuenta") == [("cobrando", None)]
    rows = consulta(
        url,
        "select numero, monto_centavos, propina_pct, propina_centavos, estado_pago "
        "from cliente order by id",
    )
    assert rows == [("2221111111", 10000, 10, 1000, "pendiente"), ("2222222222", 5000, 0, 0, "pendiente")]
    assert set(ids) == {"2221111111", "2222222222"}


def test_crear_cuenta_es_atomico(url):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.crear_cuenta([fila("2221111111"), db.ClienteFila("2222222222", 0, 0, 0)])
    assert consulta(url, "select count(*) from cuenta") == [(0,)]  # sin cuenta huérfana
    assert consulta(url, "select count(*) from cliente") == [(0,)]


def test_pey_no_acepta_cobros_mayores_a_un_millon(url):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.crear_cuenta([db.ClienteFila("2221111111", 99_999_999, 10, 10_000_000)])


def test_iniciar_cobro_solo_una_vez(url):
    _, c1, _ = cuenta_de_dos(url)
    cobro = db.iniciar_cobro(c1, "DiVi cuenta", "1")
    assert (cobro.cliente_id, cobro.monto_centavos) == (c1, 11000)  # monto + propina
    assert db.iniciar_cobro(c1, "DiVi cuenta", "1") is None  # doble clic: no hay segundo push
    assert consulta(url, "select estado_pago from cliente where id = %s", c1) == [("enviando",)]


def test_cobros_simultaneos_solo_uno_gana(url):
    from concurrent.futures import ThreadPoolExecutor

    _, c1, _ = cuenta_de_dos(url)
    with ThreadPoolExecutor(8) as pool:
        resultados = list(pool.map(lambda _: db.iniciar_cobro(c1, "x", "1"), range(8)))
    assert sum(r is not None for r in resultados) == 1  # 8 doble-clics, un solo push
    assert consulta(url, "select count(*) from cobro") == [(1,)]


def test_indice_impide_dos_cobros_vivos_aunque_se_salte_la_logica(url):
    _, c1, _ = cuenta_de_dos(url)
    db.iniciar_cobro(c1, "x", "1")
    with pytest.raises(psycopg.errors.UniqueViolation):
        consulta(url, "insert into cobro (cliente_id, monto_centavos, concepto, num_ref) "
                      "values (%s, 100, 'x', '1')", c1)


def test_enviado_guarda_lo_que_responde_pey(url):
    _, c1, _ = cuenta_de_dos(url)
    cobrar(c1, "TX1")
    assert consulta(url, "select estado, pey_transaction_id, codi_id, expira_en is not null from cobro") == [
        ("enviado", "TX1", "codi-TX1", True)
    ]
    assert consulta(url, "select estado_pago from cliente where id = %s", c1) == [("cobro_enviado",)]
    assert db.iniciar_cobro(c1, "x", "1") is None  # ya enviado: no se vuelve a cobrar


def test_error_se_puede_reintentar_y_conserva_historial(url):
    _, c1, _ = cuenta_de_dos(url)
    cobro = db.iniciar_cobro(c1, "x", "1")
    db.marcar_cobro_error(cobro.id, "CALL_LIMIT_REACHED (requestId abc)")
    assert consulta(url, "select estado_pago from cliente where id = %s", c1) == [("error",)]

    cobrar(c1, "TX2")  # reintento: nueva fila
    assert consulta(url, "select estado, error from cobro order by id") == [
        ("error", "CALL_LIMIT_REACHED (requestId abc)"),
        ("enviado", None),
    ]


def test_pago_idempotente_y_cierra_la_cuenta_al_pagar_todos(url):
    cuenta_id, c1, c2 = cuenta_de_dos(url)
    cobrar(c1, "TX1")
    cobrar(c2, "TX2")

    p1 = db.marcar_cobro_pagado("TX1", AHORA(), 11000)
    assert (p1.cliente_id, p1.cuenta_id, p1.cuenta_cerrada) == (c1, cuenta_id, False)
    assert db.marcar_cobro_pagado("TX1", AHORA(), 11000) is None  # webhook repetido: sin cambios
    assert db.marcar_cobro_pagado("NO-EXISTE", AHORA()) is None
    assert consulta(url, "select estado from cuenta") == [("cobrando",)]

    p2 = db.marcar_cobro_pagado("TX2", AHORA(), 5000)
    assert p2.cuenta_cerrada is True
    assert consulta(url, "select estado, cerrada_en is not null from cuenta") == [("cerrada", True)]


def test_pago_de_menos_no_se_registra_pero_de_mas_si(url):
    _, c1, c2 = cuenta_de_dos(url)
    cobrar(c1, "TX1")
    cobrar(c2, "TX2")
    with pytest.raises(ValueError):
        db.marcar_cobro_pagado("TX1", AHORA(), 10999)  # debía 11000
    assert consulta(url, "select estado from cobro where pey_transaction_id = 'TX1'") == [("enviado",)]
    assert db.marcar_cobro_pagado("TX2", AHORA(), 5250).cliente_id == c2  # pagó 52.50 de 50.00


def test_cobros_enviados_y_vencidos_solo_leen(url):
    cuenta_id, c1, c2 = cuenta_de_dos(url)
    cobrar(c1, "TX1", minutos=-1)  # ya venció
    cobrar(c2, "TX2", minutos=6)  # sigue vigente

    assert [(c.cliente_id, c.pey_transaction_id, c.monto_centavos, c.cuenta_id)
            for c in db.cobros_enviados()] == [(c1, "TX1", 11000, cuenta_id), (c2, "TX2", 5000, cuenta_id)]
    assert [c.pey_transaction_id for c in db.cobros_enviados(vencidos=True)] == ["TX1"]
    assert db.cobros_enviados(cuenta_id=cuenta_id + 99) == []
    assert consulta(url, "select count(*) from cobro where estado = 'enviado'") == [(2,)]  # nada cambió


def test_expirar_un_cobro_y_aceptar_un_pago_tardio(url):
    cuenta_id, c1, c2 = cuenta_de_dos(url)
    cobrar(c1, "TX1", minutos=-1)
    cobrar(c2, "TX2")
    (vencido,) = db.cobros_enviados(vencidos=True)

    assert db.marcar_cobro_expirado(vencido.cobro_id) == (c1, cuenta_id)
    assert db.marcar_cobro_expirado(vencido.cobro_id) is None  # ya no estaba 'enviado'
    assert consulta(url, "select id, estado_pago from cliente order by id") == [
        (c1, "expirado"), (c2, "cobro_enviado")]

    assert db.iniciar_cobro(c1, "x", "1") is not None  # un expirado se puede reintentar
    consulta(url, "select 1")
    assert db.marcar_cobro_pagado("TX1", AHORA(), 11000).cliente_id == c1  # el pago del cobro viejo llegó tarde


def test_un_cobro_pagado_ya_no_se_puede_expirar(url):
    _, c1, _ = cuenta_de_dos(url)
    cobro = cobrar(c1, "TX1", minutos=-1)
    db.marcar_cobro_pagado("TX1", AHORA(), 11000)
    assert db.marcar_cobro_expirado(cobro.id) is None
    assert consulta(url, "select estado_pago from cliente where id = %s", c1) == [("pagado",)]


def test_cuenta_cerrada_no_permite_cobrar(url):
    cuenta_id, c1, _ = cuenta_de_dos(url)
    consulta(url, "select 1")  # asegura conexión
    with psycopg.connect(url, autocommit=True) as c:
        c.execute("update cuenta set estado = 'cerrada' where id = %s", (cuenta_id,))
    assert db.iniciar_cobro(c1, "x", "1") is None


def test_rls_activo_en_las_tres_tablas(url):
    rows = consulta(url, "select relname, relrowsecurity from pg_class "
                         "where relname in ('cuenta','cliente','cobro') order by relname")
    assert rows == [("cliente", True), ("cobro", True), ("cuenta", True)]
