import { useNavigate } from "react-router-dom"
import sumarCantidades from "../logic/confirmacion"

export default function Confirmacion({ clientes }) {
    const navigate = useNavigate()

    function handleConfirmar() {
        console.log("Al precionar 'confirmar' se manda la orden al backend para tomar los datos de todos los clientes y generar sus ordenes de pago")
        navigate("/cobros")
    }

    function handleRegresar() {
        navigate("/")
    }

    return (
        <>
            <h1>Confirmación</h1>
            <h2>Total a pagar: {sumarCantidades(clientes)}</h2>
            <h2>¿Es correcto?</h2>
            <button onClick={handleConfirmar}>Si</button>
            <button onClick={handleRegresar}>Regresar</button>
        </>
    )
}