export function TableClientes({ clientes, handleSiguiente }) {
    return (
        <>
            <div className="overflow-x-auto rounded-md border border-slate-200">
                <table className="w-full border-collapse text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-600">
                        <tr>
                            <th className="px-4 py-3 font-semibold">Número</th>
                            <th className="px-4 py-3 font-semibold">Monto</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                        {clientes.length > 0 ? clientes.map((cliente) => (
                            <tr key={cliente.id}>
                                <td className="px-4 py-3">{cliente.numero}</td>
                                <td className="px-4 py-3">{cliente.monto}</td>
                            </tr>
                        )) : (
                            <tr>
                                <td className="px-4 py-5 text-slate-500" colSpan="2">Aún no hay clientes registrados.</td>
                            </tr>
                        )}
                    </tbody>
                </table>
            </div>
            <div className="flex justify-end">
                <button className="rounded-md border border-slate-800 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2" onClick={handleSiguiente}>Siguiente</button>
            </div>
        </>
    )
}