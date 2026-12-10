<!--
  文件：src/modules/admin/components/AdminPassengerFlowPage.vue
  用途：管理端「客流趋势」页面。
  存放内容：线路/粒度筛选、客流摘要、历史客流、客流预测、客载记录与预测记录表。
  实现功能：接入 getPassengerFlowTrend / getPassengerFlowPrediction /
           getPassengerLoadHistory / getPredictionHistory，并用纯 SVG 图表展示。
-->
<template>
  <section class="admin-page flow-page">
    <header class="page-head">
      <div>
        <h1 class="page-head__title">客流趋势</h1>
        <p class="page-head__sub">按线路查看历史客流、未来预测、客载记录与预测明细。</p>
      </div>
      <div class="page-head__actions">
        <span class="source-badge"><i class="source-dot"></i>真实接口数据</span>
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
        <label class="field">
          <span class="field__label">时间粒度</span>
          <select v-model="granularity" @change="loadData">
            <option value="hour">按小时</option>
            <option value="day">按天</option>
            <option value="week">按周</option>
          </select>
        </label>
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
          title="进站与出站趋势"
          :meta="`${trendItems.length} POINTS · ${granularityText}`"
          :points="trendItems"
          :series="trendSeries"
          time-key="record_time"
          :time-mode="granularity === 'hour' ? 'hour' : 'day'"
          type="line"
          empty-title="暂无历史客流"
          empty-description="该线路当前没有可用的进站/出站聚合数据。"
        />

        <PassengerFlowChart
          eyebrow="客流预测 / PREDICTION"
          title="未来客流预测"
          :meta="`${predictionItems.length} POINTS`"
          :points="predictionItems"
          :series="[{ key: 'predicted_flow', label: '预测客流' }]"
          time-key="predict_time"
          type="bar"
          compact
          unit=" 人次"
          empty-title="暂无客流预测"
          empty-description="预测接口已调用，但该线路暂无可展示的预测记录。"
        />

        <PassengerFlowChart
          eyebrow="客载记录 / LOAD HISTORY"
          title="客载评分记录"
          :meta="`${loadPoints.length} RECORDS`"
          :points="loadPoints"
          :series="[{ key: 'load_score', label: '客载评分' }]"
          time-key="prediction_time"
          type="bar"
          compact
          unit=" 分"
          empty-title="暂无客载记录"
          empty-description="该线路暂无人车客载预测记录，可通过车辆页写入模拟状态后再查看。"
        />

        <section class="card record-card span-2">
          <header class="card__head">
            <div>
              <p class="label">预测记录 / PREDICTIONS</p>
              <h3 class="record-title">最近客载预测明细</h3>
            </div>
            <span class="mono">{{ predictionRecords.length }} RECORDS</span>
          </header>
          <div class="card__body record-body">
            <div v-if="loading" class="stack skeleton-list">
              <span v-for="index in 5" :key="index" class="skeleton skeleton-row"></span>
            </div>
            <table v-else-if="predictionRecords.length" class="data-table record-table">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>类型</th>
                  <th>车辆</th>
                  <th>站点</th>
                  <th>等级</th>
                  <th class="ta-r">评分</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(record, index) in predictionRecords.slice(0, 10)" :key="record.load_prediction_id || record.eta_prediction_id || index">
                  <td class="mono">{{ recordTime(record) }}</td>
                  <td class="tiny">{{ record.prediction_type || 'passenger_load' }}</td>
                  <td class="mono">{{ record.vehicle_id ?? '—' }}</td>
                  <td class="mono">{{ record.station_id ?? record.target_station_id ?? '—' }}</td>
                  <td class="tiny">{{ levelText(record) }}</td>
                  <td class="ta-r num">{{ recordScore(record) }}</td>
                </tr>
              </tbody>
            </table>
            <div v-else class="state-block state-block--compact">
              <p class="state-block__title">暂无预测明细</p>
              <p class="state-block__text">该线路暂无客载预测记录。</p>
            </div>
          </div>
        </section>
      </div>
    </template>

    <AdminFeedback :feedback="feedback" />
  </section>
</template>

<script setup>
import { computed } from 'vue'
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
  predictionItems,
  loadPoints,
  predictionRecords,
  loadingLines,
  loading,
  error,
  loadLines,
  loadData,
  reload
} = useAdminPassengerFlow()

const { feedback, notify } = useAdminFeedback()

const granularityText = computed(() => ({ hour: '按小时', day: '按天', week: '按周' }[granularity.value] || granularity.value))
const peakText = computed(() => {
  const hour = Number(trendSummary.value?.peak_hour)
  if (!Number.isFinite(hour)) return '—'
  return `${String(hour).padStart(2, '0')}:00`
})

function numberText(value) {
  const number = Number(value)
  return Number.isFinite(number) ? new Intl.NumberFormat('en-US').format(number) : '—'
}

function recordTime(record) {
  const raw = record.prediction_time || record.predict_time || record.created_at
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
}
</style>
