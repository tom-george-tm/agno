import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  server: {
    port: 5173,
    proxy: {
      '/agents': 'http://localhost:8888',
      '/teams': 'http://localhost:8888',
      '/sessions': {
        target: 'http://localhost:8888',
        ws: true,
      },
      '/tools': 'http://localhost:8888',
      '/workflows': 'http://localhost:8888',
    },
  },
})
