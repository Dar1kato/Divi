from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

# max_digits=9 y 2 decimales -> máx. 9,999,999.99, que cabe en el integer
# (int4) de monto_centavos / propina_centavos en la base de datos.
Monto = Field(gt=0, max_digits=9, decimal_places=2)
Numero = Field(pattern=r"^\d{10}$")
Propina = Field(default=0, ge=0, lt=100)


class ClienteIn(BaseModel):
    """Cliente capturado por el operador."""

    numero: str = Numero
    monto: Decimal = Monto
    pc_propina: int = Propina


class ClienteQR(ClienteIn):
    """Cliente que se registra solo desde el QR (pide confirmar el número)."""

    numero_confirmacion: str

    @model_validator(mode="after")
    def numeros_coinciden(self):
        if self.numero != self.numero_confirmacion:
            raise ValueError("El número y su confirmación no coinciden")
        return self


class ConfirmarIn(BaseModel):
    # Versión de la lista que el operador revisó; si cambió, se rechaza.
    version: int
