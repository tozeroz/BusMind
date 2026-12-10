/**
 * 文件：src/modules/profile/composables/useProfilePage.js
 * 用途：集中管理个人中心页面的数据与交互状态。
 * 存放内容：用户资料、收藏、查询历史、编辑状态和接口调用。
 * 实现功能：为个人中心页面组件提供统一的数据加载、资料保存和收藏管理能力。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  clearAuthToken,
  deleteUserFavorite,
  getCurrentUser,
  getStoredUser,
  getUserFavorites,
  getUserQueryHistory,
  saveCurrentUser,
  updateCurrentUser
} from '@/api/user'
import { getTravelPreferences, saveTravelPreferences, clearRouteSelections } from '@/api/user'
import { getApiErrorMessage } from '@/api/response'
import { clearLocalQueryHistory } from '@/modules/profile/utils/localQueryHistory'

export function useProfilePage() {
  const router = useRouter()
  const user = reactive(getStoredUser() || {})
  const favorites = ref([])
  const histories = ref([])
  const loading = ref(false)
  const saving = ref(false)
  const editing = ref(false)
  const authExpired = ref(false)
  const message = ref('')
  const profileForm = reactive({ nickname: '', phone: '', email: '', city: '' })
  const travelProfile = ref(null)
  const preferenceForm = reactive({ enabled: true, preference: null })
  const preferenceSaving = ref(false)
  const preferenceMessage = ref('')
  const preferenceError = ref(false)

  function syncPreferences(data) {
    travelProfile.value = data
    Object.assign(preferenceForm, data.settings)
  }

  function handleAuthExpired(error) {
    if (error?.response?.status !== 401) return false
    // 登录态失效时不再展示任何用户数据，只保留重新登录引导。
    clearAuthToken()
    clearUserData()
    authExpired.value = true
    return true
  }

  async function savePreferences(reset = false) {
    preferenceSaving.value = true
    preferenceMessage.value = ''
    preferenceError.value = false
    try {
      const response = await saveTravelPreferences(reset ? { enabled: true, preference: null } : { ...preferenceForm })
      syncPreferences(response.data)
      preferenceMessage.value = reset ? '手动偏好已重置，恢复从历史分析。' : '出行偏好已保存，下次路线查询生效。'
    } catch (error) {
      if (handleAuthExpired(error)) return
      preferenceError.value = true
      preferenceMessage.value = getApiErrorMessage(error, '偏好保存失败')
    } finally { preferenceSaving.value = false }
  }

  async function clearSelections() {
    preferenceSaving.value = true
    try {
      syncPreferences((await clearRouteSelections()).data)
      histories.value = histories.value.filter(item => item.query_type !== 'route_selection')
      message.value = '实际选择历史已清除；手动偏好和收藏仍保留。'
    } catch (error) {
      if (handleAuthExpired(error)) return
      message.value = getApiErrorMessage(error, '历史清除失败')
    } finally { preferenceSaving.value = false }
  }

  const displayName = computed(() => user.nickname || user.username || '乘客')
  const avatarText = computed(() => displayName.value.slice(0, 1).toUpperCase())
  const roleText = computed(() => user.role === 'admin' ? '管理员 · ADMIN' : '乘客 · PASSENGER')

  function syncForm() {
    Object.assign(profileForm, {
      nickname: user.nickname || user.username || '',
      phone: user.phone || user.mobile || '',
      email: user.email || '',
      city: user.city || ''
    })
  }

  function clearUserData() {
    favorites.value = []
    histories.value = []
    travelProfile.value = null
    Object.keys(user).forEach((key) => delete user[key])
    clearLocalQueryHistory()
  }

  async function loadProfile() {
    loading.value = true
    message.value = ''
    preferenceMessage.value = ''
    preferenceError.value = false
    authExpired.value = false


    try {
      const [userResponse, favoritesResponse, historyResponse, preferenceResponse] = await Promise.all([
        getCurrentUser(),
        getUserFavorites({ page: 1, limit: 20 }),
        getUserQueryHistory({ page: 1, limit: 50 }),
        getTravelPreferences()
      ])
      Object.assign(user, userResponse.data?.user || userResponse.data || {})
      favorites.value = favoritesResponse.data?.favorites || []
      histories.value = historyResponse.data?.histories || []
      syncPreferences(preferenceResponse.data)
      syncForm()
    } catch (error) {
      if (handleAuthExpired(error)) return
      message.value = getApiErrorMessage(error, '个人数据加载失败')
    } finally {
      loading.value = false
    }
  }

  function goToLogin() {
    router.push({ path: '/login', query: { redirect: '/profile' } })
  }

  function logout() {
    clearAuthToken()
    clearUserData()
    router.push({ path: '/login' })
  }

  async function saveProfile() {
    saving.value = true
    message.value = ''
    try {
      const response = await updateCurrentUser({ nickname: profileForm.nickname.trim() })
      Object.assign(user, response.data || {}, { nickname: profileForm.nickname.trim() })
      saveCurrentUser(user)
      editing.value = false
      message.value = '资料已更新。'
    } catch (error) {
      if (handleAuthExpired(error)) return
      message.value = getApiErrorMessage(error, '资料更新失败')
    } finally {
      saving.value = false
    }
  }

  function cancelEdit() {
    syncForm()
    editing.value = false
  }

  async function removeFavorite(favoriteId) {
    try {
      await deleteUserFavorite(favoriteId)
      favorites.value = favorites.value.filter((item) => Number(item.favorite_id) !== Number(favoriteId))
      message.value = '已取消收藏。'
    } catch (error) {
      if (handleAuthExpired(error)) return
      message.value = getApiErrorMessage(error, '取消收藏失败')
    }
  }

  onMounted(loadProfile)

  return {
    user, favorites, histories, loading, saving, editing, authExpired, message, profileForm,
    displayName, avatarText, roleText,
    loadProfile, goToLogin, logout, saveProfile, cancelEdit, removeFavorite,
    travelProfile, preferenceForm, preferenceSaving, preferenceMessage, preferenceError,
    savePreferences, clearSelections
  }
}
