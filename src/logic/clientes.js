export function nuevoCliente(numero, monto) {
    const newCliente = {
        "id": Date.now(),
        "numero": numero,
        "monto": Number(monto)
    }

    return newCliente
}

export function isFormValido(numero, monto, setError) {
    if (numero.trim().length !== 10) {
        setError("Número inválido: debe tener exactamente 10 caracteres.")
        return false
    }
    const montoNumerico = Number(monto)
    if (!Number.isFinite(montoNumerico) || montoNumerico <= 0) {
        setError("Monto inválido: debe ser un número mayor que cero.")
        return false
    }

    setError("")
    return true
}

export function postClientes(clientes) {
    //TODO: Conectar al Backend para enviar los datos de los clientes y guardarlos en la base de datos
    console.log("Se han enviado los siguientes valores al backend")
    console.log(clientes)
    console.log("(Aquí el backend guarda a los clientes y procesa el monto final a pagar)")
}