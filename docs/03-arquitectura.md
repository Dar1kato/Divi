# Arquitectura

Este documento explica cómo está construido DiVi, cómo se conectan sus piezas y por qué se tomaron las decisiones principales. El modelo de datos está en [`04-modelado-datos.md`](04-modelado-datos.md).

## 1. Vista general

```mermaid
flowchart LR
    subgraph Dispositivos
        OP["Navegador del operador"]
        CM["Celular del comensal<br/>(página del QR)"]
        BK["App bancaria del comensal<br/>(CoDi)"]
    end
    subgraph Servidor["Servidor (contenedor Docker)"]
        FE["Front compilado<br/>React + Vite"]
        API["Backend FastAPI<br/>REST + WebSocket"]
        MEM[("Sesiones en memoria<br/>capturas en curso")]
    end
    DB[("Postgres<br/>Supabase")]
    PEY["API de Pey / CoDi"]

    OP -->|"HTTP y WebSocket"| API
    CM -->|"HTTP"| API
    API -. "entrega" .-> FE
    API --- MEM
    API -->|"SQL (psycopg)"| DB
    API -->|"POST /codi/pn<br/>GET /transaction"| PEY
    PEY -->|"webhook de pago"| API
    PEY -->|"push CoDi"| BK
```

Un solo contenedor sirve la interfaz (ya compilada) y la API desde el mismo origen, por lo que el navegador solo habla con un servidor. La base de datos y Pey son servicios externos.

**Idea central:** el backend decide todo lo importante (validaciones, montos, propinas, permisos) y el front solo muestra lo que recibe. El front nunca suma dinero.

## 2. Componentes

### Frontend (`frontend/`)

React 19 con Vite, Tailwind y React Router. `qrcode.react` dibuja el QR.

| Pieza | Función |
|---|---|
| `pages/Clientes`, `Confirmacion`, `Cobros` | Las tres pantallas del operador |
| `pages/Unirse` | Página pública que abre el QR en el celular del comensal |
| `context/SesionOperadorProvider` | Crea la sesión, guarda sus credenciales en `sessionStorage`, mantiene el WebSocket (con reconexión) y expone las acciones a las pantallas |
| `services/api.js` | Único punto de contacto con el backend |
| `logic/clientes.js` | Validación de formularios (el backend vuelve a validar siempre) |

### Backend (`backend/app/`)

FastAPI sobre uvicorn, Python 3.15.

| Módulo | Responsabilidad |
|---|---|
| `main.py` | Endpoints HTTP y WebSocket; sirve el front compilado; tarea de fondo de vencimientos |
| `schemas.py` | Validación de lo que llega del exterior (Pydantic) |
| `sesiones.py` | La «mesa abierta» en memoria, sus tokens y el aviso por WebSocket |
| `dinero.py` | Aritmética de dinero en centavos y propinas |
| `db.py` | Todo lo que se lee o escribe en Postgres, en transacciones |
| `codi.py` | Cliente de la API de Pey: pedir cobros, consultar transacciones, verificar webhooks y simular |
| `cobros.py` | Orquesta el cobro a cada comensal y el cierre de cada cobro (pago, vencimiento, verificación) |

### Servicios externos

- **Supabase (Postgres):** guarda cuentas, clientes y cobros. El backend se conecta con `psycopg` (conexión directa) y no con `supabase-py`, porque se necesitan transacciones reales y las tablas tienen RLS activo sin políticas.
- **Pey / CoDi:** crea los cobros push (`POST /codi/pn`), avisa de los pagos por webhook y permite consultar una transacción (`GET /transaction/{id}`).

## 3. Flujos principales

### 3.1 Registro por QR

```mermaid
sequenceDiagram
    actor Op as Operador
    actor Co as Comensal
    participant FE as Front
    participant API as Backend

    Op->>FE: Abre la app
    FE->>API: POST /api/sesiones
    API-->>FE: id publico y operador_token
    FE->>API: WebSocket /ws/sesiones/id (con el token)
    API-->>FE: snapshot inicial
    Note over FE: Dibuja el QR con la direccion /unirse/id
    Co->>API: Escanea el QR y envia el formulario
    API->>API: Valida y agrega a la sesion
    API-->>Co: Recibo con consumo, propina y total
    API-->>FE: snapshot actualizado por WebSocket
```

