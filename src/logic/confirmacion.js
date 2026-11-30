export default function sumarCantidades(clientes) {
    let sum = 0

    clientes.forEach((cliente) => {
        sum += cliente.monto
    });

    return sum
}