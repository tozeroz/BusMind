<!--
  文件：src/modules/map/components/BusMap.vue
  用途：实现地图业务模块中的地图展示与交互组件。
  存放内容：地图实例、图层、站点线路数据以及地图交互代码。
  实现功能：集中实现公交地图渲染、选中、高亮、定位和数据刷新能力。
-->
<template>
  <div class="bus-map-wrapper">
    <div ref="mapContainer" class="bus-map"></div>
    <div v-if="isMapLoading" class="map-loading-overlay" role="status" aria-live="polite">
      <span class="map-loading-spinner" aria-hidden="true"></span>
      <strong>地图加载中</strong>
      <p>{{ mapLoadingText }}</p>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import maplibregl from 'maplibre-gl'
import { Protocol } from 'pmtiles'
import 'maplibre-gl/dist/maplibre-gl.css'

import { getMapLines, getMapStations, getRoadSegments } from '@/api/map'
import { getLocationMapStations } from '@/api/location'
import { getRealtimeVehicles } from '@/api/vehicle'
import { createProtomapsStyle } from '@/modules/map/constants/map-style'
import { PRIORITY_BUS_STOP_CODES } from '@/modules/map/constants/priority-stops'

const emit = defineEmits(['select-stop', 'select-stop-destination', 'select-route', 'load-error', 'initial-data-loaded', 'vehicles-updated', 'blank-click'])

const mapContainer = ref(null)
const isTrafficHeatmapVisible = ref(false)
const isMapLoading = ref(true)
const mapLoadingText = ref('正在加载地图站点数据…')
let map = null
let pmtilesProtocol = null
let busStops = []
let busStopsGeoJSON = {
  type: 'FeatureCollection',
  features: []
}
let busRoutesGeoJSON = {
  type: 'FeatureCollection',
  features: []
}
let busRoutesLoaded = false
let routesLoadPromise = null
let isStopBoundsFitted = false
let selectedStopForRoutes = null
let selectedStopFeatureId = null
let areRoutesVisible = false
let areStopsVisible = true
let areVehiclesVisible = false
let vehicleRefreshTimer = null
let vehicleLineFilter = null
// 选中线路的运行方向提示：沿线路匀速移动的小箭头
let directionFrame = null
let directionRoute = null
let directionPhase = 0
const DIRECTION_SPACING_M = 220
const DIRECTION_SPEED_MPS = 45

const emptyFeatureCollection = {
  type: 'FeatureCollection',
  features: []
}

const mapDataCache = globalThis.__busmindMapDataCache || {
  stops: null,
  lines: null,
  stopsPromise: null,
  linesPromise: null
}
if (!Object.prototype.hasOwnProperty.call(mapDataCache, 'lines')) mapDataCache.lines = null
if (!Object.prototype.hasOwnProperty.call(mapDataCache, 'linesPromise')) mapDataCache.linesPromise = null
globalThis.__busmindMapDataCache = mapDataCache

const routeRed = '#0D0D0E'
const routeMuted = '#2A2A2C'
const routePalette = ['#2A2A2C', '#33333A', '#3B3B41', '#262629', '#44444A', '#4E4E54', '#585860', '#62626A', '#6C6C74']
// 车辆按线路着色：在纸面墨色体系里选一组低饱和但彼此可辨的颜色。
const vehiclePalette = ['#1F5FBF', '#C2410C', '#2F7D4F', '#6D28D9', '#B21E5A', '#0E7490', '#A16207', '#4B5563']
const routeColorExpression = '#232326'
const routeBg = '#F3F1EB'
// 站点统一图标：纸白圆面 + 墨色描边，不再按优先站/枢纽区分。
const stopSurfaceColor = '#FBFAF7'
const stopStroke = '#0D0D0E'
const stopMutedStroke = '#6B6B6E'
const stopsOpacityByZoom = ['interpolate', ['linear'], ['zoom'], 9, 1, 15, 1]
const stopsDimmedOpacityByZoom = ['interpolate', ['linear'], ['zoom'], 9, 0.45, 15, 0.45]
const stopLabelsOpacityByZoom = ['interpolate', ['linear'], ['zoom'], 15, 1, 16, 1, 17, 1]
const stopLabelsDimmedOpacityByZoom = ['interpolate', ['linear'], ['zoom'], 15, 0.3, 16, 0.3, 17, 0.3]

function isRetryableError(error) {
  // Network-level failures (no response received) are worth retrying.
  if (!error?.response) return true
  // 5xx may be transient (overload, gateway hiccup). 4xx is a caller mistake —
  // retrying just multiplies the noise and the server load.
  const status = error.response.status
  return status >= 500 && status < 600
}

async function runWithRetry(fn, attempts = 3, delayMs = 400) {
  let lastError = null
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    try {
      return await fn()
    } catch (error) {
      lastError = error
      if (attempt >= attempts) break
      if (!isRetryableError(error)) break
      await new Promise((resolve) => setTimeout(resolve, delayMs * attempt))
    }
  }
  throw lastError
}

function getSource(sourceId) {
  return map && map.getSource(sourceId)
}

function setSourceData(sourceId, data) {
  const source = getSource(sourceId)
  if (source) source.setData(data)
}

function setLayerPaintProperty(layerId, property, value) {
  if (map && map.getLayer(layerId)) map.setPaintProperty(layerId, property, value)
}

function setStopsDimmed(isDimmed) {
  setLayerPaintProperty('stops', 'circle-opacity', isDimmed ? stopsDimmedOpacityByZoom : stopsOpacityByZoom)
  setLayerPaintProperty('stop-labels', 'text-opacity', isDimmed ? stopLabelsDimmedOpacityByZoom : stopLabelsOpacityByZoom)
}
function setSelectedStopState(stopId) {
  if (!map || !map.getSource('stops')) return

  if (selectedStopFeatureId !== null) {
    map.setFeatureState({ source: 'stops', id: String(selectedStopFeatureId) }, { selected: false })
  }

  selectedStopFeatureId = stopId === undefined || stopId === null ? null : String(stopId)

  if (selectedStopFeatureId !== null) {
    map.setFeatureState({ source: 'stops', id: selectedStopFeatureId }, { selected: true })
  }
}

function createFeatureCollection(features) {
  return {
    type: 'FeatureCollection',
    features: features || []
  }
}

function coordinatesMatch(first, second) {
  return Math.abs(first[0] - second[0]) < 0.0002 && Math.abs(first[1] - second[1]) < 0.0002
}

function routeStopFeatures(routeCoordinates) {
  const features = []

  busStopsGeoJSON.features.forEach((feature) => {
    const stopCoordinate = feature.geometry.coordinates
    const isOnRoute = routeCoordinates.some((coordinate) => coordinatesMatch(coordinate, stopCoordinate))

    if (isOnRoute) features.push(feature)
  })

  return features
}

