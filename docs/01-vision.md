# Vision

## Problematica

En cualquier restaurante existe la posibilidad de que, en una mesa de multiples integrantes, se necesiten hacer pagos individuales por cliente. Este proceso suele ser complicado de realizar tanto para los clientes como para el personal responsable de realizar el cobro. Dentro de estas dificultades se encuentran: Necesitar llevar la suma de cada cobro por aparte, ambiguedad a la hora de cobrar propina, gestion de multiples tarjetas en una sola terminal, manejo de multiples recibos, entre otros. Lo que debería ser un proceso que facilita el cobro a cada cliente individual, se puede volver en una tarea frustrante para todos los involucrados.

## Solución

DiVi nace como una solución al problema de gestion de "multicobros", apoyandose de la plataforma CoDi y la API de Pey para facilitar el proceso de cobrar a multiples clientes en unos simples pasos. DiVi realiza la gestion de montos por clientes, propinas, totales y cobros, en una plataforma unificada, segura y facil de entender y operar.

## Misión

DiVi busca facilitar los procesos de "multicobros" para cualquier tipo de establecimiento, con especial enfasis en restaurantes. Con DiVi, los establecimientos ganan seguridad y agilidad en sus proceso; y los clientes obtienen una mejor versión de aquello que tanto desean: poder pagar cada quien lo que le corresponde sin mayor dificultad.

Además, implementaciones de sistemas como DiVI promueben el uso de la plataforma CoDi, atrayendo a más clientes a registrarse y fomentando el desarrollo de una infraestructura CoDi en más sectores de la sociedad.

## Objetivo

En este prototipo se busca desarrollar una plataforma web, donde se pueda realizar cobros multiples utilizando CoDy y la API de Pey, de manera segura tanto para el cliente como para el establecimiento.

## Alcance

Este prototipo se limitará a realizar cobros automatizados mediante CoDi y la API de Pey a un numero no mayor de 20 clientes por mesa. El prototipo esta diseñado para ser operado por el responsable del cobro de un establecimiento, cobrando a una mesa donde todos los clientes cuentan con un registro a CoDi en cualquier aplicación bancaria autorizada.

Quedan fuera de los alcances del prototipo:

- Integración con sistemas de cobro para restaurantes existentes.
- Uso de la pataforma por parte del usuario.
- Creación de recibos fisicos (Cada operación genera un "ticket" de finalización, y se guarda en la base de datos de la aplicación).
- Registro de empresas y login para operadores.
- Despliegue final de la aplicación.
- Pagos divididos entre clientes de CoDi (desde DiVi) y clientes con otros métodos de pago.

## Usuarios

1. Cliente(s): El sujeto de cobro. Cada cliente debe recibir su cargo individualmente.
2. Operador(a): Encargado de realizar el multicobro. Operador principal de la plataforma.
