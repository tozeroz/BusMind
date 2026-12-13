<!--
  文件：src/modules/admin/components/AdminVehiclePage.vue
  用途：管理端「车辆状态」页面。
  存放内容：按线路筛选的车辆列表、右侧车辆详情、车辆 CRUD 与模拟状态写入。
  实现功能：接入 getVehicles / getVehiclesByLine / getRealtimeVehicles / getVehicleDetail /
           createVehicle / updateVehicle / deleteVehicle / updateVehicleStatus。
-->
<template>
  <section ref="pageRef" class="admin-page vehicle-page">
    <header class="page-head">
      <div>
        <h1 class="page-head__title">车辆状态</h1>
        <p class="page-head__sub">查看实时车辆位置、运行状态、客载与延误；可写入模拟状态。</p>
      </div>
      <div class="page-head__actions">
        
        <button class="btn btn--sm" type="button" :disabled="loading" @click="refreshRealtime">
          {{ loading ? '刷新中…' : '刷新' }}
        </button>
        <button class="btn btn--sm btn--primary" type="button" @click="openCreate">新增车辆 +</button>
      </div>
    </header>

    <div class="vehicle-workspace" :class="{ 'has-detail': selectedVehicle }">
      <div class="vehicle-left">
        <section class="filter-block">
          <div class="filter-head">
            <p class="label">车辆筛选 / FILTER</p>
            <span class="tiny num">{{ filteredVehicles.length }} / {{ vehicles.length }} 辆</span>
          </div>
          <div class="filter-grid">
            <label class="field">
              <span class="field__label">线路</span>
              <select v-model="filters.lineId">
                <option value="">全部线路</option>
                <option v-for="line in lines" :key="line.line_id" :value="line.line_id">
                  {{ line.line_name || line.line_code }} · {{ line.line_code || line.line_id }}
                </option>
              </select>
            </label>
            <label class="field">
              <span class="field__label">车辆编号</span>
              <input v-model="filters.keyword" type="text" placeholder="编号 / 车辆 ID / 线路" />
            </label>
            <label class="field">
              <span class="field__label">运行状态</span>
              <select v-model="filters.status">
                <option value="">全部状态</option>
                <option value="normal">正常</option>
                <option value="delayed">延误</option>
                <option value="offline">离线</option>
              </select>
            </label>
            <button class="btn filter-reset" type="button" @click="resetFilters">重置</button>
          </div>
        </section>

        <div v-if="loading" class="vehicle-table-shell">
          <table class="data-table vehicle-table">
            <thead>
              <tr>
                <th>车辆</th>
                <th>线路</th>
                <th>状态</th>
                <th>当前位置</th>
                <th>速度</th>
                <th>客载</th>
                <th class="ta-r">延误</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="index in 8" :key="index">
                <td><span class="skeleton skeleton-bar" style="width: 56%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 60%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 44%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 82%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 40%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 52%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 36%; margin-left: auto"></span></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-else-if="error" class="table-fallback">
          <div class="error-box">
            <span class="mono">{{ error.code }} · VEHICLES</span>
            <span>{{ error.message }}</span>
          </div>
          <button class="btn btn--sm" type="button" @click="refreshRealtime">重试</button>
        </div>

        <div v-else-if="!vehicles.length" class="table-fallback">
          <div class="state-block">
            <p class="state-block__title">暂无车辆</p>
            <p class="state-block__text">
              接口没有返回车辆数据{{ filters.lineId ? '，当前线路可能还没有车辆' : '' }}。可以重新加载或新增车辆。
            </p>
            <div class="state-block__actions">
              <button class="btn btn--sm btn--primary" type="button" @click="openCreate">新增车辆 +</button>
              <button class="btn btn--sm" type="button" @click="refreshRealtime">重新加载</button>
            </div>
          </div>
        </div>

        <div v-else-if="!filteredVehicles.length" class="table-fallback">
          <div class="state-block">
            <p class="state-block__title">没有符合条件的车辆</p>
            <p class="state-block__text">可以清空筛选条件后重试。</p>
            <div class="state-block__actions">
              <button class="btn btn--sm" type="button" @click="resetFilters">重置筛选</button>
            </div>
          </div>
        </div>

        <template v-else>
          <div class="vehicle-table-shell">
            <table class="data-table vehicle-table">
              <thead>
                <tr>
                  <th>车辆</th>
                  <th>线路</th>
                  <th>状态</th>
                  <th>当前位置</th>
                  <th>速度</th>
                  <th>客载</th>
                  <th class="ta-r">延误</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="vehicle in pagedVehicles"
                  :key="vehicle.vehicle_id"
                  :class="{ 'is-active': isSelected(vehicle) }"
                  tabindex="0"
                  @click="handleSelect(vehicle)"
                  @keydown.enter.prevent="handleSelect(vehicle)"
                >
                  <td class="cell-vehicle">{{ vehicle.vehicle_code || `Vehicle ${vehicle.vehicle_id}` }}</td>
                  <td class="cell-line">{{ vehicle.line_name || vehicle.service_no || lineText(vehicle) }}</td>
                  <td>
                    <span class="status-chip" :class="`is-${statusTone(vehicle.status)}`">
                      {{ statusText(vehicle.status) }}
                    </span>
                  </td>
                  <td class="cell-position">
                    {{ vehicle.current_station_name || vehicle.current_position_text || '—' }}
                  </td>
                  <td class="mono">{{ speedText(vehicle) }}</td>
                  <td class="num">{{ vehicle.onboard_count ?? 0 }} / {{ vehicle.capacity ?? 0 }}</td>
                  <td class="ta-r num" :class="{ 'is-delayed': Number(vehicle.delay_minutes) > 0 }">
                    {{ Number(vehicle.delay_minutes) > 0 ? `${vehicle.delay_minutes} min` : '—' }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <footer class="vehicle-pager">
            <span class="tiny num">{{ rangeLabel }}</span>
            <div class="pager-actions">
              <button
                class="btn-link btn-link--muted"
                type="button"
                :disabled="page <= 1"
                @click="page -= 1"
              >
                ← 上一页
              </button>
              <button
                class="btn-link"
                type="button"
                :disabled="page >= pageCount"
                @click="page += 1"
              >
                下一页 →
              </button>
            </div>
          </footer>
        </template>
      </div>

      <aside v-if="selectedVehicle" class="vehicle-detail">
        <header class="detail-head">
          <p class="label">当前车辆 / SELECTED</p>
          <button class="detail-close" type="button" aria-label="关闭详情" @click="closeSelection">×</button>
        </header>

        <div class="detail-body">
          <h2 class="detail-title">{{ selectedVehicle.vehicle_code || `Vehicle ${selectedVehicle.vehicle_id}` }}</h2>
          <p class="detail-meta">
            {{ selectedLineText }}
          </p>
          <hr class="rule" />

          <dl class="kv-list detail-kv">
            <div><dt>线路 / 服务号</dt><dd>{{ selectedLineText }} · {{ selectedVehicle.service_no || selectedVehicle.line_id || '—' }}</dd></div>
            <div><dt>状态 / 数据源</dt><dd>{{ statusText(selectedVehicle.status) }} · {{ dataStatusLabel(selectedVehicle.data_status) }}</dd></div>
            <div><dt>当前站 / 下一站</dt><dd>{{ currentStation }} / {{ nextStation }}</dd></div>
            <div><dt>速度 / 进度</dt><dd>{{ speedText(selectedVehicle) }} · {{ progressText }}</dd></div>
            <div><dt>客载 / 容量</dt><dd>{{ selectedVehicle.onboard_count ?? 0 }} / {{ selectedVehicle.capacity ?? 0 }}</dd></div>
            <div><dt>延误 / 更新时间</dt><dd>{{ delayText }} · {{ updatedText }}</dd></div>
          </dl>

          <hr class="rule" />

          <section class="simulation">
            <div class="between">
              <p class="label">模拟状态 / SIMULATION</p>
              
            </div>
            <div class="sim-grid">
              <label class="field">
                <span class="field__label">运行状态</span>
                <select v-model="simForm.status">
                  <option value="normal">正常</option>
                  <option value="delayed">延误</option>
                  <option value="offline">离线</option>
                </select>
              </label>
              <label class="field">
                <span class="field__label">车载人数</span>
                <input v-model="simForm.onboard_count" type="number" min="0" step="1" placeholder="0" />
              </label>
              <label class="field">
                <span class="field__label">速度 / km/h</span>
                <input v-model="simForm.speed_kmh" type="number" min="0" step="1" placeholder="24" />
              </label>
            </div>
            <button class="btn btn--sm btn--primary sim-submit" type="button" :disabled="simulating" @click="submitSimulation">
              {{ simulating ? '写入中…' : '写入模拟状态' }}
            </button>
            <p v-if="detailError" class="tiny simulation-error">{{ detailError }}</p>
          </section>

          <div class="detail-actions">
            <button class="btn btn--sm" type="button" :disabled="deleting" @click="openEdit">编辑</button>
            <button class="btn btn--sm" type="button" :disabled="deleting" @click="deleteOpen = true">删除</button>
            <button class="btn btn--sm btn--primary grow" type="button" @click="openCreate">新增车辆 +</button>
          </div>

          <footer class="detail-foot">
            <hr class="rule" />
            <p class="tiny">数据更新于 {{ updatedText }} · {{ dataStatusLabel(selectedVehicle.data_status) }}</p>
          </footer>
        </div>
      </aside>
    </div>

    <VehicleRouteStrip
      v-if="selectedVehicle"
      :vehicle="selectedVehicle"
      :stations="routeStations"
    />

    <VehicleFormSheet
      v-if="vehicleForm.open"
      :mode="vehicleForm.mode"
      :vehicle="vehicleForm.vehicle"
      :lines="lines"
      :submitting="vehicleForm.submitting"
      :error="vehicleForm.error"
      @close="closeVehicleForm"
      @submit="submitVehicleForm"
    />

    <AdminConfirm
      v-if="deleteOpen && selectedVehicle"
      title="删除车辆？"
      :message="`将删除 ${selectedVehicle.vehicle_code || `Vehicle ${selectedVehicle.vehicle_id}`} 及其状态记录，操作不可撤销。`"
      confirm-text="删除车辆"
      :busy="deleting"
      @cancel="deleteOpen = false"
      @confirm="confirmDelete"
    />

    <AdminFeedback :feedback="feedback" />
  </section>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { getApiErrorMessage } from '@/api/response'
import { dataStatusLabel } from '@/utils/labels'
import { useAdminFeedback } from '@/modules/admin/composables/useAdminFeedback'
import { useAdminVehicles } from '@/modules/admin/composables/useAdminVehicles'
import AdminConfirm from './AdminConfirm.vue'
import AdminFeedback from './AdminFeedback.vue'
import VehicleFormSheet from './VehicleFormSheet.vue'
import VehicleRouteStrip from './VehicleRouteStrip.vue'

const {
  filters,
  lines,
  vehicles,
  filteredVehicles,
  loading,
  error,
  selectedVehicle,
  detailLoading,
  detailError,
  routeStations,
  refreshRealtime,
  selectVehicle,
  closeSelection,
  createVehicleRecord,
  updateVehicleRecord,
  deleteVehicleRecord,
  simulateStatus
} = useAdminVehicles()

const { feedback, notify, notifyError } = useAdminFeedback()

const PAGE_SIZE = 5
const page = ref(1)
const pageCount = computed(() => Math.max(1, Math.ceil(filteredVehicles.value.length / PAGE_SIZE)))
const pagedVehicles = computed(() => {
  const start = (page.value - 1) * PAGE_SIZE
  return filteredVehicles.value.slice(start, start + PAGE_SIZE)
})
const rangeLabel = computed(() => {
  const total = filteredVehicles.value.length
  if (!total) return '0 辆'
  const start = (page.value - 1) * PAGE_SIZE + 1
  const end = Math.min(total, start + PAGE_SIZE - 1)
  return `${start} — ${end} / ${total} 辆 · 按线路筛选可缩小范围`
})
watch(pageCount, (count) => {
  if (page.value > count) page.value = count
})
watch(
  () => [filters.keyword, filters.status, filters.lineId],
  () => {
    page.value = 1
  }
)

const pageRef = ref(null)

async function handleSelect(vehicle) {
  if (isSelected(vehicle)) return
  await selectVehicle(vehicle)
  revealArrivalBoard()
}

// 到站条在表格下方，选中车辆后如果它还在视口外就滚进来，避免"点了没反应"。
function revealArrivalBoard() {
  nextTick(() => {
    const board = pageRef.value?.querySelector('.arrival-board')
    if (!board) return
    if (board.getBoundingClientRect().bottom > window.innerHeight) {
      board.scrollIntoView({ behavior: 'smooth', block: 'end' })
    }
  })
}

const deleting = ref(false)
const deleteOpen = ref(false)
const simulating = ref(false)
const vehicleForm = reactive({
  open: false,
  mode: 'create',
  vehicle: null,
  submitting: false,
  error: ''
})
const simForm = reactive({ status: 'normal', onboard_count: '', speed_kmh: '' })

const isSelected = (vehicle) => String(selectedVehicle.value?.vehicle_id) === String(vehicle.vehicle_id)
const statusTone = (status) => {
  const value = String(status || '').toLowerCase()
  if (value === 'delayed') return 'warn'
  if (value === 'offline') return 'off'
  return 'ok'
}
const statusText = (status) => ({ normal: '正常', delayed: '延误', offline: '离线' }[String(status || '').toLowerCase()] || status || '—')
const speedText = (vehicle) => {
  const speed = Number(vehicle?.speed_kmh ?? vehicle?.speed_kph ?? vehicle?.speed)
  return Number.isFinite(speed) ? `${speed} km/h` : '—'
}
const progressText = computed(() => {
  const progress = Number(selectedVehicle.value?.progress)
  return Number.isFinite(progress) ? `${Math.round(progress * (progress <= 1 ? 100 : 1))}%` : '—'
})
const currentStation = computed(() => selectedVehicle.value?.current_station_name || selectedVehicle.value?.current_position_text || '—')
const nextStation = computed(() => selectedVehicle.value?.next_station_name || selectedVehicle.value?.next_station_id || '—')
const selectedLineText = computed(() => selectedVehicle.value?.line_name || selectedVehicle.value?.service_no || `Line ${selectedVehicle.value?.line_id || '—'}`)
const delayText = computed(() => {
  const delay = Number(selectedVehicle.value?.delay_minutes)
  return Number.isFinite(delay) && delay > 0 ? `${delay} min` : '—'
})
const updatedText = computed(() => {
  const raw = selectedVehicle.value?.last_updated_at || selectedVehicle.value?.updated_at || selectedVehicle.value?.last_reported_at
  const date = raw ? new Date(raw) : null
  if (!date || Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Singapore'
  }).format(date)
})

