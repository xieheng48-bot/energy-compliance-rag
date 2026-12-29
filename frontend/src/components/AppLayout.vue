<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-logo">⚡</div>
        <div>
          <div class="brand-name">能源安全合规</div>
          <div class="brand-sub">ENTERPRISE RAG PLATFORM</div>
        </div>
      </div>
      <nav>
        <router-link
          v-for="item in visibleNav"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: route.path === item.path }"
        >
          <span class="nav-icon">{{ item.icon }}</span>
          <span class="nav-label">{{ item.label }}</span>
        </router-link>
      </nav>
      <div class="sidebar-foot">
        <div><span class="dot"></span>系统运行正常</div>
        <div style="margin-top: 6px">v1.1 · 企业版内网部署</div>
      </div>
    </aside>

    <div class="main-wrap">
      <header class="topbar">
        <div>
          <h1>{{ route.meta.title || '运行总览' }}</h1>
          <p>{{ route.meta.subtitle || '' }}</p>
        </div>
        <div class="topbar-right">
          <div class="user-chip">
            <div class="avatar">{{ (auth.user?.display_name || auth.user?.username || '管').slice(0, 1) }}</div>
            <div>
              <div style="font-weight: 600; color: var(--text)">{{ auth.user?.display_name || auth.user?.username }}</div>
              <div style="font-size: 11px; color: var(--text-3)">{{ roleLabel(auth.user?.role) }}</div>
            </div>
          </div>
          <button class="btn btn-ghost" @click="openPassword">修改密码</button>
          <button class="btn btn-ghost" @click="logout">退出登录</button>
        </div>
      </header>
      <main class="content">
        <router-view />
      </main>
    </div>

    <div v-if="showPassword" class="modal-overlay" @click.self="showPassword = false">
      <form class="modal" style="width: min(440px, 100%)" @submit.prevent="submitPassword">
        <div class="modal-header">
          <div class="card-title">修改登录密码</div>
          <button type="button" class="btn btn-sm btn-ghost" @click="showPassword = false">关闭</button>
        </div>
        <div class="modal-body">
          <div v-if="pwdError" class="alert">{{ pwdError }}</div>
          <div class="field">
            <label>原密码</label>
            <input v-model="pwd.old_password" type="password" class="input" autocomplete="current-password" required />
          </div>
          <div class="field">
            <label>新密码（至少 8 位，包含字母和数字）</label>
            <input v-model="pwd.new_password" type="password" class="input" autocomplete="new-password" required />
          </div>
          <div class="field">
            <label>确认新密码</label>
            <input v-model="pwd.confirm" type="password" class="input" autocomplete="new-password" required />
          </div>
          <div class="modal-footer" style="padding: 0; border: none; background: transparent">
            <button type="button" class="btn" @click="showPassword = false">取消</button>
            <button type="submit" class="btn btn-primary" :disabled="pwdSaving">{{ pwdSaving ? '提交中…' : '确认修改' }}</button>
          </div>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const navItems = [
  { path: '/dashboard', label: '运行总览', icon: '▦' },
  { path: '/qa', label: '智能问答', icon: '⌕' },
  { path: '/knowledge', label: '知识库管理', icon: '▤' },
  { path: '/evaluation', label: '评测中心', icon: '✓' },
  { path: '/settings', label: '系统设置', icon: '⚙' },
  { path: '/users', label: '用户与权限', icon: '◉', adminOnly: true },
]

const visibleNav = computed(() => navItems.filter((item) => !item.adminOnly || auth.isAdmin))

const showPassword = ref(false)
const pwdSaving = ref(false)
const pwdError = ref('')
const pwd = reactive({ old_password: '', new_password: '', confirm: '' })

function roleLabel(role) {
  return { admin: '系统管理员', editor: '知识库编辑', viewer: '只读成员' }[role] || role || '成员'
}

function openPassword() {
  pwd.old_password = ''
  pwd.new_password = ''
  pwd.confirm = ''
  pwdError.value = ''
  showPassword.value = true
}

async function submitPassword() {
  pwdError.value = ''
  if (pwd.new_password !== pwd.confirm) {
    pwdError.value = '两次输入的新密码不一致'
    return
  }
  pwdSaving.value = true
  try {
    await api('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ old_password: pwd.old_password, new_password: pwd.new_password }),
    })
    showPassword.value = false
    auth.logout()
    router.push('/login')
  } catch (e) {
    pwdError.value = e.message
  } finally {
    pwdSaving.value = false
  }
}

function logout() {
  auth.logout()
  router.push('/login')
}
</script>
