<template>
  <div class="map-ai-messages" aria-live="polite">
    <article v-for="message in messages" :key="message.id" :class="['mini-message', message.role]">
      <div
        v-if="message.role === 'assistant'"
        class="md-body"
        v-html="renderAssistantMarkdown(message.content)"
      ></div>
      <p v-else>{{ message.content }}</p>
    </article>
  </div>
</template>

<script setup>
import { renderAssistantMarkdown } from '../utils/assistantMarkdown'

defineProps({ messages: { type: Array, default: () => [] } })
</script>

<style scoped>
.md-body :deep(p) { margin: 0 0 6px; }
.md-body :deep(p:last-child) { margin-bottom: 0; }
.md-body :deep(ul), .md-body :deep(ol) { margin: 4px 0 6px; padding-left: 18px; }
.md-body :deep(li) { margin: 2px 0; }
.md-body :deep(code) { padding: 1px 4px; border-radius: 4px; background: rgba(0, 0, 0, .24); font-size: 12px; }
.md-body :deep(.md-table) { margin: 6px 0; overflow-x: auto; }
.md-body :deep(table) { width: 100%; border-collapse: collapse; font-size: 12px; }
.md-body :deep(th), .md-body :deep(td) { border: 1px solid rgba(255, 255, 255, .28); padding: 4px 6px; text-align: left; white-space: nowrap; }
</style>
