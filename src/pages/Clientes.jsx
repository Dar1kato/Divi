import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { FormClientes } from "../components/Clientes/FormClientes"
import { TableClientes } from "../components/Clientes/TableClientes"

export default function Clientes() {
    const [clientes, setClientes] = useState([])
    const navigate = useNavigate()

    function handleGuardarCliente(numero, monto) {
        const newCliente = {
            "id": Date.now(),
            "numero": numero,
            "monto": monto
        }
        setClientes([...clientes, newCliente ])
    }

    function handleSiguiente() {
        console.log("Se han enviado los siguientes valores al backend")
        console.log(clientes)
        console.log("(Aquí el backend guarda a los clientes y procesa el monto final a pagar)")
        navigate("/propina")
    }
    return (
        <>
            <h1>Agegar Clientes</h1>
            <FormClientes handleGuardarCliente={handleGuardarCliente} />
            <TableClientes clientes={clientes} handleSiguiente={handleSiguiente}/>
        </>
    )
}