<!--
  文件：src/modules/profile/components/FavoriteLinesCard.vue
  用途：展示个人中心的收藏线路。
  存放内容：收藏线路列表、取消收藏操作，以及无收藏时的空态引导。
  实现功能：保留取消收藏接口调用，并在空数据时保留模块标题与下一步动作。
-->
<template>
  <section class="profile-favourites" aria-labelledby="profile-favourites-title">
    <div class="section-head">
      <span id="profile-favourites-title" class="label">收藏线路 / FAVOURITES</span>
      <span v-if="favorites.length" class="mono num profile-favourites__count">{{ paddedCount }}</span>
    </div>

    <div v-if="favorites.length" class="favorites-list">
      <article v-for="(item, index) in favorites" :key="item.favorite_id || index" class="favorite-row">
        <span class="favorite-row__index mono num">{{ pad(index + 1) }}</span>
        <div class="favorite-row__body">
          <p class="favorite-row__name">{{ favoriteName(item) }}</p>
          <p class="favorite-row__meta mono">线路 ID {{ item.target_id }} · {{ favoriteType(item.favorite_type) }} · 收藏于 {{ formatDate(item.created_at) }}</p>
        </div>
        <button
          class="btn-link btn-link--muted favorite-row__remove"
          type="button"
          :aria-label="`取消收藏 ${favoriteName(item)}`"
          @click="$emit('remove', item.favorite_id)"
        >
          取消收藏
        </button>
      </article>
    </div>

    <div v-else class="favorites-empty">
      <p class="favorites-empty__title">暂无收藏线路</p>
      <p class="favorites-empty__text">在首页地图中选择线路，点击「收藏」即可保存。</p>
      <RouterLink class="btn-link favorites-empty__action" to="/home">去首页选择 →</RouterLink>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  favorites: { type: Array, default: () => [] }
})
defineEmits(['remove'])

const pad = (value) => String(value).padStart(2, '0')
const paddedCount = computed(() => pad(props.favorites.length))

const favoriteName = (item) => item.target_name || `线路 ${item.target_id}`
const favoriteType = (value) => ['route', 'line'].includes(value) ? '公交线路' : (value || '收藏')

const formatDate = (value) => {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
</script>

<style scoped>
.profile-favourites {
  display: block;
  min-width: 0;
}

.profile-favourites__count {
  font-size: 9px;
  color: var(--muted-2);
}

.favorites-list {
  display: grid;
  gap: 0;
  margin-top: 14px;
  max-height: 236px;
  overflow-y: auto;
  border: 1px solid var(--line);
  background: var(--card);
}

.favorite-row {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: baseline;
  padding: 15px 18px;
  border-bottom: 1px solid var(--line-soft);
}

.favorite-row:last-child {
  border-bottom: 0;
}

.favorite-row__index {
  font-size: 9px;
  color: var(--muted-2);
}

.favorite-row__body {
  min-width: 0;
}

.favorite-row__name {
  overflow: hidden;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: -0.2px;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.favorite-row__meta {
  margin-top: 4px;
  overflow: hidden;
  font-size: 8.5px;
  letter-spacing: 0.2px;
  color: var(--muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.favorite-row__remove {
  font-size: 10px;
  white-space: nowrap;
}

.favorites-empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  min-height: 168px;
  margin-top: 14px;
  padding: 32px 24px;
  border: 1px solid var(--line);
  background: var(--card);
}

.favorites-empty__title {
  font-size: 13px;
  color: var(--muted);
}

.favorites-empty__text {
  margin-top: 7px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--muted);
}

.favorites-empty__action {
  margin-top: 20px;
  font-size: 11px;
}

@media (max-width: 960px) {
  .favorites-list {
    max-height: none;
  }
}
</style>
