<!--
  文件：src/modules/profile/components/ProfilePage.vue
  用途：编排个人中心业务模块的完整页面。
  存放内容：左侧身份列、概览、偏好权重、收藏与查询历史，以及加载 / 401 / 空数据状态。
  实现功能：按设计稿还原个人中心排布，同时保持数据逻辑与展示组件分离。
-->
<template>
  <div class="profile-page profile-view">
    <aside class="profile-side">
      <template v-if="loading || authExpired">
        <div class="profile-side__skeleton" aria-hidden="true">
          <h1 class="profile-side__title">个人中心</h1>
          <p class="mono profile-side__kicker">PROFILE / ACCOUNT</p>

          <div class="profile-identity profile-identity--skeleton">
            <span class="skeleton profile-avatar"></span>
            <div class="profile-sk-lines">
              <span class="skeleton profile-sk-name"></span>
              <span class="skeleton profile-sk-meta"></span>
              <span class="skeleton profile-sk-meta profile-sk-meta--short"></span>
            </div>
          </div>

          <div class="profile-sk-actions">
            <span class="skeleton profile-sk-button"></span>
            <span class="skeleton profile-sk-text"></span>
          </div>

          <div class="profile-account profile-account--skeleton">
            <span class="skeleton profile-sk-label"></span>
            <div class="profile-account__rows">
              <div v-for="row in 5" :key="row">
                <span class="skeleton profile-sk-row-label"></span>
                <span class="skeleton profile-sk-row-value"></span>
              </div>
            </div>
            <span class="skeleton profile-sk-note"></span>
          </div>

          <div class="profile-how">
            <span class="skeleton profile-sk-label"></span>
            <div class="profile-how__lines">
              <span v-for="line in 4" :key="line" class="skeleton profile-sk-line"></span>
            </div>
          </div>
        </div>
      </template>

      <template v-else>
        <ProfileHero
          :display-name="displayName"
          :avatar-text="avatarText"
          :role-text="roleText"
          :email="user.email"
          :editing="editing"
          :saving="saving"
          :form="profileForm"
          @edit="editing = true"
          @cancel="cancelEdit"
          @save="saveProfile"
          @logout="logout"
        />

        <ProfileAccountCard :user="user" :form="profileForm" />

        <section class="profile-how" aria-labelledby="profile-how-title">
          <p id="profile-how-title" class="label">权重如何生效 / HOW IT WORKS</p>
          <div class="profile-how__lines">
            <p>时间权重越高，推荐越偏向总耗时更短的方案。</p>
            <p>舒适权重综合拥挤度与换乘次数，适合带行李出行。</p>
            <p>可靠权重参考历史准点率，雨天与高峰时段更明显。</p>
            <p>修改后立即重排首页路线，不需要重新查询。</p>
          </div>
        </section>
      </template>

      <p class="profile-source mono">数据来源：账号资料 · 偏好设置 · 收藏 · 查询历史</p>
    </aside>

    <section class="profile-main">
      <template v-if="loading">
        <div class="profile-loading-state" aria-busy="true" aria-label="正在加载个人中心">
          <section class="profile-overview">
            <div class="section-head"><span class="skeleton profile-sk-label"></span></div>
            <div class="overview-row">
              <article v-for="cell in 3" :key="cell" class="overview-cell">
                <span class="skeleton profile-sk-cell-label"></span>
                <span class="skeleton profile-sk-number"></span>
                <span class="skeleton profile-sk-cell-desc"></span>
              </article>
            </div>
          </section>

          <section class="profile-prefs">
            <div class="section-head"><span class="skeleton profile-sk-label"></span></div>
            <div class="profile-prefs__rows">
              <div v-for="row in 5" :key="row" class="profile-sk-slider">
                <span class="skeleton profile-sk-slider-name"></span>
                <span class="profile-sk-slider-track">
                  <span class="profile-sk-slider-fill"></span>
                  <span class="skeleton profile-sk-slider-thumb"></span>
                </span>
                <span class="skeleton profile-sk-slider-value"></span>
              </div>
            </div>
            <span class="skeleton profile-sk-note profile-sk-note--prefs"></span>
          </section>

          <div class="profile-bottom">
            <section class="profile-favourites">
              <div class="section-head"><span class="skeleton profile-sk-label"></span></div>
              <div class="favorites-empty favorites-empty--skeleton">
                <span class="skeleton profile-sk-empty-title"></span>
                <span class="skeleton profile-sk-empty-text"></span>
                <span class="skeleton profile-sk-empty-action"></span>
              </div>
            </section>

            <section class="profile-history">
              <div class="section-head">
                <span class="skeleton profile-sk-label"></span>
                <span class="skeleton profile-sk-all"></span>
              </div>
              <div class="history-list">
                <div v-for="row in 3" :key="row" class="history-row">
                  <span class="skeleton profile-sk-history-time"></span>
                  <span class="skeleton profile-sk-history-text"></span>
                  <span class="skeleton profile-sk-history-action"></span>
                </div>
              </div>
              <span class="skeleton profile-sk-note profile-sk-note--history"></span>
            </section>
          </div>
        </div>
      </template>

      <section v-else-if="authExpired" class="profile-auth" role="status" aria-live="polite">
        <div class="profile-auth__heading">
          <span class="profile-auth__bar" aria-hidden="true"></span>
          <div>
            <h2 class="profile-auth__title">登录已失效</h2>
            <p class="profile-auth__sub">令牌过期或已在其他设备退出。</p>
          </div>
        </div>
        <p class="profile-auth__text">你的收藏与查询记录已保留，重新登录后继续。</p>
        <div class="profile-auth__actions">
          <button class="btn btn--primary profile-auth__login" type="button" @click="goToLogin">重新登录</button>
          <RouterLink class="btn-link" to="/home">返回首页 →</RouterLink>
        </div>
        <hr class="rule" />
        <p class="profile-auth__code mono">错误码 401 · 登录态在下一次请求时失效</p>
      </section>

      <template v-else>
        <p v-if="message" class="profile-alert" role="status">{{ message }}</p>

        <section class="profile-overview" aria-labelledby="profile-overview-title">
          <div class="section-head">
            <span id="profile-overview-title" class="label">概览 / OVERVIEW</span>
          </div>
          <div class="overview-row">
            <article class="overview-cell">
              <span class="overview-cell__label">查询记录</span>
              <strong class="overview-cell__value num">{{ recentHistoryCount }}</strong>
              <span class="overview-cell__desc">近 7 天 · 全部类型</span>
            </article>
            <article class="overview-cell">
              <span class="overview-cell__label">收藏线路</span>
              <strong class="overview-cell__value num">{{ favoritesCount }}</strong>
              <span class="overview-cell__desc">{{ favoritesDesc }}</span>
            </article>
            <article class="overview-cell">
              <span class="overview-cell__label">常用站点</span>
              <strong class="overview-cell__value num">{{ stationCount }}</strong>
              <span class="overview-cell__desc">{{ stationDesc }}</span>
            </article>
          </div>
        </section>

        <TravelPreferencesCard
          :profile="travelProfile"
          :form="preferenceForm"
          :saving="preferenceSaving"
          :message="preferenceMessage"
          :error="preferenceError"
          @save="savePreferences(false)"
          @reset="savePreferences(true)"
        />

        <div class="profile-bottom">
          <FavoriteLinesCard :favorites="favorites" @remove="removeFavorite" />
          <QueryHistoryCard :histories="histories" />
        </div>

        <p class="profile-main__foot mono">BUSMIND / PROFILE</p>
      </template>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useProfilePage } from '@/modules/profile/composables/useProfilePage'
