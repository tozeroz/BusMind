<!--
  文件：src/modules/home/components/SelectedStationDetailCard.vue
  用途：展示用户在首页地图中选中的公交站点详情。
  存放内容：站点编号/状态、经停线路、客流预测与载客预测，以及数据来源说明。
  实现功能：按纸面／墨色设计系统呈现站点详情卡，并向首页派发关闭、展开线路与选择线路事件。
-->
<template>
  <article class="station-card map-chart-card">
    <header class="card-head">
      <div class="card-head__main">
        <p class="label">站点详情 / STATION</p>
        <h2 class="card-title" :title="station.name || '公交站点'">{{ station.name || '公交站点' }}</h2>
        <p class="card-sub">
          站点编号
          <span class="mono mono--ink num">{{ stationId || '—' }}</span>
          <template v-if="stationCode && String(stationCode) !== String(stationId)">
            · 站点编码 <span class="mono mono--ink num">{{ stationCode }}</span>
          </template>
        </p>
        <p v-if="stationAddressText" class="card-sub card-sub--geo">{{ stationAddressText }}</p>
      </div>
      <button v-if="!embedded" class="card-close" type="button" @click="closeCard">关闭</button>
    </header>

    <div class="card-body">
      <dl class="stat-grid">
        <div class="stat">
          <dt class="label">站点编码</dt>
          <dd class="stat__value num">{{ stationCode }}</dd>
        </div>
        <div class="stat stat--end">
          <dt class="label">运行状态</dt>
          <dd :class="['stat__value', { 'is-warn': !isRunning }]">{{ statusLabel(station.stationStatus) }}</dd>
        </div>
      </dl>

      <hr class="rule" />

      <section class="routes-block" aria-labelledby="station-routes-title">
        <header class="section-head">
          <span id="station-routes-title" class="label">连接该站点的公交线路</span>
          <span class="section-count num">{{ routeCount }} 条</span>
        </header>

        <ul v-if="isRoutesExpanded && visibleRoutes.length" class="route-list">
          <li v-for="route in visibleRoutes" :key="routeKey(route)">
            <button class="route-row" type="button" @click="emit('select-route', route)">
              <span class="route-marker" aria-hidden="true"></span>
              <strong class="route-line">{{ routeLabel(route) }}</strong>
              <span class="route-dir">{{ route.start_station || '起点待定' }} → {{ route.end_station || '终点待定' }}</span>
            </button>
          </li>
        </ul>
        <p v-else-if="isRoutesExpanded" class="empty-line">暂无线路数据 · 稍后重新选择站点试试。</p>
        <p v-else class="empty-line">经停线路已收起 · 点下方「查看经过线路」展开。</p>
      </section>

      <div v-if="!compact" class="action-row">
        <button class="text-action" type="button" @click="showRoutes">{{ routesActionLabel }}</button>
        <button
          class="text-action"
          type="button"
          :aria-pressed="isStationFavorite"
          @click="isStationFavorite = !isStationFavorite"
        >{{ isStationFavorite ? '已收藏该站点 ★' : '收藏此站点 ☆' }}</button>
      </div>

      <p v-if="!compact" class="source">数据来源 LTA · 更新于 {{ updatedAt }}</p>

      <section v-if="stationId && !compact" class="forecast-block" aria-labelledby="station-flow-title">
        <header class="section-head">
          <span id="station-flow-title" class="label">客流预测 / FLOW FORECAST</span>
          <span class="section-count">{{ flowPredictions.length ? '未来 4 小时' : 'HISTORY' }}</span>
        </header>

        <div v-if="flowLoading" class="forecast-skeleton" aria-hidden="true">
          <span v-for="n in 3" :key="n" :class="['skeleton', 'skeleton-row', `is-${n}`]"></span>
        </div>
        <div v-else-if="flowError" class="error-box">
          <span class="mono">FLOW / {{ flowErrorCode }}</span>
          <p>{{ flowError }}</p>
          <button class="text-action" type="button" @click="loadFlowPrediction">重试</button>
        </div>
        <ul v-else-if="flowPredictions.length" class="forecast-list">
          <li v-for="(item, index) in flowPredictions" :key="item.prediction_id || `${item.predict_time}-${index}`">
            <span class="mono mono--ink num">{{ formatClock(item.predict_time) }}</span>
            <strong class="num">{{ numberOrDash(item.predicted_flow) }} 人</strong>
            <span>{{ levelLabel(item.crowd_level) }}</span>
            <span class="mono num">{{ confidenceLabel(item.confidence) }}</span>
          </li>
        </ul>
        <p v-else class="empty-line">暂无客流预测 · 可先参考实时到站与地图客流。</p>
      </section>

      <section v-if="stationId && !compact" class="forecast-block" aria-labelledby="station-load-title">
        <header class="section-head">
          <span id="station-load-title" class="label">载客预测 / LOAD FORECAST</span>
          <span class="section-count">{{ loadLineId ? 'NEXT BUS' : 'NO LINE' }}</span>
        </header>

        <div v-if="loadLoading" class="forecast-skeleton" aria-hidden="true">
          <span :class="['skeleton', 'skeleton-row', 'is-1']"></span>
          <span :class="['skeleton', 'skeleton-row', 'is-2']"></span>
        </div>
        <div v-else-if="loadError" class="error-box">
          <span class="mono">LOAD / {{ loadErrorCode }}</span>
          <p>{{ loadError }}</p>
          <button class="text-action" type="button" @click="loadVehiclePrediction">重试</button>
        </div>
        <dl v-else-if="loadPrediction" class="load-forecast">
          <div>
            <dt class="label">预测客载</dt>
            <dd class="num">{{ numberOrDash(loadPrediction.predicted_onboard_count) }} / {{ numberOrDash(loadPrediction.capacity) }}</dd>
          </div>
          <div>
            <dt class="label">客载率</dt>
            <dd class="num">{{ percentLabel(loadPrediction.predicted_load_rate) }}</dd>
          </div>
          <div>
            <dt class="label">状态</dt>
            <dd>{{ levelLabel(loadPrediction.predicted_load_level) }}</dd>
          </div>
          <div>
            <dt class="label">置信度</dt>
            <dd class="num">{{ confidenceLabel(loadPrediction.confidence) }}</dd>
          </div>
        </dl>
        <p v-else class="empty-line">
          {{ loadLineId ? '暂无载客预测 · 可稍后重试。' : '缺少线路车辆数据，暂不调用载客预测。' }}
        </p>
      </section>
    </div>
  </article>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { getPassengerFlowPrediction } from '@/api/history'