function normalizeRouteValues(routes) {
  const normalizeItems = (value) => {
    if (Array.isArray(value)) return value.flatMap((item) => normalizeItems(item))
    if (value === undefined || value === null) return []

    const text = String(value).trim()
    if (!text) return []

    if (text.startsWith('[') && text.endsWith(']')) {
      try {
        const parsed = JSON.parse(text)
        return normalizeItems(parsed)
      } catch {
        // Fall through to delimiter splitting for loosely formatted arrays.
      }
    }

    return text
      .replace(/[\[\]"']/g, '')
      .split(/[|,\/]/)
      .map((item) => item.trim())
      .filter(Boolean)
  }

  return new Set(normalizeItems(routes).map((item) => String(item).toLowerCase()))
}
function routeFeatureMatchesValues(feature, values) {
  if (!values.size) return false

  const properties = feature.properties || {}
  const candidates = [
    properties.line_id,
    properties.line_name,
    properties.line_code,
    properties.service_no
  ]

  return candidates.some((item) => values.has(String(item || '').toLowerCase()))
}

function resolveStop(stopOrId) {
  if (stopOrId === undefined || stopOrId === null) return null

  const stopId = typeof stopOrId === 'object'
    ? (stopOrId.stop_id ?? stopOrId.station_id ?? stopOrId.id)
    : stopOrId
  const knownStop = busStops.find((item) => String(item.stop_id) === String(stopId))

  if (typeof stopOrId === 'object') {
    return knownStop ? { ...knownStop, ...stopOrId } : stopOrId
  }
  return knownStop || null
}

function stopCoordinate(stop) {
  const lng = Number(stop?.lng ?? stop?.longitude)
  const lat = Number(stop?.lat ?? stop?.latitude)
  if (!Number.isFinite(lng) || !Number.isFinite(lat)) return null
  return [lng, lat]
}

function routeFeatureContainsStop(feature, stop) {
  const coordinates = feature.geometry?.coordinates || []
  const coordinate = stopCoordinate(stop)
  if (!coordinate) return false
  return coordinates.some((routeCoordinate) => coordinatesMatch(routeCoordinate, coordinate))
}

function reachableRouteFeatures(stop) {
  const resolvedStop = resolveStop(stop)
  if (!resolvedStop) return []

  const routeValues = normalizeRouteValues([...(resolvedStop.passing_routes || []), ...(resolvedStop.line_ids || [])])
  const matchedByRoute = busRoutesGeoJSON.features.filter((feature) => routeFeatureMatchesValues(feature, routeValues))
  const matchedAndPassing = matchedByRoute.filter((feature) => routeFeatureContainsStop(feature, resolvedStop))

  if (matchedAndPassing.length) return matchedAndPassing

  const matchedByCoordinate = busRoutesGeoJSON.features.filter((feature) => routeFeatureContainsStop(feature, resolvedStop))
  if (matchedByCoordinate.length) return matchedByCoordinate

  return matchedByRoute
}

function findRouteFeature(routeId) {
  const id = Number(routeId)
  return busRoutesGeoJSON.features.find((feature) => {
    return Number(feature.id) === id || Number(feature.properties.line_id) === id
  })
}

function findStopFeature(stopId) {
  return busStopsGeoJSON.features.find((feature) => String(feature.properties.stop_id) === String(stopId))
}

function getStopRoutes(stopId) {
  const stop = resolveStop(stopId)
  const stopFeature = findStopFeature(stop?.stop_id ?? stopId)
  if (!stopFeature) return []
  if (!stop) return []
  return reachableRouteFeatures(stop)
}

function clearSelection() {
  hideTrafficHeatmap()
  selectedStopForRoutes = null
  areRoutesVisible = false
  setSelectedStopState(null)
  setStopsDimmed(false)
  setSourceData('routes', emptyFeatureCollection)
  setSourceData('routes-path', emptyFeatureCollection)
  setSourceData('stops-highlight', emptyFeatureCollection)
  setSourceData('stops-highlight-selected', emptyFeatureCollection)
}

function highlightRoute(feature, options = {}) {
  hideTrafficHeatmap()
  const preservedStopId = options.preserveStopId ?? null
  const preservedStopFeature = preservedStopId !== null
    ? findStopFeature(preservedStopId)
    : null

  selectedStopForRoutes = null
  setSelectedStopState(preservedStopId)
  setStopsDimmed(true)
  const routeCoordinates = feature.geometry.coordinates
  setSourceData('routes', emptyFeatureCollection)
  setSourceData('routes-path', createFeatureCollection([feature]))
  setSourceData('stops-highlight', createFeatureCollection(routeStopFeatures(routeCoordinates)))
  setSourceData(
    'stops-highlight-selected',
    preservedStopFeature ? createFeatureCollection([preservedStopFeature]) : emptyFeatureCollection
  )
}

function highlightStop(stopId) {
  hideTrafficHeatmap()
  selectedStopForRoutes = null
  setSelectedStopState(stopId)
  setStopsDimmed(false)
  const feature = findStopFeature(stopId)
  setSourceData('routes', emptyFeatureCollection)
  setSourceData('routes-path', emptyFeatureCollection)
  setSourceData('stops-highlight', emptyFeatureCollection)
  setSourceData('stops-highlight-selected', feature ? createFeatureCollection([feature]) : emptyFeatureCollection)
}

function highlightStopReachableRoutes(stop) {
  hideTrafficHeatmap()
  const resolvedStop = resolveStop(stop)
  if (!resolvedStop) return []

  selectedStopForRoutes = resolvedStop
  setSelectedStopState(resolvedStop.stop_id)
  setStopsDimmed(true)
  const feature = findStopFeature(resolvedStop.stop_id)
  const routes = reachableRouteFeatures(resolvedStop)

  setSourceData('routes', createFeatureCollection(routes))
  setSourceData('routes-path', emptyFeatureCollection)
  setSourceData('stops-highlight', emptyFeatureCollection)
  setSourceData('stops-highlight-selected', feature ? createFeatureCollection([feature]) : emptyFeatureCollection)

  return routes
}

function getFocusPadding() {
  const canvasRect = map.getCanvas().getBoundingClientRect()
  const leftPanel = document.querySelector('.map-info-dock, .map-mini-toggle')
  const rightPanel = document.querySelector('.map-chart-card')
  const leftRect = leftPanel ? leftPanel.getBoundingClientRect() : null
  const rightRect = rightPanel ? rightPanel.getBoundingClientRect() : null
  const isDesktop = canvasRect.width >= 900
  const sideGap = isDesktop ? 48 : 28
  const leftPadding = leftRect ? Math.max(36, leftRect.right - canvasRect.left + sideGap) : 36
  const rightPadding = rightRect ? Math.max(36, canvasRect.right - rightRect.left + sideGap) : 36

  return {
    top: 96,
    right: isDesktop ? rightPadding : 36,
    bottom: canvasRect.height >= 700 ? 120 : 72,
    left: isDesktop ? leftPadding : 36
  }
}

function buildBounds(coordinates) {
  if (!coordinates.length) return null

  return coordinates.reduce(
    (bounds, coordinate) => bounds.extend(coordinate),
    new maplibregl.LngLatBounds(coordinates[0], coordinates[0])
  )
}

function focusOnCoordinates(coordinates, maxZoom, duration) {
  if (!map || !coordinates.length) return

  if (coordinates.length === 1) {
    const lng = coordinates[0][0]
    const lat = coordinates[0][1]
    const delta = 0.0024
    const pointBounds = new maplibregl.LngLatBounds(
      [lng - delta, lat - delta],
      [lng + delta, lat + delta]
    )

    map.fitBounds(pointBounds, {
      padding: getFocusPadding(),
      maxZoom: maxZoom || 15,
      duration: duration === 0 ? 0 : 700,
      essential: true
    })
    return
  }

  const bounds = buildBounds(coordinates)
  if (!bounds) return

  map.fitBounds(bounds, {
    padding: getFocusPadding(),
    maxZoom: maxZoom || 14,
    duration: duration === 0 ? 0 : 700,
    essential: true
  })
}

function scheduleFocusOnCoordinates(coordinates, maxZoom) {
  window.requestAnimationFrame(() => {
    window.requestAnimationFrame(() => {
      focusOnCoordinates(coordinates, maxZoom)
    })
  })
}

function fitStopBounds() {
  const coordinates = busStopsGeoJSON.features.map((feature) => feature.geometry.coordinates)
  focusOnCoordinates(coordinates, 13.4, 0)
}

function routeColorForLine(line) {
  const colorKey = Number(line.line_id) || String(line.service_no || line.line_code || line.line_name || '').split('').reduce((sum, char) => sum + char.charCodeAt(0), 0)
  return routePalette[Math.abs(colorKey) % routePalette.length]
}

function routeFeatureCoordinates(features) {
  return features.flatMap((feature) => feature.geometry?.coordinates || [])
}

function isValidCoordinate(coordinate) {
  return Array.isArray(coordinate)
    && coordinate.length >= 2
    && Number.isFinite(Number(coordinate[0]))
    && Number.isFinite(Number(coordinate[1]))
}

function normalizeCoordinates(coordinates) {
  return coordinates
    .filter(isValidCoordinate)
    .map((coordinate) => [Number(coordinate[0]), Number(coordinate[1])])
    .filter((coordinate, index, items) => {
      if (index === 0) return true
      const previous = items[index - 1]
      return coordinate[0] !== previous[0] || coordinate[1] !== previous[1]
    })
}

function coordinatesConnect(first, second) {
  if (!first || !second) return false
  return Math.abs(first[0] - second[0]) < 0.000001 && Math.abs(first[1] - second[1]) < 0.000001
}

const METERS_PER_DEGREE_LAT = 111320

function planarDistanceMeters(a, b) {
  const midLat = ((a[1] + b[1]) / 2) * (Math.PI / 180)
  const dx = (a[0] - b[0]) * METERS_PER_DEGREE_LAT * Math.cos(midLat)
  const dy = (a[1] - b[1]) * METERS_PER_DEGREE_LAT
  return Math.hypot(dx, dy)
}

/** 去掉重复点与过密的点，避免平滑时把 GPS 抖动放大成锯齿。 */
function dedupeCoordinates(points, minMeters = 4) {
  if (!points.length) return points
  const kept = [points[0]]
  for (let index = 1; index < points.length; index += 1) {
    if (planarDistanceMeters(kept[kept.length - 1], points[index]) >= minMeters) kept.push(points[index])
  }
  const last = points[points.length - 1]
  if (planarDistanceMeters(kept[kept.length - 1], last) > 0.5) kept.push(last)
  return kept
}

/**
 * 向心 Catmull-Rom（alpha = 0.5）：曲线严格穿过每个原始折点，
 * 既能把折线抹顺，又不会像切角算法那样把线拉离线站点。
 */
function centripetalCatmullRom(points, samplesPerSegment = 6) {
  if (points.length < 3) return points
  const result = [points[0]]
  const dist = (a, b) => Math.max(1e-6, Math.sqrt(planarDistanceMeters(a, b)))

  for (let index = 0; index < points.length - 1; index += 1) {
    const p0 = points[index - 1] || points[index]
    const p1 = points[index]
    const p2 = points[index + 1]
    const p3 = points[index + 2] || points[index + 1]

    const t0 = 0
    const t1 = t0 + dist(p0, p1)
    const t2 = t1 + dist(p1, p2)
    const t3 = t2 + dist(p2, p3)

    let prev = p1
    for (let step = 1; step <= samplesPerSegment; step += 1) {
      const t = t1 + ((t2 - t1) * step) / samplesPerSegment
      const lerp = (a, b, ta, tb) => {
        const weight = (t - ta) / (tb - ta)
        return [a[0] + (b[0] - a[0]) * weight, a[1] + (b[1] - a[1]) * weight]
      }
      const a1 = lerp(p0, p1, t0, t1)
      const a2 = lerp(p1, p2, t1, t2)
      const a3 = lerp(p2, p3, t2, t3)
      const b1 = lerp(a1, a2, t0, t2)
      const b2 = lerp(a2, a3, t1, t3)
      const next = lerp(b1, b2, t1, t2)
      if (planarDistanceMeters(prev, next) > 0.5) result.push(next)
      prev = next
    }
  }

  return result
}

function smoothRouteCoordinates(coordinates, options = {}) {
  const points = normalizeCoordinates(coordinates)
  if (points.length < 2) return points

  const cleaned = dedupeCoordinates(points, Number(options.minMeters) || 4)
  if (cleaned.length < 3) return cleaned

  // 点数越多采样越少，避免全量线路时几何膨胀；采样点始终穿过原始折点。
  const samples = Number(options.iterations)
    ? Math.max(3, Number(options.iterations) * 2)
    : (cleaned.length > 800 ? 4 : cleaned.length > 200 ? 6 : 8)
  return centripetalCatmullRom(cleaned, samples)
}

// ---------------------- 热力分段贴合线路 ----------------------

function nearestPointOnSegment(point, from, to) {
  const latScale = METERS_PER_DEGREE_LAT
  const lonScale = METERS_PER_DEGREE_LAT * Math.cos((point[1] * Math.PI) / 180)
  const ax = (from[0] - point[0]) * lonScale
  const ay = (from[1] - point[1]) * latScale
  const bx = (to[0] - point[0]) * lonScale
  const by = (to[1] - point[1]) * latScale
  const dx = bx - ax
  const dy = by - ay
  const lengthSquared = dx * dx + dy * dy
  const t = lengthSquared > 0 ? Math.min(1, Math.max(0, -(ax * dx + ay * dy) / lengthSquared)) : 0
  return {
    t,
    distance: Math.hypot(ax + dx * t, ay + dy * t)
  }
}

/** 把一个点投影到折线上，返回最近的点、所在段序号与段内比例。 */
function projectOntoPolyline(point, coordinates) {
  let best = null
  for (let index = 0; index < coordinates.length - 1; index += 1) {
    const from = coordinates[index]
    const to = coordinates[index + 1]
    const candidate = nearestPointOnSegment(point, from, to)
    if (!best || candidate.distance < best.distance) {
      best = {
        index,
        t: candidate.t,
        distance: candidate.distance,
        point: [
          from[0] + (to[0] - from[0]) * candidate.t,
          from[1] + (to[1] - from[1]) * candidate.t
        ]
      }
    }
  }
  return best
}

/** 截取折线上 [start, end] 之间的一段，方向与起终点一致。 */
function slicePolylineBetween(coordinates, start, end) {
  if (!start || !end) return []
  const forward = start.index < end.index || (start.index === end.index && start.t <= end.t)
  const from = forward ? start : end
  const to = forward ? end : start

  const slice = [from.point]
  for (let index = from.index + 1; index <= to.index; index += 1) slice.push(coordinates[index])
  slice.push(to.point)
  return dedupeCoordinates(slice, 2)
}

/** 把道路热力分段吸附到当前显示的线路几何上，保证热力带与线路完全重合。 */
function snapSegmentToRoute(segment, coordinates) {
  const lineId = Number(segment?.line_id)
  if (!Number.isInteger(lineId) || lineId <= 0) return []
  const routeFeature = findRouteFeature(lineId)
  const routeCoordinates = routeFeature?.geometry?.coordinates
  if (!Array.isArray(routeCoordinates) || routeCoordinates.length < 2) return []

  const start = projectOntoPolyline(coordinates[0], routeCoordinates)
  const end = projectOntoPolyline(coordinates[coordinates.length - 1], routeCoordinates)
  if (!start || !end) return []
  // 离线路太远的匹配（> 60m）说明吸附到了别的道路，宁可不画也不画偏。
  if (start.distance > 60 || end.distance > 60) return []

  // 投影跨度校验：分段本身只有几十到几百米，若两端投影在线路上相隔过远，
  // 说明吸附到了环线/对向车道，强行截取会在原路线上"多出一大段"，直接丢弃。
  const lengths = cumulativeLengths(routeCoordinates)
  const distanceAt = (projection) => {
    const index = Math.min(projection.index, lengths.length - 2)
    return lengths[index] + (lengths[index + 1] - lengths[index]) * projection.t
  }
  const spanMeters = Math.abs(distanceAt(start) - distanceAt(end))
  const segmentMeters = coordinates.reduce((sum, point, index) => (
    index === 0 ? 0 : sum + planarDistanceMeters(coordinates[index - 1], point)
  ), 0)
  if (spanMeters > Math.max(600, segmentMeters * 2.5)) return []

  const slice = slicePolylineBetween(routeCoordinates, start, end)
  return slice.length >= 2 ? slice : []
}

function addRouteSources() {
  if (map.getSource('routes')) return

  map.addSource('routes', {
    type: 'geojson',
    promoteId: 'line_id',
    data: emptyFeatureCollection
  })

  map.addSource('routes-path', {
    type: 'geojson',
    promoteId: 'line_id',
    data: emptyFeatureCollection
  })

  map.addSource('traffic-heatmap', {
    type: 'geojson',
    data: emptyFeatureCollection
  })
}

function addRouteLayers() {
  map.addLayer({
    id: 'routes-bg',
    type: 'line',
    source: 'routes',
    layout: {
      'line-cap': 'round',
      'line-join': 'round'
    },
    paint: {
      'line-color': '#F3F1EB',
      'line-width': ['interpolate', ['linear'], ['zoom'], 10, 2.4, 14, 3.4, 17, 4.6],
      'line-opacity': 1,
      'line-blur': ['interpolate', ['linear'], ['zoom'], 10, 0.08, 17, 0.18]
    }
  })

  map.addLayer({
    id: 'routes',
    type: 'line',
    source: 'routes',
    layout: {
      'line-cap': 'round',
      'line-join': 'round'
    },
    paint: {
      'line-color': routeColorExpression,
      'line-width': ['interpolate', ['linear'], ['zoom'], 10, 1.1, 14, 1.6, 17, 2.2],
      'line-opacity': 1,
      'line-blur': ['interpolate', ['linear'], ['zoom'], 10, 0, 17, 0.08]
    }
  })

  map.addLayer({
    id: 'routes-hit',
    type: 'line',
    source: 'routes',
    layout: {
      'line-cap': 'round',
      'line-join': 'round'
    },
    paint: {
      'line-color': '#000000',
      'line-width': ['interpolate', ['linear'], ['zoom'], 10, 18, 14, 26, 17, 34],
      'line-opacity': 0.01
    }
  })

  map.addLayer({
    id: 'route-arrows',
    type: 'symbol',
    source: 'routes',
    minzoom: 12,
    layout: {
      // 静态箭头全部隐藏：只在聚焦单条线路时用动画箭头表示方向。
      'visibility': 'none',
      'symbol-placement': 'line',
      'symbol-spacing': 180,
      'text-field': '>',
      'text-size': ['interpolate', ['linear'], ['zoom'], 12, 10, 16, 13],
      'text-keep-upright': false,
      'text-allow-overlap': true,
      'text-ignore-placement': true
    },
    paint: {
      'text-color': routeColorExpression,
      'text-halo-color': '#F3F1EB',
      'text-halo-width': 0.8,
      'text-opacity': 1
    }
  })

  map.addLayer({
    id: 'routes-path-bg',
    type: 'line',
    source: 'routes-path',
    layout: {
      'line-cap': 'round',
      'line-join': 'round'
    },
    paint: {
      'line-color': '#F3F1EB',
      'line-width': ['interpolate', ['linear'], ['zoom'], 10, 3, 14, 4.2, 17, 5.6],
      'line-opacity': 1,
      'line-blur': ['interpolate', ['linear'], ['zoom'], 10, 0.08, 17, 0.16]
    }
  })

  map.addLayer({
    id: 'routes-path',
    type: 'line',
    source: 'routes-path',
    layout: {
      'line-cap': 'round',
      'line-join': 'round'
    },
    paint: {
      'line-color': routeColorExpression,
      'line-width': ['interpolate', ['linear'], ['zoom'], 10, 1.6, 14, 2.4, 17, 3.2],
      'line-opacity': 1,
      'line-blur': ['interpolate', ['linear'], ['zoom'], 10, 0, 17, 0.02]
    }
  })

  map.addLayer({
    id: 'route-path-arrows',
    type: 'symbol',
    source: 'routes-path',
    minzoom: 12,
    layout: {
      'symbol-placement': 'line',
      'symbol-spacing': 150,
      'text-field': '>',
      'text-size': ['interpolate', ['linear'], ['zoom'], 12, 11, 16, 14],
      'text-keep-upright': false,
      'text-allow-overlap': true,
      'text-ignore-placement': true
    },
    paint: {
      'text-color': routeColorExpression,
      'text-halo-color': '#F3F1EB',
      'text-halo-width': 1,
      'text-opacity': 1
    }
  })
}

function addTrafficHeatmapLayers() {
  // 热力带比线路略宽一点点：底衬 + 彩色带都贴在线路上，避免"一半在路外"。
  map.addLayer({
    id: 'traffic-heatmap-bg',
    type: 'line',
    source: 'traffic-heatmap',
    layout: {
      'line-cap': 'round',
      'line-join': 'round'
    },
    paint: {
      'line-color': '#FBFAF7',
      'line-width': ['interpolate', ['linear'], ['zoom'], 10, 3.4, 14, 5.6, 17, 7.6],
      'line-opacity': 0.95
    }
  })

  map.addLayer({
    id: 'traffic-heatmap',
    type: 'line',
    source: 'traffic-heatmap',
    layout: {
      'line-cap': 'round',
      'line-join': 'round'
    },
    paint: {
      'line-color': ['coalesce', ['get', 'heat_color'], '#9CA3AF'],
      'line-width': ['interpolate', ['linear'], ['zoom'], 10, 2.2, 14, 4, 17, 5.6],
      'line-opacity': ['case', ['boolean', ['get', 'is_stale'], false], 0.7, 0.98]
    }
  })
}

function addStopSources() {
  if (map.getSource('stops')) return

  map.addSource('stops', {
    type: 'geojson',
    tolerance: 10,
    buffer: 0,
    promoteId: 'stop_id',
    data: busStopsGeoJSON
  })

  map.addSource('stops-highlight', {
    type: 'geojson',
    promoteId: 'stop_id',
    data: emptyFeatureCollection
  })

  map.addSource('stops-highlight-selected', {
    type: 'geojson',
    promoteId: 'stop_id',
    data: emptyFeatureCollection
  })
}

function addStopLayers() {
  // 点击热区：全缩放级别可用；半径随缩放收窄，密集站点时不至于一次点中三四个。
  map.addLayer({
    id: 'stops-hit',
    type: 'circle',
    source: 'stops',
    minzoom: 8,
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 9, 12, 10, 15, 13, 18, 16],
      'circle-color': '#000000',
      'circle-opacity': 0.01
    }
  })

  // 统一站点图标：所有站点（含枢纽、优先站）都是同一套纸色圆点 + 墨色描边，
  // 只随缩放等比放大，不再按 is_priority_stop / service_count 区分外观。
  map.addLayer({
    id: 'stops',
    type: 'circle',
    source: 'stops',
    minzoom: 8,
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 2.2, 12, 3, 15, 4.2, 18, 5.4],
      'circle-color': stopSurfaceColor,
      'circle-stroke-color': ['case', ['boolean', ['feature-state', 'selected'], false], '#0D0D0E', '#0D0D0E'],
      'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 9, 1, 15, 1.4, 18, 1.8],
      'circle-opacity': 1
    }
  })

  map.addLayer({
    id: 'stop-labels',
    type: 'symbol',
    source: 'stops',
    minzoom: 15,
    layout: {
      'text-field': ['step', ['zoom'], ['get', 'station_code'], 16, ['format', ['get', 'station_code'], { 'font-scale': 0.8 }, '\n', {}, ['get', 'stop_name'], { 'font-scale': 1 }]],
      'text-size': ['interpolate', ['linear'], ['zoom'], 15, 12, 17, 14],
      'text-anchor': 'left',
      'text-offset': [0.9, 0],
      'text-max-width': 14,
      'text-optional': true,
      'text-padding': 2,
      'text-allow-overlap': false,
      'text-ignore-placement': false
    },
    paint: {
      'text-color': '#101012',
      'text-halo-color': '#F3F1EB',
      'text-halo-width': 1.5,
      'text-halo-blur': 0.5,
      'text-opacity': stopLabelsOpacityByZoom
    }
  })

  // 可达站点：与基础图标同形状，只加一圈更粗的墨环表示"当前站点的可达范围"。
  map.addLayer({
    id: 'stops-highlight',
    type: 'circle',
    source: 'stops-highlight',
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 3.4, 12, 4.4, 15, 5.8, 18, 7],
      'circle-color': stopSurfaceColor,
      'circle-stroke-color': '#0D0D0E',
      'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 9, 1.8, 15, 2.2],
      'circle-opacity': 1
    }
  })

  map.addLayer({
    id: 'stops-highlight-selected',
    type: 'circle',
    source: 'stops-highlight-selected',
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10.5, 6, 12, 7, 14, 9, 17, 12],
      'circle-color': 'rgba(255,255,255,0)',
      'circle-stroke-color': stopStroke,
      'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 10.5, 1.2, 12, 1.6, 14, 2, 17, 2.6],
      'circle-opacity': 1
    }
  })
}