import ProfileHero from './ProfileHero.vue'
import ProfileAccountCard from './ProfileAccountCard.vue'
import FavoriteLinesCard from './FavoriteLinesCard.vue'
import QueryHistoryCard from './QueryHistoryCard.vue'
import TravelPreferencesCard from './TravelPreferencesCard.vue'

const {
  user, favorites, histories, loading, saving, editing, authExpired, message, profileForm,
  displayName, avatarText, roleText,
  goToLogin, logout, saveProfile, cancelEdit, removeFavorite,
  travelProfile, preferenceForm, preferenceSaving, savePreferences, preferenceMessage, preferenceError
} = useProfilePage()

const pad = (value) => String(Number(value) || 0).padStart(2, '0')

const recentHistoryCount = computed(() => {
  const sevenDays = 7 * 24 * 60 * 60 * 1000
  const now = Date.now()
  const recent = histories.value.filter((item) => {
    const created = new Date(item.created_at).getTime()
    return Number.isFinite(created) && created >= now - sevenDays
  })
  return pad(recent.length)
})

const favoritesCount = computed(() => pad(favorites.value.length))

const stationNames = computed(() => {
  const names = new Set()
  histories.value.forEach((item) => {
    if (item.origin_name && item.destination_name) {
      names.add(String(item.origin_name).trim())
      names.add(String(item.destination_name).trim())
    }
  })
  if (!names.size) {
    histories.value.forEach((item) => {
      if (item.origin_name) names.add(String(item.origin_name).trim())
    })
  }
  return [...names].filter(Boolean)
})

