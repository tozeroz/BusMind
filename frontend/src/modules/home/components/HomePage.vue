<!--
  文件：src/modules/home/components/HomePage.vue
  用途：实现 home 业务模块中的页面容器或业务组件。
  存放内容：该业务领域专属的界面结构、响应式状态和业务协调代码。
  实现功能：集中承载模块业务功能，并与路由入口、公共层和 API 层保持职责分离。
-->
<template>
  <section class="home-workspace">
    <section class="home-map-stage">
      <BusMap
        ref="busMapRef"
        class="home-map"
        @select-stop="selectMapStop"
        @select-stop-destination="selectMapDestination"
        @select-route="selectMapRoute"
        @load-error="notice = $event"
        @initial-data-loaded="handleInitialDataLoaded"
        @vehicles-updated="handleVehiclesUpdated"
        @blank-click="handleBlankMapClick"
      />

      <!-- 图层 / LAYERS -->
      <div class="layer-bar home-layer-bar">
        <span class="layer-bar__label">图层 / LAYERS</span>
        <div class="layer-bar__main">
          <div class="layer-bar__group" role="group" aria-label="地图图层开关">
          <button
            v-for="chip in layerChips"
            :key="chip.key"
            type="button"
            class="layer-chip"
            :class="{ 'is-active': layers[chip.key] }"
            :aria-pressed="layers[chip.key]"
            :disabled="chip.key === 'heatmap' && !layers.heatmap && !canUseHeatmap"
            :title="chip.key === 'heatmap' && !layers.heatmap && !canUseHeatmap ? '先选中一条线路再开启热力图' : undefined"
            @click="toggleLayer(chip.key)"
          >{{ chip.label }}</button>
          </div>
        </div>

        <div v-if="layers.heatmap" class="layer-legend layer-legend--below" aria-label="交通拥堵图例">
          <span><i class="is-free"></i>畅通</span>
          <span><i class="is-slow"></i>缓行</span>
          <span><i class="is-congested"></i>拥堵</span>
          <span><i class="is-severe"></i>严重</span>
          <span><i class="is-no-data"></i>暂无数据</span>
          <span class="traffic-source" role="status">{{ heatmapLoading ? '正在加载路况…' : heatmapDescription }}</span>
          <button class="home-text-button" type="button" :disabled="heatmapLoading" @click="loadHeatmapForSelection({ fit: false })">刷新路况</button>
        </div>
      </div>

      <!-- 左侧：只负责输入（起终点、定位、查询、天气、状态） -->
      <aside class="workspace__panel workspace__panel--left home-left-panel" aria-label="路线规划">
        <div class="home-dock-scroll">
          <header class="home-dock-head">
            <p class="label">目的地 / DESTINATION</p>
            <h1 class="home-dock-title">规划路线</h1>
          </header>

          <form class="home-search-form" @submit.prevent="searchRoutes">
            <div class="home-field">
              <div class="home-field-head">
                <label for="home-start-input">起点 / FROM</label>
                <span class="home-field-note">左键地图选点</span>
              </div>
              <div class="home-field-row">
                <div class="station-autocomplete">
                  <input
                    id="home-start-input"
                  ref="startInputRef"
                  v-model="query.start"
                  placeholder="输入当前位置"
                  autocomplete="off"
                  @input="handleStationInput('start')"
                  @focus="openStationSuggestions('start')"
                  @blur="closeStationSuggestions('start')"
                />
                  <div v-if="stationSuggestionOpen.start" class="station-suggestion-list">
                    <button
                      v-for="station in stationSuggestions.start"
                      :key="station.station_id"
                      type="button"
                      @mousedown.prevent="chooseStationSuggestion('start', station)"
                    >
                      <strong>{{ station.station_name }}</strong>
                      <small>{{ station.station_code || station.bus_stop_code || '' }}</small>
                    </button>
                    <p v-if="stationSuggestionLoading.start">正在搜索站点…</p>
                  </div>
                </div>
                <button class="home-locate-inline" type="button" :disabled="nearbyInfo.loading" @click="locateStation('start')">定位</button>
              </div>
            </div>

            <div class="home-field">
              <div class="home-field-head">
                <label for="home-end-input">终点 / TO</label>
                <span class="home-field-note">站点或线路</span>
              </div>
              <div class="home-field-row">
                <div class="station-autocomplete">
                  <input
                    id="home-end-input"
                  ref="endInputRef"
                  v-model="query.end"
                  placeholder="输入站点或线路"
                  autocomplete="off"
                  @input="handleStationInput('end')"
                  @focus="openStationSuggestions('end')"
                  @blur="closeStationSuggestions('end')"
                />
                  <div v-if="stationSuggestionOpen.end" class="station-suggestion-list">
                    <button
                      v-for="station in stationSuggestions.end"
                      :key="station.station_id"
                      type="button"
                      @mousedown.prevent="chooseStationSuggestion('end', station)"
                    >
                      <strong>{{ station.station_name }}</strong>
                      <small>{{ station.station_code || station.bus_stop_code || '' }}</small>
                    </button>
                    <p v-if="stationSuggestionLoading.end">正在搜索站点…</p>
                  </div>
                </div>
                <button class="home-locate-inline" type="button" :disabled="nearbyInfo.loading" @click="locateStation('end')">定位</button>
              </div>
            </div>

            <div class="home-search-actions">
              <button class="home-primary-button" type="submit" :disabled="isSearching">
                <span>{{ isSearching ? '检索中…' : '查询路线' }}</span>
                <span aria-hidden="true">→</span>
              </button>
            </div>

            <p v-if="nearbyInfo.summary || nearbyInfo.loading" class="home-nearby-note" role="status">
              {{ nearbyInfo.loading ? '正在定位并查找附近站点…' : nearbyInfo.summary }}
            </p>

            <p class="home-search-notice" role="status">{{ notice || '\u00a0' }}</p>
          </form>

          <Transition name="card-pop">
            <RouteResultsPopup
              v-if="panelMode === 'search' && searchStatus !== 'idle'"
              inline
              compact
              :routes="routeOptions"
              :state="searchStatus"
              :error="searchError"
              @select="applyRecommendedRoute"
              @close="closeSearchResults"
              @retry="searchRoutes"
              @modify="handleModifySearch"
            />
          </Transition>

          <hr class="rule" />

          <section class="home-section">
            <div class="home-section-head">
              <p class="label">当前天气 / WEATHER</p>
              <span class="home-weather-actions">
                <button class="home-text-button" type="button" :disabled="weatherLoading" @click="refreshWeather">
                  {{ weatherLoading ? '刷新中…' : '刷新' }}
                </button>
                <button class="home-text-button" type="button" @click="isWeatherOpen = !isWeatherOpen">
                  {{ isWeatherOpen ? '收起' : '详情' }}
                </button>
              </span>
            </div>
            <button class="home-weather" type="button" @click="isWeatherOpen = !isWeatherOpen">
              <span class="home-weather-temp num">{{ weatherTempText }}</span>
              <span class="home-weather-copy">
                <strong>{{ weatherConditionText }}</strong>
                <small v-if="weatherCurrent">{{ weatherMetaText }}</small>
                <small v-if="weatherCurrent">{{ weatherWindText }}</small>
                <small v-else>{{ weatherSummary.tip }}</small>
              </span>
            </button>

            <div v-if="isWeatherOpen" class="home-weather-detail">
              <p class="label">天气详情 / DETAIL</p>
              <dl class="home-kv">
                <p><span>体感温度</span><strong class="num">{{ formatFeelsLike(weatherOverview) }}</strong></p>
                <p><span>湿度</span><strong class="num">{{ formatHumidity(weatherOverview) }}</strong></p>
                <p><span>风力</span><strong>{{ formatWind(weatherOverview) }}</strong></p>
                <p><span>观测时间</span><strong>{{ formatWeatherTime(weatherCurrent?.observed_at || weatherOverview?.observed_at) || '—' }}</strong></p>
              </dl>
              <p class="tiny">数据来源 NEA · 每 10 分钟更新一次</p>
            </div>
          </section>

          <hr class="rule" />

          <section class="home-section">
            <p class="label">生活提示 / LIFE</p>
            <div class="home-life">
              <p v-for="tip in lifeTips" :key="tip.label" :title="tip.tip">
                <span>{{ tip.label }}</span>
                <strong>{{ tip.value }}</strong>
              </p>
            </div>
          </section>

          <hr class="rule" />

          <footer class="home-status">
            <p :class="['home-status-line', `is-${backendHealth.state}`]" role="status">
              <span class="home-status-dot" aria-hidden="true"></span>
              <span>{{ ltaStatusText }}</span>
            </p>
            <p class="home-status-tools">
              <button type="button" @click="reloadMapData">重载地图</button>
            </p>
          </footer>
        </div>
      </aside>

      <!-- 右侧上下文抽屉：站点 / 线路 / 路线（客流固定在底部） -->
      <aside
        class="home-right-dock"
        :class="{ 'is-fill': isAiChatOpen, 'is-open': isRightPanelOpen }"
        aria-label="详情面板"
      >
        <AiAssistantPanel
          v-if="isAiChatOpen"
          :messages="aiMessages"
          :route="aiRecommendation"
          :loading="aiSending"
          :status="aiStatus"
          :missing-fields="aiMissingFields"
          :conversation-id="aiConversationId"
          @close="closeAiChat"
          @new-chat="newAiConversation"
          @send="sendAiMessage"
          @map="applyRecommendedRoute"
          @explain="explainAiRoute"
          @next="nextAiRoute"
        />

        <section v-else-if="drawerVisible" class="context-drawer">
          <header class="context-drawer__head">
            <div>
              <p class="label context-drawer__kicker">详情 / DETAIL</p>
              <h2 class="context-drawer__title">{{ currentTabLabel }}</h2>
            </div>
            <button class="context-close" type="button" @click="closeDrawer">关闭</button>
          </header>

          <div class="context-tabs" role="tablist" aria-label="详情分类">
            <button
              v-for="tab in contextTabs"
              :key="tab.key"
              class="context-tab"
              type="button"
              role="tab"
              :aria-selected="drawerTab === tab.key"
              :class="{ 'is-active': drawerTab === tab.key }"
              @click="drawerTab = tab.key"
            >{{ tab.label }}</button>
          </div>

          <div class="context-drawer__body">
            <template v-if="drawerTab === 'station'">
              <div class="station-pair">
                <section class="station-slot">
                  <p class="label station-slot__label">起点 / ORIGIN</p>
                  <SelectedStationDetailCard
                    v-if="isStationDetailOpen"
                    embedded
                    compact
                    :station="selectedInfo"
                    :is-routes-expanded="isRoutesExpanded"
                    @show-routes="handleShowRoutes"
                    @close-routes="handleCloseRoutes"
                    @select-route="handleSelectRoute"
                  />
                  <p v-else class="station-slot__hint">在地图上左键点选起点站点</p>
                </section>

                <section class="station-slot station-slot--destination">
                  <p class="label station-slot__label">目的地 / DESTINATION</p>
                  <div v-if="destinationInfo.active" class="destination-card">
                    <h3 class="destination-card__name">{{ destinationInfo.name }}</h3>
                    <p class="destination-card__meta">
                      <span class="mono">{{ destinationInfo.code || '—' }}</span>
                      <span v-if="destinationInfo.area"> · {{ destinationInfo.area }}</span>
                      <span v-if="destinationInfo.distanceText"> · {{ destinationInfo.distanceText }}</span>
                    </p>
                    <p v-if="destinationInfo.address" class="destination-card__address">{{ destinationInfo.address }}</p>
                    <p v-if="destinationInfo.routesText" class="destination-card__routes">{{ destinationInfo.routesText }}</p>
                  </div>
                  <p v-else class="station-slot__hint">在地图上右键点选目的地站点</p>
                </section>
              </div>
            </template>

            <template v-else-if="drawerTab === 'line'">
              <SelectedLineDetailCard
                v-if="selectedLineDetail"
                embedded
                :line="selectedLineDetail"
                :station-id="selectedLineStation.id"
                :station-name="selectedLineStation.name"
                :loads="selectedLineLoads"
                :loading="isSelectedLineLoading"
                :error="selectedLineLoadError"
                @close="closeDrawer"
              />
              <div v-else class="context-empty">
                <p class="context-empty__title">还没有选中的线路</p>
                <p class="context-empty__text">在"站点"页签里点一条经过线路，这里会显示运营时间、发车间隔与实时客载。</p>
                <button class="home-outline-button" type="button" @click="drawerTab = 'station'">去看站点</button>
              </div>
            </template>

            <template v-else>
              <SelectedRouteDetailCard
                v-if="selectedRecommendedRoute"
                embedded
                :route="selectedRecommendedRoute"
                :rating="userRating"
                :rating-message="ratingMessage"
                :favorite-message="favoriteMessage"
                :favorite-loading="favoriteLoading"
                @rate="handleRateRoute"
                @favorite="handleFavoriteRoute"
                @confirm="confirmRecommendedRoute"
                @close="closeDrawer"
              />
              <div v-else class="context-empty">
                <p class="context-empty__title">还没有选中的路线</p>
                <p class="context-empty__text">先在左侧查询路线，再点结果列表里的任意一条，这里会显示完整行程与推荐说明。</p>
                <button class="home-outline-button" type="button" @click="searchRoutes">去查询路线</button>
              </div>
            </template>
          </div>

          <!-- 客流固定区：始终展示当前站点的客流趋势，不占用页签 -->
          <section class="context-flow" aria-label="站点客流趋势">
            <header class="context-flow__head">
              <p class="label">客流趋势 / FLOW</p>
              <span class="context-flow__station">{{ flowStationLabel }}</span>
            </header>
            <div class="home-flow-bars" aria-hidden="true">
              <span
                v-for="(bar, index) in flowBars"
                :key="index"
                class="home-flow-bar"
                :style="{ height: `${bar.height}%`, opacity: bar.opacity }"
              ></span>
            </div>
            <div class="home-flow-axis mono" aria-hidden="true">
              <span>00</span><span>06</span><span>12</span><span>18</span><span>23</span>
            </div>
            <div class="home-flow-total">
              <strong class="num">{{ flowTotalText }}</strong>
              <span>人次 / 30 分钟</span>
            </div>
          </section>
        </section>
      </aside>

      <!-- AI 悬浮按钮：固定右下，保留拖拽逻辑 -->
      <AiAssistantTrigger
        v-show="!isAiChatOpen && !drawerVisible"
        class="home-ai-trigger"
        :style="{ left: `${floatPosition.x}px`, top: `${floatPosition.y}px` }"
        @drag-start="startFloatDrag"
        @toggle="toggleAiChat"
      />

      <div class="map-footer home-map-footer">MAP DATA © LTA · OSM</div>
    </section>


  </section>
