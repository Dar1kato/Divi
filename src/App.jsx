import { Route, Routes } from "react-router-dom"

import Clientes from "./pages/Clientes"
import Propina from "./pages/Propina"

function App() {
  return (
    <>
      <Routes >
        <Route path="/" element={<Clientes />}/>
        <Route path="/propina" element={<Propina />}/>
      </Routes>
    </>
  )
}

export default App
