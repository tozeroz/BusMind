/**
 * 文件：src/modules/admin/composables/useAdminStations.js
 * 用途：单条线路的站点管理（站序、增删、站点资料编辑）。
 * 存放内容：线路站点读取、站点检索、站点资料 CRUD 与线路站点关系写操作。
 * 实现功能：支撑「编辑站点」抽屉中的 addStationToLine / updateLineStation / removeStationFromLine
 *           以及 createStation / updateStation / deleteStation。
 */
import { computed, ref } from 'vue'
import {
  addStationToLine,
  createStation,
  deleteStation,
  getLineStations,
  getStations,
  removeStationFromLine,
  updateLineStation,
  updateStation
} from '@/api/transit'
import { getApiErrorMessage, unwrapData, unwrapList } from '@/api/response'

const normalizeStation = (item) => ({ ...item, ...(item.station || {}) })
const byOrder = (a, b) =>
  Number(a.order_index ?? a.stop_sequence ?? 0) - Number(b.order_index ?? b.stop_sequence ?? 0)

export function useAdminStations(lineId) {
  const stations = ref([])
  const stationOptions = ref([])
  const loading = ref(false)
  const optionsLoading = ref(false)
  const submitting = ref(false)
  const error = ref('')
  const searchKeyword = ref('')

  const nextOrder = computed(() => {
    const max = stations.value.reduce(
      (value, station) => Math.max(value, Number(station.order_index ?? station.stop_sequence ?? 0)),
      0
    )
    return max + 1
  })

  async function loadStations() {
    if (!lineId) return
    loading.value = true
    error.value = ''
    try {
      const response = await getLineStations(lineId)
      stations.value = unwrapList(response, 'stations').map(normalizeStation).sort(byOrder)
    } catch (loadError) {
      error.value = getApiErrorMessage(loadError, '线路站点加载失败')
    } finally {
      loading.value = false
    }
  }

  async function searchOptions(keyword = '') {
    optionsLoading.value = true
    try {
      const response = await getStations({
        page: 1,
        limit: 50,
        ...(keyword.trim() ? { station_name: keyword.trim() } : {})
      })
      stationOptions.value = unwrapList(response, 'stations')
    } catch (searchError) {
      error.value = getApiErrorMessage(searchError, '站点检索失败')
      stationOptions.value = []
    } finally {
      optionsLoading.value = false
    }
  }

  async function addStation(payload) {
    submitting.value = true
    try {
      const response = await addStationToLine(lineId, payload)
      await loadStations()
      return unwrapData(response, null)
    } finally {
      submitting.value = false
    }
  }

  async function moveStation(station, orderIndex) {
    const lineStationId = station.line_station_id || station.id
    if (!lineStationId) throw new Error('缺少线路站点 ID，无法调整站序')
    submitting.value = true
    try {
      const response = await updateLineStation(lineStationId, { order_index: Number(orderIndex) })
      await loadStations()
      return response
    } finally {
      submitting.value = false
    }
  }

  async function removeStation(station) {
    const lineStationId = station.line_station_id || station.id
    if (!lineStationId) throw new Error('缺少线路站点 ID，无法移除站点')
    submitting.value = true
    try {
      const response = await removeStationFromLine(lineStationId)
      await loadStations()
      return response
    } finally {
      submitting.value = false
    }
  }

  async function saveStation(mode, station, payload) {
    submitting.value = true
    try {
      if (mode === 'create') {
        const response = await createStation(payload)
        const created = unwrapData(response, null)
        if (created && !stationOptions.value.some(
          (item) => String(item.station_id) === String(created.station_id)
        )) {
          stationOptions.value = [created, ...stationOptions.value]
        }
        return created
      }
      const stationId = station?.station_id
      if (!stationId) throw new Error('缺少站点 ID，无法保存站点')
      const response = await updateStation(stationId, payload)
      await loadStations()
      return unwrapData(response, null)
    } finally {
      submitting.value = false
    }
  }

  async function removeStationRecord(station) {
    submitting.value = true
    try {
      const response = await deleteStation(station.station_id)
      await loadStations()
      stationOptions.value = stationOptions.value.filter(
        (item) => String(item.station_id) !== String(station.station_id)
      )
      return response
    } finally {
      submitting.value = false
    }
  }

  return {
    stations,
    stationOptions,
    loading,
    optionsLoading,
    submitting,
    error,
    searchKeyword,
    nextOrder,
    loadStations,
    searchOptions,
    addStation,
    moveStation,
    removeStation,
    saveStation,
    removeStationRecord
  }
}