</template>

          

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BusMap from '@/modules/map/components/BusMap.vue'
import RouteResultsPopup from '@/modules/home/components/RouteResultsPopup.vue'
import SelectedRouteDetailCard from '@/modules/home/components/SelectedRouteDetailCard.vue'
import SelectedLineDetailCard from '@/modules/home/components/LineSelectionDetailCard.vue'
import SelectedStationDetailCard from '@/modules/home/components/SelectedStationDetailCard.vue'
import AiAssistantPanel from '@/modules/ai-assistant/components/AiAssistantPanel.vue'
import AiAssistantTrigger from '@/modules/ai-assistant/components/AiAssistantTrigger.vue'
import { useAiTravelConversation } from '@/modules/ai-assistant/composables/useAiTravelConversation'
import { getLocationDetail, getNearbyLocations, searchLocations } from '@/api/location'
import { estimateWalkingTime, evaluateTravelExperience, getEta, getRealtimePassengerLoad } from '@/api/intelligence'
import { getCachedBusArrival, getTrafficHeatmap, postTrafficHeatmap } from '@/api/map'
import { getProgressiveRouteRecommendations } from '@/api/recommendation'
import { getPassengerFlowTrend } from '@/api/history'
import { recordRouteSelection } from '@/api/user'
import { describeTrafficHeatmap } from '@/modules/map/trafficHeatmap'
import {
  getAllStationCoordinates,
  getLineDetail,
  getStationDetail,
  getStationLines,
  searchNearbyStations
} from '@/api/transit'
import { getApiHealth } from '@/api/health'
import { getWeatherOverview } from '@/api/weather'
import { getRealtimeVehicles } from '@/api/vehicle'
import { buildWeatherAdvice, buildWeatherSummary, formatFeelsLike, formatHumidity, formatWeatherTime, formatWind } from '@/modules/home/weatherDisplay'
import { getApiErrorMessage, unwrapData, unwrapList } from '@/api/response'
import { lineStatusLabel } from '@/utils/labels'
import { addUserFavorite, triggerArrivalRefresh } from '@/api/user'

const refreshArrivals = () => {
  triggerArrivalRefresh().catch(() => {})
}

const handleInitialDataLoaded = () => {
  refreshArrivals()
  syncJourneyMarkers()
}

const busMapRef = ref(null)
const query = reactive({ start: 'Aft Braddell Rd', end: 'New Tech Pk' })
const selectedJourneyStations = reactive({ start: null, end: null })
const stationSuggestions = reactive({ start: [], end: [] })
const stationSuggestionOpen = reactive({ start: false, end: false })
const stationSuggestionLoading = reactive({ start: false, end: false })
const stationSuggestionSequence = { start: 0, end: 0 }
const stationSuggestionTimers = { start: null, end: null }

/* 定位与附近站点：附近站点/地点接口 + 全量站点坐标兜底候选 */
const DEFAULT_NEARBY_LOCATION = Object.freeze({ latitude: 1.3521, longitude: 103.8198 })
const NEARBY_RADIUS_KM = 2
const STATION_COORDINATE_TTL_MS = 5 * 60 * 1000
const nearbyInfo = reactive({ summary: '', loading: false })
const lastKnownOrigin = reactive({ latitude: null, longitude: null })
const stationCoordinateCache = { stations: [], fetchedAt: 0, promise: null }
let nearbyRequestSequence = 0

const toRadians = (value) => value * Math.PI / 180

const stationCoordinateOf = (station) => {
  const rawLatitude = station?.latitude ?? station?.lat
  const rawLongitude = station?.longitude ?? station?.lng
  if (
    rawLatitude === null || rawLatitude === undefined || rawLatitude === ''
    || rawLongitude === null || rawLongitude === undefined || rawLongitude === ''
  ) {
    return null
  }
  const latitude = finiteCoordinate(rawLatitude)
  const longitude = finiteCoordinate(rawLongitude)
  return latitude === null || longitude === null ? null : { latitude, longitude }
}

const distanceMetersBetween = (origin, target) => {
  const earthRadius = 6371000
  const deltaLat = toRadians(target.latitude - origin.latitude)
  const deltaLng = toRadians(target.longitude - origin.longitude)
  const a = Math.sin(deltaLat / 2) ** 2
    + Math.cos(toRadians(origin.latitude)) * Math.cos(toRadians(target.latitude)) * Math.sin(deltaLng / 2) ** 2
  return earthRadius * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))
}

const formatNearbyDistance = (meters) => (
  meters >= 1000 ? `${(meters / 1000).toFixed(1)} km` : `${Math.max(0, Math.round(meters))} m`
)

const withNearbyDistance = (origin) => (station) => {
  const coordinate = stationCoordinateOf(station)
  if (!coordinate) return null
  const declared = Number(station?.distance_km)
  const distanceMeters = Number.isFinite(declared) && declared >= 0
    ? declared * 1000
    : distanceMetersBetween(origin, coordinate)
  return { ...station, latitude: coordinate.latitude, longitude: coordinate.longitude, distanceMeters }
}

