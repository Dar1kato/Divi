import { Route, Routes } from "react-router-dom"

import { OperadorLayout } from "./components/OperadorLayout"
import Clientes from "./pages/Clientes"
import Confirmacion from "./pages/Confirmacion"
import Cobros from "./pages/Cobros"
import Unirse from "./pages/Unirse"

function App() {
  return (
    <Routes>
      <Route path="/unirse/:sesionId" element={<Unirse />} />
      <Route element={<OperadorLayout />}>
        <Route path="/" element={<Clientes />} />
        <Route path="/confirmacion" element={<Confirmacion />} />
        <Route path="/cobros" element={<Cobros />} />
      </Route>
    </Routes>
  )
}

export default App