import { predictPassengerLoad } from '@/api/intelligence'
import { getApiErrorMessage, unwrapData } from '@/api/response'

const emit = defineEmits(['close', 'show-routes', 'close-routes', 'select-route'])

const props = defineProps({
  station: {
    type: Object,
    required: true
  },
  isRoutesExpanded: {
    type: Boolean,
    default: false
  },
  // 放进右侧抽屉时由抽屉提供标题与关闭按钮，卡片自身不再重复。
  embedded: {
    type: Boolean,
    default: false
  },
  // compact：放进右侧“起点/目的地”上下分栏时，隐藏预测块，保证两段同屏可见。
  compact: {
    type: Boolean,
    default: false
  }
})

const showAllRoutes = ref(false)
const isStationFavorite = ref(false)
const flowLoading = ref(false)
const flowError = ref('')
const flowErrorCode = ref('')
const flowPredictions = ref([])
const loadLoading = ref(false)
const loadError = ref('')
const loadErrorCode = ref('')
const loadPrediction = ref(null)
const updatedAt = ref('')

let flowSequence = 0
let loadSequence = 0

const stationId = computed(() => {
  const value = Number(props.station?.id ?? props.station?.station_id ?? props.station?.stop_id)
  return Number.isInteger(value) && value > 0 ? value : null
})

