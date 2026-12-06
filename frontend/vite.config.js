import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Expone Vite en la red local (abrir el QR desde un celular en el mismo Wi-Fi).
    host: true,
    // Vite rechaza hosts desconocidos; estos son los de los túneles más comunes.
    allowedHosts: ['.trycloudflare.com', '.ngrok-free.app', '.ngrok.app'],
    // El front y el backend salen por un solo puerto: con un túnel basta un link.
    // 127.0.0.1 y no "localhost": evita que Node intente IPv6 (::1) y falle.
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
})
