/**
 * 文件：src/modules/map/utils/routeSegment.js
 * 用途：把「上车站—下车站」区间截取逻辑从 BusMap.vue 抽成纯函数，便于单元测试。
 * 说明：只做坐标计算，不接触地图实例，也不改变任何事实数据。
 */

export const SEGMENT_MATCH_TOLERANCE = 0.006

export function isValidCoordinate(coordinate) {
  return Array.isArray(coordinate)
    && coordinate.length >= 2
    && Number.isFinite(Number(coordinate[0]))
    && Number.isFinite(Number(coordinate[1]))
}

export function coordinateDistance(first, second) {
  if (!first || !second) return Infinity
  const latitudeScale = Math.cos((first[1] * Math.PI) / 180)
  const deltaLng = (second[0] - first[0]) * latitudeScale
  const deltaLat = second[1] - first[1]
  return Math.sqrt(deltaLng * deltaLng + deltaLat * deltaLat)
}

/** 返回离目标点最近的线路顶点下标；没有合法顶点时返回 -1。 */
export function nearestRouteVertexIndex(coordinates, target) {
  if (!target || !coordinates?.length) return -1
  const latitudeScale = Math.cos((target[1] * Math.PI) / 180)
  let nearestIndex = -1
  let nearestDistance = Infinity
  coordinates.forEach((coordinate, index) => {
    if (!isValidCoordinate(coordinate)) return
    const deltaLng = (Number(coordinate[0]) - target[0]) * latitudeScale
    const deltaLat = Number(coordinate[1]) - target[1]
    const distance = deltaLng * deltaLng + deltaLat * deltaLat
    if (distance < nearestDistance) {
      nearestDistance = distance
      nearestIndex = index
    }
  })
  return nearestIndex
}

/**
 * 截取上车站到下车站之间的线路顶点。
 * 站点离线路太远（> tolerance）、或两端落在同一顶点时返回 null，由调用方回退。
 */
export function sliceRidingSegment(
  coordinates,
  boardingCoordinate,
  alightingCoordinate,
  tolerance = SEGMENT_MATCH_TOLERANCE
) {
  if (!coordinates?.length || !boardingCoordinate || !alightingCoordinate) return null
  const boardingIndex = nearestRouteVertexIndex(coordinates, boardingCoordinate)
  const alightingIndex = nearestRouteVertexIndex(coordinates, alightingCoordinate)
  if (boardingIndex < 0 || alightingIndex < 0) return null
  if (coordinateDistance(coordinates[boardingIndex], boardingCoordinate) > tolerance) return null
  if (coordinateDistance(coordinates[alightingIndex], alightingCoordinate) > tolerance) return null
  const start = Math.min(boardingIndex, alightingIndex)
  const end = Math.max(boardingIndex, alightingIndex)
  const sliced = coordinates.slice(start, end + 1)
  return sliced.length >= 2 ? sliced : null
}

/**
 * 解析站点坐标：支持 {longitude,latitude}、{lng,lat}、[lng,lat]，或只给站号时由回调反查。
 */
export function stationCoordinate(station, resolveById = null) {
  if (!station) return null
  if (Array.isArray(station)) {
    return isValidCoordinate(station) ? [Number(station[0]), Number(station[1])] : null
  }
  if (isValidCoordinate(station.coordinates)) {
    return [Number(station.coordinates[0]), Number(station.coordinates[1])]
  }
  const lng = Number(station.longitude ?? station.lng ?? station.lon)
  const lat = Number(station.latitude ?? station.lat)
  if (Number.isFinite(lng) && Number.isFinite(lat)) return [lng, lat]
  if (!resolveById) return null
  const stopId = station.station_id ?? station.stop_id ?? station.id
  return resolveById(stopId)
}
