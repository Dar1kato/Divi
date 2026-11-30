export function sumarCantidades(clientes) {
    let sum = 0

    clientes.forEach((cliente) => {
        sum += cliente.monto
    });

    return sum
}

export function postConfirmar() {
    //TODO: Conectar al backend para enviar una confirmación y empezar a procesar los cobros
    console.log("Al precionar 'confirmar' se manda la orden al backend para tomar los datos de todos los clientes y generar sus ordenes de pago")
}