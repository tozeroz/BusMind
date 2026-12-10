<template>
  <form class="ai-composer" @submit.prevent="submit">
    <div class="ai-composer__field">
      <textarea
        ref="textarea"
        v-model="input"
        class="ai-composer__input"
        rows="1"
        maxlength="1000"
        placeholder="继续提问，例如「带伞吗？」"
        aria-label="向 AI 出行助手提问"
        @input="resize"
        @keydown.enter.exact="handleEnter"
      ></textarea>
      <button
        class="ai-composer__send"
        type="submit"
        :disabled="loading || !input.trim()"
        aria-label="发送"
        title="发送"
      >→</button>
    </div>
    <p class="ai-composer__hint">ENTER 发送 · SHIFT+ENTER 换行</p>
  </form>
</template>

<script setup>
import { nextTick, ref, watch } from 'vue'

const props = defineProps({
  loading: { type: Boolean, default: false },
  seed: { type: String, default: '' },
  seedKey: { type: Number, default: 0 }
})
const emit = defineEmits(['send'])

const input = ref('')
const textarea = ref(null)

const resize = () => {
  const element = textarea.value
  if (!element) return
  element.style.height = 'auto'
  element.style.height = `${Math.min(element.scrollHeight, 88)}px`
}

const submit = () => {
  const text = input.value.trim()
  if (!text || props.loading) return
  emit('send', text)
  input.value = ''
  nextTick(resize)
}

const handleEnter = (event) => {
  if (event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  submit()
}

watch(
  () => props.seedKey,
  async () => {
    if (!props.seed) return
    input.value = props.seed
    await nextTick()
    resize()
    const element = textarea.value
    if (element) {
      element.focus()
      element.setSelectionRange(element.value.length, element.value.length)
    }
  }
)
</script>

<style scoped>
.ai-composer {
  flex: 0 0 auto;
  padding-top: 18px;
  border-top: 1px solid var(--line, rgba(13, 13, 14, 0.12));
}

.ai-composer__field {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  border-bottom: 1px solid var(--line-strong, rgba(13, 13, 14, 0.28));
}

.ai-composer__input {
  flex: 1 1 auto;
  min-width: 0;
  min-height: 22px;
  max-height: 88px;
  padding: 2px 0 8px;
  color: var(--ink, #0d0d0e);
  background: transparent;
  border: 0;
  border-radius: 0;
  outline: none;
  font-family: inherit;
  font-size: 12px;
  line-height: 1.6;
  resize: none;
  overflow-y: auto;
  scrollbar-width: thin;
}

.ai-composer__input::placeholder {
  color: var(--muted-2, #a8a8ab);
}

.ai-composer__input:focus-visible {
  outline: none;
}

.ai-composer__send {
  flex: 0 0 auto;
  width: 22px;
  padding: 0 0 8px;
  color: var(--ink, #0d0d0e);
  background: none;
  border: 0;
  border-radius: 0;
  font-family: var(--font-sans, Arial, sans-serif);
  font-size: 14px;
  line-height: 1.2;
  text-align: right;
  cursor: pointer;
  transition: opacity 0.15s ease, transform 0.15s ease;
}

.ai-composer__send:hover:not(:disabled) {
  transform: translateX(2px);
}

.ai-composer__send:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.ai-composer__send:focus-visible {
  outline: 1px solid var(--ink, #0d0d0e);
  outline-offset: 3px;
}

.ai-composer__hint {
  margin-top: 8px;
  color: var(--muted-2, #7a7a7d);
  font-family: var(--font-mono, Consolas, "Courier New", monospace);
  font-size: 8px;
  letter-spacing: 1px;
  line-height: 1.4;
}

@media (prefers-reduced-motion: reduce) {
  .ai-composer__send:hover:not(:disabled) {
    transform: none;
  }
}
</style>
