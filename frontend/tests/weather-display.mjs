import assert from 'node:assert/strict'
import {
  buildWeatherAdvice,
  buildWeatherSummary,
  formatTemperature,
  formatWeatherTime,
  translateForecast,
  weatherTone
} from '../src/modules/home/weatherDisplay.js'

assert.equal(translateForecast('Cloudy'), '多云')
assert.equal(translateForecast('Thundery Showers'), '雷阵雨')
assert.equal(translateForecast('Something New'), 'Something New')
assert.equal(weatherTone('Light Rain'), 'rainy')
assert.equal(weatherTone('Partly Cloudy (Day)'), 'cloudy')
assert.equal(weatherTone('Fair (Day)'), 'sunny')
assert.equal(formatTemperature(28.54), '28.5°C')
assert.equal(formatTemperature(null), '--')
assert.equal(formatWeatherTime('2026-12-08T22:14:00+08:00'), '22:14')

const overview = {
  available: true,
  stale: false,
  current: {
    temperature_c: 28.5,
    forecast: 'Cloudy',
    forecast_zh: '多云',
    observed_at: '2026-12-08T22:14:00+08:00'
  },
  uv: { value: 9, level: '很高' },
  air_quality: { psi_24h: 45, psi_level: '良好' }
}

const summary = buildWeatherSummary(overview)
assert.equal(summary.value, '28.5°C 多云')
assert.equal(summary.tone, 'cloudy')
assert.match(summary.tip, /未来2小时多云/)

assert.deepEqual(
  buildWeatherSummary(null, { loading: true }).value,
  '正在获取…'
)
assert.deepEqual(
  buildWeatherSummary(null, { error: '离线' }).value,
  '天气暂不可用'
)

const advice = buildWeatherAdvice(overview)
assert.equal(advice.travel.value, '注意防晒')
assert.equal(buildWeatherAdvice(null).wear.value, '待天气数据')

const rainyAdvice = buildWeatherAdvice({
  ...overview,
  current: { ...overview.current, forecast: 'Thundery Showers' },
  uv: { value: 1, level: '低' }
})
assert.equal(rainyAdvice.wear.value, '带伞 · 防水鞋')
assert.match(rainyAdvice.travel.value, /带伞/)

console.log('weather display regression: ok')
