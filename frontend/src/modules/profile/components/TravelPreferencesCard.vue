<template>
  <section class="profile-card travel-preferences" aria-labelledby="travel-preference-heading">
    <header class="profile-card-header"><div><p>根据实际选择分析</p><h2 id="travel-preference-heading">我的出行偏好</h2></div></header>
    <template v-if="profile">
      <p>当前：<strong>{{ labels[profile.effective_preference] }}</strong> · {{ sources[profile.source] }}</p>
      <p>近 {{ profile.window_days }} 天 {{ profile.sample_count }} 次实际选择</p>
      <p v-if="!profile.sample_count">暂无实际选择历史。选择一条推荐路线后开始积累，普通查询不会作为偏好样本。</p>
      <p v-else-if="!profile.inferred_preference">证据尚不足，暂不推断固定偏好。</p>
      <p v-else>历史推断：{{ labels[profile.inferred_preference] }}</p>
      <ul v-if="profile.basis.length"><li v-for="reason in profile.basis" :key="reason">{{ reason }}</li></ul>
      <form @submit.prevent="$emit('save')">
        <label class="toggle"><input v-model="form.enabled" type="checkbox" />启用个性化推荐</label>
        <label for="travel-preference">手动偏好</label>
        <select id="travel-preference" v-model="form.preference" :disabled="!form.enabled || saving">
          <option :value="null">自动：根据历史分析</option>
          <option v-for="(label, value) in labels" :key="value" :value="value">{{ label }}</option>
        </select>
        <p>本轮明确要求优先；其次是手动偏好、历史推断，最后使用均衡。关闭仅停止用于排序，选择记录仍保存；仍可在 AI 中说明本轮要求。</p>
        <div class="actions"><button type="submit" :disabled="saving">{{ saving ? '处理中…' : '保存偏好' }}</button><button type="button" :disabled="saving" @click="$emit('reset')">重置手动偏好</button></div>
      </form>
      <details><summary>管理实际选择历史</summary><p>清除后不再根据这些选择分析偏好；保留手动设置、普通查询和收藏。</p><button type="button" :disabled="saving" @click="$emit('clear')">清除实际选择历史</button></details>
    </template>
  </section>
</template>
<script setup>
defineProps({ profile: Object, form: { type: Object, required: true }, saving: Boolean })
defineEmits(['save', 'reset', 'clear'])
const labels = { balanced: '均衡', comfort: '舒适', fastest: '最快', less_walking: '少步行', less_transfer: '少换乘' }
const sources = { saved: '手动设置', history: '历史推断', default: '系统默认', disabled: '个性化已关闭' }
</script>
<style scoped>
.travel-preferences{margin-bottom:22px;line-height:1.6}.travel-preferences p{font-size:14px}.travel-preferences form{display:grid;gap:10px;max-width:680px}.travel-preferences .toggle{display:flex;align-items:center;gap:10px;min-height:44px}.travel-preferences input{width:20px;height:20px}.travel-preferences select{width:100%;min-height:44px;padding:8px 12px;color:#17304d;background:#f5faff;border-radius:8px}.actions{display:flex;flex-wrap:wrap;gap:12px}.travel-preferences button{min-height:44px;padding:8px 18px;border:1px solid #d8eaff;border-radius:8px;background:#193d64;color:white;cursor:pointer}.travel-preferences button:disabled{opacity:.55;cursor:wait}.travel-preferences summary{cursor:pointer;padding:14px 0}.travel-preferences :focus-visible{outline:3px solid #fff;outline-offset:3px}
</style>
