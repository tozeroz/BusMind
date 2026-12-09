<template>
  <div ref="messageArea" class="map-ai-messages" aria-live="polite" tabindex="0" aria-label="出行问答消息">
    <article v-for="message in messages" :key="message.id" :class="['mini-message', message.role]">
      <div v-if="message.domainLabel" class="answer-meta">{{ message.domainLabel }} <span v-if="message.stateLabel">· {{ message.stateLabel }}</span></div>
      <p>{{ message.content }}</p>
      <small v-if="message.sourceLabel">{{ message.sourceLabel }}</small>
      <div v-if="message.station && message.arrivalRows?.length" class="arrival-results">
        <b>{{ message.station }}</b>
        <p v-for="(row, index) in message.arrivalRows" :key="index">{{ row.service_no }} · 预计 {{ row.eta_minutes }} 分钟 <span v-if="row.visit_order">· 到访序 {{ row.visit_order }}</span></p>
      </div>
      <p v-if="message.location" class="answer-meta">{{ message.location }}</p>
      <p v-if="message.observedAt" class="answer-meta">数据时间：{{ formatTime(message.observedAt) }}</p>
      <p v-if="message.validUntil" class="answer-meta">预报有效至：{{ formatTime(message.validUntil) }}</p>
      <ul v-if="message.sources?.length" class="answer-sources">
        <li v-for="(source, index) in message.sources" :key="index">
          <a :href="source.url" target="_blank" rel="noopener noreferrer">{{ source.title }}</a>
          <span v-if="source.verified_on"> · 核验 {{ source.verified_on }}</span>
        </li>
      </ul>
    </article>
  </div>
</template>

<script setup>
import { nextTick, ref, watch } from 'vue'
const props = defineProps({ messages: { type: Array, default: () => [] } })
const messageArea = ref(null)
const formatTime = value => { const date = new Date(value); return Number.isNaN(date.valueOf()) ? value : date.toLocaleString('zh-CN', { timeZone: 'Asia/Singapore', hour12: false }) + '（新加坡）' }
watch(() => props.messages.map(m => m.content).join(''), async () => {
  await nextTick()
  if (messageArea.value) messageArea.value.scrollTop = messageArea.value.scrollHeight
})
</script>

<style scoped>
.map-ai-messages { overflow-y:auto; overflow-x:hidden; min-height:96px; scrollbar-width:none; }
.map-ai-messages::-webkit-scrollbar { display:none; }
.mini-message { min-width:0; overflow-wrap:anywhere; }
.mini-message p { white-space:pre-wrap; line-height:1.65; }
.answer-meta, small, .answer-sources { font-size:12px; line-height:1.5; }
.answer-meta { color:#bfd9e5; margin-bottom:6px; }
.answer-sources { padding-left:18px; margin:8px 0 0; }
a { color:#9edff0; text-decoration:underline; }
a:focus-visible { outline:2px solid #ffd09c; outline-offset:3px; }
.arrival-results { margin-top:8px; border-top:1px solid #ffffff30; padding-top:8px; }
</style>
