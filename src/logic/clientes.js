export function nuevoCliente(numero, monto, propina) {
    const newCliente = {
        "id": Date.now(),
        "numero": numero,
        "monto": Number(monto),
        "propina": Number(propina)
    }

    return newCliente
}

export function borrarCliente(clientes, numero) {
    return clientes.filter((cliente) => {
        return cliente.numero !== numero
    })
}

export function isFormValido(numero, monto, propina, setError) {
    if (numero.trim().length !== 10) {
        setError("Número inválido: debe tener exactamente 10 caracteres.")
        return false
    }
    const montoNumerico = Number(monto)
    if (!Number.isFinite(montoNumerico) || montoNumerico <= 0) {
        setError("Monto inválido: debe ser un número mayor que cero.")
        return false
    }

    const propinaNumerica = propina.trim().length === 0 ? 0 : Number(propina)
    if (!Number.isFinite(propinaNumerica) || propinaNumerica < 0 || propinaNumerica >= 100) {
        setError("Propina inválida: debe ser un porcentaje mayor o igual a 0 y menor que 100.")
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