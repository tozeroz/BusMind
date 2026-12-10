<!--
  文件：src/modules/admin/components/PassengerFlowChart.vue
  用途：管理端客流趋势的轻量 SVG 图表。
  存放内容：折线 / 柱状两种纸面图表、坐标标签、图例与空态。
  实现功能：不引入新依赖，用纯 SVG 展示历史客流、客流预测与客载记录。
-->
<template>
  <section class="card flow-chart">
    <header class="card__head">
      <div>
        <p class="label">{{ eyebrow }}</p>
        <h3 class="chart-title">{{ title }}</h3>
      </div>
      <span class="mono chart-meta">{{ meta }}</span>
    </header>

    <div class="card__body chart-body">
      <div v-if="!hasData" class="state-block chart-empty">
        <p class="state-block__title">{{ emptyTitle }}</p>
        <p class="state-block__text">{{ emptyDescription }}</p>
      </div>

      <template v-else>
        <svg class="chart-svg" :viewBox="`0 0 ${viewWidth} ${HEIGHT}`" role="img" :aria-label="title">
          <g class="grid">
            <line
              v-for="(tick, index) in yTicks"
              :key="`grid-${index}`"
              :x1="PAD.left"
              :x2="viewWidth - PAD.right"
              :y1="tick.y"
              :y2="tick.y"
            />
          </g>

          <g class="axis-label">
            <text
              v-for="(tick, index) in yTicks"
              :key="`label-${index}`"
              :x="PAD.left - 8"
              :y="tick.y + 3"
              text-anchor="end"
            >
              {{ tick.label }}
            </text>
          </g>

          <g v-if="type === 'bar'" class="bars">
            <rect
              v-for="(bar, index) in bars"
              :key="`bar-${index}`"
              class="bar"
              :x="bar.x"
              :y="bar.y"
              :width="bar.width"
              :height="bar.height"
            >
              <title>{{ bar.title }}</title>
            </rect>
          </g>

          <g v-else class="lines">
            <polyline
              v-for="line in lines"
              :key="line.key"
              class="line-path"
              :class="line.shape"
              :points="line.points"
            />
            <template v-if="points.length <= 24">
              <circle
                v-for="dot in dots"
                :key="dot.key"
                class="line-dot"
                :class="dot.shape"
                :cx="dot.x"
                :cy="dot.y"
                r="2.4"
              >
                <title>{{ dot.title }}</title>
              </circle>
            </template>
          </g>

          <g class="x-label">
            <text
              v-for="label in xLabels"
              :key="label.key"
              :x="label.x"
              :y="HEIGHT - 12"
              :text-anchor="label.anchor"
            >
              {{ label.text }}
            </text>
          </g>
        </svg>

        <footer class="chart-legend">
          <span v-for="(item, index) in normalizedSeries" :key="item.key || index" class="legend-item">
            <i :class="type === 'bar' ? 'legend-bar' : `legend-line ${item.shape || 'solid'}`"></i>
            {{ item.label }}
          </span>
          <span class="legend-count">{{ points.length }} 个数据点</span>
        </footer>
      </template>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  eyebrow: { type: String, default: '图表 / CHART' },
  title: { type: String, required: true },
  meta: { type: String, default: '' },
  points: { type: Array, default: () => [] },
  series: { type: Array, default: () => [] },
  timeKey: { type: String, default: 'record_time' },
  type: { type: String, default: 'line' },
  timeMode: { type: String, default: 'hour' },
  compact: { type: Boolean, default: false },
  unit: { type: String, default: '' },
  emptyTitle: { type: String, default: '暂无数据' },
  emptyDescription: { type: String, default: '接口没有返回可绘制的数据点。' }
})

const HEIGHT = 220
const PAD = { top: 16, right: 18, bottom: 34, left: 46 }
const viewWidth = computed(() => (props.compact ? 480 : 900))
const plotWidth = computed(() => viewWidth.value - PAD.left - PAD.right)
const plotHeight = HEIGHT - PAD.top - PAD.bottom

const normalizedSeries = computed(() => props.series.map((item, index) => ({
  key: item.key || `series-${index}`,
  label: item.label || item.key || `系列 ${index + 1}`,
  shape: item.shape || (index === 0 ? 'solid' : 'dash')
})))

const hasData = computed(() => props.points.length > 0 && normalizedSeries.value.length > 0)
const maxValue = computed(() => {
  const values = normalizedSeries.value.flatMap((series) =>
    props.points.map((point) => Number(point?.[series.key]) || 0)
  )
  return Math.max(1, ...values) * 1.12
})

const yTicks = computed(() => Array.from({ length: 5 }, (_, index) => {
  const ratio = index / 4
  return {
    y: PAD.top + plotHeight * ratio,
    label: formatNumber(maxValue.value * (1 - ratio))
  }
}))

