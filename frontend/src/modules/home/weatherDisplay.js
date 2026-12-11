const FORECAST_ZH = {
  Cloudy: '多云',
  'Partly Cloudy (Day)': '局部多云',
  'Partly Cloudy (Night)': '局部多云',
  'Thundery Showers': '雷阵雨',
  'Light Rain': '小雨',
  'Moderate Rain': '中雨',
  'Heavy Rain': '大雨',
  Showers: '阵雨',
  Fair: '晴',
  'Fair (Day)': '晴',
  'Fair (Night)': '晴',
  Hazy: '烟霾',
  Mist: '薄雾',
  Overcast: '阴',
  Windy: '大风',
  Sunny: '晴',
  Clear: '晴'
}

export const translateForecast = (value) => {
  const text = String(value || '').trim()
  return FORECAST_ZH[text] || text || '未知'
}

export const weatherTone = (value) => {
  const text = String(value || '').toLowerCase()
  if (/(rain|shower|thunder|drizzle)/.test(text)) return 'rainy'
  if (/(sunny|fair|clear)/.test(text)) return 'sunny'
  if (/(cloud|overcast|mist|haze)/.test(text)) return 'cloudy'
  return 'mild'
}

const isRainy = (value) => /(rain|shower|thunder|drizzle)/i.test(String(value || ''))

export const formatWeatherTime = (value) => {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  })
}

export const formatTemperature = (value) => {
  if (value === null || value === undefined || value === '') return '--'
  const number = Number(value)
  return Number.isFinite(number) ? `${number.toFixed(1)}°C` : '--'
}

const midpoint = (...values) => {
  const numbers = values.map((value) => Number(value)).filter((value) => Number.isFinite(value))
  if (!numbers.length) return null
  return numbers.reduce((sum, value) => sum + value, 0) / numbers.length
}

// 体感温度按澳大利亚气象局 (BOM) 的 Steadman 体感公式计算：
//   AT = Ta + 0.33e − 0.70ws − 4.00
//   e  = (RH/100) × 6.105 × exp(17.27Ta / (237.7 + Ta))
// Ta 为气温 °C，RH 为相对湿度 %，ws 为风速 m/s。NEA 接口不直接给出体感温度。
export const apparentTemperature = (temperature, humidity, windSpeedMs) => {
  const vapourPressure = (humidity / 100) * 6.105 * Math.exp((17.27 * temperature) / (237.7 + temperature))
  return temperature + 0.33 * vapourPressure - 0.7 * windSpeedMs - 4
}

export const formatFeelsLike = (overview) => {
  const current = overview?.current || {}
  const today = overview?.today || {}
  const temperature = Number(current.temperature_c)
  if (!Number.isFinite(temperature)) return '—'
  const humidity = midpoint(today.humidity_low, today.humidity_high)
  if (humidity === null) return `${temperature.toFixed(1)}°C`
  const windKmh = midpoint(today.wind_speed_low_kmh, today.wind_speed_high_kmh)
  const windMs = windKmh === null ? 0 : Math.max(0, windKmh / 3.6)
  return `${apparentTemperature(temperature, Math.min(100, Math.max(0, humidity)), windMs).toFixed(1)}°C`
}

export const formatHumidity = (overview) => {
  const today = overview?.today || {}
  const low = Number(today.humidity_low)
  const high = Number(today.humidity_high)
  if (Number.isFinite(low) && Number.isFinite(high)) return `${low.toFixed(0)}–${high.toFixed(0)}%`
  if (Number.isFinite(high)) return `${high.toFixed(0)}%`
  if (Number.isFinite(low)) return `${low.toFixed(0)}%`
  return '—'
}

export const formatWind = (overview) => {
  const today = overview?.today || {}
  const direction = String(today.wind_direction || '').trim()
  const low = Number(today.wind_speed_low_kmh)
  const high = Number(today.wind_speed_high_kmh)
  let speed = ''
  if (Number.isFinite(low) && Number.isFinite(high)) speed = `${low.toFixed(0)}–${high.toFixed(0)} km/h`
  else if (Number.isFinite(high)) speed = `${high.toFixed(0)} km/h`
  else if (Number.isFinite(low)) speed = `${low.toFixed(0)} km/h`
  return [direction, speed].filter(Boolean).join(' ') || '—'
}

export const buildWeatherSummary = (overview, { loading = false, error = '' } = {}) => {
  if (loading && !overview) {
    return {
      value: '正在获取…',
      tip: 'NEA 实时天气',
      tone: 'mild',
      stale: false
    }
  }
  if (error && !overview) {
    return {
      value: '天气暂不可用',
      tip: '点击查看详情或重试',
      tone: 'mild',
      stale: false
    }
  }
  if (!overview) {
    return {
      value: '--',
      tip: '点击查看新加坡天气',
      tone: 'mild',
      stale: false
    }
  }
  if (overview.available === false) {
    return {
      value: '天气暂不可用',
      tip: overview.message || '请稍后重试',
      tone: 'mild',
      stale: true
    }
  }
  const current = overview.current || {}
  const forecast = current.forecast_zh || translateForecast(current.forecast)
  const updated = formatWeatherTime(current.observed_at || overview.observed_at)
  const prefix = overview.stale ? '缓存 · ' : ''
  return {
    value: `${formatTemperature(current.temperature_c)} ${forecast}`.trim(),
    tip: `${prefix}未来2小时${forecast}${updated ? ` · ${updated} 更新` : ''}`,
    tone: weatherTone(current.forecast),
    stale: Boolean(overview.stale)
  }
}

export const buildWeatherAdvice = (overview) => {
  if (!overview || overview.available === false || !overview.current) {
    return {
      wear: {
        value: '待天气数据',
        tip: '获取天气后再生成穿衣建议。'
      },
      travel: {
        value: '待天气数据',
        tip: '天气数据暂不可用，暂不生成出行建议。'
      }
    }
  }
  const current = overview.current || {}
  const temperature = Number(current.temperature_c)
  const rainy = isRainy(current.forecast)
  const uv = Number(overview?.uv?.value)
  const psi = Number(overview?.air_quality?.psi_24h)
  const wear = {
    value: Number.isFinite(temperature) && temperature <= 24 ? '薄外套' : '轻薄短袖',
    tip: Number.isFinite(temperature) && temperature >= 32
      ? '高温，注意补水和防晒。'
      : '根据当前气温推导，车厢空调较足可带薄外套。'
  }
  if (rainy) {
    wear.value = '带伞 · 防水鞋'
    wear.tip = '有降雨预报，候车和步行注意防滑。'
  }
  const travel = {
    value: rainy ? '带伞，预留候车时间' : '当前适合出行',
    tip: rainy
      ? 'NEA 未来 2 小时有雨，建议预留候车时间。'
      : '根据 NEA 当前预报推导。'
  }
  if (Number.isFinite(uv) && uv >= 8) {
    travel.value = '注意防晒'
    travel.tip = '紫外线指数较高，步行和候车注意防晒。'
  }
  if (Number.isFinite(psi) && psi > 100) {
    travel.value = '减少户外停留'
    travel.tip = 'PSI 偏高，敏感人群减少长时间户外活动。'
  }
  return { wear, travel }
}
