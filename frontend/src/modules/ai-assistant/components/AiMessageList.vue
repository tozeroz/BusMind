<template>
  <div ref="messageArea" class="ai-messages" aria-live="polite" tabindex="0" aria-label="AI 出行助手消息">
    <article
      v-for="(message, index) in messages"
      :key="message.id || index"
      class="ai-message"
      :class="[`ai-message--${message.role}`, { 'ai-message--error': message.role === 'error' }]"
    >
      <span v-if="message.role !== 'error'" class="ai-message__prefix" aria-hidden="true">{{ message.role === 'user' ? 'Q' : 'A' }}</span>
      <span v-else class="ai-message__prefix ai-message__prefix--error" aria-hidden="true">!</span>

      <div class="ai-message__body">
        <div v-if="isPendingReply(index)" class="ai-message__pending" role="status" aria-label="助手正在整理回答">
          <i class="ai-message__dot"></i>
          <i class="ai-message__dot"></i>
          <i class="ai-message__dot"></i>
        </div>

        <div v-else-if="message.role === 'error'" class="ai-message__error">
          <p class="ai-message__error-label">请求失败 / ERROR</p>
          <p class="ai-message__error-text">{{ message.content }}</p>
          <button class="ai-message__retry" type="button" @click="$emit('retry')">重试 →</button>
        </div>

        <template v-else>
          <p class="ai-message__text">{{ message.content }}</p>

          <div v-if="route && isLastAssistant(index)" class="ai-message__route">
            <AiRouteCard
              :route="route"
              @map="$emit('map', $event)"
              @explain="$emit('explain')"
              @next="$emit('next')"
            />
          </div>
        </template>
      </div>
    </article>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import AiRouteCard from './AiRouteCard.vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  route: { type: Object, default: null }
})
defineEmits(['map', 'explain', 'next', 'retry'])

const messageArea = ref(null)

const lastAssistantIndex = computed(() => {
  for (let index = props.messages.length - 1; index >= 0; index -= 1) {
    if (props.messages[index].role === 'assistant') return index
  }
  return -1
})

const isLastAssistant = (index) => index === lastAssistantIndex.value

const isPendingReply = (index) => (
  props.loading
  && index === props.messages.length - 1
  && props.messages[index].role === 'assistant'
)

const scrollToLatest = async () => {
  await nextTick()
  if (messageArea.value) messageArea.value.scrollTop = messageArea.value.scrollHeight
}

watch(
  () => [props.messages.map((message) => `${message.id}:${message.content}`).join('|'), props.loading],
  scrollToLatest,
  { immediate: true }
)
</script>

<style scoped>
.ai-messages {
  flex: 1 1 auto;
  min-height: 0;
  padding: 24px 0 20px;
  overflow-x: hidden;
  overflow-y: auto;
  outline: none;
  scrollbar-width: thin;
  scrollbar-color: var(--line-strong, rgba(13, 13, 14, 0.28)) transparent;
}

.ai-messages:focus-visible {
  outline: 1px solid var(--line-strong, rgba(13, 13, 14, 0.28));
  outline-offset: -1px;
}

.ai-message {
  display: grid;
  grid-template-columns: 18px minmax(0, 1fr);
  column-gap: 0;
  margin-bottom: 16px;
}

.ai-message:last-child {
  margin-bottom: 0;
}

.ai-message__prefix {
  padding-top: 2px;
  color: var(--muted-2, #7a7a7d);
  font-family: var(--font-mono, Consolas, "Courier New", monospace);
  font-size: 9px;
  font-weight: 400;
  line-height: 1.5;
  letter-spacing: 1px;
  user-select: none;
}

.ai-message__prefix--error {
  color: var(--error, #8c2f2f);
}

.ai-message__body {
  min-width: 0;
}

.ai-message__text {
  color: var(--ink, #101012);
  font-size: 13px;
  line-height: 1.7;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.ai-message--user .ai-message__text {
  color: var(--ink, #0d0d0e);
}

.ai-message__pending {
  display: flex;
  align-items: center;
  gap: 5px;
  min-height: 22px;
}

.ai-message__dot {
  width: 4px;
  height: 4px;
  background: var(--ink, #0d0d0e);
  opacity: 0.28;
  animation: ai-dot-pulse 1.1s infinite ease-in-out;
}

.ai-message__dot:nth-child(2) {
  animation-delay: 0.16s;
}

.ai-message__dot:nth-child(3) {
  animation-delay: 0.32s;
}

@keyframes ai-dot-pulse {
  0%, 80%, 100% { opacity: 0.2; }
  40% { opacity: 0.85; }
}

@media (prefers-reduced-motion: reduce) {
  .ai-message__dot {
    animation: none;
    opacity: 0.5;
  }
}

.ai-message__error {
  padding: 12px 14px;
  background: var(--paper-deep, #eae7de);
}

.ai-message__error-label {
  color: var(--error, #8c2f2f);
  font-family: var(--font-mono, Consolas, monospace);
  font-size: 8.5px;
  letter-spacing: 1.2px;
  line-height: 1.4;
}

.ai-message__error-text {
  margin-top: 6px;
  color: var(--ink-soft, #1c1c1f);
  font-size: 12px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.ai-message__retry {
  margin-top: 10px;
  padding: 0;
  color: var(--ink, #0d0d0e);
  background: none;
  border: 0;
  border-radius: 0;
  font-size: 11px;
  line-height: 1.4;
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
}

.ai-message__retry:hover {
  color: var(--error, #8c2f2f);
}

.ai-message__retry:focus-visible {
  outline: 1px solid var(--ink, #0d0d0e);
  outline-offset: 3px;
}

.ai-message__route {
  margin-top: 12px;
}
</style>
