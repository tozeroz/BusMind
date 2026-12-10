/**
 * 文件：vite.config.js
 * 用途：配置 Vite 开发和生产构建环境。
 * 存放内容：Vue 插件、路径别名以及本地后端代理配置。
 * 实现功能：统一开发服务器、项目构建和接口代理行为。
 */
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import http from 'node:http'

// Force IPv4 DNS lookup so Vite's proxy never silently falls back to ::1
// while the backend only listens on 127.0.0.1.
const ipv4Agent = new http.Agent({ family: 4 })

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    // 编辑器/工具以“临时文件 + 原子替换”方式保存时会短暂生成 .tmpdir/.tmp，
    // 监听它们会触发 EBUSY 并让 dev server 退出；构建产物目录同样不需要监听
    // （dist 里带有几十 MB 的 pmtiles，监听会直接卡死 watcher）。
    watch: {
      ignored: ['**/*.tmpdir/**', '**/*.tmp', '**/.*.tmpdir/**', '**/dist/**', '**/dist-*/**']
    },
    proxy: {
      '/api': {
        target: process.env.BUSMIND_API_PROXY_TARGET || 'http://127.0.0.1:8001',
        changeOrigin: true,
        timeout: 180000,
        proxyTimeout: 180000,
        secure: false,
        agent: ipv4Agent
      }
    }
  }
})
