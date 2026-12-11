<!--
  文件：src/modules/admin/components/VehicleRouteStrip.vue
  用途：管理端「车辆状态」页内的线路到站条。
  存放内容：横向站点轨道、经过/当前/未到三态标记、当前站 BUS 标与进度页脚。
  实现功能：按设计稿 20-admin-vehicles-arrival-board 重建纸面到站表，支持横向拖动与当前站自动居中。
-->
<template>
  <section class="arrival-board">
    <header class="arrival-board__head">
      <div>
        <p class="label">线路到站 / ROUTE ARRIVALS</p>
        <h3 class="arrival-board__title">{{ title }}</h3>
      </div>
      <span class="arrival-board__hint">水平拖动查看其他站点</span>
    </header>

    <div
      ref="viewportRef"
      class="arrival-board__viewport"
      @pointerdown="startDrag"
      @pointermove="dragRoute"
      @pointerup="stopDrag"
      @pointercancel="stopDrag"
      @pointerleave="stopDrag"
    >
      <div
        v-if="stations.length"
        class="arrival-track"
        :style="{
          '--station-count': stations.length,
          '--current-index': Math.max(0, currentIndex),
          '--item-width': '150px'
        }"
      >
        <span class="arrival-rail"></span>
        <span v-if="currentIndex > 0" class="arrival-rail arrival-rail--passed"></span>

        <article
          v-for="(station, index) in stations"
          :key="station.line_station_id || station.id || station.station_id || index"
          :class="[
            'arrival-station',
            {
              'is-current': index === currentIndex,
              'is-passed': currentIndex >= 0 && index < currentIndex
            }
          ]"
        >
          <span class="arrival-station__marker-wrap">
            <span v-if="index === currentIndex" class="arrival-station__bus">BUS</span>
            <i class="arrival-station__marker"></i>
          </span>
          <strong class="arrival-station__name">{{ stationName(station, index) }}</strong>
          <small class="arrival-station__code">{{ stationCode(station, index) }}</small>
        </article>
      </div>
      <p v-else class="arrival-board__empty">该线路暂无站序数据</p>
    </div>

    <footer class="arrival-board__foot">
      <span>{{ progressLabel }}</span>
      <span class="mono">{{ updatedLabel }}</span>
    </footer>
  </section>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'

const props = defineProps({
  vehicle: { type: Object, default: null },
  stations: { type: Array, default: () => [] }
})

const viewportRef = ref(null)
const dragState = { active: false, startX: 0, scrollLeft: 0 }

const currentIndex = computed(() => {
  const currentId = props.vehicle?.current_station_id
  if (currentId !== null && currentId !== undefined) {
    const index = props.stations.findIndex(
      (station) => String(station.station_id) === String(currentId)
    )
    if (index >= 0) return index
  }
  const currentName = String(props.vehicle?.current_station_name || '').trim().toLowerCase()
  return currentName
    ? props.stations.findIndex(
      (station) => String(station.station_name || '').trim().toLowerCase() === currentName
    )
    : -1
})

const title = computed(() => {
  const line = props.vehicle?.line_name || props.vehicle?.service_no
  const lineLabel = line ? String(line) : `Line ${props.vehicle?.line_id ?? '--'}`
  const current = props.stations[currentIndex.value]?.station_name
  return current ? `${lineLabel} · 至 ${current}` : lineLabel
})

const progressLabel = computed(() => {
  if (!props.stations.length) return '暂无站序'
  if (currentIndex.value < 0) return `共 ${props.stations.length} 站`
  const passed = currentIndex.value
  const rest = props.stations.length - currentIndex.value - 1
  const current = stationName(props.stations[currentIndex.value], currentIndex.value)
  return `已过 ${passed} 站 · 剩余 ${rest} 站 · 当前站 ${current}`
})

const updatedLabel = computed(() => {
  const stamp = props.vehicle?.last_reported_at || props.vehicle?.updated_at
  if (!stamp) return 'UPDATED —'
  const time = new Date(stamp)
  if (Number.isNaN(time.getTime())) return 'UPDATED —'
  return `UPDATED ${new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  }).format(time)} SGT`
})

const stationName = (station, index) =>
  station?.station_name || station?.station_code || `Stop ${index + 1}`

const stationCode = (station, index) =>
  station?.station_code || station?.bus_stop_code || `#${index + 1}`

function centerCurrentStation() {
  nextTick(() => {
    const viewport = viewportRef.value
    if (!viewport || currentIndex.value < 0) return
    const current = viewport.querySelector('.arrival-station.is-current')
    if (!current) return
    viewport.scrollTo({
      left: current.offsetLeft - viewport.clientWidth / 2 + current.clientWidth / 2,
      behavior: 'smooth'
    })
  })
}

