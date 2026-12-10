<!--
  文件：src/modules/profile/components/TravelPreferencesCard.vue
  用途：展示并调整个人中心的偏好权重。
  存放内容：步行、换乘、时间、舒适、可靠五项滑杆与保存 / 重置操作。
  实现功能：把权重调整结果交给页面容器保存，并在区块底部显示成功或失败提示。
-->
<template>
  <section class="profile-prefs" aria-labelledby="profile-prefs-title">
    <div class="section-head">
      <span id="profile-prefs-title" class="label">偏好权重 / PREFERENCES</span>
      <div class="section-head__actions">
        <button class="btn-link btn-link--muted" type="button" :disabled="saving" @click="resetWeights">重置</button>
        <button class="btn-link" type="button" :disabled="saving" @click="$emit('save')">
          {{ saving ? '保存中…' : '保存 →' }}
        </button>
      </div>
    </div>

    <div class="profile-prefs__rows">
      <div v-for="key in weightKeys" :key="key" class="slider profile-pref-row">
        <label class="profile-pref-name" :for="`profile-weight-${key}`">{{ weightLabels[key] }}</label>
        <input
          :id="`profile-weight-${key}`"
          v-model.number="weights[key]"
          type="range"
          min="0"
          max="1"
          step="0.05"
          :style="{ '--weight-fill': `${weights[key] * 100}%` }"
          :aria-label="weightLabels[key]"
          @input="dirty = true"
        />
        <span class="profile-pref-value mono num">{{ weights[key].toFixed(2) }}</span>
      </div>
    </div>

    <p class="profile-prefs__sum">权重合计 {{ weightSum }} · 修改后立即影响路线排序</p>
    <p v-if="message" class="profile-prefs__message" :class="{ 'is-error': error }" role="status">{{ message }}</p>
  </section>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'

const props = defineProps({
  profile: Object,
  form: { type: Object, required: true },
  saving: Boolean,
  message: { type: String, default: '' },
  error: Boolean
})
const emit = defineEmits(['save', 'reset'])

const weightKeys = ['walk', 'transfer', 'time', 'comfort', 'reliability']
const weightLabels = {
  walk: '步行',
  transfer: '换乘',
  time: '时间',
  comfort: '舒适',
  reliability: '可靠'
}

const presets = {
  balanced: { walk: 0.20, transfer: 0.15, time: 0.35, comfort: 0.20, reliability: 0.10 },
  fastest: { walk: 0.15, transfer: 0.10, time: 0.40, comfort: 0.15, reliability: 0.20 },
  less_walking: { walk: 0.40, transfer: 0.10, time: 0.20, comfort: 0.20, reliability: 0.10 },
  less_transfer: { walk: 0.15, transfer: 0.40, time: 0.20, comfort: 0.15, reliability: 0.10 },
  comfort: { walk: 0.15, transfer: 0.10, time: 0.20, comfort: 0.45, reliability: 0.10 }
}

const weights = reactive({ ...presets.balanced })
const dirty = ref(false)

watch(
  () => props.profile?.effective_preference,
  (preference) => {
    if (dirty.value) return
    Object.assign(weights, presets[preference] || presets.balanced)
  },
  { immediate: true }
)

const weightSum = computed(() => weightKeys
  .reduce((sum, key) => sum + Number(weights[key] || 0), 0)
  .toFixed(2))

function resetWeights() {
  Object.assign(weights, presets.balanced)
  dirty.value = false
  emit('reset')
}
</script>

<style scoped>
.profile-prefs :deep(.section-head__actions) {
  display: flex;
  align-items: baseline;
  gap: 18px;
}

.profile-prefs__rows {
  display: grid;
  gap: 12px;
  margin-top: 22px;
}

.profile-pref-row {
  grid-template-columns: 56px minmax(0, 1fr) 52px;
  gap: 20px;
  min-height: 30px;
}

.profile-pref-name {
  font-size: 12px;
  color: #3a3a3d;
  cursor: pointer;
}

.profile-pref-value {
  justify-self: end;
  font-size: 10px;
  letter-spacing: 0.2px;
  color: var(--ink);
}

.profile-prefs :deep(.slider input[type="range"]) {
  height: 18px;
}

.profile-pref-row input[type="range"]::-webkit-slider-runnable-track {
  height: 2px;
  background:
    linear-gradient(var(--ink), var(--ink)) left center / var(--weight-fill) 2px no-repeat,
    linear-gradient(var(--line-strong), var(--line-strong)) left center / 100% 1px no-repeat;
}

.profile-pref-row input[type="range"]::-moz-range-track {
  height: 2px;
  background:
    linear-gradient(var(--ink), var(--ink)) left center / var(--weight-fill) 2px no-repeat,
    linear-gradient(var(--line-strong), var(--line-strong)) left center / 100% 1px no-repeat;
}

.profile-pref-row input[type="range"]::-webkit-slider-thumb {
  margin-top: -3.5px;
}

.profile-pref-row input[type="range"]::-moz-range-thumb {
  margin-top: -3.5px;
}

.profile-pref-row input[type="range"]:focus-visible {
  outline: 1px solid var(--ink);
  outline-offset: 4px;
}

.profile-prefs__sum {
  margin-top: 12px;
  font-size: 9.5px;
  color: var(--muted);
}

.profile-prefs__message {
  margin-top: 8px;
  font-size: 10.5px;
  color: var(--muted);
}

.profile-prefs__message.is-error {
  color: var(--error);
}

@media (max-width: 760px) {
  .profile-pref-row {
    grid-template-columns: 48px minmax(0, 1fr) 46px;
    gap: 14px;
  }
}

/* 滑杆仅在纸面上用墨线表达权重，不使用强调色。 */
</style>
