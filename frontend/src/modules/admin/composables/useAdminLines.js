/**
 * 文件：src/modules/admin/composables/useAdminLines.js
 * 用途：管理端公交线路列表、筛选、分页、选中详情与 CRUD。
 * 存放内容：线路全量拉取、前端即时筛选/分页、线路与线路站点写操作。
 * 实现功能：把 lines / line-stations 的真实接口接到管理端界面，并统一错误与加载状态。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import {
  addStationToLine,
  createLine,
  createStation,
  deleteLine,
  deleteStation,
  getLineDetail,
  getLines,
  getLineStations,
  getStations,
  removeStationFromLine,
  updateLine,
  updateLineStation,
  updateStation
} from '@/api/transit'
import { getApiErrorMessage, unwrapData, unwrapList } from '@/api/response'

const PAGE_SIZE = 9
const FETCH_LIMIT = 100
// 管理端列表是批量拉取，后端或隧道失联时不要干等默认的 20 秒
const BULK_TIMEOUT_MS = 12000

const normalizeStation = (item) => ({ ...item, ...(item.station || {}) })
const byOrder = (a, b) =>
  Number(a.order_index ?? a.stop_sequence ?? 0) - Number(b.order_index ?? b.stop_sequence ?? 0)

function toError(error, fallback) {
  return {
    code: error?.response?.status ? `HTTP ${error.response.status}` : (error?.code ? String(error.code) : 'NETWORK'),
    message: getApiErrorMessage(error, fallback)
  }
}

function fetchAllLines() {
  return getLines({ page: 1, limit: FETCH_LIMIT }, { timeout: BULK_TIMEOUT_MS }).then(async (firstResponse) => {
    const firstList = unwrapList(firstResponse, 'lines')
    const firstData = unwrapData(firstResponse, {}) || {}
    const total = Number(firstData.total ?? firstList.length)
    const pageCount = Math.max(1, Math.ceil((Number.isFinite(total) ? total : firstList.length) / FETCH_LIMIT))
    const restResponses = pageCount > 1
      ? await Promise.all(
        Array.from({ length: pageCount - 1 }, (_, index) =>
          getLines({ page: index + 2, limit: FETCH_LIMIT }, { timeout: BULK_TIMEOUT_MS }))
      )
      : []
    const lines = [firstList, ...restResponses.map((response) => unwrapList(response, 'lines'))]
      .flat()
      .filter((line) => line?.line_id)
    return { lines, total: Number.isFinite(total) && total > 0 ? total : lines.length }
  })
}

export function useAdminLines() {
  const filters = reactive({ operator: '', station: '', keyword: '' })
  const allLines = ref([])
  const totalLines = ref(0)
  const loading = ref(false)
  const error = ref(null)
  const page = ref(1)
  const selectedLine = ref(null)
  const selectedStations = ref([])
  const selectionLoading = ref(false)
  const stationError = ref('')

  const operators = computed(() => [...new Set(allLines.value.map((line) => line.operator).filter(Boolean))]
    .sort((a, b) => String(a).localeCompare(String(b))))

  const filteredLines = computed(() => {
    const operator = filters.operator.trim().toLowerCase()
    const keyword = filters.keyword.trim().toLowerCase()
    const station = filters.station.trim().toLowerCase()
    return allLines.value.filter((line) => {
      if (operator && String(line.operator || '').toLowerCase() !== operator) return false
      if (keyword) {
        const text = [line.line_name, line.line_code, line.service_no]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
        if (!text.includes(keyword)) return false
      }
      if (station) {
        const endpoints = [line.start_station, line.end_station]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
        if (!endpoints.includes(station)) return false
      }
      return true
    })
  })

  const pageCount = computed(() => Math.max(1, Math.ceil(filteredLines.value.length / PAGE_SIZE)))
  const pagedLines = computed(() => {
    const start = (page.value - 1) * PAGE_SIZE
    return filteredLines.value.slice(start, start + PAGE_SIZE)
  })
  const rangeLabel = computed(() => {
    const total = filteredLines.value.length
    if (!total) return '0 条线路'
    const start = (page.value - 1) * PAGE_SIZE + 1
    const end = Math.min(total, start + PAGE_SIZE - 1)
    return `${start} — ${end} / ${total} 条线路`
  })

  watch(
    () => [filters.operator, filters.station, filters.keyword],
    () => {
      page.value = 1
    }
  )
  watch(pageCount, (count) => {
    if (page.value > count) page.value = count
  })

  async function loadLines(options = {}) {
    const { selectFirst = false, preserveSelection = true } = options
    loading.value = true
    error.value = null
    const previousId = selectedLine.value?.line_id
    try {
      const result = await fetchAllLines()
      allLines.value = result.lines
      totalLines.value = result.total
      if (selectFirst && allLines.value.length) {
        await selectLine(allLines.value[0])
      } else if (preserveSelection && previousId != null) {
        const match = allLines.value.find((line) => String(line.line_id) === String(previousId))
        if (match) {
          selectedLine.value = { ...selectedLine.value, ...match }
        } else {
          closeSelection()
        }
      }
    } catch (loadError) {
      allLines.value = []
      totalLines.value = 0
      error.value = toError(loadError, '线路数据加载失败')
      closeSelection()
    } finally {
      loading.value = false
    }
  }

  function closeSelection() {
    selectedLine.value = null
    selectedStations.value = []
    stationError.value = ''
    selectionLoading.value = false
  }

  async function selectLine(line) {
    if (!line) return
    selectedLine.value = { ...line }
    selectedStations.value = []
    stationError.value = ''
    selectionLoading.value = true
    const [detailResult, stationResult] = await Promise.allSettled([
      getLineDetail(line.line_id),
      getLineStations(line.line_id)
    ])
    if (detailResult.status === 'fulfilled') {
      selectedLine.value = { ...line, ...(unwrapData(detailResult.value, {}) || {}) }
    } else {
      stationError.value = getApiErrorMessage(detailResult.reason, '线路详情加载失败')
    }
    if (stationResult.status === 'fulfilled') {
      selectedStations.value = unwrapList(stationResult.value, 'stations')
        .map(normalizeStation)
        .sort(byOrder)
    } else if (!stationError.value) {
      stationError.value = getApiErrorMessage(stationResult.reason, '站点顺序加载失败')
    }
    selectionLoading.value = false
  }

  async function refreshSelectedStations() {
    if (!selectedLine.value) return
    selectionLoading.value = true
    try {
      const response = await getLineStations(selectedLine.value.line_id)
      selectedStations.value = unwrapList(response, 'stations').map(normalizeStation).sort(byOrder)
      stationError.value = ''
      const count = selectedStations.value.length
      selectedLine.value = { ...selectedLine.value, total_stations: count }
      const index = allLines.value.findIndex(
        (line) => String(line.line_id) === String(selectedLine.value.line_id)
      )
      if (index >= 0) allLines.value[index] = { ...allLines.value[index], total_stations: count }
    } catch (stationLoadError) {
      stationError.value = getApiErrorMessage(stationLoadError, '站点顺序加载失败')
    } finally {
      selectionLoading.value = false
    }
  }

  async function createLineRecord(payload) {
    const response = await createLine(payload)
    const created = unwrapData(response, null)
    await loadLines({ selectFirst: false, preserveSelection: false })
    if (created?.line_id) {
      const line = allLines.value.find((item) => String(item.line_id) === String(created.line_id)) || created
      await selectLine(line)
    }
    return created
  }

  async function updateLineRecord(lineId, payload) {
    const response = await updateLine(lineId, payload)
    const updated = unwrapData(response, null)
    await loadLines({ selectFirst: false, preserveSelection: false })
    const line = allLines.value.find((item) => String(item.line_id) === String(lineId))
      || { ...(selectedLine.value || {}), ...(updated || {}) }
    await selectLine(line)
    return updated
  }

  async function deleteLineRecord(lineId) {
    const response = await deleteLine(lineId)
    closeSelection()
    await loadLines({ selectFirst: true, preserveSelection: false })
    return response
  }

  async function addStationRecord(lineId, payload) {
    const response = await addStationToLine(lineId, payload)
    const created = unwrapData(response, null)
    await refreshSelectedStations()
    return created
  }

  async function updateStationOrder(lineStationId, orderIndex) {
    const response = await updateLineStation(lineStationId, { order_index: Number(orderIndex) })
    await refreshSelectedStations()
    return response
  }

  async function removeStationRecord(lineStationId) {
    const response = await removeStationFromLine(lineStationId)
    await refreshSelectedStations()
    return response
  }

  async function createStationRecord(payload) {
    const response = await createStation(payload)
    return unwrapData(response, null)
  }

  async function updateStationRecord(stationId, payload) {
    const response = await updateStation(stationId, payload)
    return unwrapData(response, null)
  }

  async function deleteStationRecord(stationId) {
    const response = await deleteStation(stationId)
    return response
  }

  async function searchStationOptions(keyword = '') {
    const response = await getStations({
      page: 1,
      limit: 50,
      ...(keyword.trim() ? { station_name: keyword.trim() } : {})
    })
    return unwrapList(response, 'stations')
  }

  function resetFilters() {
    Object.assign(filters, { operator: '', station: '', keyword: '' })
    page.value = 1
  }

  onMounted(() => loadLines({ selectFirst: true }))

  return {
    filters,
    allLines,
    totalLines,
    loading,
    error,
    page,
    pageCount,
    pagedLines,
    rangeLabel,
    operators,
    filteredLines,
    selectedLine,
    selectedStations,
    selectionLoading,
    stationError,
    loadLines,
    closeSelection,
    selectLine,
    refreshSelectedStations,
    createLineRecord,
    updateLineRecord,
    deleteLineRecord,
    addStationRecord,
    updateStationOrder,
    removeStationRecord,
    createStationRecord,
    updateStationRecord,
    deleteStationRecord,
    searchStationOptions,
    resetFilters
  }
}
