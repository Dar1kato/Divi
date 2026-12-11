# Modelado de datos

DiVi guarda los datos en dos capas distintas:

| Capa | Dónde vive | Qué contiene | Duración |
|---|---|---|---|
| **Captura** | Memoria del servidor (`backend/app/sesiones.py`) | La «mesa abierta» mientras los comensales se registran | Hasta confirmar la cuenta (máximo 12 horas) |
| **Registro** | Postgres (Supabase) | La cuenta confirmada, sus clientes y cada intento de cobro | Permanente |

Mientras se captura no se escribe nada en la base: así no se acumulan cuentas a medias. Al confirmar, todo se guarda en una sola transacción.

## 1. Diagrama entidad-relación

```mermaid
erDiagram
    CUENTA ||--|{ CLIENTE : "incluye"
    CLIENTE ||--o{ COBRO : "tiene intentos de cobro"

    CUENTA {
        bigint id PK
        text estado
        timestamptz creada_en
        timestamptz cerrada_en
    }
    CLIENTE {
        bigint id PK
        bigint cuenta_id FK
        text numero
        integer monto_centavos
        smallint propina_pct
        integer propina_centavos
        text estado_pago
    }
    COBRO {
        bigint id PK
        bigint cliente_id FK
        text estado
        integer monto_centavos
        text concepto
        text num_ref
        text pey_transaction_id UK
        text codi_id
        timestamptz expira_en
        timestamptz pagado_en
        text error
        timestamptz creado_en
    }
```

Una **cuenta** tiene de 2 a 20 **clientes** (comensales). Cada cliente puede tener varios **cobros**, uno por intento: reintentar un cobro crea otra fila y conserva el historial.

## 2. Tablas

### `cuenta`: una mesa

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `bigint` | Llave primaria, autogenerada | Identificador |
| `estado` | `text` | `capturando`, `cobrando` o `cerrada`; por defecto `capturando` | Etapa de la cuenta |
| `creada_en` | `timestamptz` | No nulo, por defecto `now()` | Cuándo se confirmó |
| `cerrada_en` | `timestamptz` | Nulo hasta cerrarse | Cuándo pagaron todos |

La cuenta se crea al confirmar, así que nace directamente en `cobrando` y pasa a `cerrada` cuando todos sus clientes pagan. El valor `capturando` existe en el esquema, pero hoy no se usa porque la captura vive en memoria.

### `cliente`: un comensal

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `bigint` | Llave primaria, autogenerada | Identificador |
| `cuenta_id` | `bigint` | Llave foránea a `cuenta`, `on delete cascade` | Cuenta a la que pertenece |
| `numero` | `text` | Exactamente 10 dígitos | Teléfono CoDi |
| `monto_centavos` | `integer` | Mayor que 0 | Consumo, en centavos |
| `propina_pct` | `smallint` | De 0 a 99 | Porcentaje de propina que eligió |
| `propina_centavos` | `integer` | Mayor o igual a 0 | Propina calculada, en centavos |
| `estado_pago` | `text` | Ver tabla de estados; por defecto `pendiente` | Resumen de su cobro más reciente |

Restricciones adicionales: un mismo `numero` no puede repetirse en una `cuenta` (`unique (cuenta_id, numero)`), y `monto_centavos + propina_centavos` no puede superar 100,000,000 centavos ($1,000,000), el máximo que acepta Pey por cobro.

