<!--
  文件：src/modules/auth/components/AdminLoginPage.vue
  用途：管理端登录页。
  存放内容：左侧管理端身份栏、右侧管理员账号登录表单（默认 / 校验失败 / 提交中三态）。
  实现功能：调用 POST /users/login，校验 role=admin 后进入 /admin；非管理员账号拒绝登录。
-->
<template>
  <main class="admin-auth">
    <section class="admin-identity">
      <header class="admin-identity__head">
        <p class="admin-identity__brand">管理端</p>
        <p class="mono admin-identity__brand-mono">ADMIN CONSOLE</p>
        <hr class="rule" />
      </header>

      <section class="admin-identity__block">
        <p class="label">权限 / ACCESS</p>
        <dl class="admin-spec">
          <div><dt>系统 / SYSTEM</dt><dd>智行公交 BusMind</dd></div>
          <div><dt>角色 / ROLE</dt><dd>管理员 · ADMIN</dd></div>
          <div><dt>范围 / SCOPE</dt><dd>线路 · 车辆 · 客流</dd></div>
        </dl>
      </section>

      <section class="admin-identity__block">
        <p class="label">登录须知 / NOTES</p>
        <ul class="admin-notes">
          <li>仅管理员账号可进入运营后台</li>
          <li>线路 / 站点 / 车辆写操作计入日志</li>
          <li>长时间无操作会自动退出登录</li>
        </ul>
      </section>

      <div class="admin-identity__display" aria-hidden="true">
        <span>ADMIN</span>
        <span>LOGIN</span>
      </div>

      <footer class="admin-identity__foot">
        <p>线路 · 车辆 · 客流 运营后台</p>
        <p class="mono">BUSMIND / ADMIN v1.0</p>
      </footer>
    </section>

    <section class="admin-workspace">
      <div class="admin-panel">
        <header class="admin-panel__head">
          <p class="label">管理端登录 / ADMIN SIGN IN</p>
        </header>
        <hr class="rule" />

        <div class="admin-panel__intro">
          <h1>管理员登录</h1>
          <p>仅限管理员账号进入运营后台</p>
        </div>
        <hr class="rule" />

        <form novalidate @submit.prevent="login">
          <label :class="['admin-field', { 'is-error': hasError }]">
            <span class="admin-field__label"><em>01</em>账号 / ACCOUNT</span>
            <input
              v-model="form.account"
              name="account"
              autocomplete="username"
              placeholder="请输入管理员账号"
              :aria-invalid="hasError"
            />
          </label>

          <label :class="['admin-field', { 'is-error': hasError }]">
            <span class="admin-field__label"><em>02</em>密码 / PASSWORD</span>
            <input
              v-model="form.password"
              name="password"
              type="password"
              autocomplete="current-password"
              placeholder="请输入密码"
              :aria-invalid="hasError"
            />
          </label>

          <p class="admin-error" role="status">{{ errorMessage }}</p>

          <div class="admin-options">
            <label class="check">
              <input v-model="form.remember" type="checkbox" />
              保持登录
            </label>
            <button class="btn-link" type="button" @click="showResetHint = true">忘记密码 →</button>
          </div>
          <p v-if="showResetHint" class="admin-hint">联系系统管理员重置密码，重置后使用新密码登录。</p>

          <button class="admin-submit" type="submit" :disabled="loading">
            <span>{{ loading ? '登录中…' : '登录' }}</span>
            <span aria-hidden="true">{{ loading ? '' : '→' }}</span>
          </button>
        </form>

        <div class="admin-switch">
          <span>非管理员账号？</span>
          <RouterLink to="/login">返回乘客端登录 →</RouterLink>
        </div>

        <hr class="rule rule--soft" />
        <footer class="admin-panel__foot">
          <p>账号由系统管理员分配；忘记密码请联系运维重置。</p>
          <p class="mono">© 2026 BUSMIND · 智行公交</p>
        </footer>
      </div>
    </section>
  </main>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { clearAuthToken, getCurrentUser, loginUser, saveAuthSession } from '@/api/user'
import { getApiErrorMessage } from '@/api/response'

const route = useRoute()
const router = useRouter()

const form = reactive({ account: '', password: '', remember: false })
const loading = ref(false)
const errorMessage = ref('')
const showResetHint = ref(false)

const hasError = computed(() => Boolean(errorMessage.value))

