<!--
  文件：src/modules/profile/components/ProfileHero.vue
  用途：展示个人中心左侧的身份信息与资料编辑入口。
  存放内容：页面标题、头像、昵称、角色、邮箱、编辑 / 退出操作和昵称编辑表单。
  实现功能：建立页面首要信息层级，并把编辑、保存、取消、退出操作交给页面容器处理。
-->
<template>
  <header class="profile-hero">
    <div class="profile-hero__head">
      <h1 class="profile-side__title">个人中心</h1>
      <p class="mono profile-hero__kicker">PROFILE / ACCOUNT</p>
    </div>

    <div class="profile-identity">
      <div class="profile-avatar num" aria-hidden="true">{{ avatarText }}</div>
      <div class="profile-identity__body">
        <p class="profile-identity__name">{{ displayName }}</p>
        <p class="profile-identity__role mono">{{ roleText }}</p>
        <p class="profile-identity__email">{{ email || '未填写邮箱' }}</p>
      </div>
    </div>

    <div class="profile-actions">
      <button
        class="btn profile-edit-button"
        type="button"
        :aria-expanded="editing"
        @click="$emit(editing ? 'cancel' : 'edit')"
      >
        {{ editing ? '取消编辑' : '编辑资料' }}
      </button>
      <button class="btn-link profile-logout" type="button" @click="$emit('logout')">退出登录 →</button>
    </div>

    <form v-if="editing" class="profile-edit-form" @submit.prevent="$emit('save')">
      <label class="field">
        <span class="field__label">昵称 <em>NICKNAME</em></span>
        <input v-model="form.nickname" type="text" maxlength="32" autocomplete="nickname" />
      </label>
      <div class="profile-edit-form__actions">
        <button class="btn btn--primary btn--sm" type="submit" :disabled="saving">
          {{ saving ? '保存中…' : '保存资料' }}
        </button>
        <button class="btn-link btn-link--muted" type="button" @click="$emit('cancel')">取消</button>
      </div>
    </form>
  </header>
</template>

<script setup>
defineProps({
  displayName: { type: String, required: true },
  avatarText: { type: String, required: true },
  roleText: { type: String, required: true },
  email: { type: String, default: '' },
  editing: Boolean,
  saving: Boolean,
  form: { type: Object, required: true }
})
defineEmits(['edit', 'cancel', 'save', 'logout'])
</script>

<style scoped>
.profile-hero {
  display: block;
}

.profile-side__title {
  font-size: 56px;
  font-weight: 700;
  letter-spacing: -1.8px;
  line-height: 0.95;
  color: var(--ink);
}

.profile-hero__head {
  display: block;
}

.profile-hero__kicker {
  margin-top: 8px;
  font-size: 9px;
  letter-spacing: 2px;
  color: var(--muted);
}

.profile-identity {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-top: 22px;
  min-width: 0;
}

.profile-avatar {
  flex: 0 0 72px;
  width: 72px;
  height: 72px;
  display: grid;
  place-items: center;
  background: var(--ink);
  color: #f7f5ef;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.5px;
}

.profile-identity__body {
  min-width: 0;
}

.profile-identity__name {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.4px;
  line-height: 1.2;
  color: var(--ink);
}

.profile-identity__role {
  margin-top: 4px;
  font-size: 9px;
  letter-spacing: 1.6px;
  color: var(--muted);
  text-transform: uppercase;
}

.profile-identity__email {
  margin-top: 5px;
  overflow: hidden;
  font-size: 10px;
  color: var(--muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.profile-actions {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 32px;
}

.profile-edit-button {
  width: 120px;
  height: 36px;
  padding: 0;
  font-size: 11px;
  border-color: rgba(13, 13, 14, 0.4);
}

.profile-logout {
  font-size: 11px;
  color: var(--muted);
}

.profile-logout:hover {
  color: var(--ink);
}

.profile-edit-form {
  display: grid;
  gap: 14px;
  margin-top: 22px;
  padding: 16px;
  border: 1px solid var(--line);
  background: var(--card);
}

.profile-edit-form :deep(.field__label) {
  font-size: 8.5px;
}

.profile-edit-form__actions {
  display: flex;
  align-items: center;
  gap: 14px;
}

/* 左列资料编辑区沿用纸色卡片，不引入圆角或阴影。 */
</style>
