import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { FormClientes } from "../components/Clientes/FormClientes"
import { QrPanel } from "../components/Clientes/QrPanel"
import { TableClientes } from "../components/Clientes/TableClientes"
import { PageLayout } from "../components/PageLayout"
import { useSesionOperador } from "../context/sesionOperadorContext"

export default function Clientes() {
    const [error, setError] = useState("")
    const navigate = useNavigate()
    const { sesion, conectado, errorInicio, reintentar, reiniciar, agregarCliente, quitarCliente } = useSesionOperador()

    if (errorInicio) {
        return (
            <PageLayout title="Agregar clientes">
                <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700">{errorInicio}</p>
                <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700" onClick={reintentar}>Reintentar</button>
            </PageLayout>
        )
    }

    if (!sesion) {
        return (
            <PageLayout title="Agregar clientes">
                <p className="text-sm text-slate-600">Abriendo la cuenta…</p>
            </PageLayout>
        )
    }

    if (sesion.estado === "confirmada") {
        return (
            <PageLayout title="Agregar clientes">
                <p className="text-sm text-slate-600">La cuenta #{sesion.cuenta_id} ya fue confirmada.</p>
                <div className="flex gap-3">
                    <button className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50" onClick={() => navigate("/cobros")}>Ver cobros</button>
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700" onClick={reiniciar}>Nueva cuenta</button>
                </div>
            </PageLayout>
        )
    }

    async function handleEliminarCliente(clienteId) {
        setError("")
        try {
            await quitarCliente(clienteId)
        } catch (err) {
            setError(err instanceof Error ? err.message : "No se pudo eliminar el cliente.")
        }
    }

    function handleSiguiente() {
        // Protección para RN-20
        if (sesion.clientes.length < sesion.min_clientes) {
            setError(`Se necesitan al menos ${sesion.min_clientes} clientes para continuar`)
            return
        }

        postClientes(clientes)
        navigate("/propina")
    }

    return (
        <PageLayout title="Agregar clientes">
            <QrPanel sesionId={sesion.id} conectado={conectado} />
            <section className="space-y-3">
                <h2 className="text-lg font-medium">Agregar a mano</h2>
                <FormClientes handleGuardarCliente={agregarCliente} />
            </section>
            <TableClientes
                clientes={sesion.clientes}
                handleEliminarCliente={handleEliminarCliente}
                handleSiguiente={handleSiguiente}
                error={error}
            />
        </PageLayout>
    )
}
