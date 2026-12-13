<!--
  文件：src/modules/home/components/RouteResultsPopup.vue
  用途：首页地图工作台上的路线推荐结果卡（含加载 / 空结果 / 请求失败三态）。
  存放内容：推荐路线排名、时长/换乘/步行指标、舒适/拥挤/可靠评分、排序说明、体验评价与收藏入口。
  实现功能：向首页派发路线选择、关闭、重试、修改条件、评分与收藏事件，所有状态共用固定尺寸。
-->
<template>
  <aside class="route-results-popup" :class="{ 'is-inline': inline }" aria-live="polite">
    <header class="route-results-header">
      <p class="label">推荐路线 / ROUTES</p>
      <div class="route-results-head-right">
        <span v-if="state === 'success'" class="route-results-count">{{ routes.length }} 条</span>
        <span v-else-if="state === 'loading'" class="route-results-count">检索中</span>
        <span v-else-if="state === 'empty'" class="route-results-count">0 条</span>
        <span v-else class="route-results-count">请求失败</span>
        <button class="route-results-close" type="button" aria-label="关闭路线结果" @click="emit('close')">×</button>
      </div>
    </header>

    <div class="route-results-body">
      <div v-if="state === 'loading'" class="route-loading-state">
        <p class="route-state-intro">正在为你规划路线…</p>
        <div class="skeleton route-skeleton-title"></div>
        <div class="skeleton skeleton--soft route-skeleton-label"></div>
        <div class="skeleton skeleton--soft route-skeleton-line"></div>
        <div class="route-skeleton-rule"></div>
        <div class="skeleton skeleton--soft route-skeleton-label"></div>
        <div class="skeleton skeleton--soft route-skeleton-line"></div>
        <div class="route-skeleton-rule"></div>
        <div class="skeleton route-skeleton-button"></div>
        <div class="route-skeleton-row">
          <div class="skeleton skeleton--soft route-skeleton-rank"></div>
          <div class="route-skeleton-copy">
            <div class="skeleton route-skeleton-title-sm"></div>
            <div class="skeleton skeleton--soft route-skeleton-line-sm"></div>
          </div>
        </div>
        <div class="route-skeleton-rule"></div>
        <div class="route-skeleton-row">
          <div class="skeleton skeleton--soft route-skeleton-rank"></div>
          <div class="route-skeleton-copy">
            <div class="skeleton route-skeleton-title-sm"></div>
            <div class="skeleton skeleton--soft route-skeleton-line-sm"></div>
          </div>
        </div>
      </div>

      <div v-else-if="state === 'empty'" class="route-state">
        <h2 class="route-state-title">没有找到可用路线</h2>
        <p class="route-state-text">起点与终点之间暂无直达或一次换乘方案。</p>
        <hr class="rule" />
        <ul class="bullet-list">
          <li>换成附近的站点再试</li>
          <li>放宽偏好权重（例如少换乘 → 时间优先）</li>
          <li>数据每 60 秒刷新，稍后重试</li>
        </ul>
        <div class="route-state-actions">
          <button class="route-state-button" type="button" @click="emit('modify')">修改条件</button>
          <button class="route-state-button is-primary" type="button" @click="emit('retry')">重新查询</button>
        </div>
        <p class="route-state-note">示例：75009 → 62129 在末班后无可用方案</p>
      </div>

      <div v-else-if="state === 'error'" class="route-state">
        <h2 class="route-state-title">请求失败</h2>
        <p class="route-state-text">网络异常或服务暂时不可用。</p>
        <div class="error-box route-error-box">
          <span class="mono">{{ error?.code || 'ERROR NETWORK · NO RESPONSE' }}</span>
          <span class="route-error-detail">{{ error?.detail || '未获取到具体错误信息。' }}</span>
          <span class="mono">{{ error?.time || '' }}</span>
        </div>
        <p class="route-state-text">你可以：</p>
        <ul class="bullet-list">
          <li>检查网络后重试</li>
          <li>稍后再试（数据服务可能重启中）</li>
        </ul>
        <div class="route-state-actions">
          <button class="route-state-button is-primary" type="button" @click="emit('retry')">重试</button>
          <button class="route-state-button" type="button" @click="copyError">{{ copyLabel || '复制错误信息' }}</button>
        </div>
        <p class="route-state-note">失败不阻塞页面：地图与天气继续可用</p>
      </div>

      <template v-else>
        <ol class="route-results-list">
          <li v-for="(route, index) in routes" :key="route.routeId || route.id || index" class="route-result-item">
            <button class="route-result-button" type="button" @click="emit('select', route)">
              <span class="route-result-rank">{{ String(index + 1).padStart(2, '0') }}</span>
              <span class="route-result-content">
                <strong class="route-result-title">{{ routeTitle(route) }}</strong>
                <span class="route-result-meta">{{ routeMeta(route) }}</span>
                <span v-if="!compact" class="route-result-scores">{{ routeScores(route) }}</span>
              </span>
              <span class="route-result-view">查看 →</span>
            </button>
          </li>
        </ol>

        <footer v-if="!compact" class="route-results-footer">
          <p class="route-sort-note">排序：时间 40% · 舒适 30% · 换乘 20% · 步行 10%</p>
          <div class="route-feedback-row">
            <span class="route-feedback-label">本次出行体验</span>
            <div class="route-stars" role="group" aria-label="本次出行体验评分">
              <button
                v-for="star in 5"
                :key="star"
                class="route-star"
                :class="{ 'is-on': star <= (hoverRating || rating) }"
                type="button"
                :aria-label="`${star} 星`"
                @mouseenter="hoverRating = star"
                @mouseleave="hoverRating = 0"
                @click="emit('rate', star)"
              >{{ star <= (hoverRating || rating) ? '★' : '☆' }}</button>
            </div>
            <button class="route-favorite" type="button" :disabled="favoriteLoading" @click="emit('favorite')">
              {{ favoriteLoading ? '处理中…' : '收藏路线 ☆' }}
            </button>
          </div>
          <p v-if="ratingMessage || favoriteMessage" class="route-feedback-message" role="status">
            {{ ratingMessage || favoriteMessage }}
          </p>
        </footer>
      </template>
    </div>
  </aside>