watch(selectedVehicle, (vehicle) => {
  if (!vehicle) return
  simForm.status = vehicle.status || 'normal'
  simForm.onboard_count = vehicle.onboard_count ?? ''
  simForm.speed_kmh = Number(vehicle.speed_kmh ?? vehicle.speed_kph ?? 0) || ''
}, { immediate: true })

function resetFilters() {
  filters.lineId = ''
  filters.keyword = ''
  filters.status = ''
}

function openCreate() {
  vehicleForm.mode = 'create'
  vehicleForm.vehicle = null
  vehicleForm.error = ''
  vehicleForm.open = true
}

function openEdit() {
  vehicleForm.mode = 'edit'
  vehicleForm.vehicle = { ...(selectedVehicle.value || {}) }
  vehicleForm.error = ''
  vehicleForm.open = true
}

function closeVehicleForm() {
  if (vehicleForm.submitting) return
  vehicleForm.open = false
}

async function submitVehicleForm(payload) {
  vehicleForm.submitting = true
  vehicleForm.error = ''
  try {
    if (vehicleForm.mode === 'create') {
      await createVehicleRecord(payload)
      notify('车辆已创建')
    } else {
      await updateVehicleRecord(selectedVehicle.value.vehicle_id, payload)
      notify('车辆已更新')
    }
    vehicleForm.open = false
  } catch (submitError) {
    vehicleForm.error = getApiErrorMessage(submitError, '保存车辆失败')
  } finally {
    vehicleForm.submitting = false
  }
}

