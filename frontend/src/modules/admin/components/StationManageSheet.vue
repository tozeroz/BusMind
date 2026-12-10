<!--
  文件：src/modules/admin/components/StationManageSheet.vue
  用途：当前线路的站点顺序管理与站点资料维护。
  存放内容：线路站点表、站序调整、添加站点、新建/编辑站点、移除站点。
  实现功能：把 getLineStations / addStationToLine / updateLineStation / removeStationFromLine /
           createStation / updateStation / deleteStation 全部接到纸面抽屉里。
-->
<template>
  <AdminSheet
    title="编辑站点"
    :eyebrow="`站点管理 / STOPS${line ? ` · ${lineLabel}` : ''}`"
    width="680px"
    @close="$emit('close')"
  >
    <div class="stack manage">
      <div class="between">
        <p class="label">线路站点 / {{ stations.length }} STOPS</p>
        <button class="btn-link" type="button" :disabled="loading" @click="reloadAll">刷新</button>
      </div>

      <div v-if="loading" class="stack skeleton-list">
        <span v-for="index in 5" :key="index" class="skeleton skeleton-row"></span>
      </div>

      <div v-else-if="error && !stations.length" class="error-box">
        <span class="mono">STOPS ERROR</span>
        <span>{{ error }}</span>
        <button class="btn-link" type="button" @click="reloadAll">重试</button>
      </div>

      <div v-else-if="!stations.length" class="state-block state-block--compact">
        <p class="state-block__title">暂无站点</p>
        <p class="state-block__text">该线路还没有站点顺序，可在下方添加第一个站点。</p>
      </div>

      <div v-else class="station-table-wrap">
        <table class="data-table station-table">
          <thead>
            <tr>
              <th class="col-order">站序</th>
              <th>站点</th>
              <th>编码</th>
              <th>方向</th>
              <th class="col-actions">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="station in stations" :key="station.line_station_id || station.id">
              <td class="col-order">
                <input
                  class="order-input num"
                  type="number"
                  min="1"
                  step="1"
                  :value="station.order_index ?? station.stop_sequence"
                  :disabled="submitting"
                  @change="changeOrder(station, $event)"
                />
              </td>
              <td>
                <span class="station-name">{{ station.station_name || '—' }}</span>
                <span v-if="station.route_distance_km != null" class="tiny">
                  {{ station.route_distance_km }} km
                </span>
              </td>
              <td class="mono">{{ station.station_code || station.bus_stop_code || '—' }}</td>
              <td class="tiny">{{ directionText(station.direction) }}</td>
              <td class="col-actions">
                <button class="btn-link" type="button" :disabled="submitting" @click="openEditStation(station)">
                  编辑
                </button>
                <button class="btn-link btn-link--muted" type="button" :disabled="submitting" @click="removeTarget = station">
                  移除
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <hr class="rule" />

      <section class="stack add-block">
        <div class="between">
          <p class="label">添加站点 / ADD STOP</p>
          <span class="tiny">默认下一站序 <span class="num">{{ nextOrder }}</span></span>
        </div>

        <div class="search-row">
          <label class="field grow">
            <span class="field__label">检索站点 <em>getStations</em></span>
            <input
              v-model="searchKeyword"
              type="text"
              placeholder="站名 / 编码"
              @keyup.enter="searchOptions(searchKeyword)"
            />
          </label>
          <button class="btn btn--sm" type="button" :disabled="optionsLoading" @click="searchOptions(searchKeyword)">
            {{ optionsLoading ? '检索中…' : '检索' }}
          </button>
          <button class="btn btn--sm" type="button" @click="openCreateStation">+ 新建站点</button>
        </div>

        <div class="add-grid">
          <label class="field span-2">
            <span class="field__label">选择站点 <em>station_id</em></span>
            <select v-model="addForm.station_id">
              <option value="">请选择站点</option>
              <option v-for="option in stationOptions" :key="option.station_id" :value="option.station_id">
                {{ option.station_name }} · {{ option.station_code || option.bus_stop_code || option.station_id }}
              </option>
            </select>
          </label>

          <label class="field">
            <span class="field__label">站序 <em>order_index</em></span>
            <input v-model="addForm.order_index" type="number" min="1" step="1" placeholder="1" />
          </label>

          <label class="field">
            <span class="field__label">方向 <em>direction</em></span>
            <select v-model="addForm.direction">
              <option value="forward">forward</option>
              <option value="backward">backward</option>
            </select>
          </label>
        </div>

        <div class="add-actions">
          <p class="tiny">站序在同一线路内必须唯一；环线可在不同站序重复经过同一站点。</p>
          <button class="btn btn--sm btn--primary" type="button" :disabled="submitting" @click="addStation">
            {{ submitting ? '处理中…' : '添加到线路' }}
          </button>
        </div>
      </section>
    </div>

    <template #footer>
      <button class="btn" type="button" @click="$emit('close')">关闭</button>
    </template>
  </AdminSheet>

  <StationFormSheet
    v-if="stationForm.open"
    :mode="stationForm.mode"
    :station="stationForm.station"
    :submitting="submitting"
    :error="stationForm.error"
    @submit="saveStation"
    @delete="askDeleteStation"
    @close="stationForm.open = false"
  />

  <AdminConfirm
    v-if="removeTarget"
    title="从线路移除站点？"
    :message="`将移除 ${removeTarget.station_name || removeTarget.station_code || '该站点'} 与线路的关联，站点资料本身不会被删除。`"
    confirm-text="移除站点"
    :busy="submitting"
    @cancel="removeTarget = null"
    @confirm="confirmRemove"
  />

  <AdminConfirm
    v-if="deleteTarget"
    title="删除站点资料？"
    :message="`将删除 ${deleteTarget.station_name || deleteTarget.station_code || '该站点'}，所有引用它的线路都会受影响。`"
    confirm-text="删除站点"
    :busy="submitting"
    @cancel="deleteTarget = null"
    @confirm="confirmDeleteStation"
  />

  <AdminFeedback :feedback="feedback" />
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { getApiErrorMessage } from '@/api/response'
import { useAdminFeedback } from '@/modules/admin/composables/useAdminFeedback'
import { useAdminStations } from '@/modules/admin/composables/useAdminStations'
import AdminConfirm from './AdminConfirm.vue'
import AdminFeedback from './AdminFeedback.vue'
import AdminSheet from './AdminSheet.vue'
import StationFormSheet from './StationFormSheet.vue'

