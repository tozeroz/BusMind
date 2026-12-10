<template>
  <section class="ai-panel" aria-label="AI 出行助手">
    <header class="ai-panel__header">
      <p class="ai-panel__title">AI 助手 / ASSISTANT</p>
      <div class="ai-panel__header-actions">
        <button class="ai-panel__new-chat" type="button" :disabled="viewLoading" @click="$emit('new-chat')">新对话</button>
        <button class="ai-panel__close" type="button" @click="$emit('close')">关闭</button>
      </div>
    </header>

    <AiMessageList
      :messages="viewMessages"
      :loading="viewLoading"
      :route="viewRoute"
      @map="$emit('map', $event)"
      @explain="$emit('explain')"
      @next="$emit('next')"
      @retry="retryLastQuestion"
    />

    <section v-if="showMissingFields" class="ai-missing" aria-label="需要补充的信息">
      <p class="ai-panel__label">需要补充 / MISSING</p>
      <p class="ai-missing__hint">还缺少{{ missingFieldText }}，补全后我再给出路线。</p>
      <div class="ai-missing__actions">
        <button
          v-for="field in viewMissingFields"
          :key="field"
          type="button"
          class="ai-missing__fill"
          @click="fillMissingField(field)"
        >补充{{ fieldLabel(field) }} →</button>
      </div>
    </section>

    <section class="ai-sources" aria-label="引用数据">
      <p class="ai-panel__label">引用数据 / SOURCES</p>
      <ul class="ai-sources__list">
        <li v-for="source in sourceRows" :key="source.name" class="ai-sources__row">
          <i class="ai-sources__mark" aria-hidden="true"></i>
          <span class="ai-sources__name">{{ source.name }}</span>
          <span class="ai-sources__meta">{{ source.meta }}</span>
        </li>
      </ul>
    </section>

    <section class="ai-followups" aria-label="追问建议">
      <p class="ai-panel__label">可以继续问</p>
      <div class="ai-followups__chips">
        <button
          v-for="item in followUps"
          :key="item.label"
          type="button"
          class="ai-followups__chip"
          :disabled="viewLoading"
          @click="$emit('send', item.question)"
        >{{ item.label }}</button>
      </div>
    </section>

    <AiComposer
      :loading="viewLoading"
      :seed="composerSeed"
      :seed-key="composerSeedKey"
      @send="$emit('send', $event)"
    />

    <p class="ai-panel__context">上下文：站点实时到站 · 天气 · 客流预测</p>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import AiComposer from './AiComposer.vue'
import AiMessageList from './AiMessageList.vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  route: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  status: { type: String, default: 'idle' },
  missingFields: { type: Array, default: () => [] },
  conversationId: { type: String, default: '' }
})
const emit = defineEmits(['close', 'new-chat', 'send', 'map', 'explain', 'next'])

/* TEMP PREVIEW START */
const previewKey = new URLSearchParams(window.location.search).get('aiPreview')
const previewRoute = {
  route_id: '75009-62129',
  line_ids: [857, 854],
  title: '857 → 854',
  total_time_minutes: 28,
  transfer_count: 1,
  walk_distance_meters: 380,
  experience_score: 84,
  comfort_score: 84,
  reliability_score: 90,
  load: '18:00 后 +40%',
  predicted_load: { load_score: 58, predicted_load_level: 'standing_available' },
  boarding_station: { station_name: 'Yishun Stn', station_code: '75009' },
  alighting_station: { station_name: 'Orchard', station_code: '62129' }
}
const previewCatalog = {
  full: {
    route: previewRoute,
    messages: [
      { id: 1, role: 'user', content: '从 Yishun 到 Orchard 怎么走最舒服？' },
      { id: 2, role: 'assistant', content: '推荐 75009 → 62129，1 次换乘，\n全程 28 分钟，步行 380 m，\n舒适度 4.2，18:00 后客流上升。', station: 'Yishun Stn (75009)', observedAt: '2026-12-10T23:12:00+08:00', stateLabel: '天气 · 26.6°C 多云' },
      { id: 3, role: 'user', content: '18 点以后会不会很挤？' },
      { id: 4, role: 'assistant', content: '会。18:00–19:30 Yishun 站客流约上升\n40%，建议 17:30 前出发，或改乘 857\n在 Sembawang 换乘，拥挤度低一档。' }
    ]
  },
  loading: {
    route: null,
    loading: true,
    messages: [
      { id: 1, role: 'user', content: '从 Yishun 到 Orchard 怎么走最舒服？' },
      { id: 2, role: 'assistant', content: '正在整理行程证据...' }
    ]
  },
  error: {
    route: null,
    messages: [
      { id: 1, role: 'user', content: '从 Yishun 到 Orchard 怎么走最舒服？' },
      { id: 2, role: 'error', content: '后端 AI 接口暂不可用，请确认后端已启动。' }
    ]
  },
  missing: {
    route: null,
    status: 'needs_clarification',
    missingFields: ['start_station_id', 'end_station_id'],
    messages: [
      { id: 1, role: 'assistant', content: '请告诉我起点和终点，我再给出路线建议。' }
    ]
  }
}
const preview = previewKey ? previewCatalog[previewKey] || null : null
const viewMessages = computed(() => preview?.messages ?? props.messages)
const viewRoute = computed(() => preview?.route ?? props.route)
const viewLoading = computed(() => preview?.loading ?? props.loading)
const viewStatus = computed(() => preview?.status ?? props.status)
const viewMissingFields = computed(() => preview?.missingFields ?? props.missingFields)
/* TEMP PREVIEW END */

