<!--
  文件：src/modules/profile/components/ProfileAccountCard.vue
  用途：展示个人中心的账号基础资料。
  存放内容：用户名、昵称、角色、注册时间、最近登录等只读信息。
  实现功能：以键值行呈现账号资料，并提示数据来源；编辑动作由左侧身份区发起。
-->
<template>
  <section class="profile-account" aria-labelledby="profile-account-title">
    <p id="profile-account-title" class="label">账号信息 / ACCOUNT</p>

    <dl class="profile-account__rows">
      <div>
        <dt>用户名</dt>
        <dd class="mono num">{{ user.username || '—' }}</dd>
      </div>
      <div>
        <dt>昵称</dt>
        <dd>{{ user.nickname || user.username || '—' }}</dd>
      </div>
      <div>
        <dt>角色</dt>
        <dd class="mono">{{ user.role || '—' }}</dd>
      </div>
      <div>
        <dt>注册时间</dt>
        <dd class="mono num">{{ formatDate(user.created_at) }}</dd>
      </div>
      <div>
        <dt>最近登录</dt>
        <dd class="mono num">{{ formatDateTime(user.last_login_at) }}</dd>
      </div>
    </dl>

    <p class="profile-account__note mono">账号信息来自个人资料设置</p>
  </section>
</template>

<script setup>
defineProps({
  user: { type: Object, required: true },
  form: { type: Object, required: true }
})

const pad = (value) => String(value).padStart(2, '0')

const toDate = (value) => {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

const formatDate = (value) => {
  const date = toDate(value)
  return date ? `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` : '—'
}

const formatDateTime = (value) => {
  const date = toDate(value)
  return date
    ? `${formatDate(value)} ${pad(date.getHours())}:${pad(date.getMinutes())}`
    : '—'
}
</script>

<style scoped>
.profile-account {
  margin-top: 30px;
  padding-top: 30px;
  border-top: 1px solid var(--line);
}

.profile-account__rows {
  display: grid;
  gap: 0;
  margin: 18px 0 0;
}

.profile-account__rows > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  padding: 7px 0;
}

.profile-account__rows dt {
  flex: 0 0 auto;
  font-size: 10.5px;
  color: var(--muted);
}

.profile-account__rows dd {
  margin: 0;
  min-width: 0;
  overflow: hidden;
  font-size: 10.5px;
  color: var(--ink);
  text-align: right;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.profile-account__rows dd.mono {
  font-size: 9.5px;
  letter-spacing: 0.2px;
  color: var(--ink);
}

.profile-account__note {
  margin-top: 18px;
  font-size: 8.5px;
  letter-spacing: 0.8px;
  color: var(--muted-2);
}

@media (max-width: 760px) {
  .profile-account {
    margin-top: 26px;
    padding-top: 24px;
  }
}
</style>
