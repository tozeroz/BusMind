<!--
  文件：src/modules/admin/components/AdminOperationsPage.vue
  用途：管理端整体外壳与页面切换。
  存放内容：240px 左侧数据导航、数据源状态、运维刷新、退出入口与页面容器。
  实现功能：按设计稿 07 重建管理端双栏布局，不套用 MainLayout 黑色顶栏。
-->
<template>
  <main class="admin-shell admin-console">
    <aside class="admin-sidebar console-sidebar">
      <div class="console-brand">
        <p class="console-brand__title">管理端</p>
        <p class="mono console-brand__mono">ADMIN CONSOLE</p>
        <hr class="rule console-rule" />
      </div>

      <nav class="admin-nav console-nav" aria-label="管理端导航">
        <button
          v-for="item in sections"
          :key="item.key"
          type="button"
          :class="{ 'is-active': activeSection === item.key }"
          @click="selectSection(item.key)"
        >
          {{ item.label }}
        </button>
      </nav>

      <hr class="rule console-rule" />

      <section class="console-data">
        <p class="label">数据源 / DATA</p>
        <p class="data-line"><i class="data-dot"></i>LTA DataMall 在线</p>
        <p class="mono console-mono">{{ syncLabel }}</p>
        <p class="mono console-mono">{{ stopsLabel }} 个站点 / {{ linesLabel }} 条线路</p>
        <p class="tiny console-scheduler">
          自动刷新 {{ schedulerInterval }} 秒 · {{ schedulerLabel }}
        </p>
        <div class="data-refresh">
          <button
            class="btn-link"
            type="button"
            :disabled="Boolean(refreshBusy)"
            @click="refreshBusArrival"
          >
            {{ refreshBusy === 'bus-arrival' ? '刷新中…' : '刷新到站' }}
          </button>
          <span class="refresh-sep">·</span>
          <button
            class="btn-link"
            type="button"
            :disabled="Boolean(refreshBusy)"
            @click="refreshSpeedBands"
          >
            {{ refreshBusy === 'speed-bands' ? '刷新中…' : '刷新车速带' }}
          </button>
        </div>
        <p v-if="refreshMessage" :class="['tiny', 'data-message', { 'is-error': refreshMessage.includes('失败') }]">
          {{ refreshMessage }}
        </p>
      </section>

      <div class="console-side-foot">
        <hr class="rule console-rule" />
        <RouterLink class="console-exit" to="/login" @click="handleExit">退出管理员端 →</RouterLink>
        <p class="mono console-version">BUSMIND v1.0</p>
      </div>
    </aside>

    <section class="admin-main console-main">
      <div class="console-content">
        <component :is="activeComponent" @data-changed="handleDataChanged" />
      </div>

      <footer class="console-footline">
        <span class="mono">ADMIN · 公交线路 / 车辆状态 / 客流趋势</span>
        <span class="mono">BUSMIND / ADMIN</span>
      </footer>
    </section>
  </main>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { clearAuthToken } from '@/api/user'
import { useAdminData } from '@/modules/admin/composables/useAdminData'
import AdminLinePage from './AdminLinePage.vue'
import AdminPassengerFlowPage from './AdminPassengerFlowPage.vue'
import AdminVehiclePage from './AdminVehiclePage.vue'

const sections = [
  { key: 'lines', label: '公交线路' },
  { key: 'vehicles', label: '车辆状态' },
  { key: 'flow', label: '客流趋势' }
]

const componentMap = {
  lines: AdminLinePage,
  vehicles: AdminVehiclePage,
  flow: AdminPassengerFlowPage
}

const activeSection = ref('lines')
const activeComponent = computed(() => componentMap[activeSection.value] || AdminLinePage)

const route = useRoute()
const router = useRouter()
const sectionKeys = sections.map((item) => item.key)
if (sectionKeys.includes(String(route.query.section))) {
  activeSection.value = String(route.query.section)
}

function selectSection(key) {
  if (!sectionKeys.includes(key)) return
  activeSection.value = key
  router.replace({
    query: key === 'lines' ? {} : { section: key }
  })
}

const {
  schedulerInterval,
  schedulerLabel,
  stopsLabel,
  linesLabel,
  syncLabel,
  refreshBusy,
  refreshMessage,
  refreshBusArrival,
  refreshSpeedBands,
  loadTotals
} = useAdminData()

