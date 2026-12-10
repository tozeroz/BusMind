<!--
  文件：src/modules/admin/components/VehicleFormSheet.vue
  用途：新增 / 编辑车辆的纸面侧栏表单。
  存放内容：车辆编号、所属线路、状态、坐标、客载、速度、延误与数据来源。
  实现功能：按 VehicleCreateRequest / VehicleUpdateRequest 字段提交 createVehicle / updateVehicle。
-->
<template>
  <AdminSheet
    :title="mode === 'create' ? '新增车辆' : '编辑车辆'"
    eyebrow="车辆表单 / VEHICLE"
    width="520px"
    @close="$emit('close')"
  >
    <form id="admin-vehicle-form" class="stack form" @submit.prevent="submit">
      <div v-if="localError || error" class="error-box">
        <span class="mono">VALIDATION</span>
        <span>{{ localError || error }}</span>
      </div>

      <div v-if="mode === 'edit'" class="vehicle-identity">
        <p class="label">当前车辆</p>
        <p class="vehicle-identity__name">{{ vehicle?.vehicle_code || `Vehicle ${vehicle?.vehicle_id}` }}</p>
        <p class="tiny">所属线路 {{ vehicle?.line_name || vehicle?.service_no || vehicle?.line_id || '—' }} · 线路不可在此修改</p>
      </div>

      <div class="form-grid">
        <label v-if="mode === 'create'" class="field">
          <span class="field__label">车辆编号 <em>vehicle_code</em></span>
          <input v-model="form.vehicle_code" type="text" maxlength="30" placeholder="V101" />
        </label>

        <label class="field" :class="{ 'span-2': mode === 'edit' }">
          <span class="field__label">所属线路 <em>line_id</em></span>
          <select v-model="form.line_id" :disabled="mode === 'edit'">
            <option value="">请选择线路</option>
            <option v-for="line in lines" :key="line.line_id" :value="line.line_id">
              {{ line.line_name || line.line_code }} · {{ line.line_code || line.line_id }}
            </option>
          </select>
        </label>

        <label class="field">
          <span class="field__label">运行状态 <em>status</em></span>
          <select v-model="form.status">
            <option value="normal">正常</option>
            <option value="delayed">延误</option>
            <option value="offline">离线</option>
          </select>
        </label>

        <label class="field">
          <span class="field__label">数据来源 <em>data_status</em></span>
          <select v-model="form.data_status">
            <option value="estimated">estimated</option>
            <option value="realtime">realtime</option>
          </select>
        </label>

        <label class="field">
          <span class="field__label">纬度 <em>current_latitude</em></span>
          <input v-model="form.current_latitude" type="number" step="0.000001" placeholder="1.4295" />
        </label>

        <label class="field">
          <span class="field__label">经度 <em>current_longitude</em></span>
          <input v-model="form.current_longitude" type="number" step="0.000001" placeholder="103.8351" />
        </label>

        <label class="field">
          <span class="field__label">车载人数 <em>onboard_count</em></span>
          <input v-model="form.onboard_count" type="number" min="0" step="1" placeholder="0" />
        </label>

        <label class="field">
          <span class="field__label">载客容量 <em>capacity</em></span>
          <input v-model="form.capacity" type="number" min="1" step="1" placeholder="60" />
        </label>

        <label class="field">
          <span class="field__label">速度 / km/h <em>speed_kmh</em></span>
          <input v-model="form.speed_kmh" type="number" min="0" step="1" placeholder="24" />
        </label>

        <label class="field">
          <span class="field__label">延误 / min <em>delay_minutes</em></span>
          <input v-model="form.delay_minutes" type="number" min="0" step="1" placeholder="0" />
        </label>

        <label class="field span-2">
          <span class="field__label">当前位置描述 <em>current_position_text</em></span>
          <input v-model="form.current_position_text" type="text" maxlength="200" placeholder="Yishun Int → Khatib Stn" />
        </label>
      </div>

      <p class="tiny form-note">
        编辑模式只提交车辆运行状态字段；车辆编号与所属线路创建后不可修改。状态写入也可在右侧「模拟状态」中快速完成。
      </p>
    </form>

    <template #footer>
      <button class="btn" type="button" :disabled="submitting" @click="$emit('close')">取消</button>
      <button class="btn btn--primary" type="submit" form="admin-vehicle-form" :disabled="submitting">
        {{ submitting ? '保存中…' : mode === 'create' ? '创建车辆' : '保存修改' }}
      </button>
    </template>
  </AdminSheet>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import AdminSheet from './AdminSheet.vue'