async function confirmDelete() {
  if (!selectedVehicle.value) return
  deleting.value = true
  try {
    await deleteVehicleRecord(selectedVehicle.value.vehicle_id)
    deleteOpen.value = false
    notify('车辆已删除')
  } catch (deleteError) {
    notifyError(deleteError, '删除车辆失败')
    deleteOpen.value = false
  } finally {
    deleting.value = false
  }
}

async function submitSimulation() {
  if (!selectedVehicle.value) return
  const onboard = Number(simForm.onboard_count)
  const speed = Number(simForm.speed_kmh)
  if (!Number.isFinite(onboard) || onboard < 0) {
    notify('车载人数必须是不小于 0 的数字', 'error')
    return
  }
  if (!Number.isFinite(speed) || speed < 0 || speed > 160) {
    notify('速度必须在 0 到 160 km/h 之间', 'error')
    return
  }
  simulating.value = true
  try {
    await simulateStatus(selectedVehicle.value.vehicle_id, {
      status: simForm.status,
      onboard_count: onboard,
      speed_kph: speed
    })
    notify('模拟状态已写入')
    simForm.onboard_count = selectedVehicle.value?.onboard_count ?? onboard
  } catch (simulationError) {
    notifyError(simulationError, '写入模拟状态失败')
  } finally {
    simulating.value = false
  }
}

