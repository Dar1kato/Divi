import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { FormClientes } from "../components/Clientes/FormClientes"
import { TableClientes } from "../components/Clientes/TableClientes"
import { PageLayout } from "../components/PageLayout"
import {
    nuevoCliente,
    borrarCliente,
} from "../logic/clientes"
import { enviarClientes } from "../services/api"

export default function Clientes({ clientes, setClientes }) {
    const [error, setError] = useState("")
    const [enviando, setEnviando] = useState(false)
    const navigate = useNavigate()

    function handleGuardarCliente(numero, monto, propina) {
        // Protección para RF-04
        if (clientes.length + 1 > 20) {
            setError("Exceso de clientes")
            return
        }

        setError("")
        setClientes((clientesActuales) => [...clientesActuales, nuevoCliente(numero, monto, propina)])
    }

    async function handleSiguiente() {
        // Protección para RF-20
        if (clientes.length < 2) {
            setError("Se necesitan más de un cliente para continuar")
            return
        }

        try {
            await enviarClientes(clientes)
        } catch (err) {
            setError(err instanceof Error ? err.message : "No se pudo enviar la confirmación.")
            setEnviando(false)
            return
        }
        navigate("/confirmacion")
    }

    function handleEliminarCliente(numero) {
        setError("")
        setClientes((clientesActuales) => borrarCliente(clientesActuales, numero))
    }

    return (
        <PageLayout title="Agregar clientes">
            <FormClientes handleGuardarCliente={handleGuardarCliente} />
            <TableClientes
                clientes={clientes}
                handleEliminarCliente={handleEliminarCliente}
                handleSiguiente={handleSiguiente}
                error={error}
            />
        </PageLayout>
    )
}