const followUps = [
  { label: '少换乘', question: '换一条少换乘的路线' },
  { label: '最快', question: '换一条最快的路线' },
  { label: '最舒适', question: '换一条最舒适的路线' },
  { label: '避开拥挤', question: '换一条避开拥挤的路线，不太挤' }
]

const composerSeed = ref('')
const composerSeedKey = ref(0)

const fieldLabel = (field) => ({
  start_station_id: '起点',
  end_station_id: '终点',
  arrival_stop: '候车站点',
  weather_location: '天气位置',
  faq_topic: '具体问题',
  route_id: '路线',
  'context.items': '路线上文'
})[field] || field

const showMissingFields = computed(() => viewStatus.value === 'needs_clarification' && viewMissingFields.value.length > 0)

const missingFieldText = computed(() => viewMissingFields.value.map(fieldLabel).join('、'))

const latestAssistant = computed(() => {
  const assistants = viewMessages.value.filter((message) => message.role === 'assistant' || message.role === 'error')
  const withMetadata = [...assistants].reverse().find((message) => (
    message.station || message.stateLabel || message.sources?.length
  ))
  return withMetadata || assistants[assistants.length - 1] || null
})

const formatClock = (value) => {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.valueOf())) return String(value)
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Singapore',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false
  }).format(date)
}

