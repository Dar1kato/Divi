# Visión del proyecto

## Problemática

En un restaurante, dividir la cuenta entre varias personas suele ser lento y propenso a errores: alguien tiene que calcular cuánto debe cada quien, repartir la propina, cobrar uno por uno y comprobar que nadie quedó sin pagar. El mesero pierde tiempo en cada mesa y el comensal recibe cuentas confusas.

Además, **CoDi** (Cobro Digital de Banxico) permite cobrar desde el celular sin tarjeta ni efectivo, pero su uso entre usuarios y comercios sigue siendo bajo. Falta una herramienta cotidiana que lo haga práctico.

## Solución

**DiVi** es una aplicación web que permite dividir la cuenta de un restaurante y cobrar a cada comensal con **CoDi**, a través de la API de **Pey**.

El flujo, de principio a fin:

1. El **operador** (mesero) abre una cuenta nueva y la pantalla muestra un código **QR**.
2. Cada **comensal** escanea el QR con su celular y captura su teléfono, su monto y su propina. No necesita instalar nada ni crear una cuenta.
3. Los datos aparecen **en tiempo real** en la pantalla del operador, que puede revisarlos, agregar o quitar personas y confirmar la cuenta.
4. Al confirmar, DiVi guarda la cuenta y manda un **cobro push de CoDi** a cada comensal, que lo aprueba desde su app bancaria.
5. Pey avisa a DiVi cuando alguien paga, y el operador ve el estado de cada cobro al instante. Cuando todos pagan, la cuenta se cierra sola.

## Misión

Facilitar el cobro de cuentas compartidas en restaurantes mediante CoDi, y de paso promover el uso de este método de pago entre comensales y comercios.

## Objetivo

Reducir el tiempo y los errores al cobrar una cuenta dividida, automatizando el registro, el cálculo de propinas y el seguimiento de cada pago, con una operación sencilla para el mesero y sin fricción para el comensal.

## Usuarios

| Usuario | Qué hace en DiVi |
|---|---|
| **Operador** (mesero o encargado) | Abre la cuenta, supervisa a los comensales, confirma, ve el estado de los cobros y reintenta los que fallen. Es quien tiene el control; el comensal nunca confirma ni cobra. |
| **Comensal** | Escanea el QR, captura sus datos y aprueba el cobro en su app bancaria. Necesita tener CoDi habilitado. |

## Alcance

### Dentro del alcance

- Cuentas de **2 a 20 comensales**, con teléfonos únicos por cuenta.
- Registro por **QR** (autoservicio del comensal) y alta manual por el operador.
- **Propina individual**: cada comensal elige su porcentaje (0 a 99 %).
- **Actualización en tiempo real** de la pantalla del operador (WebSocket).
- **Cobros push de CoDi** vía la API de Pey, uno por comensal.
- **Seguimiento de pagos**: confirmación por webhook de Pey (con firma verificada), consulta de respaldo con «Verificar pagos» y marcado automático de cobros vencidos.
- **Reintento** de cobros fallidos o vencidos, sin riesgo de cobrar dos veces.
- Registro de cuentas, clientes y cobros en una base de datos Postgres.
- **Modo demo seguro**: se puede mostrar el producto en público con CoDi en vivo sin que nadie pueda enviar cobros a números ajenos.

### Fuera del alcance (por ahora)

- **Login de operadores y registro de empresas.** El prototipo no autentica operadores; cada cuenta abierta queda protegida por un token secreto de sesión. Es el primer paso para llevarlo a producción.
- **Integración con sistemas de punto de venta.** DiVi no lee el total del recibo: cada comensal declara su monto, y el operador lo supervisa.
- **Pagos mixtos** (parte con CoDi y parte con efectivo o tarjeta) y marcar una parte como «pagada fuera del sistema».
- **Comprobantes fiscales o recibos impresos.** El registro de cada operación queda en la base de datos.
- **Bitácora de auditoría** con usuario y fecha de cada acción.
- **Panel de administración** y reportes.

## Estado del prototipo

Todo el flujo descrito en la sección «Solución» está implementado y probado. La demo pública se puede ejecutar de tres formas (variable `PEY_MODO`):

| Modo | Qué hace |
|---|---|
| `simulado` | No llama a Pey ni cobra nada. Los cobros y pagos se simulan. Ideal para desarrollar y para que cualquiera pruebe la demo. |
| `demo` | Cobros **reales** de CoDi solo a una lista de teléfonos autorizados por el equipo; a todos los demás se les simula el cobro. |
| `real` | Cobros reales a todos los números. Es el modo del producto final. |

## Supuestos y riesgos

- Los comensales tienen CoDi habilitado en su banca móvil.
- **Pey no avisa cuando un cobro se rechaza o vence**, solo cuando se paga; por eso DiVi calcula los vencimientos por tiempo (6 minutos) y confirma con Pey antes de marcar un cobro como «No pagado».
- Las capturas en curso viven en la memoria del servidor: un reinicio las pierde. Para el prototipo se ejecuta una sola instancia.
- Pey limita las llamadas a su API por periodo; una mesa de 20 personas genera 20 llamadas.
