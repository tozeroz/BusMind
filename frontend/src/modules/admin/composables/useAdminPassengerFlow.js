/**
 * 文件：src/modules/admin/composables/useAdminPassengerFlow.js
 * 用途：管理端客流趋势页的数据编排。
 * 存放内容：线路选项、历史客流、客流预测、客载记录与预测记录四路读取。
 * 实现功能：把 getPassengerFlowTrend / getPassengerFlowPrediction /
 *           getPassengerLoadHistory / getPredictionHistory 聚合成一页图表数据。
 */
import { computed, onMounted, ref } from 'vue'
import {
  getPassengerFlowPrediction,
  getPassengerFlowTrend,
  getPassengerLoadHistory,
  getPredictionHistory
} from '@/api/history'
import { getLines } from '@/api/transit'
import { getApiErrorMessage, unwrapData, unwrapList } from '@/api/response'

const FETCH_LIMIT = 100
const MAX_POINTS = 48

const toNumber = (value) => {
  const number = Number(value)
  return Number.isFinite(number) ? number : 0
}

const timeValue = (value) => {
  const timestamp = new Date(value).getTime()
  return Number.isFinite(timestamp) ? timestamp : 0
}

async function fetchAllLines() {
  const firstResponse = await getLines({ page: 1, limit: FETCH_LIMIT })
  const firstList = unwrapList(firstResponse, 'lines')
  const firstData = unwrapData(firstResponse, {}) || {}
  const total = Number(firstData.total ?? firstList.length)
  const pageCount = Math.max(1, Math.ceil((Number.isFinite(total) ? total : firstList.length) / FETCH_LIMIT))
  const restResponses = pageCount > 1
    ? await Promise.all(
      Array.from({ length: pageCount - 1 }, (_, index) =>
        getLines({ page: index + 2, limit: FETCH_LIMIT }))
    )
    : []
  return [firstList, ...restResponses.map((response) => unwrapList(response, 'lines'))]
    .flat()
    .filter((line) => line?.line_id)
}

export function useAdminPassengerFlow() {
  const lines = ref([])
  const selectedLineId = ref('')
  const granularity = ref('hour')
  const trendItems = ref([])
  const trendSummary = ref({})
  const predictionItems = ref([])
  const loadRecords = ref([])
  const predictionRecords = ref([])
  const loadingLines = ref(false)
  const loading = ref(false)
  const error = ref('')

  const selectedLine = computed(
    () => lines.value.find((line) => String(line.line_id) === String(selectedLineId.value)) || null
  )
  const lineLabel = computed(() => {
    const line = selectedLine.value
    if (!line) return '—'
    return line.line_name || line.line_code || `Line ${line.line_id}`
  })
  const trendSeries = [
    { key: 'tap_in_volume', label: '进站', shape: 'solid' },
    { key: 'tap_out_volume', label: '出站', shape: 'dash' }
  ]
  const loadPoints = computed(() => loadRecords.value
    .slice()
    .sort((a, b) => timeValue(a.prediction_time) - timeValue(b.prediction_time))
    .slice(-MAX_POINTS)
    .map((item) => ({
      ...item,
      load_score: toNumber(item.load_score ?? (toNumber(item.predicted_load_rate) * 100))
    })))

  async function loadLines() {
    loadingLines.value = true
    try {
      lines.value = await fetchAllLines()
      if (!selectedLineId.value && lines.value.length) {
        selectedLineId.value = String(lines.value[0].line_id)
      }
    } catch (loadError) {
      lines.value = []
      error.value = getApiErrorMessage(loadError, '线路选项加载失败')
    } finally {
      loadingLines.value = false
    }
  }

  async function loadData() {
    if (!selectedLineId.value) return
    loading.value = true
    error.value = ''
    const lineId = selectedLineId.value
    const gradient = granularity.value
    const results = await Promise.allSettled([
      getPassengerFlowTrend({ line_id: lineId, granularity: gradient }),
      getPassengerFlowPrediction({ target_type: 'line', target_id: String(lineId) }),
      getPassengerLoadHistory({ line_id: lineId }),
      getPredictionHistory({ prediction_type: 'passenger_load', line_id: lineId })
    ])

    const failures = []
    const [trendResult, predictionResult, loadResult, historyResult] = results

    if (trendResult.status === 'fulfilled') {
      const data = unwrapData(trendResult.value, {}) || {}
      trendItems.value = (Array.isArray(data.items) ? data.items : [])
        .slice()
        .sort((a, b) => timeValue(a.record_time) - timeValue(b.record_time))
        .slice(-MAX_POINTS)
      trendSummary.value = data.summary || {}
    } else {
      trendItems.value = []
      trendSummary.value = {}
      failures.push(getApiErrorMessage(trendResult.reason, '历史客流加载失败'))
    }

    if (predictionResult.status === 'fulfilled') {
      predictionItems.value = unwrapList(predictionResult.value, 'items')
        .slice()
        .sort((a, b) => timeValue(a.predict_time) - timeValue(b.predict_time))
        .slice(0, MAX_POINTS)
    } else {
      predictionItems.value = []
      failures.push(getApiErrorMessage(predictionResult.reason, '客流预测加载失败'))
    }

    if (loadResult.status === 'fulfilled') {
      loadRecords.value = unwrapList(loadResult.value, 'items')
    } else {
      loadRecords.value = []
      failures.push(getApiErrorMessage(loadResult.reason, '客载记录加载失败'))
    }

    if (historyResult.status === 'fulfilled') {
      predictionRecords.value = unwrapList(historyResult.value, 'items').slice(0, 30)
    } else {
      predictionRecords.value = []
      failures.push(getApiErrorMessage(historyResult.reason, '预测记录加载失败'))
    }

    if (failures.length) error.value = failures[0]
    loading.value = false
  }

  async function reload() {
    await loadData()
  }

  onMounted(async () => {
    await loadLines()
    await loadData()
  })

  return {
    lines,
    selectedLineId,
    selectedLine,
    lineLabel,
    granularity,
    trendItems,
    trendSummary,
    trendSeries,
    predictionItems,
    loadRecords,
    loadPoints,
    predictionRecords,
    loadingLines,
    loading,
    error,
    loadLines,
    loadData,
    reload
  }
}
