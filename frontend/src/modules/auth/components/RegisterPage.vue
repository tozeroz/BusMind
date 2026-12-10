<!--
  文件：src/modules/auth/components/RegisterPage.vue
  用途：实现 auth 业务模块中的注册页视图。
  存放内容：左侧深色海报区、右侧三段式注册表单与邮箱验证码。
  实现功能：调用 POST /users/register/email-code 与 POST /users/register 完成注册。
-->
<template>
  <main class="auth-page">
    <section class="auth-poster">
      <svg class="auth-poster__grid" viewBox="0 0 790 470" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <g stroke="#F5F3ED" stroke-opacity="0.15" stroke-width="1" fill="none">
          <path d="M0 96 H 220 L 300 40 H 790" />
          <path d="M0 230 H 110 L 200 150 H 480 L 570 230 H 790" />
          <path d="M0 344 H 250 L 330 282 H 790" />
          <path d="M120 0 V 180 L 200 250 V 470" />
          <path d="M360 0 V 80 L 300 140 V 290 L 380 362 V 470" />
          <path d="M540 0 V 50 L 470 120 V 240" />
          <path d="M660 0 V 230 L 600 290 V 470" />
          <path d="M0 48 H 120" stroke-dasharray="4 6" />
        </g>

        <g fill="#0D0D0E" stroke="#F5F3ED" stroke-width="1.2">
          <circle cx="200" cy="250" r="4.5" />
          <circle cx="360" cy="322" r="4.5" />
          <circle cx="120" cy="352" r="4.5" />
          <circle cx="480" cy="292" r="4.5" />
          <circle cx="600" cy="372" r="4.5" />
          <circle cx="300" cy="200" r="4.5" />
        </g>

        <g stroke="#F5F3ED" stroke-width="6" fill="none" stroke-linecap="square">
          <path d="M-6 418 H 160 L 226 446 H 272" />
        </g>
        <rect x="268" y="442" width="8" height="8" fill="#F5F3ED" />

        <g fill="#F5F3ED" fill-opacity="0.4" font-family="monospace" font-size="9" letter-spacing="1.2">
          <text x="216" y="242">BS-75009</text>
          <text x="376" y="314">LTA · 3307</text>
          <text x="24" y="352">ROUTE 97</text>
          <text x="320" y="192">INTERCHANGE</text>
        </g>
      </svg>

      <dl class="auth-poster__meta">
        <div>
          <dt>流程 FLOW</dt>
          <dd>
            注册 → 验证 → 登录
            <small>3 STEPS / 邮箱验证码</small>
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
          <span>加入</span>
          <span>BUSMIND<sup style="font-size: 18px; letter-spacing: 0; vertical-align: super">®</sup></span>
        </p>
        <p class="auth-poster__tagline">一个账号 · 乘客端 / 管理端</p>
      </div>
    </section>

    <section class="auth-form-side">
      <div class="auth-form">
        <header class="auth-form__head">
          <span class="label">创建账号 / CREATE ACCOUNT</span>
          <span class="mono">02 / 02</span>
        </header>

        <div>
          <h1 class="auth-form__title" style="font-size: 36px">创建智行公交账号</h1>
          <p class="auth-form__sub">注册成功后返回登录页；账号角色由后台分配。</p>
        </div>

        <div class="auth-steps">
          <strong>01 账号信息</strong>
          <span aria-hidden="true">—</span>
          <span>02 邮箱验证</span>
          <span aria-hidden="true">—</span>
          <span>03 完成</span>
        </div>

        <form novalidate @submit.prevent="register">
          <div class="register-grid">
            <label class="field">
              <span class="field__label">用户名 / USERNAME</span>
              <input v-model="form.username" name="username" minlength="4" maxlength="32" placeholder="4–32 位用户名" autocomplete="username" />
            </label>

            <label class="field">
              <span class="field__label">昵称 / NICKNAME</span>
              <input v-model="form.nickname" name="nickname" maxlength="32" placeholder="选填，用于界面展示" autocomplete="nickname" />
            </label>
          </div>

          <div class="register-email-row">
            <label class="field">
              <span class="field__label">邮箱 / EMAIL</span>
              <input v-model="form.email" name="email" type="email" placeholder="you@example.com" autocomplete="email" />
            </label>
            <button
              class="btn"
              type="button"
              :disabled="codeCooldown > 0 || codeSending"
              @click="sendCode"
            >
              {{ codeButtonText }}
            </button>
          </div>

          <div class="register-grid">
            <label class="field">
              <span class="field__label">验证码 / CODE</span>
              <input v-model="form.verificationCode" name="code" maxlength="6" inputmode="numeric" placeholder="000000" autocomplete="one-time-code" />
            </label>
            <p class="tiny" style="align-self: end; padding-bottom: 10px">6 位数字，10 分钟内有效</p>
          </div>

          <div class="register-grid">
            <label class="field">
              <span class="field__label">密码 / PASSWORD</span>
              <input v-model="form.password" name="password" type="password" minlength="8" maxlength="64" placeholder="8–64 位密码" autocomplete="new-password" />
            </label>

            <label class="field">
              <span class="field__label">确认密码 / CONFIRM</span>
              <input v-model="form.passwordConfirm" name="password-confirm" type="password" minlength="8" maxlength="64" placeholder="再次输入密码" autocomplete="new-password" />
            </label>
          </div>

          <p :class="['form-message', { 'is-ok': messageTone === 'ok' }]" role="status">{{ message }}</p>

          <button class="btn btn--primary btn--lg" type="submit" :disabled="registering">
            <span>{{ registering ? '提交中…' : '完成注册' }}</span>
            <span class="btn__arrow" aria-hidden="true">{{ registering ? '' : '→' }}</span>
          </button>
        </form>

        <div class="between" style="padding-top: 4px">
          <span class="tiny">已有账号？</span>
          <RouterLink class="btn-link" to="/login">返回登录 →</RouterLink>
        </div>

        <footer class="auth-footer">
          <p>注册即表示同意《服务条款》与《隐私政策》；邮箱用于接收验证码，不会公开。</p>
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
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { registerUser, sendRegisterEmailCode } from '@/api/user'
import { getApiErrorMessage } from '@/api/response'

