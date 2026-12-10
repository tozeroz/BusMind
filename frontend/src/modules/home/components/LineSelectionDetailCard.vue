<!--
  文件：src/modules/home/components/LineSelectionDetailCard.vue
  用途：展示用户从站点详情中选中的公交线路详情。
  存放内容：线路编号、服务方向、运营信息、选中站点车辆客载与数据来源。
  实现功能：按纸面／墨色设计系统呈现线路详情卡，并向首页派发关闭、查看地图与重试事件。
-->
<template>
  <article class="line-card map-chart-card">
    <header class="card-head">
      <div class="card-head__row">
        <div class="card-head__main">
          <p class="label">当前线路 / LINE</p>
          <h2 class="card-title" :title="lineTitle">{{ lineTitle }}</h2>
          <p class="card-sub" :title="subLine">{{ subLine }}</p>
        </div>
        <button v-if="!embedded" class="card-close" type="button" @click="emit('close')">关闭</button>
      </div>

      <div class="action-grid">
        <button
          v-if="canFavorite"
          class="btn btn--outline"
          type="button"
          :disabled="favoriteLoading || favoriteProcessing"
          @click="handleFavorite"
        >{{ favoriteLoading || favoriteProcessing ? '处理中…' : isFavorite ? '已收藏线路 ★' : '收藏线路 ☆' }}</button>
        <button
          v-else
          class="btn btn--outline"
          type="button"
          disabled
        >收藏线路 ☆</button>
        <button class="btn btn--primary" type="button" @click="openMap">查看地图 →</button>
      </div>
      <p v-if="favoriteMessage" class="favorite-message" role="status">{{ favoriteMessage }}</p>
    </header>

    <div class="card-body">
      <dl class="kv-list">
        <div v-for="fact in facts" :key="fact.label" class="kv-row">
          <dt class="label">{{ fact.label }}</dt>
          <dd :class="['kv-value', { 'is-warn': fact.warn }]">{{ fact.value }}</dd>
        </div>
      </dl>

      <section class="load-block" aria-labelledby="line-load-title">
        <header class="section-head">
          <div class="section-head__main">
            <span id="line-load-title" class="label">选中站点客载 / LOAD</span>
            <p class="load-station">{{ stationName || (stationId ? `站点 ${stationId}` : '当前选中站点') }}</p>
          </div>
          <span class="section-count">{{ loadRows.length }} 辆车</span>
        </header>

        <div v-if="loading" class="load-skeleton" aria-hidden="true">
          <div v-for="n in 3" :key="n" class="load-skeleton__row">
            <span class="skeleton skeleton__plate"></span>
            <span class="skeleton skeleton__status"></span>
            <span class="skeleton skeleton__metric"></span>
          </div>
          <span class="skeleton skeleton__summary"></span>
        </div>
        <div v-else-if="error" class="error-box">
          <span class="mono">LOAD / {{ errorCodeText }}</span>
          <p>{{ error }}</p>
          <button class="text-action" type="button" @click="emit('retry')">重试</button>
        </div>
        <ul v-else-if="loadRows.length" class="load-list">
          <li v-for="(row, index) in loadRows" :key="`${row.key}-${index}`">
            <strong class="load-plate">{{ row.plate }}</strong>
            <span class="load-level">{{ row.level }}</span>
            <span class="load-metric num">{{ row.metric }}</span>
          </li>
        </ul>
        <p v-else class="empty-line">暂无数据 · 该线路暂无可用车辆客载，稍后重试或选择其他站点。</p>

        <p v-if="loadRows.length && !loading && !error" class="load-summary num">{{ loadSummary }}</p>
      </section>

      <p class="source">数据来源 LTA · 更新于 {{ updatedAt }}</p>
    </div>
  </article>
</template>

<script setup>
import { computed, getCurrentInstance, ref, toRef } from 'vue'
import { useLineFavorite } from '@/modules/home/composables/useLineFavorite'

const emit = defineEmits(['close', 'show-map', 'retry'])
const instance = getCurrentInstance()

const props = defineProps({
  line: { type: Object, required: true },
  stationId: { type: [Number, String], default: null },
  stationName: { type: String, default: '' },
  loads: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  // 放进右侧抽屉时由抽屉提供关闭按钮。
  embedded: { type: Boolean, default: false }
})

const { canFavorite, isFavorite, loading: favoriteLoading, message: favoriteMessage, toggleFavorite } = useLineFavorite(toRef(props, 'line'))
const favoriteProcessing = ref(false)

