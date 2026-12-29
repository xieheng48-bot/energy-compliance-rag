<template>
  <div class="page">
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">企业账号与权限</div>
          <div class="card-sub">admin：系统设置与知识库；editor：知识库编辑；viewer：只读问答与查询</div>
        </div>
        <button class="btn btn-primary" @click="openCreate">+ 新增成员</button>
      </div>
      <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>用户名</th>
              <th>显示名称</th>
              <th>角色</th>
              <th>状态</th>
              <th>最近登录</th>
              <th>创建时间</th>
              <th style="text-align: right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td><code style="font-size: 12px">{{ u.username }}</code><span v-if="u.id === auth.user?.id" class="badge badge-teal" style="margin-left: 6px">当前</span></td>
              <td>{{ u.display_name }}</td>
              <td>
                <select
                  class="select"
                  style="width: 130px; padding: 5px 8px"
                  :value="u.role"
                  :disabled="u.id === auth.user?.id"
                  @change="changeRole(u, $event.target.value)"
                >
                  <option value="admin">系统管理员</option>
                  <option value="editor">知识库编辑</option>
                  <option value="viewer">只读成员</option>
                </select>
              </td>
              <td><span class="badge" :class="u.is_active ? 'badge-green' : 'badge-red'">{{ u.is_active ? '正常' : '已停用' }}</span></td>
              <td class="muted">{{ formatTime(u.last_login_at) }}</td>
              <td class="muted">{{ formatTime(u.created_at) }}</td>
              <td style="text-align: right; white-space: nowrap">
                <button class="btn btn-sm" @click="openReset(u)">重置密码</button>
                <button
                  class="btn btn-sm"
                  :class="u.is_active ? 'btn-danger' : ''"
                  style="margin-left: 6px"
                  :disabled="u.id === auth.user?.id"
                  @click="toggleActive(u)"
                >{{ u.is_active ? '停用' : '启用' }}</button>
              </td>
            </tr>
            <tr v-if="!users.length"><td colspan="7" class="empty">暂无成员</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-if="showCreate" class="modal-overlay" @click.self="showCreate = false">
      <form class="modal" style="width: min(500px, 100%)" @submit.prevent="submitCreate">
        <div class="modal-header">
          <div class="card-title">新增企业成员</div>
          <button type="button" class="btn btn-sm btn-ghost" @click="showCreate = false">关闭</button>
        </div>
        <div class="modal-body">
          <div v-if="formError" class="alert">{{ formError }}</div>
          <div class="field">
            <label>用户名 *（3-32 位字母、数字、._-）</label>
            <input v-model.trim="createForm.username" class="input" required />
          </div>
          <div class="field">
            <label>显示名称 / 姓名</label>
            <input v-model.trim="createForm.display_name" class="input" />
          </div>
          <div class="form-row">
            <div class="field">
              <label>初始密码 *（至少 8 位，含字母和数字）</label>
              <input v-model="createForm.password" type="password" class="input" required />
            </div>
            <div class="field">
              <label>角色</label>
              <select v-model="createForm.role" class="select">
                <option value="viewer">只读成员</option>
                <option value="editor">知识库编辑</option>
                <option value="admin">系统管理员</option>
              </select>
            </div>
          </div>
          <div class="modal-footer" style="padding: 0; border: none; background: transparent">
            <button type="button" class="btn" @click="showCreate = false">取消</button>
            <button type="submit" class="btn btn-primary" :disabled="saving">{{ saving ? '创建中…' : '创建成员' }}</button>
          </div>
        </div>
      </form>
    </div>

    <div v-if="resetUser" class="modal-overlay" @click.self="resetUser = null">
      <form class="modal" style="width: min(440px, 100%)" @submit.prevent="submitReset">
        <div class="modal-header">
          <div class="card-title">重置密码 · {{ resetUser.username }}</div>
          <button type="button" class="btn btn-sm btn-ghost" @click="resetUser = null">关闭</button>
        </div>
        <div class="modal-body">
          <div v-if="resetError" class="alert">{{ resetError }}</div>
          <div class="field">
            <label>新密码（至少 8 位，含字母和数字）</label>
            <input v-model="resetPassword" type="password" class="input" required />
          </div>
          <div class="modal-footer" style="padding: 0; border: none; background: transparent">
            <button type="button" class="btn" @click="resetUser = null">取消</button>
            <button type="submit" class="btn btn-primary" :disabled="saving">{{ saving ? '提交中…' : '确认重置' }}</button>
          </div>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const users = ref([])
const error = ref('')
const showCreate = ref(false)
const saving = ref(false)
const formError = ref('')
const createForm = reactive({ username: '', display_name: '', password: '', role: 'viewer' })
const resetUser = ref(null)
const resetPassword = ref('')
const resetError = ref('')

function formatTime(t) {
  return t ? t.replace('T', ' ').slice(0, 19) : '—'
}

async function load() {
  error.value = ''
  try {
    const data = await api('/users')
    users.value = data.items || []
  } catch (e) {
    error.value = e.message
  }
}

function openCreate() {
  formError.value = ''
  Object.assign(createForm, { username: '', display_name: '', password: '', role: 'viewer' })
  showCreate.value = true
}

async function submitCreate() {
  saving.value = true
  formError.value = ''
  try {
    await api('/users', { method: 'POST', body: JSON.stringify(createForm) })
    showCreate.value = false
    await load()
  } catch (e) {
    formError.value = e.message
  } finally {
    saving.value = false
  }
}

async function changeRole(u, role) {
  error.value = ''
  try {
    await api(`/users/${u.id}`, { method: 'PATCH', body: JSON.stringify({ role }) })
    await load()
  } catch (e) {
    error.value = e.message
    await load()
  }
}

async function toggleActive(u) {
  error.value = ''
  try {
    await api(`/users/${u.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !u.is_active }) })
    await load()
  } catch (e) {
    error.value = e.message
  }
}

function openReset(u) {
  resetUser.value = u
  resetPassword.value = ''
  resetError.value = ''
}

async function submitReset() {
  saving.value = true
  resetError.value = ''
  try {
    await api(`/users/${resetUser.value.id}`, { method: 'PATCH', body: JSON.stringify({ new_password: resetPassword.value }) })
    resetUser.value = null
  } catch (e) {
    resetError.value = e.message
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>
