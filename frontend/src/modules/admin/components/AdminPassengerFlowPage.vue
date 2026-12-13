<!--
  文件：src/modules/admin/components/AdminPassengerFlowPage.vue
  用途：管理端「客流趋势」页面。
  存放内容：线路/粒度筛选、客流摘要、历史客流、客流预测、到站预测、
           满载预测、客载记录、预测记录表与仿真写入。
  实现功能：接入 getPassengerFlowTrend / getPassengerFlowPrediction /
            getPassengerLoadHistory / getPredictionHistory /
            getEtaPredictionsByLine / getEtaPredictionForVehicle /
            getLoadPredictionsByLine / getLoadPrediction / updatePredictionResult，
           并用纯 SVG 图表与纸面表格展示，各区块独立呈现加载/空/失败态。
-->
<template>
  <section class="admin-page flow-page">
    <header class="page-head">
      <div>
        <h1 class="page-head__title">客流趋势</h1>
        <p class="page-head__sub">按线路查看历史客流与进出站趋势，数据来自月度客流聚合。</p>
      </div>
      <div class="page-head__actions">
        
        <button class="btn btn--sm" type="button" :disabled="loading" @click="reload">
          {{ loading ? '刷新中…' : '刷新' }}
        </button>
      </div>
    </header>

    <section class="filter-block">
      <div class="filter-head">
        <p class="label">客流筛选 / FILTER</p>
        <span v-if="lineLabel !== '—'" class="tiny num">{{ lineLabel }}</span>
      </div>
      <div class="filter-grid">
        <label class="field">
          <span class="field__label">线路</span>
          <select v-model="selectedLineId" :disabled="loadingLines" @change="loadData">
            <option v-if="!lines.length" value="">暂无线路</option>
            <option v-for="line in lines" :key="line.line_id" :value="String(line.line_id)">
              {{ line.line_name || line.line_code }} · {{ line.line_code || line.line_id }}
            </option>
          </select>
        </label>
        <div class="field">
          <span class="field__label">统计口径</span>
          <p class="field-readonly">{{ periodText }}</p>
        </div>
        <button class="btn filter-reset" type="button" @click="resetFilters">重置</button>
      </div>
    </section>

    <div v-if="error" class="error-box flow-error">
      <span class="mono">FLOW PARTIAL ERROR</span>
      <span>{{ error }}</span>
      <button class="btn-link" type="button" @click="reload">重试</button>
    </div>

    <div v-if="!lines.length && !loadingLines" class="table-fallback flow-empty">
      <div class="state-block">
        <p class="state-block__title">暂无线路数据</p>
        <p class="state-block__text">客流趋势依赖线路选项；请确认线路接口可用后重试。</p>
        <div class="state-block__actions">
          <button class="btn btn--sm btn--primary" type="button" @click="reloadLines">重新加载线路</button>
        </div>
      </div>
    </div>

    <template v-else>
      <div class="flow-metrics">
        <article class="flow-metric">
          <p class="label">进站总量 <span class="mono">TAP IN</span></p>
          <p class="flow-metric__value num">{{ numberText(trendSummary.total_tap_in) }}</p>
        </article>
        <article class="flow-metric">
          <p class="label">出站总量 <span class="mono">TAP OUT</span></p>
          <p class="flow-metric__value num">{{ numberText(trendSummary.total_tap_out) }}</p>
        </article>
        <article class="flow-metric">
          <p class="label">客流总量 <span class="mono">TOTAL</span></p>
          <p class="flow-metric__value num">{{ numberText(trendSummary.total_flow) }}</p>
        </article>
        <article class="flow-metric">
          <p class="label">峰值时段 <span class="mono">PEAK</span></p>
          <p class="flow-metric__value num">{{ peakText }}</p>
        </article>
      </div>

      <div class="flow-grid">
        <PassengerFlowChart
          class="span-2"
          eyebrow="历史客流 / PASSENGER FLOW"
          title="进站与出站小时分布"
          :meta="`${trendItems.length} POINTS · ${granularityText}`"
          :points="trendItems"
          :series="trendSeries"
          time-key="record_time"
          :time-mode="granularity === 'hour' ? 'hour' : 'day'"
          type="line"
          empty-title="暂无历史客流"
          empty-description="该线路当前没有可用的进站/出站聚合数据。"
        />

      </div>

    </template>

    <AdminFeedback :feedback="feedback" />
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useAdminFeedback } from '@/modules/admin/composables/useAdminFeedback'
import { useAdminPassengerFlow } from '@/modules/admin/composables/useAdminPassengerFlow'
import AdminFeedback from './AdminFeedback.vue'
import PassengerFlowChart from './PassengerFlowChart.vue'

