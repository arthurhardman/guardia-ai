/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Em desenvolvimento, o Vite repassa /api para a API FastAPI (uvicorn na porta 8000).
// No Docker, quem faz esse papel é o nginx (web/nginx.conf).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
  test: { environment: 'jsdom', setupFiles: './src/test/setup.ts', globals: true },
})
