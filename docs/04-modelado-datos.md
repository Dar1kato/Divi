# Modelado de Datos

## Cuenta

### Tabla en base de datos

| ID | Estado | Propina_pc | Creada_en |
| --- | --- | --- | --- |
| Bigint Primary Key | Text ('capturado', 'cobrando', 'cerrada') | int (Entre 0 y 100) | Timestamptz |

## Cliente

| ID | Cuenta_id | Numero | Monto_centavos | Propina_centavos | Estado_pago |
| --- | --- | --- | --- | --- | --- |
| Bigint Primay Key | Foreing key (Cuenta.ID) | Text | int (int > 0) | int (int >= 0) | Text ('pendiente', 'cobro_enviado', 'pagado') |
