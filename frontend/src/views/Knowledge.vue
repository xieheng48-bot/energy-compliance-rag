<template>
  <div class="page">
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">知识库文档</div>
          <div class="card-sub">支持同一文档多版本并存，问答默认只检索现行有效版本</div>
        </div>
        <button v-if="auth.canEdit" class="btn btn-primary" @click="openCreate">+ 新增文档</button>
      </div>

      <div class="form-row-3" style="margin-bottom: 14px">
        <div class="field">
          <label>关键词</label>
          <input v-model.trim="filters.keyword" class="input" placeholder="搜索标题 / 文档编号 / 场站" @keyup.enter="load" />
        </div>
        <div class="field">
          <label>专业领域</label>
          <select v-model="filters.specialty" class="select" @change="load">
            <option value="">全部专业</option>
            <option v-for="s in specialties" :key="s" :value="s">{{ s }}</option>
          </select>
        </div>
        <div class="field">
          <label>状态</label>
          <select v-model="filters.status" class="select" @change="load">
            <option value="">全部状态</option>
            <option value="effective">现行有效</option>
            <option value="abolished">已废止</option>
            <option value="draft">草稿</option>
          </select>
        </div>
      </div>

      <div v-if="error" class="alert" style="margin-bottom: 12px">{{ error }}</div>

      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>文档编号</th>
              <th>标题</th>
              <th>类型</th>
              <th>版本</th>
              <th>状态</th>
              <th>生效 / 废止</th>
              <th>专业</th>
              <th>适用场站</th>
              <th>条款数</th>
              <th style="text-align: right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="doc in items" :key="doc.doc_id + doc.version">
              <td><code style="font-size: 12px">{{ doc.doc_id }}</code></td>
              <td style="min-width: 220px">{{ doc.title }}</td>
              <td class="muted">{{ doc.doc_type }}</td>
              <td><span class="badge">v{{ doc.version }}</span></td>
              <td><span class="badge" :class="statusClass(doc.status)">{{ statusLabel(doc.status) }}</span></td>
              <td class="muted" style="white-space: nowrap">{{ doc.effective_date }} ~ {{ doc.expiry_date || '长期' }}</td>
              <td>{{ doc.specialty }}</td>
              <td class="muted">{{ doc.sites || '—' }}</td>
              <td>{{ doc.clause_count }}</td>
              <td style="text-align: right; white-space: nowrap">
                <button class="btn btn-sm" @click="openDetail(doc)">查看</button>
                <button v-if="auth.canEdit" class="btn btn-sm btn-danger" style="margin-left: 6px" @click="removeDoc(doc)">删除</button>
              </td>
            </tr>
            <tr v-if="!items.length">
              <td colspan="10" class="empty">没有符合条件的文档</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 文档详情 -->
    <div v-if="detail" class="modal-overlay" @click.self="detail = null">
      <div class="modal">
        <div class="modal-header">
          <div>
            <div class="card-title">{{ detail.title }}</div>
            <div class="card-sub">{{ detail.doc_id }} · v{{ detail.version }} · {{ detail.specialty }} · {{ detail.effective_date }}</div>
          </div>
          <button class="btn btn-sm btn-ghost" @click="detail = null">关闭</button>
        </div>
        <div class="modal-body">
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <span class="badge" :class="statusClass(detail.status)">{{ statusLabel(detail.status) }}</span>
            <span class="badge">{{ detail.doc_type }}</span>
            <span class="badge">版本 v{{ detail.version }}</span>
            <span class="badge badge-teal">适用：{{ detail.sites || '通用' }}</span>
            <span class="badge">{{ detail.source }}</span>
          </div>
          <div class="clause-list">
            <div v-for="(c, idx) in detail.clauses" :key="idx" class="clause-card">
              <div class="clause-heading">{{ c.heading || '正文' }}</div>
              <div style="line-height: 1.8; font-size: 13px; white-space: pre-wrap">{{ c.content }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 新增文档 -->
    <div v-if="showCreate" class="modal-overlay" @click.self="showCreate = false">
      <div class="modal">
        <div class="modal-header">
          <div class="card-title">新增 / 更新知识文档</div>
          <button class="btn btn-sm btn-ghost" @click="showCreate = false">关闭</button>
        </div>
        <form class="modal-body" @submit.prevent="submitCreate">
          <div v-if="formError" class="alert">{{ formError }}</div>
          <div class="tabs" style="margin-bottom: 2px">
            <button type="button" class="tab" :class="{ active: entryMode === 'manual' }" @click="entryMode = 'manual'">在线录入</button>
            <button type="button" class="tab" :class="{ active: entryMode === 'upload' }" @click="entryMode = 'upload'">上传文件（PDF / Word / Markdown / TXT）</button>
          </div>
          <div class="form-row">
            <div class="field">
              <label>文档编号 doc_id *</label>
              <input v-model.trim="form.doc_id" class="input" placeholder="ENERGY-SAFE-007" required />
            </div>
            <div class="field">
              <label>标题 *</label>
              <input v-model.trim="form.title" class="input" placeholder="新能源场站安全检查制度（示例）" required />
            </div>
          </div>
          <div class="form-row-3">
            <div class="field">
              <label>版本 *</label>
              <input v-model.trim="form.version" class="input" placeholder="1.0" required />
            </div>
            <div class="field">
              <label>生效日期 *</label>
              <input v-model="form.effective_date" type="date" class="input" required />
            </div>
            <div class="field">
              <label>废止日期</label>
              <input v-model="form.expiry_date" type="date" class="input" />
            </div>
          </div>
          <div class="form-row-3">
            <div class="field">
              <label>状态</label>
              <select v-model="form.status" class="select">
                <option value="effective">现行有效</option>
                <option value="draft">草稿</option>
                <option value="abolished">已废止</option>
              </select>
            </div>
            <div class="field">
              <label>专业领域</label>
              <input v-model.trim="form.specialty" class="input" placeholder="作业安全" />
            </div>
            <div class="field">
              <label>适用场站（逗号分隔）</label>
              <input v-model.trim="form.sites" class="input" placeholder="光伏,风电,储能,通用" />
            </div>
          </div>
          <div class="form-row">
            <div class="field">
              <label>文档类型</label>
              <input v-model.trim="form.doc_type" class="input" placeholder="企业制度" />
            </div>
            <div class="field">
              <label>来源</label>
              <input v-model.trim="form.source" class="input" placeholder="手动录入" />
            </div>
          </div>
          <div v-if="entryMode === 'manual'" class="field">
            <label>正文 *（Markdown 或纯文本，按“第X条”自动切分条款）</label>
            <textarea v-model="form.content" class="textarea" style="min-height: 180px" placeholder="## 第一章 总则&#10;### 第一条 ..." required></textarea>
          </div>
          <div v-else class="field">
            <label>上传文件 *（单个文件 ≤ 20MB；扫描件 PDF 请先 OCR）</label>
            <input type="file" class="input" accept=".pdf,.docx,.md,.markdown,.txt" @change="onFileChange" />
            <div class="citation-meta" style="margin-top: 4px">
              {{ selectedFile ? '已选择：' + selectedFile.name + '（' + Math.max(1, Math.round(selectedFile.size / 1024)) + ' KB）' : '支持 PDF、Word(.docx)、Markdown、TXT；系统自动解析并按“第X条”切分入库。' }}
            </div>
          </div>
          <div class="modal-footer" style="padding: 0; border: none; background: transparent">
            <button type="button" class="btn" @click="showCreate = false">取消</button>
            <button type="submit" class="btn btn-primary" :disabled="saving">{{ saving ? '入库中…' : '保存并入库' }}</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const items = ref([])
const specialties = ref([])
const filters = reactive({ keyword: '', specialty: '', status: '' })
const error = ref('')
const detail = ref(null)
const showCreate = ref(false)
const entryMode = ref('manual')
const selectedFile = ref(null)
const saving = ref(false)
const formError = ref('')
const today = new Date().toISOString().slice(0, 10)
const form = reactive({
  doc_id: '',
  title: '',
  doc_type: '企业制度',
  version: '1.0',
  effective_date: today,
  expiry_date: '',
  status: 'effective',
  specialty: '作业安全',
  sites: '通用',
  source: '手动录入',
  content: '',
})

function statusLabel(status) {
  return { effective: '现行有效', abolished: '已废止', draft: '草稿' }[status] || status
}
function statusClass(status) {
  return { effective: 'badge-green', abolished: 'badge-red', draft: 'badge-amber' }[status] || ''
}

async function load() {
  error.value = ''
  try {
    const params = new URLSearchParams()
    if (filters.keyword) params.set('keyword', filters.keyword)
    if (filters.specialty) params.set('specialty', filters.specialty)
    if (filters.status) params.set('status', filters.status)
    const data = await api('/documents?' + params.toString())
    items.value = data.items
  } catch (e) {
    error.value = e.message
  }
}

async function loadMeta() {
  try {
    const s = await api('/stats')
    specialties.value = s.specialties || []
  } catch {
    /* ignore */
  }
}

async function openDetail(doc) {
  try {
    detail.value = await api(`/documents/${encodeURIComponent(doc.doc_id)}?version=${encodeURIComponent(doc.version)}`)
  } catch (e) {
    error.value = e.message
  }
}

function openCreate() {
  formError.value = ''
  entryMode.value = 'manual'
  selectedFile.value = null
  Object.assign(form, {
    doc_id: '',
    title: '',
    doc_type: '企业制度',
    version: '1.0',
    effective_date: today,
    expiry_date: '',
    status: 'effective',
    specialty: '作业安全',
    sites: '通用',
    source: '手动录入',
    content: '',
  })
  showCreate.value = true
}

function onFileChange(e) {
  selectedFile.value = e.target.files && e.target.files[0] ? e.target.files[0] : null
}

async function submitCreate() {
  formError.value = ''
  if (entryMode.value === 'upload' && !selectedFile.value) {
    formError.value = '请选择要上传的文件'
    return
  }
  saving.value = true
  try {
    if (entryMode.value === 'upload') {
      const fd = new FormData()
      for (const key of ['doc_id', 'title', 'doc_type', 'version', 'effective_date', 'expiry_date', 'status', 'specialty', 'sites', 'source']) {
        fd.append(key, form[key] || '')
      }
      if (form.source === '手动录入') fd.set('source', selectedFile.value.name)
      fd.append('file', selectedFile.value)
      await api('/documents/upload', { method: 'POST', body: fd })
    } else {
      const payload = { ...form }
      if (!payload.expiry_date) payload.expiry_date = null
      await api('/documents', { method: 'POST', body: JSON.stringify(payload) })
    }
    showCreate.value = false
    await load()
    await loadMeta()
  } catch (e) {
    formError.value = e.message
  } finally {
    saving.value = false
  }
}

async function removeDoc(doc) {
  if (!window.confirm(`确认删除《${doc.title}》v${doc.version}？该操作会同时删除其条款切片。`)) return
  try {
    await api(`/documents/${encodeURIComponent(doc.doc_id)}?version=${encodeURIComponent(doc.version)}`, { method: 'DELETE' })
    await load()
  } catch (e) {
    error.value = e.message
  }
}

onMounted(async () => {
  await loadMeta()
  await load()
})
</script>
