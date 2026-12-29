<template>
  <div class="page">
    <div class="qa-layout">
      <div style="display: flex; flex-direction: column; gap: 18px; min-width: 0">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">现场安全合规提问</div>
              <div class="card-sub">系统只在检索到足够证据时回答，并强制给出条款级引用；证据不足会明确拒答</div>
            </div>
          </div>

          <div class="form-row-3" style="margin-bottom: 12px">
            <div class="field">
              <label>场站 / 业务类型</label>
              <select v-model="form.site" class="select">
                <option value="">全部场站</option>
                <option v-for="s in stats.sites || []" :key="s" :value="s">{{ s }}</option>
              </select>
            </div>
            <div class="field">
              <label>专业领域</label>
              <select v-model="form.specialty" class="select">
                <option value="">全部专业</option>
                <option v-for="s in stats.specialties || []" :key="s" :value="s">{{ s }}</option>
              </select>
            </div>
            <div class="field">
              <label>规则生效日期（可选）</label>
              <input v-model="form.as_of" type="date" class="input" />
            </div>
          </div>

          <div class="field">
            <textarea
              v-model="form.question"
              class="textarea ask-textarea"
              placeholder="请输入现场安全合规问题，例如：进入受限空间前气体检测的氧气含量要求是多少？"
              @keydown.ctrl.enter="ask"
            ></textarea>
          </div>

          <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 12px; flex-wrap: wrap">
            <div style="display: flex; gap: 8px; flex-wrap: wrap">
              <span v-for="q in samples" :key="q" class="sample-chip" @click="form.question = q">{{ q }}</span>
            </div>
            <button class="btn btn-primary" :disabled="loading || !form.question.trim()" @click="ask">
              {{ loading ? '检索与校验中…' : '提问（Ctrl + Enter）' }}
            </button>
          </div>
          <div v-if="error" class="alert" style="margin-top: 12px">{{ error }}</div>
        </div>

        <div v-if="result" class="card">
          <div class="card-header">
            <div>
              <div class="card-title">
                回答结果
                <span class="badge mode-badge" :class="modeClass(result.mode)">{{ modeLabel(result.mode) }}</span>
              </div>
              <div class="card-sub">trace_id: {{ result.trace_id }} · 耗时 {{ result.latency_ms }} ms · Top 分数 {{ result.top_score }}</div>
            </div>
            <div v-if="result.citations.length" class="badge badge-teal">{{ result.citations.length }} 条依据</div>
          </div>

          <div v-if="result.mode === 'refusal'" class="alert alert-amber" style="margin-bottom: 12px">
            <strong>证据不足，系统拒绝推测回答。</strong>
            <ul v-if="result.suggestions?.length" style="margin: 6px 0 0; padding-left: 18px">
              <li v-for="s in result.suggestions" :key="s">{{ s }}</li>
            </ul>
          </div>

          <div class="answer-box">{{ result.answer }}</div>

          <div v-if="result.citations.length" style="margin-top: 18px">
            <div style="font-weight: 700; font-size: 13px; margin-bottom: 8px">引用条款与依据</div>
            <div class="clause-list">
              <div v-for="c in result.citations" :key="c.doc_id + c.version + c.clause_no" class="citation-item">
                <div class="citation-head">
                  <span class="citation-title">《{{ c.title }}》</span>
                  <span class="badge badge-teal">{{ c.clause_no }}</span>
                  <span class="badge" :class="statusClass(c.status)">{{ statusLabel(c.status) }}</span>
                  <span class="badge">v{{ c.version }}</span>
                  <span class="citation-meta">生效日期 {{ c.effective_date }} · {{ c.doc_id }} · 相似度 {{ c.score }}</span>
                </div>
                <div class="citation-content">{{ c.content }}</div>
              </div>
            </div>
          </div>

          <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 16px; flex-wrap: wrap">
            <div class="citation-meta">{{ result.disclaimer }}</div>
            <div style="display: flex; gap: 8px; align-items: center">
              <span v-if="feedbackMessage" class="citation-meta">{{ feedbackMessage }}</span>
              <button class="btn btn-sm" :disabled="feedbackSent" @click="sendFeedback('helpful')">有帮助</button>
              <button class="btn btn-sm" :disabled="feedbackSent" @click="sendFeedback('unhelpful')">需改进</button>
            </div>
          </div>
        </div>

        <div v-else class="card">
          <div class="empty">
            <div style="font-size: 28px; margin-bottom: 8px">⌕</div>
            输入问题后点击“提问”，系统会展示答案、回答模式与引用条款
          </div>
        </div>
      </div>

      <div style="display: flex; flex-direction: column; gap: 18px">
        <div class="card">
          <div class="card-title" style="margin-bottom: 10px">可信回答机制</div>
          <div style="display: flex; flex-direction: column; gap: 12px; font-size: 12px; color: var(--text-2)">
            <div><span class="badge badge-teal">1</span> <b>混合检索</b><br />BM25 + TF-IDF + 字符 n-gram，兼顾条款号/数字精确匹配与语义召回</div>
            <div><span class="badge badge-teal">2</span> <b>阈值拒答</b><br />证据匹配度不足时直接拒答，并提示需要补充的作业条件</div>
            <div><span class="badge badge-teal">3</span> <b>在线引用校验</b><br />校验条款号、原文依据与重合度，不通过则降级为原文抽取</div>
            <div><span class="badge badge-teal">4</span> <b>版本时效过滤</b><br />按生效/废止日期筛选现行有效版本，支持指定历史日期查询</div>
          </div>
        </div>

        <div class="card">
          <div class="card-title" style="margin-bottom: 10px">示例问题</div>
          <div style="display: flex; flex-direction: column; gap: 8px">
            <div v-for="q in samples" :key="q" class="sample-chip" style="justify-content: flex-start; text-align: left" @click="form.question = q; ask()">
              {{ q }}
            </div>
          </div>
        </div>

        <div class="card" style="background: #f8fafc">
          <div class="card-title" style="margin-bottom: 8px; font-size: 13px">数据与合规说明</div>
          <div style="font-size: 12px; color: var(--text-3); line-height: 1.7">
            知识库支持企业上传并维护现行有效的制度、规程与 SOP；系统默认按生效/废止日期过滤版本，所有回答保留来源与审计记录，正式作业请以企业发布文本及安全管理人员确认为准。
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'