function lineColorForId(lineId) {
  const id = Number(lineId)
  if (!Number.isInteger(id) || id <= 0) return '#4B5563'
  return vehiclePalette[id % vehiclePalette.length]
}

function cumulativeLengths(coordinates) {
  const lengths = [0]
  for (let index = 1; index < coordinates.length; index += 1) {
    lengths.push(lengths[index - 1] + planarDistanceMeters(coordinates[index - 1], coordinates[index]))
  }
  return lengths
}

function pointAtDistance(coordinates, lengths, distance) {
  const total = lengths[lengths.length - 1]
  if (!Number.isFinite(total) || total <= 0) return null
  const target = ((distance % total) + total) % total
  let low = 0
  let high = lengths.length - 1
  while (low < high - 1) {
    const mid = Math.floor((low + high) / 2)
    if (lengths[mid] <= target) low = mid
    else high = mid
  }
  const from = coordinates[low]
  const to = coordinates[Math.min(low + 1, coordinates.length - 1)]
  const segmentLength = lengths[low + 1] - lengths[low] || 1
  const ratio = (target - lengths[low]) / segmentLength
  const point = [from[0] + (to[0] - from[0]) * ratio, from[1] + (to[1] - from[1]) * ratio]
  const bearing = (Math.atan2(to[0] - from[0], to[1] - from[1]) * 180) / Math.PI
  return { point, bearing }
}