function handleDataChanged() {
  loadTotals()
}

function handleExit() {
  clearAuthToken()
}
</script>

<style scoped>
.console-sidebar {
  padding: 34px 24px 20px;
  gap: 0;
  background: var(--paper-deep);
}

.console-brand__title {
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.4px;
}

.console-brand__mono {
  margin-top: 6px;
  font-size: 8.5px;
  letter-spacing: 2px;
  color: var(--muted);
}

.console-rule {
  margin: 18px 0;
}

.console-nav {
  margin: 0 -24px;
  gap: 2px;
}

.console-nav button {
  width: 100%;
  padding: 10px 24px;
  border-left: 2px solid transparent;
  color: var(--muted);
  font-size: 12.5px;
  text-align: left;
}

.console-nav button:hover {
  color: var(--ink);
}

.console-nav button.is-active {
  border-left-color: var(--ink);
  color: var(--ink);
  font-weight: 700;
}

.console-data {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.data-line {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 4px;
  font-size: 10.5px;
  color: var(--ink);
}

.data-dot {
  display: inline-block;
  width: 5px;
  height: 5px;
  background: var(--ink);
}

.console-mono {
  font-size: 8.5px;
  letter-spacing: 0.6px;
  color: var(--muted);
}

.console-scheduler {
  font-size: 9.5px;
  color: var(--muted);
}

.data-refresh {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;
}

.data-refresh .btn-link {
  font-size: 10px;
  color: var(--ink);
}

.refresh-sep {
  color: var(--muted-2);
  font-size: 9px;
}

.data-message {
  padding-top: 4px;
  border-top: 1px solid var(--line-soft);
  line-height: 1.55;
}

.data-message.is-error {
  color: var(--error);
}

.console-side-foot {
  margin-top: auto;
  padding-top: 24px;
}

.console-side-foot .console-rule {
  margin: 0 0 16px;
}

.console-exit {
  font-size: 11.5px;
  color: #3a3a3d;
}

.console-exit:hover {
  color: var(--ink);
  border-bottom: 1px solid var(--line-strong);
}

.console-version {
  margin-top: 10px;
  font-size: 8.5px;
  letter-spacing: 1px;
}

.console-main {
  display: flex;
  flex-direction: column;
  height: 100vh;
  min-width: 0;
  padding: 84px 24px 0 40px;
  overflow: hidden;
}

.console-content {
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
  overflow-y: auto;
  scrollbar-width: thin;
}

.console-footline {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 24px 0 14px;
  margin-top: 24px;
}

.console-footline .mono {
  font-size: 8.5px;
  letter-spacing: 0.8px;
  color: var(--muted-2);
}

@media (max-width: 960px) {
  .console-sidebar {
    padding: 24px 20px;
  }

  .console-nav {
    margin: 0 -20px;
  }

  .console-nav button {
    padding: 9px 20px;
  }

  .console-main {
    height: auto;
    padding: 32px 20px 0;
  }
}
</style>

<style>
/* 管理端页面共享排版：只作用于 .admin-console 内，避免影响其它页面。 */
.admin-console .admin-page {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

/* 线路、车辆两页撑满内容区：左右两栏高度跟随窗口变化，不再用固定 px */
.admin-console .line-page,
.admin-console .vehicle-page {
  height: 100%;
  min-height: 0;
}

.admin-console .page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  padding-bottom: 20px;
  border-bottom: 1px solid var(--line);
}

.admin-console .page-head__title {
  font-size: 32px;
  font-weight: 700;
  letter-spacing: -1px;
  line-height: 1.04;
}

.admin-console .page-head__sub {
  margin-top: 7px;
  font-size: 11.5px;
  color: var(--muted);
}

.admin-console .page-head__actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 0 0 auto;
}

.admin-console .source-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 28px;
  padding: 0 12px;
  border: 1px solid rgba(13, 13, 14, 0.25);
  font-size: 9.5px;
  letter-spacing: 1.2px;
  color: var(--ink);
  white-space: nowrap;
}

.admin-console .source-dot {
  display: inline-block;
  width: 5px;
  height: 5px;
  background: var(--ink);
}

@media (max-width: 720px) {
  .admin-console .page-head {
    flex-direction: column;
  }

  .admin-console .page-head__title {
    font-size: 28px;
  }
}
</style>
