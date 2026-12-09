<template>
  <section class="map-ai-card">
    <div class="section-title ai-panel-header">
      <div>
        <p class="eyebrow">AI &#x51FA;&#x884C;&#x52A9;&#x624B;</p>
        <h3>&#x8DEF;&#x7EBF;&#x5EFA;&#x8BAE;</h3>
        <small v-if="conversationId">&#x4F1A;&#x8BDD; {{ conversationId.slice(0, 8) }}</small>
      </div>
      <div class="ai-panel-actions">
        <button class="ghost-button compact-ghost" type="button" :disabled="loading" @click="$emit('new-chat')">&#x65B0;&#x5EFA;&#x5BF9;&#x8BDD;</button>
        <button class="ghost-button compact-ghost" type="button" @click="$emit('close')">&#x5173;&#x95ED;</button>
      </div>
    </div>

    <AiMessageList :messages="messages" />

    <div v-if="status === 'needs_clarification' && missingFields.length" class="ai-missing-fields">
      <span>&#x5F85;&#x8865;&#x5145;</span>
      <b v-for="field in missingFields" :key="field">{{ fieldLabel(field) }}</b>
    </div>

    <AiRouteCard
      v-if="route"
      :route="route"
      @map="$emit('map', $event)"
      @explain="$emit('explain')"
      @next="$emit('next')"
    />

    <AiComposer :loading="loading" @send="$emit('send', $event)" />

    <div v-if="showFeedback" class="ai-feedback">
      <template v-if="!feedbackSent">
        <span>这次回答有帮助吗？</span>
        <button type="button" @click="sendFeedback(true)">👍 有帮助</button>
        <button type="button" @click="sendFeedback(false)">👎 没帮助</button>
      </template>
      <span v-else class="ai-feedback-thanks">已记录，谢谢反馈</span>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import AiComposer from './AiComposer.vue'
import AiMessageList from './AiMessageList.vue'
import AiRouteCard from './AiRouteCard.vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  route: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  status: { type: String, default: 'idle' },
  missingFields: { type: Array, default: () => [] },
  conversationId: { type: String, default: '' }
})
const emit = defineEmits(['close', 'new-chat', 'send', 'map', 'explain', 'next', 'feedback'])

const feedbackSent = ref(false)
const showFeedback = computed(
  () => !props.loading && props.messages.length > 1 && ['completed', 'degraded'].includes(props.status)
)

watch(
  () => props.messages.length,
  () => { feedbackSent.value = false }
)

const sendFeedback = (helpful) => {
  feedbackSent.value = true
  emit('feedback', helpful)
}

const fieldLabel = (field) => ({
  start_station_id: '\u8d77\u70b9',
  end_station_id: '\u7ec8\u70b9',
  route_id: '\u8def\u7ebf',
  'context.items': '\u8def\u7ebf\u4e0a\u4e0b\u6587'
})[field] || field
</script>

<style scoped>
.map-ai-card { grid-template-rows:auto minmax(96px,1fr) auto auto auto; }
.ai-panel-header small { display:block; margin-top:4px; color:rgba(255,255,255,.72); font-size:12px; }
.ai-panel-actions { display:flex; gap:6px; }
.ai-panel-actions button { min-height:36px; padding:0 12px; font-size:12px; }
.ai-missing-fields { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin-top:8px; color:rgba(255,255,255,.78); font-size:12px; }
.ai-missing-fields b { border-radius:999px; padding:6px 10px; color:#17334a; background:#ffd09c; }
.ai-feedback { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin-top:8px; color:rgba(255,255,255,.78); font-size:12px; }
.ai-feedback button { min-height:32px; padding:0 10px; border:1px solid rgba(255,255,255,.3); border-radius:999px; color:#fff; background:rgba(255,255,255,.12); font-size:12px; cursor:pointer; }
.ai-feedback button:hover { background:rgba(255,255,255,.2); }
.ai-feedback-thanks { color:rgba(255,209,156,.92); }
</style>

