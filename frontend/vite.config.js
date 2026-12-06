import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',   // 绑定 IPv4，避免 Windows 上 ::1 的 EACCES 问题
    port: 3001,          // 避开 Hyper-V 保留端口范围（5173 落在 5141-5240 内）
    proxy: {
      // 把 /chat 请求代理到 FastAPI 后端，避免跨域
      '/chat': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