const dedupeStations = (stations) => {
  const seen = new Set()
  return stations.filter((station) => {
    const id = stationIdOf(station)
    const key = id ? `id:${id}` : `name:${stationNameOf(station)}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}
const notice = ref('')
const recommendation = ref(null)
const isSearching = ref(false)
const backendHealth = reactive({
  state: 'checking',
  label: '\u540e\u7aef\u76d1\u542c\uff1a\u68c0\u67e5\u4e2d',
  lastOnlineLabel: '',
  consecutiveFailures: 0
})
const backendHealthIntervalMs = 5000
const backendHealthTimeoutMs = 6000
const backendHealthOfflineThreshold = 1
let backendHealthRequestPending = false
let backendHealthTimer = null
const panelMode = ref('search')
const isInfoPanelOpen = ref(false)
const isAiChatOpen = ref(false)
const selectedInfo = reactive({
  id: '',
  name: '',
  crowd: '',
  status: '',
  eta: '',
  routes: '',
  chart: [42, 70, 56, 88, 64],
  flowSource: 'local',
  flowSummary: '',
  routesList: [],
  lineIds: [],
  stationCode: '',
  busStopCode: '',
  stationStatus: '',
  address: '',
  zone: '',
  latitude: null,
  longitude: null
})
const floatPosition = reactive({ x: window.innerWidth - 88, y: window.innerHeight - 88 })
const clampAssistantPosition = () => {
  floatPosition.x = Math.min(Math.max(16, floatPosition.x), Math.max(16, window.innerWidth - 88))
  floatPosition.y = Math.min(Math.max(76, floatPosition.y), Math.max(76, window.innerHeight - 88))
}
onMounted(() => window.addEventListener('resize', clampAssistantPosition))
onBeforeUnmount(() => window.removeEventListener('resize', clampAssistantPosition))
const dragState = reactive({
  dragging: false,
  moved: false,
  offsetX: 0,
  offsetY: 0,
  startX: 0,
  startY: 0
})

const DEFAULT_WEATHER_LOCATION = Object.freeze({ latitude: 1.418, longitude: 103.839 })
const weatherOverview = ref(null)
const weatherLoading = ref(false)
const weatherError = ref('')
const isWeatherOpen = ref(false)
let weatherRefreshTimer = null
let weatherRequestSequence = 0

const weatherSummary = computed(() => buildWeatherSummary(weatherOverview.value, {
  loading: weatherLoading.value,
  error: weatherError.value
}))
const weatherAdvice = computed(() => buildWeatherAdvice(weatherOverview.value))
const localTips = computed(() => [
  {
    label: '天气',
    value: weatherSummary.value.value,
    tip: weatherSummary.value.tip,
    tone: 'weather',
    clickable: true
  },
  {
    label: '穿衣',
    value: weatherAdvice.value.wear.value,
    tip: weatherAdvice.value.wear.tip,
    tone: 'wear'
  },
  {
    label: '出行',
    value: weatherAdvice.value.travel.value,
    tip: weatherAdvice.value.travel.tip,
    tone: 'travel'
  },
  {
    label: '客流',
    value: selectedInfo.crowd || '地图查看',
    tip: '客流数据来自后端/地图，点击站点查看实时详情。',
    tone: 'flow'
  }
])

const routeOptions = ref([])
const selectedRecommendedRoute = ref(null)
const selectedLineDetail = ref(null)
const selectedLineLoads = ref([])
const selectedLineStation = reactive({ id: null, name: '' })
const isSelectedLineLoading = ref(false)
const selectedLineLoadError = ref('')
let selectedLineRequestSequence = 0
const isStationDetailOpen = ref(false)
const isRoutesExpanded = ref(false)
const rawRouteOptions = ref([])
const resolvedJourney = reactive({ startStationId: null, endStationId: null })
const stationEtaRefreshIntervalMs = 30000
let stationEtaRefreshTimer = null
let stationEtaRefreshStop = null

/* ------------------------------------------------------------------ */
/* 工作台外壳：状态、图层、客流卡、三态与评价/收藏                        */
/* ------------------------------------------------------------------ */

const route = useRoute()
const router = useRouter()
const startInputRef = ref(null)
const endInputRef = ref(null)
const searchStatus = ref('idle')
const searchError = ref(null)
const stationFlowTotal = ref(null)
const userRating = ref(0)
const ratingMessage = ref('')
const favoriteMessage = ref('')
const favoriteLoading = ref(false)
const arrivalRefreshing = ref(false)
const defaultFlow = reactive({ chart: [], total: null, stationName: '', stationCode: '' })
const layers = reactive({ routes: false, stops: true, heatmap: false })
const heatmapOverview = ref(null)
const heatmapLoading = ref(false)
const heatmapDescription = computed(() => describeTrafficHeatmap(heatmapOverview.value))
let heatmapRequestSequence = 0
let heatmapRefreshTimer = null

const invalidateHeatmap = () => {
  heatmapRequestSequence += 1
  heatmapLoading.value = false
  heatmapOverview.value = null
  busMapRef.value?.hideTrafficHeatmap()
}
const layerChips = Object.freeze([
  { key: 'routes', label: '线路' },
  { key: 'stops', label: '站点' },
  { key: 'heatmap', label: '热力图' }
])

const formatSgtClock = () => new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Singapore',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false
}).format(new Date())

const updatedClock = ref(formatSgtClock())
let clockTimer = null

// 右侧上下文抽屉：一个容器 + 四个页签，替代原来互斥弹出的多张卡片。
const drawerVisible = ref(false)
const drawerTab = ref('station')
// 当前关注/选中的线路，仅用于热力图等联动，不参与站点对象的字段。
const focusedLineId = ref(null)
// 右键选中的目的地（与左键选中的起点分开保存，站点页签上下两段展示）
const destinationInfo = reactive({
  active: false,
  id: '',
  name: '',
  code: '',
  area: '',
  address: '',
  routesText: '',
  distanceText: ''
})
const contextTabs = Object.freeze([
  { key: 'station', label: '站点' },
  { key: 'line', label: '线路' },
  { key: 'route', label: '路线' }
])
// 热力图必须依附于一条具体线路：推荐路线、线路详情或地图上聚焦的线路。
const canUseHeatmap = computed(() => Boolean(
  selectedRecommendedRoute.value?.line_ids?.length
  || selectedRecommendedRoute.value?.line_id
  || selectedLineDetail.value?.line_id
  || focusedLineId.value
))

const currentTabLabel = computed(() => (
  contextTabs.find((tab) => tab.key === drawerTab.value)?.label || '详情'
))

const isRightPanelOpen = computed(() => Boolean(isAiChatOpen.value || drawerVisible.value))

const closeDrawer = () => {
  drawerVisible.value = false
}

// 点击地图空白处：清空之前的选择并收起抽屉。
const handleBlankMapClick = () => {
  invalidateHeatmap()
  focusedLineId.value = null
  drawerVisible.value = false
  selectedRecommendedRoute.value = null
  selectedLineDetail.value = null
  selectedJourneyStations.start = null
  selectedJourneyStations.end = null
  destinationInfo.active = false
  syncJourneyMarkers()
  closeStationDetail()
  busMapRef.value?.hideRoutes()
  layers.routes = false
  busMapRef.value?.hideTrafficHeatmap()
  layers.heatmap = false
}

const lifeTips = computed(() => localTips.value.filter((item) => item.label !== '天气'))

const ltaStatusText = computed(() => {
  if (backendHealth.state === 'online') return 'LTA · 实时数据在线'
  if (backendHealth.state === 'offline') return 'LTA · 实时数据离线'
  return 'LTA · 连接检查中'
})

const weatherCurrent = computed(() => weatherOverview.value?.current || null)
const weatherToday = computed(() => weatherOverview.value?.today || null)
const weatherTempText = computed(() => {
  const summary = String(weatherSummary.value.value || '')
  const match = summary.match(/-?\d+(?:\.\d+)?°C/)
  if (match) return match[0]
  const temperature = Number(weatherCurrent.value?.temperature_c)
  return Number.isFinite(temperature) ? `${temperature.toFixed(1)}°C` : '--'
})
const weatherConditionText = computed(() => {
  const current = weatherCurrent.value
  if (current) {
    const zh = current.forecast_zh || current.forecast || '天气数据'
    const en = current.forecast && current.forecast_zh ? ` · ${current.forecast}` : ''
    return `${zh}${en}`
  }
  return String(weatherSummary.value.value || weatherSummary.value.tip || '天气数据暂不可用')
})
const weatherMetaText = computed(() => {
  const current = weatherCurrent.value
  if (!current) return ''
  return `体感 ${formatFeelsLike(weatherOverview.value)} · 湿度 ${formatHumidity(weatherOverview.value)}`
})
const weatherWindText = computed(() => {
  const current = weatherCurrent.value
  if (!current) return ''
  const today = weatherToday.value || {}
  const low = Number(today.wind_speed_low_kmh)
  const high = Number(today.wind_speed_high_kmh)
  const speed = Number.isFinite(low) && Number.isFinite(high) ? `${low.toFixed(0)}–${high.toFixed(0)} km/h` : '--'
  const wind = today.wind_direction ? `${today.wind_direction} ${speed}` : speed
  const observed = formatWeatherTime(current.observed_at || weatherOverview.value?.observed_at)
  return `风 ${wind}${observed ? ` · ${observed} 观测` : ''}`
})

const stationCodeLabel = computed(() => (
  selectedInfo.stationCode || selectedInfo.busStopCode || selectedInfo.id || '—'
))
const stationAreaLabel = computed(() => {
  const name = String(selectedInfo.name || '').trim().toUpperCase()
  return name.split(/\s+/).find(Boolean) || 'LTA'
})
const stationTodayFlow = computed(() => {
  const summary = String(selectedInfo.flowSummary || '')
  const matched = summary.match(/总客流\s*([\d,]+)/)
  if (matched) return matched[1]
  const chart = Array.isArray(selectedInfo.chart) ? selectedInfo.chart : []
  if (!chart.length) return '--'
  const total = chart.reduce((sum, value) => sum + (Number(value) || 0), 0)
  return total ? formatNumber(total) : '--'
})
const stationCrowdNote = computed(() => (selectedInfo.crowd ? '实时估计' : '等待实时数据'))
const stationNextArrival = computed(() => {
  const eta = String(selectedInfo.eta || '').trim()
  if (!eta) return '—'
  return eta.replace(/^约\s*/, '').replace(/分钟$/, '分').trim()
})
const stationNextRouteLabel = computed(() => {
  const first = selectedInfo.routesList?.[0]
  const lineName = routeLineName(first) || String(selectedInfo.routes || '').split('/')[0].trim()
  const code = selectedInfo.stationCode || selectedInfo.busStopCode || selectedInfo.id || '—'
  return `${lineName || '—'} · ${code}`
})
const stationRoutePreview = computed(() => {
  if (Array.isArray(selectedInfo.routesList) && selectedInfo.routesList.length) {
    return selectedInfo.routesList.slice(0, 4)
  }
  return String(selectedInfo.routes || '')
    .split('/')
    .map((name) => name.trim())
    .filter(Boolean)
    .slice(0, 4)
    .map((lineName) => ({ line_name: lineName }))
})
const stationRouteTotal = computed(() => (
  selectedInfo.routesList?.length || stationRoutePreview.value.length
))
const stationArrivalRows = computed(() => {
  const preview = stationRoutePreview.value.slice(0, 3)
  if (!preview.length) {
    return [{ line: '—', eta: stationNextArrival.value, crowd: selectedInfo.crowd || '' }]
  }
  return preview.map((item, index) => ({
    line: routeLineName(item) || '—',
    eta: index === 0 ? stationNextArrival.value : '待更新',
    crowd: index === 0 ? (selectedInfo.crowd || '') : ''
  }))
})

const flowChartSource = computed(() => {
  if (selectedInfo.id && Array.isArray(selectedInfo.chart) && selectedInfo.chart.length) return selectedInfo.chart
  if (Array.isArray(defaultFlow.chart) && defaultFlow.chart.length) return defaultFlow.chart
  return Array.isArray(selectedInfo.chart) ? selectedInfo.chart : []
})
const flowBars = computed(() => {
  const values = flowChartSource.value
    .map((value) => Number(value))
    .filter((value) => Number.isFinite(value) && value >= 0)
  const source = values.length ? values : [42, 70, 56, 88, 64]
  const count = 12
  const sampled = Array.from({ length: count }, (_, index) => {
    if (source.length === 1) return source[0]
    const position = index * (source.length - 1) / (count - 1)
    const lowIndex = Math.floor(position)
    const highIndex = Math.ceil(position)
    const ratio = position - lowIndex
    return source[lowIndex] + (source[highIndex] - source[lowIndex]) * ratio
  })
  const peak = Math.max(...sampled, 1)
  return sampled.map((value) => ({
    height: Math.max(8, Math.round(value / peak * 100)),
    opacity: Math.min(0.75, 0.22 + value / peak * 0.5)
  }))
})
const flowTotalText = computed(() => {
  if (selectedInfo.id && Number.isFinite(Number(stationFlowTotal.value))) {
    return formatNumber(stationFlowTotal.value)
  }
  if (Number.isFinite(Number(defaultFlow.total)) && Number(defaultFlow.total) > 0) {
    return formatNumber(defaultFlow.total)
  }
  const chart = flowChartSource.value
  const total = chart.reduce((sum, value) => sum + (Number(value) || 0), 0) * 4
  return total ? formatNumber(total) : '--'
})
const flowStationLabel = computed(() => {
  const name = selectedInfo.name || defaultFlow.stationName || query.start || 'Singapore'
  const code = selectedInfo.stationCode || selectedInfo.busStopCode || defaultFlow.stationCode || ''
  return `${String(name).trim().toUpperCase()}${code ? ` · ${code}` : ''}`
})

function formatNumber(value) {
  const number = Number(value)
  return Number.isFinite(number) ? Math.round(number).toLocaleString('en-US') : '--'
}

function routeLineName(routeItem) {
  const text = String(
    routeItem?.line_name
    || routeItem?.service_no
    || routeItem?.title
    || routeItem?.line_code
    || routeItem?.id
    || ''
  ).trim()
  if (/^\d+$/.test(text)) return `${text} 路`
  return text || '线路'
}

function routeDirectionLabel(routeItem) {
  if (!routeItem) return '方向待定'
  if (routeItem.start_station || routeItem.end_station) {
    return `${routeItem.start_station || '起点待定'} → ${routeItem.end_station || '终点待定'}`
  }
  return routeItem.direction === 1 || routeItem.direction === '1'
    ? '正向'
    : routeItem.direction === 2 || routeItem.direction === '2'
      ? '反向'
      : '方向待定'
}

function isNoRouteSearchError(error) {
  return error?.response?.status === 404 || Number(error?.code) === 40400
}

function describeSearchError(error) {
  const status = Number(error?.response?.status)
  const statusText = {
    400: 'BAD REQUEST',
    401: 'UNAUTHORIZED',
    403: 'FORBIDDEN',
    404: 'NOT FOUND',
    408: 'REQUEST TIMEOUT',
    429: 'TOO MANY REQUESTS',
    500: 'INTERNAL SERVER ERROR',
    502: 'BAD GATEWAY',
    503: 'SERVICE UNAVAILABLE',
    504: 'GATEWAY TIMEOUT'
  }[status]
  const code = status
    ? `ERROR ${status} · ${statusText || 'REQUEST FAILED'}`
    : 'ERROR NETWORK · NO RESPONSE'
  return {
    code,
    detail: getApiErrorMessage(error, '网络异常或服务暂时不可用。'),
    time: `${formatSgtClock()} SGT`
  }
}

const selectedHeatmapContext = () => {
  const route = selectedRecommendedRoute.value
  if (route) {
    const segments = Array.isArray(route.segments) ? route.segments : []
    const routeSegments = segments
      .map((segment, index) => ({
        segment_order: Number(segment.segment_order) || index + 1,
        line_id: Number(segment.line_id ?? route.line_ids?.[index]),
        boarding_station_id: Number(segment.boarding_station_id ?? route.boarding_station?.station_id),
        alighting_station_id: Number(segment.alighting_station_id ?? route.alighting_station?.station_id)
      }))
      .filter((segment) => (
        Number.isInteger(segment.line_id) && segment.line_id > 0
        && Number.isInteger(segment.boarding_station_id) && segment.boarding_station_id > 0
        && Number.isInteger(segment.alighting_station_id) && segment.alighting_station_id > 0
      ))
    if (routeSegments.length) {
      return {
        routeId: String(route.routeId || route.route_id || route.id || 'route'),
        segments: routeSegments
      }
    }
  }

  const line = selectedLineDetail.value
  if (line) {
    const lineId = Number(line.line_id ?? line.id)
    const boardingStationId = Number(line.boarding_station_id ?? line.origin_station_id ?? selectedLineStation.id)
    const alightingStationId = Number(line.alighting_station_id ?? line.destination_station_id)
    if (
      Number.isInteger(lineId) && lineId > 0
      && Number.isInteger(boardingStationId) && boardingStationId > 0
      && Number.isInteger(alightingStationId) && alightingStationId > 0
      && boardingStationId !== alightingStationId
    ) {
      return {
        routeId: `line-${lineId}`,
        segments: [{
          segment_order: 1,
          line_id: lineId,
          boarding_station_id: boardingStationId,
          alighting_station_id: alightingStationId
        }]
      }
    }
  }
  return null
}

async function toggleLayer(key) {
  layers[key] = !layers[key]
  const mapApi = busMapRef.value
  if (key === 'routes') {
    if (layers.routes) mapApi?.showAllRoutes?.()
    else mapApi?.hideRoutes?.()
    return
  }
  if (key === 'stops') {
    mapApi?.setStopsVisible?.(layers.stops)
    return
  }
  if (key === 'heatmap') {
    if (!layers.heatmap) {
      invalidateHeatmap()
      return
    }
    if (!canUseHeatmap.value) {
      layers.heatmap = false
      notice.value = '先选中一条线路，再开启热力图'
      return
    }
    await loadHeatmapForSelection()
  }
}

/**
 * 按当前上下文加载热力分段：优先用推荐路线/线路详情的上下车站做批量计算，
 * 否则退回按 line_id 拉取；选中路线导致地图重新聚焦时也会再调一次，
 * 避免“勾选了热力图但被聚焦动作覆盖掉”的情况。
 */
const loadHeatmapForSelection = async ({ fit = true } = {}) => {
  const mapApi = busMapRef.value
  if (!layers.heatmap || !mapApi?.showTrafficHeatmap) return
  const sequence = ++heatmapRequestSequence
  heatmapLoading.value = true
  const heatmapContext = selectedHeatmapContext()
  try {
    let response
    if (heatmapContext) {
      response = await postTrafficHeatmap({
        route_id: heatmapContext.routeId,
        route_segments: heatmapContext.segments,
        match_radius_m: 35,
        stale_after_minutes: 15
      })
    } else {
      const lineId = Number(
        selectedLineDetail.value?.line_id
        ?? focusedLineId.value
        ?? 0
      )
      response = await getTrafficHeatmap(lineId > 0 ? { line_id: lineId, match_radius_m: 35 } : {})
    }
    if (sequence !== heatmapRequestSequence || !layers.heatmap) return
    const heatmap = unwrapData(response, {})
    heatmapOverview.value = heatmap
    const count = mapApi.showTrafficHeatmap(heatmap.traffic_segments || [], heatmap.route_segments || [], { fit }) || 0

    if (!count) {
      layers.heatmap = false
      notice.value = '当前选中线路暂无可用的道路拥堵热力数据'
    } else {
      notice.value = heatmap.matched_count
        ? `已显示 ${heatmap.matched_count} 段有效路况${heatmap.replay ? '（实采回放）' : ''}，未覆盖部分标灰`
        : '当前乘车区间暂无有效路况，已标灰；可点击刷新路况'
    }
  } catch (error) {
    if (sequence !== heatmapRequestSequence || !layers.heatmap) return
    invalidateHeatmap()
    notice.value = getApiErrorMessage(error, '道路热力图加载失败')
  } finally {
    if (sequence === heatmapRequestSequence) heatmapLoading.value = false
  }
}

async function refreshStationArrivals() {
  if (arrivalRefreshing.value) return
  arrivalRefreshing.value = true
  notice.value = '正在刷新实时到站…'
  try {
    await triggerArrivalRefresh()
    if (stationEtaRefreshStop) await loadStationRealtime(stationEtaRefreshStop)
    notice.value = '实时到站信息已刷新'
  } catch (error) {
    notice.value = getApiErrorMessage(error, '刷新到站失败，请稍后重试')
  } finally {
    arrivalRefreshing.value = false
  }
}

async function handleRateRoute(score) {
  userRating.value = score
  ratingMessage.value = ''
  const routeItem = recommendation.value || routeOptions.value[0]
  if (!routeItem) {
    ratingMessage.value = '暂无可评价的路线'
    return
  }
  const load = routeItem.predicted_load
  if (!load || (load.predicted_load_rate == null && !load.predicted_load_level)) {
    ratingMessage.value = `已记录 ${score} 星（当前路线缺少客流数据，未提交后端）`
    return
  }
  try {
    await evaluateTravelExperience({
      eta_minutes: Number(routeItem.total_time_minutes ?? routeItem.predicted_eta_minutes ?? routeItem.eta) || 0,
      predicted_load_rate: load.predicted_load_rate ?? null,
      predicted_load_level: load.predicted_load_level ?? null,
      transfer_count: Number(routeItem.transfer_count) || 0,
      walk_time_minutes: Number(routeItem.walk_time_minutes) || 0,
      station_flow_level: selectedInfo.crowd || undefined,
      reliability_score: Number.isFinite(Number(routeItem.reliability_score))
        ? Number(routeItem.reliability_score)
        : undefined
    })
    ratingMessage.value = `已记录本次出行体验 ${score} 星`
  } catch {
    ratingMessage.value = '体验评价提交失败，已保留本地评分'
  }
}

async function handleFavoriteRoute() {
  if (favoriteLoading.value) return
  favoriteMessage.value = ''
  const routeItem = recommendation.value || routeOptions.value[0]
  if (!routeItem) {
    favoriteMessage.value = '暂无可收藏的路线'
    return
  }
  const lineId = Number(routeItem.line_ids?.[0] ?? routeItem.line_id ?? routeItem.id)
  if (!Number.isInteger(lineId) || lineId <= 0) {
    favoriteMessage.value = '当前路线缺少线路编号，暂不能收藏'
    return
  }
  favoriteLoading.value = true
  try {
    await addUserFavorite({
      favorite_type: 'route',
      target_id: Math.trunc(lineId),
      target_name: routeItem.title || `线路 ${lineId}`
    })
    favoriteMessage.value = '已加入收藏'
  } catch (error) {
    if (error?.response?.status === 409) favoriteMessage.value = '该线路已在收藏中'
    else favoriteMessage.value = getApiErrorMessage(error, '收藏失败，请稍后重试')
  } finally {
    favoriteLoading.value = false
  }
}

function closeSearchResults() {
  recommendation.value = null
  searchStatus.value = 'idle'
  searchError.value = null
}

function handleModifySearch() {
  closeSearchResults()
  endInputRef.value?.focus()
}

function closeAiChat() {
  isAiChatOpen.value = false
}

async function loadDefaultFlow() {
  if (selectedInfo.id) return
  try {
    const station = await searchStation(query.start)
    if (!station) return
    defaultFlow.stationName = stationNameOf(station)
    defaultFlow.stationCode = station.station_code || station.bus_stop_code || ''
    const stationId = stationIdOf(station)
    if (!stationId) return
    const response = await getPassengerFlowTrend({ station_id: stationId, granularity: 'hour' })
    const data = response?.data || {}
    const items = Array.isArray(data) ? data : (data.items || [])
    const summary = data.summary || {}
    const chart = buildChartFromFlow(items, summary.total_flow)
    if (chart && chart.length) defaultFlow.chart = chart
    const total = summary.total_flow ?? items.reduce((sum, item) => sum + (Number(item.total_flow) || 0), 0)
    if (Number.isFinite(Number(total)) && Number(total) > 0) defaultFlow.total = Number(total)
  } catch {
    // 客流卡保持本地占位柱状图；后端恢复后由站点流程刷新。
  }
}

watch(() => route.query.ai, (value) => {
  if (value === '1') isAiChatOpen.value = true
}, { immediate: true })

watch(isAiChatOpen, (open) => {
  if (open || route.query.ai !== '1') return
  const nextQuery = { ...route.query }
  delete nextQuery.ai
  router.replace({ query: nextQuery }).catch(() => {})
})

const panelLabel = computed(() => {
  if (panelMode.value === 'station') return '站点信息'
  if (panelMode.value === 'road') return '路线详情'
  return '乘客端'
})

const panelTitle = computed(() => selectedInfo.name || '首页')

const panelSubtitle = computed(() => {
  if (panelMode.value === 'station') return '查看站点客流'
  if (panelMode.value === 'road') return '查看路线详情'
  return '点击展开搜索'
})

const weatherTone = computed(() => weatherSummary.value.tone)

const finiteCoordinate = (value) => {
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

const weatherRequestLocation = () => ({
  latitude: selectedInfo.latitude ?? DEFAULT_WEATHER_LOCATION.latitude,
  longitude: selectedInfo.longitude ?? DEFAULT_WEATHER_LOCATION.longitude
})

const loadWeather = async () => {
  if (weatherLoading.value) return
  const requestSequence = ++weatherRequestSequence
  weatherLoading.value = true
  if (!weatherOverview.value) weatherError.value = ''
  try {
    const response = await getWeatherOverview(weatherRequestLocation())
    const data = unwrapData(response, null)
    if (requestSequence !== weatherRequestSequence) return
    if (!data) {
      weatherError.value = '天气数据暂不可用'
      return
    }
    weatherOverview.value = data
    weatherError.value = data.available === false
      ? (data.message || '天气数据暂不可用')
      : ''
  } catch (error) {
    if (requestSequence !== weatherRequestSequence) return
    weatherError.value = getApiErrorMessage(error, '天气数据暂不可用')
    if (weatherOverview.value) {
      weatherOverview.value = {
        ...weatherOverview.value,
        stale: true,
        message: '天气服务暂不可用，显示上次数据'
      }
    }
  } finally {
    if (requestSequence === weatherRequestSequence) weatherLoading.value = false
  }
}

const openWeatherPanel = () => {
  isWeatherOpen.value = true
  // Follow the latest selected station; the backend caches each area query.
  loadWeather()
}

const refreshWeather = () => loadWeather()

const chartCaption = computed(() => {
  if (selectedInfo.flowSource === 'backend') {
    return `\u6570\u636e\u6765\u6e90\uff1a\u540e\u7aef\u5386\u53f2\u5ba2\u6d41\u63a5\u53e3${selectedInfo.flowSummary ? ` · ${selectedInfo.flowSummary}` : ''}`
  }
  return '\u6682\u65e0\u540e\u7aef\u5ba2\u6d41\u6570\u636e\uff0c\u5148\u663e\u793a\u5730\u56fe\u7ad9\u70b9\u4fe1\u606f\u3002'
})

const buildChartFromFlow = (items, maxValue) => {
  if (!Array.isArray(items) || !items.length) return null
  const peak = Math.max(maxValue || 1, ...items.map((item) => Number(item.total_flow) || 0))
  if (!peak) return null
  return items
    .slice(0, 6)
    .map((item) => Math.max(6, Math.round((Number(item.total_flow || 0) / peak) * 100)))
}

const loadStationFlowChart = async (station) => {
  const stationId = station?.station_id ?? station?.stop_id
  if (stationId === undefined || stationId === null) return
  try {
    const response = await getPassengerFlowTrend({ station_id: stationId, granularity: 'hour' })
    const data = response?.data || {}
    const items = Array.isArray(data) ? data : (data.items || [])
    const summary = data.summary || {}
    const chart = buildChartFromFlow(items, summary.total_flow)

    if (String(selectedInfo.id) !== String(stationId)) return

    if (chart && chart.length) selectedInfo.chart = chart
    selectedInfo.flowSource = 'backend'

    const totalFlow = summary.total_flow ?? items.reduce((sum, item) => sum + (Number(item.total_flow) || 0), 0)
    stationFlowTotal.value = Number.isFinite(Number(totalFlow)) && Number(totalFlow) > 0 ? Number(totalFlow) : null
    const dominantLevel = summary.dominant_flow_level || items.find((item) => item.flow_level)?.flow_level
    selectedInfo.crowd = dominantLevel ? loadLevelText(dominantLevel) : (totalFlow ? String(totalFlow) : selectedInfo.crowd)
    selectedInfo.status = totalFlow ? `\u603b\u5ba2\u6d41 ${totalFlow}` : '\u5386\u53f2\u5ba2\u6d41\u5df2\u63a5\u5165'
    selectedInfo.flowSummary = `\u603b\u5ba2\u6d41 ${totalFlow || '--'} · \u4e3b\u8981\u7b49\u7ea7 ${dominantLevel ? loadLevelText(dominantLevel) : '--'}`
  } catch (error) {
    selectedInfo.flowSource = 'local'
    selectedInfo.flowSummary = ''
    stationFlowTotal.value = null
  }
}

const firstStationServiceNo = (station) => {
  const serviceNos = station?.service_nos
  if (Array.isArray(serviceNos)) return serviceNos.find(Boolean) || ''
  return String(serviceNos || '').split('|').map((item) => item.trim()).find(Boolean) || ''
}

const loadStationRealtime = async (station) => {
  const stationId = Number(station?.station_id ?? station?.stop_id)
  const lineId = Number(station?.line_ids?.[0] ?? station?.line_id)
  const busStopCode = String(station?.bus_stop_code || station?.station_code || '').trim()
  const serviceNo = firstStationServiceNo(station)

  try {
    if (busStopCode) {
      const arrivalResponse = await getCachedBusArrival({
        bus_stop_code: busStopCode,
        ...(serviceNo ? { service_no: serviceNo } : {})
      })
      if (String(selectedInfo.id) !== String(stationId)) return

      const arrival = unwrapData(arrivalResponse, {})?.next_arrival
      const eta = arrival?.eta_minutes
      if (Number.isFinite(Number(eta))) {
        selectedInfo.eta = `\u7ea6 ${Number(eta).toFixed(1)} \u5206\u949f`
        if (arrival?.load_code) selectedInfo.crowd = loadLevelText(arrival.load_code)
        return
      }
    }

    if (!Number.isFinite(stationId) || !Number.isFinite(lineId)) return
    const vehicleResponse = await getRealtimeVehicles({ line_id: lineId })
    const vehicle = unwrapList(vehicleResponse, 'vehicles')[0]
    if (!vehicle?.vehicle_id) return

    const etaOutcome = await getEta({ vehicle_id: Number(vehicle.vehicle_id), target_station_id: stationId, line_id: lineId })
    if (String(selectedInfo.id) !== String(stationId)) return

    const eta = etaOutcome?.data?.predicted_eta_minutes
    if (Number.isFinite(Number(eta))) selectedInfo.eta = `\u7ea6 ${Number(eta).toFixed(1)} \u5206\u949f`
  } catch {
    // Keep station cards on map/history data when realtime ETA is unavailable.
  }
}

const clearStationEtaRefreshTimer = () => {
  if (stationEtaRefreshTimer) {
    window.clearInterval(stationEtaRefreshTimer)
    stationEtaRefreshTimer = null
  }
  stationEtaRefreshStop = null
}

const startStationEtaRefreshTimer = (station) => {
  clearStationEtaRefreshTimer()
  const stationId = station?.station_id ?? station?.stop_id
  if (stationId === undefined || stationId === null) return

  stationEtaRefreshStop = {
    ...station,
    line_ids: Array.isArray(station?.line_ids) ? [...station.line_ids] : station?.line_ids
  }
  stationEtaRefreshTimer = window.setInterval(() => {
    if (!isStationDetailOpen.value || String(selectedInfo.id) !== String(stationId)) {
      clearStationEtaRefreshTimer()
      return
    }
    loadStationRealtime(stationEtaRefreshStop)
  }, stationEtaRefreshIntervalMs)
}

function loadLevelText(level) {
  const map = {
    seats_available: '预计有座',
    standing_available: '可站立',
    limited_standing: '较拥挤',
    overcrowded: '过度拥挤',
    SEA: '预计有座',
    SDA: '可站立',
    LSD: '较拥挤',
    UNKNOWN: '未知客流',
    low: '舒适',
    medium: '适中',
    high: '拥挤'
  }
  return map[level] || level || '未知客流'
}

const normalizeChart = (chart) => {
  if (Array.isArray(chart)) return chart
  if (typeof chart === 'string') {
    return chart.split(',').map((item) => Number(item)).filter(Boolean)
  }
  return [44, 62, 78, 66, 58]
}

const normalizeRecommendation = (route) => ({
  ...route,
  id: route.line_ids?.[0] || route.route_id,
  routeId: route.route_id,
  title: route.segments?.map((item) => item.line_name).filter(Boolean).join(' → ') || `路线 ${route.route_id}`,
  reason: route.reason || '后端已生成推荐路线。',
  eta: Number(route.predicted_eta_minutes ?? route.total_time_minutes ?? 0).toFixed(1),
  score: Number(route.experience_score ?? 0).toFixed(1),
  load: loadLevelText(route.predicted_load?.predicted_load_level),
  status: route.recommend_types?.includes('best_experience') ? '综合推荐' : '可选路线',
  chart: [
    route.experience_score,
    Number(100 - (route.walk_time_minutes || 0)),
    route.predicted_load?.load_score,
    Number(100 - (route.transfer_count || 0) * 20),
    Number(100 - (route.total_time_minutes || 0))
  ].filter((value) => Number.isFinite(Number(value)))
})

const {
  messages: aiMessages,
  conversationId: aiConversationId,
  currentRoute: aiRecommendation,
  status: aiStatus,
  missingFields: aiMissingFields,
  isSending: aiSending,
  send: sendAiMessage,
  explainCurrentRoute: explainAiRoute,
  requestNextRoute: nextAiRoute,
  newConversation: newAiConversation
} = useAiTravelConversation({
  normalizeRoute: normalizeRecommendation,
  getJourneyContext: () => ({
    startStationId: resolvedJourney.startStationId,
    endStationId: resolvedJourney.endStationId,
    startName: query.start,
    endName: query.end,
    rawRoutes: rawRouteOptions.value.slice(0, 10)
  })
})

const findRouteForDestination = () => routeOptions.value[0] || null

const searchStation = async (keyword) => {
  const response = await searchLocations({
    keyword: keyword.trim(),
    page: 1,
    limit: 10,
    active_only: false
  })
  const stations = unwrapList(response, 'stations')
  const normalizedKeyword = keyword.trim().toLocaleLowerCase()
  return stations.find((station) =>
    String(station.station_name || '').trim().toLocaleLowerCase() === normalizedKeyword
    || String(station.station_code || station.bus_stop_code || '').trim().toLocaleLowerCase() === normalizedKeyword
  ) || stations[0] || null
}

const stationIdOf = (station) => {
  const stationId = Number(station?.station_id ?? station?.stop_id ?? station?.id)
  return Number.isInteger(stationId) && stationId > 0 ? stationId : null
}

const stationNameOf = (station) => String(station?.station_name || station?.stop_name || station?.name || '').trim()

const rememberJourneyStation = (type, station, { focus = true } = {}) => {
  const stationId = stationIdOf(station)
  const stationName = stationNameOf(station)
  if (!stationId || !stationName) return null

  const normalizedStation = { ...station, station_id: stationId, station_name: stationName }
  selectedJourneyStations[type] = normalizedStation
  query[type] = stationName
  resolvedJourney[type === 'start' ? 'startStationId' : 'endStationId'] = stationId
  stationSuggestions[type] = []
  stationSuggestionOpen[type] = false
  clearJourneyResults()
  if (focus) busMapRef.value?.focusStopByName(stationName)
  syncJourneyMarkers()
  return normalizedStation
}

const loadStationSuggestions = async (type) => {
  const keyword = query[type].trim()
  const sequence = ++stationSuggestionSequence[type]
  if (!keyword) {
    stationSuggestions[type] = []
    stationSuggestionOpen[type] = false
    return
  }

  stationSuggestionLoading[type] = true
  try {
    const response = await searchLocations({ keyword, page: 1, limit: 8, active_only: false })
    if (sequence !== stationSuggestionSequence[type]) return
    stationSuggestions[type] = unwrapList(response, 'stations')
    stationSuggestionOpen[type] = true
  } catch {
    if (sequence === stationSuggestionSequence[type]) stationSuggestions[type] = []
  } finally {
    if (sequence === stationSuggestionSequence[type]) stationSuggestionLoading[type] = false
  }
}

const handleStationInput = (type) => {
  if (type === 'start') nearbyInfo.summary = ''
  selectedJourneyStations[type] = null
  resolvedJourney[type === 'start' ? 'startStationId' : 'endStationId'] = null
  clearJourneyResults()
  syncJourneyMarkers()
  if (stationSuggestionTimers[type]) window.clearTimeout(stationSuggestionTimers[type])
  stationSuggestionTimers[type] = window.setTimeout(() => loadStationSuggestions(type), 180)
}

const openStationSuggestions = (type) => {
  if (stationSuggestions[type].length) stationSuggestionOpen[type] = true
  else if (query[type].trim()) loadStationSuggestions(type)
}

const closeStationSuggestions = (type) => {
  window.setTimeout(() => { stationSuggestionOpen[type] = false }, 120)
}

const chooseStationSuggestion = (type, station) => {
  const selected = rememberJourneyStation(type, station)
  if (!selected) return
  notice.value = type === 'start'
    ? `\u5df2\u5c06 ${selected.station_name} \u8bbe\u4e3a\u8d77\u70b9`
    : `\u5df2\u5c06 ${selected.station_name} \u8bbe\u4e3a\u76ee\u7684\u5730`
}

const resolveJourneyStation = async (type) => {
  const remembered = selectedJourneyStations[type]
  if (remembered && stationIdOf(remembered) && stationNameOf(remembered) === query[type].trim()) return remembered

  const stationId = resolvedJourney[type === 'start' ? 'startStationId' : 'endStationId']
  if (stationId) return { station_id: stationId, station_name: query[type].trim() }

  const station = await searchStation(query[type])
  return station ? rememberJourneyStation(type, station, { focus: false }) : null
}

const searchRoutes = async () => {
  if (isSearching.value) return
  invalidateHeatmap()
  panelMode.value = 'search'
  busMapRef.value?.clearSelection()
  recommendation.value = null
  selectedRecommendedRoute.value = null
  clearStationEtaRefreshTimer()
  routeOptions.value = []
  rawRouteOptions.value = []
  searchError.value = null
  ratingMessage.value = ''
  favoriteMessage.value = ''
  userRating.value = 0
  if (!query.start.trim() || !query.end.trim()) {
    notice.value = '请输入完整的起点和终点'
    searchStatus.value = 'idle'
    return
  }

  notice.value = '正在检索路线，首次查询可能需要几秒…'
  searchStatus.value = 'loading'
  isSearching.value = true
  backendHealth.state = backendHealth.lastOnlineLabel ? 'online' : 'checking'
  backendHealth.label = '\u540e\u7aef\u76d1\u542c\uff1a\u6b63\u5728\u5904\u7406\u68c0\u7d22'
  try {
    const [startStation, endStation] = await Promise.all([
      resolveJourneyStation('start'),
      resolveJourneyStation('end')
    ])
    if (!startStation || !endStation) {
      notice.value = '没有找到匹配站点，请输入更准确的站点名称'
      searchStatus.value = 'empty'
      return
    }
    if (startStation.station_id === endStation.station_id) {
      notice.value = '起点和终点不能是同一站点'
      searchStatus.value = 'empty'
      return
    }
    query.start = stationNameOf(startStation)
    query.end = stationNameOf(endStation)

    const { result } = await getProgressiveRouteRecommendations({
      startStationId: startStation.station_id,
      endStationId: endStation.station_id,
      allowTransfer: true,
      maxTransferCount: 2
    })
    rawRouteOptions.value = result.items
    routeOptions.value = rawRouteOptions.value.map(normalizeRecommendation)
    resolvedJourney.startStationId = Number(startStation.station_id)
    resolvedJourney.endStationId = Number(endStation.station_id)
    const bestRoute = rawRouteOptions.value.find(r => r.route_id === result.recommended_route_id) || rawRouteOptions.value[0]
    const matchedRoute = bestRoute ? normalizeRecommendation(bestRoute) : null
    if (!matchedRoute) {
      notice.value = '后端没有返回可用路线'
      searchStatus.value = 'empty'
      return
    }
    recommendation.value = {
      ...matchedRoute,
      title: `${startStation.station_name} → ${endStation.station_name}`
    }
    searchStatus.value = 'success'
    notice.value = `已找到 ${routeOptions.value.length} 条候选路线`
  } catch (error) {
    notice.value = getApiErrorMessage(error, '路线检索失败，请检查后端服务和站点数据')
    if (isNoRouteSearchError(error)) {
      searchStatus.value = 'empty'
    } else {
      searchStatus.value = 'error'
      searchError.value = describeSearchError(error)
    }
  } finally {
    isSearching.value = false
    checkBackendHealth()
  }
}

const checkBackendHealth = async () => {
  if (backendHealthRequestPending) return
  if (isSearching.value) {
    backendHealth.state = backendHealth.lastOnlineLabel ? 'online' : 'checking'
    backendHealth.label = '\u540e\u7aef\u76d1\u542c\uff1a\u6b63\u5728\u5904\u7406\u68c0\u7d22'
    return
  }
  backendHealthRequestPending = true
  try {
    const data = unwrapData(await getApiHealth({ timeout: backendHealthTimeoutMs }), {})
    if (data.status !== 'ok') throw new Error('Unexpected health status')
    backendHealth.state = 'online'
    backendHealth.label = `\u540e\u7aef\u76d1\u542c\uff1a\u6b63\u5e38${data.version ? ` \u00b7 ${data.version}` : ''}`
    backendHealth.lastOnlineLabel = backendHealth.label
    backendHealth.consecutiveFailures = 0
  } catch {
    if (isSearching.value) {
      backendHealth.state = backendHealth.lastOnlineLabel ? 'online' : 'checking'
      backendHealth.label = '\u540e\u7aef\u76d1\u542c\uff1a\u6b63\u5728\u5904\u7406\u68c0\u7d22'
      return
    }
    backendHealth.consecutiveFailures += 1
    if (backendHealth.consecutiveFailures >= backendHealthOfflineThreshold) {
      backendHealth.state = 'offline'
      backendHealth.label = '\u540e\u7aef\u76d1\u542c\uff1a\u672a\u8fde\u63a5'
    } else {
      backendHealth.state = 'checking'
      backendHealth.label = '\u540e\u7aef\u76d1\u542c\uff1a\u91cd\u8bd5\u4e2d'
    }
  } finally {
    backendHealthRequestPending = false
  }
}

const requestBrowserCoordinate = () => new Promise((resolve, reject) => {
  if (!navigator.geolocation?.getCurrentPosition) {
    reject(new Error('geolocation unavailable'))
    return
  }
  let settled = false
  const timer = window.setTimeout(() => {
    if (settled) return
    settled = true
    reject(new Error('geolocation timeout'))
  }, 6000)
  navigator.geolocation.getCurrentPosition(
    (position) => {
      if (settled) return
      settled = true
      window.clearTimeout(timer)
      const latitude = finiteCoordinate(position?.coords?.latitude)
      const longitude = finiteCoordinate(position?.coords?.longitude)
      if (latitude === null || longitude === null) {
        reject(new Error('invalid coordinate'))
        return
      }
      resolve({ latitude, longitude, source: 'browser' })
    },
    (error) => {
      if (settled) return
      settled = true
      window.clearTimeout(timer)
      reject(error instanceof Error ? error : new Error('geolocation failed'))
    },
    { enableHighAccuracy: false, timeout: 5000, maximumAge: 60000 }
  )
})

const loadStationCoordinates = async () => {
  const now = Date.now()
  if (stationCoordinateCache.stations.length && now - stationCoordinateCache.fetchedAt < STATION_COORDINATE_TTL_MS) {
    return stationCoordinateCache.stations
  }
  if (!stationCoordinateCache.promise) {
    stationCoordinateCache.promise = getAllStationCoordinates()
      .then((response) => {
        const stations = unwrapList(response, 'stations')
          .map((station) => {
            const coordinate = stationCoordinateOf(station)
            return coordinate ? { ...station, latitude: coordinate.latitude, longitude: coordinate.longitude } : null
          })
          .filter(Boolean)
        stationCoordinateCache.stations = stations
        stationCoordinateCache.fetchedAt = Date.now()
        return stations
      })
      .catch(() => [])
      .finally(() => {
        stationCoordinateCache.promise = null
      })
  }
  return stationCoordinateCache.promise
}

const getCurrentLocation = async (targetType = 'start') => {
  if (nearbyInfo.loading) return
  const sequence = ++nearbyRequestSequence
  nearbyInfo.loading = true
  nearbyInfo.summary = ''
  notice.value = '正在获取定位与附近站点…'

  let origin = null
  let usedFallback = false
  try {
    origin = await requestBrowserCoordinate()
  } catch {
    origin = { ...DEFAULT_NEARBY_LOCATION, source: 'fallback' }
    usedFallback = true
  }
  if (sequence !== nearbyRequestSequence) return
  lastKnownOrigin.latitude = origin.latitude
  lastKnownOrigin.longitude = origin.longitude

  try {
    const [nearbyStationsOutcome, nearbyLocationsOutcome, coordinateStations] = await Promise.all([
      searchNearbyStations({
        latitude: origin.latitude,
        longitude: origin.longitude,
        radius_km: NEARBY_RADIUS_KM
      }).catch(() => null),
      getNearbyLocations({
        latitude: origin.latitude,
        longitude: origin.longitude,
        radius_km: NEARBY_RADIUS_KM
      }).catch(() => null),
      loadStationCoordinates()
    ])
    if (sequence !== nearbyRequestSequence) return

    const nearbyStations = dedupeStations([
      ...unwrapList(nearbyStationsOutcome, 'stations'),
      ...unwrapList(nearbyLocationsOutcome, 'stations')
    ]).map(withNearbyDistance(origin)).filter(Boolean)

    const candidateStations = nearbyStations.length
      ? nearbyStations
      : dedupeStations(coordinateStations).map(withNearbyDistance(origin)).filter(Boolean)
    candidateStations.sort((a, b) => a.distanceMeters - b.distanceMeters)

    const nearest = candidateStations[0]
    if (!nearest) {
      nearbyInfo.summary = ''
      notice.value = '未获取到附近站点，可手动输入起点'
      return
    }

    const selected = rememberJourneyStation(targetType, nearest, { focus: true })
    const count = nearbyStations.length
      || candidateStations.filter((station) => station.distanceMeters <= NEARBY_RADIUS_KM * 1000).length
    nearbyInfo.summary = `附近 ${count} 个站点 · 最近 ${stationNameOf(nearest)} 约 ${formatNearbyDistance(nearest.distanceMeters)}`
    const sourceNote = usedFallback ? '定位不可用，已使用默认中心；' : ''
    notice.value = selected
      ? `${sourceNote}已将 ${selected.station_name} 设为起点`
      : `${sourceNote}已找到附近站点 ${stationNameOf(nearest)}`
  } catch {
    nearbyInfo.summary = ''
    notice.value = '附近站点获取失败，可手动输入起点'
  } finally {
    if (sequence === nearbyRequestSequence) nearbyInfo.loading = false
  }
}

const locateStation = (type) => {
  const station = selectedJourneyStations[type]
  const label = type === 'start' ? '起点' : '终点'
  if (station?.station_name) {
    busMapRef.value?.focusStopByName?.(station.station_name)
    notice.value = `已定位到${label}：${station.station_name}`
    return
  }
  getCurrentLocation(type)
}

const syncJourneyMarkers = () => {
  const toMarker = (station) => {
    if (!station) return null
    const latitude = Number(station.latitude ?? station.lat)
    const longitude = Number(station.longitude ?? station.lng)
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return null
    return { latitude, longitude, name: station.station_name || '' }
  }
  busMapRef.value?.setJourneyMarkers?.({
    origin: toMarker(selectedJourneyStations.start),
    destination: toMarker(selectedJourneyStations.end)
  })
}

const focusMapToCurrentLocation = () => {
  const focusedStop = busMapRef.value?.focusStopByName(query.start)
  if (!focusedStop) {
    notice.value = `请输入明确站点名称：${query.start || '未填写'}`
    return
  }

  notice.value = `地图已定位到：${focusedStop.stop_name}`
}

const reloadMapData = async () => {
  notice.value = '正在重新加载地图数据...'
  try {
    await busMapRef.value?.reloadMapData()
    notice.value = '地图数据已重新加载'
  } catch (error) {
    notice.value = getApiErrorMessage(error, '地图数据重新加载失败')
  }
}

const loadSelectedStationDetail = async (stop) => {
  const stationId = stationIdOf(stop)
  if (!stationId) return

  const [stationOutcome, locationOutcome] = await Promise.allSettled([
    getStationDetail(stationId),
    getLocationDetail(stationId)
  ])
  if (String(selectedInfo.id) !== String(stationId)) return

  if (stationOutcome.status === 'fulfilled') {
    const detail = unwrapData(stationOutcome.value, {})
    selectedInfo.name = detail.station_name || selectedInfo.name
    selectedInfo.stationCode = detail.station_code || detail.bus_stop_code || ''
    selectedInfo.busStopCode = detail.bus_stop_code || detail.station_code || ''
    selectedInfo.stationStatus = detail.status || ''
    if (detail.zone) selectedInfo.zone = detail.zone
    if (detail.address) selectedInfo.address = detail.address
  } else {
    selectedInfo.stationStatus = '\u8be6\u60c5\u6682\u65f6\u4e0d\u53ef\u7528'
  }

  // 地点详情只补充区域/地址，失败时保持站点接口与地图数据。
  if (locationOutcome.status === 'fulfilled') {
    const location = unwrapData(locationOutcome.value, {})
    if (location?.zone) selectedInfo.zone = location.zone
    if (location?.address) selectedInfo.address = location.address
  }
}

const stationLinesCache = new Map()

const loadSelectedStationRoutes = async () => {
  if (selectedInfo.lineIds.length) {
    try {
      await busMapRef.value?.ensureLineGeometry?.(selectedInfo.lineIds)
    } catch {
      // 线路几何加载失败不影响下方站点经过线路列表。
    }
  }
  const stationId = selectedInfo.id
  if (!stationId) return

  let routes = []
  try {
    if (!stationLinesCache.has(String(stationId))) {
      const response = await getStationLines(stationId)
      stationLinesCache.set(String(stationId), unwrapList(response, 'lines'))
    }
    routes = stationLinesCache.get(String(stationId)) || []
  } catch {
    stationLinesCache.delete(String(stationId))
    routes = []
  }
  if (String(selectedInfo.id) !== String(stationId)) return

  if (routes.length) {
    selectedInfo.routesList = routes.map(route => ({
      ...route,
      id: route.id || route.line_id,
      line_id: route.line_id,
      color: route.color || route.display_color || route.line_color
    }))
  } else {
    // 站点经过线路接口不可用时回退到地图已加载的线路要素。
    routes = busMapRef.value?.getStopRoutes(stationId) || []
    selectedInfo.routesList = routes.map(route => ({
      ...route.properties,
      id: route.id,
      color: route.properties.color || route.properties.display_color
    }))
  }
  isRoutesExpanded.value = true
}

const resetPanel = () => {
  clearStationEtaRefreshTimer()
  busMapRef.value?.clearSelection()
  panelMode.value = 'search'
  isInfoPanelOpen.value = true
  selectedInfo.id = ''
  selectedInfo.name = ''
  selectedInfo.crowd = ''
  selectedInfo.status = ''
  selectedInfo.eta = ''
  selectedInfo.routes = ''
  selectedInfo.chart = [42, 70, 56, 88, 64]
  selectedInfo.flowSource = 'local'
  selectedInfo.flowSummary = ''
  selectedInfo.routesList = []
  selectedInfo.lineIds = []
  selectedInfo.stationCode = ''
  selectedInfo.busStopCode = ''
  selectedInfo.stationStatus = ''
  selectedInfo.address = ''
  selectedInfo.zone = ''
  selectedInfo.latitude = null
  selectedInfo.longitude = null
  isStationDetailOpen.value = false
  isRoutesExpanded.value = false
  stationFlowTotal.value = null
  searchStatus.value = 'idle'
  searchError.value = null
  ratingMessage.value = ''
  favoriteMessage.value = ''
  userRating.value = 0
  busMapRef.value?.hideRoutes()
  busMapRef.value?.setJourneyMarkers?.({ origin: null, destination: null })
  layers.routes = false
}

const openChartPanel = (mode) => {
  panelMode.value = mode
  isInfoPanelOpen.value = true
  isAiChatOpen.value = false
}

const handleVehiclesUpdated = (count) => {
  if (!selectedRecommendedRoute.value) return
  const title = selectedRecommendedRoute.value.title || '当前路线'
  notice.value = count > 0 ? `${title} · ${count} 辆车在线` : `${title} · 暂无车辆在线`
}

const selectStation = (stop) => {
  clearStationEtaRefreshTimer()
  panelMode.value = 'station'
  isInfoPanelOpen.value = true
  isAiChatOpen.value = false
  isStationDetailOpen.value = true
  isRoutesExpanded.value = true
  drawerVisible.value = true
  drawerTab.value = 'station'
  selectedInfo.id = stop.stop_id
  selectedInfo.name = stop.stop_name
  selectedInfo.crowd = stop.crowd_level ? loadLevelText(stop.crowd_level) : '暂无实时客流'
  selectedInfo.status = '正在读取历史客流'
  selectedInfo.eta = stop.eta_minutes != null && Number.isFinite(Number(stop.eta_minutes))
    ? `约 ${Number(stop.eta_minutes).toFixed(1)} 分钟`
    : '暂无实时到站'
  selectedInfo.routes = stop.passing_routes?.join(' / ') || '暂无线路关联'
  selectedInfo.chart = stop.crowd_level === 'high' ? [68, 74, 82, 90, 76] : [34, 48, 56, 52, 44]
  selectedInfo.flowSource = 'local'
  selectedInfo.flowSummary = ''
  selectedInfo.routesList = []
  selectedInfo.lineIds = Array.isArray(stop.line_ids) ? [...stop.line_ids] : []
  selectedInfo.stationCode = stop.station_code || stop.bus_stop_code || ''
  selectedInfo.busStopCode = stop.bus_stop_code || stop.station_code || ''
  selectedInfo.stationStatus = stop.status || 'active'
  selectedInfo.address = stop.address || stop.road_name || ''
  selectedInfo.zone = stop.zone || ''
  selectedInfo.latitude = finiteCoordinate(stop.lat ?? stop.latitude)
  selectedInfo.longitude = finiteCoordinate(stop.lng ?? stop.longitude)

  // 选中站点即在地图上展示经过该站点的线路，并把图层状态同步为"已开启"。
  layers.routes = true
  const stationLineIds = Array.isArray(stop.line_ids) ? stop.line_ids.filter(Boolean) : []
  const mapApi = busMapRef.value
  const showStationLines = () => {
    busMapRef.value?.showStationRoutes?.({ stop_id: stop.stop_id, stop_name: stop.stop_name })
  }
  if (mapApi?.ensureLineGeometry && stationLineIds.length) {
    mapApi.ensureLineGeometry(stationLineIds).then(showStationLines).catch(() => {})
  } else {
    showStationLines()
  }

  loadSelectedStationDetail(stop)
  loadSelectedStationRoutes()
  loadStationFlowChart(stop)
  loadStationRealtime(stop)
  startStationEtaRefreshTimer(stop)
}

const clearJourneyResults = () => {
  selectedLineRequestSequence += 1
  recommendation.value = null
  selectedLineLoads.value = []
  selectedLineLoadError.value = ''
  isSelectedLineLoading.value = false
  busMapRef.value?.hideTrafficHeatmap()
  routeOptions.value = []
  rawRouteOptions.value = []
  selectedRecommendedRoute.value = null
  if (!isSearching.value) {
    searchStatus.value = 'idle'
    searchError.value = null
  }
}

const selectMapStop = (stop) => {
  const selected = rememberJourneyStation('start', stop, { focus: false })
  notice.value = selected ? `\u5df2\u5c06 ${selected.station_name} \u8bbe\u4e3a\u8d77\u70b9` : ''
  selectStation(stop)
}

const selectMapDestination = (stop) => {
  const selected = rememberJourneyStation('end', stop, { focus: false })
  if (!selected) return
  panelMode.value = 'search'
  isInfoPanelOpen.value = true
  isAiChatOpen.value = false
  isRoutesExpanded.value = false
  clearStationEtaRefreshTimer()

  // 右键目的地单独保存，站点页签里与左键起点上下分开展示。
  destinationInfo.active = true
  destinationInfo.id = String(selected.stop_id ?? '')
  destinationInfo.name = selected.station_name || ''
  destinationInfo.code = selected.station_code || selected.bus_stop_code || ''
  destinationInfo.area = String(selected.zone || '').toUpperCase()
  destinationInfo.address = selected.address || selected.road_name || ''
  const lines = [selected.service_nos, selected.line_names, selected.line_ids].flat().filter(Boolean)
  destinationInfo.routesText = lines.length ? `${new Set(lines.map(String)).size} 条线路经过` : ''

  const origin = selectedJourneyStations.start || {}
  const originLat = Number(origin.latitude ?? origin.lat)
  const originLng = Number(origin.longitude ?? origin.lng)
  const destLat = Number(selected.latitude ?? selected.lat)
  const destLng = Number(selected.longitude ?? selected.lng)
  if ([originLat, originLng, destLat, destLng].every(Number.isFinite)) {
    const meters = distanceMetersBetween(
      { latitude: originLat, longitude: originLng },
      { latitude: destLat, longitude: destLng }
    )
    destinationInfo.distanceText = meters >= 1000
      ? `距起点 ${(meters / 1000).toFixed(1)} km`
      : `距起点 ${Math.round(meters)} m`
  } else {
    destinationInfo.distanceText = ''
  }

  notice.value = `已把 ${selected.station_name} 设为目的，可直接点击检索`
}

const selectRoad = (route) => {
  invalidateHeatmap()
  selectedRecommendedRoute.value = null
  // 只记录当前关注的地图线路；站点页签继续显示站点自己的名称与数据。
  clearStationEtaRefreshTimer()
  focusedLineId.value = Number(route.line_id || route.id) || null
}

const openLineDetail = async (route) => {
  const lineId = Number(route?.line_id ?? route?.id)
  if (!Number.isInteger(lineId) || lineId <= 0) return
  const sequence = ++selectedLineRequestSequence
  drawerVisible.value = true
  drawerTab.value = 'line'
  focusedLineId.value = lineId
  selectedLineDetail.value = { ...route, line_id: lineId }
  isSelectedLineLoading.value = true
  selectedLineLoadError.value = ''
  try {
    const response = await getLineDetail(lineId)
    if (sequence !== selectedLineRequestSequence) return
    selectedLineDetail.value = { ...selectedLineDetail.value, ...unwrapData(response, {}) }
  } catch (error) {
    if (sequence !== selectedLineRequestSequence) return
    selectedLineLoadError.value = getApiErrorMessage(error, '线路详情暂时无法读取')
  } finally {
    if (sequence === selectedLineRequestSequence) isSelectedLineLoading.value = false
  }
}

const selectMapRoute = (route) => {
  selectRoad(route)
  openLineDetail(route)
  const lineId = Number(route?.line_id ?? route?.id)
  if (Number.isInteger(lineId) && lineId > 0) {
    busMapRef.value?.ensureLineGeometry?.([lineId])
      .then(() => {
        if (focusedLineId.value !== lineId) return
        busMapRef.value?.focusRouteById?.(lineId)
        if (layers.heatmap) loadHeatmapForSelection()
      })
      .catch(() => {})
  }
}

const handleShowRoutes = async () => {
  if (!selectedInfo.id) return
  await loadSelectedStationRoutes()
  busMapRef.value?.showStationRoutes({ stop_id: selectedInfo.id, stop_name: selectedInfo.name })
}

const handleCloseRoutes = () => {
  isRoutesExpanded.value = false
  busMapRef.value?.hideRoutes()
  busMapRef.value?.setJourneyMarkers?.({ origin: null, destination: null })
  layers.routes = false
}

const handleShowEta = () => {
  notice.value = '正在获取实时到站信息...'
  if (stationEtaRefreshStop) loadStationRealtime(stationEtaRefreshStop)
}

const closeSelectedLineDetail = () => {
  selectedLineRequestSequence += 1
  selectedLineDetail.value = null
  selectedLineLoads.value = []
  busMapRef.value?.hideTrafficHeatmap()
  selectedLineLoadError.value = ''
  isSelectedLineLoading.value = false
}

const loadLineFromSelectedStation = async (route, stationId, stationName) => {
  const lineId = Number(route?.line_id ?? route?.id)
  if (!Number.isInteger(lineId) || lineId <= 0 || !stationId) return

  const sequence = ++selectedLineRequestSequence
  selectedLineDetail.value = { ...route, line_id: lineId }
  selectedLineStation.id = stationId
  selectedLineStation.name = stationName
  selectedLineLoads.value = []
  selectedLineLoadError.value = ''
  isSelectedLineLoading.value = true

  const [lineOutcome, vehiclesOutcome] = await Promise.allSettled([
    getLineDetail(lineId),
    getRealtimeVehicles({ line_id: lineId })
  ])
  if (sequence !== selectedLineRequestSequence) return

  if (lineOutcome.status === 'fulfilled') {
    selectedLineDetail.value = {
      ...route,
      ...unwrapData(lineOutcome.value, {}),
      line_id: lineId
    }
  } else {
    notice.value = getApiErrorMessage(lineOutcome.reason, '\u7ebf\u8def\u57fa\u7840\u4fe1\u606f\u6682\u65f6\u65e0\u6cd5\u8bfb\u53d6')
  }

  if (vehiclesOutcome.status !== 'fulfilled') {
    selectedLineLoadError.value = getApiErrorMessage(vehiclesOutcome.reason, '\u5f53\u524d\u7ebf\u8def\u8f66\u8f86\u6682\u65f6\u65e0\u6cd5\u8bfb\u53d6')
    isSelectedLineLoading.value = false
    return
  }

  const vehicles = unwrapList(vehiclesOutcome.value, 'vehicles').filter((vehicle) => vehicle.status !== 'offline')
  if (!vehicles.length) {
    isSelectedLineLoading.value = false
    return
  }

  const loadOutcomes = await Promise.allSettled(vehicles.map((vehicle) => getRealtimePassengerLoad({
    line_id: lineId,
    station_id: Number(stationId),
    vehicle_id: Number(vehicle.vehicle_id),
    current_onboard_count: Number(vehicle.onboard_count) || 0,
    capacity: Number(vehicle.capacity) || 60
  })))
  if (sequence !== selectedLineRequestSequence) return

  selectedLineLoads.value = loadOutcomes.flatMap((outcome, index) => {
    if (outcome.status !== 'fulfilled') return []
    const load = unwrapData(outcome.value, {})
    const vehicle = vehicles[index]
    return [{
      ...load,
      vehicle_id: load.vehicle_id || vehicle.vehicle_id,
      vehicle_code: vehicle.vehicle_code || '',
      current_station_name: vehicle.current_station_name || '',
      vehicle_status: vehicle.status || ''
    }]
  })
  if (!selectedLineLoads.value.length) {
    selectedLineLoadError.value = '\u5ba2\u8f7d\u63a5\u53e3\u6682\u65f6\u6ca1\u6709\u8fd4\u56de\u53ef\u7528\u6570\u636e'
  }
  isSelectedLineLoading.value = false
}

const handleSelectRoute = (route) => {
  const stationId = Number(selectedInfo.id)
  const stationName = selectedInfo.name
  if (!Number.isInteger(stationId) || stationId <= 0) return
  invalidateHeatmap()
  selectedRecommendedRoute.value = null
  focusedLineId.value = Number(route.line_id || route.id) || null

  clearStationEtaRefreshTimer()
  isRoutesExpanded.value = false
  panelMode.value = 'search'
  isInfoPanelOpen.value = true
  isAiChatOpen.value = false
  drawerVisible.value = true
  drawerTab.value = 'line'
  loadLineFromSelectedStation(route, stationId, stationName)
  notice.value = `\u6b63\u5728\u8bfb\u53d6 ${route.line_name || route.title || '\u5f53\u524d\u7ebf\u8def'} \u8be6\u60c5`
  const lineId = route.line_id || route.id
  const mapApi = busMapRef.value
  if (mapApi?.ensureLineGeometry) {
    mapApi.ensureLineGeometry([lineId])
      .then(() => {
        if (focusedLineId.value !== Number(lineId)) return
        busMapRef.value?.focusRouteById(lineId, { preserveStopId: stationId })
        if (layers.heatmap) loadHeatmapForSelection()
      })
      .catch(() => {})
  } else {
    mapApi?.focusRouteById?.(lineId, { preserveStopId: stationId })
  }
}

const walkEstimateKeys = new Set()

const requestWalkingEstimate = (route) => {
  const rawWalkMinutes = route?.walk_time_minutes
  if (
    rawWalkMinutes !== null && rawWalkMinutes !== undefined && rawWalkMinutes !== ''
    && Number.isFinite(Number(rawWalkMinutes))
  ) {
    return
  }
  const routeKey = String(route?.routeId || route?.route_id || route?.id || '')
  const targetStationId = Number(
    route?.boarding_station?.station_id
    ?? route?.segments?.[0]?.boarding_station_id
    ?? resolvedJourney.startStationId
  )
  if (!routeKey || !Number.isInteger(targetStationId) || targetStationId <= 0) return
  if (walkEstimateKeys.has(routeKey)) return
  walkEstimateKeys.add(routeKey)

  const origin = stationCoordinateOf(lastKnownOrigin)
    || stationCoordinateOf(selectedJourneyStations.start)
    || DEFAULT_NEARBY_LOCATION
  estimateWalkingTime({
    origin_longitude: origin.longitude,
    origin_latitude: origin.latitude,
    target_station_id: targetStationId,
    walking_speed_mps: 1.2,
    route_mode: 'straight_line'
  }).then((response) => {
    const data = unwrapData(response, {})
    const minutes = Number(data.walk_time_minutes)
    if (!Number.isFinite(minutes) || minutes < 0) return
    const applyWalkEstimate = (target) => {
      if (!target) return
      target.walk_time_minutes = minutes
      if (Number.isFinite(Number(data.walk_distance_meters))) {
        target.walking_distance_m = Number(data.walk_distance_meters)
      }
    }
    routeOptions.value.forEach((item) => {
      if (String(item.routeId || item.route_id || item.id) === routeKey) applyWalkEstimate(item)
    })
    drawerVisible.value = true
  drawerTab.value = 'route'
  const selected = selectedRecommendedRoute.value
    if (String(selected?.routeId || selected?.route_id || selected?.id) === routeKey) {
      applyWalkEstimate(selected)
    }
    notice.value = `已补充步行约 ${Math.max(1, Math.round(minutes))} 分钟`
  }).catch(() => {
    // 步行估算失败时保留路线卡现有的「步行 380 m」文案。
    walkEstimateKeys.delete(routeKey)
  })
}

const applyRecommendedRoute = (route) => {
  invalidateHeatmap()
  requestWalkingEstimate(route)
  isAiChatOpen.value = false
  clearStationEtaRefreshTimer()
  selectedRecommendedRoute.value = {
    ...route,
    id: route.id || route.line_id,
    title: route.title || '推荐路线',
    journeyTitle: `${route.boarding_station?.station_name || query.start} → ${route.alighting_station?.station_name || query.end}`,
    historySaveMessage: ''
  }
  drawerVisible.value = true
  drawerTab.value = 'route'
  layers.routes = true
  notice.value = '正在加载线路数据…'

  const lineIds = Array.isArray(route.line_ids) && route.line_ids.length
    ? route.line_ids
    : [route.id || route.line_id].filter(Boolean)
  focusedLineId.value = Number(lineIds[0]) || focusedLineId.value
  const routeKey = route.routeId || route.id || route.line_id
  const mapApi = busMapRef.value
  if (!mapApi?.ensureLineGeometry || !lineIds.length) {
    notice.value = `已选择路线：${selectedRecommendedRoute.value.title}`
    return
  }

  mapApi.ensureLineGeometry(lineIds)
    .then(() => {
      const current = selectedRecommendedRoute.value
      if (!current || (current.routeId || current.id) !== routeKey) return
      const focusedRoute = busMapRef.value?.focusRoutesByIds?.(lineIds)
        || busMapRef.value?.focusRouteById(route.id || route.line_id)
      if (focusedRoute) current.coordinates = focusedRoute.coordinates
      if (layers.heatmap) loadHeatmapForSelection()
    })
    .catch(() => {
      notice.value = '路线已选中，地图线路几何加载失败'
    })
}

const confirmRecommendedRoute = async () => {
  const route = selectedRecommendedRoute.value
  if (!route || route.historySaving || route.historySaved) return
  if (!route.selection_token) {
    route.historySaveMessage = '请先登录并重新查询路线，再确认选择以保存个人历史'
    return
  }
  route.historySaving = true
  try {
    await recordRouteSelection(route.selection_token)
    route.historySaved = true
    route.historySaveMessage = '已确认路线，已保存到个人中心的选择历史'
  } catch (error) {
    route.historySaveMessage = getApiErrorMessage(error, '选择历史保存失败，请重试')
  } finally {
    route.historySaving = false
  }
}

const startFloatDrag = (event) => {
  dragState.dragging = true
  dragState.moved = false
  dragState.startX = event.clientX
  dragState.startY = event.clientY
  dragState.offsetX = event.clientX - floatPosition.x
  dragState.offsetY = event.clientY - floatPosition.y
  window.addEventListener('mousemove', onFloatDrag)
  window.addEventListener('mouseup', stopFloatDrag)
}

const onFloatDrag = (event) => {
  if (!dragState.dragging) return
  const moveDistance = Math.hypot(event.clientX - dragState.startX, event.clientY - dragState.startY)
  if (moveDistance < 6) return
  dragState.moved = true
  floatPosition.x = Math.min(Math.max(16, event.clientX - dragState.offsetX), window.innerWidth - 88)
  floatPosition.y = Math.min(Math.max(76, event.clientY - dragState.offsetY), window.innerHeight - 88)
}

const stopFloatDrag = () => {
  dragState.dragging = false
  window.removeEventListener('mousemove', onFloatDrag)
  window.removeEventListener('mouseup', stopFloatDrag)
}

const toggleAiChat = () => {
  if (dragState.moved) return
  isAiChatOpen.value = !isAiChatOpen.value
}

const closeStationDetail = () => {
  isStationDetailOpen.value = false
  isRoutesExpanded.value = false
  clearStationEtaRefreshTimer()
}

onMounted(() => {
  checkBackendHealth()
  heatmapRefreshTimer = window.setInterval(() => {
    if (layers.heatmap && !heatmapLoading.value && document.visibilityState === 'visible') {
      loadHeatmapForSelection({ fit: false })
    }
  }, 5 * 60 * 1000)
  backendHealthTimer = window.setInterval(checkBackendHealth, backendHealthIntervalMs)
  loadWeather()
  weatherRefreshTimer = window.setInterval(() => {
    if (document.visibilityState === 'visible') loadWeather()
  }, 10 * 60 * 1000)
  clockTimer = window.setInterval(() => {
    updatedClock.value = formatSgtClock()
  }, 30 * 1000)
  loadDefaultFlow()
})

onBeforeUnmount(() => {
  clearStationEtaRefreshTimer()
  invalidateHeatmap()
  if (heatmapRefreshTimer) window.clearInterval(heatmapRefreshTimer)
  Object.values(stationSuggestionTimers).forEach((timer) => {
    if (timer) window.clearTimeout(timer)
  })
  if (backendHealthTimer) window.clearInterval(backendHealthTimer)
  if (weatherRefreshTimer) window.clearInterval(weatherRefreshTimer)
  if (clockTimer) window.clearInterval(clockTimer)
})
</script>

<style scoped>
.traffic-source {
  flex-basis: 100%;
  font-size: 11px;
  line-height: 1.5;
  color: var(--muted);
}

/* ------------------------------------------------------------------ */
/* 首页地图工作台：地图铺满主区域，其余全部为无圆角、无阴影的纸面浮层。 */
/* ------------------------------------------------------------------ */

.home-workspace {
  position: absolute;
  inset: 0;
  overflow: hidden;
  background: var(--paper);
}

.home-map-stage {
  position: absolute;
  inset: 0;
  overflow: hidden;
}

.home-map {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.home-map-stage :deep(.bus-map-wrapper) {
  min-height: 0;
}

/* 设计稿不出现 MapLibre 默认控件；地图版权由页脚统一呈现。 */
.home-map-stage :deep(.maplibregl-ctrl-top-right),
.home-map-stage :deep(.maplibregl-ctrl-bottom-right) {
  display: none;
}

/* ---------------------------- 左侧面板 ---------------------------- */

.home-left-panel {
  left: 32px;
  top: 24px;
  bottom: 24px;
  width: 352px;
  z-index: 24;
  border-left: 4px solid var(--ink);
}

.home-dock-scroll {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 30px 20px 20px;
  display: flex;
  flex-direction: column;
  gap: 22px;
  scrollbar-width: thin;
}

.home-dock-head {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.home-dock-title {
  font-size: 31px;
  font-weight: 700;
  letter-spacing: -0.8px;
  line-height: 1.02;
  color: var(--ink);
}

/* ---------------------------- 搜索表单 ---------------------------- */

.home-search-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.home-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.home-field-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  font-size: 9px;
  letter-spacing: 1.6px;
  text-transform: uppercase;
  color: var(--muted);
}

.home-field-head label {
  font-size: 9px;
  letter-spacing: 1.8px;
}

.home-field-note {
  font-size: 8.5px;
  letter-spacing: 0.8px;
  color: var(--muted-2);
  white-space: nowrap;
}

.station-autocomplete {
  position: relative;
  width: 100%;
}

.home-field input {
  width: 100%;
  border: 0;
  border-bottom: 1px solid var(--line-strong);
  border-radius: 0;
  background: transparent;
  padding: 2px 0 9px;
  font-size: 15px;
  line-height: 1.4;
  color: var(--ink);
  outline: none;
}

.home-field input::placeholder {
  color: var(--muted-2);
}

.home-field input:focus {
  border-bottom-color: var(--ink);
}

.home-search-actions {
  display: flex;
  align-items: stretch;
  gap: 8px;
}

.home-search-actions .home-locate-button {
  width: 88px;
}

.home-search-actions .home-primary-button {
  flex: 1 1 auto;
  min-width: 0;
}

.station-suggestion-list {
  position: absolute;
  z-index: 40;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  max-height: 220px;
  overflow-y: auto;
  background: var(--card-plain);
  border: 1px solid var(--line-strong);
}

.station-suggestion-list button {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  border-bottom: 1px solid var(--line-soft);
  text-align: left;
}

.station-suggestion-list button:hover {
  background: rgba(13, 13, 14, 0.04);
}

.station-suggestion-list strong {
  font-size: 11.5px;
  font-weight: 700;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.station-suggestion-list small {
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--muted);
  white-space: nowrap;
}

.station-suggestion-list p {
  padding: 8px 10px;
  font-size: 10px;
  color: var(--muted);
}

.home-outline-button {
  flex: 0 0 auto;
  height: 34px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: 0;
  background: transparent;
  color: var(--ink);
  font-size: 11.5px;
  white-space: nowrap;
}

.home-outline-button:hover:not(:disabled) {
  background: rgba(13, 13, 14, 0.05);
}

.home-outline-button:disabled {
  opacity: 0.5;
  cursor: wait;
}

.home-primary-button {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-width: 116px;
  height: 38px;
  padding: 0 12px;
  border: 1px solid var(--ink);
  border-radius: 0;
  background: var(--ink);
  color: #f7f5ef;
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}

.home-primary-button:hover:not(:disabled) {
  background: #242428;
}

.home-primary-button:disabled {
  opacity: 0.55;
  cursor: wait;
}

.home-nearby-note {
  margin-top: -8px;
  font-size: 9.5px;
  line-height: 1.5;
  letter-spacing: 0.2px;
  color: var(--muted);
  overflow-wrap: anywhere;
}

.home-search-notice {
  min-height: 17px;
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--muted);
  overflow-wrap: anywhere;
}

/* ---------------------------- 区块 ---------------------------- */

.home-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.home-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.home-text-button {
  font-size: 9.5px;
  letter-spacing: 0.6px;
  color: var(--ink);
  border-bottom: 1px solid transparent;
  padding-bottom: 1px;
}

.home-text-button:hover:not(:disabled) {
  border-bottom-color: var(--ink);
}

.home-text-button:disabled {
  opacity: 0.45;
  cursor: wait;
}

.home-weather {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: baseline;
  gap: 14px;
  width: 100%;
  padding: 0;
  text-align: left;
}

.home-weather-temp {
  font-size: 36px;
  font-weight: 700;
  letter-spacing: -1.6px;
  line-height: 1;
  white-space: nowrap;
}

.home-weather-copy {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.home-weather-copy strong {
  font-size: 12px;
  font-weight: 400;
  color: var(--ink);
}

.home-weather-copy small {
  font-size: 10px;
  line-height: 1.45;
  color: var(--muted);
}

.home-weather:hover .home-weather-temp,
.home-weather:focus-visible .home-weather-temp {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.home-life {
  display: flex;
  flex-direction: column;
}

.home-life p {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 14px;
  padding: 7px 0;
  font-size: 11.5px;
  line-height: 1.4;
}

.home-life span {
  flex: 0 0 auto;
  color: var(--muted);
}

.home-life strong {
  font-weight: 400;
  text-align: right;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.home-status {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: auto;
  padding-bottom: 68px;
}

.home-status-line {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 9.5px;
  letter-spacing: 1.4px;
  color: #3a3a3d;
}

.home-status-dot {
  flex: 0 0 auto;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ink);
}

.home-status-line.is-offline {
  color: var(--error);
}

.home-status-line.is-offline .home-status-dot {
  background: var(--error);
}

.home-status-line.is-checking .home-status-dot {
  background: var(--muted-2);
}

.home-status-meta {
  font-size: 9px;
  letter-spacing: 0.8px;
  color: var(--muted);
}

/* ---------------------------- 站点模式 ---------------------------- */

.home-station-head {
  flex-direction: row;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.home-station-title {
  font-size: 30px;
  overflow-wrap: anywhere;
}

.home-station-sub {
  margin-top: 4px;
  font-size: 10.5px;
  color: var(--muted);
}

.home-station-metrics {
  gap: 10px;
}

.home-station-metrics .metric__value {
  font-size: 20px;
}

.home-station-routes {
  display: flex;
  flex-direction: column;
}

.home-station-routes li {
  border-bottom: 1px solid var(--line-soft);
}

.home-station-routes li:last-child {
  border-bottom: 0;
}

.home-station-routes button {
  display: grid;
  grid-template-columns: 54px minmax(0, 1fr);
  align-items: baseline;
  gap: 10px;
  width: 100%;
  padding: 9px 0;
  text-align: left;
}

.home-station-routes button:hover strong {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.home-station-routes strong {
  font-size: 12px;
  font-weight: 700;
}

.home-station-routes span {
  overflow: hidden;
  font-size: 10px;
  color: var(--muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.home-arrivals {
  display: flex;
  flex-direction: column;
}

.home-arrival {
  display: flex;
  align-items: baseline;
  gap: 14px;
  padding: 7px 0;
  border-bottom: 1px solid var(--line-soft);
  font-size: 11.5px;
}

.home-arrival:last-child {
  border-bottom: 0;
}

.home-arrival strong {
  flex: 0 0 44px;
  font-weight: 700;
}

.home-arrival span {
  color: var(--muted);
}

.home-station-refresh {
  align-self: flex-start;
  padding: 0 14px;
  font-size: 11px;
}

.home-station-footer {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.home-empty-note {
  font-size: 10.5px;
  color: var(--muted);
}

.home-kv {
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 11.5px;
}

.home-kv p {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.home-kv span {
  flex: 0 0 auto;
  color: var(--muted);
}

.home-kv strong {
  font-weight: 400;
  text-align: right;
  overflow-wrap: anywhere;
}

.home-kv + .home-outline-button {
  align-self: flex-start;
}

/* ---------------------------- 客流趋势卡 ---------------------------- */

.home-flow-card {
  position: absolute;
  top: 24px;
  right: 32px;
  z-index: 18;
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: 320px;
  padding: 16px 20px 14px;
  background: var(--card);
  border: 1px solid var(--line);
}

.home-flow-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.home-flow-station {
  overflow: hidden;
  font-size: 8.5px;
  letter-spacing: 0.8px;
  color: var(--muted);
  text-align: right;
  text-overflow: ellipsis;
  text-transform: uppercase;
  white-space: nowrap;
}

.home-flow-bars {
  display: flex;
  align-items: flex-end;
  gap: 4px;
  height: 88px;
  padding-top: 8px;
}

.home-flow-bar {
  flex: 1 1 0;
  min-width: 0;
  background: var(--ink);
}

.home-flow-axis {
  display: flex;
  justify-content: space-between;
  padding-top: 5px;
  border-top: 1px solid var(--line);
  font-size: 8px;
  color: var(--muted-2);
}

.home-flow-total {
  display: flex;
  align-items: baseline;
  align-self: flex-end;
  gap: 8px;
}

.home-flow-total strong {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.6px;
  line-height: 1;
}

.home-flow-total span {
  font-size: 8.5px;
  color: var(--muted);
}

/* ---------------------------- 图层栏 ---------------------------- */

.home-layer-bar {
  bottom: 72px;
  z-index: 26;
  gap: 6px;
}

.home-status-tools {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;
  font-family: var(--font-mono);
  font-size: 8px;
  letter-spacing: 0.6px;
  color: var(--muted-2);
}

.home-status-tools button {
  font: inherit;
  letter-spacing: inherit;
  color: inherit;
}

.home-status-tools button:hover {
  color: var(--ink);
}

.home-layer-bar .layer-bar__group {
  gap: 4px;
  padding: 0;
  background: transparent;
  border: 0;
}

.home-layer-bar .layer-chip {
  min-width: 64px;
  height: 28px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  background: var(--card-plain);
  font-size: 10px;
}

.home-layer-bar .layer-chip.is-active {
  border-color: var(--ink);
  background: var(--ink);
  color: #f7f5ef;
}

/* ---------------------------- 页脚与 AI ---------------------------- */

.home-map-footer {
  right: 32px;
  bottom: 10px;
  z-index: 17;
  font-size: 8px;
  letter-spacing: 0.6px;
  color: var(--muted-2);
}

.home-ai-trigger {
  position: fixed;
  z-index: 32;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  width: 56px;
  height: 56px;
  border: 0;
  border-radius: 0;
  background: var(--ink);
  color: #f7f5ef;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 1px;
}

.home-ai-trigger::after {
  content: "ASK";
  font-family: var(--font-mono);
  font-size: 7px;
  font-weight: 400;
  letter-spacing: 1.6px;
  opacity: 0.7;
}

/* ---------------------------- 右侧面板容器 ---------------------------- */

.home-right-dock {
  position: absolute;
  top: 24px;
  right: 32px;
  bottom: 24px;
  z-index: 25;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  width: 392px;
  pointer-events: none;
}

.home-right-dock > * {
  width: 100%;
  min-height: 0;
  pointer-events: auto;
}

.home-right-dock.is-fill > * {
  flex: 1 1 auto;
  height: 100%;
}

.home-right-dock :deep(.map-ai-card) {
  height: 100%;
}

/* ---------------------------- 过渡 ---------------------------- */

.card-pop-enter-active,
.card-pop-leave-active,
.side-card-enter-active,
.side-card-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.card-pop-enter-from,
.card-pop-leave-to,
.side-card-enter-from,
.side-card-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

/* ---------------------------- 响应式 ---------------------------- */

@media (max-width: 1180px) {
  .home-flow-card {
    display: none;
  }

  .home-right-dock {
    width: 360px;
  }
}

/* ---------------------------- 天气详情（内联展开） ---------------------------- */

.home-weather-actions {
  display: inline-flex;
  align-items: center;
  gap: 12px;
}

.home-weather-detail {
  display: grid;
  gap: 10px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.home-weather-detail .home-kv {
  gap: 6px;
  font-size: 11px;
}

/* ---------------------------- 右侧上下文抽屉 ---------------------------- */

.context-drawer {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--card);
  border: 1px solid var(--line);
}

.context-drawer__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px 0 16px;
  border-bottom: 1px solid var(--line);
}

.context-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
}

.context-tab {
  padding: 8px 10px 9px;
  font-size: 12px;
  color: var(--muted);
  border-bottom: 2px solid transparent;
  white-space: nowrap;
}

.context-tab:hover {
  color: var(--ink);
}

.context-tab.is-active {
  color: var(--ink);
  font-weight: 700;
  border-bottom-color: var(--ink);
}

.context-close {
  flex: 0 0 auto;
  padding: 6px 2px 6px 8px;
  font-size: 11px;
  color: var(--muted-2);
  white-space: nowrap;
}

.context-close:hover {
  color: var(--ink);
}

.context-drawer__body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: thin;
}

.context-drawer__body > :deep(*),
.context-drawer__body > * {
  border: 0;
}

.context-empty {
  display: grid;
  gap: 12px;
  padding: 28px 20px;
  align-content: start;
}

.context-empty__title {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.3px;
}

.context-empty__text {
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--muted);
}

.context-empty .home-outline-button {
  justify-self: start;
  min-width: 132px;
}

/* 客流页签 */
.flow-panel {
  display: grid;
  gap: 12px;
  padding: 20px;
}

.flow-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.flow-panel__hint {
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
  border-top: 1px solid var(--line);
  padding-top: 10px;
}

.flow-panel .home-flow-bars {
  height: 120px;
}

/* ---------------------------- 图层栏 + 图例 ---------------------------- */

.layer-bar__main {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px;
  background: rgba(251, 250, 247, 0.92);
  border: 1px solid var(--line);
}

.home-layer-bar .layer-bar__group {
  border: 0;
  padding: 0;
  background: transparent;
}

.layer-legend {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 8px 0 4px;
  border-left: 1px solid var(--line);
  font-size: 9px;
  color: var(--muted);
  white-space: nowrap;
}

.layer-legend span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.layer-legend i {
  width: 12px;
  height: 3px;
}

.layer-legend .is-free { background: #22C55E; }
.layer-legend .is-slow { background: #EAB308; }
.layer-legend .is-congested { background: #F97316; }
.layer-legend .is-severe { background: #EF4444; }
.layer-legend .is-no-data { background: #9CA3AF; }

@media (max-width: 1180px) {
  .layer-legend {
    display: none;
  }
}


/* ---------------------------- 面板自适应 ---------------------------- */

/* 左面板与右侧抽屉按视口收缩，任何窗口宽度下都不会互相覆盖 */
.home-left-panel {
  width: clamp(300px, 23vw, 352px);
}

.home-right-dock {
  width: clamp(300px, 26vw, 392px);
  max-width: calc(100vw - 420px);
}

@media (max-width: 1200px) {
  .home-left-panel {
    width: clamp(280px, 26vw, 320px);
  }

  .home-right-dock {
    width: clamp(280px, 28vw, 340px);
    max-width: calc(100vw - 380px);
    right: 16px;
  }
}

@media (max-width: 980px) {
  .home-left-panel {
    left: 12px;
    top: 12px;
    bottom: 12px;
    width: 300px;
  }

  .home-right-dock {
    right: 12px;
    top: 12px;
    bottom: 12px;
    width: min(320px, calc(100vw - 340px));
    max-width: none;
  }
}

@media (max-width: 760px) {
  .home-left-panel {
    display: none;
  }

  .home-right-dock {
    left: 12px;
    width: auto;
    max-width: none;
  }
}


/* ---------------------------- 模块标题与抽屉统一 ---------------------------- */

.home-left-panel .home-dock-head {
  padding-bottom: 14px;
  border-bottom: 2px solid var(--ink);
}

.home-left-panel .home-dock-title {
  font-size: 34px;
}

.home-section-head .label,
.home-left-panel .home-section > .label {
  color: var(--ink);
  font-weight: 700;
  letter-spacing: 1.6px;
}

.context-drawer {
  border: 1px solid var(--line);
  background: var(--card);
}

.context-drawer__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 16px 12px;
  border-bottom: 2px solid var(--ink);
}

.context-drawer__title {
  margin-top: 6px;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.5px;
  line-height: 1.1;
}

.context-close {
  padding: 4px 0;
  font-size: 11px;
  color: var(--muted);
}

.context-tabs {
  display: flex;
  gap: 2px;
  padding: 0 12px;
  border-bottom: 1px solid var(--line);
  overflow-x: auto;
  scrollbar-width: none;
}

.context-tab {
  padding: 11px 10px 10px;
  font-size: 13px;
  color: var(--muted);
  border-bottom: 2px solid transparent;
  white-space: nowrap;
}

.context-tab.is-active {
  color: var(--ink);
  font-weight: 700;
  border-bottom-color: var(--ink);
}

.context-drawer__body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: thin;
}

.context-flow {
  flex: 0 0 auto;
  padding: 14px 16px 16px;
  border-top: 1px solid var(--line);
  background: var(--card);
}

.context-flow__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.context-flow__station {
  font-family: var(--font-mono);
  font-size: 8px;
  letter-spacing: 0.8px;
  color: var(--muted-2);
  text-transform: uppercase;
}

.context-flow .home-flow-bars {
  height: 64px;
  margin-top: 10px;
}

.context-flow .home-flow-total strong {
  font-size: 18px;
}

/* 抽屉宽度与左面板保持一致 */
.home-right-dock {
  width: clamp(300px, 23vw, 352px);
  max-width: calc(100vw - 420px);
}

.context-drawer .context-drawer__body > * {
  border: 0;
}


/* ---------------------------- 站点页签上下两段 ---------------------------- */

.station-pair {
  display: grid;
  gap: 0;
}

.station-slot {
  padding: 14px 16px 16px;
}

.station-slot--destination {
  border-top: 1px solid var(--line);
}

.station-slot__label {
  margin-bottom: 10px;
  color: var(--ink);
  font-weight: 700;
}

.station-slot__hint {
  font-size: 11.5px;
  color: var(--muted);
  padding: 12px 0 4px;
}

.destination-card {
  display: grid;
  gap: 6px;
  padding: 14px;
  border: 1px solid var(--line);
  background: var(--card);
}

.destination-card__name {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.5px;
  line-height: 1.15;
}

.destination-card__meta {
  font-size: 11px;
  color: var(--muted);
}

.destination-card__address {
  font-size: 11.5px;
  color: var(--ink);
}

.destination-card__routes {
  font-size: 11px;
  color: var(--muted);
}

/* 同一行内的按钮统一高度，避免高矮不齐 */
.home-search-actions > button,
.context-drawer .btn,
.context-empty .home-outline-button {
  height: 44px;
  min-height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.home-text-button {
  min-height: 18px;
  line-height: 1.4;
}

.context-tabs .context-tab {
  height: 40px;
}


/* 未选中线路时热力图不可用 */
.layer-chip:disabled {
  opacity: 0.38;
  cursor: not-allowed;
}

.layer-chip:disabled:hover {
  background: transparent;
}

.layer-chip.is-active:disabled {
  opacity: 0.38;
}


/* 图例固定在芯片下方，出现/消失不影响三个芯片的位置 */
.home-layer-bar {
  position: absolute;
}

.layer-legend--below {
  position: absolute;
  top: calc(100% + 8px);
  left: 50%;
  transform: translateX(-50%);
  padding: 6px 12px;
  border: 1px solid var(--line);
  background: rgba(251, 250, 247, 0.95);
  z-index: 2;
}

.home-layer-bar .layer-bar__main {
  min-width: 0;
}


/* 起终点输入右侧的定位按钮 */
.home-field-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
}

.home-field-row .station-autocomplete {
  flex: 1 1 auto;
  min-width: 0;
}

.home-locate-inline {
  flex: 0 0 auto;
  height: 34px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  background: transparent;
  color: var(--ink);
  font-size: 11px;
  letter-spacing: 0.3px;
  white-space: nowrap;
}

.home-locate-inline:hover:not(:disabled) {
  background: rgba(13, 13, 14, 0.05);
}

.home-locate-inline:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

</style>
