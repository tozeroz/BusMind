<template>
  <div class="ai-route-card">
    <div class="ai-route-card__head">
      <div class="ai-route-card__label-row">
        <p class="ai-route-card__label">推荐路线</p>
        <button class="ai-route-card__ghost" type="button" @click="$emit('explain')">为什么推荐</button>
      </div>
      <div class="ai-route-card__head-actions">
        <button class="ai-route-card__ghost" type="button" @click="$emit('next')">换一条</button>
        <button class="ai-route-card__view" type="button" @click="$emit('map', route)">查看 →</button>
      </div>
    </div>
    <p class="ai-route-card__title">{{ routeLabel }}</p>
    <p class="ai-route-card__meta">{{ routeMeta }}</p>
    <p class="ai-route-card__scores">舒适 {{ scores.comfort }} / 拥挤 {{ scores.crowd }} / 可靠 {{ scores.reliability }}</p>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({ route: { type: Object, required: true } })
defineEmits(['map', 'explain', 'next'])

const number = (value) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

const stationKey = (station) => (
  station?.station_code
  || station?.bus_stop_code
  || station?.station_name
  || ''
)

const routeLabel = computed(() => {
  const boarding = stationKey(props.route?.boarding_station)
  const alighting = stationKey(props.route?.alighting_station)
  const pair = [boarding, alighting].filter(Boolean).join(' → ')
  return pair || props.route?.title || props.route?.route_id || '推荐路线'
})

const duration = computed(() => {
  const minutes = number(props.route?.total_time_minutes ?? props.route?.eta)
  return minutes === null ? '—' : String(Math.max(0, Math.round(minutes)))
})

const transfers = computed(() => {
  const direct = number(props.route?.transfer_count)
  if (direct !== null) return String(Math.max(0, Math.round(direct)))
  const segments = Array.isArray(props.route?.segments) ? props.route.segments.length : 1
  return String(Math.max(0, segments - 1))
})

const walkMeters = computed(() => {
  const direct = number(props.route?.walk_distance_meters)
  if (direct !== null) return Math.max(0, Math.round(direct))
  const minutes = number(props.route?.walk_time_minutes)
  return minutes === null ? null : Math.max(0, Math.round(minutes * 80))
})

const routeMeta = computed(() => {
  const parts = [`${duration.value} 分钟`, `换乘 ${transfers.value} 次`]
  if (walkMeters.value !== null) parts.push(`步行 ${walkMeters.value} m`)
  return parts.join(' · ')
})

const comfortScore = computed(() => {
  const direct = number(props.route?.comfort_score)
  if (direct !== null) return direct > 5 ? direct / 20 : direct
  const experience = number(props.route?.experience_score)
  return experience === null ? null : experience / 20
})

const crowdScore = computed(() => {
  const direct = number(props.route?.crowd_score)
  if (direct !== null) return direct > 5 ? direct / 20 : direct
  const loadScore = number(props.route?.predicted_load?.load_score ?? props.route?.load_score)
  if (loadScore !== null) return (100 - loadScore) / 20
  const level = props.route?.predicted_load?.predicted_load_level
  return {
    seats_available: 1.2,
    standing_available: 1.8,
    limited_standing: 2.8,
    overcrowded: 3.8
  }[level] ?? null
})

const reliabilityScore = computed(() => {
  const direct = number(props.route?.reliability_score)
  if (direct === null) return null
  return direct > 5 ? direct / 20 : direct
})

const formatScore = (value, fallback = '—') => {
  if (value === null || value === undefined) return fallback
  return Math.min(5, Math.max(0, value)).toFixed(1)
}

const scores = computed(() => ({
  comfort: formatScore(comfortScore.value),
  crowd: formatScore(crowdScore.value),
  reliability: formatScore(reliabilityScore.value)
}))
</script>

<style scoped>
.ai-route-card {
  position: relative;
  padding: 16px;
  color: var(--ink, #101012);
  background: var(--card-plain, #fff);
  border: 1px solid var(--line, rgba(13, 13, 14, 0.12));
  border-radius: 0;
}

.ai-route-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.ai-route-card__label-row,
.ai-route-card__head-actions {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.ai-route-card__head-actions {
  flex: 0 0 auto;
}

.ai-route-card__label {
  color: var(--muted, #5f5f63);
  font-size: 8.5px;
  letter-spacing: 1.4px;
  line-height: 1.4;
  white-space: nowrap;
}

.ai-route-card__ghost {
  padding: 0;
  color: var(--muted-2, #7a7a7d);
  background: none;
  border: 0;
  border-radius: 0;
  font-family: var(--font-mono, Consolas, monospace);
  font-size: 8px;
  letter-spacing: 0.3px;
  line-height: 1.4;
  white-space: nowrap;
  cursor: pointer;
}

.ai-route-card__ghost:hover {
  color: var(--ink, #101012);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.ai-route-card__ghost:focus-visible {
  outline: 1px solid var(--ink, #101012);
  outline-offset: 2px;
}

.ai-route-card__view {
  flex: 0 0 auto;
  padding: 0;
  color: var(--ink, #101012);
  background: none;
  border: 0;
  border-radius: 0;
  font-family: inherit;
  font-size: 10px;
  line-height: 1.4;
  cursor: pointer;
  transition: opacity 0.15s ease;
}

.ai-route-card__view:hover {
  opacity: 0.55;
}

.ai-route-card__view:focus-visible {
  outline: 1px solid var(--ink, #101012);
  outline-offset: 3px;
}

.ai-route-card__title {
  margin-top: 6px;
  color: var(--ink, #101012);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: -0.1px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.ai-route-card__meta {
  margin-top: 5px;
  color: var(--muted, #5f5f63);
  font-size: 10px;
  line-height: 1.5;
}

.ai-route-card__scores {
  margin-top: 3px;
  color: var(--muted, #5f5f63);
  font-size: 10px;
  line-height: 1.5;
  font-variant-numeric: tabular-nums;
}
</style>