const stationCount = computed(() => pad(stationNames.value.length))
const stationDesc = computed(() => stationNames.value.length ? stationNames.value.slice(0, 2).join(' · ') : '查询后自动记录')
const favoritesDesc = computed(() => favorites.value.length ? `已收藏 ${favorites.value.length} 条线路` : '在地图上收藏后显示')
</script>

<style scoped>
.profile-view {
  height: calc(100vh - var(--topbar-height));
  overflow-y: auto;
  scrollbar-color: rgba(13, 13, 14, 0.32) transparent;
}

.profile-side {
  background: var(--paper-deep);
  gap: 0;
  padding: 48px 48px 20px;
}

.profile-side__title {
  font-size: 56px;
  font-weight: 700;
  letter-spacing: -1.8px;
  line-height: 0.95;
  color: var(--ink);
}

.profile-side__kicker {
  margin-top: 8px;
  font-size: 9px;
  letter-spacing: 2px;
  color: var(--muted);
}

/* ---------------- 加载骨架：左列 ---------------- */

.profile-side__skeleton {
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  min-height: 0;
}

.profile-identity--skeleton {
  margin-top: 22px;
}

.profile-avatar {
  flex: 0 0 72px;
  background: var(--skeleton);
}

.profile-sk-lines {
  display: grid;
  gap: 9px;
  align-content: center;
}

.profile-sk-name {
  width: 120px;
  height: 16px;
}

.profile-sk-meta {
  width: 180px;
  height: 9px;
}

.profile-sk-meta--short {
  width: 150px;
}

.profile-sk-actions {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: 26px;
}

.profile-sk-button {
  width: 120px;
  height: 36px;
}

.profile-sk-text {
  width: 72px;
  height: 11px;
}

.profile-account--skeleton {
  display: block;
  margin-top: 30px;
  padding-top: 30px;
}

.profile-sk-label {
  display: block;
  width: 96px;
  height: 9px;
}

.profile-sk-row-label {
  width: 64px;
  height: 9px;
}

.profile-sk-row-value {
  width: 148px;
  height: 9px;
}

.profile-sk-note {
  display: block;
  width: 188px;
  height: 8px;
  margin-top: 18px;
}

.profile-sk-line {
  display: block;
  width: 100%;
  height: 9px;
}

.profile-how {
  margin-top: 47px;
}

.profile-how__lines {
  display: grid;
  gap: 6px;
  margin-top: 14px;
}

.profile-how__lines p {
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
}

.profile-how__lines .skeleton {
  height: 9px;
  margin: 4px 0;
}

/* ---------------- 加载骨架：右列 ---------------- */

.profile-loading-state {
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  gap: 26px;
  min-height: 0;
}

.profile-sk-cell-label {
  display: block;
  width: 62px;
  height: 9px;
}

.profile-sk-number {
  display: block;
  width: 60px;
  height: 30px;
  margin: 12px 0 10px;
}

.profile-sk-cell-desc {
  display: block;
  width: 92px;
  height: 8px;
}

.profile-prefs__rows {
  display: grid;
  gap: 12px;
  margin-top: 22px;
}

.profile-sk-slider {
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr) 52px;
  align-items: center;
  gap: 20px;
}

.profile-sk-slider-name {
  width: 28px;
  height: 11px;
}

.profile-sk-slider-track {
  position: relative;
  display: flex;
  align-items: center;
  height: 16px;
  border-top: 1px solid var(--line-strong);
}

.profile-sk-slider-fill {
  position: absolute;
  left: 0;
  top: -1px;
  width: 38%;
  height: 2px;
  background: var(--skeleton-deep);
}

.profile-sk-slider-thumb {
  position: absolute;
  left: 38%;
  top: -5px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  margin-left: -4px;
}

.profile-sk-slider-value {
  width: 32px;
  height: 10px;
  justify-self: end;
}

.profile-sk-note--prefs {
  width: 250px;
  margin-top: 24px;
}

.profile-sk-all {
  width: 40px;
  height: 9px;
}

.profile-sk-empty-title {
  width: 88px;
  height: 13px;
}

.profile-sk-empty-text {
  width: 240px;
  height: 9px;
}

.profile-sk-empty-action {
  width: 82px;
  height: 11px;
}

.profile-sk-history-time {
  width: 34px;
  height: 9px;
}

.profile-sk-history-text {
  width: 78%;
  height: 11px;
}

.profile-sk-history-action {
  width: 40px;
  height: 9px;
  justify-self: end;
}

