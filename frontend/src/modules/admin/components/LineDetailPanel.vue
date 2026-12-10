<!--
  文件：src/modules/admin/components/LineDetailPanel.vue
  用途：线路列表右侧的当前线路详情面板。
  存放内容：线路键值信息、真实站点顺序、编辑/删除/新增入口与接口脚注。
  实现功能：按设计稿 07 的 424px 选中面板展示 getLineDetail / getLineStations 数据。
-->
<template>
  <aside class="line-detail" aria-label="当前线路详情">
    <header class="detail-head">
      <p class="label">当前线路 / SELECTED</p>
      <button class="detail-close" type="button" aria-label="关闭详情" @click="$emit('close')">×</button>
    </header>

    <div class="detail-body">
      <h2 class="detail-title">{{ lineTitle }}</h2>
      <p class="detail-meta">{{ lineMeta }}</p>

      <hr class="rule" />

      <dl class="kv-list detail-kv">
        <div><dt>运营商 / 方向</dt><dd>{{ operatorText }} · {{ directionText }}</dd></div>
        <div><dt>起点 / 终点</dt><dd>{{ line.start_station || '—' }} → {{ line.end_station || '—' }}</dd></div>
        <div><dt>总站数 / 距离</dt><dd>{{ totalStops }} / {{ distanceText }}</dd></div>
        <div><dt>首班 / 末班</dt><dd>{{ timeText(line.first_departure_time) }} / {{ timeText(line.last_departure_time) }}</dd></div>
        <div><dt>发车间隔 / 状态</dt><dd>{{ intervalText }} / {{ statusText }}</dd></div>
      </dl>

      <hr class="rule" />

      <div class="stops-head">
        <p class="label">真实站点顺序 / STOPS</p>
        <button class="btn-link" type="button" @click="$emit('manage-stations')">
          {{ totalStops }} STOPS · 编辑站点 →
        </button>
      </div>

      <div v-if="loading && !stations.length" class="stack stops-skeleton">
        <span v-for="index in 5" :key="index" class="skeleton skeleton-line"></span>
      </div>

      <div v-else-if="error && !stations.length" class="error-box stops-error">
        <span class="mono">STOPS ERROR</span>
        <span>{{ error }}</span>
        <button class="btn-link" type="button" @click="$emit('retry')">重试</button>
      </div>

      <ol v-else-if="stations.length" class="station-list">
        <li v-for="(station, index) in visibleStations" :key="station.line_station_id || station.id || index">
          <span class="mono station-index">{{ String(index + 1).padStart(2, '0') }}</span>
          <span class="station-name">{{ station.station_name || station.station_code || '未命名站点' }}</span>
          <span class="mono station-code">{{ stationCode(station) }}</span>
        </li>
      </ol>

      <p v-else class="tiny stops-empty">暂无站点数据</p>

      <div class="stops-more">
        <span class="tiny">{{ moreStopsText }}</span>
        <RouterLink class="btn-link" :to="{ path: '/home', query: { line: line.line_code || line.line_id } }">
          查看地图 →
        </RouterLink>
      </div>

      <p v-if="error && stations.length" class="tiny stops-warn">{{ error }}</p>

      <div class="detail-actions">
        <button class="btn btn--sm" type="button" :disabled="busy" @click="$emit('edit')">编辑</button>
        <button class="btn btn--sm" type="button" :disabled="busy" @click="$emit('delete')">删除</button>
        <button class="btn btn--sm btn--primary grow" type="button" :disabled="busy" @click="$emit('create')">
          新增线路 +
        </button>
      </div>

      <footer class="detail-foot">
        <hr class="rule" />
        <p class="mono">PATCH /lines/{{ line.line_id }} · POST /lines/{{ line.line_id }}/stations</p>
        <p class="mono">UPDATED {{ updatedLabel }} · LTA</p>
      </footer>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  line: { type: Object, required: true },
  stations: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  busy: { type: Boolean, default: false }
})

defineEmits(['close', 'edit', 'delete', 'create', 'manage-stations', 'retry'])

