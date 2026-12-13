/**
 * 文件：src/modules/admin/composables/useAdminVehicles.js
 * 用途：管理端车辆状态列表、线路筛选与车辆 CRUD / 模拟状态写入。
 * 存放内容：车辆全量/按线路/实时三路读取，车辆详情、增删改与 simulation 状态写入。
 * 实现功能：把 getVehicles / getVehiclesByLine / getRealtimeVehicles / getVehicleDetail /
 *           createVehicle / updateVehicle / deleteVehicle / updateVehicleStatus 接到界面上。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { getLineStations, getLines } from '@/api/transit'
import {
  createVehicle,
  deleteVehicle,
  getRealtimeVehicles,
  getVehicleDetail,
  getVehicles,
  getVehiclesByLine,
  updateVehicle
} from '@/api/vehicle'
import { updateVehicleStatus } from '@/api/simulation'
import { getApiErrorMessage, unwrapData, unwrapList } from '@/api/response'

const FETCH_LIMIT = 100
const BULK_TIMEOUT_MS = 12000
// 车辆总数接近 5,000，全量拉取要 40 多次请求，首屏会很慢；默认只载入前 500 辆，
// 用线路筛选查看具体线路的全部车辆。
const MAX_VEHICLES = 500

function toError(error, fallback) {
  return {
    code: error?.response?.status ? `HTTP ${error.response.status}` : (error?.code ? String(error.code) : 'NETWORK'),
    message: getApiErrorMessage(error, fallback)
  }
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

export function useAdminVehicles() {
  const filters = reactive({ lineId: '', keyword: '', status: '' })
  const lines = ref([])
  const vehicles = ref([])
  const vehiclesTotal = ref(0)
  const loading = ref(false)
  const error = ref(null)
  const selectedVehicle = ref(null)
  const detailLoading = ref(false)
  const detailError = ref('')
  const routeStations = ref([])
  const stationsLoading = ref(false)
  const stationCache = new Map()

  const normalizeStation = (item) => ({ ...item, ...(item.station || {}) })

  const filteredVehicles = computed(() => {
    const keyword = filters.keyword.trim().toLowerCase()
    const status = filters.status.trim().toLowerCase()
    return vehicles.value.filter((vehicle) => {
      if (status && String(vehicle.status || '').toLowerCase() !== status) return false
      if (!keyword) return true
      return [vehicle.vehicle_code, vehicle.vehicle_id, vehicle.line_name, vehicle.service_no]
        .filter((value) => value !== null && value !== undefined)
        .some((value) => String(value).toLowerCase().includes(keyword))
    })
  })

  async function loadVehicles(options = {}) {
    loading.value = true
    error.value = null
    try {
      if (filters.lineId) {
        const response = await getVehiclesByLine(filters.lineId)
        vehicles.value = unwrapList(response, 'vehicles').filter((vehicle) => vehicle?.vehicle_id)
        vehiclesTotal.value = vehicles.value.length
      } else {
        const firstResponse = await getVehicles({ page: 1, limit: FETCH_LIMIT }, { timeout: BULK_TIMEOUT_MS })
        const firstList = unwrapList(firstResponse, 'vehicles')
        const firstData = unwrapData(firstResponse, {}) || {}
        const total = Number(firstData.total ?? firstList.length)
        const totalPages = Math.max(1, Math.ceil((Number.isFinite(total) ? total : firstList.length) / FETCH_LIMIT))
        const pageCount = Math.min(totalPages, Math.ceil(MAX_VEHICLES / FETCH_LIMIT))
        const restResponses = pageCount > 1
          ? await Promise.all(
            Array.from({ length: pageCount - 1 }, (_, index) =>
              getVehicles({ page: index + 2, limit: FETCH_LIMIT }, { timeout: BULK_TIMEOUT_MS }))
          )
          : []
        vehicles.value = [firstList, ...restResponses.map((response) => unwrapList(response, 'vehicles'))]
          .flat()
          .filter((vehicle) => vehicle?.vehicle_id)
        vehiclesTotal.value = Number.isFinite(total) && total > 0 ? total : vehicles.value.length
      }
      if (selectedVehicle.value) {
        const match = vehicles.value.find(
          (vehicle) => String(vehicle.vehicle_id) === String(selectedVehicle.value.vehicle_id)
        )
        if (match) selectedVehicle.value = { ...selectedVehicle.value, ...match }
      }
    } catch (loadError) {
      vehicles.value = []
      error.value = toError(loadError, '车辆数据加载失败')
      selectedVehicle.value = null
    } finally {
      loading.value = false
    }
    if (options.selectFirst && !selectedVehicle.value && vehicles.value.length) {
      await selectVehicle(vehicles.value[0])
    }
  }

  async function refreshRealtime() {
    loading.value = true
    error.value = null
    try {
      const response = await getRealtimeVehicles(filters.lineId ? { line_id: filters.lineId } : {})
      vehicles.value = unwrapList(response, 'vehicles').filter((vehicle) => vehicle?.vehicle_id)
      if (selectedVehicle.value) {
        const match = vehicles.value.find(
          (vehicle) => String(vehicle.vehicle_id) === String(selectedVehicle.value.vehicle_id)
        )
        if (match) selectedVehicle.value = { ...selectedVehicle.value, ...match }
      }
    } catch (refreshError) {
      error.value = toError(refreshError, '实时车辆加载失败')
    } finally {
      loading.value = false
    }
  }

  async function loadRouteStations(lineId) {
    if (!lineId && lineId !== 0) {
      routeStations.value = []
      return
    }
    const key = String(lineId)
    if (stationCache.has(key)) {
      routeStations.value = stationCache.get(key)
      return
    }
    stationsLoading.value = true
    try {
      const response = await getLineStations(lineId)
      const list = unwrapList(response, 'stations').map(normalizeStation)
      stationCache.set(key, list)
      routeStations.value = list
    } catch {
      routeStations.value = []
    } finally {
      stationsLoading.value = false
    }
  }

  async function selectVehicle(vehicle) {
    if (!vehicle) return
    selectedVehicle.value = { ...vehicle }
    detailError.value = ''
    detailLoading.value = true
    loadRouteStations(vehicle.line_id)
    try {
      const response = await getVehicleDetail(vehicle.vehicle_id)
      selectedVehicle.value = { ...vehicle, ...(unwrapData(response, {}) || {}) }
      if (selectedVehicle.value?.line_id) loadRouteStations(selectedVehicle.value.line_id)
    } catch (detailLoadError) {
      detailError.value = getApiErrorMessage(detailLoadError, '车辆详情加载失败')
    } finally {
      detailLoading.value = false
    }
  }

  function closeSelection() {
    selectedVehicle.value = null
    detailError.value = ''
    routeStations.value = []
  }

  async function createVehicleRecord(payload) {
    const response = await createVehicle(payload)
    const created = unwrapData(response, null)
    await loadVehicles()
    if (created?.vehicle_id) {
      const vehicle = vehicles.value.find(
        (item) => String(item.vehicle_id) === String(created.vehicle_id)
      ) || created
      await selectVehicle(vehicle)
    }
    return created
  }

  async function updateVehicleRecord(vehicleId, payload) {
    const response = await updateVehicle(vehicleId, payload)
    const updated = unwrapData(response, null)
    await loadVehicles()
    const vehicle = vehicles.value.find((item) => String(item.vehicle_id) === String(vehicleId))
      || { ...(selectedVehicle.value || {}), ...(updated || {}) }
    await selectVehicle(vehicle)
    return updated
  }

  async function deleteVehicleRecord(vehicleId) {
    const response = await deleteVehicle(vehicleId)
    closeSelection()
    await loadVehicles()
    return response
  }

  async function simulateStatus(vehicleId, payload) {
    const response = await updateVehicleStatus(vehicleId, payload)
    await selectVehicle(selectedVehicle.value || { vehicle_id: vehicleId })
    return response
  }

  async function loadLines() {
    try {
      lines.value = await fetchAllLines()
    } catch {
      lines.value = []
    }
  }

  watch(
    () => filters.lineId,
    () => {
      closeSelection()
      loadVehicles()
    }
  )

  onMounted(() => {
    loadLines()
    loadVehicles({ selectFirst: true })
  })

  return {
    filters,
    lines,
    vehicles,
    vehiclesTotal,
    filteredVehicles,
    loading,
    error,
    selectedVehicle,
    detailLoading,
    detailError,
    routeStations,
    stationsLoading,
    loadVehicles,
    refreshRealtime,
    selectVehicle,
    closeSelection,
    createVehicleRecord,
    updateVehicleRecord,
    deleteVehicleRecord,
    simulateStatus
  }
}