</template>

<script setup>
import { onBeforeUnmount, ref } from 'vue'

const emit = defineEmits(['select', 'close', 'retry', 'modify', 'rate', 'favorite'])

const props = defineProps({
  routes: {
    type: Array,
    default: () => []
  },
  compact: {
    type: Boolean,
    default: false
  },
  // inline：嵌在左面板里，按文档流排版，不再绝对定位浮在地图上。
  inline: {
    type: Boolean,
    default: false
  },
  state: {
    type: String,
    default: 'success'
  },
  error: {
    type: Object,
    default: null
  },
  rating: {
    type: Number,
    default: 0
  },
  ratingMessage: {
    type: String,
    default: ''
  },
  favoriteMessage: {
    type: String,
    default: ''
  },
  favoriteLoading: {
    type: Boolean,
    default: false
  }
})

const hoverRating = ref(0)
const copyLabel = ref('')
let copyTimer = null

const stationCodeOf = (station) => (
  station?.station_code || station?.bus_stop_code || station?.station_name || ''
)

function routeTitle(route) {
  const segments = Array.isArray(route?.segments) ? route.segments : []
  const lineNames = segments.map((segment) => segment?.line_name).filter(Boolean)
  if (lineNames.length) return lineNames.join(' → ')
  const boarding = stationCodeOf(route?.boarding_station)
  const alighting = stationCodeOf(route?.alighting_station)
  if (boarding && alighting) return `${boarding} → ${alighting}`
  return route?.title || route?.routeId || `路线 ${route?.route_id || route?.id || ''}`.trim()
}