function lineText(vehicle) {
  const line = lines.value.find((item) => String(item.line_id) === String(vehicle.line_id))
  return line?.line_name || line?.line_code || `Line ${vehicle.line_id || '—'}`
}
</script>

<style scoped>
.vehicle-page {
  min-width: 0;
}

.vehicle-workspace {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 24px;
  margin-top: 22px;
  align-items: start;
}

.vehicle-workspace.has-detail {
  grid-template-columns: minmax(0, 1fr) 424px;
}

.vehicle-left {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.filter-block {
  padding-bottom: 20px;
  border-bottom: 1px solid var(--line);
}

.filter-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.filter-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr) minmax(0, 0.8fr) auto;
  gap: 24px;
  align-items: end;
  margin-top: 20px;
}

.filter-reset {
  height: 36px;
  padding: 0 16px;
  margin-bottom: 1px;
}

.vehicle-table-shell {
  margin-top: 22px;
  min-width: 0;
}

.vehicle-table {
  table-layout: fixed;
}

.vehicle-table th {
  padding-bottom: 10px;
}

.vehicle-table th:nth-child(1) {
  width: 21%;
}

.vehicle-table th:nth-child(2) {
  width: 16%;
}

.vehicle-table th:nth-child(3) {
  width: 9%;
}

.vehicle-table th:nth-child(4) {
  width: 22%;
}