const stationCode = computed(() => (
  String(props.station?.stationCode || props.station?.busStopCode || '').trim() || '—'
))

const stationAddressText = computed(() => {
  const zone = String(props.station?.zone || '').trim()
  const address = String(props.station?.address || props.station?.road_name || '').trim()
  return [
    zone ? `区域 ${zone}` : '',
    address ? `地址 ${address}` : ''
  ].filter(Boolean).join(' · ')
})

const loadLineId = computed(() => {
  const station = props.station || {}
  const candidates = [
    ...(Array.isArray(station.lineIds) ? station.lineIds : []),
    station.line_id
  ]
  const value = Number(candidates.find((item) => Number(item) > 0))
  return Number.isInteger(value) && value > 0 ? value : null
})

const routeList = computed(() => (Array.isArray(props.station?.routesList) ? props.station.routesList : []))

const routeCount = computed(() => {
  if (routeList.value.length) return routeList.value.length
  const lineIds = props.station?.lineIds
  if (Array.isArray(lineIds) && lineIds.length) return lineIds.length
  const text = String(props.station?.routes || '').trim()
  if (!text || text === '暂无线路关联') return 0
  return text.split('/').map((item) => item.trim()).filter(Boolean).length
})

const visibleRoutes = computed(() => (
  showAllRoutes.value ? routeList.value : routeList.value.slice(0, 4)
))

const routesActionLabel = computed(() => {
  if (!props.isRoutesExpanded) return '查看经过线路 →'
  if (showAllRoutes.value) return '收起多余路线 ↑'
  return '查看更多路线 →'
})

const isRunning = computed(() => {
  const status = String(props.station?.stationStatus || '').toLowerCase()
  if (!status) return true
  if (/inactive|offline|suspend|暂停|停运/.test(status)) return false
  return /active|running|normal|正常/.test(status)
})

const statusLabel = (status) => {
  const value = String(status || '').toLowerCase()
  if (!value) return '正常运行'
  if (/inactive|offline|suspend|暂停|停运/.test(value)) return '暂停服务'
  if (/active|running|normal|正常/.test(value)) return '正常运行'
  return status
}

const routeLabel = (route) => (
  route?.line_name || route?.title || route?.service_no || `线路 ${route?.line_id || route?.id || '—'}`
)

const routeKey = (route) => (
  `${route?.line_id || route?.id || route?.line_name}-${route?.direction || ''}-${route?.start_station || ''}-${route?.end_station || ''}`
)

const numberOrDash = (value) => {
  if (value === null || value === undefined || value === '') return '—'
  const number = Number(value)
  return Number.isFinite(number) ? String(Math.round(number)) : '—'
}

const percentLabel = (value) => {
  if (value === null || value === undefined || value === '') return '—'
  const number = Number(value)
  return Number.isFinite(number) ? `${Math.round(number * 100)}%` : '—'
}

const confidenceLabel = (value) => {
  if (value === null || value === undefined || value === '') return '置信 —'
  const number = Number(value)
  return Number.isFinite(number) ? `置信 ${Math.round(number * 100)}%` : '置信 —'
}

const levelLabel = (value) => ({
  seats_available: '有座位',
  standing_available: '可站立',
  limited_standing: '较拥挤',
  overcrowded: '过度拥挤',
  SEA: '有座位',
  SDA: '可站立',
  LSD: '较拥挤',
  low: '舒适',
  medium: '适中',
  high: '拥挤',
  very_high: '非常拥挤'
}[value] || value || '未知')

const formatClock = (value) => {
  const date = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(date.getTime())) return '--:--'
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  })
}

const errorCode = (error) => {
  const status = error?.response?.status
  if (status) return `HTTP ${status}`
  if (error?.code) return String(error.code)
  return 'NETWORK'
}

