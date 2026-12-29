<template>
  <div class="page">
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">金标集回归评测</div>
          <div class="card-sub">覆盖条款问答、版本有效性、无答案拒答与干扰问题；每次运行记录指标与明细</div>
        </div>
        <div style="display: flex; gap: 10px; align-items: center">
          <input v-model="asOf" type="date" class="input" style="width: 160px" title="评测基准日期" />
          <button class="btn btn-primary" :disabled="running" @click="runEval">{{ running ? '评测运行中…' : '运行评测' }}</button>
        </div>
      </div>
      <div v-if="error" class="alert">{{ error }}</div>
      <div v-if="!latest" class="empty">尚未运行评测，点击右上角“运行评测”生成首份报告</div>
      <template v-else>
        <div class="grid-4" style="margin-bottom: 4px">
          <div class="card stat-card" style="box-shadow: none; background: var(--surface-2)">
            <div class="stat-label">端到端通过率</div>
            <div class="stat-value">{{ pct(latest.metrics.e2e_accuracy) }}</div>
            <div class="stat-foot">{{ latest.total }} 条用例 · {{ latest.created_at || '' }}</div>
          </div>
          <div class="card stat-card" style="box-shadow: none; background: var(--surface-2)">
            <div class="stat-label">条款检索召回</div>
            <div class="stat-value">{{ pct(latest.metrics.retrieval_recall) }}</div>
            <div class="stat-foot">Top-K 是否命中期望文档与条款</div>
          </div>
          <div class="card stat-card" style="box-shadow: none; background: var(--surface-2)">
            <div class="stat-label">引用准确率</div>
            <div class="stat-value">{{ pct(latest.metrics.citation_accuracy) }}</div>
            <div class="stat-foot">答案引用是否落到期望条款与版本</div>
          </div>
          <div class="card stat-card" style="box-shadow: none; background: var(--surface-2)">
            <div class="stat-label">拒答准确率</div>
            <div class="stat-value">{{ pct(latest.metrics.refusal_accuracy) }}</div>
            <div class="stat-foot">无答案问题是否正确拒答</div>
          </div>
        </div>
        <div class="citation-meta" style="margin-top: 10px">平均耗时 {{ latest.metrics.avg_latency_ms }} ms · 可回答用例 {{ latest.metrics.answerable_cases }} 条 · 拒答用例 {{ latest.metrics.refusal_cases }} 条</div>
      </template>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">评测明细</div>
        <span v-if="latest" class="badge badge-teal">run #{{ latest.run_id }}</span>
      </div>
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>用例</th>
              <th>问题</th>
              <th>期望</th>
              <th>实际模式</th>
              <th>检索命中</th>
              <th>引用命中</th>
              <th>引用条款</th>
              <th>结果</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in latest?.details || []" :key="d.id">
              <td><code style="font-size: 12px">{{ d.id }}</code></td>
              <td style="min-width: 240px">{{ d.question }}</td>
              <td class="muted">
                <span v-if="d.expected_behavior === 'refuse'">拒答</span>
                <span v-else>{{ d.expected_doc_id }} / {{ d.expected_clause }}<template v-if="d.expected_version"> / v{{ d.expected_version }}</template></span>
              </td>
              <td><span class="badge" :class="modeClass(d.actual_mode)">{{ modeLabel(d.actual_mode) }}</span></td>
              <td><span v-if="d.retrieval_hit === null" class="muted">—</span><span v-else>{{ d.retrieval_hit ? '✓' : '✗' }}</span></td>
              <td><span v-if="d.citation_hit === null" class="muted">—</span><span v-else>{{ d.citation_hit ? '✓' : '✗' }}</span></td>
              <td>
                <span v-for="c in d.citations || []" :key="c.doc_id + c.clause_no + c.version" class="badge badge-teal" style="margin-right: 4px">
                  {{ c.clause_no }} · v{{ c.version }}
                </span>
                <span v-if="!(d.citations || []).length" class="muted">—</span>
              </td>
              <td><span class="badge" :class="d.passed ? 'badge-green' : 'badge-red'">{{ d.passed ? '通过' : '失败' }}</span></td>
            </tr>
            <tr v-if="!latest || !(latest.details || []).length">
              <td colspan="8" class="empty">暂无评测明细</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">金标集（{{ golden.length }} 条）</div>
          <div class="card-sub">data/golden_set.jsonl · 可在文件中继续补充用例</div>
        </div>
      </div>
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr><th>ID</th><th>问题</th><th>期望行为</th><th>期望文档</th><th>期望条款</th><th>期望版本</th><th>as_of</th></tr>
          </thead>
          <tbody>
            <tr v-for="g in golden" :key="g.id">
              <td><code style="font-size: 12px">{{ g.id }}</code></td>
              <td>{{ g.question }}</td>
              <td><span class="badge" :class="g.expected_behavior === 'refuse' ? 'badge-red' : 'badge-blue'">{{ g.expected_behavior === 'refuse' ? '拒答' : '回答' }}</span></td>
              <td class="muted">{{ g.expected_doc_id || '—' }}</td>
              <td class="muted">{{ g.expected_clause || '—' }}</td>
              <td class="muted">{{ g.expected_version ? 'v' + g.expected_version : '—' }}</td>
              <td class="muted">{{ g.as_of || '默认' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'

const latest = ref(null)
const golden = ref([])
const running = ref(false)
const error = ref('')
const asOf = ref('')

function pct(v) {
  return Math.round((v || 0) * 100) + '%'
}
function modeLabel(mode) {
  return { llm: '大模型生成', extractive: '抽取式回答', refusal: '明确拒答' }[mode] || mode
}
function modeClass(mode) {
  return { llm: 'badge-blue', extractive: 'badge-amber', refusal: 'badge-red' }[mode] || ''
}

async function load() {
  try {
    const [ev, g] = await Promise.all([api('/eval/latest'), api('/eval/golden')])
    latest.value = ev.metrics ? ev : null
    golden.value = g.items || []
  } catch (e) {
    error.value = e.message
  }
}

async function runEval() {
  running.value = true
  error.value = ''
  try {
    const payload = {}
    if (asOf.value) payload.as_of = asOf.value
    await api('/eval/run', { method: 'POST', body: JSON.stringify(payload) })
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    running.value = false
  }
}

onMounted(load)
</script>
