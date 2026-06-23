import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      // '@' 指向 src/，组件/composable 之间用 '@/...' 绝对导入，免去 ../../ 地狱。
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    // 5173/5174 常被别的项目或 Docker 占用，固定到一个独立端口，避免和它们抢。
    port: 5180,
    // 端口被占时直接报错退出，而不是 vite 偷偷挪到别的端口——静默换端口会让你
    // 以为还在原端口、刷新却命中别人的服务器（404）。strictPort 让冲突立刻暴露。
    strictPort: true,
  },
})
