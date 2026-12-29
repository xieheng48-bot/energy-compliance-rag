<template>
  <div class="login-page">
    <div class="login-hero">
      <div style="display: flex; align-items: center; gap: 12px">
        <div class="brand-logo" style="width: 44px; height: 44px; font-size: 20px">⚡</div>
        <div>
          <div class="brand-name">能源安全合规知识库</div>
          <div style="font-size: 11px; color: #8fa3bd; letter-spacing: 1px">ENTERPRISE RAG PLATFORM</div>
        </div>
      </div>
      <div>
        <h2>让每一条安全结论<br />都有条款可溯源</h2>
        <p>面向能源企业一线班组与安全管理人员的作业安全合规问答平台，支持条款级引用、版本时效过滤、证据不足拒答与内网离线部署。</p>
        <div class="login-features">
          <div class="login-feature"><strong>条款级引用校验</strong>答案落到具体条款、文档与版本</div>
          <div class="login-feature"><strong>版本时效控制</strong>自动过滤废止版本，支持历史日期查询</div>
          <div class="login-feature"><strong>宁拒勿错策略</strong>证据不足明确拒答并给出补充建议</div>
          <div class="login-feature"><strong>私有化部署</strong>Docker / K8s / 内网离线运行</div>
        </div>
      </div>
      <div style="font-size: 12px; color: #7f93ad">演示环境 · 数据为示例文本，不作为正式法规依据</div>
    </div>

    <div class="login-panel">
      <form class="login-box" @submit.prevent="submit">
        <div>
          <h3>登录系统</h3>
          <p class="sub">使用企业账号进入能源安全合规知识库</p>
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
        <div class="login-tip">演示账号：<b>admin</b> / <b>Admin@12345</b>（可用环境变量 ADMIN_PASSWORD 修改）</div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const username = ref('admin')
const password = ref('Admin@12345')
const loading = ref(false)
const error = ref('')

async function submit() {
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
</script>