.profile-sk-note--history {
  width: 226px;
  margin-top: 18px;
}

/* ---------------- 401 ---------------- */

.profile-auth {
  width: min(100%, 560px);
  border: 1px solid var(--line);
  background: var(--card-plain);
  padding: 36px;
}

.profile-auth__heading {
  display: flex;
  align-items: flex-start;
  gap: 17px;
}

.profile-auth__bar {
  flex: 0 0 3px;
  width: 3px;
  height: 64px;
  background: var(--ink);
}

.profile-auth__title {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.3px;
  line-height: 1.3;
}

.profile-auth__sub {
  margin-top: 5px;
  font-size: 10.5px;
  color: var(--muted);
}

.profile-auth__text {
  margin-top: 40px;
  font-size: 10.5px;
  color: var(--muted);
}

.profile-auth__actions {
  display: flex;
  align-items: center;
  gap: 18px;
  margin-top: 24px;
}

.profile-auth__login {
  width: 160px;
  height: 38px;
  padding: 0;
}

.profile-auth .rule {
  margin: 34px 0 20px;
}

.profile-auth__code {
  font-size: 9.5px;
  color: var(--muted-2);
}

/* ---------------- 右列 ---------------- */

.profile-main {
  padding: 30px 48px 20px;
  gap: 26px;
  min-height: calc(100vh - var(--topbar-height));
}

.profile-alert {
  border-left: 2px solid var(--error);
  padding: 8px 0 8px 14px;
  font-size: 11.5px;
  color: var(--error);
}

.profile-overview {
  display: block;
}

.overview-cell {
  padding: 28px 0 6px;
}

.overview-cell__label {
  display: block;
  font-size: 9px;
  letter-spacing: 1.6px;
  color: var(--muted);
}

.overview-cell__value {
  display: block;
  font-size: 40px;
  font-weight: 700;
  letter-spacing: -1.4px;
  line-height: 1;
  margin: 11px 0 8px;
  color: var(--ink);
}

.overview-cell__desc {
  display: block;
  font-size: 9.5px;
  color: var(--muted);
  min-height: 14px;
}

.profile-prefs {
  display: block;
  padding-top: 20px;
  border-top: 1px solid var(--line);
}

.profile-prefs :deep(.section-head) {
  align-items: baseline;
  padding-bottom: 0;
  border-bottom: 0;
}

.profile-prefs :deep(.section-head__actions) {
  display: flex;
  align-items: baseline;
  gap: 18px;
}

.profile-bottom {
  display: grid;
  grid-template-columns: minmax(0, 0.92fr) minmax(0, 1fr);
  gap: 32px;
  align-items: start;
  padding-top: 22px;
  border-top: 1px solid var(--line);
}

.profile-main__foot {
  margin-top: auto;
  padding-top: 12px;
  text-align: right;
  font-size: 8.5px;
  letter-spacing: 0.8px;
  color: var(--muted-2);
}

.profile-source {
  margin-top: auto;
  padding-top: 28px;
  font-size: 8.5px;
  letter-spacing: 0.8px;
  color: var(--muted-2);
}

/* 加载骨架的收藏卡与历史行需要与本页真实卡片保持同样尺寸 */
.favorites-empty--skeleton {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: flex-start;
  gap: 10px;
  min-height: 168px;
  margin-top: 14px;
  padding: 32px 24px;
  border: 1px solid var(--line);
  background: var(--card);
}

.favorites-empty--skeleton .skeleton {
  display: block;
}

@media (max-width: 1200px) {
  .profile-side {
    padding: 36px 28px;
  }

  .profile-main {
    padding: 26px 28px 30px;
  }

  .profile-bottom {
    gap: 26px;
  }
}

@media (max-width: 960px) {
  .profile-side {
    min-height: 0;
    border-right: 0;
    border-bottom: 1px solid var(--line);
    padding: 34px 24px 28px;
  }

  .profile-main {
    min-height: 0;
    padding: 26px 24px 32px;
  }

  .profile-bottom {
    grid-template-columns: 1fr;
  }

  .profile-source {
    padding-top: 22px;
  }
}

@media (max-width: 760px) {
  .profile-side__title {
    font-size: 42px;
    letter-spacing: -1.4px;
  }

  .profile-prefs :deep(.slider) {
    grid-template-columns: 48px minmax(0, 1fr) 46px;
    gap: 14px;
  }

  .profile-auth {
    padding: 28px 24px;
  }

  .profile-auth__actions {
    gap: 14px;
  }

  .profile-auth__login {
    width: 140px;
  }

  .profile-main {
    padding: 22px 20px 28px;
  }
}
</style>
