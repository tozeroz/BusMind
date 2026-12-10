<!--
  文件：src/modules/profile/components/QueryHistoryCard.vue
  用途：展示个人中心的查询历史。
  存放内容：最近查询的时间、描述、查看入口，以及无记录时的空态引导。
  实现功能：保留查询历史数据展示，支持展开全部记录与查看单条摘要。
-->
<template>
  <section class="profile-history" aria-labelledby="profile-history-title">
    <div class="section-head">
      <span id="profile-history-title" class="label">查询历史 / HISTORY</span>
      <button
        v-if="histories.length"
        class="btn-link btn-link--muted history-all"
        type="button"
        :aria-expanded="showAll"
        @click="toggleAll"
      >
        {{ showAll ? '收起 →' : '全部 →' }}
      </button>
    </div>

    <div v-if="histories.length" class="history-list" :class="{ 'history-list--expanded': showAll }">
      <template v-for="(item, index) in visibleHistories" :key="item.history_id || index">
        <div class="history-row">
          <time class="history-time mono num" :datetime="item.created_at || undefined">{{ formatTime(item.created_at) }}</time>
          <p class="history-desc">{{ historyText(item) }}</p>
          <button
            class="btn-link history-view"
            type="button"
            :aria-expanded="expandedKey === rowKey(item, index)"
            @click="toggleDetail(item, index)"
          >
            {{ expandedKey === rowKey(item, index) ? '收起 →' : '查看 →' }}
          </button>
        </div>
        <p v-if="expandedKey === rowKey(item, index)" class="history-detail">{{ historyDetail(item) }}</p>
      </template>
    </div>

    <div v-else class="history-empty">
      <p class="history-empty__title">暂无查询记录</p>
      <p class="history-empty__text">查询路线、站点或客流后会自动记录。</p>
      <RouterLink class="btn-link history-empty__action" to="/home">去查询路线 →</RouterLink>
    </div>

    <p class="history-foot">仅保留最近 50 条 · 可在设置中关闭记录</p>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  histories: { type: Array, default: () => [] }
})

const showAll = ref(false)
const expandedKey = ref('')

const visibleHistories = computed(() => showAll.value ? props.histories : props.histories.slice(0, 3))

const rowKey = (item, index) => item.history_id || `local-${index}`

const typeLabels = {
  route_selection: '实际选择',
  route_recommendation: '路线推荐',
  route_search: '路线检索',
  station_search: '到站查询',
  passenger_flow: '客流趋势',
  ai_travel: 'AI 出行助手',
  ai_chat: 'AI 出行助手'
}

const queryTypeLabel = (value) => typeLabels[value] || '出行查询'

const parseRouteNames = (item) => {
  try {
    const route = JSON.parse(item.query_content || '{}')
    return Array.isArray(route.line_names) ? route.line_names.join(' → ') : ''
  } catch {
    return ''
  }
}

const historyText = (item) => {
  const type = queryTypeLabel(item.query_type)
  if (item.origin_name && item.destination_name) {
    return `${item.origin_name} → ${item.destination_name} · ${type}`
  }
  if (item.origin_name) return `${item.origin_name} · ${type}`
  if (item.query_type === 'route_selection') {
    const lines = parseRouteNames(item)
    return `${lines || '已选路线'} · ${type}`
  }
  return item.query_title || item.result_summary || type
}

const historyDetail = (item) => {
  if (item.query_type === 'route_selection') {
    const lines = parseRouteNames(item)
    return lines ? `实际选择：${lines}` : '已选择路线，详情暂不可用。'
  }
  return item.result_summary || item.query_content || '本次查询暂无更多详情。'
}

const formatTime = (value) => {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

function toggleAll() {
  showAll.value = !showAll.value
  expandedKey.value = ''
}

function toggleDetail(item, index) {
  const key = rowKey(item, index)
  expandedKey.value = expandedKey.value === key ? '' : key
}
</script>

<style scoped>
.profile-history {
  display: block;
  min-width: 0;
}

.history-all {
  font-size: 10px;
  color: var(--muted);
}

.history-list {
  margin-top: 14px;
}

.history-list--expanded {
  max-height: 280px;
  overflow-y: auto;
}

.profile-history :deep(.history-row) {
  grid-template-columns: 52px minmax(0, 1fr) auto;
  gap: 10px;
  align-items: baseline;
  padding: 11px 0;
}

.history-row:first-child {
  margin-top: 0;
}

.history-time {
  font-size: 9px;
  letter-spacing: 0.2px;
  color: var(--muted);
}

.history-desc {
  overflow: hidden;
  font-size: 12px;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.history-view {
  font-size: 10px;
  white-space: nowrap;
}

.history-detail {
  margin: 0 0 10px 52px;
  padding: 8px 10px;
  border-left: 1px solid var(--line-strong);
  font-size: 10px;
  line-height: 1.6;
  color: var(--muted);
  overflow-wrap: anywhere;
}

.history-empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  margin-top: 14px;
  padding: 22px 0 0;
}

.history-empty__title {
  font-size: 13px;
  color: var(--muted);
}

.history-empty__text {
  margin-top: 7px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--muted);
}

.history-empty__action {
  margin-top: 16px;
  font-size: 10.5px;
}

.history-foot {
  margin-top: 18px;
  font-size: 9.5px;
  color: var(--muted);
}
</style>
