import { useNavigate } from "react-router-dom"
import { FormClientes } from "../components/Clientes/FormClientes"
import { TableClientes } from "../components/Clientes/TableClientes"
import { PageLayout } from "../components/PageLayout"

export default function Clientes({ clientes, setClientes }) {
    const navigate = useNavigate()

    function handleGuardarCliente(numero, monto) {
        const newCliente = {
            "id": Date.now(),
            "numero": numero,
            "monto": Number(monto)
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
        <PageLayout title="Agregar clientes">
            <FormClientes handleGuardarCliente={handleGuardarCliente} />
            <TableClientes clientes={clientes} handleSiguiente={handleSiguiente}/>
        </PageLayout>
    )
}