import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server on 5173 (talks to the mock gateway on 8080). `host: true` also
// exposes it on the LAN, for testing on a phone.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, host: true },
})
