import { QRCodeSVG } from "qrcode.react"

export function QrPanel({ sesionId, conectado }) {
    // VITE_PUBLIC_URL: dirección con la que los celulares abren la página
    // (IP de tu red o dominio desplegado). Sin ella se usa la actual.
    const base = (import.meta.env.VITE_PUBLIC_URL || window.location.origin).replace(/\/$/, "")
    const url = `${base}/unirse/${sesionId}`
    const esLocal = /^https?:\/\/(localhost|127\.0\.0\.1)/.test(base)
    const esRedLocal = /^https?:\/\/(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)/.test(base)

    return (
        <section className="flex flex-col items-center gap-4 rounded-md border border-slate-200 bg-slate-50 p-4 sm:flex-row sm:p-5">
            <div className="shrink-0 rounded-md border border-slate-200 bg-white p-3">
                <QRCodeSVG value={url} size={176} />
            </div>
            <div className="min-w-0 space-y-2 text-center sm:text-left">
                <h2 className="text-lg font-medium">Que los comensales escaneen el QR</h2>
                <p className="text-sm leading-6 text-slate-600">
                    Cada quien captura su teléfono, su monto y su propina, y aparece abajo en tiempo real.
                </p>
                <p className="break-all text-xs text-slate-500">{url}</p>
                {esLocal && (
                    <p role="alert" className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                        Estás en localhost: los celulares no podrán abrir este QR. Abre esta página desde la URL
                        pública de tu túnel, o define VITE_PUBLIC_URL con la IP de tu red.
                    </p>
                )}
                {esRedLocal && (
                    <p className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
                        Esta dirección solo funciona para celulares conectados al mismo Wi-Fi. Para clientes con
                        datos móviles, abre esta página desde la URL pública de tu túnel.
                    </p>
                )}
                {conectado ?
                    <p className="text-xs text-green-500">● Conectado</p>
                :
                    <p className="text-xs text-slate-500">○ Reconectando…</p>
                }
            </div>
        </section>
    )
}