### `cobro`: un intento de cobro CoDi

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id` | `bigint` | Llave primaria, autogenerada | Identificador |
| `cliente_id` | `bigint` | Llave foránea a `cliente`, `on delete cascade` | A quién se cobra |
| `estado` | `text` | `enviando`, `enviado`, `pagado`, `expirado` o `error`; por defecto `enviando` | Estado de este intento |
| `monto_centavos` | `integer` | De 1 a 100,000,000 | Lo que se pidió a Pey (monto más propina) |
| `concepto` | `text` | No nulo | Concepto enviado (por ejemplo «DiVi cuenta 42») |
| `num_ref` | `text` | De 1 a 7 dígitos | Referencia numérica enviada |
| `pey_transaction_id` | `text` | Único | Identificador de Pey; es la llave para ligar el webhook con el cobro. Nulo si el envío falló |
| `codi_id` | `text` | | Folio CoDi de Banxico |
| `expira_en` | `timestamptz` | | Hora de vencimiento (envío más 6 minutos). Pey no avisa cuando vence, así que se guarda aquí |
| `pagado_en` | `timestamptz` | Obligatorio si `estado = pagado` | Cuándo pagó |
| `error` | `text` | | Motivo del fallo, con el `requestId` de Pey |
| `creado_en` | `timestamptz` | No nulo, por defecto `now()` | Cuándo se reservó |

## 3. Estados

El estado del cliente es un **resumen** del cobro más reciente y se actualiza en la misma transacción que el cobro, así que nunca se desfasan.

| `cliente.estado_pago` | `cobro.estado` | Pantalla | Significado |
|---|---|---|---|
| `pendiente` | (sin cobro) | En espera | Guardado, aún sin cobrar |
| `enviando` | `enviando` | Enviando… | Cobro reservado; se llama a Pey |
| `cobro_enviado` | `enviado` | Esperando pago | Pey aceptó; falta que la persona apruebe |
| `pagado` | `pagado` | Pagado | Pago registrado |
| `expirado` | `expirado` | No pagado | Venció sin pago (o la persona lo rechazó) |
| `error` | `error` | Error al enviar | Pey rechazó o falló el envío |

El diagrama de transiciones está en [`03-arquitectura.md`](03-arquitectura.md#4-estados-de-un-cliente).

## 4. Reglas de integridad

- **Un solo cobro vivo por cliente.** Un índice único parcial (`cobro_activo_por_cliente`) impide que existan dos cobros en `enviando` o `enviado` para el mismo cliente. Es la última defensa contra cobrar dos veces.
- **Coherencia del cobro.** Un cobro `enviado` o `pagado` siempre tiene `pey_transaction_id`, y uno `pagado` siempre tiene `pagado_en`.
- **Índices de apoyo.** `cobro_cliente_idx` (historial de un cliente) y `cobro_por_vencer_idx` (barrido de cobros vencidos, solo sobre los `enviado`).
- **Row Level Security** activo en las tres tablas, sin políticas: la clave pública de Supabase no puede leerlas ni escribirlas. El backend se conecta con `DATABASE_URL`, que no pasa por RLS.

## 5. Convenciones

- **Dinero en centavos enteros.** $110.50 se guarda como `11050`. Se convierte a pesos con texto solo para mostrarlo, y a número decimal al hablar con Pey, que pide pesos.
- **Propina:** `propina_centavos = (monto_centavos × propina_pct + 50) ÷ 100` (división entera, la mitad se redondea hacia arriba). Ejemplo: $100.50 con 10 % → `(10050 × 10 + 50) ÷ 100 = 1005` centavos ($10.05).
- **Fechas** en `timestamptz` (UTC).
- **Teléfonos** como texto de 10 dígitos, sin lada internacional ni guiones.

## 6. Modelo en memoria (captura)

Mientras se captura, cada cuenta es una `Sesion` en `backend/app/sesiones.py`:

| Campo de `Sesion` | Descripción |
|---|---|
| `id` | Identificador **público** (va en el QR); solo permite registrarse |
| `operador_token` | Credencial **secreta** del operador |
| `clientes` | Los comensales capturados |
| `version` | Contador que sube con cada alta o baja; permite rechazar una confirmación si la lista cambió |
| `cuenta_id` | Id en Postgres; existe solo tras confirmar |
| `cuenta_cerrada` | `True` cuando todos pagaron |
| `suscriptores`, `lock` | Conexiones WebSocket y candado contra confirmaciones dobles |

Cada `ClienteCaptura` tiene los datos del cliente más lo necesario para mostrar el avance en vivo: `db_id` (su id en Postgres), `estado_pago`, `simulado`, `error` y `expira_en`. Se purgan las sesiones de más de 12 horas y hay un tope de 300 abiertas a la vez.

### Datos de entrada (`backend/app/schemas.py`)

| Esquema | Campos | Reglas |
|---|---|---|
| `ClienteIn` | `numero`, `monto`, `pc_propina` | 10 dígitos; monto mayor a 0, hasta 9 dígitos en total y 2 decimales; propina entera de 0 a 99 |
| `ClienteQR` | los de `ClienteIn` y `numero_confirmacion` | La confirmación debe coincidir con el número |
| `ConfirmarIn` | `version` | La versión de la lista que el operador revisó |

Además, al agregar un comensal se valida que no haya teléfonos repetidos, que no se pase de 20 y que su total (monto más propina) no supere $1,000,000.

## 7. Crear las tablas

El esquema completo está en [`backend/sql/schema.sql`](../backend/sql/schema.sql). Se ejecuta en el SQL Editor de Supabase, o con `psql "$DATABASE_URL" -f backend/sql/schema.sql`.

> ⚠️ El script empieza con `drop table`: **borra las tablas y sus datos** antes de crearlas.

## 8. Consultas útiles

```sql
-- Últimos cobros con su cliente
select c.numero, c.estado_pago, o.estado, o.monto_centavos, o.pey_transaction_id, o.error
from cobro o join cliente c on c.id = o.cliente_id
order by o.id desc limit 10;

-- Cuentas y cuántos comensales ya pagaron
select u.id, u.estado, count(*) as comensales,
       count(*) filter (where c.estado_pago = 'pagado') as pagados
from cuenta u join cliente c on c.cuenta_id = u.id
group by u.id order by u.id desc limit 10;

-- Cobros enviados que ya vencieron y siguen sin resolverse
select o.id, c.numero, o.expira_en
from cobro o join cliente c on c.id = o.cliente_id
where o.estado = 'enviado' and o.expira_en <= now();
```

## 9. Evolución prevista

- Tablas `empresa` y `usuario` para operadores autenticados y cuentas bancarias propias de cada comercio, con `cuenta.empresa_id`.
- Tabla `bitacora` con la acción, el usuario y la fecha de cada operación.
- Estado de pago «fuera del sistema» para cobros hechos en efectivo o con terminal.
