<!--
  文件：src/modules/admin/components/LineFormSheet.vue
  用途：新增 / 编辑公交线路的纸面侧栏表单。
  存放内容：线路名称、编号/服务号、运营商、方向、起终点、站数、距离、首末班、间隔与状态。
  实现功能：校验字段后向父组件提交 createLine / updateLine 所需的 payload。
-->
<template>
  <AdminSheet
    :title="mode === 'create' ? '新增线路' : '编辑线路'"
    eyebrow="线路表单 / LINE"
    width="540px"
    @close="$emit('close')"
  >
    <form id="admin-line-form" class="stack form" @submit.prevent="submit">
      <div v-if="localError || error" class="error-box">
        <span class="mono">VALIDATION</span>
        <span>{{ localError || error }}</span>
      </div>

      <div class="form-grid">
        <label class="field span-2">
          <span class="field__label">线路名称 <em>line_name</em></span>
          <input v-model="form.line_name" type="text" maxlength="100" placeholder="Line 169" />
        </label>

        <label class="field" :class="{ 'is-error': codeError }">
          <span class="field__label">线路编号 / 服务号 <em>line_code</em></span>
          <input
            v-model="form.line_code"
            type="text"
            maxlength="30"
            placeholder="169"
            :disabled="mode === 'edit'"
          />
        </label>

        <label class="field">
          <span class="field__label">运营商 <em>operator</em></span>
          <input v-model="form.operator" type="text" maxlength="40" placeholder="SMRT" />
        </label>

        <label class="field">
          <span class="field__label">方向 <em>direction</em></span>
          <select v-model.number="form.direction">
            <option :value="1">方向 1</option>
            <option :value="2">方向 2</option>
          </select>
        </label>

        <label class="field">
          <span class="field__label">状态 <em>status</em></span>
          <select v-model="form.status">
            <option value="running">运营中</option>
            <option value="suspended">暂停</option>
            <option value="offline">已停运</option>
          </select>
        </label>

        <label class="field">
          <span class="field__label">起点站 <em>start_station</em></span>
          <input v-model="form.start_station" type="text" maxlength="100" placeholder="Yishun Int" />
        </label>

        <label class="field">
          <span class="field__label">终点站 <em>end_station</em></span>
          <input v-model="form.end_station" type="text" maxlength="100" placeholder="Woodlands Int" />
        </label>

        <label class="field">
          <span class="field__label">总站数 <em>total_stations</em></span>
          <input v-model="form.total_stations" type="number" min="0" step="1" placeholder="48" />
        </label>

        <label class="field">
          <span class="field__label">距离 / km <em>distance_km</em></span>
          <input v-model="form.distance_km" type="number" min="0" step="0.1" placeholder="21.4" />
        </label>

        <label class="field">
          <span class="field__label">首班 <em>first_departure_time</em></span>
          <input v-model="form.first_departure_time" type="text" maxlength="10" placeholder="05:30" />
        </label>

        <label class="field">
          <span class="field__label">末班 <em>last_departure_time</em></span>
          <input v-model="form.last_departure_time" type="text" maxlength="10" placeholder="23:45" />
        </label>

        <label class="field">
          <span class="field__label">发车间隔 / min <em>interval_minutes</em></span>
          <input v-model="form.interval_minutes" type="number" min="0" step="1" placeholder="8" />
        </label>
      </div>

      <p class="tiny form-note">
        线路编号创建后不可修改；服务号与线路编号使用同一值。字段名与后端
        <span class="mono">POST /lines</span> / <span class="mono">PATCH /lines/{id}</span> 保持一致。
      </p>
    </form>

    <template #footer>
      <button class="btn" type="button" :disabled="submitting" @click="$emit('close')">取消</button>
      <button class="btn btn--primary" type="submit" form="admin-line-form" :disabled="submitting">
        {{ submitting ? '保存中…' : mode === 'create' ? '创建线路' : '保存修改' }}
      </button>
    </template>
  </AdminSheet>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import AdminSheet from './AdminSheet.vue'

const props = defineProps({
  mode: { type: String, default: 'create' },
  line: { type: Object, default: null },
  submitting: { type: Boolean, default: false },
  error: { type: String, default: '' }
})

const emit = defineEmits(['submit', 'close'])

const localError = ref('')
const codeError = ref(false)
const form = reactive({
  line_name: '',
  line_code: '',
  operator: '',
  direction: 1,
  status: 'running',
  start_station: '',
  end_station: '',
  total_stations: '',
  distance_km: '',
  first_departure_time: '',
  last_departure_time: '',
  interval_minutes: ''
})

function reset() {
  const line = props.line || {}
  form.line_name = line.line_name || ''
  form.line_code = line.line_code || line.service_no || ''
  form.operator = line.operator || ''
  form.direction = Number(line.direction) === 2 ? 2 : 1
  form.status = line.status === 'active' ? 'running' : (line.status || 'running')
  form.start_station = line.start_station || ''
  form.end_station = line.end_station || ''
  form.total_stations = line.total_stations ?? ''
  form.distance_km = line.distance_km ?? line.route_distance_km ?? ''
  form.first_departure_time = line.first_departure_time || ''
  form.last_departure_time = line.last_departure_time || ''
  form.interval_minutes = line.interval_minutes ?? ''
  localError.value = ''
  codeError.value = false
}

watch(() => [props.mode, props.line], reset, { immediate: true })

function optionalNumber(value, label, integer = false) {
  if (value === '' || value === null || value === undefined) return null
  const number = Number(value)
  if (!Number.isFinite(number) || number < 0) {
    throw new Error(`${label}必须是大于等于 0 的数字`)
  }
  return integer ? Math.round(number) : number
}

function submit() {
  localError.value = ''
  codeError.value = false
  const name = form.line_name.trim()
  const code = form.line_code.trim()
  if (!name) {
    localError.value = '请填写线路名称'
    return
  }
  if (props.mode === 'create' && !code) {
    codeError.value = true
    localError.value = '请填写线路编号 / 服务号'
    return
  }
  try {
    const payload = {
      line_name: name,
      operator: form.operator.trim() || null,
      direction: form.direction === 2 ? 2 : 1,
      status: form.status,
      start_station: form.start_station.trim(),
      end_station: form.end_station.trim(),
      total_stations: optionalNumber(form.total_stations, '总站数', true) ?? 0,
      distance_km: optionalNumber(form.distance_km, '距离') ?? 0,
      first_departure_time: form.first_departure_time.trim() || null,
      last_departure_time: form.last_departure_time.trim() || null,
      interval_minutes: optionalNumber(form.interval_minutes, '发车间隔', true) ?? 10
    }
    if (props.mode === 'create') {
      payload.line_code = code
      payload.service_no = code
    }
    emit('submit', payload)
  } catch (validationError) {
    localError.value = validationError.message
  }
}
</script>

<style scoped>
.form {
  gap: 22px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px 18px;
}

.span-2 {
  grid-column: 1 / -1;
}

.form-note {
  padding-top: 4px;
  border-top: 1px solid var(--line);
  line-height: 1.7;
}

.form-note .mono {
  color: var(--ink);
}

@media (max-width: 560px) {
  .form-grid {
    grid-template-columns: 1fr;
  }

  .span-2 {
    grid-column: auto;
  }
}
</style>
