# Requerimientos

## Historias de usuario

- **HU-01:** Como operador quiero iniciar sesión a DiVi, para asegurar que cuento con el permiso de mi organización para realizar cobros con la plataforma.
- **HU-02:** Como operador quiero registrar a los comensales de una mesa en una sola cuenta, para realizar un cobro general de la mesa en unos simples pasos.
- **HU-03:** Como cliente quiero una confirmación de la operación bancaria que esta a punto de realizarse, para tener certeza de que la misma es correcta.
- **HU-04:** Como operador quiero verificar la operación antes de confirmarla, para asegurar que no haya errores en el cobro.
- **HU-05:** Como cliente quiero una notificación push a mi celular, para facilitar el proceso de realizar el pago.
- **HU-06:** Como operador quiero confirmación visual de los cobros pendientes y ya realizados, para indicar al cliente cuando se haya terminado la transacción.

## Requisitos funcionales

### Acceso y cuenta

- RF-01: El sistema debe permitir al mesero iniciar sesión con un PIN personal.
- RF-02: El mesero debe poder abrir una cuenta asociada a un número de mesa y a su usuario.
- RF-03: Solo un mesero autenticado puede ver y operar cuentas; no existe acceso público a ninguna cuenta.

### Clientes

- RF-04: El mesero debe poder agregar de 1 a 20 clientes.
- RN-04: El mesero debe registrar obligatoriamente el numero telefónico y monto a pagar del cliente.
- RN-20: El mesero debe registrar al menos dos clientes para continuar.
- RF-05: El sistema debe evitar duplicados al guardar la lista de clientes repetidamente.
- RF-06: Antes de confirmar, el resumen debe mostrar el nombre y el celular de cada comensal para que el mesero verifique los números.

### Propina

- RF-07: El sistema debe permitir que cada comensal defina un porcentaje de propina individual entre 0% (incluido) y 100% (excluido) al registrar sus datos.

### Verificación y confirmación

- RF-08: El sistema debe calcular el monto de cada comensal (consumo propio y propina individual).
- RF-09: El sistema debe mostrar el total de la cuenta con y sin propina para verificar con el recibo.
- RF-10: Al confirmar, la cuenta debe pasar a estado de cobro y bloquear cualquier edición.

### Cobros y pagos

- RF-11: El sistema debe generar un cobro push por comensal a través de la interfaz de Pey, con una clave de idempotencia única por parte.
- RF-12: El sistema debe recibir webhooks de pago, verificar su firma y descartar eventos repetidos.
- RF-13: Ante un webhook válido, el sistema debe consultar la transacción, confirmar monto y estado, y marcar la parte como pagada.
- RF-14: Cuando todas las partes estén pagadas, el sistema debe cerrar la cuenta.
- RF-15: El mesero debe poder marcar una parte como pagada fuera del sistema (efectivo o terminal); esa parte no genera cobro CoDi y cuenta para el cierre.
- RF-16: El sistema debe registrar en una bitácora cada operación del mesero (cuenta creada o confirmada, cobro enviado, parte marcada fuera del sistema, cuenta cerrada) con fecha y usuario.

### Tiempo real y pantallas

- RF-17: El panel del mesero debe actualizarse automáticamente ante cambios de estado de la cuenta y de cada parte (polling cada 2 a 3 segundos o WebSocket).
- RF-18: El panel debe mostrar, por comensal, el estado de su cobro (pendiente, enviado, pagado o fuera del sistema) y el avance del total cobrado.
- RF-19: El mesero debe ver la confirmación de cierre de la cuenta.

## Requisitos no funcionales

- RNF-01 Exactitud monetaria: todo el dinero se maneja en centavos enteros de pesos mexicanos (mxn); nunca en números de punto flotante.
- RNF-02 Consistencia: las operaciones que cambian el estado de pago se ejecutan dentro de una transacción de base de datos.
- RNF-03 Rendimiento: la confirmación de un pago llega al panel del mesero en menos de 3 segundos.
- RNF-04 Usabilidad: interfaz pensada primero para celular (mobile-first), utilizable con una mano por un mesero con capacitación breve.
- RNF-05 Seguridad: la clave de API de Pey y el secreto de webhooks viven solo en el backend, en variables de entorno.
- RNF-06 Mantenibilidad: la lógica de manejo de dinero, CRUD a la base de datos, manejo de requests; debe existir en modulos separados con pruebas automatizadas.
- RNF-07 Observabilidad: registro de eventos relevantes (creación de cobros, webhooks, cambios de estado).

## Reglas de negocio

- RN-01: La suma de las partes de todos los comensales debe ser exactamente igual al total del recibo.
- RN-02: Una cuenta con cobros generados no puede editarse; cambiarla implica cancelar y regenerar los cobros pendientes (fuera del MVP).
- RN-03: Una parte solo se marca como pagada por CoDi tras verificar la firma del webhook y consultar la transacción.
- RN-04: Cada parte tiene una clave de idempotencia única, de modo que un reintento no crea un segundo cobro.
- RN-05: El frontend nunca es fuente de verdad del dinero; los montos oficiales los calcula el backend.
- RN-06: Solo el mesero autenticado opera cuentas; ninguna acción de captura o cobro es pública.
- RN-07: Una parte marcada como pagada fuera del sistema no genera cobro CoDi y queda en la bitácora.
- RN-08: Todo comensal con cobro CoDi debe tener CoDi habilitado; si no lo tiene, su parte se cobra fuera del sistema.
