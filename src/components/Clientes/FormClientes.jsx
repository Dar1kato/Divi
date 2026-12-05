import { useState } from "react"
import { validarCliente } from "../../logic/clientes"

const campo = "w-full min-w-0 rounded-md border border-slate-300 bg-white px-3 py-2 text-base font-normal outline-none transition focus:border-slate-500 focus:ring-2 focus:ring-slate-200"

// Alta manual (por si algún comensal no puede usar el QR).
export function FormClientes({ handleGuardarCliente }) {
    const [numero, setNumero] = useState("")
    const [monto, setMonto] = useState("")
    const [propina, setPropina] = useState("")
    const [error, setError] = useState("")
    const [guardando, setGuardando] = useState(false)

    async function handleSubmit(event) {
        event.preventDefault()

        const mensaje = validarCliente({ numero, monto, propina })
        if (mensaje) {
            setError(mensaje)
            return
        }

        setError("")
        setGuardando(true)
        try {
            await handleGuardarCliente(numero, monto, propina.trim() === "" ? 0 : Number(propina))
            setNumero("")
            setMonto("")
            setPropina("")
        } catch (err) {
            setError(err instanceof Error ? err.message : "No se pudo guardar el cliente.")
        } finally {
            setGuardando(false)
        }
    }

    return (
        <form className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 sm:items-end lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_auto]" onSubmit={handleSubmit}>
            <label className="flex min-w-0 flex-col gap-1.5 text-sm font-medium text-slate-700">
                Número
                <input className={campo} type="tel" inputMode="numeric" maxLength={10} required value={numero} onChange={(e) => { setNumero(e.target.value.replace(/\D/g, "")); setError("") }} />
            </label>
            <label className="flex min-w-0 flex-col gap-1.5 text-sm font-medium text-slate-700">
                Monto
                <input className={campo} type="text" inputMode="decimal" required value={monto} onChange={(e) => { setMonto(e.target.value.replace(/[^\d.]/g, "")); setError("") }} />
            </label>
            <label className="flex min-w-0 flex-col gap-1.5 text-sm font-medium text-slate-700">
                Propina (%) (opcional)
                <input className={campo} type="text" inputMode="numeric" maxLength={2} placeholder="0" value={propina} onChange={(e) => { setPropina(e.target.value.replace(/\D/g, "")); setError("") }} />
            </label>
            <button className="w-full rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 lg:w-auto" type="submit" disabled={guardando}>{guardando ? "Guardando..." : "Guardar"}</button>
            {error && (
                <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700 sm:col-span-2 lg:col-span-4">
                    {error}
                </p>
            )}
        </form>
    )
}
