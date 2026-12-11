export function TableClientes({ clientes, totales, handleEliminarCliente, handleSiguiente, error }) {
    return (
        <>
            <div className="overflow-x-auto rounded-md border border-slate-200">
                <table className="w-full border-collapse text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-600">
                        <tr>
                            <th className="px-4 py-3 font-semibold">Número</th>
                            <th className="px-4 py-3 font-semibold">Monto</th>
                            <th className="px-4 py-3 font-semibold">Propina</th>
                            <th className="px-4 py-3 font-semibold">Total</th>
                            <th className="px-4 py-3 font-semibold"></th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                        {clientes.length > 0 ? clientes.map((cliente) => (
                            <tr key={cliente.id}>
                                <td className="px-4 py-3">
                                    {cliente.numero}
                                    {cliente.origen === "qr" && <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-500">QR</span>}
                                </td>
                                <td className="px-4 py-3 tabular-nums">${cliente.monto}</td>
                                <td className="px-4 py-3 tabular-nums">{cliente.propina_pct}% (${cliente.propina})</td>
                                <td className="px-4 py-3 font-medium tabular-nums">${cliente.total}</td>
                                <td className="px-4 py-3">
                                    <button
                                        type="button"
                                        className="rounded-md border border-red-700 px-3 py-1 text-sm font-medium text-red-700 transition hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-400 focus:ring-offset-2"
                                        onClick={() => handleEliminarCliente(cliente.id)}
                                        aria-label={`Eliminar cliente ${cliente.numero}`}
                                    >
                                        X
                                    </button>
                                </td>
                            </tr>
                        )) : (
                            <tr>
                                <td className="px-4 py-5 text-slate-500" colSpan="5">Aún no hay clientes registrados.</td>
                            </tr>
                        )}
                    </tbody>
                </table>
            </div>
            <p aria-live="polite" aria-atomic="true" className="mt-3 text-right text-sm font-medium text-slate-700 tabular-nums">
                Suma de montos: ${totales.monto} · Suma de totales: ${totales.total}
            </p>
            <div className="mt-4 flex items-center justify-end gap-4">
                {error && (
                    <p role="alert" className="mr-auto rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700">
                        Error: {error}
                    </p>
                )}
                <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" onClick={handleSiguiente}>Siguiente</button>
            </div>
        </>
    )
}