const lineNumber = computed(() => {
  const raw = String(
    props.line?.line_name
    || props.line?.service_no
    || props.line?.line_code
    || props.line?.id
    || ''
  ).trim()
  return raw.replace(/^line\s+/i, '') || '—'
})

const lineTitle = computed(() => {
  const raw = String(
    props.line?.line_name
    || props.line?.service_no
    || props.line?.line_code
    || props.line?.id
    || ''
  ).trim()
  if (!raw) return '公交线路'
  if (/^line\s+/i.test(raw)) return raw
  if (/^[0-9][0-9a-z]*$/i.test(raw)) return `Line ${raw}`
  return raw
})

const valueOrDash = (value) => (value === 0 || value ? value : '—')
const isEmpty = (value) => value === null || value === undefined || value === ''
const numberLabel = (value) => (isEmpty(value) ? '—' : Number.isFinite(Number(value)) ? String(Math.round(Number(value))) : '—')
const percentLabel = (value) => (isEmpty(value) ? '—' : Number.isFinite(Number(value)) ? `${Math.round(Number(value) * 100)}%` : '—')
const distanceLabel = (value) => (isEmpty(value) || !Number.isFinite(Number(value)) ? '—' : `${Number(value).toFixed(1)} km`)
const intervalLabel = (value) => (Number.isFinite(Number(value)) && Number(value) > 0 ? `${Number(value)} 分钟` : '—')
const directionLabel = (value) => {
  if (value === 1 || value === '1') return '正向'
  if (value === 2 || value === '2') return '反向'
  return value || '—'
}
const statusLabel = (value) => ({
  running: '正常运行',
  active: '正常运行',
  inactive: '暂停服务',
  offline: '暂停服务'
}[value] || value || '状态未知')
const loadLevelLabel = (value) => ({
  seats_available: '有座位',
  standing_available: '可站立',
  limited_standing: '较拥挤',
  overcrowded: '过度拥挤',
  SEA: '有座位',
  SDA: '可站立',
  LSD: '较拥挤'
}[value] || value || '未知客载')

const directionText = computed(() => {
  const direction = directionLabel(props.line?.direction)
  const end = props.line?.end_station
  if (direction === '—') return end ? `往 ${end}` : '方向待定'
  return end ? `${direction}往 ${end}` : direction
})

const subLine = computed(() => {
  const parts = [
    lineNumber.value,
    `服务号 ${valueOrDash(props.line?.service_no || props.line?.line_code || lineNumber.value)}`,
    directionText.value
  ]
  return parts.filter((part) => part && part !== '—').join(' · ')
})

const facts = computed(() => {
  const line = props.line || {}
  return [
    {
      label: '起点 / 终点',
      value: `${line.start_station || '—'} → ${line.end_station || '—'}`
    },
    {
      label: '运营商 / 方向',
      value: `${line.operator || '—'} · ${directionLabel(line.direction)}`
    },
    {
      label: '总站数 / 距离',
      value: `${numberLabel(line.total_stations)} 站 · ${distanceLabel(line.distance_km)}`
    },
    {
      label: '首班 / 末班',
      value: `${line.first_departure_time || '—'} / ${line.last_departure_time || '—'}`
    },
    {
      label: '发车间隔',
      value: intervalLabel(line.interval_minutes)
    },
    {
      label: '运行状态',
      value: statusLabel(line.status),
      warn: /暂停|停运|offline|inactive/i.test(String(line.status || ''))
    }
  ]
})

const loadRows = computed(() => (Array.isArray(props.loads) ? props.loads : []).map((item) => {
  const onboard = item.onboard_count ?? item.current_onboard_count ?? item.predicted_onboard_count
  const capacity = item.capacity
  const rate = item.load_rate ?? item.predicted_load_rate
  return {
    key: item.vehicle_id || item.vehicle_code || item.vehicle_plate,
    plate: item.vehicle_code || item.vehicle_plate || (item.vehicle_id ? `车辆 ${item.vehicle_id}` : '—'),
    level: loadLevelLabel(item.load_level || item.predicted_load_level),
    metric: `${numberLabel(onboard)} / ${numberLabel(capacity)} · ${percentLabel(rate)}`
  }
}))

const errorCodeText = computed(() => {
  const match = String(props.error || '').match(/HTTP\s*(\d{3})/i)
  return match ? `HTTP ${match[1]}` : 'REQUEST FAILED'
})

