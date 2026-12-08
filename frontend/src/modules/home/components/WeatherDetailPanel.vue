<template>
  <Teleport to="body">
    <Transition name="weather-modal">
      <div v-if="open" class="weather-backdrop" @click.self="$emit('close')">
        <section
          class="weather-panel"
          role="dialog"
          aria-modal="true"
          aria-label="新加坡天气详情"
        >
          <header class="weather-panel-head">
            <div>
              <p class="eyebrow">NEA 实时天气</p>
              <h2>{{ area }}</h2>
              <small v-if="overview">
                数据更新 {{ formatWeatherTime(overview.observed_at) || '--' }}
                <span v-if="overview.stale">· 缓存</span>
              </small>
            </div>
            <div class="weather-head-actions">
              <button type="button" class="weather-refresh" :disabled="loading" @click="$emit('refresh')">
                {{ loading ? '刷新中' : '刷新' }}
              </button>
              <button type="button" class="weather-close" aria-label="关闭天气详情" @click="$emit('close')">×</button>
            </div>
          </header>

          <div v-if="loading && !overview" class="weather-state">
            正在获取 NEA 天气…
          </div>
          <div v-else-if="error && !overview" class="weather-state weather-state-error">
            <p>{{ error }}</p>
            <button type="button" class="weather-retry" @click="$emit('refresh')">重试</button>
          </div>
          <template v-else-if="overview">
            <div v-if="overview.available === false" class="weather-state weather-state-error">
              <p>{{ overview.message || '天气数据暂不可用' }}</p>
              <button type="button" class="weather-retry" @click="$emit('refresh')">重试</button>
            </div>
            <template v-else>
              <p v-if="overview.stale" class="weather-stale">
                {{ overview.message || '天气服务暂不可用，显示上次数据' }}
              </p>

              <div class="weather-hero">
                <strong class="weather-temp">{{ temperatureText }}</strong>
                <div class="weather-hero-copy">
                  <b>{{ current.forecast_zh || translateForecast(current.forecast) }}</b>
                  <span>{{ current.forecast || 'Unknown' }}</span>
                  <small v-if="validText">未来 2 小时 · 有效至 {{ validText }}</small>
                </div>
              </div>

              <div class="weather-metrics">
                <article v-for="metric in metrics" :key="metric.label" class="weather-metric">
                  <span>{{ metric.label }}</span>
                  <strong>{{ metric.value }}</strong>
                  <small>{{ metric.note }}</small>
                </article>
              </div>

              <section class="weather-forecast">
                <div class="weather-section-head">
                  <h3>24 小时预报</h3>
                  <span>{{ regionLabel }}区域</span>
                </div>
                <div v-if="forecastPeriods.length" class="weather-periods">
                  <article v-for="period in forecastPeriods" :key="`${period.label}-${period.start}`" class="weather-period">
                    <span>{{ period.label }}</span>
                    <strong>{{ period.forecast_zh || translateForecast(period.forecast) }}</strong>
                    <small>{{ periodTimeText(period) }}</small>
                  </article>
                </div>
                <p v-else class="weather-empty">暂无 24 小时预报</p>
              </section>

              <footer class="weather-source">
                数据来源：NEA / data.gov.sg。2 小时预报按区域，气温为最近气象站读数，PSI/PM2.5/UV 为最近一次官方发布；穿衣/出行建议由系统根据天气推导。
              </footer>
            </template>
          </template>
          <div v-else class="weather-state">暂无天气数据</div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed } from 'vue'
import {
  formatTemperature,
  formatWeatherTime,
  translateForecast
} from '../weatherDisplay'

const props = defineProps({
  open: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  overview: { type: Object, default: null }
})
defineEmits(['close', 'refresh'])

const REGION_LABELS = {
  north: '北部',
  south: '南部',
  east: '东部',
  west: '西部',
  central: '中部'
}

