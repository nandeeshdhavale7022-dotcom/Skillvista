import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === 'build' ? '/static/analytics-app/' : '/',
  server: {
    host: '127.0.0.1',
    proxy: {
      '/analytics': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
      '/login': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
      '/register': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
      '/logout': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
      '/dashboard': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
      '/intelligent-analytics': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
      '/static': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
    },
  },
  build: {
    outDir: '../static/analytics-app',
    emptyOutDir: true,
    manifest: true,
  },
}))
