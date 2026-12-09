/**
 * 文件：src/main.js
 * 用途：启动 Vue 3 前端应用。
 * 存放内容：应用创建、路由注册和全局样式加载代码。
 * 实现功能：将完成配置的 BusMind 应用挂载到浏览器页面。
 */
import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import './styles/index.css'

/**
 * 本地演示开关（只影响 DEV）：
 * 没有 MySQL 的机器上，用 `npm run dev:demo` 启动时会注入一个占位登录，
 * 让 /home 与 AI 浮窗可以直接手测；生产构建（import.meta.env.DEV=false）不会执行。
 */
if (import.meta.env.DEV && import.meta.env.VITE_DEV_FAKE_LOGIN === 'true') {
  if (!sessionStorage.getItem('busmind_access_token')) {
    sessionStorage.setItem('busmind_access_token', 'dev-placeholder-token')
    sessionStorage.setItem(
      'busmind_current_user',
      JSON.stringify({ user_id: 9900001, username: 'dev-demo', nickname: '本地演示', role: 'passenger' })
    )
  }
}

createApp(App).use(router).mount('#app')
