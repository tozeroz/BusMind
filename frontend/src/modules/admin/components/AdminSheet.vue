<!--
  文件：src/modules/admin/components/AdminSheet.vue
  用途：管理端纸面侧栏弹层。
  存放内容：遮罩、右侧抽屉、标题、关闭按钮、正文与底部操作区。
  实现功能：为线路/站点/车辆表单提供统一的无圆角、无阴影纸面容器。
-->
<template>
  <Teleport to="body">
    <div class="admin-sheet-layer" @mousedown.self="$emit('close')">
      <section
        class="admin-sheet"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
        :style="{ width }"
      >
        <header class="admin-sheet__head">
          <div>
            <p class="label">{{ eyebrow }}</p>
            <h2 class="admin-sheet__title">{{ title }}</h2>
          </div>
          <button class="admin-sheet__close" type="button" aria-label="关闭" @click="$emit('close')">
            ×
          </button>
        </header>

        <div class="admin-sheet__body">
          <slot />
        </div>

        <footer v-if="$slots.footer" class="admin-sheet__foot">
          <slot name="footer" />
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

defineProps({
  title: { type: String, required: true },
  eyebrow: { type: String, default: '管理端 / ADMIN' },
  width: { type: String, default: '520px' }
})

const emit = defineEmits(['close'])

function onKeydown(event) {
  if (event.key === 'Escape') emit('close')
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<style scoped>
.admin-sheet-layer {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  justify-content: flex-end;
  background: rgba(13, 13, 14, 0.28);
}

.admin-sheet {
  display: flex;
  flex-direction: column;
  max-width: 94vw;
  height: 100vh;
  background: var(--card);
  border-left: 1px solid var(--line-strong);
}

.admin-sheet__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 26px 24px 18px;
  border-bottom: 1px solid var(--line);
}

.admin-sheet__title {
  margin-top: 8px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.8px;
  line-height: 1.1;
}

.admin-sheet__close {
  width: 28px;
  height: 28px;
  color: var(--muted);
  font-size: 20px;
  line-height: 1;
}

.admin-sheet__close:hover {
  color: var(--ink);
}

.admin-sheet__body {
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  padding: 24px;
}

.admin-sheet__foot {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  padding: 16px 24px;
  border-top: 1px solid var(--line);
}

@media (max-width: 720px) {
  .admin-sheet {
    width: 100% !important;
    max-width: 100vw;
  }

  .admin-sheet__body {
    padding: 20px;
  }
}
</style>
