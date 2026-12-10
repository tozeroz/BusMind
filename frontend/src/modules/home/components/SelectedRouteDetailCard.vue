<!--
  文件：src/modules/home/components/SelectedRouteDetailCard.vue
  用途：展示用户从检索结果中选中的公交路线详情。
  存放内容：路线序号、行程时长/换乘/步行、体验评分三列、推荐说明与地图操作。
  实现功能：沿用路线结果卡的纸面语言呈现单条推荐路线，并向首页派发关闭事件。
-->
<template>
  <article class="route-card map-chart-card">
    <header class="card-head">
      <div class="card-head__main">
        <p class="label">推荐路线 / ROUTE</p>
        <h2 class="card-title" :title="headerTitle">{{ headerTitle }}</h2>
        <p class="card-sub">{{ headerSub }}</p>
      </div>
      <button v-if="!embedded" class="card-close" type="button" @click="emit('close')">关闭</button>
    </header>

    <div class="card-body">
      <article class="route-option">
        <span class="route-index mono" aria-hidden="true">01</span>
        <div class="route-option__main">
          <div class="route-option__top">
            <strong class="route-option__title">{{ route.title || '推荐路线' }}</strong>
            
          </div>
          <p class="route-option__meta">
            <span class="num">{{ durationText }}</span>
            <span>换乘 {{ transferText }} 次</span>
            <span>步行 {{ walkText }}</span>
          </p>
        </div>
      </article>

      <dl class="score-row">
        <div v-for="score in scores" :key="score.label" class="score-cell">
          <dt class="label">{{ score.label }}</dt>
          <dd class="num">
            <strong>{{ score.value }}</strong>
            <span>/ 5</span>
          </dd>
        </div>
      </dl>

      <section class="reason-block" aria-labelledby="route-reason-title">
        <header class="section-head">
          <span id="route-reason-title" class="label">推荐说明</span>
        </header>
        <p v-if="historyMessage" class="history-note" role="status">{{ historyMessage }}</p>
        <p v-if="personalizationText" class="personalization">{{ personalizationText }}</p>
        <p class="reason">{{ route.reason || '该路线根据预计到达时间、客流和出行体验综合计算得出。' }}</p>
      </section>

      <section class="route-feedback" aria-label="出行体验与收藏">
        <div class="route-feedback__row">
          <span class="label">本次出行体验</span>
          <div class="route-stars">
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
          <button class="btn btn--sm route-favorite" type="button" :disabled="favoriteLoading" @click="emit('favorite')">
            {{ favoriteLoading ? '处理中…' : '收藏路线 ☆' }}
          </button>
        </div>
        <p v-if="ratingMessage || favoriteMessage" class="route-feedback__message" role="status">
          {{ ratingMessage || favoriteMessage }}
        </p>
      </section>

      <button class="map-action" type="button" @click="emit('close')">
        <span>收起详情</span>
        <span aria-hidden="true">→</span>
      </button>
    </div>
  </article>
</template>

<script setup>
import { computed, ref } from 'vue'

const emit = defineEmits(['close', 'rate', 'favorite'])

const props = defineProps({
  route: {
    type: Object,
    required: true
  },
  rating: { type: Number, default: 0 },
  ratingMessage: { type: String, default: '' },
  favoriteMessage: { type: String, default: '' },
  favoriteLoading: { type: Boolean, default: false },
  embedded: { type: Boolean, default: false }
})

const hoverRating = ref(0)

const isEmpty = (value) => value === null || value === undefined || value === ''

const headerTitle = computed(() => props.route?.journeyTitle || props.route?.title || '推荐路线')
const headerSub = computed(() => (
  props.route?.journeyTitle
    ? (props.route?.title || '已选择路线')
    : '已选择路线'
))

const durationMinutes = computed(() => {
  const raw = props.route?.eta ?? props.route?.total_time_minutes
  if (isEmpty(raw)) return null
  const value = Number(raw)
  return Number.isFinite(value) ? value : null
})

const durationText = computed(() => {
  const value = durationMinutes.value
  if (value === null) return '— 分钟'
  return `${Number.isInteger(value) ? value.toFixed(0) : value.toFixed(1)} 分钟`
})

const transferText = computed(() => {
  const explicit = props.route?.transfer_count
  if (!isEmpty(explicit) && Number.isFinite(Number(explicit))) return String(Math.max(0, Math.round(Number(explicit))))
  const segments = props.route?.segments
  if (Array.isArray(segments) && segments.length) return String(Math.max(0, segments.length - 1))
  return '—'
})

const walkText = computed(() => {
  if (!isEmpty(props.route?.walk_time_minutes)) {
    const value = Number(props.route.walk_time_minutes)
    if (Number.isFinite(value)) return `${Math.round(value)} 分钟`
  }
  if (!isEmpty(props.route?.walking_distance_m)) {
    const meters = Number(props.route.walking_distance_m)
    if (Number.isFinite(meters)) return `${Math.round(meters)} m`
  }
  return '—'
})

const toFive = (value) => {
  if (isEmpty(value)) return '—'
  const number = Number(value)
  return Number.isFinite(number) ? Math.min(5, Math.max(0, number / 20)).toFixed(1) : '—'
}

