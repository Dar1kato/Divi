export const PROPINAS_RAPIDAS = [0, 10, 15, 20]

// Hasta 7 enteros y 2 decimales (el backend rechaza más de eso).
const MONTO_RE = /^\d{1,7}(\.\d{1,2})?$/

export function validarCliente({ numero, monto, propina }) {
    if (numero.trim().length !== 10) {
        return "Número inválido: debe tener exactamente 10 dígitos."
    }
    if (!MONTO_RE.test(monto.trim()) || Number(monto) <= 0) {
        return "Monto inválido: debe ser mayor que cero y tener máximo 2 decimales."
    }
    const propinaTexto = String(propina).trim()
    if (propinaTexto !== "" && !/^\d{1,2}$/.test(propinaTexto)) {
        return "Propina inválida: debe ser un porcentaje entero de 0 a 99."
    }
    return ""
}
