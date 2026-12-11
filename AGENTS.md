# Guía para colaboradores y agentes de código

DiVi divide la cuenta de un restaurante y cobra a cada comensal con CoDi (API de Pey).
Antes de cambiar código, lee `docs/03-arquitectura.md` y `docs/04-modelado-datos.md`.

## Estructura

- `backend/`: FastAPI + psycopg (Python ≥ 3.15, gestor `uv`). Lógica en `backend/app/`.
- `frontend/`: React + Vite + Tailwind (Node 22).
- `backend/sql/schema.sql`: esquema de Postgres. **Borra las tablas** al ejecutarse.

## Comandos

```bash
cd backend && uv sync --group dev && uv run pytest        # pruebas del backend
cd backend && uv run uvicorn app.main:app --reload         # backend en :8000
cd frontend && npm ci && npm run lint && npm run build     # revisión del frontend
cd frontend && npm run dev                                  # front en :5173 (proxy a :8000)
```

Las pruebas de integración con Postgres se saltan solas; para correrlas define
`TEST_DATABASE_URL` apuntando a una base **local** (ver `backend/tests/test_db.py`).

## Reglas que no se deben romper

1. **Dinero en centavos enteros** (`int`). Nunca `float`. Solo se convierte a pesos al hablar con Pey.
2. **El backend es la fuente de verdad** del dinero: el front solo muestra los textos que recibe.
3. **Nunca cobrar dos veces:** todo cobro se reserva en la base (`db.iniciar_cobro`) antes de llamar a Pey.
4. **Secretos solo en el backend** (`.env`). Nada con prefijo `VITE_` puede ser secreto.
5. El webhook de Pey **siempre** se verifica con su firma (`PEY_WEBHOOK_SECRET`).
6. Si cambias el esquema, actualiza `backend/sql/schema.sql`, `docs/04-modelado-datos.md` y las pruebas.
7. Todo cambio debe dejar en verde `pytest`, `npm run lint` y `npm run build`.

## Modos de Pey (`PEY_MODO`)

`simulado` (por defecto, no cobra) · `demo` (cobros reales solo a `PEY_NUMEROS_REALES`) · `real` (todos).