.vehicle-table th:nth-child(5) {
  width: 11%;
}

.vehicle-table th:nth-child(6) {
  width: 12%;
}

.vehicle-table th:nth-child(7) {
  width: 9%;
}

.vehicle-table td {
  padding-top: 11px;
  padding-bottom: 11px;
}

.vehicle-table tbody td:first-child {
  border-left: 2px solid transparent;
  padding-left: 12px;
}

.vehicle-table tbody tr.is-active {
  background: var(--paper-deep);
}

.vehicle-table tbody tr.is-active td:first-child {
  border-left-color: var(--ink);
}

.vehicle-table tbody tr.is-active .cell-vehicle {
  font-weight: 700;
}

.cell-vehicle {
  overflow: hidden;
  color: var(--ink);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-line {
  overflow: hidden;
  color: var(--ink-soft);
  font-size: 10.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-position {
  overflow: hidden;
  color: var(--ink-soft);
  font-size: 10.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-chip {
  display: inline-block;
  font-size: 9.5px;
  color: var(--ink);
  white-space: nowrap;
}

.status-chip.is-warn {
  color: var(--error);
}

.status-chip.is-off {
  color: var(--muted);
}

.vehicle-table .mono {
  font-size: 9.5px;
  color: var(--muted);
}

.is-delayed {
  color: var(--error);
}

.ta-r {
  text-align: right;
}

.skeleton-bar {
  display: block;
  height: 10px;
}

.vehicle-pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding-top: 16px;
  margin-top: 4px;
  border-top: 1px solid var(--line);
}

.vehicle-pager .mono {
  font-size: 8.5px;
  color: var(--muted-2);
}

.vehicle-pager .pager-actions {
  display: flex;
  align-items: center;
  gap: 22px;
}

.table-fallback {
  display: grid;
  gap: 14px;
  margin-top: 22px;
  padding-bottom: 24px;
  border-bottom: 1px solid var(--line);
}

.table-fallback .btn {
  justify-self: start;
}

.vehicle-detail {
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 340px);
  overflow-y: auto;
  scrollbar-width: thin;
  background: var(--card);
  border: 1px solid var(--line);
}

.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 22px 24px 0;
}

