import { useState } from "react"
import { useNavigate } from "react-router-dom"
import postPropina from "../../logic/propina"

export function FormPropina() {
    const [dejarPropina, setDejarPropina] = useState(false)
    const navigate = useNavigate()

    function handleDejarPropina() {
        setDejarPropina(true)
    }

    function handleNoDejarPropina() {
        console.log("No es necesario hacer operaciones, los montos siguen iguales")
        navigate("/confirmacion")
    }

    function handleConfirmarRepartir() {
        postPropina()
        navigate("/confirmacion")
    }

    return (
        <div className="space-y-6">
            <section className="space-y-4 rounded-md border border-slate-200 p-4 sm:p-5">
                <h2 className="text-lg font-medium">¿Dejar propina?</h2>
                <div className="flex flex-wrap gap-3">
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" onClick={handleDejarPropina}>Sí</button>
                    <button className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-300 focus:ring-offset-2" onClick={handleNoDejarPropina}>No</button>
                </div>
            </section>

            {dejarPropina &&
                <section className="space-y-4 rounded-md border border-dashed border-slate-300 bg-slate-50 p-4 sm:p-5">
                    <h2 className="text-lg font-medium">¿Repartir equitativamente?</h2>
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" onClick={handleConfirmarRepartir}>Sí</button>
                    <button className="cursor-not-allowed rounded-md border border-slate-300 bg-slate-100 px-4 py-2 text-sm font-medium text-slate-400 opacity-60" disabled>No</button>
                </section>
            }
        </div>
    )
}