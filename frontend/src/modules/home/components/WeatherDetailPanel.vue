<!--
  文件：src/modules/home/components/WeatherDetailPanel.vue
  用途：展示新加坡 NEA 实时天气、体感与 24 小时预报。
  存放内容：天气概况、体感/湿度/风/观测时间、24 小时预报、空气质量与数据来源。
  实现功能：以纸面／墨色弹出面板呈现天气详情，保留打开、关闭与刷新事件。
-->
<template>
  <Teleport to="body">
    <Transition name="weather-fade">
      <div v-if="open" class="weather-backdrop" @click.self="emit('close')">
        <section
          class="weather-panel"
          role="dialog"
          aria-modal="true"
          aria-label="实时天气详情"
        >
          <header class="weather-head">
            <div class="weather-head__main">
              <p class="label">实时天气 / WEATHER</p>
              <h2 class="weather-area">{{ area }}</h2>
            </div>
            <div class="weather-head__actions">
              <button
                class="text-action"
                type="button"
                :disabled="loading"
                @click="emit('refresh')"
              >{{ loading ? '刷新中…' : '刷新 →' }}</button>
              <button class="text-action" type="button" @click="emit('close')">关闭</button>
            </div>
          </header>

          <div class="weather-body">
            <div v-if="loading && !overview" class="weather-skeleton" aria-hidden="true">
              <div class="weather-skeleton__hero">
                <span class="skeleton skeleton--temp"></span>
                <div class="weather-skeleton__copy">
                  <span class="skeleton skeleton--line is-1"></span>
                  <span class="skeleton skeleton--line is-2"></span>
                  <span class="skeleton skeleton--line is-3"></span>
                </div>
              </div>
              <div class="weather-skeleton__metrics">
                <span v-for="n in 4" :key="n" class="skeleton skeleton--metric"></span>
              </div>
              <div class="weather-skeleton__periods">
                <span v-for="n in 3" :key="n" class="skeleton skeleton--period"></span>
              </div>
              <div class="weather-skeleton__footer">
                <span class="skeleton skeleton--line is-2"></span>
                <span class="skeleton skeleton--line is-3"></span>
              </div>
            </div>

              <div v-else-if="error && !overview" class="error-box">
                <span class="mono">WEATHER / {{ errorCodeText }}</span>
                <p>{{ error }}</p>
                <button class="text-action" type="button" @click="emit('refresh')">重试</button>
              </div>

            <template v-else-if="overview">
              <div v-if="overview.available === false" class="error-box">
                <span class="mono">WEATHER / NO DATA</span>
                <p>{{ overview.message || '天气数据暂不可用 · 稍后重试。' }}</p>
                <button class="text-action" type="button" @click="emit('refresh')">重试</button>
              </div>

              <template v-else>
                <p v-if="overview.stale" class="stale-note">
                  {{ overview.message || '天气服务暂不可用，显示上次数据' }}
                </p>

                <div class="weather-hero">
                  <strong class="weather-temp num">{{ temperatureText }}</strong>
                  <div class="weather-hero__copy">
                    <b>{{ current.forecast_zh || translateForecast(current.forecast) }}</b>
                    <span>{{ current.forecast || 'Unknown' }}</span>
                    <small v-if="validText">未来 2 小时 · 有效至 {{ validText }}</small>
                  </div>
                </div>

                <dl class="weather-metrics">
                  <div class="weather-metric">
                    <dt class="label">体感</dt>
                    <dd class="num">{{ feelsLikeText }}</dd>
                    <small>按气温 / 湿度 / 风速计算</small>
                  </div>
                  <div class="weather-metric">
                    <dt class="label">湿度</dt>
                    <dd class="num">{{ humidityText }}</dd>
                    <small>今日相对湿度</small>
                  </div>
                  <div class="weather-metric">
                    <dt class="label">风</dt>
                    <dd>{{ windText }}</dd>
                    <small>今日风力</small>
                  </div>
                  <div class="weather-metric">
                    <dt class="label">观测时间</dt>
                    <dd class="num">{{ observedText || '—' }}</dd>
                    <small>SGT</small>
                  </div>
                </dl>

                <section class="weather-forecast" aria-labelledby="weather-forecast-title">
                  <header class="weather-section-head">
                    <span id="weather-forecast-title" class="label">24 小时预报 / 24H</span>
                    <span class="mono">{{ regionLabel }}区域</span>
                  </header>
                  <div v-if="forecastPeriods.length" class="weather-periods">
                    <article
                      v-for="period in forecastPeriods"
                      :key="`${period.label}-${period.start}`"
                      class="weather-period"
                    >
                      <span class="mono">{{ period.label }}</span>
                      <strong>{{ period.forecast_zh || translateForecast(period.forecast) }}</strong>
                      <small class="num">{{ periodTimeText(period) }}</small>
                    </article>
                  </div>
                  <p v-else class="empty-line">暂无 24 小时预报 · 可稍后刷新。</p>
                </section>

                <dl v-if="airMetrics.length" class="weather-air">
                  <div v-for="metric in airMetrics" :key="metric.label" class="weather-air__cell">
                    <dt class="label">{{ metric.label }}</dt>
                    <dd class="num">{{ metric.value }}</dd>
                  </div>
                </dl>

                <footer class="weather-source">
                  <p>数据来源 NEA / data.gov.sg<template v-if="observedText"> · 观测 {{ observedText }} SGT</template></p>
                  <p class="mono">{{ overview.stale ? 'CACHED / LAST KNOWN' : 'LIVE / NEA' }}</p>
                </footer>
              </template>
            </template>

            <div v-else class="empty-state">
              <p class="empty-state__title">暂无天气数据</p>
              <p class="empty-state__text">稍后刷新，或先查看地图与公交信息。</p>
              <button class="text-action" type="button" @click="emit('refresh')">重试</button>
            </div>
          </div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted } from 'vue'
