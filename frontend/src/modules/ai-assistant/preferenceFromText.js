export const AI_PREFERENCES = Object.freeze({
  BALANCED: 'balanced',
  FASTEST: 'fastest',
  COMFORT: 'comfort',
  LESS_WALKING: 'less_walking',
  LESS_TRANSFER: 'less_transfer'
})

// Keep this mapping in sync with backend app/services/ai_service/orchestration.py.
export const preferenceFromText = (text) => {
  const value = String(text || '')
  if (/少走|步行|走路少/.test(value)) return AI_PREFERENCES.LESS_WALKING
  if (/少换|换乘少|直达/.test(value)) return AI_PREFERENCES.LESS_TRANSFER
  if (/最快|快一点|赶时间/.test(value)) return AI_PREFERENCES.FASTEST
  if (/舒适|不太挤|不挤|不拥挤|宽松|人少|客流低|有座/.test(value)) return AI_PREFERENCES.COMFORT
  return AI_PREFERENCES.BALANCED
}
