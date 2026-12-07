// Por defecto el front le habla al backend por su mismo origen (/api y /ws), y
// Vite reenvía esas rutas al backend (ver vite.config.js). Así funciona igual en
// localhost, en la red local y detrás de un túnel con un solo link público.
// VITE_API_URL solo se necesita si el backend está desplegado en otro dominio.
const API_URL = import.meta.env.VITE_API_URL || ''
const WS_URL = API_URL
  ? API_URL.replace(/^http/, 'ws')
  : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`

async function pedir(ruta, { metodo = 'GET', cuerpo, token } = {}) {
  let response
  try {
    response = await fetch(`${API_URL}${ruta}`, {
      method: metodo,
      headers: {
        ...(cuerpo ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { 'X-Operador-Token': token } : {}),
      },
      body: cuerpo ? JSON.stringify(cuerpo) : undefined,
    })
  } catch {
    throw new Error('No se pudo conectar con el servidor.')
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    const detail = errorData.detail
    const message = Array.isArray(detail)
      ? detail.map((error) => error.msg.replace(/^Value error, /, '')).join('; ')
      : typeof detail === 'string'
        ? detail
        : `Error HTTP: ${response.status}`
    const error = new Error(message)
    error.status = response.status
    throw error
  }

  return response.json()
}

export const crearSesion = () => pedir('/api/sesiones', { metodo: 'POST' })

export const infoSesion = (sesionId) => pedir(`/api/sesiones/${sesionId}/info`)

// Lo que manda el comensal desde el QR.
export const registrarDesdeQR = (sesionId, { numero, numeroConfirmacion, monto, propina }) =>
  pedir(`/api/sesiones/${sesionId}/clientes`, {
    metodo: 'POST',
    cuerpo: {
      numero,
      numero_confirmacion: numeroConfirmacion,
      monto: monto.trim(),
      pc_propina: Number(propina),
    },
  })

export const agregarManual = (sesionId, token, { numero, monto, propina }) =>
  pedir(`/api/sesiones/${sesionId}/clientes/manual`, {
    metodo: 'POST',
    token,
    cuerpo: { numero, monto: monto.trim(), pc_propina: Number(propina) },
  })

export const eliminarCliente = (sesionId, token, clienteId) =>
  pedir(`/api/sesiones/${sesionId}/clientes/${clienteId}`, { metodo: 'DELETE', token })

export const confirmarSesion = (sesionId, token, version) =>
  pedir(`/api/sesiones/${sesionId}/confirmar`, { metodo: 'POST', token, cuerpo: { version } })

export const reintentarCobros = (sesionId, token) =>
  pedir(`/api/sesiones/${sesionId}/cobros/reintentar`, { metodo: 'POST', token })

export const verificarPagos = (sesionId, token) =>
  pedir(`/api/sesiones/${sesionId}/cobros/verificar`, { metodo: 'POST', token })

export const urlSocket = (sesionId, token) =>
  `${WS_URL}/ws/sesiones/${sesionId}?t=${encodeURIComponent(token)}`