const {
  lines,
  selectedLineId,
  lineLabel,
  granularity,
  trendItems,
  trendSummary,
  trendSeries,
  loadPoints,
  lineStations,
  etaRows,
  etaSingle,
  etaTargetStationId,
  etaQuerying,
  etaQueryingVehicleId,
  etaLoading,
  etaError,
  loadPredictionPoints,
  loadSingle,
  loadLoading,
  loadQuerying,
  loadError,
  loadingLines,
  loading,
  error,
  loadLines,
  loadData,
  queryEtaForVehicle,
  queryLoadSingle,
  clearEtaSingle,
  reload
} = useAdminPassengerFlow()

const { feedback } = useAdminFeedback()

const granularityText = computed(() => ({ hour: '按小时', day: '按天', week: '按周' }[granularity.value] || granularity.value))

// 后端客流是「月份 × 小时」的聚合快照，按天/按周只会折叠成一个点，
// 因此固定展示最新月份的按小时分布，并把月份标出来。
const periodText = computed(() => {
  const first = trendItems.value[0]
  const raw = first?.record_time || first?.predict_time
  const date = raw ? new Date(raw) : null
  if (!date || Number.isNaN(date.getTime())) return '按小时'
  const month = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`
  return `按小时 · ${month} 月度快照`
})
const peakText = computed(() => {
  const hour = Number(trendSummary.value?.peak_hour)
  if (!Number.isFinite(hour)) return '—'
  return `${String(hour).padStart(2, '0')}:00`
})

function numberText(value) {
  const number = Number(value)
  return Number.isFinite(number) ? new Intl.NumberFormat('en-US').format(number) : '—'
}

function formatDateTime(raw) {
  const date = raw ? new Date(raw) : null
  if (!date || Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-GB', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  }).format(date).replace(',', '')
}

function recordTime(record) {
  return formatDateTime(record.prediction_time || record.predict_time || record.created_at)
}

function etaTime(record) {
  if (record.arrival_time) return formatDateTime(record.arrival_time)
  const prediction = record.prediction_time
  const eta = Number(record.predicted_eta_minutes)
  if (prediction && Number.isFinite(eta)) {
    const base = new Date(prediction)
    if (!Number.isNaN(base.getTime())) return formatDateTime(new Date(base.getTime() + eta * 60000))
  }
  if (prediction) return formatDateTime(prediction)
  return '—'
}

function etaMinutesText(record) {
  const eta = Number(record.predicted_eta_minutes)
  return Number.isFinite(eta) ? `${eta.toFixed(1)} 分钟` : '—'
}

function confidenceText(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '—'
  return `${Math.round(number * 100)}%`
}

function vehicleText(record) {
  const id = Number(record?.vehicle_id)
  return Number.isFinite(id) && id > 0 ? `#${id}` : '—'
}

function findStation(stationId) {
  return lineStations.value.find((station) => String(station.station_id) === String(stationId)) || null
}

function stationLabel(stationId) {
  const station = findStation(stationId)
  if (station) return station.station_name || station.station_code || `站点 ${station.station_id}`
  return stationId ? `站点 ${stationId}` : '—'
}

function stationOrderText(stationId) {
  const station = findStation(stationId)
  return station && station.order_index ? String(station.order_index).padStart(2, '0') : '—'
}

function stationOptionLabel(station) {
  const order = station.order_index ? String(station.order_index).padStart(2, '0') : '—'
  const code = station.station_code ? ` · ${station.station_code}` : ''
  return `${order} · ${station.station_name}${code}`
}

function levelText(record) {
  const level = record.predicted_load_level || record.load_level || record.crowd_level || ''
  const labels = {
    seats_available: '有座',
    standing_available: '可站立',
    limited_standing: '站立有限',
    overcrowded: '拥挤',
    low: '低',
    medium: '中',
    high: '高'
  }
  return labels[level] || level || '—'
}

function recordScore(record) {
  const score = Number(record.load_score ?? record.predicted_load_rate)
  if (!Number.isFinite(score)) return '—'
  return Number(record.load_score) === score ? String(Math.round(score)) : `${Math.round(score * 100)}%`
}

function formatScore(value) {
  const score = Number(value)
  return Number.isFinite(score) ? String(Math.round(score)) : '—'
}

function loadScoreText(record) {
  const score = Number(record?.load_score)
  if (Number.isFinite(score)) return Math.round(score)
  const rate = Number(record?.predicted_load_rate)
  return Number.isFinite(rate) ? Math.round(rate * 100) : '—'
}

function loadRateText(record) {
  const rate = Number(record?.predicted_load_rate)
  return Number.isFinite(rate) ? `${Math.round(rate * 100)}%` : '—'
}

async function reloadLines() {
  await loadLines()
  await loadData()
}

function resetFilters() {
  granularity.value = 'hour'
  selectedLineId.value = lines.value.length ? String(lines.value[0].line_id) : ''
  loadData()
}
</script>

<style scoped>
.flow-page {
  min-width: 0;
}

.filter-block {
  margin-top: 22px;
  padding-bottom: 20px;
  border-bottom: 1px solid var(--line);
}

.filter-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.filter-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.7fr) auto;
  gap: 24px;
  align-items: end;
  margin-top: 20px;
}

