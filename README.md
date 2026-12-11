# DiVi - Multicobros con CoDi®

**Una mesa. Una cuenta. Cada quien paga lo suyo.**

[![CI](https://github.com/Dar1kato/Divi/actions/workflows/ci.yml/badge.svg)](https://github.com/Dar1kato/Divi/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/github/license/Dar1kato/Divi)](./LICENSE)
[![Demo en vivo](https://img.shields.io/badge/demo-en_vivo-brightgreen)](https://divi-58zy.onrender.com/)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

DiVi es una aplicación web para dividir la cuenta de un restaurante y **cobrar a cada comensal con CoDi** a través de la API de Pey. El operador abre una cuenta, comparte un QR, y cada comensal registra cuánto consumió y qué propina quiere dejar. Al confirmar, a cada quien le llega su cobro como notificación push en su app bancaria, y el operador ve en tiempo real quién ya pagó.

> **Demo:** [https://divi-58zy.onrender.com](https://divi-58zy.onrender.com). Si estuvo inactiva, puede tardar hasta un minuto en despertar.
> Un aviso amarillo en la pantalla de Cobros indica si los cobros de esa demo son **simulados** (no se mueve dinero) o **reales**.

## El problema

Cuando varias personas comparten mesa, cobrar por separado significa cálculos repetidos, propinas confusas, varias tarjetas y más trabajo para el personal. Además, CoDi permite cobrar sin tarjeta ni efectivo, pero su uso sigue siendo bajo.

## La propuesta

DiVi organiza el multicobro desde una sola cuenta: cada persona registra su parte, el operador revisa los importes y la plataforma cobra individualmente con **CoDi** vía **Pey**, sin que nadie tenga que instalar nada.

## ¿Cómo funciona?

1. El operador crea una cuenta para la mesa; DiVi muestra un **QR**.
2. Cada comensal lo escanea y registra su teléfono, consumo y propina (el operador también puede capturar datos a mano).
3. Los datos aparecen **en tiempo real** en la pantalla del operador.
4. El operador revisa el resumen y confirma. La cuenta se guarda en PostgreSQL en una sola transacción.
5. DiVi pide a Pey un **cobro push de CoDi** por comensal.
6. Cuando alguien aprueba el cobro en su app bancaria, **Pey avisa por webhook** y su estado pasa a *Pagado*. Si el cobro vence sin pago, pasa a *No pagado*, y el operador puede reintentarlo.
7. Cuando todos pagan, la cuenta se cierra sola.

## Cómo probar el demo

1. Abre el demo: se crea una cuenta y aparece un **QR**.
2. Escanéalo con tu celular. Si estás en computadora, abre en otra pestaña la dirección que aparece debajo del QR: es la página que ve un comensal.
3. Captura un teléfono de 10 dígitos (dos veces), un monto y una propina, y envía. Repite con otro número, o usa *Agregar a mano* en la pantalla del operador.
4. En la pantalla del operador pulsa **Siguiente**, revisa el desglose y confirma con **Sí**.
5. En **Cobros** verás el estado de cada comensal en vivo: *Enviando → Esperando pago → Pagado*.

En cobros simulados puedes forzar casos con el último dígito del teléfono: un número que termina en **`0000`** nunca paga (verás *No pagado* al vencer y podrás reintentarlo) y uno que termina en **`9999`** simula que Pey rechaza el cobro.

## Lo que ya funciona

- Registro de comensales por **QR** o captura manual, de 1 a 20 personas, sin teléfonos repetidos.
- **Propina individual** por comensal; totales calculados en el backend con **centavos enteros**.
- **Tiempo real** en la pantalla del operador mediante WebSockets, con reconexión automática.
- Confirmación con control de versión: si alguien se registra mientras el operador revisa, debe revisar de nuevo.
- **Cobros push de CoDi** con la API de Pey, hasta 4 a la vez, **sin riesgo de cobrar dos veces** (el cobro se reserva en la base antes de llamar a Pey).
- **Webhook de pago** con firma verificada, botón **Verificar pagos** como respaldo y **vencimientos** automáticos (Pey no avisa cuando un cobro se rechaza o vence).
- Reintento de cobros fallidos o vencidos y cierre automático de la cuenta pagada.
- **Modo demo seguro:** muestra CoDi en vivo en una URL pública sin que nadie pueda mandar cobros a números ajenos (ver [modos de Pey](#modos-de-pey)).

## Funcionalidades futuras

- Login de personal por empresa y registro de múltiples empresas en Pey, cada una con su cuenta bancaria.
- Marcar una parte como pagada fuera del sistema (efectivo o tarjeta).
- Bitácora de operaciones y panel de administración.
- Guardar las capturas en curso fuera de la memoria del servidor, para poder escalar a varias réplicas.

## Documentación

> *Se recomienda leer la documentación del proyecto antes de empezar a desarrollar.*

- [Visión, problema y alcance](docs/01-vision.md)
- [Requerimientos e historias de usuario](docs/02-requerimientos.md)
- [Arquitectura](docs/03-arquitectura.md)
- [Modelo de datos](docs/04-modelado-datos.md)

## Tecnología

| Capa | Herramientas |
| --- | --- |
| Interfaz | React, Vite, Tailwind CSS y React Router |
| API y tiempo real | Python 3.15, FastAPI y WebSockets |
| Persistencia | PostgreSQL (Supabase), con `psycopg` |
| Pagos | CoDi, a través de la API de Pey |
| Despliegue | Docker y Render |
| Calidad | pytest (más de 100 pruebas) y GitHub Actions |

## Modos de Pey

La variable `PEY_MODO` decide si los cobros son reales:

| Modo | Qué hace |
| --- | --- |
| `simulado` (por defecto) | No llama a Pey ni mueve dinero. Ideal para desarrollar y para que cualquiera pruebe. |
| `demo` | Cobros **reales** solo a los teléfonos de `PEY_NUMEROS_REALES`; a todos los demás se les simula el cobro. |
| `real` | Cobros reales a todos los números. Es el modo del producto final. |

> Nota: Con `real` y `demo` se mueve dinero de verdad. Prueba primero con $0.01 y tu propio número.

## Ejecutar en local

### Con Docker (la forma más corta)

Necesitas Docker con Docker Compose y una base PostgreSQL con las tablas del [modelo de datos](docs/04-modelado-datos.md). Para crearlas, ejecuta [`backend/sql/schema.sql`](backend/sql/schema.sql) en tu base (en Supabase, desde el SQL Editor). **El script borra las tablas existentes.**

```bash
cp .env.example .env        # y llena DATABASE_URL (cadena del Session pooler de Supabase)
docker compose up --build
```

Abre <http://localhost:8000>. Para detener la aplicación: `docker compose down`.

### Para desarrollar (sin Docker)

```bash
# Terminal 1: backend en :8000
cd backend
uv sync --group dev
uv run uvicorn app.main:app --reload

# Terminal 2: frontend en :5173 (reenvía /api y /ws al backend)
cd frontend
npm ci
npm run dev
```

Abre <http://localhost:5173>. Para escanear el QR con un celular en la misma red, crea `frontend/.env` con `VITE_PUBLIC_URL=http://<tu-IP>:5173` y reinicia Vite.

### Variables de entorno

Todas están documentadas en [`.env.example`](.env.example). Las principales:

| Variable | Para qué | Obligatoria |
| --- | --- | --- |
| `DATABASE_URL` | Conexión a PostgreSQL | Sí |
| `PEY_MODO` | `simulado`, `demo` o `real` | No (por defecto `simulado`) |
| `PEY_API_KEY` | Llave de la API de Pey | En `demo` y `real` |
| `PEY_WEBHOOK_SECRET` | Secreto `whsec_…` del webhook, para verificar la firma | Para recibir pagos reales |
| `PEY_NUMEROS_REALES` | Teléfonos con cobro real en modo `demo` | Solo en `demo` |
| `PEY_SIMULADO_PAGA_EN` | Los cobros simulados «pagan» solos a los N segundos | No |

El webhook de Pey se registra en su portal con la URL `https://<tu-dominio>/api/pey/webhook`. Pey permite un solo webhook por API key.

## Pruebas

```bash
# Backend
cd backend
uv run pytest                  # no necesita base de datos (las pruebas de integración se saltan solas)

# Backend, con pruebas de integración contra un Postgres local
docker run --rm -d -e POSTGRES_PASSWORD=x -p 5433:5432 postgres:17
TEST_DATABASE_URL=postgresql://postgres:x@localhost:5433/postgres uv run pytest

# Frontend
cd frontend
npm run lint
npm run build
```

> Las pruebas de integración ejecutan `backend/sql/schema.sql`, que borra tablas; por eso solo aceptan bases **locales**.

## Estructura del repositorio

```text
backend/            API en FastAPI (app/), esquema SQL (sql/) y pruebas (tests/)
frontend/           Aplicación React (src/)
docs/               Visión, requerimientos, arquitectura y modelo de datos
Dockerfile          Imagen única: compila el front y lo sirve desde el backend
docker-compose.yml  Ejecución local
```

## Licencia

[MIT](./LICENSE).

## Créditos

Proyecto creado para el hackatón de **CoDi y Pey**. Los cobros se realizan con CoDi a través de la API de [Pey](https://docs.pey.mx).
