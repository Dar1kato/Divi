import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { FormClientes } from "../components/Clientes/FormClientes"
import { TableClientes } from "../components/Clientes/TableClientes"
import { PageLayout } from "../components/PageLayout"
import {
    postClientes,
    nuevoCliente,
} from "../logic/clientes"

export default function Clientes({ clientes, setClientes }) {
    const [error, setError] = useState("")
    const navigate = useNavigate()

    function handleGuardarCliente(numero, monto) {
        setClientes([...clientes, nuevoCliente(numero, monto) ])
    }

    function handleSiguiente() {
        if (clientes.length < 2) {
            setError("Se necesitan más de un cliente para continuar")
            return
        }

        postClientes(clientes)
        navigate("/propina")
    }
    return (
        <PageLayout title="Agregar clientes">
            <FormClientes handleGuardarCliente={handleGuardarCliente} />
            <TableClientes clientes={clientes} handleSiguiente={handleSiguiente} error={error}/>
        </PageLayout>
    )
}