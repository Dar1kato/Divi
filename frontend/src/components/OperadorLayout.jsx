import { Outlet } from "react-router-dom"
import { SesionOperadorProvider } from "../context/SesionOperadorProvider"

// Agrupa las pantallas del operador bajo una misma sesión de captura.
export function OperadorLayout() {
    return (
        <SesionOperadorProvider>
            <Outlet />
        </SesionOperadorProvider>
    )
}
