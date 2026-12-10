<!--
  文件：src/modules/admin/components/StationFormSheet.vue
  用途：站点资料的新建 / 编辑 / 删除入口。
  存放内容：站点名称、编码、经纬度、地址与状态。
  实现功能：校验后交给父组件调用 createStation / updateStation / deleteStation。
-->
<template>
  <AdminSheet
    :title="mode === 'create' ? '新建站点' : '编辑站点'"
    eyebrow="站点资料 / STATION"
    width="460px"
    @close="$emit('close')"
  >
    <form id="admin-station-form" class="stack form" @submit.prevent="submit">
      <div v-if="localError || error" class="error-box">
        <span class="mono">VALIDATION</span>
        <span>{{ localError || error }}</span>
      </div>

      <label class="field">
        <span class="field__label">站点名称 <em>station_name</em></span>
        <input v-model="form.station_name" type="text" maxlength="100" placeholder="Yishun Int" />
      </label>

      <label class="field">
        <span class="field__label">站点编码 <em>station_code</em></span>
        <input v-model="form.station_code" type="text" maxlength="30" placeholder="75009" />
      </label>

      <div class="form-grid">
        <label class="field">
          <span class="field__label">纬度 <em>latitude</em></span>
          <input v-model="form.latitude" type="number" step="0.000001" placeholder="1.4295" />
        </label>
        <label class="field">
          <span class="field__label">经度 <em>longitude</em></span>
          <input v-model="form.longitude" type="number" step="0.000001" placeholder="103.8351" />
        </label>
      </div>

      <label class="field">
        <span class="field__label">地址 / 道路 <em>address</em></span>
        <input v-model="form.address" type="text" maxlength="200" placeholder="Yishun Ave 2" />
      </label>

      <label class="field">
        <span class="field__label">状态 <em>status</em></span>
        <select v-model="form.status">
          <option value="active">启用</option>
          <option value="inactive">停用</option>
        </select>
      </label>

      <p v-if="mode === 'edit'" class="tiny">
        修改经纬度会同步修正该站点在地图上的位置；删除站点将影响所有引用它的线路。
      </p>
    </form>

    <template #footer>
      <button
        v-if="mode === 'edit'"
        class="btn"
        type="button"
        :disabled="submitting"
        @click="$emit('delete')"
      >
        删除站点
      </button>
      <span class="grow"></span>
      <button class="btn" type="button" :disabled="submitting" @click="$emit('close')">取消</button>
      <button class="btn btn--primary" type="submit" form="admin-station-form" :disabled="submitting">
        {{ submitting ? '保存中…' : mode === 'create' ? '创建站点' : '保存站点' }}
      </button>
    </template>
  </AdminSheet>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import AdminSheet from './AdminSheet.vue'

const props = defineProps({
  mode: { type: String, default: 'create' },
  station: { type: Object, default: null },
  submitting: { type: Boolean, default: false },
  error: { type: String, default: '' }
})

const emit = defineEmits(['submit', 'delete', 'close'])
const localError = ref('')
const form = reactive({
  station_name: '',
  station_code: '',
  latitude: '',
  longitude: '',
  address: '',
  status: 'active'
})

function reset() {
  const station = props.station || {}
  form.station_name = station.station_name || ''
  form.station_code = station.station_code || station.bus_stop_code || ''
  form.latitude = station.latitude ?? ''
  form.longitude = station.longitude ?? ''
  form.address = station.address || station.road_name || ''
  form.status = station.status || 'active'
  localError.value = ''
}

watch(() => [props.mode, props.station], reset, { immediate: true })

function submit() {
  localError.value = ''
  const name = form.station_name.trim()
  if (!name) {
    localError.value = '请填写站点名称'
    return
  }
  const latitude = Number(form.latitude)
  const longitude = Number(form.longitude)
  if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90) {
    localError.value = '纬度必须是 -90 到 90 之间的数字'
    return
  }
  if (!Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
    localError.value = '经度必须是 -180 到 180 之间的数字'
    return
  }
  const payload = {
    station_name: name,
    station_code: form.station_code.trim() || null,
    latitude,
    longitude,
    address: form.address.trim() || null,
    status: form.status
  }
  emit('submit', payload)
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
</style>
