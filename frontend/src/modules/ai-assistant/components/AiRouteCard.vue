<template>
  <div class="ai-route-result">
    <div>
      <p class="eyebrow">&#x5173;&#x8054;&#x8DEF;&#x7EBF;</p>
      <h4>{{ route.title }}</h4>
    </div>
    <div class="recommend-meta compact-meta">
      <span>{{ route.eta }} &#x5206;&#x949F;</span>
      <span>{{ route.load }}</span>
      <span>{{ route.score }} &#x5206;</span>
    </div>
    <div class="ai-route-actions">
      <p class="personalization-note">{{ route.personalization?.applied ? route.personalization.reasons.join('；') : '本次未应用个人偏好加分' }}</p>
      <button class="primary-button" type="button" @click="$emit('map', route)">选择并查看地图</button>
      <button class="ghost-button" type="button" @click="$emit('explain')">&#x4E3A;&#x4EC0;&#x4E48;&#x63A8;&#x8350;</button>
      <button class="ghost-button" type="button" @click="$emit('next')">&#x6362;&#x4E00;&#x6761;</button>
    </div>
  </div>
</template>

<script setup>
defineProps({ route: { type: Object, required: true } })
defineEmits(['map', 'explain', 'next'])
</script>

<style scoped>
.ai-route-result { grid-template-columns:1fr; }.ai-route-actions { display:grid; grid-template-columns:1fr 1fr; gap:7px; }.ai-route-actions .primary-button { grid-row:auto; grid-column:1/-1; }.ai-route-actions button { min-height:32px; padding:0 9px; font-size:11px; }
.personalization-note{grid-column:1/-1;font-size:12px;line-height:1.6;margin:4px 0}.ai-route-actions button{min-height:44px;font-size:12px}
</style>

