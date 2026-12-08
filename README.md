# DiVi

**Una mesa. Una cuenta. Cada quien paga lo suyo.**

[![Licencia: MIT](https://img.shields.io/github/license/Dar1kato/Divi)](./LICENSE)
[![Demo en vivo](https://img.shields.io/badge/demo-en_vivo-brightgreen)](https://divi-58zy.onrender.com/)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

DiVi es un prototipo web para simplificar las cuentas compartidas en restaurantes. El operador abre una cuenta, comparte un QR y cada comensal registra cuánto consumió y qué propina quiere dejar. Así, dividir la cuenta deja de ser una tarea para toda la mesa.

> ¡El demo de la aplicación ya está disponible en [https://divi-58zy.onrender.com/](https://divi-58zy.onrender.com/)!

## El problema

Cuando varias personas comparten mesa, cobrar por separado puede significar cálculos repetidos, propinas confusas, varias tarjetas y recibos, y más trabajo para el personal.

## La propuesta

DiVi organiza el multicobro desde una sola cuenta: cada persona registra su parte, el operador revisa los importes y la plataforma prepara el flujo para cobrar individualmente mediante CoDi y la API de Pey.

## ¿Cómo funciona?

1. El operador crea una cuenta para la mesa.
2. DiVi genera un QR para que los comensales se unan desde su celular.
3. Cada comensal registra su número, consumo y propina; el operador también puede capturar los datos manualmente.
4. El operador revisa el resumen y confirma la cuenta.
5. La cuenta y sus comensales se guardan en la base de datos.

## Lo que ya puedes probar

- Registro de comensales por QR o captura manual.
- Cuentas de 2 a 20 personas, con validación para evitar números duplicados.
- Propina individual y totales calculados en el backend usando centavos enteros.
- Actualización en tiempo real del panel del operador mediante WebSockets.
- Revisión y confirmación de la cuenta antes de guardarla en PostgreSQL.
- Creación de notificaciones push para los cobros generados con CoDi.

## Documentación

> *Se recomienda leer la documentación del proyecto antes de empezar a desarrollar.*

- [Visión, problema y alcance](docs/01-vision.md)
- [Requerimientos e historias de usuario](docs/02-requerimientos.md)
- [Arquitectura](docs/03-arquitectura.md)
- [Modelo de datos](docs/04-modelado-datos.md)

## Tecnología

| Capa | Herramientas |
| --- | --- |
| Interfaz | React, Vite y Tailwind CSS |
| API y tiempo real | Python, FastAPI y WebSockets |
| Persistencia | PostgreSQL, con conexión a Supabase |
| Despliegue | Render |
| Desarrollo local | Docker Compose |

## Despliegue local

Estas instrucciones permiten ejecutar una copia local para desarrollar y probar cambios. Necesitas Docker con Docker Compose y una base PostgreSQL preparada con las tablas del [modelo de datos](docs/04-modelado-datos.md).

1. Crea tu archivo local de configuración:

   ```bash
   cp .env.example .env
   ```

2. Agrega a `.env` los secretos solicitados.

3. Construye y levanta la aplicación:

   ```bash
   docker compose up --build
   ```

4. Abre [http://localhost:8000](http://localhost:8000) para usar tu copia local.

Para detener la aplicación:

```bash
docker compose down
```

## Pruebas y desarrollo

Backend:

```bash
cd backend
uv sync --group dev
uv run pytest
```

Frontend:

```bash
cd frontend
npm ci
npm run lint
npm run build
```
