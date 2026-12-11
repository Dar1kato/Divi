import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { PageLayout } from "../components/PageLayout"
import { useSesionOperador } from "../context/sesionOperadorContext"

const ESTADOS = {
    pendiente: { texto: "En espera", clase: "bg-slate-100 text-slate-700" },
    enviando: { texto: "Enviando…", clase: "bg-blue-100 text-blue-800" },
    cobro_enviado: { texto: "Esperando pago", clase: "bg-amber-100 text-amber-800" },
    pagado: { texto: "Pagado", clase: "bg-green-100 text-green-800" },
    expirado: { texto: "No pagado (vencido o rechazado)", clase: "bg-red-100 text-red-800" },
    error: { texto: "Error al enviar", clase: "bg-red-100 text-red-800" },
}

const REINTENTABLES = ["error", "expirado"]

// El backend informa en qué modo corre Pey; en modo real no se muestra aviso.
const AVISOS_DE_MODO = {
    simulado: "los cobros y sus actualizaciones se simulan en tiempo real; no se procesan pagos reales. La integración con CoDi y Pey ya está implementada y se activa desde la configuración del servidor.",
    demo: "solo los números autorizados por el equipo reciben cobros reales de CoDi; a todos los demás se les simula el cobro.",
}

function resumenVerificacion({ revisados, pagados, errores }) {
    if (revisados === 0) return "No hay cobros pendientes por verificar."
    const partes = [`${pagados} de ${revisados} ya estaban pagados`]
    if (errores > 0) partes.push(`${errores} no se pudieron consultar`)
    return partes.join(" · ")
}

export default function Cobros() {
    const navigate = useNavigate()
    const { sesion, reiniciar, reintentarCobros, verificarPagos } = useSesionOperador()
    const [error, setError] = useState("")
    const [aviso, setAviso] = useState("")
    const [verificando, setVerificando] = useState(false)

    function handleNuevaCuenta() {
        reiniciar()
        navigate("/")
    }

    async function handleReintentar() {
        setError("")
        try {
            await reintentarCobros()
        } catch (err) {
            setError(err instanceof Error ? err.message : "No se pudo reintentar.")
        }
    }

    async function handleVerificar() {
        setError("")
        setAviso("")
        setVerificando(true)
        try {
            setAviso(resumenVerificacion(await verificarPagos()))
        } catch (err) {
            setError(err instanceof Error ? err.message : "No se pudieron verificar los pagos.")
        } finally {
            setVerificando(false)
        }
    }

    if (!sesion?.cuenta_id) {
        return (
            <PageLayout title="Cobros">
                <p className="text-sm text-slate-600">Todavía no hay una cuenta confirmada.</p>
                <button className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50" onClick={() => navigate("/")}>Volver a clientes</button>
            </PageLayout>
        )
    }

    const hayReintentables = sesion.clientes.some((c) => REINTENTABLES.includes(c.estado_pago))
    const hayPorVerificar = sesion.clientes.some((c) => c.estado_pago === "cobro_enviado")
    const pagados = sesion.clientes.filter((c) => c.estado_pago === "pagado").length

    return (
        <PageLayout title="Cobros">
            {AVISOS_DE_MODO[sesion.modo_pey] && (
                <aside className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" aria-label="Aviso de demostración">
                    <strong>Modo demo:</strong> {AVISOS_DE_MODO[sesion.modo_pey]}
                </aside>
            )}
            {sesion.cuenta_cerrada && (
                <p role="status" className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm font-medium text-green-800">
                    ¡Cuenta pagada por completo!
                </p>
            )}
            <section className="space-y-1 rounded-md border border-slate-200 bg-slate-50 p-4 sm:p-5">
                <p className="text-sm font-medium text-slate-700">Cuenta #{sesion.cuenta_id}</p>
                <p className="text-sm text-slate-600">{pagados} de {sesion.clientes.length} pagaron · Total ${sesion.totales.total}</p>
            </section>
            <div className="overflow-x-auto rounded-md border border-slate-200">
                <table className="w-full border-collapse text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-600">
                        <tr>
                            <th className="px-4 py-3 font-semibold">Número</th>
                            <th className="px-4 py-3 font-semibold">Total</th>
                            <th className="px-4 py-3 font-semibold">Estado</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                        {sesion.clientes.map((cliente) => {
                            const estado = ESTADOS[cliente.estado_pago] ?? ESTADOS.pendiente
                            return (
                                <tr key={cliente.id}>
                                    <td className="px-4 py-3">{cliente.numero}</td>
                                    <td className="px-4 py-3 tabular-nums">${cliente.total}</td>
                                    <td className="px-4 py-3">
                                        <span className={`rounded px-2 py-1 text-xs font-medium ${estado.clase}`}>{estado.texto}</span>
                                        {sesion.modo_pey === "demo" && cliente.simulado && (
                                            <span className="ml-2 rounded border border-slate-300 px-1.5 py-0.5 text-xs text-slate-500">Simulado</span>
                                        )}
                                        {cliente.estado_pago === "cobro_enviado" && cliente.expira_en && (
                                            <span className="ml-2 text-xs text-slate-500">Vence {new Date(cliente.expira_en).toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit" })}</span>
                                        )}
                                        {cliente.error && <p className="mt-1 text-xs text-red-700">{cliente.error}</p>}
                                    </td>
                                </tr>
                            )
                        })}
                    </tbody>
                </table>
            </div>
            {aviso && (
                <p role="status" className="rounded-md border border-slate-200 bg-slate-50 px-4 py-2 text-sm text-slate-700">{aviso}</p>
            )}
            {error && (
                <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700">{error}</p>
            )}
            <div className="flex flex-wrap gap-3">
                {hayPorVerificar && (
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60" onClick={handleVerificar} disabled={verificando}>{verificando ? "Verificando…" : "Verificar pagos"}</button>
                )}
                {hayReintentables && (
                    <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" onClick={handleReintentar}>Reintentar cobros fallidos</button>
                )}
                <button className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-300 focus:ring-offset-2 disabled:cursor-not-allowed disabled:border-slate-200 disabled:bg-slate-100 disabled:text-slate-400 disabled:hover:bg-slate-100" onClick={handleNuevaCuenta}>Nueva cuenta</button>  
            </div>
        </PageLayout>
    )
}
