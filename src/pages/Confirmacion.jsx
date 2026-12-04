import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { PageLayout } from "../components/PageLayout"
import { useSesionOperador } from "../context/sesionOperadorContext"

export default function Confirmacion() {
    const navigate = useNavigate()
    const { sesion, confirmar } = useSesionOperador()
    const [error, setError] = useState("")
    const [enviando, setEnviando] = useState(false)

    if (!sesion) {
        return (
            <PageLayout title="Confirmación">
                <p className="text-sm text-slate-600">Cargando la cuenta…</p>
            </PageLayout>
        )
    }

    const faltan = sesion.clientes.length < sesion.min_clientes

    async function handleConfirmar() {
        setError("")
        setEnviando(true)

        try {
            await confirmar()
        } catch (err) {
            setError(err instanceof Error ? err.message : "No se pudo confirmar la cuenta.")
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
            <div className="overflow-x-auto rounded-md border border-slate-200">
                <table className="w-full border-collapse text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-600">
                        <tr>
                            <th className="px-4 py-3 font-semibold">Número</th>
                            <th className="px-4 py-3 font-semibold">Monto</th>
                            <th className="px-4 py-3 font-semibold">Propina</th>
                            <th className="px-4 py-3 font-semibold">Total</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                        {sesion.clientes.map((cliente) => (
                            <tr key={cliente.id}>
                                <td className="px-4 py-3">{cliente.numero}</td>
                                <td className="px-4 py-3 tabular-nums">${cliente.monto}</td>
                                <td className="px-4 py-3 tabular-nums">{cliente.propina_pct}% (${cliente.propina})</td>
                                <td className="px-4 py-3 font-medium tabular-nums">${cliente.total}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            <section className="space-y-1 rounded-md border border-slate-200 bg-slate-50 p-4 sm:p-5">
                <p className="text-sm text-slate-600">Total sin propina: <span className="tabular-nums">${sesion.totales.monto}</span></p>
                <p className="text-sm text-slate-600">Propinas: <span className="tabular-nums">${sesion.totales.propina}</span></p>
                <p className="text-sm text-slate-600">Total a pagar</p>
                <p className="text-2xl font-semibold tabular-nums">${sesion.totales.total}</p>
            </section>
            <section className="space-y-4">
                <h2 className="text-lg font-medium">¿Es correcto?</h2>
                <p className="text-xs text-slate-500">Esta lista se actualiza en vivo si alguien más se registra por el QR.</p>
                {faltan && (
                    <p role="alert" className="rounded-md border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-800">
                        Se necesitan al menos {sesion.min_clientes} clientes para confirmar.
                    </p>
                )}
                {error && (
                    <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700">
                        Error al confirmar: {error}
                    </p>
                )}
                <div className="flex flex-wrap gap-3">
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60" onClick={handleConfirmar} disabled={enviando || faltan}>{enviando ? "Guardando..." : "Sí"}</button>
                    <button className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-300 focus:ring-offset-2" onClick={handleRegresar}>Regresar</button>
                </div>
            </section>
        </PageLayout>
    )
}
