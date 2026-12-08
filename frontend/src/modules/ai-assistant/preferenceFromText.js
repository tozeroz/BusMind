export const AI_PREFERENCES = Object.freeze({
  BALANCED: 'balanced',
  FASTEST: 'fastest',
  COMFORT: 'comfort',
  LESS_WALKING: 'less_walking',
  LESS_TRANSFER: 'less_transfer'
})

// Keep the word lists and priority order in sync with backend
// app/services/ai_service/orchestration.py.
export const preferenceFromText = (text) => {
  const value = String(text || '')
  if (/舒适|不太挤|不挤|不拥挤|宽松|人少|客流低|有座/.test(value)) return AI_PREFERENCES.COMFORT
  if (/少走|少步行/.test(value)) return AI_PREFERENCES.LESS_WALKING
  if (/少换乘|不换乘|直达/.test(value)) return AI_PREFERENCES.LESS_TRANSFER
  if (/最快|时间最短|赶时间/.test(value)) return AI_PREFERENCES.FASTEST
  return AI_PREFERENCES.BALANCED
}

export const hasExplicitBalancedPreference = (text) => {
  const value = String(text || '')
  return /(?:均衡|综合)(?:一点|一些|优先|就行|方案|的)?(?=$|[，。！？,\s]|走|来|吧|呢)/.test(value)
}

// Follow-up turns should inherit the conversation preference unless the user
// explicitly asks for a new one.  A first turn still sends the default.
export const preferenceForTurn = (text, hasConversation) => {
  const inferred = preferenceFromText(text)
  if (
    hasConversation
    && inferred === AI_PREFERENCES.BALANCED
    && !hasExplicitBalancedPreference(text)
  ) {
    return null
  }
  return inferred
}