function renderDirectionFrame() {
  if (!directionRoute || !map || !map.getSource('route-direction')) return
  const { coordinates, lengths, total } = directionRoute
  const features = []
  const count = Math.min(60, Math.max(3, Math.round(total / DIRECTION_SPACING_M)))
  const spacing = total / count
  for (let index = 0; index < count; index += 1) {
    const sampled = pointAtDistance(coordinates, lengths, directionPhase + index * spacing)
    if (!sampled) continue
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: sampled.point },
      properties: { ratio: 0 }
    })
  }
  setSourceData('route-direction', { type: 'FeatureCollection', features })
}

function tickDirection() {
  if (!directionRoute) return
  directionPhase += DIRECTION_SPEED_MPS / 60
  renderDirectionFrame()
  directionFrame = window.requestAnimationFrame(tickDirection)
}

function startDirectionAnimation(coordinates) {
  stopDirectionAnimation()
  const clean = normalizeCoordinates(coordinates)
  if (clean.length < 2 || !map || !map.getSource('route-direction')) return
  const lengths = cumulativeLengths(clean)
  const total = lengths[lengths.length - 1]
  if (!Number.isFinite(total) || total < 40) return
  directionRoute = { coordinates: clean, lengths, total }
  directionPhase = 0
  if (map.getLayer('route-direction-arrows')) {
    map.setLayoutProperty('route-direction-arrows', 'visibility', 'visible')
  }
  renderDirectionFrame()
  directionFrame = window.requestAnimationFrame(tickDirection)
}

function stopDirectionAnimation() {
  if (directionFrame) {
    window.cancelAnimationFrame(directionFrame)
    directionFrame = null
  }
  directionRoute = null
  directionPhase = 0
  if (map && map.getLayer('route-direction-arrows')) {
    map.setLayoutProperty('route-direction-arrows', 'visibility', 'none')
  }
  if (map && map.getSource('route-direction')) {
    setSourceData('route-direction', emptyFeatureCollection)
  }
}

