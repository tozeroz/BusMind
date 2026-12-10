/**
 * 文件：src/modules/admin/composables/useAdminFeedback.js
 * 用途：管理端统一的轻量操作反馈。
 * 存放内容：反馈文案、语气以及 3 秒自动消失的计时器。
 * 实现功能：让成功/失败提示在各管理页保持一致，避免写操作失败后白屏或无声。
 */
import { onBeforeUnmount, reactive } from 'vue'
import { getApiErrorMessage } from '@/api/response'

export function useAdminFeedback(duration = 3000) {
  const feedback = reactive({ text: '', tone: 'ok' })
  let timer = null

  function clear() {
    feedback.text = ''
    feedback.tone = 'ok'
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
  }

  function notify(text, tone = 'ok') {
    clear()
    feedback.text = String(text || '').trim()
    feedback.tone = tone
    if (feedback.text) timer = setTimeout(clear, duration)
  }

  function notifyError(error, fallback = '操作失败，请稍后重试') {
    notify(getApiErrorMessage(error, fallback), 'error')
  }

  onBeforeUnmount(clear)

  return { feedback, notify, notifyError, clear }
}