.detail-close {
  width: 24px;
  height: 24px;
  color: var(--muted);
  font-size: 18px;
  line-height: 1;
}

.detail-close:hover {
  color: var(--ink);
}

.detail-body {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 0 24px 20px;
}

.detail-title {
  margin-top: 16px;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.8px;
  line-height: 1.1;
}

.detail-meta {
  margin: 4px 0 16px;
  font-size: 10px;
  color: var(--muted);
}

.detail-kv {
  gap: 12px;
  padding: 18px 0;
  font-size: 10.5px;
}

.detail-kv dt {
  color: var(--muted);
}

.detail-kv dd {
  max-width: 250px;
  color: var(--ink);
}

.simulation {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 16px;
}

.simulation .mono {
  font-size: 8px;
  color: var(--muted-2);
  white-space: nowrap;
}

.simulation .between {
  align-items: baseline;
}

.sim-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.sim-submit {
  align-self: flex-start;
}

.simulation-error {
  color: var(--error);
}

.detail-actions {
  display: flex;
  gap: 8px;
  margin-top: auto;
  padding-top: 24px;
}

.detail-actions .btn {
  min-width: 72px;
}

.detail-actions .grow {
  flex: 1 1 auto;
}

.detail-foot {
  margin-top: 20px;
}

.detail-foot .rule {
  margin-bottom: 14px;
}

.detail-foot .mono {
  margin-top: 4px;
  font-size: 8px;
  letter-spacing: 0.6px;
  color: var(--muted-2);
}

@media (max-width: 1180px) {
  .vehicle-workspace.has-detail {
    grid-template-columns: minmax(0, 1fr) 360px;
  }

  .filter-grid {
    gap: 16px;
  }
}

@media (max-width: 1024px) {
  .vehicle-workspace.has-detail {
    grid-template-columns: minmax(0, 1fr);
  }

  .filter-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .filter-reset {
    justify-self: start;
  }
}

@media (max-width: 680px) {
  .page-head__actions {
    flex-wrap: wrap;
  }

  .filter-grid {
    grid-template-columns: 1fr;
  }

  .sim-grid {
    grid-template-columns: 1fr;
  }

  .vehicle-table th:nth-child(4),
  .vehicle-table td:nth-child(4) {
    display: none;
  }
}
</style>
