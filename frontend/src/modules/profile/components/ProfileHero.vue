<!--
  文件：src/modules/profile/components/ProfileHero.vue
  用途：展示个人中心顶部身份与出行偏好摘要。
  存放内容：头像、用户名称、角色、常用通勤和今日偏好。
  实现功能：建立页面首要信息层级，并向父组件发出刷新操作。
-->
<template>
  <section class="profile-hero">
    <div class="profile-identity">
      <div class="profile-avatar" aria-hidden="true">{{ avatarText }}</div>
      <div>
        <p class="profile-kicker">个人中心</p>
        <h1>{{ displayName }}</h1>
      </div>
    </div>
    <aside class="today-preference">
      <span>今日出行偏好</span>
      <strong>{{ labels[travelProfile?.effective_preference] || '加载中' }}</strong>
      <p>可在下方查看历史分析、调整偏好；AI 中的本轮明确要求优先。</p>
    </aside>
  </section>
</template>
<script setup>
defineProps({ displayName: { type: String, required: true }, avatarText: { type: String, required: true }, roleText: { type: String, required: true }, travelProfile: Object })
const labels = { balanced: '均衡', comfort: '舒适', fastest: '最快', less_walking: '少步行', less_transfer: '少换乘' }
</script>
