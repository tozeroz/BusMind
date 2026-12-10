<!--
  文件：src/modules/admin/components/AdminFeedback.vue
  用途：管理端统一的操作反馈条。
  存放内容：成功/失败小字提示与淡入淡出过渡。
  实现功能：3 秒后由 composable 清空文案，避免遮挡界面。
-->
<template>
  <Transition name="fade">
    <p v-if="feedback.text" :class="['admin-feedback', `is-${feedback.tone}`]" role="status">
      {{ feedback.text }}
    </p>
  </Transition>
</template>

<script setup>
defineProps({
  feedback: { type: Object, required: true }
})
</script>

<style scoped>
.admin-feedback {
  position: fixed;
  right: 24px;
  bottom: 22px;
  z-index: 150;
  max-width: 460px;
  margin: 0;
  padding: 9px 12px;
  background: var(--card);
  border: 1px solid var(--line-strong);
  color: var(--ink);
  font-size: 11px;
  line-height: 1.45;
}

.admin-feedback.is-error {
  border-color: var(--error);
  color: var(--error);
}

.admin-feedback.is-ok {
  color: var(--muted);
}
</style>