const route = useRoute()
const stats = ref({})
const form = reactive({ question: '', site: '', specialty: '', as_of: '' })
const loading = ref(false)
const error = ref('')
const result = ref(null)
const feedbackSent = ref(false)
const feedbackMessage = ref('')

const samples = [
  '高处作业坠落高度基准面几米需要办理高处作业票？',
  '动火作业前需要做哪些安全措施，作业结束后要检查多久？',
  '停电作业需要落实哪五项安全措施？',
  '10kV设备不停电时的安全距离是多少米？',
]

function modeLabel(mode) {
  return { llm: '大模型生成', extractive: '抽取式回答', refusal: '明确拒答' }[mode] || mode
}
function modeClass(mode) {
  return { llm: 'badge-blue', extractive: 'badge-amber', refusal: 'badge-red' }[mode] || ''
}
function statusLabel(status) {
  return { effective: '现行有效', abolished: '已废止', draft: '草稿' }[status] || status
}
function statusClass(status) {
  return { effective: 'badge-green', abolished: 'badge-red', draft: 'badge-amber' }[status] || ''
}

async function ask() {
  const q = form.question.trim()
  if (!q) return
  loading.value = true
  error.value = ''
  feedbackSent.value = false
  feedbackMessage.value = ''
  try {
    const payload = { question: q }
    if (form.site) payload.site = form.site
    if (form.specialty) payload.specialty = form.specialty
    if (form.as_of) payload.as_of = form.as_of
    result.value = await api('/qa/ask', { method: 'POST', body: JSON.stringify(payload) })
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function sendFeedback(rating) {
  if (!result.value) return
  try {
    await api(`/qa/${result.value.trace_id}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ rating, comment: '' }),
    })
    feedbackSent.value = true
    feedbackMessage.value = '感谢反馈，已记录用于评测改进'
  } catch (e) {
    feedbackMessage.value = e.message
  }
}

onMounted(async () => {
  try {
    stats.value = await api('/stats')
  } catch (e) {
    error.value = e.message
  }
  if (route.query.q) {
    form.question = String(route.query.q)
    ask()
  }
})
</script>
