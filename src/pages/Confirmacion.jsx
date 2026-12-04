import { useState } from "react"
import { useNavigate } from "react-router-dom"
import {
    sumarCantidades,
} from "../logic/confirmacion"
import { enviarClientes, enviarConfirmacion } from "../services/api"
import { PageLayout } from "../components/PageLayout"

export default function Confirmacion({ clientes }) {
    const navigate = useNavigate()
    const [error, setError] = useState("")
    const [enviando, setEnviando] = useState(false)

    async function handleConfirmar() {
        setError("")
        setEnviando(true)

        try {
            await enviarClientes(clientes)
            await enviarConfirmacion(1)
        } catch (err) {
            setError(err instanceof Error ? err.message : "No se pudo enviar la confirmación.")
            setEnviando(false)
            return
        }

        setEnviando(false)
        navigate("/cobros")
    }

    function handleRegresar() {
        navigate("/")
    }

    return (
        <PageLayout title="Confirmación">
            <section className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-4 sm:p-5">
                <p className="text-sm text-slate-600">Total a pagar</p>
                <p className="text-2xl font-semibold tabular-nums">{sumarCantidades(clientes)}</p>
            </section>
            <section className="space-y-4">
                <h2 className="text-lg font-medium">¿Es correcto?</h2>
                {error && (
                    <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700">
                        Error al enviar los clientes: {error}
                    </p>
                )}
                <div className="flex flex-wrap gap-3">
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60" onClick={handleConfirmar} disabled={enviando}>{enviando ? "Enviando..." : "Sí"}</button>
                    <button className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-300 focus:ring-offset-2" onClick={handleRegresar}>Regresar</button>
                </div>
            </section>
        </PageLayout>
    )
}