function startDrag(event) {
  const viewport = viewportRef.value
  if (!viewport) return
  dragState.active = true
  dragState.startX = event.clientX
  dragState.scrollLeft = viewport.scrollLeft
  viewport.setPointerCapture?.(event.pointerId)
}

function dragRoute(event) {
  if (!dragState.active || !viewportRef.value) return
  viewportRef.value.scrollLeft = dragState.scrollLeft - (event.clientX - dragState.startX)
}

function stopDrag(event) {
  dragState.active = false
  viewportRef.value?.releasePointerCapture?.(event.pointerId)
}

watch(
  () => [props.vehicle?.vehicle_id, props.stations.length],
  centerCurrentStation,
  { immediate: true }
)
</script>

<style scoped>
.arrival-board {
  margin-top: 24px;
  padding: 24px 24px 20px;
  border: 1px solid var(--line);
  background: var(--card);
}

.arrival-board__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
}

.arrival-board__title {
  margin-top: 8px;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.3px;
}

.arrival-board__hint {
  flex: 0 0 auto;
  font-size: 9px;
  color: var(--muted-2);
}

.arrival-board__viewport {
  min-width: 0;
  overflow-x: auto;
  overflow-y: hidden;
  overscroll-behavior-inline: contain;
  cursor: grab;
  scrollbar-width: thin;
}

.arrival-board__viewport:active {
  cursor: grabbing;
}

.arrival-track {
  position: relative;
  display: grid;
  grid-auto-flow: column;
  grid-template-columns: repeat(var(--station-count), var(--item-width));
  width: max-content;
  min-width: 100%;
  padding: 54px calc(var(--item-width) / 2) 4px;
}

.arrival-rail,
.arrival-rail--passed {
  position: absolute;
  top: 63px;
  left: calc(var(--item-width) / 2);
  height: 3px;
}

.arrival-rail {
  width: calc((var(--station-count) - 1) * var(--item-width));
  background: rgba(13, 13, 14, 0.12);
}

.arrival-rail--passed {
  width: calc(var(--current-index) * var(--item-width));
  background: var(--ink);
}

.arrival-station {
  display: grid;
  justify-items: center;
  align-content: start;
  text-align: center;
}

.arrival-station__marker-wrap {
  position: relative;
  display: grid;
  place-items: center;
  width: 100%;
  height: 20px;
}

.arrival-station__marker {
  display: grid;
  place-items: center;
  width: 12px;
  height: 12px;
  border: 1.2px solid var(--ink);
  border-radius: 50%;
  background: var(--card);
}

.arrival-station.is-passed .arrival-station__marker {
  background: var(--ink);
}

.arrival-station.is-current .arrival-station__marker {
  width: 20px;
  height: 20px;
  border: 0;
  background: var(--ink);
}

.arrival-station.is-current .arrival-station__marker::after {
  content: '';
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--card);
}

.arrival-station__bus {
  position: absolute;
  bottom: calc(100% + 10px);
  left: 50%;
  transform: translateX(-50%);
  padding: 4px 8px;
  font-family: var(--font-mono);
  font-size: 8px;
  letter-spacing: 1.2px;
  color: var(--card);
  background: var(--ink);
  white-space: nowrap;
}

.arrival-station__bus::after {
  content: '';
  position: absolute;
  top: 100%;
  left: 50%;
  width: 0;
  height: 0;
  transform: translateX(-50%);
  border-left: 4px solid transparent;
  border-right: 4px solid transparent;
  border-top: 6px solid var(--ink);
}

.arrival-station__name {
  max-width: 140px;
  margin-top: 12px;
  font-size: 10px;
  font-weight: 400;
  color: var(--muted);
  line-height: 1.3;
}

.arrival-station.is-passed .arrival-station__name {
  color: var(--ink-soft);
}

.arrival-station.is-current .arrival-station__name {
  font-weight: 700;
  color: var(--ink);
}

.arrival-station__code {
  margin-top: 4px;
  font-family: var(--font-mono);
  font-size: 8px;
  letter-spacing: 0.6px;
  color: var(--muted-2);
}

.arrival-board__empty {
  padding: 48px 0;
  font-size: 11px;
  color: var(--muted);
  text-align: center;
}

.arrival-board__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding-top: 14px;
  margin-top: 14px;
  border-top: 1px solid var(--line-soft);
  font-size: 10px;
  color: var(--muted);
}

.arrival-board__foot .mono {
  font-size: 8.5px;
  letter-spacing: 0.6px;
  color: var(--muted-2);
}

@media (max-width: 720px) {
  .arrival-board {
    padding: 18px 16px 16px;
  }

  .arrival-track {
    --item-width: 130px;
  }

  .arrival-rail,
  .arrival-rail--passed {
    top: 63px;
  }
}
</style>