### 3.2 Confirmación y cobro

```mermaid
sequenceDiagram
    actor Op as Operador
    participant API as Backend
    participant DB as Postgres
    participant Pey as API de Pey
    participant Banco as App bancaria

    Op->>API: POST /confirmar con la version revisada
    API->>API: Valida version y minimo de comensales
    API->>DB: crear_cuenta (cuenta y clientes, una transaccion)
    DB-->>API: cuenta_id y id de cada cliente
    API-->>Op: Cuenta confirmada
    Note over API: Segundo plano, hasta 4 cobros a la vez
    loop Por cada comensal
        API->>DB: iniciar_cobro (reserva, estado enviando)
        API->>Pey: POST /codi/pn
        Pey-->>API: transactionId y codiId
        API->>DB: marcar_cobro_enviado (vence en 6 minutos)
        API-->>Op: WebSocket: Esperando pago
        Pey->>Banco: Notificacion push CoDi
    end
```

El cobro se **reserva en la base antes de llamar a Pey**. Si dos peticiones intentan cobrar al mismo comensal, solo una gana. Si Pey acepta pero la base no puede registrarlo, el cliente queda bloqueado en «enviando» para que un reintento no cobre dos veces, y el caso se registra como `CRITICAL` en el log.

### 3.3 Pago

```mermaid
sequenceDiagram
    actor Co as Comensal
    participant Banco as App bancaria
    participant Pey as API de Pey
    participant API as Backend
    participant DB as Postgres
    actor Op as Operador

    Co->>Banco: Aprueba el cobro
    Banco->>Pey: Pago CoDi
    Pey->>API: POST /api/pey/webhook (con firma)
    API->>API: Verifica la firma sobre el cuerpo crudo
    API->>DB: marcar_cobro_pagado (idempotente)
    API-->>Op: WebSocket: Pagado
    Note over API,DB: Si ya pagaron todos, la cuenta pasa a cerrada
```

### 3.4 Vencimientos y verificación

Pey solo conoce los estados `PENDING` y `PAID`: **no avisa cuando un cobro se rechaza o vence.** DiVi lo resuelve así:

```mermaid
flowchart TD
    A["Cada 30 segundos: cobros enviados<br/>cuya hora de vencimiento ya pasó"] --> B["Consultar la transacción en Pey"]
    B -->|"PAID"| C["Registrar el pago"]
    B -->|"PENDING"| D["Marcar como No pagado"]
    B -->|"No se pudo consultar"| E["Dejarlo como está<br/>y reintentar en el siguiente barrido"]
```

El botón **Verificar pagos** del operador hace la misma consulta bajo demanda para los cobros que siguen esperando, por si un webhook no llegó.

## 4. Estados de un cliente

```mermaid
stateDiagram-v2
    [*] --> pendiente
    pendiente --> enviando: iniciar_cobro
    enviando --> cobro_enviado: Pey acepta
    enviando --> error: Pey rechaza o falla
    cobro_enviado --> pagado: webhook o verificacion
    cobro_enviado --> expirado: vence sin pago
    expirado --> pagado: pago tardio
    error --> enviando: reintentar
    expirado --> enviando: reintentar
    pagado --> [*]
```

| Estado | Pantalla | Significado |
|---|---|---|
| `pendiente` | En espera | Guardado, sin cobro todavía |
| `enviando` | Enviando… | Cobro reservado; se está llamando a Pey |
| `cobro_enviado` | Esperando pago | Pey aceptó; la persona aún no aprueba |
| `pagado` | Pagado | Final feliz |
| `expirado` | No pagado | Venció sin pago (o la persona lo rechazó) |
| `error` | Error al enviar | Pey rechazó o falló el envío |

## 5. Interfaz de la API