import {
  formatWeatherTime,
  translateForecast
} from '../weatherDisplay'

const props = defineProps({
  open: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  overview: { type: Object, default: null }
})

const emit = defineEmits(['close', 'refresh'])

const REGION_LABELS = {
  north: '北部',
  south: '南部',
  east: '东部',
  west: '西部',
  central: '中部'
}

const area = computed(() => props.overview?.location?.area || 'Singapore')
const current = computed(() => props.overview?.current || {})
const validText = computed(() => formatWeatherTime(current.value.valid_until))
const observedText = computed(() => formatWeatherTime(current.value.observed_at || props.overview?.observed_at))
const regionLabel = computed(() => REGION_LABELS[props.overview?.air_quality?.region] || '新加坡')

const errorCodeText = computed(() => {
  const match = String(props.error || '').match(/HTTP\s*(\d{3})/i)
  return match ? `HTTP ${match[1]}` : 'NEA UNAVAILABLE'
})

const numberText = (value, digits = 1) => {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number.toFixed(digits) : null
}

const temperatureText = computed(() => {
  const raw = current.value.temperature_c
  if (raw === null || raw === undefined || raw === '') return '--'
  const value = Number(raw)
  return Number.isFinite(value) ? `${value.toFixed(1)}°` : '--'
})

const today = computed(() => props.overview?.today || {})

// 体感温度用澳大利亚气象局 (BOM) 的 Steadman 体感公式：
//   AT = Ta + 0.33e − 0.70ws − 4.00
//   e  = (RH/100) × 6.105 × exp(17.27Ta / (237.7 + Ta))
// Ta 为气温 °C，RH 为相对湿度 %，ws 为风速 m/s。
const apparentTemperature = (tempC, humidityPct, windMs) => {
  const vapourPressure = (humidityPct / 100) * 6.105 * Math.exp((17.27 * tempC) / (237.7 + tempC))
  return tempC + 0.33 * vapourPressure - 0.7 * windMs - 4
}

const midValue = (...values) => {
  const numbers = values.map((value) => Number(value)).filter((value) => Number.isFinite(value))
  if (!numbers.length) return null
  return numbers.reduce((sum, value) => sum + value, 0) / numbers.length
}

const feelsLikeText = computed(() => {
  const raw = current.value.temperature_c
  if (raw === null || raw === undefined || raw === '') return '—'
  const temperature = Number(raw)
  if (!Number.isFinite(temperature)) return '—'
  const humidity = midValue(today.value.humidity_low, today.value.humidity_high)
  const windKmh = midValue(today.value.wind_speed_low_kmh, today.value.wind_speed_high_kmh)
  if (humidity === null) return `${temperature.toFixed(1)}°C`
  const windMs = windKmh === null ? 0 : Math.max(0, windKmh / 3.6)
  const feelsLike = apparentTemperature(temperature, Math.min(100, Math.max(0, humidity)), windMs)
  return `${feelsLike.toFixed(1)}°C`
})

const humidityText = computed(() => {
  const low = numberText(today.value.humidity_low, 0)
  const high = numberText(today.value.humidity_high, 0)
  if (low !== null && high !== null) return `${low}–${high}%`
  if (high !== null) return `${high}%`
  if (low !== null) return `${low}%`
  return '—'
})

