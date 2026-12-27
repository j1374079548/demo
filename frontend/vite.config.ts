import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 同源融合：dev 期 /api /ws 代理到本地 FastAPI；build 产物由 FastAPI 直接托管
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8100', changeOrigin: true },
      '/ws': { target: 'ws://127.0.0.1:8100', ws: true }
    }
  },
  build: { outDir: 'dist', chunkSizeWarningLimit: 1500 }
})
