import { useNavigate } from "react-router-dom"
import { PageLayout } from "../components/PageLayout"
import { useSesionOperador } from "../context/sesionOperadorContext"

export default function Cobros() {
    const navigate = useNavigate()
    const { sesion, reiniciar } = useSesionOperador()

    function handleNuevaCuenta() {
        reiniciar()
        navigate("/")
    }

    return (
        <PageLayout title="Cobros">
            {sesion?.cuenta_id ? (
                <section className="space-y-1 rounded-md border border-green-200 bg-green-50 p-4 sm:p-5">
                    <p className="text-sm font-medium text-green-800">Cuenta #{sesion.cuenta_id} guardada</p>
                    <p className="text-sm text-green-700">{sesion.clientes.length} clientes · Total ${sesion.totales.total}</p>
                </section>
            ) : (
                <p className="text-sm text-slate-600">Todavía no hay una cuenta confirmada.</p>
            )}
            <section className="space-y-3 rounded-md border border-dashed border-slate-300 bg-slate-50 p-4 sm:p-5">
                <p className="text-sm font-medium text-slate-700">Wireframe en progreso</p>
                <p className="text-sm leading-6 text-slate-600">Aquí se mostrará la confirmación de los cobros mediante el websocket de Pey.</p>
            </section>
            <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" onClick={handleNuevaCuenta}>Nueva cuenta</button>
        </PageLayout>
    )
}
