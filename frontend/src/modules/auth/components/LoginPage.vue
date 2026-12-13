<!--
  文件：src/modules/auth/components/LoginPage.vue
  用途：实现 auth 业务模块中的登录页视图。
  存放内容：左侧深色海报区、右侧账号登录表单（默认 / 校验失败 / 提交中三态）。
  实现功能：调用 POST /users/login 完成登录，按角色进入乘客端或管理端。
-->
<template>
  <main class="auth-page">
    <section class="auth-poster" aria-hidden="false">
      <svg class="auth-poster__grid" viewBox="0 0 790 470" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <g stroke="#F5F3ED" stroke-opacity="0.15" stroke-width="1" fill="none">
          <path d="M0 120 H 250 L 330 60 H 790" />
          <path d="M0 250 H 120 L 210 170 H 470 L 560 250 H 790" />
          <path d="M0 362 H 260 L 340 300 H 790" />
          <path d="M110 0 V 190 L 190 260 V 470" />
          <path d="M340 0 V 90 L 280 150 V 300 L 360 372 V 470" />
          <path d="M520 0 V 60 L 450 130 V 250" />
          <path d="M640 0 V 240 L 580 300 V 470" />
          <path d="M0 62 H 110" stroke-dasharray="4 6" />
        </g>

        <g fill="#0D0D0E" stroke="#F5F3ED" stroke-width="1.2">
          <circle cx="190" cy="260" r="4.5" />
          <circle cx="340" cy="330" r="4.5" />
          <circle cx="120" cy="400" r="4.5" />
          <circle cx="470" cy="300" r="4.5" />
          <circle cx="600" cy="380" r="4.5" />
          <circle cx="280" cy="208" r="4.5" />
        </g>

        <g stroke="#F5F3ED" stroke-width="6" fill="none" stroke-linecap="square">
          <path d="M-6 424 H 150 L 216 452 H 262" />
        </g>
        <rect x="258" y="448" width="8" height="8" fill="#F5F3ED" />

        <g fill="#F5F3ED" fill-opacity="0.4" font-family="monospace" font-size="9" letter-spacing="1.2">
          <text x="206" y="252">BS-75009</text>
          <text x="356" y="322">LTA · 3307</text>
          <text x="24" y="400">ROUTE 97</text>
          <text x="300" y="200">INTERCHANGE</text>
        </g>
      </svg>

      <dl class="auth-poster__meta">
        <div>
          <dt>系统 SYSTEM</dt>
          <dd>
            智行公交 · BusMind
            <small>Singapore · LTA DataMall</small>
          </dd>
        </div>
        <div>
          <dt>数据 DATA</dt>
          <dd>
            实时到站 / 客流 / 推荐
            <small>4079 STOPS / 273 LINES</small>
          </dd>
        </div>
        <div>
          <dt>状态 STATUS</dt>
          <dd>
            24 / 7 ONLINE
            <small>v1.0 · 2026</small>
          </dd>
        </div>
      </dl>

      <div class="auth-poster__footer">
        <p class="auth-poster__wordmark">
          <span>智行</span>
          <span>BUSMIND<sup style="font-size: 18px; letter-spacing: 0; vertical-align: super">®</sup></span>
        </p>
        <p class="auth-poster__tagline">个人出行 · 实时数据 · AI 助手</p>
      </div>
    </section>

    <section class="auth-form-side">
      <div class="auth-form">
        <header class="auth-form__head">
          <span class="label">账号登录 / SIGN IN</span>
          <span class="mono">01 / 02</span>
        </header>

        <div>
          <h1 class="auth-form__title">欢迎回来</h1>
          <p class="auth-form__sub">登录后按账号角色进入乘客端或管理端</p>
        </div>

        <form novalidate @submit.prevent="login">
          <div class="stack" style="gap: 20px">
            <label :class="['field', { 'is-error': hasError }]">
              <span class="field__label">账号 / ACCOUNT</span>
              <input
                v-model="form.account"
                name="account"
                autocomplete="username"
                placeholder="请输入账号"
                :aria-invalid="hasError"
              />
            </label>

            <label :class="['field', { 'is-error': hasError }]">
              <span class="field__label">密码 / PASSWORD</span>
              <input
                v-model="form.password"
                name="password"
                type="password"
                autocomplete="current-password"
                placeholder="请输入密码"
                :aria-invalid="hasError"
              />
            </label>
          </div>

          <p class="form-message" role="status">{{ errorMessage }}</p>

          <div class="between" style="margin: 6px 0 18px">
            <label class="check">
              <input v-model="form.remember" type="checkbox" />
              保持登录
            </label>
            <button class="btn-link btn-link--muted" type="button" @click="showResetHint = true">
              忘记密码 →
            </button>
          </div>

          <button class="btn btn--primary btn--lg" type="submit" :disabled="loading">
            <span>{{ loading ? '登录中…' : '登录' }}</span>
            <span class="btn__arrow" aria-hidden="true">{{ loading ? '' : '→' }}</span>
          </button>

          <p v-if="showResetHint" class="tiny" style="margin-top: 12px">
            联系系统管理员重置密码，重置后使用新密码登录。
          </p>
        </form>

        <div class="between" style="padding-top: 4px">
          <span class="tiny">还没有账号？</span>
          <RouterLink class="btn-link" :to="{ path: '/register', query: route.query.redirect ? { from: 'login' } : {} }">
            创建账号 →
          </RouterLink>
        </div>

        <div class="between" style="padding-top: 4px">
          <span class="tiny">管理员？</span>
          <RouterLink class="btn-link" to="/admin/login">管理端登录 →</RouterLink>
        </div>

        <footer class="auth-footer">
          <p v-if="route.query.registered === '1'" style="color: var(--ink)">
            注册成功，请使用新账号登录。
          </p>
          <p>登录遇到问题？联系系统管理员重置密码。</p>
          <p>登录即表示同意《服务条款》与《隐私政策》</p>
          <p class="mono">© 2026 BUSMIND · 智行公交</p>
        </footer>
      </div>
    </section>

    <p class="auth-page__footer">
      <span>Singapore · 1.3521°N 103.8198°E</span>
      <span>Time {{ sgtClock }} SGT</span>
    </p>
  </main>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { clearAuthToken, getCurrentUser, loginUser, saveAuthSession } from '@/api/user'
import { getApiErrorMessage } from '@/api/response'

const sgtClock = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Singapore',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false
}).format(new Date())

const route = useRoute()
const router = useRouter()

const form = reactive({ account: '', password: '', remember: false })
const loading = ref(false)
const errorMessage = ref('')
const showResetHint = ref(false)

const hasError = computed(() => Boolean(errorMessage.value))

const resolveLanding = (user) => {
  const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
  if (redirect && redirect.startsWith('/') && !redirect.startsWith('//')) return redirect
  return user?.role === 'admin' ? '/admin' : '/home'
}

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

    // 先保存 Token，再在登录响应未携带完整用户时请求 /users/me。
    saveAuthSession({ accessToken: result.access_token, user: result.user || null, remember: form.remember })
    let currentUser = result.user || null
    if (!currentUser?.role) {
      const meResponse = await getCurrentUser()
      currentUser = meResponse?.data?.user || meResponse?.data || currentUser
      saveAuthSession({ accessToken: result.access_token, user: currentUser, remember: form.remember })
    }
    router.push(resolveLanding(currentUser))
  } catch (error) {
    clearAuthToken()
    errorMessage.value = getApiErrorMessage(error, '登录失败，请检查账号和密码')
  } finally {
    loading.value = false
  }
}
</script>