function addDirectionLayer() {
  if (map.getSource('route-direction')) return
  // 选中线路用移动箭头表示方向，隐藏原来的静态箭头，避免两套叠加。
  if (map.getLayer('route-path-arrows')) {
    map.setLayoutProperty('route-path-arrows', 'visibility', 'none')
  }
  map.addSource('route-direction', {
    type: 'geojson',
    data: emptyFeatureCollection
  })
  map.addLayer({
    id: 'route-direction-arrows',
    type: 'circle',
    source: 'route-direction',
    layout: { visibility: 'none' },
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 2, 14, 3.2, 18, 4.4],
      'circle-color': '#0D0D0E',
      'circle-stroke-color': '#F3F1EB',
      'circle-stroke-width': 1.4,
      'circle-opacity': 0.92
    }
  })
}

function addJourneyMarkerLayers() {
  if (map.getSource('journey-markers')) return
  map.addSource('journey-markers', {
    type: 'geojson',
    data: emptyFeatureCollection
  })

  // 起点：实心墨点 + 外圈
  map.addLayer({
    id: 'journey-origin-ring',
    type: 'circle',
    source: 'journey-markers',
    filter: ['==', ['get', 'role'], 'origin'],
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 9, 17, 13],
      'circle-color': 'rgba(13, 13, 14, 0)',
      'circle-stroke-color': '#0D0D0E',
      'circle-stroke-width': 1.4,
      'circle-opacity': 0.85
    }
  })
  map.addLayer({
    id: 'journey-origin',
    type: 'circle',
    source: 'journey-markers',
    filter: ['==', ['get', 'role'], 'origin'],
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 4, 17, 6.5],
      'circle-color': '#0D0D0E',
      'circle-stroke-color': '#FBFAF7',
      'circle-stroke-width': 2
    }
  })

  // 目的地：空心白点 + 粗墨环 + 外圈
  map.addLayer({
    id: 'journey-destination-ring',
    type: 'circle',
    source: 'journey-markers',
    filter: ['==', ['get', 'role'], 'destination'],
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 10, 17, 14],
      'circle-color': 'rgba(251, 250, 247, 0)',
      'circle-stroke-color': '#0D0D0E',
      'circle-stroke-width': 1.2,
      'circle-opacity': 0.75
    }
  })
  map.addLayer({
    id: 'journey-destination',
    type: 'circle',
    source: 'journey-markers',
    filter: ['==', ['get', 'role'], 'destination'],
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 4.5, 17, 7],
      'circle-color': '#FBFAF7',
      'circle-stroke-color': '#0D0D0E',
      'circle-stroke-width': 2.6
    }
  })
}

function setJourneyMarkers({ origin = null, destination = null } = {}) {
  if (!map || !map.getSource('journey-markers')) return
  const features = []
  const pushMarker = (item, role) => {
    if (!item) return
    const latitude = Number(item.latitude)
    const longitude = Number(item.longitude)
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [longitude, latitude] },
      properties: { role, name: item.name || '' }
    })
  }
  pushMarker(origin, 'origin')
  pushMarker(destination, 'destination')
  setSourceData('journey-markers', { type: 'FeatureCollection', features })
}

function addVehicleLayers() {
  if (map.getSource('vehicles')) return

  map.addSource('vehicles', {
    type: 'geojson',
    data: emptyFeatureCollection
  })

  map.addLayer({
    id: 'vehicles',
    type: 'circle',
    source: 'vehicles',
    layout: { visibility: 'none' },
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 3.2, 14, 4.8, 17, 6.8],
      'circle-color': ['coalesce', ['get', 'color'], '#4B5563'],
      'circle-stroke-color': '#FBFAF7',
      'circle-stroke-width': 1.4,
      'circle-opacity': 0.95
    }
  })

  // 车辆编号：放大到街区级别才出现，且只在不遮挡时显示，避免和站点标签互相挤压。
  map.addLayer({
    id: 'vehicle-labels',
    type: 'symbol',
    source: 'vehicles',
    minzoom: 12.5,
    layout: {
      visibility: 'none',
      'text-field': ['coalesce', ['get', 'label'], ['get', 'line_no']],
      'text-size': ['interpolate', ['linear'], ['zoom'], 12.5, 9, 17, 11],
      'text-offset': [0, 1.1],
      'text-anchor': 'top',
      'text-max-width': 8,
      'text-optional': true,
      'text-padding': 2,
      'text-allow-overlap': false,
      'text-ignore-placement': false
    },
    paint: {
      'text-color': '#0D0D0E',
      'text-halo-color': '#FBFAF7',
      'text-halo-width': 1.8
    }
  })
}

function setStopsVisible(visible) {
  areStopsVisible = Boolean(visible)
  const value = areStopsVisible ? 'visible' : 'none'
  ;['stops', 'stop-labels', 'stops-highlight', 'stops-highlight-selected'].forEach((id) => {
    if (map && map.getLayer(id)) map.setLayoutProperty(id, 'visibility', value)
  })
}

function setVehiclesVisible(visible) {
  areVehiclesVisible = Boolean(visible)
  // 没有聚焦线路时（站点模式、全部线路、关闭详情）停止方向动画。
  if (!areVehiclesVisible) stopDirectionAnimation()
  const value = areVehiclesVisible ? 'visible' : 'none'
  ;['vehicles', 'vehicle-labels'].forEach((id) => {
    if (map && map.getLayer(id)) map.setLayoutProperty(id, 'visibility', value)
  })

  if (areVehiclesVisible) {
    refreshVehicles()
    if (!vehicleRefreshTimer) {
      vehicleRefreshTimer = window.setInterval(refreshVehicles, 20000)
    }
  } else if (vehicleRefreshTimer) {
    window.clearInterval(vehicleRefreshTimer)
    vehicleRefreshTimer = null
  }
}

/**
 * 车辆只在"选中某条路线"时出现，并且只显示这条路线所经线路上的车。
 * 传空数组或 null 表示没有任何选中路线 —— 直接隐藏车辆，不做全域展示。
 */
function syncVehiclesForRoutes(lineIds = null) {
  const ids = (Array.isArray(lineIds) ? lineIds : [lineIds])
    .map((value) => Number(value))
    .filter((value) => Number.isInteger(value) && value > 0)
  vehicleLineFilter = ids.length ? [...new Set(ids)] : null
  const shouldShow = areRoutesVisible && vehicleLineFilter !== null && Boolean(map)
  setVehiclesVisible(shouldShow)
}

function vehicleCoordinates(vehicle) {
  const lat = Number(vehicle?.latitude ?? vehicle?.lat ?? vehicle?.current_lat ?? vehicle?.y)
  const lng = Number(vehicle?.longitude ?? vehicle?.lng ?? vehicle?.lon ?? vehicle?.current_lng ?? vehicle?.x)
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null
  if (Math.abs(lat) > 90 || Math.abs(lng) > 180) return null
  return [lng, lat]
}

/** 判断车辆是否落在当前选中线路附近（默认 1.5km），避免把整条长线的远端车辆也画进来。 */
function isNearSelectedRoutes(coordinates) {
  if (!vehicleLineFilter || !vehicleLineFilter.length) return true
  const routeLines = vehicleLineFilter
    .map((lineId) => findRouteFeature(Number(lineId)))
    .map((feature) => feature?.geometry?.coordinates)
    .filter((line) => Array.isArray(line) && line.length >= 2)
  if (!routeLines.length) return true

  const NEAR_METERS = 1500
  return routeLines.some((line) => {
    const nearest = projectOntoPolyline(coordinates, line)
    return nearest ? nearest.distance <= NEAR_METERS : false
  })
}

async function refreshVehicles() {
  if (!areVehiclesVisible) return
  try {
    const params = vehicleLineFilter && vehicleLineFilter.length === 1
      ? { line_id: vehicleLineFilter[0] }
      : {}
    const response = await getRealtimeVehicles(params)
    const payload = response?.data ?? response
    const rawList = Array.isArray(payload)
      ? payload
      : (payload?.vehicles || payload?.items || payload?.data || [])
    const filter = vehicleLineFilter ? new Set(vehicleLineFilter.map(String)) : null
    const features = []
    for (const vehicle of Array.isArray(rawList) ? rawList : []) {
      const coordinates = vehicleCoordinates(vehicle)
      if (!coordinates) continue
      const lineId = Number(vehicle.line_id ?? vehicle.lineId ?? 0)
      if (filter && !filter.has(String(lineId))) continue
      if (!isNearSelectedRoutes(coordinates)) continue
      features.push({
        type: 'Feature',
        geometry: { type: 'Point', coordinates },
        properties: {
          vehicle_id: String(vehicle.vehicle_id ?? vehicle.id ?? ''),
          line_id: lineId,
          line_no: String(vehicle.line_no ?? vehicle.line_code ?? lineId ?? ''),
          color: lineColorForId(lineId),
          label: String(vehicle.vehicle_code ?? vehicle.plate_no ?? vehicle.vehicle_no ?? vehicle.vehicle_id ?? '')
        }
      })
      if (features.length >= 400) break
    }
    if (map && map.getSource('vehicles')) {
      setSourceData('vehicles', { type: 'FeatureCollection', features })
    }
    emit('vehicles-updated', features.length)
  } catch (error) {
    // 车辆图层属于可选增强，失败时保持静默，不影响地图主流程。
  }
}