.filter-reset {
  height: 36px;
  padding: 0 16px;
  margin-bottom: 1px;
}

/* 统计口径是只读说明，样式与同排下拉框对齐 */
.field-readonly {
  padding: 0 0 10px;
  font-size: 14px;
  line-height: 1.4;
  color: var(--ink);
  border-bottom: 1px solid var(--line-strong);
}

.flow-error {
  margin-top: 18px;
}

.flow-empty {
  margin-top: 22px;
  border-bottom: 1px solid var(--line);
}

.flow-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin-top: 24px;
  border-bottom: 1px solid var(--line);
}

.flow-metric {
  min-width: 0;
  padding: 18px 18px 16px 0;
  border-right: 1px solid var(--line);
}

.flow-metric:last-child {
  border-right: 0;
}

.flow-metric:not(:first-child) {
  padding-left: 22px;
}

.flow-metric .label {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.flow-metric .mono {
  font-size: 7.5px;
}

.flow-metric__value {
  margin-top: 10px;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -1.2px;
  line-height: 1;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.flow-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-top: 22px;
}

.span-2 {
  grid-column: 1 / -1;
}

.flow-section {
  margin-top: 30px;
}

.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
}

.section-title {
  margin-top: 5px;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.4px;
}

.block-error {
  display: grid;
  gap: 4px;
  margin-top: 14px;
  padding: 10px 12px;
  background: var(--paper-deep);
  border: 1px solid var(--line);
}

.block-error .mono {
  color: var(--ink);
  letter-spacing: 1.2px;
}

.block-error__text {
  font-size: 11.5px;
  color: var(--ink);
}

.record-title {
  margin-top: 5px;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: -0.3px;
}

.record-body {
  padding: 8px 20px 18px;
}