| Ruta | Quién | Función |
|---|---|---|
| `GET /api/salud` | cualquiera | Comprobación de vida (la usa Docker) |
| `POST /api/sesiones` | cualquiera | Abre una cuenta; devuelve `id` y `operador_token` |
| `GET /api/sesiones/{id}/info` | cualquiera | ¿Sigue abierta la cuenta? (página del QR) |
| `POST /api/sesiones/{id}/clientes` | quien tenga el id (QR) | El comensal se registra |
| `POST /api/sesiones/{id}/clientes/manual` | operador | Alta manual |
| `DELETE /api/sesiones/{id}/clientes/{cid}` | operador | Quita a un comensal |
| `WS /ws/sesiones/{id}?t=token` | operador | Tiempo real |
| `POST /api/sesiones/{id}/confirmar` | operador | Guarda en la base y empieza a cobrar |
| `POST /api/sesiones/{id}/cobros/reintentar` | operador | Reintenta fallidos y vencidos |
| `POST /api/sesiones/{id}/cobros/verificar` | operador | Consulta a Pey los cobros pendientes |
| `POST /api/pey/webhook` | Pey, con firma | Aviso de pago |

La documentación interactiva de FastAPI está en `/docs` al ejecutar el backend.

### WebSocket

El servidor manda al operador un **snapshot** (el estado completo de la cuenta) al conectarse y tras cada cambio; el cliente simplemente reemplaza lo que tenía. Si se pierde un mensaje, el siguiente lo corrige.

```json
{
  "id": "…", "version": 3, "estado": "confirmada", "cuenta_id": 42,
  "cuenta_cerrada": false, "modo_pey": "demo", "min_clientes": 2, "max_clientes": 20,
  "clientes": [{
    "id": "…", "numero": "8331746491", "monto": "100.00", "propina_pct": 10,
    "propina": "10.00", "total": "110.00", "origen": "qr",
    "estado_pago": "cobro_enviado", "simulado": false,
    "error": null, "expira_en": "2026-12-10T18:30:00+00:00"
  }],
  "totales": { "monto": "100.00", "propina": "10.00", "total": "110.00" }
}
```

El dinero viaja como **texto** ya calculado por el backend. La conexión se cierra con el código **4404** si la sesión no existe y **4401** si el token es incorrecto; el front interpreta ambos como «abrir una cuenta nueva».

### Respuestas del webhook

Pey reintenta cuando no recibe un 2xx, así que solo se responde un error cuando reintentar puede ayudar.

| Situación | Respuesta |
|---|---|
| Firma inválida o mensaje de hace más de 5 minutos | 401 |
| Falta `PEY_WEBHOOK_SECRET` | 503 (nunca se acepta un mensaje que no se pueda verificar) |
| Evento de otro tipo, datos incompletos o monto menor al cobrado | 200, ignorado |
| `transactionId` desconocido o evento repetido | 200, sin cambios (idempotente) |
| Pago registrado | 200 |
| Falla la base de datos | 500 (Pey lo reenviará) |

## 6. Seguridad

- **Dos credenciales por cuenta.** El *id* va en el QR y solo permite registrarse; el *operador_token* (secreto, solo en el navegador del operador) es necesario para ver la lista, borrar, confirmar, reintentar y verificar.
- **Secretos solo en el backend.** `DATABASE_URL`, `PEY_API_KEY` y `PEY_WEBHOOK_SECRET` viven en variables de entorno. Nada con prefijo `VITE_` puede ser secreto, porque queda incrustado en el JavaScript público.
- **Webhook firmado.** Se verifica con el estándar *Standard Webhooks* (HMAC-SHA256) sobre el cuerpo crudo; se rechazan firmas falsas, cuerpos alterados y mensajes viejos.
- **RLS en Postgres.** Las tablas tienen Row Level Security sin políticas: la clave pública de Supabase no puede leerlas ni escribirlas. El backend entra con su propia conexión.
- **Demo pública segura.** En modo `demo` solo los teléfonos autorizados reciben cobros reales, y hay un tope de 300 cuentas abiertas a la vez.
- **Limitación conocida:** el prototipo no autentica operadores; cualquiera puede abrir sus propias cuentas (no puede ver las de otros).

## 7. Modos de operación de Pey

`PEY_MODO` decide si los cobros son reales. Cada comensal recibe un cobro real o simulado según su teléfono:

| Modo | ¿Llama a Pey? | Uso |
|---|---|---|
| `simulado` (por defecto) | Nunca | Desarrollo y demos sin riesgo |
| `demo` | Solo para los teléfonos de `PEY_NUMEROS_REALES` | Demo pública con CoDi en vivo |
| `real` | Siempre | Producto final |

