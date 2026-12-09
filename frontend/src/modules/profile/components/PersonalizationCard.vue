<!--
  文件：src/modules/profile/components/PersonalizationCard.vue
  用途：在个人中心提供「个性化推荐」开关、默认偏好与清除历史记录入口。
  实现功能：开关与默认偏好存本地（不改库结构）；清除记录调用 DELETE /users/me/query-history。
-->
<template>
  <section class="profile-card personalization-card">
    <header class="profile-card-header">
      <div><p>推荐设置</p><h2>个性化推荐</h2></div>
      <span class="profile-card-count">{{ enabled ? '已开启' : '已关闭' }}</span>
    </header>

    <div class="personalization-body">
      <div class="personalization-row">
        <div>
          <strong>按历史选择调整排序</strong>
          <p>开启后会参考你过去选的线路微调推荐顺序（幅度有限，不影响 ETA/客载事实）。匿名或关闭时不启用。</p>
        </div>
        <button
          class="personalization-switch"
          type="button"
          role="switch"
          :aria-checked="enabled"
          :class="{ 'is-on': enabled }"
          @click="toggleEnabled"
        >
          <span />
        </button>
      </div>

      <label class="personalization-field">
        <span>默认偏好</span>
        <select :value="preference" @change="changePreference">
          <option v-for="option in preferenceOptions" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </label>

      <div class="personalization-row">
        <div>
          <strong>清除个性化记录</strong>
          <p>删除用于个性化的选线历史（收藏不受影响），清除后立即恢复为通用排序。</p>
        </div>
        <button class="personalization-clear" type="button" :disabled="clearing" @click="clearHistory">
          {{ clearing ? '清除中…' : '清除记录' }}
        </button>
      </div>

      <p v-if="notice" class="personalization-notice" role="status">{{ notice }}</p>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { clearUserQueryHistory } from '@/api/user'
import { getApiErrorMessage } from '@/api/response'
import {
  PREFERENCE_OPTIONS,
  getPreferredPreference,
  isPersonalizationEnabled,
  setPersonalizationEnabled,
  setPreferredPreference
} from '../utils/personalizationSetting'

const emit = defineEmits(['cleared'])

const preferenceOptions = PREFERENCE_OPTIONS
const enabled = ref(isPersonalizationEnabled())
const preference = ref(getPreferredPreference())
const clearing = ref(false)
const notice = ref('')

function toggleEnabled() {
  enabled.value = !enabled.value
  setPersonalizationEnabled(enabled.value)
  notice.value = enabled.value ? '已开启个性化推荐' : '已关闭个性化推荐，之后按通用排序'
}

function changePreference(event) {
  preference.value = event.target.value
  setPreferredPreference(preference.value)
  notice.value = '默认偏好已保存'
}

async function clearHistory() {
  if (clearing.value) return
  clearing.value = true
  notice.value = ''
  try {
    const response = await clearUserQueryHistory()
    const deleted = Number(response?.data?.data?.deleted ?? response?.data?.deleted ?? 0)
    notice.value = deleted > 0 ? `已清除 ${deleted} 条个性化记录` : '暂无可清除的个性化记录'
    emit('cleared')
  } catch (error) {
    notice.value = getApiErrorMessage(error, '清除失败，请稍后重试')
  } finally {
    clearing.value = false
  }
}
</script>

<style scoped>
.profile-card-count { color: rgba(255,255,255,.72); font-size: 13px; }
.personalization-body { display: grid; gap: 14px; }
.personalization-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; }
.personalization-row strong { display: block; font-size: 14px; }
.personalization-row p { margin: 4px 0 0; color: rgba(255,255,255,.7); font-size: 12px; line-height: 1.6; }
.personalization-switch { flex: 0 0 auto; width: 46px; height: 26px; border: 1px solid rgba(255,255,255,.34); border-radius: 999px; padding: 2px; background: rgba(255,255,255,.14); cursor: pointer; transition: background 160ms ease, border-color 160ms ease; }
.personalization-switch span { display: block; width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: transform 160ms ease; }
.personalization-switch.is-on { border-color: rgba(255,209,156,.9); background: rgba(255,209,156,.55); }
.personalization-switch.is-on span { transform: translateX(20px); }
.personalization-field { display: grid; gap: 6px; font-size: 13px; color: rgba(255,255,255,.78); }
.personalization-field select { min-height: 36px; border: 1px solid rgba(255,255,255,.28); border-radius: 9px; padding: 0 10px; color: #fff; background: rgba(15,39,67,.45); }
.personalization-clear { flex: 0 0 auto; min-height: 36px; border: 1px solid rgba(255,209,156,.65); border-radius: 999px; padding: 0 14px; color: #17334a; background: #ffd09c; font-size: 12px; font-weight: 700; cursor: pointer; }
.personalization-clear:disabled { opacity: .6; cursor: default; }
.personalization-notice { margin: 0; color: rgba(255,255,255,.82); font-size: 13px; }
</style>