const props = defineProps({
  line: { type: Object, required: true }
})

const emit = defineEmits(['close', 'changed'])

const lineId = props.line?.line_id
const {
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
  addStation: addStationToLineApi,
  moveStation,
  removeStation,
  saveStation: saveStationApi,
  removeStationRecord
} = useAdminStations(lineId)

const { feedback, notify, notifyError } = useAdminFeedback()

const lineLabel = computed(() => props.line?.line_name || props.line?.line_code || `Line ${lineId}`)
const addForm = reactive({ station_id: '', order_index: '', direction: 'forward' })
const stationForm = reactive({ open: false, mode: 'create', station: null, error: '' })
const removeTarget = ref(null)
const deleteTarget = ref(null)

function directionText(value) {
  if (value === 'forward') return '去程'
  if (value === 'backward') return '返程'
  return value || '—'
}

async function reloadAll() {
  await loadStations()
  await searchOptions(searchKeyword.value)
  if (!addForm.order_index && nextOrder.value) addForm.order_index = nextOrder.value
}

searchOptions('')
loadStations().then(() => {
  if (!addForm.order_index) addForm.order_index = nextOrder.value
})

async function searchStationList() {
  await searchOptions(searchKeyword.value)
}

function openCreateStation() {
  stationForm.mode = 'create'
  stationForm.station = null
  stationForm.error = ''
  stationForm.open = true
}

function openEditStation(station) {
  stationForm.mode = 'edit'
  stationForm.station = station
  stationForm.error = ''
  stationForm.open = true
}

async function saveStation(payload) {
  stationForm.error = ''
  try {
    const saved = await saveStationApi(stationForm.mode, stationForm.station, payload)
    notify(stationForm.mode === 'create' ? '站点已创建，可添加到当前线路' : '站点资料已更新')
    stationForm.open = false
    emit('changed')
    if (stationForm.mode === 'create' && saved?.station_id) {
      addForm.station_id = saved.station_id
      if (!stationOptions.value.some((item) => String(item.station_id) === String(saved.station_id))) {
        stationOptions.value = [saved, ...stationOptions.value]
      }
    }
  } catch (saveError) {
    stationForm.error = getApiErrorMessage(saveError, '保存站点失败')
  }
}

