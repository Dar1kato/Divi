-- DiVi · esquema completo (Supabase / Postgres)
-- Ejecutar en el SQL Editor de Supabase. ¡BORRA las tablas existentes y sus datos!

drop table if exists public.cobro   cascade;
drop table if exists public.cliente cascade;
drop table if exists public.cuenta  cascade;

-- ---------------------------------------------------------------- cuenta
-- Una mesa. Se crea al confirmar la captura (ya en 'cobrando').
create table public.cuenta (
  id          bigint generated always as identity primary key,
  estado      text not null default 'capturando'
              check (estado in ('capturando', 'cobrando', 'cerrada')),
  creada_en   timestamptz not null default now(),
  cerrada_en  timestamptz
);

-- --------------------------------------------------------------- cliente
-- Un comensal de la cuenta y lo que debe pagar.
create table public.cliente (
  id                bigint generated always as identity primary key,
  cuenta_id         bigint not null references public.cuenta(id) on delete cascade,
  numero            text not null check (numero ~ '^[0-9]{10}$'),
  monto_centavos    integer not null check (monto_centavos > 0),
  propina_pct       smallint not null default 0 check (propina_pct >= 0 and propina_pct < 100),
  propina_centavos  integer not null default 0 check (propina_centavos >= 0),
  -- Resumen del cobro más reciente (el detalle está en public.cobro).
  estado_pago       text not null default 'pendiente'
                    check (estado_pago in
                      ('pendiente', 'enviando', 'cobro_enviado', 'pagado', 'expirado', 'error')),
  unique (cuenta_id, numero),
  -- Pey limita cada cobro a $1,000,000: no puede existir un cliente imposible de cobrar.
  check (monto_centavos + propina_centavos <= 100000000)
);

-- ----------------------------------------------------------------- cobro
-- Un intento de cobro CoDi (push) a un cliente. Reintentar crea otra fila,
-- así un webhook tardío de un intento viejo siempre encuentra a su dueño.
create table public.cobro (
  id                  bigint generated always as identity primary key,
  cliente_id          bigint not null references public.cliente(id) on delete cascade,
  estado              text not null default 'enviando'
                      check (estado in ('enviando', 'enviado', 'pagado', 'expirado', 'error')),

  -- Lo que se le pidió a Pey (monto + propina, en centavos)
  monto_centavos      integer not null check (monto_centavos between 1 and 100000000),
  concepto            text not null,
  num_ref             text not null check (num_ref ~ '^[0-9]{1,7}$'),

  -- Lo que respondió Pey
  pey_transaction_id  text unique,   -- correlaciona el webhook; null si el envío falló
  codi_id             text,          -- folio CoDi de Banxico

  -- Resultado
  expira_en           timestamptz,   -- hora absoluta de vencimiento (Pey no avisa del vencimiento)
  pagado_en           timestamptz,
  error               text,          -- motivo + requestId de Pey, si falló
  creado_en           timestamptz not null default now(),

  -- Invariantes: un cobro enviado/pagado siempre tiene su transactionId; uno pagado, su fecha.
  check (estado not in ('enviado', 'pagado') or pey_transaction_id is not null),
  check (estado <> 'pagado' or pagado_en is not null)
);

-- A lo mucho UN cobro vivo por cliente: impide cobrar dos veces (doble clic, reintentos).
create unique index cobro_activo_por_cliente on public.cobro (cliente_id)
  where estado in ('enviando', 'enviado');
create index cobro_cliente_idx on public.cobro (cliente_id);
-- Para barrer los cobros que ya vencieron.
create index cobro_por_vencer_idx on public.cobro (expira_en) where estado = 'enviado';

-- ------------------------------------------------------------- seguridad
-- Sin políticas: la clave pública no puede tocar las tablas.
-- El backend escribe con DATABASE_URL (rol postgres), que ignora RLS.
alter table public.cuenta  enable row level security;
alter table public.cliente enable row level security;
alter table public.cobro   enable row level security;
