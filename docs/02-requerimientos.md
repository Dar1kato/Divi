# Requerimientos

Estado: Implementado y probado · Pendiente (fuera del alcance del prototipo).

## Historias de usuario

| ID | Historia | Estado |
|---|---|---|
| HU-01 | Como **operador**, quiero abrir una cuenta nueva y mostrar un QR, para que los comensales se registren solos. | Implementado |
| HU-02 | Como **comensal**, quiero registrar mi teléfono, mi monto y mi propina desde mi celular, sin instalar nada, para que me cobren solo lo mío. | Implementado |
| HU-03 | Como **operador**, quiero agregar o quitar comensales a mano, para atender a quien no pueda usar el QR o corregir errores. | Implementado |
| HU-04 | Como **operador**, quiero revisar el desglose de la cuenta antes de confirmar, para evitar cobrar de más o de menos. | Implementado |
| HU-05 | Como **comensal**, quiero recibir el cobro como notificación push de CoDi en mi banca móvil, para pagar con un par de toques. | Implementado |
| HU-06 | Como **operador**, quiero ver en tiempo real el estado del cobro de cada comensal, para saber quién ya pagó. | Implementado |
| HU-07 | Como **operador**, quiero reintentar los cobros que fallaron o vencieron sin riesgo de cobrar dos veces. | Implementado |
| HU-08 | Como **operador**, quiero verificar los pagos con un botón, por si una notificación automática no llegó. | Implementado |
| HU-09 | Como **operador**, quiero iniciar sesión con mi usuario, para que solo personal autorizado opere cuentas. | Pendiente |
| HU-10 | Como **operador**, quiero marcar una parte como pagada fuera del sistema (efectivo o tarjeta), para cerrar la cuenta aunque alguien no use CoDi. | Pendiente |

## Requisitos funcionales

### Captura

| ID | Requisito | Estado |
|---|---|---|
| RF-01 | El operador puede abrir una cuenta nueva; el sistema le asigna un identificador público (para el QR) y un token secreto (para operarla). | Implementado |
| RF-02 | El comensal se registra desde el QR con su teléfono (capturado dos veces para confirmarlo), su monto y su propina. | Implementado |
| RF-03 | El operador puede agregar comensales a mano y eliminar a cualquiera de la lista. | Implementado |
| RF-04 | Una cuenta admite de **2 a 20** comensales. Los teléfonos no se repiten dentro de la cuenta. El backend valida todo, aunque el front también lo haga. | Implementado |
| RF-05 | El teléfono tiene exactamente 10 dígitos; el monto es mayor a cero con máximo 2 decimales; la propina es un porcentaje entero de 0 a 99. | Implementado |
| RF-06 | Tras registrarse, el comensal ve un recibo con su consumo, su propina y su total. | Implementado |

### Verificación y confirmación

| ID | Requisito | Estado |
|---|---|---|
| RF-07 | Antes de confirmar, el operador ve por comensal el número, el monto, la propina y el total, y los totales de la cuenta (con y sin propina). Los cálculos los hace el backend. | Implementado |
| RF-08 | Si la lista cambia mientras el operador la revisa (alguien se registra o se elimina), la confirmación se rechaza y debe revisar de nuevo. | Implementado |
| RF-09 | Al confirmar, la cuenta y todos sus clientes se guardan en una sola transacción. Después de confirmar, la lista ya no se puede editar. | Implementado |
| RF-10 | El total a cobrar por comensal (monto más propina) no puede superar $1,000,000, el máximo que acepta Pey. | Implementado |

### Cobros y pagos

| ID | Requisito | Estado |
|---|---|---|
| RF-11 | El sistema pide a Pey un cobro push de CoDi por comensal, por el monto más la propina. Se atienden hasta 4 comensales a la vez. | Implementado |
| RF-12 | Antes de llamar a Pey, el cobro se reserva en la base de datos. Un comensal nunca puede tener dos cobros vivos, ni siquiera ante un doble clic o un reintento. | Implementado |
| RF-13 | El error de un comensal no detiene a los demás. El operador puede reintentar los fallidos o vencidos. | Implementado |
| RF-14 | El sistema recibe el webhook de pago de Pey, verifica su firma, ignora los eventos repetidos y marca al comensal como pagado. | Implementado |
| RF-15 | Un cobro enviado que supera su tiempo de vigencia (6 minutos) sin pagarse pasa a «No pagado». Antes de marcarlo, el sistema consulta a Pey por si el pago se perdió en el camino. | Implementado |
| RF-16 | El operador puede pulsar «Verificar pagos» para consultar a Pey el estado de los cobros pendientes. | Implementado |
| RF-17 | Cuando todos los comensales pagan, la cuenta se cierra automáticamente y el operador ve un aviso. | Implementado |

