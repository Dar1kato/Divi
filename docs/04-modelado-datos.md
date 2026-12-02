# Modelado de Datos

## Cuenta

### Tabla en base de datos

| ID | Estado | Creada_en |
| --- | --- | --- |
| Bigint Primary Key | Text ('capturado', 'cobrando', 'cerrada') | Timestamptz |

## Cliente

| ID | Cuenta_id | Numero | Monto_centavos | Propina_pc | Propina_centavos | Estado_pago |
| --- | --- | --- | --- | --- | --- | --- |
| Bigint Primay Key | Foreing key (Cuenta.ID) | Text | int (int > 0) | decimal (0 <= x < 100) | int (int >= 0) | Text ('pendiente', 'cobro_enviado', 'pagado') |
