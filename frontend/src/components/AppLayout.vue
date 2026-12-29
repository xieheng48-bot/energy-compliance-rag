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
          v-for="item in navItems"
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
        <div style="margin-top: 6px">v1.0 · 内网私有化部署</div>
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
              <div style="font-size: 11px; color: var(--text-3)">{{ auth.user?.role === 'admin' ? '管理员' : '查看者' }}</div>
            </div>
          </div>
          <button class="btn btn-ghost" @click="logout">退出登录</button>
        </div>
      </header>
      <main class="content">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { useRoute, useRouter } from 'vue-router'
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
]

function logout() {
  auth.logout()
  router.push('/login')
}
</script>
