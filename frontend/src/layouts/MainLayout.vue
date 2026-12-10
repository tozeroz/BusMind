<!--
  文件：src/layouts/MainLayout.vue
  用途：定义应用级页面布局。
  存放内容：黑色顶栏（品牌、主导航、实时状态、账号入口）与嵌套路由出口。
  实现功能：提供乘客端统一页面框架，不实现某个页面专属的业务逻辑。
-->
<template>
  <div class="app-shell">
    <header class="topbar">
      <RouterLink class="topbar__brand" to="/home">
        <span class="brand-mark" aria-hidden="true">B</span>
        <span class="brand-word">
          <strong>智行公交</strong>
          <small>BusMind</small>
        </span>
      </RouterLink>

      <nav class="topnav" aria-label="主导航">
        <RouterLink to="/home" :class="{ 'is-active': route.path.startsWith('/home') }">首页</RouterLink>
        <RouterLink to="/profile" :class="{ 'is-active': route.path.startsWith('/profile') }">个人中心</RouterLink>
        <RouterLink to="/home?ai=1" :class="{ 'is-active': route.query.ai === '1' }">AI 助手</RouterLink>
      </nav>

      <div class="topbar__meta">
        <span class="mono share-hidden-mobile">LTA REALTIME</span>
        <span class="mono num">{{ sgtTime }}</span>
        <span class="topbar__user">
          <span>{{ displayName }}</span>
          <span class="topbar__avatar" aria-hidden="true">{{ initial }}</span>
        </span>
      </div>
    </header>

    <main class="main-panel">
      <RouterView />
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { getStoredUser } from '@/api/user'

const route = useRoute()

const user = ref(getStoredUser())
const displayName = computed(() => user.value?.nickname || user.value?.username || '乘客')
const initial = computed(() => {
  const name = displayName.value
  return name ? name.slice(0, 1).toUpperCase() : 'Y'
})

const formatSgt = () => {
  const now = new Date()
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Singapore',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false
  }).format(now) + ' SGT'
}

const sgtTime = ref(formatSgt())
let clockTimer = null

onMounted(() => {
  clockTimer = setInterval(() => {
    sgtTime.value = formatSgt()
  }, 30 * 1000)
})

onBeforeUnmount(() => {
  if (clockTimer) clearInterval(clockTimer)
  clockTimer = null
})
</script>
