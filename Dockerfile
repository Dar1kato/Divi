# syntax=docker/dockerfile:1

# ---- 1) Front: compila Vite a archivos estáticos ----------------------------
FROM node:22-slim AS front
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/public ./public
COPY frontend/src ./src
# Sin VITE_API_URL / VITE_PUBLIC_URL: el front usa su mismo origen (ver src/services/api.js).
RUN npm run build

# ---- 2) Backend (FastAPI) + front compilado ---------------------------------
FROM python:3.15-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

# La disposición /app/backend + /app/frontend/dist es la misma que en el repo
# (backend/ y frontend/dist/), que es donde main.py busca el front compilado.
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/app ./app
COPY --from=front /app/dist /app/frontend/dist

RUN useradd --system --no-create-home divi
USER divi

ENV PATH="/app/backend/.venv/bin:$PATH"
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/salud', timeout=3)"

# UN SOLO proceso (sin --workers): las sesiones de captura viven en memoria.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]