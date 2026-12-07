# Modelado de Datos

## Schemas

### ClienteIn

```json
{
    nombre: str,
    monto: Decimal,
    pc_propina: int
}
```

### ClienteCaptura

```Json
{
    id: str,
    numero: str,
    monto_centavos: int,
    pc_propina: int,
    origen: str, // QR o Captura
    db_int: int,
    estado_pago: str // defaul "Pendiente"
}
```

### ClienteQr

```json
{
    numero_confirmacion: str
}
```

### ConfirmarIn

```json
{
    version: int
}
```

## Tablas PostgreSQL

### cliente

| id | cuenta_id | numero | monto_centavos | propina_pct | propina_centavos | estado_pago |
| --- | --- | --- | --- | --- | --- | --- |
| Primary Key int8 | Foreign Key | text | int4 | int2 | int4 | text |
| ID del cliente | Relacion a la cuenta a la que pertenece el cliente | Numero de telefono del cliente | Monto (centavos de pesos mexicanos (mxn)) a pagar | Porcentaje de propina (%) a agregar | Monto (centavos de pesos mexicanos (mxn)) de propina a agregar a la cuenta | Estado de la transacción ("") |

### cobro

| id | cliente_id | estado | monto_centavos | concepto | num_ref | pey_transaction_id | codi_id | expira_en | pagado_en | error | creado_en |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Primary Key int8 | Foreign Key | text | int4 | text | text | text | text | timestamptz | timestamptz | text | timestamptz |
| ID del cobro | Relacion al cliente al que pertenece el cobro | Estado de la transacción ("") | Monto (centavos de pesos mexicanos (mxn)) a pagar | Concepto de la transacción | Numero de referencia de la transacción | ID de transacción Pey | ID del cobro CoDi | Fecha y hora de expiración | Fecha y hora de cobro | Código de error en el proceso | Fecha y hora de creación del cobro |

## cuenta

| id | estado | creada_en | cerrada_en |
| --- | --- | --- | --- |
| Primary Key int8 | text | timestamptz | timestamptz |
| ID de la cuenta | Estado general del cobro a la cuenta | Fecha y hora de creación | Fecha y hora de cierre |