En los cobros simulados, `PEY_SIMULADO_PAGA_EN` los «paga» solos tras N segundos y `PEY_SIMULADO_EXPIRA_EN` acorta su vigencia, para ver el ciclo completo. Un teléfono que termina en `0000` nunca paga, uno en `9999` simula un rechazo de Pey y uno en `8888` simula el límite de llamadas. Los identificadores simulados empiezan con `SIM-`, así que nunca se confunden con los reales ni se consultan en Pey. La pantalla de Cobros muestra un aviso cuando el modo no es `real`.

## 8. Despliegue

```mermaid
flowchart LR
    GH["Repositorio<br/>GitHub"] -->|"CI: lint, build, pytest"| CI["GitHub Actions"]
    GH -->|"Dockerfile"| R["Contenedor<br/>(Render)"]
    R --> S[("Postgres<br/>Supabase")]
    R <-->|"API y webhook"| P["Pey / CoDi"]
```

- **Imagen Docker en dos etapas:** la primera compila el front con Node 22; la segunda arma el backend con Python 3.15, copia ahí el front compilado y corre como usuario sin privilegios, con un `HEALTHCHECK` en `/api/salud`.
- **Un solo proceso de uvicorn.** Las capturas en curso viven en memoria, así que no se pueden repartir entre varias réplicas.
- **Webhook:** se registra en el portal de Pey con la URL fija del despliegue (`https://<dominio>/api/pey/webhook`). Pey permite **un solo webhook por API key**.
- **CI (GitHub Actions):** el front pasa lint y build; el backend instala dependencias y corre las pruebas.
- **Variables de entorno:** ver el [README](../README.md) y `.env.example`.

## 9. Decisiones de diseño

| Decisión | Motivo |
|---|---|
| Dinero en **centavos enteros** | Los decimales flotantes no son exactos; en cobros no se puede perder un centavo |
| **Sesión en memoria** hasta confirmar | Es rápido y evita llenar la base de cuentas a medias; se paga con la pérdida de capturas si el servidor se reinicia |
| **Snapshots completos** por WebSocket | Más simple y robusto que mandar cambios parciales |
| **`psycopg` y no `supabase-py`** | Transacciones reales y compatibilidad con RLS sin políticas |
| **Reservar el cobro antes de llamar a Pey** | Impide cobrar dos veces ante dobles clics o reintentos; Pey no ofrece una clave de idempotencia |
| **Tabla `cobro` aparte**, un intento por fila | Un reintento no pierde el historial, y un webhook tardío de un intento viejo siempre encuentra a su dueño |
| **Control de versión** al confirmar | Si alguien se registra mientras el operador revisa, la confirmación se rechaza |
| **Consultar a Pey antes de marcar «No pagado»** | Un webhook perdido no debe mostrarse como impago |
| **Modo `demo` con lista de teléfonos** | Permite mostrar CoDi en vivo en una URL pública sin que nadie envíe cobros a números ajenos |

## 10. Limitaciones y siguientes pasos

1. Autenticación de operadores y registro de empresas, cada una con su cuenta bancaria.
2. Guardar las sesiones de captura fuera de la memoria (por ejemplo en Redis o en la base) para poder escalar a varias réplicas.
3. Marcar una parte como pagada fuera del sistema.
4. Bitácora persistente de operaciones.
5. Comparar la suma de las partes con el total del recibo.
6. Cuenta regresiva visible del vencimiento de cada cobro.

## 11. Diagramas del diseño original

Estos diagramas (hechos en draw.io) muestran el **diseño original** del producto final. Difieren del prototipo en dos puntos: incluyen el inicio de sesión con Supabase Auth (fuera del alcance actual) y hablan de un «WebSocket Pey», cuando en realidad Pey avisa por webhook y el WebSocket es el del propio backend. El flujo vigente es el de las secciones 3 y 4.

![Diagrama de flujo del diseño original](diagramas/DiVi_diagrama_flujo.drawio.svg)

![Diagrama del proceso de cobros](diagramas/DiVi_diagrama_cobros.drawio.svg)
