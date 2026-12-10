/**
 * 文件：src/modules/admin/composables/useAdminPassengerFlow.js
 * 用途：管理端客流趋势页的数据编排。
 * 存放内容：线路选项、历史客流、客流预测、客载记录、预测记录、
 *           到站预测、满载预测、单点预测与仿真写入。
 * 实现功能：把 getPassengerFlowTrend / getPassengerFlowPrediction /
 *           getPassengerLoadHistory / getPredictionHistory /
 *           getEtaPredictionsByLine / getLoadPredictionsByLine 聚合成一页图表数据，
 *           并按需调用 getEtaPredictionForVehicle / getLoadPrediction /
 *           updatePredictionResult；各区块失败互不影响。
 */
import { computed, onMounted, ref } from 'vue'
import {
  getEtaPredictionForVehicle,
  getEtaPredictionsByLine,
  getLoadPrediction,
  getLoadPredictionsByLine,
  getPassengerFlowPrediction,
  getPassengerFlowTrend,
  getPassengerLoadHistory,
  getPredictionHistory
} from '@/api/history'
import { updatePredictionResult } from '@/api/simulation'
import { getLineStations, getLines } from '@/api/transit'
import { getApiErrorMessage, unwrapData, unwrapList } from '@/api/response'

const FETCH_LIMIT = 100
const MAX_POINTS = 48
const ETA_ROWS = 12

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