const windText = computed(() => {
  const direction = String(today.value.wind_direction || '').trim()
  const low = numberText(today.value.wind_speed_low_kmh, 0)
  const high = numberText(today.value.wind_speed_high_kmh, 0)
  const speed = low !== null && high !== null
    ? `${low}–${high} km/h`
    : high !== null
      ? `${high} km/h`
      : ''
  return [direction, speed].filter(Boolean).join(' ') || '—'
})

const forecastPeriods = computed(() => (
  Array.isArray(props.overview?.forecast_24h) ? props.overview.forecast_24h : []
))

const airMetrics = computed(() => {
  const overview = props.overview || {}
  const air = overview.air_quality || {}
  const uv = overview.uv || {}
  const rainfall = numberText(overview.rainfall_mm, 1)
  const psi = numberText(air.psi_24h, 0)
  const pm25 = numberText(air.pm25_1h, 0)
  const uvValue = numberText(uv.value, 0)
  return [
    psi !== null ? { label: 'PSI', value: `${psi} · ${air.psi_level || '--'}` } : null,
    pm25 !== null ? { label: 'PM2.5', value: `${pm25} µg/m³` } : null,
    uvValue !== null ? { label: 'UV', value: `${uvValue} · ${uv.level || '--'}` } : null,
    rainfall !== null ? { label: '降雨', value: `${rainfall} mm` } : null
  ].filter(Boolean)
})

const periodTimeText = (period) => {
  const start = formatWeatherTime(period.start)
  const end = formatWeatherTime(period.end)
  return start && end ? `${start}–${end}` : ''
}

const onKeydown = (event) => {
  if (event.key === 'Escape' && props.open) emit('close')
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<style scoped>
.weather-backdrop {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: grid;
  place-items: center;
  padding: 32px;
  background: rgba(13, 13, 14, 0.32);
}

.weather-panel {
  display: flex;
  flex-direction: column;
  width: min(620px, calc(100vw - 32px));
  max-height: min(780px, calc(100vh - 48px));
  overflow: hidden;
  border: 1px solid var(--line);
  background: var(--card);
  color: var(--ink);
}

.weather-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px;
  border-bottom: 1px solid var(--line);
}

.weather-head__main {
  min-width: 0;
}

.weather-area {
  margin: 9px 0 0;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.9px;
  line-height: 1.05;
  overflow-wrap: anywhere;
}

.weather-head__actions {
  display: flex;
  align-items: baseline;
  gap: 14px;
  flex: 0 0 auto;
}

.text-action {
  padding: 0 0 1px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.4;
  border-bottom: 1px solid transparent;
}

.text-action:hover:not(:disabled) {
  color: var(--ink);
  border-bottom-color: var(--ink);
}

.text-action:disabled {
  color: var(--muted-2);
  cursor: wait;
}

.weather-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 18px 20px 20px;
  scrollbar-color: var(--line-strong) transparent;
}

.weather-hero {
  display: flex;
  align-items: flex-end;
  gap: 22px;
  padding-bottom: 18px;
}

.weather-temp {
  color: var(--ink);
  font-size: clamp(52px, 7vw, 66px);
  font-weight: 700;
  letter-spacing: -2.4px;
  line-height: 0.84;
}

.weather-hero__copy {
  display: grid;
  gap: 4px;
  min-width: 0;
  padding-bottom: 3px;
}

.weather-hero__copy b {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.2px;
}

.weather-hero__copy span {
  color: var(--muted);
  font-size: 11px;
}

.weather-hero__copy small {
  color: var(--muted-2);
  font-size: 9.5px;
}

.stale-note {
  margin-bottom: 14px;
  padding: 8px 10px;
  border-left: 2px solid var(--ink);
  background: var(--paper-deep);
  color: var(--muted);
  font-size: 10px;
  line-height: 1.5;
}

.weather-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin: 0;
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
}

.weather-metric {
  min-width: 0;
  padding: 12px 12px 12px 0;
}

.weather-metric + .weather-metric {
  padding-left: 14px;
  border-left: 1px solid var(--line-soft);
}

.weather-metric dd {
  margin: 6px 0 0;
  color: var(--ink);
  font-size: 14px;
  line-height: 1.2;
  overflow-wrap: anywhere;
}

.weather-metric small {
  display: block;
  margin-top: 3px;
  color: var(--muted-2);
  font-size: 8.5px;
  line-height: 1.4;
}

.weather-forecast {
  margin-top: 18px;
}

.weather-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 9px;
  border-bottom: 1px solid var(--line);
}