const sgtClock = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Singapore',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false
}).format(new Date())

const router = useRouter()
const form = reactive({
  username: '',
  nickname: '',
  email: '',
  verificationCode: '',
  password: '',
  passwordConfirm: ''
})
const registering = ref(false)
const codeSending = ref(false)
const codeCooldown = ref(0)
const message = ref('')
const messageTone = ref('error')

let cooldownTimer = null

const EMAIL_RE = /^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$/

const codeButtonText = ref('发送验证码')

function setMessage(text, tone = 'error') {
  message.value = text
  messageTone.value = tone
}

function startCooldown() {
  codeCooldown.value = 60
  codeButtonText.value = `${codeCooldown.value}s`
  cooldownTimer = setInterval(() => {
    codeCooldown.value--
    if (codeCooldown.value <= 0) {
      clearInterval(cooldownTimer)
      cooldownTimer = null
      codeButtonText.value = '发送验证码'
    } else {
      codeButtonText.value = `${codeCooldown.value}s`
    }
  }, 1000)
}

const sendCode = async () => {
  const email = form.email.trim()
  if (!email || !EMAIL_RE.test(email)) {
    setMessage('请输入正确的邮箱地址')
    return
  }

  codeSending.value = true
  setMessage('')
  try {
    await sendRegisterEmailCode({ email })
    setMessage('验证码已发送，请查收邮箱', 'ok')
    startCooldown()
  } catch (error) {
    setMessage(getApiErrorMessage(error, '验证码发送失败，请稍后重试'))
  } finally {
    codeSending.value = false
  }
}

const register = async () => {
  const username = form.username.trim()
  const nickname = form.nickname.trim()
  const email = form.email.trim()
  const verificationCode = form.verificationCode.trim()
  const password = form.password
  const passwordConfirm = form.passwordConfirm

  if (username.length < 4 || username.length > 32) {
    setMessage('用户名需 4-32 位')
    return
  }
  if (!email || !EMAIL_RE.test(email)) {
    setMessage('请输入正确的邮箱地址')
    return
  }
  if (!/^\d{6}$/.test(verificationCode)) {
    setMessage('验证码为 6 位数字')
    return
  }
  if (password.length < 8 || password.length > 64) {
    setMessage('密码需 8-64 位')
    return
  }
  if (password !== passwordConfirm) {
    setMessage('两次密码不一致')
    return
  }

  registering.value = true
  setMessage('')
  try {
    const response = await registerUser({
      username,
      password,
      password_confirm: passwordConfirm,
      email,
      verification_code: verificationCode,
      nickname
    })
    if (response?.code !== 0) {
      setMessage(response?.message || '注册失败，请稍后重试')
      return
    }
    router.push({ path: '/login', query: { registered: '1' } })
  } catch (error) {
    setMessage(getApiErrorMessage(error, '注册失败，请稍后重试'))
  } finally {
    registering.value = false
  }
}
</script>

<style scoped>
.register-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  margin-bottom: 20px;
}

.register-email-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: end;
  margin-bottom: 20px;
}

.register-email-row .btn {
  min-width: 108px;
  margin-bottom: 1px;
}

@media (max-width: 760px) {
  .register-grid,
  .register-email-row {
    grid-template-columns: 1fr;
  }

  .register-email-row .btn {
    width: 100%;
  }
}
</style>