function routeMeta(route) {
  const minutes = Number(
    route?.total_time_minutes
    ?? route?.predicted_eta_minutes
    ?? route?.eta
  )
  const transfers = Number(route?.transfer_count)
  const rawWalkMinutes = route?.walk_time_minutes
  const walkMinutes = rawWalkMinutes === null || rawWalkMinutes === undefined || rawWalkMinutes === ''
    ? null
    : Number(rawWalkMinutes)
  const walkMetersRaw = route?.walking_distance_m ?? route?.walk_distance_m
  const walkMeters = walkMetersRaw === null || walkMetersRaw === undefined || walkMetersRaw === ''
    ? null
    : Number(walkMetersRaw)
  const durationText = Number.isFinite(minutes) ? `${Math.round(minutes)} 分钟` : '时长待定'
  const transferText = Number.isFinite(transfers) ? `换乘 ${transfers} 次` : '换乘待定'
  const walkText = Number.isFinite(walkMinutes)
    ? `步行 ${Math.round(walkMinutes)} 分钟`
    : (Number.isFinite(walkMeters) ? `步行 ${walkMeters} m` : '步行待定')
  return `${durationText} · ${transferText} · ${walkText}`
}

function routeScores(route) {
  const experience = Number(route?.experience_score)
  const loadScore = Number(route?.predicted_load?.load_score)
  const transfers = Number(route?.transfer_count)
  const comfort = Number.isFinite(experience) ? (experience / 20).toFixed(1) : '—'
  const crowded = Number.isFinite(loadScore) ? (loadScore / 20).toFixed(1) : '—'
  const reliability = Number.isFinite(Number(route?.reliability_score))
    ? (Number(route.reliability_score) / 20).toFixed(1)
    : (Number.isFinite(transfers) ? Math.max(0, 5 - transfers * 0.5).toFixed(1) : '—')
  return `舒适 ${comfort} / 拥挤 ${crowded} / 可靠 ${reliability}`
}

async function copyError() {
  const text = [
    props.error?.code,
    props.error?.detail,
    props.error?.time
  ].filter(Boolean).join(' · ')
  try {
    await navigator.clipboard.writeText(text || '路线检索请求失败')
    copyLabel.value = '已复制'
  } catch {
    copyLabel.value = '复制失败，请手动选择'
  }
  if (copyTimer) window.clearTimeout(copyTimer)
  copyTimer = window.setTimeout(() => {
    copyLabel.value = ''
  }, 2000)
}

onBeforeUnmount(() => {
  if (copyTimer) window.clearTimeout(copyTimer)
})
</script>

<style scoped>
.route-results-popup.is-inline {
  position: static;
  left: auto;
  top: auto;
  width: 100%;
  max-height: none;
  border: 0;
  border-top: 1px solid var(--line);
  background: transparent;
}

.route-results-popup.is-inline .route-results-header {
  padding: 14px 0 10px;
}

.route-results-popup.is-inline .route-results-body {
  flex: 0 0 auto;
  min-height: 0;
  overflow: visible;
}

.route-results-popup.is-inline {
  flex: 0 0 auto;
  height: auto;
  display: block;
}

.route-results-popup.is-inline .route-results-list {
  padding: 0;
  max-height: 336px;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  padding-right: 4px;
}

.route-results-popup.is-inline .route-state {
  padding: 16px 0 4px;
}

.route-results-popup {
  position: absolute;
  left: 400px;
  top: 24px;
  z-index: 22;
  display: flex;
  flex-direction: column;
  width: 384px;
  max-height: calc(100% - 48px);
  overflow: hidden;
  background: var(--card);
  border: 1px solid var(--line);
}

.route-results-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 15px 20px 12px;
  border-bottom: 1px solid var(--line);
}

.route-results-head-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.route-results-count {
  font-size: 9px;
  letter-spacing: 1.2px;
  color: var(--muted-2);
  white-space: nowrap;
}

.route-results-close {
  width: 18px;
  height: 18px;
  font-size: 15px;
  line-height: 1;
  color: var(--muted-2);
}

.route-results-close:hover {
  color: var(--ink);
}

.route-results-body {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  scrollbar-width: thin;
}

/* ------------------------- 成功：路线列表 ------------------------- */

.route-results-list {
  display: flex;
  flex-direction: column;
  padding: 0 20px;
}

