export function TableClientes({ clientes, handleSiguiente }) {
    return (
        <>
            <table>
                <thead>
                    <tr>
                        <th>Numero</th>
                        <th>Monto</th>
                    </tr>
                </thead>
                <tbody>
                    {clientes.map((cliente) => (
                        <tr key={cliente.id}>
                            <td>{cliente.numero}</td>
                            <td>{cliente.monto}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
            <button onClick={handleSiguiente}>Siguiente</button>
        </>
    )
}