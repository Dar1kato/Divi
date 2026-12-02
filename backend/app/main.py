import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from schemas import Clientes, Confirmacion

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/clientes")
def recibir_clientes(datos: Clientes):
    for cliente in datos.clientes:
        print(f'Recibiendo a {cliente.numero}, ${cliente.monto}')

@app.post("/api/confirmacion")
def recibir_confimacion(codigo: Confirmacion):
    match codigo.codigo:
        case 1:
            print("Confirmado! Procediendo")
        case 0:
            print("Operación abortada")
        case _:
            print("Error")