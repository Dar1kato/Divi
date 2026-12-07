import { useCallback, useEffect, useState } from 'react'
import {
  agregarManual,
  confirmarSesion,
  crearSesion,
  eliminarCliente,
  reintentarCobros,
  urlSocket,
  verificarPagos,
} from '../services/api'
import { SesionOperadorContext } from './sesionOperadorContext'

const CLAVE = 'divi:sesion'

function leerGuardada() {
  try {
    return JSON.parse(sessionStorage.getItem(CLAVE))
  } catch {
    return null
  }
}

function guardar(cred) {
  try {
    if (cred) sessionStorage.setItem(CLAVE, JSON.stringify(cred))
    else sessionStorage.removeItem(CLAVE)
  } catch {
    // sin sessionStorage la sesión simplemente no sobrevive a un refresh
  }
}

// Mantiene la sesión de captura del operador: la crea, escucha en tiempo real
// (WebSocket) a los clientes que se registran por QR y expone las acciones.
export function SesionOperadorProvider({ children }) {
  const [cred, setCred] = useState(leerGuardada) // { id, token }
  const [sesion, setSesion] = useState(null) // último estado enviado por el backend
  const [conectado, setConectado] = useState(false)
  const [errorInicio, setErrorInicio] = useState('')
  const [intento, setIntento] = useState(0)

  const reiniciar = useCallback(() => {
    guardar(null)
    setSesion(null)
    setCred(null)
  }, [])

  // Sin sesión guardada: abrir una cuenta nueva.
  useEffect(() => {
    if (cred) return
    let cancelado = false
    crearSesion()
      .then(({ id, operador_token: token }) => {
        if (cancelado) return
        const nueva = { id, token }
        guardar(nueva)
        setErrorInicio('')
        setCred(nueva)
      })
      .catch((err) => {
        if (!cancelado) setErrorInicio(err.message)
      })
    return () => {
      cancelado = true
    }
  }, [cred, intento])

  // Tiempo real: cada cambio llega completo desde el backend.
  useEffect(() => {
    if (!cred) return
    let cerrado = false
    let ws
    let timer

    const conectar = () => {
      ws = new WebSocket(urlSocket(cred.id, cred.token))
      ws.onopen = () => setConectado(true)
      ws.onmessage = (evento) => setSesion(JSON.parse(evento.data))
      ws.onclose = (evento) => {
        setConectado(false)
        if (cerrado) return
        // 4404/4401: el backend ya no conoce esta sesión (p. ej. se reinició).
        if (evento.code === 4404 || evento.code === 4401) {
          reiniciar()
          return
        }
        timer = setTimeout(conectar, 2000)
      }
    }

    conectar()
    return () => {
      cerrado = true
      clearTimeout(timer)
      ws.close()
    }
  }, [cred, reiniciar])

  const agregarCliente = (numero, monto, propina) =>
    agregarManual(cred.id, cred.token, { numero, monto, propina })

  const quitarCliente = async (clienteId) => {
    setSesion(await eliminarCliente(cred.id, cred.token, clienteId))
  }

  const confirmar = async () => {
    setSesion(await confirmarSesion(cred.id, cred.token, sesion.version))
  }

  const reintentar = () => reintentarCobros(cred.id, cred.token)
  const verificar = () => verificarPagos(cred.id, cred.token)

  return (
    <SesionOperadorContext.Provider
      value={{
        sesion,
        conectado,
        errorInicio,
        reintentar: () => setIntento((n) => n + 1),
        reiniciar,
        agregarCliente,
        quitarCliente,
        confirmar,
        reintentarCobros: reintentar,
        verificarPagos: verificar,
      }}
    >
      {children}
    </SesionOperadorContext.Provider>
  )
}