const loadSummary = computed(() => {  const rows = Array.isArray(props.loads) ? props.loads : []
  if (!rows.length) return ''
  const rates = rows
    .map((item) => Number(item.load_rate ?? item.predicted_load_rate))
    .filter((value) => Number.isFinite(value))
  const confidences = rows
    .map((item) => Number(item.confidence))
    .filter((value) => Number.isFinite(value))
  const average = (values) => (values.length
    ? values.reduce((sum, value) => sum + value, 0) / values.length
    : null)
  const rate = average(rates)
  const confidence = average(confidences)
  return `载客率 ${rate === null ? '—' : `${Math.round(rate * 100)}%`} · 置信度 ${confidence === null ? '—' : `${Math.round(confidence * 100)}%`}`
})

const updatedAt = computed(() => new Date().toLocaleTimeString('zh-CN', {
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
  timeZone: 'Asia/Singapore'
}))

const openMap = () => {
  const listeners = instance?.vnode?.props || {}
  if (listeners.onShowMap) emit('show-map')
  else emit('close')
}

const handleFavorite = async () => {
  if (favoriteProcessing.value) return
  favoriteProcessing.value = true
  try {
    await toggleFavorite()
  } finally {
    favoriteProcessing.value = false
  }
}
</script>

<style scoped>
.line-card {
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
  padding: 20px;
  border-bottom: 1px solid var(--line);
}

.card-head__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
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
  color: var(--muted);
  font-size: 10px;
  line-height: 1.5;
  overflow-wrap: anywhere;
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

.action-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 8px;
  margin-top: 14px;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid var(--line-strong);
  background: transparent;
  color: var(--ink);
  font-size: 10.5px;
  letter-spacing: 0.3px;
  line-height: 1.2;
}

.btn:hover:not(:disabled) {
  background: rgba(13, 13, 14, 0.05);
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn--primary {
  border-color: var(--ink);
  background: var(--ink);
  color: #f7f5ef;
  font-weight: 700;
}

.btn--primary:hover:not(:disabled) {
  background: #242428;
}

.favorite-message {
  margin-top: 7px;
  color: var(--muted);
  font-size: 10px;
  text-align: right;
}

.kv-list {
  display: grid;
  gap: 14px;
  margin: 0;
}

.kv-row {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.kv-value {
  margin: 0;
  color: var(--ink);
  font-size: 11.5px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.kv-value.is-warn {
  color: var(--error);
}

.load-block {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.section-head__main {
  min-width: 0;
}

.section-count {
  flex: 0 0 auto;
  padding-top: 1px;
  color: var(--muted-2);
  font-size: 9px;
  letter-spacing: 0.6px;
  text-transform: uppercase;
}

.load-station {
  margin-top: 4px;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.load-list {
  margin: 6px 0 0;
  padding: 0;
  list-style: none;
}

.load-list li {
  display: grid;
  grid-template-columns: minmax(64px, auto) minmax(48px, 1fr) auto;
  align-items: baseline;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px solid var(--line-soft);
}

.load-list li:last-child {
  border-bottom: 0;
}

.load-plate {
  font-family: var(--font-mono);
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.4px;
  color: var(--ink);
}

.load-level {
  min-width: 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 10.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.load-metric {
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 9.5px;
  letter-spacing: 0.2px;
  white-space: nowrap;
}

.load-summary {
  margin: 12px 0 0;
  color: var(--muted-2);
  font-size: 9px;
  letter-spacing: 0.3px;
}

.load-skeleton {
  display: grid;
  gap: 0;
  margin-top: 6px;
}

.load-skeleton__row {
  display: grid;
  grid-template-columns: 64px 48px auto;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  height: 34px;
  border-bottom: 1px solid var(--line-soft);
}

.skeleton__summary {
  display: block;
  width: 150px;
  height: 9px;
  margin-top: 13px;
}

.skeleton__plate {
  display: block;
  width: 64px;
  height: 10px;
}

.skeleton__status {
  display: block;
  width: 44px;
  height: 10px;
}

.skeleton__metric {
  display: block;
  width: 92px;
  height: 10px;
}

.empty-line {
  margin: 12px 0 0;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.6;
}

.error-box {
  margin-top: 13px;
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

.text-action {
  padding: 0 0 1px;
  color: var(--ink);
  font-size: 11px;
  line-height: 1.4;
  text-align: left;
  border-bottom: 1px solid transparent;
}

.error-box .text-action {
  justify-self: start;
}

.text-action:hover {
  border-bottom-color: var(--ink);
}

.source {
  margin-top: 18px;
  padding-top: 12px;
  border-top: 1px solid var(--line-soft);
  color: var(--muted-2);
  font-size: 9px;
  letter-spacing: 0.2px;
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
}
</style>