function registerPmtilesProtocol() {
  try {
    maplibregl.removeProtocol && maplibregl.removeProtocol('pmtiles')
  } catch {
    // MapLibre throws if the protocol was not registered yet.
  }

  pmtilesProtocol = new Protocol()
  maplibregl.addProtocol('pmtiles', pmtilesProtocol.tile)
}

function bindStopLayerEvents() {
  map.on('mouseenter', 'stops-hit', () => {
    map.getCanvas().style.cursor = 'pointer'
  })

  map.on('mouseleave', 'stops-hit', () => {
    map.getCanvas().style.cursor = ''
  })

  map.on('click', 'stops-hit', (event) => {
    event.preventDefault()
    const feature = event.features && event.features[0]
    const stopId = feature && feature.properties ? feature.properties.stop_id : ''
    const stop = busStops.find((item) => String(item.stop_id) === String(stopId))

    if (!stop) return

    highlightStop(stop.stop_id)
    emit('select-stop', stop)
    scheduleFocusOnCoordinates([[stop.lng, stop.lat]], 17)
  })

  map.on('contextmenu', 'stops-hit', (event) => {
    event.preventDefault()
    event.originalEvent?.preventDefault()
    const feature = event.features && event.features[0]
    const stopId = feature && feature.properties ? feature.properties.stop_id : ''
    const stop = busStops.find((item) => String(item.stop_id) === String(stopId))
    if (!stop) return

    highlightStop(stop.stop_id)
    emit('select-stop-destination', stop)
    scheduleFocusOnCoordinates([[stop.lng, stop.lat]], 17)
  })
}

function bindRouteLayerEvents() {
  map.on('mouseenter', 'routes-hit', () => {
    map.getCanvas().style.cursor = 'pointer'
  })

  map.on('mouseleave', 'routes-hit', () => {
    map.getCanvas().style.cursor = ''
  })

  map.on('click', 'routes-hit', (event) => {
    if (event.defaultPrevented) return

    const renderedFeature = event.features && event.features[0]
    if (!renderedFeature) return

    const routeId = renderedFeature.properties ? renderedFeature.properties.line_id : ''
    const feature = findRouteFeature(routeId)
    if (!feature) return

    const routeCoordinates = feature.geometry.coordinates
    highlightRoute(feature)
    emit('select-route', {
      ...feature.properties,
      coordinates: routeCoordinates
    })

    scheduleFocusOnCoordinates(routeCoordinates, 14)
  })
}

function focusRoutesByIds(routeIds, options = {}) {
  const ids = [...new Set(
    (Array.isArray(routeIds) ? routeIds : [routeIds])
      .map((value) => Number(value))
      .filter((value) => Number.isInteger(value) && value > 0)
  )]
  const features = ids.map((id) => findRouteFeature(id)).filter(Boolean)
  if (!features.length || !map || !map.getSource('routes-path')) return null

  hideTrafficHeatmap()
  const preservedStopId = options.preserveStopId ?? null
  const preservedStopFeature = preservedStopId !== null
    ? findStopFeature(preservedStopId)
    : null

  selectedStopForRoutes = null
  areRoutesVisible = true
  setSelectedStopState(preservedStopId)
  setStopsDimmed(true)

  const coordinates = features.flatMap((feature) => feature.geometry.coordinates)
  const routeStops = new Map()
  features.forEach((feature) => {
    routeStopFeatures(feature.geometry.coordinates).forEach((stopFeature) => {
      routeStops.set(String(stopFeature.properties.stop_id), stopFeature)
    })
  })

  setSourceData('routes', emptyFeatureCollection)
  setSourceData('routes-path', createFeatureCollection(features))
  setLayerPaintProperty('routes', 'line-width', ['interpolate', ['linear'], ['zoom'], 10, 1.1, 14, 1.6, 17, 2.2])
  setLayerPaintProperty('routes', 'line-opacity', 1)
  setSourceData('stops-highlight', createFeatureCollection([...routeStops.values()]))
  setSourceData(
    'stops-highlight-selected',
    preservedStopFeature ? createFeatureCollection([preservedStopFeature]) : emptyFeatureCollection
  )

  scheduleFocusOnCoordinates(coordinates, features.length > 1 ? 13.6 : 14)
  startDirectionAnimation(coordinates)
  syncVehiclesForRoutes(ids)

  return {
    ...features[0].properties,
    coordinates,
    line_ids: features.map((feature) => feature.properties.line_id)
  }
}

function focusRouteById(routeId, options = {}) {
  return focusRoutesByIds([routeId], options)
}

function focusStopByName(name) {
  const text = (name || '').trim()
  if (!text || !map || !map.getSource('stops-highlight-selected')) return null

  const normalizedText = text.toLowerCase()
  const stop = busStops.find((item) =>
    item.stop_name.toLowerCase() === normalizedText || item.station_code === text
  )

  if (!stop) return null

  highlightStop(stop.stop_id)
  scheduleFocusOnCoordinates([[stop.lng, stop.lat]], 15.6)

  return stop
}

function stationToFeature(station) {
  const stationCode = String(station.station_code || station.bus_stop_code || '').padStart(5, '0')
  const isPriorityStop = PRIORITY_BUS_STOP_CODES.has(stationCode)

  return {
    type: 'Feature',
    id: String(station.station_id),
    geometry: {
      type: 'Point',
      coordinates: [Number(station.longitude), Number(station.latitude)]
    },
    properties: {
      stop_id: String(station.station_id),
      stop_name: station.station_name,
      station_code: stationCode,
      road_name: station.road_name || station.address || '',
      is_priority_stop: isPriorityStop,
      line_ids: JSON.stringify(station.line_ids || []),
      service_nos: Array.isArray(station.service_nos) ? station.service_nos.join('|') : station.service_nos || '',
      service_count: Array.isArray(station.service_nos) ? station.service_nos.length : Number(station.service_count) || 0
    }
  }
}

function stationToStop(station) {
  return {
    stop_id: String(station.station_id),
    stop_name: station.station_name,
    station_code: station.station_code || station.bus_stop_code || '',
    bus_stop_code: station.bus_stop_code || station.station_code || '',
    road_name: station.road_name || station.address || '',
    line_ids: station.line_ids || [],
    line_names: station.line_names || [],
    service_nos: station.service_nos || [],
    lng: Number(station.longitude),
    lat: Number(station.latitude),
    passing_routes: [station.service_nos, station.line_names, station.line_ids].flat().filter(Boolean),
    crowd_level: null,
    eta_minutes: null
  }
}

async function getCachedMapStations() {
  if (mapDataCache.stops) return mapDataCache.stops
  if (!mapDataCache.stopsPromise) {
    mapDataCache.stopsPromise = runWithRetry(() => getMapStations())
      // /map/stations 失败时改用 /locations/map/stations 兜底。
      .catch(() => getLocationMapStations())
      .then((response) => {
        const stations = response?.data?.stations || response?.data?.items || []
        const validStations = stations.filter((station) => Number.isFinite(Number(station.longitude)) && Number.isFinite(Number(station.latitude)))
        if (!validStations.length) return null
        const data = {
          stops: validStations.map(stationToStop),
          geojson: createFeatureCollection(validStations.map(stationToFeature))
        }
        mapDataCache.stops = data
        return data
      })
      .finally(() => {
        mapDataCache.stopsPromise = null
      })
  }
  return mapDataCache.stopsPromise
}
async function loadRealBusStops() {
  try {
    const stopData = await getCachedMapStations()
    if (!stopData) return
    busStops = stopData.stops
    busStopsGeoJSON = stopData.geojson
    setSourceData('stops', busStopsGeoJSON)
    if (!isStopBoundsFitted) {
      fitStopBounds()
      isStopBoundsFitted = true
    }
  } catch (error) {
    console.warn('map stations load failed', error?.message)
    emit('load-error', '地图站点加载失败，请检查后端和数据库。')
  }
}
function lineToFeature(line, options = {}) {
  const coordinates = smoothRouteCoordinates(
    Array.isArray(line.path_coordinates) ? line.path_coordinates : [],
    options.iterations ? { iterations: options.iterations } : { iterations: 4 }
  )
  return {
    type: 'Feature',
    id: Number(line.line_id),
    properties: {
      line_id: Number(line.line_id),
      line_name: line.line_name,
      line_code: line.line_code,
      service_no: line.service_no,
      direction: line.direction,
      start_station: line.start_station,
      end_station: line.end_station,
      color: line.color,
      crowd_level: line.crowd_level,
      load_code: line.load_code,
      load_score: line.load_score,
      display_color: routeColorForLine(line)
    },
    geometry: {
      type: 'LineString',
      coordinates
    }
  }
}