const area = computed(() => props.overview?.location?.area || 'Singapore')
const current = computed(() => props.overview?.current || {})
const temperatureText = computed(() => formatTemperature(current.value.temperature_c))
const validText = computed(() => formatWeatherTime(current.value.valid_until))
const regionLabel = computed(() => REGION_LABELS[props.overview?.air_quality?.region] || '新加坡')
const forecastPeriods = computed(() => (
  Array.isArray(props.overview?.forecast_24h) ? props.overview.forecast_24h : []
))

const numberText = (value, digits = 1) => {
  const number = Number(value)
  return Number.isFinite(number) ? number.toFixed(digits) : null
}

const metrics = computed(() => {
  const overview = props.overview || {}
  const today = overview.today || {}
  const air = overview.air_quality || {}
  const uv = overview.uv || {}
  const humidityLow = numberText(today.humidity_low, 0)
  const humidityHigh = numberText(today.humidity_high, 0)
  const windLow = numberText(today.wind_speed_low_kmh, 0)
  const windHigh = numberText(today.wind_speed_high_kmh, 0)
  const high = numberText(today.temperature_high_c, 0)
  const low = numberText(today.temperature_low_c, 0)

  return [
    high !== null && low !== null
      ? { label: '今日气温', value: `${low}–${high}°C`, note: 'NEA 24 小时预报' }
      : null,
    humidityLow !== null && humidityHigh !== null
      ? { label: '湿度', value: `${humidityLow}–${humidityHigh}%`, note: '今日相对湿度' }
      : null,
    today.wind_direction
      ? {
          label: '风',
          value: `${today.wind_direction} ${windLow !== null && windHigh !== null ? `${windLow}–${windHigh}` : ''} km/h`.trim(),
          note: '今日风力'
        }
      : null,
    numberText(overview.rainfall_mm) !== null
      ? { label: '降雨', value: `${numberText(overview.rainfall_mm)} mm`, note: '最近气象站 5 分钟' }
      : null,
    numberText(air.psi_24h, 0) !== null
      ? { label: 'PSI', value: `${numberText(air.psi_24h, 0)} · ${air.psi_level || '--'}`, note: '24 小时 PSI' }
      : null,
    numberText(air.pm25_1h, 0) !== null
      ? { label: 'PM2.5', value: `${numberText(air.pm25_1h, 0)} µg/m³`, note: '1 小时' }
      : null,
    numberText(uv.value, 0) !== null
      ? { label: 'UV', value: `${numberText(uv.value, 0)} · ${uv.level || '--'}`, note: '最近发布' }
      : null
  ].filter(Boolean)
})

const periodTimeText = (period) => {
  const start = formatWeatherTime(period.start)
  const end = formatWeatherTime(period.end)
  return start && end ? `${start}–${end}` : ''
}
</script>

<style scoped>
.weather-backdrop {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(4, 14, 26, 0.58);
  backdrop-filter: blur(5px);
}

.weather-panel {
  width: min(680px, calc(100vw - 32px));
  max-height: min(780px, calc(100vh - 40px));
  overflow: auto;
  padding: clamp(18px, 3vw, 26px);
  border: 1px solid rgba(181, 220, 255, 0.24);
  border-radius: 18px;
  color: #f5fbff;
  background:
    radial-gradient(circle at 88% 0%, rgba(89, 173, 214, 0.26), transparent 38%),
    linear-gradient(155deg, rgba(20, 49, 71, 0.98), rgba(17, 35, 52, 0.98));
  box-shadow: 0 22px 60px rgba(0, 0, 0, 0.42);
}

.weather-panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.weather-panel-head h2 {
  margin: 2px 0 4px;
  font-size: clamp(22px, 3vw, 28px);
  letter-spacing: 0.02em;
}

.weather-panel-head small {
  color: rgba(232, 247, 255, 0.62);
  font-size: 11px;
}

.weather-head-actions {
  display: flex;
  gap: 8px;
}

.weather-head-actions button {
  min-height: 32px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 999px;
  color: #f5fbff;
  background: rgba(255, 255, 255, 0.08);
  cursor: pointer;
}

.weather-refresh {
  padding: 0 12px;
  font-size: 11px;
}

