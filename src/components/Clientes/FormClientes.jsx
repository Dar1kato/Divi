import { useState } from "react"

export function FormClientes({ handleGuardarCliente }) {
    const [numero, setNumero] = useState("")
    const [monto, setMonto] = useState("")

    function handleSubmit(event) {
        event.preventDefault()

        handleGuardarCliente(numero, monto)

        setNumero("")
        setMonto("")
    }

    return (
        <form onSubmit={handleSubmit}>
            <label>Ingrese numero:
                <input type="text" value={numero} onChange={(e) => setNumero(e.target.value)} />
            </label>
            <label>Ingresa el monto:
                <input type="number" step="any" value={monto} onChange={(e) => setMonto(e.target.value)} />
            </label>
            <button type="submit">Guardar</button>
        </form>
    )
}