const login = async () => {
  const username = form.account.trim()
  if (!username || !form.password) {
    errorMessage.value = '请输入账号和密码'
    return
  }

  loading.value = true
  errorMessage.value = ''
  try {
    const response = await loginUser({ username, password: form.password })
    const result = response?.data || {}
    if (!result?.access_token) throw new Error('登录响应缺少访问令牌')

    saveAuthSession({ accessToken: result.access_token, user: result.user || null, remember: form.remember })
    let currentUser = result.user || null
    if (!currentUser?.role) {
      const meResponse = await getCurrentUser()
      currentUser = meResponse?.data?.user || meResponse?.data || currentUser
    }
    if (currentUser?.role !== 'admin') {
      clearAuthToken()
      throw new Error('该账号没有管理端权限')
    }
    saveAuthSession({ accessToken: result.access_token, user: currentUser, remember: form.remember })
    router.push('/admin')
  } catch (error) {
    clearAuthToken()
    errorMessage.value = getApiErrorMessage(error, '登录失败，请检查账号和密码')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.admin-auth {
  display: grid;
  grid-template-columns: 456px minmax(0, 1fr);
  min-height: 100vh;
  background: var(--paper);
}

.admin-identity {
  display: flex;
  flex-direction: column;
  padding: 40px 40px 32px;
  background: var(--paper-deep);
  border-right: 1px solid var(--line);
}

.admin-identity__head .rule {
  margin: 16px 0 0;
  width: 100%;
}

.admin-identity__brand {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.4px;
}

.admin-identity__brand-mono {
  margin-top: 4px;
  font-size: 8.5px;
  letter-spacing: 2px;
  color: var(--muted);
}

.admin-identity__block {
  margin-top: 32px;
}

.admin-spec {
  margin-top: 14px;
}

.admin-spec > div {
  padding: 10px 0;
  border-bottom: 1px solid var(--line-soft);
}

.admin-spec > div:first-child {
  padding-top: 0;
}

.admin-spec dt {
  margin: 0;
  font-size: 9px;
  letter-spacing: 1.4px;
  color: var(--muted);
}

.admin-spec dd {
  margin: 5px 0 0;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ink);
}

.admin-notes {
  display: grid;
  gap: 6px;
  margin-top: 14px;
  font-size: 10.5px;
  color: #3a3a3d;
}

.admin-notes li::before {
  content: '— ';
}

.admin-identity__display {
  display: flex;
  flex-direction: column;
  margin-top: auto;
  font-family: Impact, Haettenschweiler, 'Arial Black', sans-serif;
  font-size: 112px;
  line-height: 0.92;
  letter-spacing: -1px;
  color: var(--ink);
}

.admin-identity__foot {
  padding-top: 14px;
  margin-top: 28px;
  border-top: 1px solid var(--line);
}

.admin-identity__foot p:first-child {
  font-size: 10px;
  letter-spacing: 2.4px;
  color: var(--muted);
}

.admin-identity__foot .mono {
  margin-top: 6px;
  font-size: 9px;
  letter-spacing: 0.8px;
  color: var(--muted-2);
}

.admin-workspace {
  display: grid;
  align-items: center;
  justify-items: center;
  padding: 24px;
}

.admin-panel {
  width: min(600px, 100%);
  padding: 52px 48px 28px;
  background: var(--card);
  border: 1px solid var(--line);
}

.admin-panel__head .label {
  font-size: 10px;
  letter-spacing: 2.2px;
}

.admin-panel .rule {
  margin: 22px 0;
}

.admin-panel__intro h1 {
  font-size: 42px;
  font-weight: 700;
  letter-spacing: -1px;
  line-height: 1.08;
}

.admin-panel__intro p {
  margin-top: 8px;
  font-size: 13px;
  color: var(--muted);
}

.admin-field {
  display: block;
  margin-bottom: 26px;
}

.admin-field__label {
  display: flex;
  align-items: baseline;
  gap: 10px;
  font-size: 10px;
  letter-spacing: 1.8px;
  color: var(--muted);
}

.admin-field__label em {
  font-family: var(--font-mono);
  font-style: normal;
  font-size: 9.5px;
  letter-spacing: 1px;
  color: var(--muted-2);
}

.admin-field input {
  width: 100%;
  padding: 14px 0 10px;
  font-size: 15px;
  color: var(--ink);
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--line-strong);
  border-radius: 0;
  outline: none;
}

.admin-field input:focus {
  border-bottom-color: var(--ink);
}

.admin-field input::placeholder {
  color: #a8a8ab;
}

.admin-field.is-error input {
  border-bottom: 2px solid var(--error);
}

.admin-field.is-error .admin-field__label,
.admin-field.is-error .admin-field__label em {
  color: var(--error);
}

.admin-error {
  min-height: 16px;
  margin-bottom: 10px;
  font-size: 11px;
  color: var(--error);
}

.admin-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 8px;
}

.admin-options .check {
  font-size: 12px;
  color: #3a3a3d;
}

.admin-options .btn-link {
  font-size: 12px;
  color: var(--ink);
}

.admin-hint {
  margin: 4px 0 0;
  font-size: 10.5px;
  color: var(--muted);
}

.admin-submit {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  height: 58px;
  margin-top: 18px;
  padding: 0 30px;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 1px;
  color: #f7f5ef;
  background: #0e0e0f;
  border: 0;
  border-radius: 0;
  cursor: pointer;
}

.admin-submit:disabled {
  opacity: 0.55;
  cursor: default;
}

.admin-switch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: 26px;
  font-size: 13px;
  color: var(--muted);
}

.admin-switch a {
  font-weight: 700;
  color: var(--ink);
}

.rule--soft {
  opacity: 0.6;
}

.admin-panel__foot p {
  font-size: 11px;
  color: var(--muted);
}

.admin-panel__foot .mono {
  margin-top: 8px;
  font-size: 10px;
  letter-spacing: 1.2px;
}

@media (max-width: 1180px) {
  .admin-auth {
    grid-template-columns: 360px minmax(0, 1fr);
  }

  .admin-identity__display {
    font-size: 84px;
  }
}

@media (max-width: 960px) {
  .admin-auth {
    grid-template-columns: minmax(0, 1fr);
  }

  .admin-identity {
    padding: 28px 24px 24px;
    border-right: 0;
    border-bottom: 1px solid var(--line);
  }

  .admin-identity__display {
    display: none;
  }

  .admin-workspace {
    padding: 20px 16px 32px;
  }

  .admin-panel {
    padding: 32px 24px 24px;
  }

  .admin-panel__intro h1 {
    font-size: 32px;
  }
}
</style>