.route-result-item {
  border-bottom: 1px solid var(--line-soft);
}

.route-result-button {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) auto;
  align-items: start;
  gap: 12px;
  width: 100%;
  padding: 15px 0 14px;
  text-align: left;
}

.route-result-button:hover .route-result-title {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.route-result-rank {
  padding-top: 2px;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted-2);
}

.route-result-content {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.route-result-title {
  overflow: hidden;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: -0.2px;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.route-result-meta {
  font-size: 10.5px;
  color: var(--muted);
}

.route-result-scores {
  font-size: 9.5px;
  letter-spacing: 0.6px;
  color: #5f5f63;
}

.route-result-view {
  padding-top: 1px;
  font-size: 11px;
  color: var(--ink);
  white-space: nowrap;
}

.route-results-footer {
  margin-top: auto;
  padding: 13px 20px 16px;
  border-top: 1px solid var(--line);
}

.route-sort-note {
  font-size: 9px;
  letter-spacing: 0.8px;
  color: var(--muted);
}

.route-feedback-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
}

.route-feedback-label {
  font-size: 9.5px;
  color: var(--muted);
  white-space: nowrap;
}

.route-stars {
  display: flex;
  align-items: center;
  gap: 1px;
}

.route-star {
  width: 18px;
  height: 18px;
  font-size: 14px;
  line-height: 1;
  color: var(--muted-2);
}

.route-star.is-on {
  color: var(--ink);
}

.route-favorite {
  margin-left: auto;
  font-size: 9.5px;
  color: var(--ink);
  border-bottom: 1px solid transparent;
  white-space: nowrap;
}

.route-favorite:hover:not(:disabled) {
  border-bottom-color: var(--ink);
}

.route-favorite:disabled {
  opacity: 0.5;
  cursor: wait;
}

.route-feedback-message {
  margin-top: 8px;
  font-size: 9.5px;
  line-height: 1.5;
  color: var(--muted);
}

/* ------------------------- 三态：空 / 失败 ------------------------- */

.route-state {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 24px 20px 20px;
}

.route-state-title {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.3px;
  color: var(--ink);
}

.route-state-text {
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--muted);
}

.route-state-actions {
  display: flex;
  gap: 10px;
  margin-top: 2px;
}

.route-state-button {
  flex: 1 1 0;
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: 0;
  background: transparent;
  color: var(--ink);
  font-size: 11px;
}

.route-state-button:hover {
  background: rgba(13, 13, 14, 0.05);
}

.route-state-button.is-primary {
  border-color: var(--ink);
  background: var(--ink);
  color: #f7f5ef;
}

.route-state-button.is-primary:hover {
  background: #242428;
}

.route-state-note {
  font-size: 9.5px;
  line-height: 1.5;
  color: var(--muted-2);
}

.route-error-box {
  gap: 5px;
}

.route-error-detail {
  font-size: 10px;
  line-height: 1.5;
  color: #3a3a3d;
  overflow-wrap: anywhere;
}

/* ------------------------- 三态：加载骨架 ------------------------- */

.route-loading-state {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 22px 20px 20px;
}

.route-state-intro {
  font-size: 11px;
  color: var(--muted);
  margin-bottom: 4px;
}

.route-skeleton-title {
  width: 140px;
  height: 16px;
}

.route-skeleton-label {
  width: 70px;
  height: 7px;
}

.route-skeleton-line {
  width: 100%;
  height: 10px;
}

.route-skeleton-rule {
  height: 1px;
  background: var(--line);
}

.route-skeleton-button {
  width: 100%;
  height: 38px;
  opacity: 0.18;
}

.route-skeleton-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 8px 0;
}

.route-skeleton-rank {
  flex: 0 0 22px;
  height: 8px;
}

.route-skeleton-copy {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.route-skeleton-title-sm {
  width: 150px;
  height: 10px;
}

.route-skeleton-line-sm {
  width: 210px;
  height: 8px;
}

@media (max-width: 1180px) {
  .route-results-popup {
    left: 400px;
    width: 360px;
  }
}
</style>
