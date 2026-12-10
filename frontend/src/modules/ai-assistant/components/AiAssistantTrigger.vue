<template>
  <button
    class="ai-floating-button"
    type="button"
    title="AI 出行助手"
    aria-label="打开 AI 出行助手"
    @mousedown.stop="$emit('drag-start', $event)"
    @click="$emit('toggle')"
  >
    <span class="ai-floating-button__main">AI</span>
    <span class="ai-floating-button__sub">ASK</span>
  </button>
</template>

<script setup>
defineEmits(['drag-start', 'toggle'])
</script>

<style scoped>
.ai-floating-button {
  position: fixed;
  z-index: 55;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  padding: 0;
  color: var(--card, #fbfaf7);
  background: var(--ink, #0d0d0e);
  border: 0;
  border-radius: 0;
  font-family: var(--font-mono, Consolas, "Courier New", monospace);
  line-height: 1;
  cursor: grab;
  user-select: none;
  -webkit-user-select: none;
  touch-action: none;
  transition: opacity 0.15s ease;
}

.ai-floating-button:hover {
  opacity: 0.86;
}

/* The host page may inject its own "ASK" line; keep a single label. */
.ai-floating-button::after {
  content: none !important;
  display: none !important;
}

.ai-floating-button:active {
  cursor: grabbing;
}

.ai-floating-button:focus-visible {
  outline: 2px solid var(--ink, #0d0d0e);
  outline-offset: 3px;
}

.ai-floating-button__main {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 1px;
}

.ai-floating-button__sub {
  margin-top: 5px;
  font-size: 8px;
  font-weight: 400;
  letter-spacing: 1.8px;
  opacity: 0.55;
}

@media (prefers-reduced-motion: reduce) {
  .ai-floating-button {
    transition: none;
  }
}
</style>
