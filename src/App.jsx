import { Route, Routes } from "react-router-dom"
import { useState } from "react"

import Clientes from "./pages/Clientes"
import Propina from "./pages/Propina"
import Confirmacion from "./pages/Confirmacion"
import Cobros from "./pages/Cobros"

function App() {
  const [clientes, setClientes] = useState([])

  return (
    <>
      <Routes >
        <Route path="/" element={<Clientes clientes={clientes} setClientes={setClientes}/>}/>
        <Route path="/propina" element={<Propina />}/>
        <Route path="/confirmacion" element={<Confirmacion clientes={clientes}/>}/>
        <Route path="/cobros" element={<Cobros />}/>
      </Routes>
    </>
  )
}

export default App