### Seguimiento en tiempo real

| ID | Requisito | Estado |
|---|---|---|
| RF-18 | La pantalla del operador se actualiza sin recargar (WebSocket) con cada registro, cobro y pago. Si la conexión se cae, se reconecta sola. | Implementado |
| RF-19 | Cada comensal muestra uno de estos estados: **En espera**, **Enviando**, **Esperando pago**, **Pagado**, **No pagado** o **Error al enviar**, con el motivo del error y la hora de vencimiento. | Implementado |

### Pendientes (fuera del alcance del prototipo)

| ID | Requisito | Estado |
|---|---|---|
| RF-20 | Inicio de sesión de operadores y registro de empresas con su propia cuenta bancaria. | Pendiente |
| RF-21 | Marcar una parte como pagada fuera del sistema. | Pendiente |
| RF-22 | Bitácora persistente de operaciones, con usuario y fecha. | Pendiente |
| RF-23 | Comparar la suma de las partes con el total del recibo del restaurante. | Pendiente |
| RF-24 | Cuenta regresiva visible del tiempo que le queda a cada cobro. | Pendiente |

## Requisitos no funcionales

| ID | Requisito | Estado |
|---|---|---|
| RNF-01 | **Exactitud del dinero.** Todo el dinero se maneja en centavos enteros; nunca con decimales flotantes. | Implementado |
| RNF-02 | **Consistencia.** Las escrituras relacionadas ocurren en una sola transacción: o se guarda todo o nada. | Implementado |
| RNF-03 | **Respuesta.** Los cambios deben verse en la pantalla del operador en menos de 3 segundos. Objetivo de diseño; no se midió formalmente. | ◐ |
| RNF-04 | **Usabilidad móvil.** La página del QR está pensada para celular y no requiere instalar ni crear cuenta. | Implementado |
| RNF-05 | **Seguridad.** Los secretos (API key de Pey, base de datos) viven solo en el backend. El webhook exige firma válida. Las acciones del operador exigen un token secreto. Las tablas tienen RLS activo. | Implementado |
| RNF-06 | **Seguridad de la demo pública.** El modo demo solo cobra de verdad a los teléfonos autorizados, y hay un tope de cuentas abiertas a la vez. | Implementado |
| RNF-07 | **Mantenibilidad.** Código dividido en módulos con una responsabilidad cada uno, y pruebas automáticas (más de 100) que se ejecutan en CI. | Implementado |
| RNF-08 | **Observabilidad.** Los errores de Pey y de la base de datos se registran en el log del servidor, con el `requestId` de Pey. No hay aún una bitácora persistente. | ◐ |

## Reglas de negocio

| ID | Regla |
|---|---|
| RN-01 | El backend es la fuente de verdad del dinero. El front solo muestra los montos que recibe, ya calculados. |
| RN-02 | Una cuenta confirmada no se puede editar. |
| RN-03 | Un cobro solo se marca como pagado con un webhook de firma válida, o cuando Pey confirma en una consulta que está pagado. |
| RN-04 | Un pago por **menos** de lo cobrado no se registra. Uno por más sí, por si Pey reporta el monto con alguna comisión. Se revisará tras las primeras pruebas reales. |
| RN-05 | Un pago que llega después de haber marcado el cobro como «No pagado» se acepta. |
| RN-06 | El QR solo permite registrarse como comensal. Ver la lista, borrar, confirmar, reintentar y verificar exigen el token secreto del operador. |
| RN-07 | **Pey no informa rechazos ni vencimientos.** Un cobro rechazado y uno vencido se ven igual: «No pagado». El vencimiento se calcula con la hora de envío más 6 minutos. |
| RN-08 | Cuando un cobro no se pudo enviar, el operador ve el motivo y puede reintentar. Si el resultado fue incierto (se agotó la espera de Pey), debe revisar primero en el portal de Pey para no cobrar dos veces. |
| RN-09 | La cuenta se cierra automáticamente cuando todos sus comensales están pagados. |
| RN-10 | En modo demo, un teléfono que no esté en la lista de autorizados nunca recibe un cobro real: su cobro se simula. |
