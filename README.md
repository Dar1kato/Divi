# DiVi

> **Una mesa. Una cuenta. Cada quien paga lo suyo.**

DiVi es un prototipo web para simplificar las cuentas compartidas en restaurantes. El operador abre una cuenta, comparte un QR y cada comensal registra cuánto consumió y qué propina quiere dejar. Así, dividir la cuenta deja de ser una tarea para toda la mesa.

## El problema

Cuando varias personas comparten mesa, cobrar por separado puede significar cálculos repetidos, propinas confusas, varias tarjetas y recibos, y más trabajo para el personal.

## La propuesta

DiVi organiza el multicobro desde una sola cuenta: cada persona registra su parte, el operador revisa los importes y la plataforma prepara el flujo para cobrar individualmente mediante CoDi y Pey.

## ¿Cómo funciona?

1. El operador crea una cuenta para la mesa.
2. DiVi genera un QR para que los comensales se unan desde su celular.
3. Cada comensal registra su número, consumo y propina; el operador también puede capturar los datos manualmente.
4. El operador revisa el resumen y confirma la cuenta.
5. La cuenta y sus comensales se guardan en la base de datos.

![Flujo de DiVi](docs/diagramas/DiVi_Diagrama_Flujo.png)

## Lo que ya puedes probar

- Registro de comensales por QR o captura manual.
- Cuentas de 2 a 20 personas, con validación para evitar números duplicados.
- Propina individual y totales calculados en el backend usando centavos enteros.
- Actualización en tiempo real del panel del operador mediante WebSockets.
- Revisión y confirmación de la cuenta antes de guardarla en PostgreSQL.

### Estado del prototipo

La experiencia de captura y confirmación está implementada. La integración para enviar cobros reales con Pey/CoDi, procesar webhooks de pago y mostrar el cierre de la cuenta es el siguiente paso; todavía no está conectada al flujo de la interfaz.

## Tecnología

| Capa | Herramientas |
| --- | --- |
| Interfaz | React, Vite y Tailwind CSS |
| API y tiempo real | Python, FastAPI y WebSockets |
| Persistencia | PostgreSQL, con conexión a Supabase |
| Despliegue del prototipo | Docker Compose |

## Prueba el prototipo

Necesitas Docker con Docker Compose y una base PostgreSQL preparada con las tablas del [modelo de datos](docs/04-modelado-datos.md).

1. Crea tu archivo local de configuración:

   ```bash
   cp .env.example .env
   ```

2. Agrega a `.env` tu `DATABASE_URL` de PostgreSQL. Mantén ese archivo local: **no lo subas al repositorio ni compartas credenciales**.

3. Construye y levanta la aplicación:

   ```bash
   docker compose up --build
   ```

4. Abre [http://localhost:8000](http://localhost:8000).

Para una demostración desde otro dispositivo, puedes habilitar el túnel temporal de Cloudflare:

```bash
docker compose --profile tunnel up -d --build
docker compose logs -f tunnel
```

El enlace `trycloudflare.com` es temporal y puede cambiar al reiniciar el túnel. Para detener los servicios:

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

## Documentación

- [Visión, problema y alcance](docs/01-vision.md)
- [Requerimientos e historias de usuario](docs/02-requerimientos.md)
- [Arquitectura](docs/03-arquitectura.md)
- [Modelo de datos](docs/04-modelado-datos.md)

---

**DiVi busca que dividir la cuenta sea tan fácil como escanear un QR.**