function normalizeStations(response) {
  const data = unwrapData(response, {}) || {}
  const list = Array.isArray(data.stations) ? data.stations : unwrapList(response, 'stations')
  return list
    .map((entry) => {
      const station = entry?.station || entry || {}
      const stationId = station.station_id ?? entry?.station_id
      return {
        station_id: stationId,
        station_name: station.station_name || station.station_code || `站点 ${stationId ?? '—'}`,
        station_code: station.station_code || station.bus_stop_code || '',
        order_index: toNumber(entry?.order_index ?? entry?.stop_sequence)
      }
    })
    .filter((item) => item.station_id)
    .sort((a, b) => a.order_index - b.order_index)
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

  const lineStations = ref([])
  const etaPredictions = ref([])
  const loadPredictions = ref([])
  const etaSingle = ref(null)
  const loadSingle = ref(null)
  const etaTargetStationId = ref('')
  const etaQueryingVehicleId = ref(null)

  const loadingLines = ref(false)
  const loading = ref(false)
  const etaLoading = ref(false)
  const loadLoading = ref(false)
  const etaQuerying = ref(false)
  const loadQuerying = ref(false)
  const writing = ref(false)

  const error = ref('')
  const etaError = ref('')
  const loadError = ref('')
  const writeError = ref('')
  const writeNotice = ref('')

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

  const etaRows = computed(() => etaPredictions.value
    .slice()
    .sort((a, b) => timeValue(b.prediction_time) - timeValue(a.prediction_time))
    .slice(0, ETA_ROWS))

  const loadPredictionPoints = computed(() => loadPredictions.value
    .slice()
    .sort((a, b) => timeValue(a.prediction_time) - timeValue(b.prediction_time))
    .slice(-MAX_POINTS)
    .map((item) => ({
      ...item,
      load_score: toNumber(item.load_score ?? (toNumber(item.predicted_load_rate) * 100))
    })))

  const canWrite = computed(() => {
    const base = loadSingle.value || loadPredictions.value[0] || {}
    const vehicleId = toNumber(base.vehicle_id || etaSingle.value?.vehicle_id || etaPredictions.value[0]?.vehicle_id)
    const stationId = toNumber(
      base.station_id || base.target_station_id || etaTargetStationId.value || lineStations.value[0]?.station_id
    )
    return Boolean(selectedLineId.value) && vehicleId > 0 && stationId > 0
  })

  function buildWritePayload() {
    if (!canWrite.value) return null
    const base = loadSingle.value || loadPredictions.value[0] || {}
    const etaBase = etaSingle.value || {}
    const vehicleId = toNumber(base.vehicle_id || etaBase.vehicle_id || etaPredictions.value[0]?.vehicle_id)
    const stationId = toNumber(
      base.station_id || base.target_station_id || etaTargetStationId.value || lineStations.value[0]?.station_id
    )
    return {
      prediction_type: 'passenger_load',
      vehicle_id: vehicleId,
      line_id: toNumber(selectedLineId.value),
      station_id: stationId,
      predicted_load_level: base.predicted_load_level || 'standing_available',
      load_score: toNumber(base.load_score ?? 62),
      predicted_load_rate: toNumber(base.predicted_load_rate ?? 0.75),
      confidence: toNumber(base.confidence ?? 0.9),
      prediction_time: new Date().toISOString(),
      source: 'admin_console',
      model_version: 'admin_manual_v1',
      metadata: { written_from: 'admin.flow_trend' }
    }
  }

  async function loadLines() {
    loadingLines.value = true
    try {
      lines.value = await fetchAllLines()
      if (!selectedLineId.value && lines.value.length) {
        selectedLineId.value = String(lines.value[0].line_id)
      }
    } catch (loadError_) {
      lines.value = []
      error.value = getApiErrorMessage(loadError_, '线路选项加载失败')
    } finally {
      loadingLines.value = false
    }
  }

  async function loadData() {
    if (!selectedLineId.value) return
    loading.value = true
    etaLoading.value = true
    loadLoading.value = true
    error.value = ''
    etaError.value = ''
    loadError.value = ''
    writeError.value = ''
    writeNotice.value = ''
    etaSingle.value = null
    loadSingle.value = null
    const lineId = selectedLineId.value
    const gradient = granularity.value
    const results = await Promise.allSettled([
      getPassengerFlowTrend({ line_id: lineId, granularity: gradient }),
      getPassengerFlowPrediction({ target_type: 'line', target_id: String(lineId) }),
      getPassengerLoadHistory({ line_id: lineId }),
      getPredictionHistory({ prediction_type: 'passenger_load', line_id: lineId }),
      getEtaPredictionsByLine(lineId),
      getLoadPredictionsByLine(lineId),
      getLineStations(lineId)
    ])

    const failures = []
    const [
      trendResult,
      predictionResult,
      loadResult,
      historyResult,
      etaResult,
      loadPredictionResult,
      stationsResult
    ] = results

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

    if (etaResult.status === 'fulfilled') {
      etaPredictions.value = unwrapList(etaResult.value, 'items')
    } else {
      etaPredictions.value = []
      etaError.value = getApiErrorMessage(etaResult.reason, '到站预测加载失败')
    }

    if (loadPredictionResult.status === 'fulfilled') {
      loadPredictions.value = unwrapList(loadPredictionResult.value, 'items')
    } else {
      loadPredictions.value = []
      loadError.value = getApiErrorMessage(loadPredictionResult.reason, '满载预测加载失败')
    }

    if (stationsResult.status === 'fulfilled') {
      lineStations.value = normalizeStations(stationsResult.value)
    } else {
      lineStations.value = []
    }

    const stationIds = lineStations.value.map((station) => String(station.station_id))
    if (!stationIds.includes(String(etaTargetStationId.value))) {
      etaTargetStationId.value = stationIds[0] || ''
    }

    if (failures.length) error.value = failures[0]
    loading.value = false
    etaLoading.value = false
    loadLoading.value = false
  }

  async function queryEtaForVehicle(record) {
    const lineId = selectedLineId.value
    if (!lineId) return
    const vehicleId = Number(record?.vehicle_id || etaPredictions.value[0]?.vehicle_id)
    const targetStationId = Number(
      etaTargetStationId.value || record?.target_station_id || lineStations.value[0]?.station_id
    )
    if (!vehicleId || !targetStationId) {
      etaError.value = '缺少车辆或目标站点，无法按车辆查询到站预测'
      return
    }
    etaQuerying.value = true
    etaQueryingVehicleId.value = vehicleId
    etaError.value = ''
    try {
      const response = await getEtaPredictionForVehicle(vehicleId, targetStationId, { line_id: lineId })
      const data = unwrapData(response, null)
      if (!data || typeof data !== 'object') {
        etaSingle.value = null
        etaError.value = '该车辆在所选站点暂无到站预测'
      } else {
        etaSingle.value = data
      }
    } catch (queryFailure) {
      etaSingle.value = null
      etaError.value = getApiErrorMessage(queryFailure, '按车辆查询到站预测失败')
    } finally {
      etaQuerying.value = false
      etaQueryingVehicleId.value = null
    }
  }

  async function queryLoadSingle() {
    const lineId = selectedLineId.value
    if (!lineId) return
    loadQuerying.value = true
    loadError.value = ''
    try {
      const response = await getLoadPrediction(lineId)
      const data = unwrapData(response, null)
      if (!data || typeof data !== 'object') {
        loadSingle.value = null
        loadError.value = '该线路暂无单点满载预测'
      } else {
        loadSingle.value = data
      }
    } catch (queryFailure) {
      loadSingle.value = null
      loadError.value = getApiErrorMessage(queryFailure, '按线路单点预测失败')
    } finally {
      loadQuerying.value = false
    }
  }

  function clearEtaSingle() {
    etaSingle.value = null
  }

  async function writePredictionResult(payload = null) {
    const body = payload || buildWritePayload()
    if (!body) {
      writeError.value = '当前线路缺少车辆或站点信息，无法写入预测结果'
      return false
    }
    writing.value = true
    writeError.value = ''
    writeNotice.value = ''
    try {
      await updatePredictionResult(body)
      await loadData()
      writeNotice.value = '已写入 1 条预测'
      return true
    } catch (writeFailure) {
      writeError.value = getApiErrorMessage(writeFailure, '写入预测结果失败')
      return false
    } finally {
      writing.value = false
    }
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
    lineStations,
    etaPredictions,
    etaRows,
    loadPredictions,
    loadPredictionPoints,
    etaSingle,
    loadSingle,
    etaTargetStationId,
    etaQueryingVehicleId,
    loadingLines,
    loading,
    etaLoading,
    loadLoading,
    etaQuerying,
    loadQuerying,
    writing,
    error,
    etaError,
    loadError,
    writeError,
    writeNotice,
    canWrite,
    loadLines,
    loadData,
    queryEtaForVehicle,
    queryLoadSingle,
    clearEtaSingle,
    buildWritePayload,
    writePredictionResult,
    reload
  }
}
