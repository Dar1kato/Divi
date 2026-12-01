import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { 
    postPropina,
    isPorcentajeValido
} from "../../logic/propina"

export function FormPropina() {
    const [dejarPropina, setDejarPropina] = useState(false)
    const [porcentaje, setPorcentaje] = useState("")
    const navigate = useNavigate()

    function handleDejarPropina(porcentaje) {
        postPropina(porcentaje)
        navigate("/confirmacion")
    }

    function handleSubmit(event) {
        event.preventDefault()

        if (!isPorcentajeValido(porcentaje)) return

        handleDejarPropina(Number(porcentaje))
    }

    function handleNoDejarPropina() {
        console.log("No es necesario hacer operaciones, los montos siguen iguales")
        navigate("/confirmacion")
    }

    return (
        <div className="space-y-6">
            <section className="space-y-4 rounded-md border border-slate-200 p-4 sm:p-5">
                <h2 className="text-lg font-medium">¿Dejar propina?</h2>
                <div className="flex flex-wrap gap-3">
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" type="button" onClick={() => setDejarPropina(true)}>Sí</button>
                    <button className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-300 focus:ring-offset-2" type="button" onClick={handleNoDejarPropina}>No</button>
                </div>
            </section>

            {dejarPropina &&
                <section className="space-y-4 rounded-md border border-dashed border-slate-300 bg-slate-50 p-4 sm:p-5">
                    <h2 className="text-lg font-medium">Porcentaje de propina</h2>
                    <form className="flex flex-wrap items-end gap-3" onSubmit={handleSubmit}>
                        <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
                            Porcentaje
                            <input
                                className="rounded-md border border-slate-300 bg-white px-3 py-2 text-base font-normal outline-none transition focus:border-slate-500 focus:ring-2 focus:ring-slate-200"
                                type="number"
                                inputMode="decimal"
                                min="0"
                                max="100"
                                step="any"
                                required
                                value={porcentaje}
                                onChange={(event) => setPorcentaje(event.target.value)}
                            />
                        </label>
                        <button
                            className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:border-slate-300 disabled:bg-slate-100 disabled:text-slate-400 disabled:opacity-60"
                            type="submit"
                            disabled={!isPorcentajeValido(porcentaje)}
                        >
                            Continuar
                        </button>
                    </form>
                </section>
            }
        </div>
    )
}