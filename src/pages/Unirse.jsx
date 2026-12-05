import { useEffect, useState } from "react"
import { useParams } from "react-router-dom"
import { PageLayout } from "../components/PageLayout"
import { PROPINAS_RAPIDAS, validarCliente } from "../logic/clientes"
import { infoSesion, registrarDesdeQR } from "../services/api"

const campo = "w-full min-w-0 rounded-md border border-slate-300 bg-white px-3 py-3 text-base font-normal outline-none transition focus:border-slate-500 focus:ring-2 focus:ring-slate-200"
const botonPropina = "rounded-md border px-3 py-3 text-base font-medium transition focus:outline-none focus:ring-2 focus:ring-slate-400"

// Página pública a la que lleva el QR: el comensal captura sus propios datos.
export default function Unirse() {
    const { sesionId } = useParams()
    const [estado, setEstado] = useState("cargando") // cargando | abierta | cerrada | invalida | enviado
    const [numero, setNumero] = useState("")
    const [confirmacion, setConfirmacion] = useState("")
    const [monto, setMonto] = useState("")
    const [propinaRapida, setPropinaRapida] = useState(0) // un valor de PROPINAS_RAPIDAS o "otro"
    const [propinaOtro, setPropinaOtro] = useState("")
    const [error, setError] = useState("")
    const [enviando, setEnviando] = useState(false)
    const [recibo, setRecibo] = useState(null)

    useEffect(() => {
        let cancelado = false
        infoSesion(sesionId)
            .then((info) => !cancelado && setEstado(info.abierta ? "abierta" : "cerrada"))
            .catch((err) => !cancelado && setEstado(err.status === 404 ? "invalida" : "abierta"))
        return () => {
            cancelado = true
        }
    }, [sesionId])

    async function handleSubmit(event) {
        event.preventDefault()

        const propina = propinaRapida === "otro" ? propinaOtro : propinaRapida
        if (numero !== confirmacion) {
            setError("Los números no coinciden. Revísalos.")
            return
        }
        const mensaje = validarCliente({ numero, monto, propina })
        if (mensaje) {
            setError(mensaje)
            return
        }

        setError("")
        setEnviando(true)
        try {
            const respuesta = await registrarDesdeQR(sesionId, {
                numero,
                numeroConfirmacion: confirmacion,
                monto,
                propina: String(propina).trim() === "" ? 0 : propina,
            })
            setRecibo(respuesta.cliente)
            setEstado("enviado")
        } catch (err) {
            if (err.status === 404) setEstado("invalida")
            else if (err.status === 409 && /confirmada/.test(err.message)) setEstado("cerrada")
            else setError(err instanceof Error ? err.message : "No se pudieron enviar tus datos.")
        } finally {
            setEnviando(false)
        }
    }

    if (estado === "cargando") {
        return (
            <PageLayout title="Registra tu pago">
                <p className="text-sm text-slate-600">Cargando…</p>
            </PageLayout>
        )
    }

    if (estado === "invalida" || estado === "cerrada") {
        return (
            <PageLayout title="Registra tu pago">
                <p role="alert" className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                    {estado === "invalida"
                        ? "Este QR ya no es válido. Pide al mesero que genere uno nuevo."
                        : "Esta cuenta ya fue confirmada. Ya no se pueden agregar más datos."}
                </p>
            </PageLayout>
        )
    }

    if (estado === "enviado") {
        return (
            <PageLayout title="¡Listo!">
                <section className="space-y-1 rounded-md border border-green-200 bg-green-50 p-4 sm:p-5">
                    <p className="text-sm font-medium text-green-800">Tus datos llegaron al mesero.</p>
                    <p className="text-sm text-green-700">Número: {recibo.numero}</p>
                    <p className="text-sm tabular-nums text-green-700">Consumo: ${recibo.monto}</p>
                    <p className="text-sm tabular-nums text-green-700">Propina ({recibo.propina_pct}%): ${recibo.propina}</p>
                    <p className="text-lg font-semibold tabular-nums text-green-900">Total: ${recibo.total}</p>
                </section>
                <p className="text-sm text-slate-600">Recibirás tu cobro CoDi en este número. ¿Algún dato está mal? Pide al mesero que lo elimine y regístrate de nuevo.</p>
                <button className="rounded-md border border-slate-300 bg-white px-4 py-3 text-sm font-medium text-slate-700 hover:bg-slate-50" onClick={() => setEstado("abierta")}>Volver a registrarme</button>
            </PageLayout>
        )
    }

    return (
        <PageLayout title="Registra tu pago">
            <form className="space-y-5" onSubmit={handleSubmit}>
                <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
                    Tu número de celular (10 dígitos)
                    <input className={campo} type="tel" inputMode="numeric" autoComplete="tel-national" maxLength={10} required value={numero} onChange={(e) => { setNumero(e.target.value.replace(/\D/g, "")); setError("") }} />
                </label>
                <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
                    Confirma tu número
                    <input className={campo} type="tel" inputMode="numeric" maxLength={10} required value={confirmacion} onChange={(e) => { setConfirmacion(e.target.value.replace(/\D/g, "")); setError("") }} />
                </label>
                <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
                    Monto de tu consumo ($)
                    <input className={campo} type="text" inputMode="decimal" placeholder="0.00" required value={monto} onChange={(e) => { setMonto(e.target.value.replace(/[^\d.]/g, "")); setError("") }} />
                </label>
                <fieldset className="space-y-2">
                    <legend className="text-sm font-medium text-slate-700">Propina</legend>
                    <div className="grid grid-cols-5 gap-2">
                        {[...PROPINAS_RAPIDAS, "otro"].map((opcion) => {
                            const activo = propinaRapida === opcion
                            return (
                                <button
                                    key={opcion}
                                    type="button"
                                    aria-pressed={activo}
                                    onClick={() => { setPropinaRapida(opcion); setError("") }}
                                    className={`${botonPropina} ${activo ? "border-slate-800 bg-slate-800 text-white" : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"}`}
                                >
                                    {opcion === "otro" ? "Otro" : `${opcion}%`}
                                </button>
                            )
                        })}
                    </div>
                    {propinaRapida === "otro" && (
                        <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
                            Porcentaje de propina (0 a 99)
                            <input className={campo} type="text" inputMode="numeric" maxLength={2} value={propinaOtro} onChange={(e) => { setPropinaOtro(e.target.value.replace(/\D/g, "")); setError("") }} />
                        </label>
                    )}
                </fieldset>
                {error && (
                    <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700">{error}</p>
                )}
                <button className="w-full rounded-md border border-slate-800 bg-slate-800 px-4 py-3 text-base font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60" type="submit" disabled={enviando}>{enviando ? "Enviando..." : "Enviar"}</button>
            </form>
        </PageLayout>
    )
}