function mergeSegmentCoordinates(segments) {
  return [...segments]
    .sort((a, b) => Number(a.stop_sequence || 0) - Number(b.stop_sequence || 0))
    .reduce((coordinates, segment) => {
      const path = Array.isArray(segment.path_coordinates) ? segment.path_coordinates : []
      path.forEach((coordinate) => {
        const previous = coordinates[coordinates.length - 1]
        if (!previous || previous[0] !== coordinate[0] || previous[1] !== coordinate[1]) coordinates.push(coordinate)
      })
      return coordinates
    }, [])
}

function lineHasPath(line) {
  return Array.isArray(line?.path_coordinates) && line.path_coordinates.length >= 2
}

function upsertRouteFeatures(features) {
  if (!features.length) return
  const byLineId = new Map(busRoutesGeoJSON.features.map((feature) => [Number(feature.id), feature]))
  features.forEach((feature) => byLineId.set(Number(feature.id), feature))
  busRoutesGeoJSON = createFeatureCollection([...byLineId.values()])
  if (areRoutesVisible) {
    if (selectedStopForRoutes) highlightStopReachableRoutes(selectedStopForRoutes)
    else setSourceData('routes', busRoutesGeoJSON)
  }
}

/**
 * 只为缺少 path_coordinates 的线路请求道路分段。
 * 旧实现把全部 805 条线路一起传给 /map/road-segments，导致首屏多拉约 14 MB。
 */
async function loadGeometryForLines(lines) {
  const missingLines = lines.filter((line) => !lineHasPath(line))
  const lineIds = missingLines.map((line) => line.line_id).filter(Boolean)
  if (!lineIds.length) return []

  const response = await runWithRetry(
    () => getRoadSegments({ line_ids: lineIds.join(',') }),
    2
  )
  const segments = response?.data?.segments || []
  const segmentsByLine = new Map()
  segments.forEach((segment) => {
    const key = Number(segment.line_id)
    if (!segmentsByLine.has(key)) segmentsByLine.set(key, [])
    segmentsByLine.get(key).push(segment)
  })

  const features = missingLines
    .map((line) => ({
      ...line,
      path_coordinates: mergeSegmentCoordinates(segmentsByLine.get(Number(line.line_id)) || [])
    }))
    .filter(lineHasPath)
    .map(lineToFeature)

  upsertRouteFeatures(features)
  return features
}

async function getCachedMapLines() {
  if (mapDataCache.lines) return mapDataCache.lines
  if (!mapDataCache.linesPromise) {
    mapDataCache.linesPromise = runWithRetry(() => getMapLines())
      .then((response) => {
        const lines = response?.data?.lines || []
        mapDataCache.lines = lines
        return lines
      })
      .finally(() => {
        mapDataCache.linesPromise = null
      })
  }
  return mapDataCache.linesPromise
}

/**
 * 按需补齐指定线路的几何数据。
 * 首屏不再构建 805 条线路的平滑几何，只加载线路目录；
 * 选中站点/路线时才为相关线路生成 feature，缺失 path 的线路才请求 road-segments。
 */
async function ensureLineGeometry(lineIds = []) {
  const ids = [...new Set(
    (Array.isArray(lineIds) ? lineIds : [lineIds])
      .map((value) => Number(value))
      .filter((value) => Number.isInteger(value) && value > 0)
  )]
  if (!ids.length) return []

  await loadRealBusRoutes()
  const lines = (mapDataCache.lines || []).filter((line) => ids.includes(Number(line.line_id)))
  const completeLines = lines.filter(
    (line) => lineHasPath(line) && !findRouteFeature(line.line_id)
  )
  if (completeLines.length) upsertRouteFeatures(completeLines.map(lineToFeature))

  const missingLines = lines.filter(
    (line) => !lineHasPath(line) && !findRouteFeature(line.line_id)
  )
  if (missingLines.length) {
    try {
      await loadGeometryForLines(missingLines)
    } catch (error) {
      console.warn('map route geometry load failed', error?.message)
    }
  }
  return ids.map((id) => findRouteFeature(id)).filter(Boolean)
}

async function loadRealBusRoutes() {
  if (busRoutesLoaded) return
  if (routesLoadPromise) return routesLoadPromise

  routesLoadPromise = (async () => {
    try {
      await getCachedMapLines()
      busRoutesLoaded = true
    } catch (error) {
      console.warn('map lines load failed', error?.message)
      emit('load-error', '地图线路加载失败，请检查后端和数据库。')
    } finally {
      routesLoadPromise = null
    }
  })()

  return routesLoadPromise
}
onMounted(() => {
  registerPmtilesProtocol()

  map = new maplibregl.Map({
    container: mapContainer.value,
    style: createProtomapsStyle(),
    center: [103.8198, 1.3521],
    zoom: 11,
    // 首页有大量绝对定位浮层压在画布上，默认的 drawingBuffer 会被浏览器按“遮挡”
    // 丢弃，导致浮层下方出现未绘制的空白竖条；保留缓冲区可避免该残影。
    preserveDrawingBuffer: true
  })

  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')

  const initialDataPromise = (async () => {
    await loadRealBusStops()
    mapLoadingText.value = '正在渲染地图…'
    // Give MapLibre one frame to draw the station layer before hiding the hint.
    await new Promise((resolve) => window.setTimeout(resolve, 300))
  })()

  initialDataPromise
    .then(() => {
      if (map) emit('initial-data-loaded')
    })
    .finally(() => {
      isMapLoading.value = false
    })

  map.on('load', () => {
    addRouteSources()
    addStopSources()
    addRouteLayers()
    addTrafficHeatmapLayers()
    addStopLayers()
    addJourneyMarkerLayers()
    addVehicleLayers()
    // 方向圆点最后添加，保证它在热力图、线路、站点、车辆之上。
    addDirectionLayer()
    bindRouteLayerEvents()
    bindStopLayerEvents()
    // 点击地图空白处（既不是站点也不是线路）时，通知页面收起详情。
    map.on('click', (event) => {
      const hitLayers = ['stops-hit', 'routes-hit'].filter((id) => map.getLayer(id))
      if (!hitLayers.length) {
        emit('blank-click')
        return
      }
      const hits = map.queryRenderedFeatures(event.point, { layers: hitLayers })
      if (!hits.length) emit('blank-click')
    })

    if (busStopsGeoJSON.features.length) setSourceData('stops', busStopsGeoJSON)
    if (!isStopBoundsFitted && busStopsGeoJSON.features.length) {
      fitStopBounds()
      isStopBoundsFitted = true
    }
    if (busRoutesGeoJSON.features.length && map.getSource('routes') && areRoutesVisible) {
      if (selectedStopForRoutes) {
        highlightStopReachableRoutes(selectedStopForRoutes)
      } else {
        setSourceData('routes', busRoutesGeoJSON)
      }
    }
  })
})

onBeforeUnmount(() => {
  stopDirectionAnimation()
  if (vehicleRefreshTimer) {
    window.clearInterval(vehicleRefreshTimer)
    vehicleRefreshTimer = null
  }

  if (map) {
    map.remove()
    map = null
  }

  if (pmtilesProtocol && maplibregl.removeProtocol) {
    try {
      maplibregl.removeProtocol('pmtiles')
    } catch {
      // Ignore cleanup errors during hot reload or repeated unmounts.
    }
    pmtilesProtocol = null
  }
})

async function reloadMapData() {
  mapDataCache.stops = null
  mapDataCache.lines = null
  mapDataCache.stopsPromise = null
  mapDataCache.linesPromise = null
  routesLoadPromise = null
  busRoutesLoaded = false
  busRoutesGeoJSON = emptyFeatureCollection
  isStopBoundsFitted = false
  areRoutesVisible = false
  selectedStopForRoutes = null
  if (map && map.getSource('routes')) {
    setSourceData('routes', emptyFeatureCollection)
    setSourceData('routes-path', emptyFeatureCollection)
  }
  isMapLoading.value = true
  mapLoadingText.value = '正在重新加载地图数据…'
  try {
    await loadRealBusStops()
    mapLoadingText.value = '正在重新加载线路数据…'
    await loadRealBusRoutes()
  } finally {
    isMapLoading.value = false
  }
}