const visibleStations = computed(() => props.stations.slice(0, 5))
const totalStops = computed(() => {
  const count = Number(props.line.total_stations)
  if (Number.isFinite(count) && count > 0) return props.stations.length || count
  return props.stations.length
})
const lineTitle = computed(() => props.line.line_name || `Line ${props.line.line_code || props.line.line_id}`)
const lineMeta = computed(() => [
  props.line.line_code || props.line.line_id,
  `服务号 ${props.line.service_no || props.line.line_code || '—'}`,
  `方向 ${props.line.direction ?? '—'}`
].join(' · '))
const operatorText = computed(() => props.line.operator || '—')
const directionText = computed(() => {
  if (props.line.direction === 2) return '2'
  if (props.line.direction === 1) return '1'
  return props.line.direction ?? '—'
})
const distanceText = computed(() => {
  const distance = Number(props.line.distance_km)
  return Number.isFinite(distance) && distance > 0 ? `${distance} km` : '—'
})
const intervalText = computed(() => {
  const interval = Number(props.line.interval_minutes)
  return Number.isFinite(interval) && interval > 0 ? `${interval} min` : '—'
})
const statusText = computed(() => {
  const status = String(props.line.status || '').toLowerCase()
  return ['running', 'active'].includes(status) ? '运营中' : '已停运'
})
const moreStopsText = computed(() => {
  const remaining = totalStops.value - visibleStations.value.length
  return remaining > 0 ? `+ ${remaining} 个站点` : '站点已全部显示'
})
const updatedLabel = computed(() => {
  const raw = props.line.updated_at || props.line.created_at
  const date = raw ? new Date(raw) : new Date()
  if (Number.isNaN(date.getTime())) return '—'
  const clock = new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  }).format(date)
  return `${clock} SGT`
})

function timeText(value) {
  return value ? String(value).slice(0, 5) : '—'
}

function stationCode(station) {
  return station.station_code || station.bus_stop_code
    || (station.order_index != null ? `#${station.order_index}` : '—')
}
</script>

<style scoped>
.line-detail {
  display: flex;
  flex-direction: column;
  min-height: 640px;
  margin-top: -22px;
  background: var(--card);
  border: 1px solid var(--line);
}

.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 30px 24px 0;
}

.detail-close {
  width: 24px;
  height: 24px;
  color: var(--muted);
  font-size: 18px;
  line-height: 1;
}

.detail-close:hover {
  color: var(--ink);
}

.detail-body {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 0 24px 20px;
}

.detail-title {
  margin-top: 16px;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.8px;
  line-height: 1.1;
}

.detail-meta {
  margin: 4px 0 16px;
  font-size: 10px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.detail-kv {
  gap: 13px;
  padding: 18px 0;
  font-size: 10.5px;
}

.detail-kv dt {
  color: var(--muted);
}

.detail-kv dd {
  color: var(--ink);
  max-width: 250px;
  font-variant-numeric: tabular-nums;
}

.stops-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  padding: 16px 0 4px;
}

.stops-head .btn-link {
  font-size: 9px;
  white-space: nowrap;
}

.station-list {
  display: grid;
  margin: 8px 0 0;
}

.station-list li {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) auto;
  align-items: baseline;
  gap: 10px;
  padding: 7px 0;
}

.station-index {
  font-size: 8.5px;
  color: var(--muted-2);
}

.station-name {
  overflow: hidden;
  color: var(--ink);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.station-code {
  font-size: 9px;
  color: var(--muted);
}

.stops-more {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--line-soft);
}

.stops-empty {
  padding: 12px 0;
}

.stops-warn {
  margin-top: 6px;
  color: var(--error);
}

.stops-skeleton {
  gap: 12px;
  padding: 12px 0;
}

.skeleton-line {
  display: block;
  height: 12px;
}

.stops-error {
  margin: 10px 0;
}

.detail-actions {
  display: flex;
  gap: 8px;
  margin-top: auto;
  padding-top: 22px;
}

.detail-actions .btn {
  min-width: 72px;
}

.detail-actions .grow {
  flex: 1 1 auto;
}

.detail-foot {
  margin-top: 20px;
}

.detail-foot .rule {
  margin-bottom: 14px;
}

.detail-foot .mono {
  margin-top: 4px;
  font-size: 8.5px;
  letter-spacing: 0.6px;
  color: var(--muted-2);
}
</style>