const timestampOf = (value) => {
  const time = new Date(value || 0).getTime()
  return Number.isFinite(time) ? time : 0
}

const loadFlowPrediction = async () => {
  const id = stationId.value
  if (!id) return
  const sequence = ++flowSequence
  flowLoading.value = true
  flowError.value = ''
  flowErrorCode.value = ''
  try {
    const response = await getPassengerFlowPrediction({
      target_type: 'station',
      target_id: String(id)
    })
    if (sequence !== flowSequence) return
    const data = unwrapData(response, [])
    const items = Array.isArray(data) ? data : (Array.isArray(data?.items) ? data.items : [])
    const latest = items.reduce((max, item) => Math.max(max, timestampOf(item?.prediction_time)), 0)
    const batch = latest
      ? items.filter((item) => timestampOf(item?.prediction_time) === latest)
      : items
    flowPredictions.value = batch
      .slice()
      .sort((a, b) => timestampOf(a.predict_time) - timestampOf(b.predict_time))
      .slice(0, 4)
  } catch (error) {
    if (sequence !== flowSequence) return
    flowPredictions.value = []
    flowError.value = getApiErrorMessage(error, '客流预测暂不可用')
    flowErrorCode.value = errorCode(error)
  } finally {
    if (sequence === flowSequence) flowLoading.value = false
  }
}

const loadVehiclePrediction = async () => {
  const id = stationId.value
  const lineId = loadLineId.value
  loadSequence += 1
  const sequence = loadSequence
  loadPrediction.value = null
  loadError.value = ''
  loadErrorCode.value = ''
  if (!id || !lineId) {
    loadLoading.value = false
    return
  }
  loadLoading.value = true
  try {
    const response = await predictPassengerLoad({ line_id: lineId, station_id: id })
    if (sequence !== loadSequence) return
    loadPrediction.value = unwrapData(response, null)
  } catch (error) {
    if (sequence !== loadSequence) return
    loadError.value = getApiErrorMessage(error, '载客预测暂不可用')
    loadErrorCode.value = errorCode(error)
  } finally {
    if (sequence === loadSequence) loadLoading.value = false
  }
}

const showRoutes = () => {
  if (!props.isRoutesExpanded) {
    emit('show-routes')
    return
  }
  if (!showAllRoutes.value && routeList.value.length > 4) {
    showAllRoutes.value = true
  } else {
    showAllRoutes.value = !showAllRoutes.value
  }
  emit('show-routes')
}

const closeCard = () => {
  if (props.isRoutesExpanded) emit('close-routes')
  emit('close')
}

watch(stationId, () => {
  showAllRoutes.value = false
  flowPredictions.value = []
  loadPrediction.value = null
  flowError.value = ''
  loadError.value = ''
  loadFlowPrediction()
  loadVehiclePrediction()
})

onMounted(() => {
  updatedAt.value = formatClock(new Date())
  loadFlowPrediction()
  loadVehiclePrediction()
})
</script>

<style scoped>
.station-card {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-height: calc(100vh - var(--topbar-height, 64px) - 48px);
  overflow: hidden;
  border: 1px solid var(--line);
  background: var(--card);
  color: var(--ink);
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px;
  border-bottom: 1px solid var(--line);
}

.card-head__main {
  min-width: 0;
}

.card-title {
  margin: 9px 0 0;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.9px;
  line-height: 1.08;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.card-sub {
  margin-top: 7px;
  font-size: 10px;
  line-height: 1.5;
  color: var(--muted);
}

.card-sub--geo {
  margin-top: 3px;
  letter-spacing: 0.2px;
  color: var(--muted-2);
}

.card-sub .mono {
  font-size: 10px;
}

.card-close {
  flex: 0 0 auto;
  padding: 1px 0;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.4;
  border-bottom: 1px solid transparent;
}

.card-close:hover {
  color: var(--ink);
  border-bottom-color: var(--ink);
}

.card-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 20px 18px;
  scrollbar-color: var(--line-strong) transparent;
}

