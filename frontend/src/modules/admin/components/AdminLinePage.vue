<!--
  文件：src/modules/admin/components/AdminLinePage.vue
  用途：管理端「公交线路」页面。
  存放内容：线路筛选、分页表格、右侧选中面板、线路表单与站点管理入口。
  实现功能：真实接入线路/站点 CRUD 与 LTA 诊断，按设计稿 07 重建纸面布局。
-->
<template>
  <section class="admin-page line-page">
    <header class="page-head">
      <div>
        <h1 class="page-head__title">公交线路</h1>
        <p class="page-head__sub">查看线路、起终点与站点详情；数据来自真实接口。</p>
      </div>
      <div class="page-head__actions">
        <span class="source-badge"><i class="source-dot"></i>真实接口数据</span>
        <button class="btn btn--sm" type="button" :disabled="diagnosing" @click="runDiagnostic">
          {{ diagnosing ? '诊断中…' : 'LTA 诊断' }}
        </button>
        <button class="btn btn--sm btn--primary" type="button" :disabled="loading" @click="refresh">
          刷新
        </button>
      </div>
    </header>

    <div class="line-workspace" :class="{ 'has-detail': selectedLine }">
      <div class="line-left">
        <section class="filter-block">
          <div class="filter-head">
            <p class="label">线路筛选 / FILTER</p>
            <span class="tiny num">{{ filteredLines.length }} / {{ totalLines }} 条</span>
          </div>
          <div class="filter-grid">
            <label class="field">
              <span class="field__label">运营商</span>
              <select v-model="filters.operator">
                <option value="">全部运营商</option>
                <option v-for="operator in operators" :key="operator" :value="operator">{{ operator }}</option>
              </select>
            </label>
            <label class="field">
              <span class="field__label">经过站点</span>
              <input
                v-model="filters.station"
                type="text"
                placeholder="站名 / 编码"
                title="按线路起终点站名即时匹配"
              />
            </label>
            <label class="field">
              <span class="field__label">线路名称 / 编号</span>
              <input v-model="filters.keyword" type="text" placeholder="名称 / 编号 / 服务号" />
            </label>
            <button class="btn filter-reset" type="button" @click="resetFilters">重置</button>
          </div>
        </section>

        <div v-if="loading" class="line-table-shell">
          <table class="data-table line-table">
            <thead>
              <tr>
                <th>线路</th>
                <th>服务号</th>
                <th>起终点</th>
                <th>站数</th>
                <th>首末班</th>
                <th class="ta-r">状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="index in 9" :key="index">
                <td><span class="skeleton skeleton-bar" style="width: 68%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 40%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 86%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 32%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 64%"></span></td>
                <td><span class="skeleton skeleton-bar" style="width: 44%; margin-left: auto"></span></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-else-if="error" class="table-fallback">
          <div class="error-box">
            <span class="mono">{{ error.code }} · LINES</span>
            <span>{{ error.message }}</span>
          </div>
          <button class="btn btn--sm" type="button" @click="refresh">重试</button>
        </div>

        <div v-else-if="!allLines.length" class="table-fallback">
          <div class="state-block">
            <p class="state-block__title">暂无线路</p>
            <p class="state-block__text">接口没有返回线路数据。可以重新加载，或先创建一条线路。</p>
            <div class="state-block__actions">
              <button class="btn btn--sm btn--primary" type="button" @click="openCreate">新增线路 +</button>
              <button class="btn btn--sm" type="button" @click="refresh">重新加载</button>
            </div>
          </div>
        </div>

        <div v-else-if="!filteredLines.length" class="table-fallback">
          <div class="state-block">
            <p class="state-block__title">没有符合条件的线路</p>
            <p class="state-block__text">可以清空筛选条件后重试。</p>
            <div class="state-block__actions">
              <button class="btn btn--sm" type="button" @click="resetFilters">重置筛选</button>
            </div>
          </div>
        </div>

        <template v-else>
          <div class="line-table-shell">
            <table class="data-table line-table">
              <thead>
                <tr>
                  <th>线路</th>
                  <th>服务号</th>
                  <th>起终点</th>
                  <th>站数</th>
                  <th>首末班</th>
                  <th class="ta-r">状态</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="line in pagedLines"
                  :key="line.line_id"
                  :class="{ 'is-active': isSelected(line) }"
                  tabindex="0"
                  @click="selectLine(line)"
                  @keydown.enter.prevent="selectLine(line)"
                >
                  <td class="cell-line">{{ lineName(line) }}</td>
                  <td class="mono cell-service">{{ line.service_no || line.line_code || '—' }}</td>
                  <td class="cell-route">
                    <span>{{ line.start_station || '—' }}</span>
                    <span class="route-arrow">→</span>
                    <span>{{ line.end_station || '—' }}</span>
                  </td>
                  <td class="num cell-count">{{ stationCount(line) }}</td>
                  <td class="mono cell-time">{{ firstLast(line) }}</td>
                  <td class="ta-r cell-status" :class="{ 'is-stopped': !isRunning(line) }">
                    {{ statusText(line.status) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <footer class="line-pager">
            <span class="tiny num">{{ rangeLabel }}</span>
            <div class="pager-actions">
              <button class="btn-link btn-link--muted" type="button" :disabled="page <= 1" @click="page -= 1">
                ← 上一页
              </button>
              <button class="btn-link" type="button" :disabled="page >= pageCount" @click="page += 1">
                下一页 →
              </button>
            </div>
          </footer>
        </template>
      </div>

      <LineDetailPanel
        v-if="selectedLine"
        :line="selectedLine"
        :stations="selectedStations"
        :loading="selectionLoading"
        :error="stationError"
        :busy="deleting || lineForm.submitting"
        @close="closeSelection"
        @edit="openEdit"
        @delete="deleteOpen = true"
        @create="openCreate"
        @manage-stations="openStations"
        @retry="selectLine(selectedLine)"
      />
    </div>

    <LineFormSheet
      v-if="lineForm.open"
      :mode="lineForm.mode"
      :line="lineForm.line"
      :submitting="lineForm.submitting"
      :error="lineForm.error"
      @close="closeLineForm"
      @submit="submitLineForm"
    />

    <StationManageSheet
      v-if="stationSheetOpen && selectedLine"
      :line="selectedLine"
      @close="stationSheetOpen = false"
      @changed="refreshSelectedStations"
    />

    <AdminConfirm
      v-if="deleteOpen && selectedLine"
      title="删除线路？"
      :message="`将删除 ${lineName(selectedLine)} 及其站点关联，操作不可撤销。`"
      confirm-text="删除线路"
      :busy="deleting"
      @cancel="deleteOpen = false"
      @confirm="confirmDelete"
    />

    <AdminFeedback :feedback="feedback" />
  </section>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { getApiHealth } from '@/api/health'
import { getApiErrorMessage, unwrapData } from '@/api/response'
import { useAdminFeedback } from '@/modules/admin/composables/useAdminFeedback'
import { useAdminLines } from '@/modules/admin/composables/useAdminLines'
import AdminConfirm from './AdminConfirm.vue'
import AdminFeedback from './AdminFeedback.vue'
import LineDetailPanel from './LineDetailPanel.vue'
import LineFormSheet from './LineFormSheet.vue'
import StationManageSheet from './StationManageSheet.vue'

const emit = defineEmits(['data-changed'])

const {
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
  resetFilters
} = useAdminLines()

const { feedback, notify, notifyError } = useAdminFeedback()

const diagnosing = ref(false)
const deleting = ref(false)
const deleteOpen = ref(false)
const stationSheetOpen = ref(false)
const lineForm = reactive({
  open: false,
  mode: 'create',
  line: null,
  submitting: false,
  error: ''
})

const isSelected = (line) => String(selectedLine.value?.line_id) === String(line.line_id)
const lineName = (line) => line?.line_name || `Line ${line?.line_code || line?.line_id || '—'}`
const stationCount = (line) => {
  const count = Number(line?.total_stations)
  return Number.isFinite(count) && count > 0 ? String(count) : '—'
}
const isRunning = (line) => ['running', 'active'].includes(String(line?.status || '').toLowerCase())
const statusText = (status) => (['running', 'active'].includes(String(status || '').toLowerCase())
  ? '运营中'
  : '已停运')
const firstLast = (line) => {
  const first = line?.first_departure_time ? String(line.first_departure_time).slice(0, 5) : ''
  const last = line?.last_departure_time ? String(line.last_departure_time).slice(0, 5) : ''
  return first && last ? `${first}–${last}` : (first || last || '—')
}

function refresh() {
  loadLines({ selectFirst: !selectedLine.value, preserveSelection: true })
}

function openCreate() {
  lineForm.mode = 'create'
  lineForm.line = null
  lineForm.error = ''
  lineForm.open = true
}

function openEdit() {
  lineForm.mode = 'edit'
  lineForm.line = { ...(selectedLine.value || {}) }
  lineForm.error = ''
  lineForm.open = true
}

function closeLineForm() {
  if (lineForm.submitting) return
  lineForm.open = false
}

async function submitLineForm(payload) {
  lineForm.submitting = true
  lineForm.error = ''
  try {
    if (lineForm.mode === 'create') {
      await createLineRecord(payload)
      notify('线路已创建')
    } else {
      await updateLineRecord(selectedLine.value.line_id, payload)
      notify('线路已更新')
    }
    lineForm.open = false
    emit('data-changed')
  } catch (submitError) {
    lineForm.error = getApiErrorMessage(submitError, '保存线路失败')
  } finally {
    lineForm.submitting = false
  }
}

async function confirmDelete() {
  if (!selectedLine.value) return
  deleting.value = true
  try {
    await deleteLineRecord(selectedLine.value.line_id)
    deleteOpen.value = false
    notify('线路已删除')
    emit('data-changed')
  } catch (deleteError) {
    notifyError(deleteError, '删除线路失败')
    deleteOpen.value = false
  } finally {
    deleting.value = false
  }
}

function openStations() {
  if (selectedLine.value) stationSheetOpen.value = true
}

async function runDiagnostic() {
  diagnosing.value = true
  try {
    const response = await getApiHealth()
    const data = unwrapData(response, {}) || {}
    const label = [data.status, data.version].filter(Boolean).join(' · ') || 'ok'
    notify(`健康检查通过 · ${label}`, 'ok')
  } catch (diagnosticError) {
    notify(`健康检查失败 · ${getApiErrorMessage(diagnosticError, '服务不可用')}`, 'error')
  } finally {
    diagnosing.value = false
  }
}
</script>

<style scoped>
.line-page {
  min-width: 0;
}

.line-workspace {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 24px;
  margin-top: 22px;
  align-items: stretch;
}

.line-workspace.has-detail {
  grid-template-columns: minmax(0, 1fr) 424px;
}

.line-left {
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
  grid-template-columns: minmax(0, 0.95fr) minmax(0, 1fr) minmax(0, 1.1fr) auto;
  gap: 24px;
  align-items: end;
  margin-top: 20px;
}

.filter-reset {
  height: 36px;
  padding: 0 16px;
  margin-bottom: 1px;
}

.line-table-shell {
  margin-top: 22px;
  min-width: 0;
}

.line-table {
  table-layout: fixed;
}

.line-table th {
  padding-bottom: 10px;
}

.line-table th:nth-child(1) {
  width: 24%;
}

.line-table th:nth-child(2) {
  width: 11%;
}

.line-table th:nth-child(3) {
  width: 34%;
}

.line-table th:nth-child(4) {
  width: 9%;
}

.line-table th:nth-child(5) {
  width: 15%;
}

.line-table th:nth-child(6) {
  width: 7%;
}

.line-table td {
  padding-top: 12px;
  padding-bottom: 12px;
}

.line-table tbody td:first-child {
  border-left: 2px solid transparent;
  padding-left: 12px;
}

.line-table tbody tr.is-active {
  background: var(--paper-deep);
}

.line-table tbody tr.is-active td:first-child {
  border-left-color: var(--ink);
}

.line-table tbody tr.is-active .cell-line {
  font-weight: 700;
}

.cell-line {
  overflow: hidden;
  color: var(--ink);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-service {
  font-size: 10.5px;
  color: var(--ink-soft);
}

.cell-route {
  overflow: hidden;
  color: var(--ink-soft);
  font-size: 10.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.route-arrow {
  margin: 0 5px;
  color: var(--muted);
}

.cell-count {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-soft);
}

.cell-time {
  font-size: 9.5px;
  color: var(--muted);
}

.cell-status {
  font-size: 9.5px;
  color: var(--ink);
  white-space: nowrap;
}

.cell-status.is-stopped {
  color: var(--muted);
}

.ta-r {
  text-align: right;
}

.skeleton-bar {
  display: block;
  height: 10px;
}

.line-pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding-top: 18px;
  margin-top: 4px;
  border-top: 1px solid var(--line);
}

.pager-actions {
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

@media (max-width: 1180px) {
  .line-workspace.has-detail {
    grid-template-columns: minmax(0, 1fr) 360px;
  }

  .filter-grid {
    gap: 16px;
  }
}

@media (max-width: 1024px) {
  .line-workspace.has-detail {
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

  .line-table th:nth-child(5),
  .line-table td:nth-child(5) {
    display: none;
  }
}
</style>