.weather-section-head .mono {
  flex: 0 0 auto;
  font-size: 8.5px;
  letter-spacing: 0.8px;
}

.weather-periods {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.weather-period {
  min-width: 0;
  padding: 11px 12px 11px 0;
  border-bottom: 1px solid var(--line-soft);
}

.weather-period:not(:nth-child(3n + 1)) {
  padding-left: 14px;
  border-left: 1px solid var(--line-soft);
}

.weather-period strong {
  display: block;
  margin-top: 4px;
  color: var(--ink);
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

.weather-period small {
  display: block;
  margin-top: 3px;
  color: var(--muted);
  font-size: 9.5px;
}

.weather-air {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin: 16px 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--line);
}

.weather-air__cell {
  min-width: 0;
}

.weather-air__cell + .weather-air__cell {
  padding-left: 12px;
  border-left: 1px solid var(--line-soft);
}

.weather-air__cell dd {
  margin: 4px 0 0;
  color: var(--ink);
  font-size: 11.5px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.weather-source {
  margin-top: 18px;
  padding-top: 12px;
  border-top: 1px solid var(--line-soft);
  color: var(--muted-2);
  font-size: 9px;
  line-height: 1.6;
}

.weather-source .mono {
  margin-top: 3px;
  font-size: 8px;
  letter-spacing: 1px;
}

.empty-line {
  margin: 12px 0 0;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.6;
}

.error-box {
  padding: 14px;
  border: 1px solid var(--line);
  background: var(--paper-deep);
}

.error-box .mono {
  color: var(--ink);
  letter-spacing: 1.2px;
}

.error-box p {
  margin: 6px 0 10px;
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.55;
}

.error-box .text-action {
  justify-self: start;
}

.empty-state {
  display: grid;
  gap: 8px;
  padding: 34px 0 26px;
  text-align: center;
}

.empty-state__title {
  color: var(--ink);
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.4px;
}

.empty-state__text {
  color: var(--muted);
  font-size: 11.5px;
}

.empty-state .text-action {
  justify-self: center;
  margin-top: 4px;
  color: var(--ink);
}

.weather-skeleton {
  display: grid;
  gap: 18px;
}

.weather-skeleton__hero {
  display: flex;
  align-items: flex-end;
  gap: 22px;
}

.skeleton--temp {
  display: block;
  width: 150px;
  height: 56px;
}

.weather-skeleton__copy {
  display: grid;
  gap: 7px;
  width: 100%;
  padding-bottom: 4px;
}

.skeleton--line {
  display: block;
  height: 10px;
}

.skeleton--line.is-1 {
  width: 45%;
  height: 13px;
}

.skeleton--line.is-2 {
  width: 62%;
}

.skeleton--line.is-3 {
  width: 38%;
}

.weather-skeleton__metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  padding: 14px 0;
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
}

.skeleton--metric {
  display: block;
  height: 38px;
}

.weather-skeleton__periods {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.skeleton--period {
  display: block;
  height: 54px;
}

.weather-skeleton__footer {
  display: grid;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.weather-skeleton__footer .skeleton--line {
  height: 8px;
}

.weather-fade-enter-active,
.weather-fade-leave-active {
  transition: opacity 160ms ease;
}

.weather-fade-enter-active .weather-panel,
.weather-fade-leave-active .weather-panel {
  transition: transform 180ms ease, opacity 160ms ease;
}

.weather-fade-enter-from,
.weather-fade-leave-to {
  opacity: 0;
}

.weather-fade-enter-from .weather-panel,
.weather-fade-leave-to .weather-panel {
  transform: translateY(8px);
  opacity: 0;
}

@media (max-width: 640px) {
  .weather-backdrop {
    padding: 12px;
  }

  .weather-panel {
    width: calc(100vw - 24px);
    max-height: calc(100vh - 24px);
  }

  .weather-head,
  .weather-body {
    padding: 16px;
  }

  .weather-area {
    font-size: 24px;
  }

  .weather-metrics,
  .weather-air,
  .weather-skeleton__metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .weather-metric:nth-child(3),
  .weather-air__cell:nth-child(3) {
    padding-left: 0;
    border-left: 0;
    border-top: 1px solid var(--line-soft);
  }

  .weather-metric:nth-child(4),
  .weather-air__cell:nth-child(4) {
    border-top: 1px solid var(--line-soft);
  }

  .weather-periods,
  .weather-skeleton__periods {
    grid-template-columns: 1fr;
  }

  .weather-period + .weather-period {
    padding-left: 0;
    border-left: 0;
    border-top: 1px solid var(--line-soft);
  }
}
</style>
