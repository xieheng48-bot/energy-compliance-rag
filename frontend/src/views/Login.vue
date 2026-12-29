<template>
  <div class="login-page">
    <div class="login-hero">
      <div style="display: flex; align-items: center; gap: 12px">
        <div class="brand-logo" style="width: 44px; height: 44px; font-size: 20px">⚡</div>
        <div>
          <div class="brand-name">{{ orgName }}</div>
          <div style="font-size: 11px; color: #8fa3bd; letter-spacing: 1px">ENTERPRISE RAG PLATFORM</div>
        </div>
      </div>
      <div>
        <h2>让每一条安全结论<br />都有条款可溯源</h2>
        <p>面向能源企业一线班组与安全管理人员的作业安全合规问答平台，支持条款级引用、版本时效过滤、证据不足拒答与内网私有化部署。</p>
        <div class="login-features">
          <div class="login-feature"><strong>条款级引用校验</strong>答案落到具体条款、文档与版本</div>
          <div class="login-feature"><strong>版本时效控制</strong>自动过滤废止版本，支持历史日期查询</div>
          <div class="login-feature"><strong>宁拒勿错策略</strong>证据不足明确拒答并给出补充建议</div>
          <div class="login-feature"><strong>私有化部署</strong>Docker / K8s / 内网离线运行</div>
        </div>
      </div>
      <div style="font-size: 12px; color: #7f93ad">企业级私有化部署 · 数据不出域 · 全链路问答审计</div>
    </div>

    <div class="login-panel">
      <!-- 首次初始化：创建企业管理员 -->
      <form v-if="needsSetup" class="login-box" @submit.prevent="submitSetup">
        <div>
          <h3>初始化企业管理员</h3>
          <p class="sub">系统尚未创建账号，请设置首位管理员及企业名称（完成后直接用该账号登录）</p>
        </div>
        <div v-if="error" class="alert">{{ error }}</div>
        <div class="field">
          <label>企业 / 组织名称</label>
          <input v-model.trim="setupForm.organization_name" class="input" placeholder="例如：XX新能源集团有限公司" maxlength="100" />
        </div>
        <div class="form-row">
          <div class="field">
            <label>管理员用户名 *</label>
            <input v-model.trim="setupForm.username" class="input" placeholder="3-32 位字母/数字/._-" autocomplete="username" required />
          </div>
          <div class="field">
            <label>姓名 / 显示名称</label>
            <input v-model.trim="setupForm.display_name" class="input" placeholder="系统管理员" maxlength="64" />
          </div>
        </div>
        <div class="field">
          <label>管理员密码 *</label>
          <input v-model="setupForm.password" type="password" class="input" placeholder="至少 8 位，需包含字母和数字" autocomplete="new-password" required />
        </div>
        <div class="field">
          <label>确认密码 *</label>
          <input v-model="setupForm.confirm" type="password" class="input" placeholder="再次输入密码" autocomplete="new-password" required />
        </div>
        <button class="btn btn-primary" type="submit" :disabled="loading" style="width: 100%; padding: 10px">
          {{ loading ? '初始化中…' : '完成初始化并进入系统' }}
        </button>
        <div class="login-tip">密码将使用 PBKDF2-HMAC-SHA256 加盐哈希存储；上线后请继续在“用户与权限”中为团队成员创建独立账号。</div>
      </form>

      <!-- 正常登录 -->
      <form v-else class="login-box" @submit.prevent="submitLogin">
        <div>
          <h3>企业账号登录</h3>
          <p class="sub">使用管理员分配的账号进入 {{ orgName }}</p>
        </div>
        <div v-if="error" class="alert">{{ error }}</div>
        <div class="field">
          <label>用户名</label>
          <input v-model.trim="username" class="input" placeholder="请输入用户名" autocomplete="username" />
        </div>
        <div class="field">
          <label>密码</label>
          <input v-model="password" type="password" class="input" placeholder="请输入密码" autocomplete="current-password" />
        </div>
        <button class="btn btn-primary" type="submit" :disabled="loading" style="width: 100%; padding: 10px">
          {{ loading ? '登录中…' : '登录' }}
        </button>
        <div class="login-tip">连续 5 次登录失败将锁定账号 5 分钟；如无账号请联系企业管理员在“用户与权限”中创建。</div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const orgName = ref('能源企业安全合规知识库')
const needsSetup = ref(false)
const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')
const setupForm = reactive({
  organization_name: '',
  username: '',
  display_name: '',
  password: '',
  confirm: '',
})

async function loadStatus() {
  try {
    const data = await api('/auth/setup-status')
    needsSetup.value = Boolean(data.needs_setup)
    if (data.organization_name) orgName.value = data.organization_name
  } catch (e) {
    error.value = e.message
  }
}

async function submitLogin() {
  error.value = ''
  if (!username.value || !password.value) {
    error.value = '请输入用户名和密码'
    return
  }
  loading.value = true
  try {
    await auth.login(username.value, password.value)
    router.push('/dashboard')
  } catch (e) {
    error.value = e.message || '登录失败'
  } finally {
    loading.value = false
  }
}

async function submitSetup() {
  error.value = ''
  if (!setupForm.username || !setupForm.password) {
    error.value = '请填写管理员用户名和密码'
    return
  }
  if (setupForm.password !== setupForm.confirm) {
    error.value = '两次输入的密码不一致'
    return
  }
  loading.value = true
  try {
    await auth.setup({
      username: setupForm.username,
      password: setupForm.password,
      display_name: setupForm.display_name,
      organization_name: setupForm.organization_name,
    })
    router.push('/dashboard')
  } catch (e) {
    error.value = e.message || '初始化失败'
  } finally {
    loading.value = false
  }
}

onMounted(loadStatus)
</script>