const crowdOf = (route) => {
  const rate = route?.predicted_load?.predicted_load_rate
  if (!isEmpty(rate) && Number.isFinite(Number(rate))) {
    return Math.min(5, Math.max(0, Number(rate) * 5)).toFixed(1)
  }
  return {
    seats_available: '1.0',
    standing_available: '2.5',
    limited_standing: '3.8',
    overcrowded: '5.0',
    SEA: '1.0',
    SDA: '2.5',
    LSD: '3.8'
  }[route?.predicted_load?.predicted_load_level] || '—'
}

const scores = computed(() => {
  const route = props.route || {}
  const comfort = route.experience_score ?? route.score
  const reliability = route.reliability_score
    ?? (route.predicted_load?.confidence != null ? Number(route.predicted_load.confidence) * 100 : null)
  return [
    { label: '舒适', value: toFive(comfort) },
    { label: '拥挤', value: crowdOf(route) },
    { label: '可靠', value: toFive(reliability) }
  ]
})

const historyMessage = computed(() => String(props.route?.historySaveMessage || '').trim())

const personalizationText = computed(() => {
  const personalization = props.route?.personalization
  if (!personalization?.applied) return ''
  const reasons = Array.isArray(personalization.reasons)
    ? personalization.reasons.filter(Boolean)
    : []
  return reasons.length ? `个性化 · ${reasons.join('；')}` : '已应用个人历史偏好'
})
</script>

<style scoped>
.route-card {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-height: calc(100vh - var(--topbar-height, 64px) - 48px);
  overflow: hidden;
  border: 1px solid var(--line);
  background: var(--card);
  color: var(--ink);
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px;
  border-bottom: 1px solid var(--line);
}

.card-head__main {
  min-width: 0;
}

.card-title {
  margin: 9px 0 0;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.9px;
  line-height: 1.08;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.card-sub {
  margin-top: 7px;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.card-close {
  flex: 0 0 auto;
  padding: 1px 0;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.4;
  border-bottom: 1px solid transparent;
}

.card-close:hover {
  color: var(--ink);
  border-bottom-color: var(--ink);
}

.card-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 20px 20px;
  scrollbar-color: var(--line-strong) transparent;
}

.route-option {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr);
  gap: 12px;
  padding: 14px 0 16px;
  border-bottom: 1px solid var(--line-soft);
}

.route-index {
  padding-top: 3px;
  font-family: var(--font-mono);
  font-size: 9px;
  letter-spacing: 0.6px;
  color: var(--muted-2);
}

.route-option__main {
  min-width: 0;
}

.route-option__top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.route-option__title {
  min-width: 0;
  color: var(--ink);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: -0.2px;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

.route-option__status {
  flex: 0 0 auto;
  padding: 1px 6px;
  border: 1px solid var(--line-strong);
  color: var(--muted);
  font-size: 9px;
  letter-spacing: 0.4px;
  white-space: nowrap;
}

.route-option__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-top: 6px;
  color: var(--muted);
  font-size: 10.5px;
  line-height: 1.5;
}

.score-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin: 16px 0 0;
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
}

.score-cell {
  padding: 12px 0 11px;
}

.score-cell + .score-cell {
  padding-left: 14px;
  border-left: 1px solid var(--line-soft);
}

.score-cell dd {
  margin: 6px 0 0;
  color: var(--ink);
  line-height: 1;
}

.score-cell strong {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.6px;
}

.score-cell dd span {
  margin-left: 3px;
  color: var(--muted-2);
  font-size: 9px;
}

.reason-block {
  margin-top: 18px;
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.section-head .mono {
  flex: 0 0 auto;
  font-size: 8.5px;
  letter-spacing: 0.8px;
}

.history-note {
  margin-top: 9px;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.5;
}

.personalization {
  margin-top: 9px;
  padding-left: 9px;
  border-left: 1px solid var(--line-strong);
  color: var(--muted);
  font-size: 10.5px;
  line-height: 1.55;
}

.reason {
  margin-top: 9px;
  color: var(--ink);
  font-size: 11.5px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.map-action {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-height: 40px;
  margin-top: 20px;
  padding: 0 14px;
  border: 1px solid var(--ink);
  background: var(--ink);
  color: #f7f5ef;
  font-size: 11.5px;
  letter-spacing: 0.3px;
  text-align: left;
}

.map-action:hover {
  background: #242428;
}

.map-action span:last-child {
  font-size: 13px;
  line-height: 1;
}

.map-note {
  margin-top: 8px;
  color: var(--muted-2);
  font-size: 9px;
  line-height: 1.5;
}

@media (max-width: 520px) {
  .card-head {
    padding: 16px;
  }

  .card-body {
    padding: 14px 16px 16px;
  }

  .card-title {
    font-size: 24px;
  }
}

.route-feedback {
  display: grid;
  gap: 8px;
  padding: 14px 0 4px;
  border-top: 1px solid var(--line);
  margin-top: 14px;
}

.route-feedback__row {
  display: flex;
  align-items: center;
  gap: 10px;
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
}

.route-feedback__message {
  font-size: 9.5px;
  color: var(--muted);
}

</style>