.weather-refresh:disabled {
  cursor: wait;
  opacity: 0.55;
}

.weather-close {
  width: 32px;
  padding: 0;
  font-size: 20px;
  line-height: 1;
}

.weather-state {
  margin-top: 20px;
  padding: 22px;
  border: 1px dashed rgba(255, 255, 255, 0.22);
  border-radius: 12px;
  color: rgba(232, 247, 255, 0.78);
  text-align: center;
}

.weather-state-error p {
  margin: 0 0 12px;
}

.weather-retry {
  min-height: 32px;
  padding: 0 14px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 999px;
  color: #f5fbff;
  background: rgba(255, 255, 255, 0.1);
  cursor: pointer;
}

.weather-stale {
  margin: 12px 0 0;
  padding: 8px 10px;
  border-radius: 8px;
  color: #ffd8a8;
  background: rgba(255, 177, 92, 0.12);
  font-size: 12px;
}

.weather-hero {
  display: flex;
  align-items: center;
  gap: 18px;
  margin-top: 18px;
  padding: 16px 18px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 14px;
  background: linear-gradient(110deg, rgba(119, 195, 228, 0.16), rgba(84, 154, 151, 0.12));
}

.weather-temp {
  font-size: clamp(42px, 7vw, 58px);
  line-height: 1;
  letter-spacing: -0.03em;
}

.weather-hero-copy {
  display: grid;
  gap: 3px;
}

.weather-hero-copy b {
  font-size: 20px;
}

.weather-hero-copy span {
  color: rgba(232, 247, 255, 0.62);
  font-size: 12px;
}

.weather-hero-copy small {
  color: rgba(232, 247, 255, 0.72);
  font-size: 11px;
}

.weather-metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 9px;
  margin-top: 14px;
}

.weather-metric {
  display: grid;
  gap: 3px;
  padding: 10px 11px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.05);
}

.weather-metric span {
  color: rgba(232, 247, 255, 0.6);
  font-size: 10px;
}

.weather-metric strong {
  font-size: 15px;
}

.weather-metric small {
  color: rgba(232, 247, 255, 0.46);
  font-size: 9px;
}

.weather-forecast {
  margin-top: 18px;
}

.weather-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.weather-section-head h3 {
  margin: 0;
  font-size: 14px;
}

.weather-section-head span {
  color: rgba(232, 247, 255, 0.55);
  font-size: 10px;
}

.weather-periods {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-top: 9px;
}

.weather-period {
  display: grid;
  gap: 3px;
  padding: 10px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.04);
}

.weather-period span {
  color: rgba(232, 247, 255, 0.58);
  font-size: 10px;
}

.weather-period strong {
  font-size: 13px;
}

.weather-period small {
  color: rgba(232, 247, 255, 0.45);
  font-size: 9px;
}

.weather-empty {
  color: rgba(232, 247, 255, 0.55);
  font-size: 12px;
}

.weather-source {
  margin-top: 18px;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  color: rgba(232, 247, 255, 0.48);
  font-size: 10px;
  line-height: 1.6;
}

.weather-modal-enter-active,
.weather-modal-leave-active {
  transition: opacity 180ms ease;
}

.weather-modal-enter-active .weather-panel,
.weather-modal-leave-active .weather-panel {
  transition: transform 220ms ease, opacity 180ms ease;
}

.weather-modal-enter-from,
.weather-modal-leave-to {
  opacity: 0;
}

.weather-modal-enter-from .weather-panel,
.weather-modal-leave-to .weather-panel {
  transform: translateY(10px) scale(0.98);
  opacity: 0;
}

@media (max-width: 640px) {
  .weather-backdrop {
    padding: 10px;
  }

  .weather-panel {
    width: calc(100vw - 20px);
    max-height: calc(100vh - 20px);
    border-radius: 14px;
  }

  .weather-hero {
    gap: 12px;
    padding: 13px;
  }

  .weather-periods {
    grid-template-columns: 1fr;
  }
}
</style>
