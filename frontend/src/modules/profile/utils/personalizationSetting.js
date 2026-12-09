/**
 * 文件：src/modules/profile/utils/personalizationSetting.js
 * 用途：保存并读取「个性化推荐」开关与默认偏好（本地设置，不改数据库结构）。
 */

export const PERSONALIZATION_ENABLED_KEY = 'busmind_personalization_enabled'
export const PREFERRED_PREFERENCE_KEY = 'busmind_preferred_preference'

export const PREFERENCE_OPTIONS = [
  { value: '', label: '跟随问题（默认）' },
  { value: 'balanced', label: '综合均衡' },
  { value: 'comfort', label: '不太挤' },
  { value: 'fastest', label: '最快' },
  { value: 'less_walking', label: '少步行' },
  { value: 'less_transfer', label: '少换乘' }
]

const read = (key, fallback = '') => {
  try {
    return localStorage.getItem(key) ?? fallback
  } catch {
    return fallback
  }
}

const write = (key, value) => {
  try {
    if (value === null || value === undefined || value === '') localStorage.removeItem(key)
    else localStorage.setItem(key, value)
  } catch {
    // Storage may be unavailable (private mode); fall back to defaults silently.
  }
}

export const isPersonalizationEnabled = () => read(PERSONALIZATION_ENABLED_KEY) !== 'false'

export const setPersonalizationEnabled = (enabled) => {
  write(PERSONALIZATION_ENABLED_KEY, enabled ? 'true' : 'false')
}

export const getPreferredPreference = () => read(PREFERRED_PREFERENCE_KEY)

export const setPreferredPreference = (value) => {
  write(PREFERRED_PREFERENCE_KEY, value || '')
}
