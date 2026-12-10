/**
 * 文件：src/modules/admin/composables/useAdminData.js
 * 用途：管理端侧栏数据源状态与运维刷新。
 * 存放内容：调度器状态、LTA 健康检查、站点/线路总量与两个刷新动作。
 * 实现功能：把 getApiHealth / getBusArrivalSchedulerStatus / 两个 admin refresh 接口接到统一状态里。
 */
import { computed, onMounted, ref } from 'vue'
import { getBusArrivalSchedulerStatus, refreshAdminLtaBusArrival, refreshAdminLtaTrafficSpeedBands } from '@/api/admin'
import { getApiHealth } from '@/api/health'
import { getLines, getStations } from '@/api/transit'
import { getApiErrorMessage, unwrapData, unwrapList } from '@/api/response'

const DEFAULT_BUS_STOP_CODE = '75009'

function sgtClock(value) {
  const date = value ? new Date(value) : new Date()
  if (Number.isNaN(date.getTime())) return sgtClock()
  return new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  }).format(date)
}

export function useAdminData() {
  const scheduler = ref(null)
  const schedulerOffline = ref(false)
  const schedulerLoading = ref(false)
  const stopsTotal = ref(null)
  const linesTotal = ref(null)
  const syncClock = ref(sgtClock())
  const refreshBusy = ref('')
  const refreshMessage = ref('')
  const healthState = ref({ tone: 'idle', text: '' })

  const stopsLabel = computed(() => (stopsTotal.value == null ? '4079' : String(stopsTotal.value)))
  const linesLabel = computed(() => (linesTotal.value == null ? '273' : String(linesTotal.value)))
  const syncLabel = computed(() => `SYNC ${syncClock.value} SGT`)
  const schedulerLabel = computed(() => {
    if (schedulerOffline.value) return '离线'
    const status = scheduler.value
    if (!status) return '检测中'
    if (!status.enabled) return '未启用'
    return status.running ? '运行中' : '待启动'
  })
  const schedulerInterval = computed(() => {
    const seconds = Number(scheduler.value?.interval_seconds)
    return Number.isFinite(seconds) && seconds > 0 ? seconds : 60
  })

  async function loadSchedulerStatus() {
    schedulerLoading.value = true
    try {
      const response = await getBusArrivalSchedulerStatus()
      scheduler.value = unwrapData(response, null) || {}
      schedulerOffline.value = false
      syncClock.value = sgtClock(scheduler.value?.last_tick_finished_at || scheduler.value?.started_at)
    } catch {
      scheduler.value = null
      schedulerOffline.value = true
    } finally {
      schedulerLoading.value = false
    }
  }

  async function loadTotals() {
    const [linesResult, stationsResult] = await Promise.allSettled([
      getLines({ page: 1, limit: 1 }),
      getStations({ page: 1, limit: 1 })
    ])
    if (linesResult.status === 'fulfilled') {
      const data = unwrapData(linesResult.value, {}) || {}
      const list = unwrapList(linesResult.value, 'lines')
      const total = Number(data.total ?? list.length)
      if (Number.isFinite(total) && total > 0) linesTotal.value = total
    }
    if (stationsResult.status === 'fulfilled') {
      const data = unwrapData(stationsResult.value, {}) || {}
      const list = unwrapList(stationsResult.value, 'stations')
      const total = Number(data.total ?? list.length)
      if (Number.isFinite(total) && total > 0) stopsTotal.value = total
    }
  }

  async function checkHealth() {
    healthState.value = { tone: 'pending', text: '检查中…' }
    try {
      const response = await getApiHealth()
      const data = unwrapData(response, {}) || {}
      const label = [data.status, data.version].filter(Boolean).join(' · ') || 'ok'
      healthState.value = { tone: 'ok', text: `健康检查通过 · ${label}` }
      return { ok: true, message: healthState.value.text }
    } catch (error) {
      healthState.value = {
        tone: 'error',
        text: `健康检查失败 · ${getApiErrorMessage(error, '服务不可用')}`
      }
      return { ok: false, message: healthState.value.text }
    }
  }

  async function refreshBusArrival() {
    if (refreshBusy.value) return
    refreshBusy.value = 'bus-arrival'
    refreshMessage.value = ''
    try {
      const response = await refreshAdminLtaBusArrival({
        bus_stop_code: DEFAULT_BUS_STOP_CODE,
        sync_to_db: true
      })
      const data = unwrapData(response, {}) || {}
      const collected = Number(data.collected)
      const synced = Number(data.synced)
      refreshMessage.value = `到站 ${DEFAULT_BUS_STOP_CODE}：收集 ${Number.isFinite(collected) ? collected : 0} 条 · 入库 ${Number.isFinite(synced) ? synced : 0} 条`
      syncClock.value = sgtClock(data.refreshed_at)
    } catch (error) {
      refreshMessage.value = `到站刷新失败：${getApiErrorMessage(error, 'LTA 服务不可用')}`
    } finally {
      refreshBusy.value = ''
    }
  }

  async function refreshSpeedBands() {
    if (refreshBusy.value) return
    refreshBusy.value = 'speed-bands'
    refreshMessage.value = ''
    try {
      const response = await refreshAdminLtaTrafficSpeedBands({ sync_to_db: true })
      const data = unwrapData(response, {}) || {}
      const collected = Number(data.collected)
      refreshMessage.value = `车速带：收集 ${Number.isFinite(collected) ? collected : 0} 条 · 已同步缓存`
      syncClock.value = sgtClock(data.refreshed_at)
    } catch (error) {
      refreshMessage.value = `车速带刷新失败：${getApiErrorMessage(error, 'LTA 服务不可用')}`
    } finally {
      refreshBusy.value = ''
    }
  }

  onMounted(async () => {
    await Promise.allSettled([loadSchedulerStatus(), loadTotals()])
  })

  return {
    scheduler,
    schedulerOffline,
    schedulerLoading,
    schedulerLabel,
    schedulerInterval,
    stopsTotal,
    linesTotal,
    stopsLabel,
    linesLabel,
    syncLabel,
    refreshBusy,
    refreshMessage,
    healthState,
    loadSchedulerStatus,
    loadTotals,
    checkHealth,
    refreshBusArrival,
    refreshSpeedBands
  }
}