const xPositions = computed(() => {
  const count = props.points.length
  if (count <= 1) return [PAD.left + plotWidth.value / 2]
  return props.points.map((_, index) => PAD.left + (plotWidth.value / (count - 1)) * index)
})

const dots = computed(() => normalizedSeries.value.flatMap((series) => props.points.map((point, index) => {
  const value = Number(point?.[series.key]) || 0
  return {
    key: `${series.key}-${index}`,
    shape: series.shape,
    x: xPositions.value[index],
    y: PAD.top + plotHeight - (value / maxValue.value) * plotHeight,
    title: `${formatTime(point?.[props.timeKey])} · ${series.label} ${formatNumber(value)}`
  }
})))

const lines = computed(() => normalizedSeries.value.map((series) => ({
  key: series.key,
  shape: series.shape,
  points: props.points.map((point, index) => {
    const value = Number(point?.[series.key]) || 0
    const y = PAD.top + plotHeight - (value / maxValue.value) * plotHeight
    return `${xPositions.value[index]},${y}`
  }).join(' ')
})))

const bars = computed(() => {
  const series = normalizedSeries.value[0]
  if (!series) return []
  const count = props.points.length
  const slot = plotWidth.value / Math.max(1, count)
  const width = Math.max(2, Math.min(30, slot * 0.55))
  return props.points.map((point, index) => {
    const value = Number(point?.[series.key]) || 0
    const height = Math.max(1, (value / maxValue.value) * plotHeight)
    return {
      x: PAD.left + slot * index + (slot - width) / 2,
      y: PAD.top + plotHeight - height,
      width,
      height,
      title: `${formatTime(point?.[props.timeKey])} · ${series.label} ${formatNumber(value)}${props.unit}`
    }
  })
})

const xLabels = computed(() => {
  const count = props.points.length
  if (!count) return []
  const indexes = [...new Set([0, Math.floor((count - 1) / 2), count - 1])]
  return indexes.map((index) => {
    const anchor = index === 0 ? 'start' : (index === count - 1 ? 'end' : 'middle')
    const x = index === 0
      ? PAD.left
      : (index === count - 1 ? viewWidth.value - PAD.right : xPositions.value[index])
    return {
      key: `x-${index}`,
      x,
      anchor,
      text: formatTime(props.points[index]?.[props.timeKey])
    }
  })
})

function formatNumber(value) {
  const number = Math.round(Number(value) || 0)
  if (number >= 10000) return `${Math.round(number / 1000)}k`
  return String(number)
}

function formatTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value).slice(0, 10)
  if (props.timeMode === 'day') {
    return new Intl.DateTimeFormat('en-GB', {
      month: '2-digit',
      day: '2-digit',
      timeZone: 'Asia/Singapore'
    }).format(date)
  }
  return new Intl.DateTimeFormat('en-GB', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  }).format(date).replace(',', '')
}
</script>

<style scoped>
.flow-chart {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.chart-title {
  margin-top: 5px;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: -0.3px;
}

.chart-meta {
  font-size: 8.5px;
  letter-spacing: 0.6px;
  color: var(--muted);
}

.chart-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px 20px 14px;
}

.chart-svg {
  display: block;
  width: 100%;
  height: auto;
}

.grid line {
  stroke: rgba(13, 13, 14, 0.08);
  stroke-width: 1;
}

.axis-label text,
.x-label text {
  font-family: var(--font-mono);
  font-size: 8px;
  fill: var(--muted-2);
  letter-spacing: 0.2px;
}

.line-path {
  fill: none;
  stroke-linejoin: round;
  stroke-linecap: round;
}

.line-path.solid {
  stroke: var(--ink);
  stroke-width: 1.8;
}

.line-path.dash {
  stroke: var(--muted);
  stroke-width: 1.2;
  stroke-dasharray: 4 4;
}

.line-dot {
  fill: var(--card);
  stroke-width: 1.2;
}

.line-dot.solid {
  stroke: var(--ink);
}

.line-dot.dash {
  stroke: var(--muted);
}

.bar {
  fill: var(--ink);
  opacity: 0.82;
}

.bar:hover {
  opacity: 1;
}

.chart-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px 18px;
  padding-top: 8px;
  border-top: 1px solid var(--line-soft);
  font-size: 10px;
  color: var(--muted);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.legend-line {
  display: inline-block;
  width: 16px;
  height: 0;
  border-top: 2px solid var(--ink);
}

.legend-line.dash {
  border-top: 1px dashed var(--muted);
}

.legend-bar {
  display: inline-block;
  width: 8px;
  height: 9px;
  background: var(--ink);
  opacity: 0.82;
}

.legend-count {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 8.5px;
  color: var(--muted-2);
}

.chart-empty {
  min-height: 200px;
  align-content: center;
  padding: 18px 0;
}

.chart-empty .state-block__title {
  font-size: 16px;
}
</style>
