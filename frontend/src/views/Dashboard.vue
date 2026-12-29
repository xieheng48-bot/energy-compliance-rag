<template>
  <div class="page">
    <div v-if="error" class="alert">{{ error }}</div>

    <div class="grid-4">
      <div class="card stat-card">
        <div class="stat-label">知识库文档 <span class="stat-icon">▤</span></div>
        <div class="stat-value">{{ stats.documents ?? '--' }}</div>
        <div class="stat-foot">含现行有效与历史版本</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">条款切片 <span class="stat-icon blue">≡</span></div>
        <div class="stat-value">{{ stats.clauses ?? '--' }}</div>
        <div class="stat-foot">按“章—节—条款”结构化切分</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">累计问答 <span class="stat-icon amber">⌕</span></div>
        <div class="stat-value">{{ stats.qa_count ?? '--' }}</div>
        <div class="stat-foot">含生成、抽取式与拒答记录</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">评测端到端通过率 <span class="stat-icon green">✓</span></div>
        <div class="stat-value">{{ formatPct(stats.latest_eval?.e2e_accuracy) }}</div>
        <div class="stat-foot">金标集 {{ stats.latest_eval?.total ?? '--' }} 条 · 引用/拒答/版本</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">快速提问</div>
            <div class="card-sub">直接输入现场安全问题，或点击示例问题体验</div>
          </div>
        </div>
        <div class="field">
          <textarea
            v-model="question"
            class="textarea ask-textarea"
            placeholder="例如：高处作业坠落高度基准面几米需要办理高处作业票？"
            @keydown.ctrl.enter="goAsk"
          ></textarea>
        </div>
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 12px; flex-wrap: wrap">
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <span v-for="q in samples" :key="q" class="sample-chip" @click="question = q">{{ q.slice(0, 16) }}…</span>
          </div>
          <button class="btn btn-primary" @click="goAsk">进入问答 →</button>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">回答模式分布</div>
            <div class="card-sub">生成 / 抽取式降级 / 拒答 占比</div>
          </div>
          <router-link to="/evaluation" class="btn btn-sm">查看评测</router-link>
        </div>
        <template v-if="modeRows.length">
          <div v-for="row in modeRows" :key="row.key" class="bar-row">
            <div class="bar-label">{{ row.label }}</div>
            <div class="bar-track">
              <div class="bar-fill" :class="row.cls" :style="{ width: row.pct + '%' }"></div>
            </div>
            <div class="bar-value">{{ row.count }}</div>
          </div>
        </template>
        <div v-else class="empty">暂无问答记录，先去提一个问题吧</div>
        <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 16px">
          <div class="citation-item" style="background: #fff">
            <div class="citation-meta">平均耗时</div>
            <div style="font-size: 20px; font-weight: 700">{{ stats.latest_eval?.avg_latency_ms ?? '--' }}<span style="font-size: 11px; font-weight: 400"> ms</span></div>
          </div>
          <div class="citation-item" style="background: #fff">
            <div class="citation-meta">引用准确率</div>
            <div style="font-size: 20px; font-weight: 700">{{ formatPct(stats.latest_eval?.citation_accuracy) }}</div>
          </div>
          <div class="citation-item" style="background: #fff">
            <div class="citation-meta">拒答准确率</div>
            <div style="font-size: 20px; font-weight: 700">{{ formatPct(stats.latest_eval?.refusal_accuracy) }}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">最近问答记录</div>
          <div class="card-sub">所有问答均记录 trace_id、模式、引用与耗时，便于审计追溯</div>
        </div>
        <router-link to="/qa" class="btn btn-sm btn-primary">去提问</router-link>
      </div>
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>时间</th>
              <th>提问</th>
              <th>模式</th>
              <th>Top 分数</th>
              <th>耗时</th>
              <th>引用条款</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="log in stats.recent_logs" :key="log.trace_id">
              <td class="muted">{{ (log.created_at || '').replace('T', ' ').slice(0, 19) }}</td>
              <td style="max-width: 360px">{{ log.question }}</td>
              <td><span class="badge" :class="modeClass(log.mode)">{{ modeLabel(log.mode) }}</span></td>
              <td>{{ log.top_score }}</td>
              <td>{{ log.latency_ms }} ms</td>
              <td>
                <span v-for="c in log.citations.slice(0, 2)" :key="c.doc_id + c.clause_no" class="badge badge-teal" style="margin-right: 4px">
                  {{ c.clause_no }} · v{{ c.version }}
                </span>
                <span v-if="!log.citations.length" class="muted">—</span>
              </td>
            </tr>
            <tr v-if="!stats.recent_logs || !stats.recent_logs.length">
              <td colspan="6" class="empty">暂无问答记录</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'

const router = useRouter()
const stats = ref({})
const question = ref('')
const error = ref('')
const samples = [
  '高处作业坠落高度基准面几米需要办理高处作业票？',
  '停电作业需要落实哪五项安全措施？',
  '储能电池舱出现温度异常升高、冒烟或异味时应该怎么处置？',
]

const modeRows = computed(() => {
  const map = { llm: 0, extractive: 0, refusal: 0 }
  for (const item of stats.value.mode_distribution || []) map[item.mode] = item.count
  const total = Math.max(1, Object.values(map).reduce((a, b) => a + b, 0))
  return [
    { key: 'llm', label: '大模型生成', count: map.llm, pct: Math.round((map.llm / total) * 100), cls: '' },
    { key: 'extractive', label: '抽取式降级', count: map.extractive, pct: Math.round((map.extractive / total) * 100), cls: 'amber' },
    { key: 'refusal', label: '明确拒答', count: map.refusal, pct: Math.round((map.refusal / total) * 100), cls: 'red' },
  ]
})

function formatPct(v) {
  if (v === null || v === undefined) return '--'
  return Math.round(v * 100) + '%'
}
function modeLabel(mode) {
  return { llm: '大模型生成', extractive: '抽取式回答', refusal: '拒答' }[mode] || mode
}
function modeClass(mode) {
  return { llm: 'badge-blue', extractive: 'badge-amber', refusal: 'badge-red' }[mode] || ''
}
function goAsk() {
  router.push({ path: '/qa', query: question.value ? { q: question.value } : {} })
}

async function load() {
  try {
    stats.value = await api('/stats')
  } catch (e) {
    error.value = e.message
  }
}
onMounted(load)
</script>
