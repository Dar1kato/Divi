export function postPropina(porcentaje) {
    //TODO: Conectar a Backend para procesar el dividir el porcentaje de propina entre todos los clientes, y sumarlo a sus montos
    console.log(`Se le indica al backend a agregar el ${porcentaje}% de propina`)
}

export function isPorcentajeValido(porcentaje) {
    return porcentaje !== "" &&
        Number.isFinite(Number(porcentaje)) &&
        Number(porcentaje) > 0 &&
        Number(porcentaje) <= 100
}