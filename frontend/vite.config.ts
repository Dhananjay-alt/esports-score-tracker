import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// During dev the frontend talks to the backend through the `/api` prefix,
// which Vite proxies to the FastAPI server so there are no CORS surprises.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      // Locally-stored screenshots are served by the backend at /media/*.
      '/media': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