const props = defineProps({
  mode: { type: String, default: 'create' },
  vehicle: { type: Object, default: null },
  lines: { type: Array, default: () => [] },
  submitting: { type: Boolean, default: false },
  error: { type: String, default: '' }
})

const emit = defineEmits(['submit', 'close'])
const localError = ref('')
const form = reactive({
  vehicle_code: '',
  line_id: '',
  status: 'normal',
  data_status: 'estimated',
  current_latitude: '',
  current_longitude: '',
  onboard_count: '',
  capacity: '',
  speed_kmh: '',
  delay_minutes: '',
  current_position_text: ''
})

function reset() {
  const vehicle = props.vehicle || {}
  form.vehicle_code = vehicle.vehicle_code || ''
  form.line_id = vehicle.line_id ?? ''
  form.status = vehicle.status || 'normal'
  form.data_status = vehicle.data_status || 'estimated'
  form.current_latitude = vehicle.current_latitude ?? vehicle.latitude ?? ''
  form.current_longitude = vehicle.current_longitude ?? vehicle.longitude ?? ''
  form.onboard_count = vehicle.onboard_count ?? ''
  form.capacity = vehicle.capacity ?? ''
  form.speed_kmh = vehicle.speed_kmh ?? vehicle.speed_kph ?? vehicle.speed ?? ''
  form.delay_minutes = vehicle.delay_minutes ?? ''
  form.current_position_text = vehicle.current_position_text || ''
  localError.value = ''
}

watch(() => [props.mode, props.vehicle], reset, { immediate: true })

function nullableNumber(value, label) {
  if (value === '' || value === null || value === undefined) return null
  const number = Number(value)
  if (!Number.isFinite(number)) throw new Error(`${label}必须是数字`)
  return number
}

function requiredNumber(value, label, minimum) {
  const number = Number(value)
  if (!Number.isFinite(number) || number < minimum) {
    throw new Error(`${label}必须是不小于 ${minimum} 的数字`)
  }
  return number
}

function submit() {
  localError.value = ''
  try {
    const lineId = Number(form.line_id)
    if (!Number.isFinite(lineId) || lineId <= 0) {
      localError.value = '请选择所属线路'
      return
    }
    const latitude = nullableNumber(form.current_latitude, '纬度')
    const longitude = nullableNumber(form.current_longitude, '经度')
    if (latitude !== null && (latitude < -90 || latitude > 90)) {
      localError.value = '纬度必须在 -90 到 90 之间'
      return
    }
    if (longitude !== null && (longitude < -180 || longitude > 180)) {
      localError.value = '经度必须在 -180 到 180 之间'
      return
    }
    const onboard = requiredNumber(form.onboard_count === '' ? 0 : form.onboard_count, '车载人数', 0)
    const capacity = requiredNumber(form.capacity === '' ? 60 : form.capacity, '载客容量', 1)
    const speed = requiredNumber(form.speed_kmh === '' ? 0 : form.speed_kmh, '速度', 0)
    const delay = requiredNumber(form.delay_minutes === '' ? 0 : form.delay_minutes, '延误', 0)
    const base = {
      current_latitude: latitude,
      latitude,
      current_longitude: longitude,
      longitude,
      status: form.status,
      operation_status: form.status,
      onboard_count: onboard,
      capacity,
      speed_kmh: speed,
      speed_kph: speed,
      delay_minutes: delay,
      data_status: form.data_status,
      current_position_text: form.current_position_text.trim() || null
    }
    if (props.mode === 'create') {
      emit('submit', {
        ...base,
        vehicle_code: form.vehicle_code.trim() || null,
        line_id: lineId
      })
      return
    }
    emit('submit', base)
  } catch (validationError) {
    localError.value = validationError.message
  }
}
</script>

<style scoped>
.form {
  gap: 22px;
}

.vehicle-identity {
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
}

.vehicle-identity__name {
  margin-top: 6px;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.6px;
}

.vehicle-identity .tiny {
  margin-top: 4px;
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

@media (max-width: 560px) {
  .form-grid {
    grid-template-columns: 1fr;
  }

  .span-2 {
    grid-column: auto;
  }
}
</style>