function askDeleteStation() {
  deleteTarget.value = stationForm.station
}

async function confirmDeleteStation() {
  if (!deleteTarget.value) return
  try {
    await removeStationRecord(deleteTarget.value)
    notify('站点资料已删除')
    deleteTarget.value = null
    stationForm.open = false
    emit('changed')
  } catch (deleteError) {
    notifyError(deleteError, '删除站点失败')
    deleteTarget.value = null
  }
}

async function changeOrder(station, event) {
  const order = Number(event.target.value)
  const current = Number(station.order_index ?? station.stop_sequence)
  if (!Number.isFinite(order) || order < 1) {
    event.target.value = current
    notify('站序必须是大于 0 的整数', 'error')
    return
  }
  if (order === current) return
  try {
    await moveStation(station, order)
    notify(`站序已调整为 ${order}`)
    emit('changed')
    if (addForm.order_index) addForm.order_index = nextOrder.value
  } catch (orderError) {
    event.target.value = current
    notifyError(orderError, '调整站序失败')
    await loadStations()
  }
}

async function addStation() {
  const stationId = Number(addForm.station_id)
  const order = Number(addForm.order_index)
  if (!Number.isFinite(stationId) || stationId <= 0) {
    notify('请选择要添加的站点', 'error')
    return
  }
  if (!Number.isFinite(order) || order < 1) {
    notify('站序必须是大于 0 的整数', 'error')
    return
  }
  try {
    await addStationToLineApi({
      line_id: lineId,
      station_id: stationId,
      order_index: order,
      direction: addForm.direction
    })
    notify('站点已添加到线路')
    addForm.station_id = ''
    addForm.order_index = nextOrder.value
    emit('changed')
  } catch (addError) {
    notifyError(addError, '添加站点失败')
  }
}

async function confirmRemove() {
  if (!removeTarget.value) return
  try {
    await removeStation(removeTarget.value)
    notify('站点已从线路移除')
    removeTarget.value = null
    if (addForm.order_index) addForm.order_index = nextOrder.value
    emit('changed')
  } catch (removeError) {
    notifyError(removeError, '移除站点失败')
    removeTarget.value = null
  }
}
</script>

<style scoped>
.manage {
  gap: 18px;
}

.manage .between {
  align-items: baseline;
}

.skeleton-list {
  gap: 8px;
}

.skeleton-row {
  display: block;
  height: 34px;
}

.station-table-wrap {
  max-height: 300px;
  overflow: auto;
  border-top: 1px solid var(--line);
}

.station-table th {
  position: sticky;
  top: 0;
  background: var(--card);
  z-index: 1;
}

.station-table td {
  padding: 8px;
}

.station-name {
  display: block;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: -0.1px;
}

.col-order {
  width: 62px;
}

.col-actions {
  width: 104px;
  text-align: right;
}

.col-actions .btn-link + .btn-link {
  margin-left: 8px;
}

.order-input {
  width: 46px;
  padding: 4px 2px;
  border: 0;
  border-bottom: 1px solid var(--line-strong);
  background: transparent;
  font-size: 12px;
  text-align: center;
  outline: none;
}

.order-input:focus {
  border-bottom-color: var(--ink);
}

.state-block--compact {
  padding: 18px 0;
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
}

.state-block--compact .state-block__title {
  font-size: 16px;
}

.add-block {
  gap: 14px;
}

.search-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
}

.search-row .field {
  min-width: 0;
}

.add-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 18px;
}

.add-grid .span-2 {
  grid-column: 1 / -1;
}

.add-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.add-actions .tiny {
  max-width: 420px;
}

@media (max-width: 560px) {
  .search-row {
    flex-wrap: wrap;
  }

  .search-row .field {
    flex-basis: 100%;
  }

  .add-grid {
    grid-template-columns: 1fr;
  }

  .add-grid .span-2 {
    grid-column: auto;
  }
}
</style>
