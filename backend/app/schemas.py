from decimal import Decimal

from pydantic import BaseModel, Field


class Cliente(BaseModel):
    numero: str
    monto: Decimal = Field(gt=0)
    pc_propina: Decimal = Field(ge=0, lt=100)

class Clientes(BaseModel):
    clientes: list[Cliente]
    
class Confirmacion(BaseModel):
    codigo: int