function showStationRoutes(stop) {
  if (!map || !map.getSource('routes')) return
  const resolvedStop = resolveStop(stop)
  if (!resolvedStop) return
  selectedStopForRoutes = resolvedStop
  areRoutesVisible = true
  highlightStopReachableRoutes(resolvedStop)
  // 一个站点可能有几十条经过线路，站点模式下再细一档，避免叠成黑块。
  setLayerPaintProperty('routes', 'line-width', ['interpolate', ['linear'], ['zoom'], 10, 0.8, 14, 1.1, 17, 1.5])
  setLayerPaintProperty('routes', 'line-opacity', 0.7)
  // 站点模式会同时显示多条线路，不展示车辆；只有选中单条路线时才显示。
  setVehiclesVisible(false)
  const feature = findStopFeature(resolvedStop.stop_id)
  if (feature) {
    scheduleFocusOnCoordinates([feature.geometry.coordinates], 15)
  }
}

async function showAllRoutes() {
  if (!map || !map.getSource('routes')) return
  hideTrafficHeatmap()
  selectedStopForRoutes = null
  areRoutesVisible = true
  setStopsDimmed(false)
  setSelectedStopState(null)

  // 首次展开"全部线路"时先确保线路目录已加载，再用自带 path_coordinates 批量生成几何；
  // 全量场景只做一轮平滑，避免上百条线路把主线程拖住。
  await loadRealBusRoutes().catch(() => {})
  const catalogLines = (mapDataCache.lines || []).filter(lineHasPath)
  if (catalogLines.length) {
    const missingFeatures = catalogLines
      .filter((line) => !findRouteFeature(Number(line.line_id)))
      .map((line) => lineToFeature(line, { iterations: 2 }))
    if (missingFeatures.length) {
      busRoutesGeoJSON = createFeatureCollection([
        ...busRoutesGeoJSON.features,
        ...missingFeatures
      ])
    }
  }

  setSourceData('routes', busRoutesGeoJSON)
  // 全量线路时压淡一层，避免几百条墨线糊成一片；聚焦单条线路时再恢复不透明。
  setLayerPaintProperty('routes', 'line-width', ['interpolate', ['linear'], ['zoom'], 10, 1.1, 14, 1.6, 17, 2.2])
  setLayerPaintProperty('routes', 'line-opacity', 0.45)
  setSourceData('routes-path', emptyFeatureCollection)
  setSourceData('stops-highlight', emptyFeatureCollection)
  setSourceData('stops-highlight-selected', emptyFeatureCollection)
  // 总览全部线路时不显示车辆，避免上百个点糊满地图。
  setVehiclesVisible(false)
}

function hideRoutes() {
  if (!map || !map.getSource('routes')) return
  hideTrafficHeatmap()
  selectedStopForRoutes = null
  areRoutesVisible = false
  setSourceData('routes', emptyFeatureCollection)
  setSourceData('routes-path', emptyFeatureCollection)
  setSourceData('stops-highlight', emptyFeatureCollection)
  setSourceData('stops-highlight-selected', emptyFeatureCollection)
  setVehiclesVisible(false)
}

function showTrafficHeatmap(segments = []) {
  if (!map || !map.getSource('traffic-heatmap')) return 0
  const preparedSegments = segments.map((segment) => ({
    segment,
    coordinates: normalizeCoordinates(Array.isArray(segment?.coordinates) ? segment.coordinates : [])
  }))

  const features = preparedSegments.flatMap(({ segment, coordinates }, index) => {
    if (coordinates.length < 2) return []

    // 优先把道路分段吸附到当前线路几何上；吸附失败（没有对应线路或偏离过远）
    // 才退回道路自身几何，保证"有线必贴合"。
    const snappedCoordinates = snapSegmentToRoute(segment, coordinates)
    const hasFocusRoute = Number.isInteger(Number(segment?.line_id))
      && Boolean(findRouteFeature(Number(segment?.line_id)))
    const smoothedCoordinates = snappedCoordinates.length >= 2
      ? snappedCoordinates
      : (hasFocusRoute ? [] : smoothRouteCoordinates(coordinates))
    if (smoothedCoordinates.length < 2) return []

    return [{
      type: 'Feature',
      id: segment.route_segment_id || segment.link_id || `traffic-${index}`,
      geometry: { type: 'LineString', coordinates: smoothedCoordinates },
      properties: {
        route_segment_id: segment.route_segment_id || '',
        line_id: Number(segment.line_id) || 0,
        link_id: Number(segment.link_id) || 0,
        road_name: segment.road_name || '',
        speed_band: Number(segment.speed_band) || 0,
        minimum_speed_kmh: Number(segment.minimum_speed_kmh) || 0,
        maximum_speed_kmh: Number(segment.maximum_speed_kmh) || 0,
        congestion_score: Number(segment.congestion_score) || 0,
        congestion_label: segment.congestion_label || '',
        data_status: segment.data_status || 'no_data',
        heat_color: segment.heat_color || '#9CA3AF',
        congestion_level: segment.congestion_level || 'no_data',
        is_stale: Boolean(segment.is_stale)
      }
    }]
  })
  setSourceData('traffic-heatmap', createFeatureCollection(features))
  isTrafficHeatmapVisible.value = features.length > 0
  return features.length
}

function hideTrafficHeatmap() {
  if (map?.getSource('traffic-heatmap')) {
    setSourceData('traffic-heatmap', emptyFeatureCollection)
  }
  isTrafficHeatmapVisible.value = false
}

defineExpose({
  clearSelection,
  focusRouteById,
  focusRoutesByIds,
  ensureLineGeometry,
  focusStopByName,
  reloadMapData,
  showStationRoutes,
  showAllRoutes,
  hideRoutes,
  showTrafficHeatmap,
  hideTrafficHeatmap,
  setStopsVisible,
  setVehiclesVisible,
  setJourneyMarkers,
  getStopRoutes
})
</script>

<style scoped>
.bus-map-wrapper {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 600px;
}

.bus-map {
  width: 100%;
  height: 100%;
}

.bus-map :deep(.maplibregl-ctrl-group) {
  border-radius: 0;
  background: var(--card, #fbfaf7);
  border: 1px solid var(--line, rgba(13, 13, 14, 0.12));
  box-shadow: none;
}

.bus-map :deep(.maplibregl-ctrl-group button + button) {
  border-top: 1px solid var(--line, rgba(13, 13, 14, 0.12));
}

.bus-map :deep(.maplibregl-ctrl-attrib) {
  font-family: var(--font-mono, monospace);
  font-size: 8px;
  background: rgba(251, 250, 247, 0.86);
  border-radius: 0;
  color: var(--muted, #6b6b6e);
}

.bus-map :deep(.maplibregl-ctrl-attrib a) {
  color: var(--muted, #6b6b6e);
}

.map-loading-overlay {
  position: absolute;
  z-index: 6;
  left: 50%;
  top: 50%;
  display: grid;
  justify-items: center;
  gap: 8px;
  min-width: 220px;
  border: 1px solid var(--line, rgba(13, 13, 14, 0.12));
  border-radius: 0;
  padding: 18px 24px;
  color: var(--ink, #0d0d0e);
  text-align: center;
  background: var(--card, #fbfaf7);
  pointer-events: none;
  transform: translate(-50%, -50%);
}

.map-loading-overlay strong {
  font-size: 13px;
  letter-spacing: 0.4px;
}

.map-loading-overlay p {
  margin: 0;
  color: var(--muted, #6b6b6e);
  font-size: 11px;
}

.map-loading-spinner {
  width: 22px;
  height: 22px;
  border: 1px solid rgba(13, 13, 14, 0.16);
  border-top-color: var(--ink, #0d0d0e);
  border-radius: 50%;
  animation: map-loading-spin 0.8s linear infinite;
}

@keyframes map-loading-spin {
  to { transform: rotate(360deg); }
}

.traffic-heatmap-legend {
  position: absolute;
  z-index: 8;
  left: 50%;
  bottom: 22px;
  display: flex;
  align-items: center;
  gap: 9px;
  max-width: calc(100% - 40px);
  border: 1px solid var(--line, rgba(13, 13, 14, 0.12));
  border-radius: 0;
  padding: 7px 11px;
  color: var(--muted, #6b6b6e);
  background: var(--card, #fbfaf7);
  transform: translateX(-50%);
}

.traffic-heatmap-legend strong,
.traffic-heatmap-legend span {
  white-space: nowrap;
}

.traffic-heatmap-legend strong {
  margin-right: 2px;
  color: var(--ink, #0d0d0e);
  font-size: 9px;
  letter-spacing: 1.4px;
  text-transform: uppercase;
  font-weight: 400;
}

.traffic-heatmap-legend span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 9px;
}

.traffic-heatmap-legend i {
  width: 15px;
  height: 3px;
  border-radius: 0;
}

.traffic-heatmap-legend .is-free { background: #22C55E; }
.traffic-heatmap-legend .is-slow { background: #EAB308; }
.traffic-heatmap-legend .is-congested { background: #F97316; }
.traffic-heatmap-legend .is-severe { background: #EF4444; }
.traffic-heatmap-legend .is-no-data { background: #9CA3AF; }

@media (max-width: 720px) {
  .traffic-heatmap-legend {
    gap: 6px;
    overflow-x: auto;
    border-radius: 12px;
  }
}
</style>
