import { useState } from "react"
import { isFormValido } from "../../logic/clientes"

export function FormClientes({ handleGuardarCliente }) {
    const [numero, setNumero] = useState("")
    const [monto, setMonto] = useState("")
    const [error, setError] = useState("")

    function handleSubmit(event) {
        event.preventDefault()

        if (!isFormValido(numero, monto, setError)) return

        setError("")
        handleGuardarCliente(numero, monto)

        setNumero("")
        setMonto("")
    }

    return (
        <form className="grid gap-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={handleSubmit}>
            <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
                Número
                <input className="rounded-md border border-slate-300 bg-white px-3 py-2 text-base font-normal outline-none transition focus:border-slate-500 focus:ring-2 focus:ring-slate-200" type="tel" inputMode="numeric" value={numero} onChange={(e) => { setNumero(e.target.value.replace(/\D/g, "")); setError("") }} />
            </label>
            <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
                Monto
                <input className="rounded-md border border-slate-300 bg-white px-3 py-2 text-base font-normal outline-none transition focus:border-slate-500 focus:ring-2 focus:ring-slate-200" type="number" step="any" value={monto} onChange={(e) => { setMonto(e.target.value); setError("") }} />
            </label>
            <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" type="submit">Guardar</button>
            {error && (
                <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700 sm:col-span-3">
                    {error}
                </p>
            )}
        </form>
    )
}