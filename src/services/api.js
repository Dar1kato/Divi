const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export async function enviarClientes(listaClientes) {
  const response = await fetch(`${API_URL}/api/clientes`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      clientes: listaClientes.map(({ numero, monto, pc_propina }) => ({
        numero,
        monto: String(monto),
        pc_propina: String(pc_propina),
      })),
    }),
  })

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    const detail = errorData.detail
    const message = Array.isArray(detail)
      ? detail.map((error) => `${error.loc?.slice(1).join('.')}: ${error.msg}`).join('; ')
      : typeof detail === 'string'
        ? detail
        : `Error HTTP: ${response.status}`
    throw new Error(message)
  }

  return response.json()
}

export async function enviarConfirmacion(status) {
    const response = await fetch(`${API_URL}/api/confirmacion`, {
        method: 'POST',
        headers: {
            'Content-type': 'application/json',
        },
        body: JSON.stringify({
            codigo: status
        })
    })

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}))
      const detail = errorData.detail
      const message = Array.isArray(detail)
        ? detail.map((error) => `${error.loc?.slice(1).join('.')}: ${error.msg}`).join('; ')
        : typeof detail === 'string'
          ? detail
          : `Error HTTP: ${response.status}`
      throw new Error(message)
    }

    return response.json()
}