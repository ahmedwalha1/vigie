import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/health': 'http://127.0.0.1:8001',
      '/config': 'http://127.0.0.1:8001',
      '/incidents': 'http://127.0.0.1:8001',
    },
  },
})