.record-table th {
  padding-top: 8px;
}

.record-table td {
  padding-top: 9px;
  padding-bottom: 9px;
}

.record-table .mono {
  font-size: 9px;
  color: var(--muted);
}

.ta-r {
  text-align: right;
}

.skeleton-list {
  gap: 8px;
  padding: 10px 0;
}

.skeleton-row {
  display: block;
  height: 14px;
}

.state-block--compact {
  padding: 20px 0;
}

.state-block--compact .state-block__title {
  font-size: 16px;
}

/* 到站预测 */
.eta-card {
  margin-top: 14px;
}

.eta-body {
  display: grid;
  gap: 14px;
  padding-top: 14px;
}

.eta-toolbar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px;
}

.eta-field {
  width: min(340px, 100%);
}

.eta-hint {
  padding-bottom: 8px;
  text-align: right;
}

.eta-single {
  border: 1px solid var(--line-strong);
  padding: 12px 14px 10px;
  background: var(--card-plain);
}

.eta-single__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 9px;
  border-bottom: 1px solid var(--line-soft);
}

.eta-single__grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  padding-top: 10px;
}

.eta-single__cell {
  min-width: 0;
}

.eta-single__cell .label {
  display: flex;
  justify-content: space-between;
  gap: 6px;
}

.eta-single__cell .mono {
  font-size: 7.5px;
}

.eta-single__value {
  margin-top: 6px;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: -0.2px;
  color: var(--ink);
}

.eta-table {
  margin-top: 2px;
}

.eta-table th:first-child,
.eta-table td:first-child {
  padding-left: 0;
}

.eta-table td {
  padding-top: 9px;
  padding-bottom: 9px;
}

.eta-table .mono {
  font-size: 9.5px;
}

/* 满载预测 */
.load-skeleton {
  margin-top: 14px;
}

.load-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(260px, 0.42fr);
  gap: 18px;
  margin-top: 14px;
}

.load-single {
  display: flex;
  flex-direction: column;
}

.load-single__body {
  padding-top: 14px;
}

.load-single__value {
  margin-top: 8px;
  font-size: 46px;
  font-weight: 700;
  letter-spacing: -2px;
  line-height: 1;
}

.load-single__level {
  margin-top: 6px;
}

.load-single__kv {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--line-soft);
}

/* 仿真运维 */
.ops-card {
  margin-top: 14px;
}

.ops-body {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding-top: 16px;
}

.ops-copy {
  display: grid;
  gap: 6px;
}

.ops-target {
  font-size: 12px;
  color: var(--ink);
}

.ops-actions {
  flex: 0 0 auto;
}

.ops-notice {
  padding: 0 20px 16px;
  font-size: 11px;
  color: var(--ink);
}

.ops-error {
  padding: 0 20px 16px;
  font-size: 11px;
  color: var(--error);
}

@media (max-width: 1024px) {
  .flow-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .span-2 {
    grid-column: auto;
  }

  .flow-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .flow-metric:nth-child(2) {
    border-right: 0;
  }

  .flow-metric:nth-child(3),
  .flow-metric:nth-child(4) {
    border-top: 1px solid var(--line);
  }

  .load-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .eta-single__grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 680px) {
  .page-head__actions {
    flex-wrap: wrap;
  }

  .filter-grid {
    grid-template-columns: 1fr;
  }

  .flow-metrics {
    grid-template-columns: 1fr;
  }

  .flow-metric {
    border-right: 0;
    border-bottom: 1px solid var(--line);
    padding-left: 0 !important;
  }

  .eta-toolbar,
  .ops-body {
    grid-template-columns: 1fr;
    flex-direction: column;
    align-items: flex-start;
  }

  .eta-hint {
    text-align: left;
  }

  .eta-single__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .ops-actions {
    width: 100%;
  }

  .ops-actions .btn {
    width: 100%;
  }
}
</style>
