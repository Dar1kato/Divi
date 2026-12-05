import { createContext, useContext } from 'react'

export const SesionOperadorContext = createContext(null)

export function useSesionOperador() {
  const contexto = useContext(SesionOperadorContext)
  if (!contexto) throw new Error('useSesionOperador debe usarse dentro de SesionOperadorProvider')
  return contexto
}
