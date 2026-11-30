export function nuevoCliente(numero, monto) {
    const newCliente = {
        "id": Date.now(),
        "numero": numero,
        "monto": Number(monto)
    }

    return newCliente
}

export function postClientes(clientes) {
    //TODO: Conectar al Backend para enviar los datos de los clientes y guardarlos en la base de datos
    console.log("Se han enviado los siguientes valores al backend")
    console.log(clientes)
    console.log("(Aquí el backend guarda a los clientes y procesa el monto final a pagar)")
}