const shortStation = (value) => String(value || '').replace(/\s*[（(].*$/, '').trim()

const sourceRows = computed(() => {
  const message = latestAssistant.value
  const rows = []

  if (message?.station) {
    rows.push({
      name: `${shortStation(message.station)} · 实时到站`,
      meta: formatClock(message.observedAt) || '实时'
    })
  } else {
    rows.push({ name: '站点实时到站', meta: '实时' })
  }

  if (message?.stateLabel?.includes('天气')) {
    rows.push({
      name: `NEA 天气 · ${message.stateLabel.replace(/^天气\s*·\s*/, '') || '实时'}`,
      meta: formatClock(message.observedAt) || '实时'
    })
  } else {
    rows.push({ name: 'NEA 天气 · 实时', meta: '上下文' })
  }

  if (viewRoute.value) {
    rows.push({ name: `客流预测 · ${viewRoute.value.load || '近 7 天'}`, meta: '近 7 天' })
  } else if (message?.sources?.length) {
    const source = message.sources[0]
    rows.push({ name: source.title, meta: source.verified_on || '官方' })
  } else {
    rows.push({ name: '客流预测', meta: '近 7 天' })
  }

  return rows
})

const retryLastQuestion = () => {
  const lastUser = [...viewMessages.value].reverse().find((message) => message.role === 'user')
  if (lastUser?.content) emit('send', lastUser.content)
}

const missingSeed = (field) => ({
  start_station_id: '我的起点是 ',
  end_station_id: '我的终点是 ',
  arrival_stop: '我的候车站点是 ',
  weather_location: '我的位置是 ',
  faq_topic: '我想问 '
})[field] || `${fieldLabel(field)}：`

const fillMissingField = (field) => {
  composerSeed.value = missingSeed(field)
  composerSeedKey.value += 1
}
</script>

<style scoped>
.ai-panel {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  min-height: 0;
  padding: 0 24px;
  overflow: hidden;
  color: var(--ink, #0d0d0e);
  background: var(--card, #fbfaf7);
  border: 1px solid var(--line, rgba(13, 13, 14, 0.12));
  border-radius: 0;
  font-family: var(--font-sans, "Inter", "Helvetica Neue", Arial, "Microsoft YaHei", sans-serif);
  font-size: 13px;
  line-height: 1.7;
}

.ai-panel__header {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 24px 0 12px;
  border-bottom: 1px solid var(--line, rgba(13, 13, 14, 0.12));
}

.ai-panel__title {
  min-width: 0;
  color: var(--muted, #6b6b6e);
  font-size: 9px;
  letter-spacing: 2px;
  line-height: 1.4;
  white-space: nowrap;
}

.ai-panel__header-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 14px;
}

.ai-panel__new-chat,
.ai-panel__close {
  padding: 0;
  color: var(--muted-2, #7a7a7d);
  background: none;
  border: 0;
  border-radius: 0;
  font-family: inherit;
  cursor: pointer;
  transition: color 0.15s ease;
}

.ai-panel__new-chat {
  font-family: var(--font-mono, Consolas, monospace);
  font-size: 9px;
  letter-spacing: 0.6px;
}

.ai-panel__close {
  font-size: 12px;
}

.ai-panel__new-chat:hover,
.ai-panel__close:hover {
  color: var(--ink, #0d0d0e);
}

.ai-panel__new-chat:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.ai-panel__new-chat:focus-visible,
.ai-panel__close:focus-visible,
.ai-missing__fill:focus-visible,
.ai-followups__chip:focus-visible {
  outline: 1px solid var(--ink, #0d0d0e);
  outline-offset: 2px;
}

.ai-panel__label {
  color: var(--muted, #5f5f63);
  font-size: 9px;
  letter-spacing: 1.6px;
  line-height: 1.4;
}

.ai-missing {
  flex: 0 0 auto;
  padding: 14px 0 16px;
  border-top: 1px solid var(--line, rgba(13, 13, 14, 0.12));
}

.ai-missing__hint {
  margin-top: 6px;
  color: var(--muted, #6b6b6e);
  font-size: 11px;
  line-height: 1.6;
}

.ai-missing__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.ai-missing__fill {
  min-height: 28px;
  padding: 0 12px;
  color: var(--ink, #0d0d0e);
  background: var(--card-plain, #fff);
  border: 1px solid var(--line-strong, rgba(13, 13, 14, 0.28));
  border-radius: 0;
  font-size: 11px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.ai-missing__fill:hover {
  color: var(--card, #fbfaf7);
  background: var(--ink, #0d0d0e);
  border-color: var(--ink, #0d0d0e);
}

.ai-sources {
  flex: 0 0 auto;
  padding: 16px 0 12px;
  border-top: 1px solid var(--line, rgba(13, 13, 14, 0.12));
}

.ai-sources__list {
  margin: 8px 0 0;
}

.ai-sources__row {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 30px;
  color: var(--ink, #101012);
  font-size: 10.5px;
  line-height: 1.4;
}

.ai-sources__row:nth-child(2) {
  color: var(--ink-soft, #1c1c1f);
}

.ai-sources__mark {
  flex: 0 0 auto;
  width: 6px;
  height: 6px;
  background: var(--ink, #0d0d0e);
  opacity: 0.9;
}

.ai-sources__row:nth-child(2) .ai-sources__mark {
  opacity: 0.6;
}

.ai-sources__row:nth-child(3) .ai-sources__mark {
  opacity: 0.4;
}

.ai-sources__name {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-sources__meta {
  flex: 0 0 auto;
  color: var(--muted-2, #7a7a7d);
  font-size: 9px;
  letter-spacing: 0.2px;
  white-space: nowrap;
}

.ai-followups {
  flex: 0 0 auto;
  padding: 16px 0 12px;
  border-top: 1px solid var(--line, rgba(13, 13, 14, 0.12));
}

.ai-followups__chips {
  display: flex;
  gap: 6px;
  margin-top: 10px;
}

.ai-followups__chip {
  flex: 1 1 0;
  min-width: 0;
  height: 28px;
  padding: 0 6px;
  color: var(--ink, #101012);
  background: var(--card-plain, #fff);
  border: 1px solid var(--line-strong, rgba(13, 13, 14, 0.15));
  border-radius: 0;
  font-size: 10px;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}

.ai-followups__chip:hover {
  border-color: var(--ink, #0d0d0e);
}

.ai-followups__chip:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.ai-panel__context {
  flex: 0 0 auto;
  padding: 10px 0 12px;
  color: var(--muted-2, #7a7a7d);
  font-size: 9px;
  line-height: 1.4;
  letter-spacing: 0.1px;
}

</style>
