import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const apiTarget = env.VITE_API_BASE_URL || 'http://localhost:8000'

  return {
    plugins: [react()],
    server: {
      port: 5174,
      proxy: {
        '/api': { target: apiTarget, changeOrigin: true },
        '/health': { target: apiTarget, changeOrigin: true },
        '/traces': { target: apiTarget, changeOrigin: true },
        '/agent': { target: apiTarget, changeOrigin: true },
        '/mcp': { target: apiTarget, changeOrigin: true },
        '/squad': { target: apiTarget, changeOrigin: true },
        '/rag': { target: apiTarget, changeOrigin: true },
        '/eval': { target: apiTarget, changeOrigin: true },
      },
    },
  }
})