.stat-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 16px;
  margin: 0;
}

.stat {
  min-width: 0;
}

.stat--end {
  text-align: right;
}

.stat__value {
  margin: 5px 0 0;
  color: var(--ink);
  font-size: 12.5px;
  font-weight: 400;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.stat__value.is-warn {
  color: var(--error);
}

.rule {
  height: 1px;
  margin: 16px 0;
  border: 0;
  background: var(--line);
}

.routes-block {
  min-width: 0;
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.section-count {
  flex: 0 0 auto;
  color: var(--muted-2);
  font-size: 9px;
  letter-spacing: 0.6px;
  text-transform: uppercase;
}

.route-list {
  margin: 2px 0 0;
  padding: 0;
  list-style: none;
}

.route-row {
  display: grid;
  grid-template-columns: 6px minmax(42px, auto) minmax(0, 1fr);
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 9px 0;
  text-align: left;
  border-bottom: 1px solid var(--line-soft);
  background: transparent;
}

.route-row:hover .route-line,
.route-row:hover .route-dir {
  color: var(--ink);
}

.route-row:hover .route-marker {
  background: var(--ink);
}

.route-marker {
  width: 6px;
  height: 6px;
  background: var(--ink);
}

.route-line {
  color: var(--ink);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: -0.1px;
  white-space: nowrap;
}

.route-dir {
  min-width: 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 10.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.empty-line {
  margin: 12px 0 0;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.6;
}

.action-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
}

.text-action {
  padding: 0 0 1px;
  color: var(--ink);
  font-size: 11px;
  line-height: 1.4;
  text-align: left;
  border-bottom: 1px solid transparent;
}

.text-action:hover {
  border-bottom-color: var(--ink);
}

.text-action:disabled {
  color: var(--muted-2);
  cursor: not-allowed;
}

.source {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--line-soft);
  color: var(--muted-2);
  font-size: 9px;
  letter-spacing: 0.2px;
}

.forecast-block {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
}

.forecast-skeleton {
  display: grid;
  gap: 10px;
  margin-top: 14px;
}

.skeleton-row {
  display: block;
  height: 11px;
}

.skeleton-row.is-1 {
  width: 82%;
}

.skeleton-row.is-2 {
  width: 64%;
}

.skeleton-row.is-3 {
  width: 74%;
}

.forecast-list {
  margin: 6px 0 0;
  padding: 0;
  list-style: none;
}

.forecast-list li {
  display: grid;
  grid-template-columns: 42px minmax(58px, auto) minmax(0, 1fr) auto;
  align-items: baseline;
  gap: 10px;
  padding: 7px 0;
  border-bottom: 1px solid var(--line-soft);
  font-size: 11px;
}

.forecast-list li:last-child {
  border-bottom: 0;
}

.forecast-list strong {
  color: var(--ink);
  font-size: 11.5px;
}

.forecast-list span {
  color: var(--muted);
}

.load-forecast {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 16px;
  margin: 14px 0 0;
}

.load-forecast div {
  min-width: 0;
}

.load-forecast dd {
  margin: 4px 0 0;
  color: var(--ink);
  font-size: 12.5px;
}

.error-box {
  margin-top: 12px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  background: var(--paper-deep);
}

.error-box .mono {
  color: var(--ink);
  letter-spacing: 1.2px;
}

.error-box p {
  margin: 5px 0 9px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.55;
}

@media (max-width: 520px) {
  .card-head {
    padding: 16px;
  }

  .card-body {
    padding: 14px 16px 16px;
  }

  .card-title {
    font-size: 24px;
  }

  .forecast-list li {
    grid-template-columns: 40px minmax(50px, auto) minmax(0, 1fr);
    row-gap: 3px;
  }

  .forecast-list li span:last-child {
    grid-column: 2 / -1;
  }
}
</style>
