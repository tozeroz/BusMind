<!--
  文件：src/modules/admin/components/AdminConfirm.vue
  用途：管理端二次确认弹层。
  存放内容：标题、说明、取消/确认按钮。
  实现功能：替代浏览器原生 confirm，保持纸面视觉并统一危险操作确认。
-->
<template>
  <Teleport to="body">
    <div class="admin-confirm-layer" @mousedown.self="$emit('cancel')">
      <section class="admin-confirm" role="alertdialog" aria-modal="true" :aria-label="title">
        <p class="label">{{ eyebrow }}</p>
        <h3 class="admin-confirm__title">{{ title }}</h3>
        <p class="admin-confirm__text">{{ message }}</p>
        <div class="admin-confirm__actions">
          <button class="btn" type="button" @click="$emit('cancel')">取消</button>
          <button class="btn btn--primary" type="button" :disabled="busy" @click="$emit('confirm')">
            {{ busy ? '处理中…' : confirmText }}
          </button>
        </div>
      </section>
    </div>
  </Teleport>
</template>

<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

defineProps({
  title: { type: String, required: true },
  message: { type: String, default: '' },
  eyebrow: { type: String, default: '确认操作 / CONFIRM' },
  confirmText: { type: String, default: '确认删除' },
  busy: { type: Boolean, default: false }
})

const emit = defineEmits(['confirm', 'cancel'])

function onKeydown(event) {
  if (event.key === 'Escape') emit('cancel')
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<style scoped>
.admin-confirm-layer {
  position: fixed;
  inset: 0;
  z-index: 160;
  display: grid;
  place-items: center;
  padding: 24px;
  background: rgba(13, 13, 14, 0.32);
}

.admin-confirm {
  width: 100%;
  max-width: 420px;
  background: var(--card);
  border: 1px solid var(--line-strong);
  padding: 24px;
}

.admin-confirm__title {
  margin-top: 10px;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.5px;
}

.admin-confirm__text {
  margin-top: 10px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--muted);
}

.admin-confirm__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 22px;
}
</style>
