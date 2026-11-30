import { useState } from "react"
import { useNavigate } from "react-router-dom"

export function FormPropina() {
    const [dejarPropina, setDejarPropina] = useState(false)
    const navigate = useNavigate()

    function handleDejarPropina() {
        setDejarPropina(true)
    }

    function handleNoDejarPropina() {
        console.log("No es necesario hacer operaciones, los montos siguen iguales")
        navigate("/confirmacion")
    }

    function handleConfirmarRepartir() {
        console.log("Se le indica al backend dividir el porcentaje de la propina")
        navigate("/confirmacion")
    }

    return (
        <>
            <h2>¿Dejar Propina?</h2>
            <button onClick={handleDejarPropina}>Sí</button>
            <button onClick={handleNoDejarPropina}>No</button>

            {dejarPropina && 
                <div>
                    <h2>¿Repartir equitativamente?</h2>
                    <button onClick={handleConfirmarRepartir}>Si</button>
                </div>
            }
        </>
    )
}