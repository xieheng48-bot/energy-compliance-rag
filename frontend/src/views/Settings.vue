<template>
  <div class="page">
    <div class="card">
      <div class="tabs" style="margin-bottom: 0">
        <button v-for="t in tabs" :key="t.key" class="tab" :class="{ active: activeTab === t.key }" @click="activeTab = t.key">{{ t.label }}</button>
      </div>

      <div v-if="error" class="alert" style="margin-top: 16px">{{ error }}</div>

      <div v-if="overview" style="padding-top: 18px">
        <!-- 系统状态 -->
        <template v-if="activeTab === 'system'">
          <div class="grid-3">
            <div class="card stat-card" style="box-shadow: none; background: var(--surface-2)">
              <div class="stat-label">应用版本</div>
              <div class="stat-value" style="font-size: 22px">{{ overview.app_name }}</div>
              <div class="stat-foot">Version {{ overview.version }}</div>
            </div>
            <div class="card stat-card" style="box-shadow: none; background: var(--surface-2)">
              <div class="stat-label">知识库规模</div>
              <div class="stat-value" style="font-size: 22px">{{ overview.storage.documents }} 份 / {{ overview.storage.clauses }} 条</div>
              <div class="stat-foot">文档版本数 / 条款切片数</div>
            </div>
            <div class="card stat-card" style="box-shadow: none; background: var(--surface-2)">
              <div class="stat-label">大模型状态</div>
              <div class="stat-value" style="font-size: 22px">{{ overview.llm.configured ? '已接入' : '未配置（抽取式）' }}</div>
              <div class="stat-foot">{{ overview.llm.configured ? overview.llm.model : '自动降级为原文抽取，仍可溯源' }}</div>
            </div>
          </div>
          <dl class="kv-list" style="margin-top: 18px">
            <dt>组织名称</dt><dd>{{ overview.organization_name }}</dd>
            <dt>应用名称</dt><dd>{{ overview.app_name }} v{{ overview.version }}</dd>
            <dt>存储方式</dt><dd>{{ overview.storage.type }}（{{ overview.storage.data_dir }}）</dd>
            <dt>账号规模</dt><dd>{{ overview.storage.users }} 个企业账号</dd>
            <dt>鉴权方式</dt><dd>{{ overview.security.auth }}</dd>
            <dt>密码策略</dt><dd>{{ overview.security.password_policy }}</dd>
            <dt>角色权限</dt><dd>{{ overview.security.rbac }}</dd>
            <dt>审计记录</dt><dd>{{ overview.security.audit }}</dd>
            <dt>运行模式</dt><dd>支持 Docker Compose 与 Kubernetes 内网私有化部署</dd>
          </dl>
        </template>

        <!-- 模型与检索 -->
        <template v-if="activeTab === 'retrieval'">
          <div class="grid-2">
            <div>
              <div class="card-title" style="margin-bottom: 10px">检索配置</div>
              <dl class="kv-list">
                <dt>检索策略</dt><dd>{{ overview.retrieval.strategy }}</dd>
                <dt>Top-K</dt><dd>{{ overview.retrieval.top_k }}</dd>
                <dt>拒答阈值</dt><dd>{{ overview.retrieval.refusal_threshold }}</dd>
                <dt>最大证据条款数</dt><dd>{{ overview.retrieval.max_evidence_clauses }}</dd>
              </dl>
            </div>
            <div>
              <div class="card-title" style="margin-bottom: 10px">生成与降级</div>
              <dl class="kv-list">
                <dt>LLM 接口</dt><dd>{{ overview.llm.base_url || '未配置（离线/抽取式模式）' }}</dd>
                <dt>模型名称</dt><dd>{{ overview.llm.model || '—' }}</dd>
                <dt>校验策略</dt><dd>在线引用校验 + 抽取式降级</dd>
                <dt>版本策略</dt><dd>按生效/废止日期过滤，支持 as_of 历史查询</dd>
              </dl>
              <div class="alert alert-info" style="margin-top: 14px">
                通过环境变量 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL 接入 OpenAI 兼容接口；未配置时自动使用抽取式回答，全程离线可用。
              </div>
            </div>
          </div>
          <div style="margin-top: 18px">
            <div class="card-title" style="margin-bottom: 8px">接入本地 / 私有化模型示例</div>
            <pre class="code-block"># .env（OpenAI 兼容接口，可指向本地 vLLM / Ollama / 网关）
LLM_BASE_URL=http://ollama:11434/v1
LLM_MODEL=qwen2.5:7b
LLM_API_KEY=
REFUSAL_THRESHOLD=0.32
RETRIEVAL_TOP_K=5</pre>
          </div>
        </template>

        <!-- 部署运维 -->
        <template v-if="activeTab === 'deploy'">
          <div class="grid-2">
            <div>
              <div class="card-title" style="margin-bottom: 8px">Docker Compose 一键部署</div>
              <pre class="code-block">cp .env.example .env
docker compose -f deploy/docker-compose.yml up -d --build
# 访问 http://localhost:8080
# 后端健康检查 http://localhost:8000/api/health</pre>
              <div class="card-title" style="margin: 16px 0 8px">Kubernetes 部署</div>
              <pre class="code-block">kubectl apply -f deploy/k8s/namespace.yaml
kubectl apply -f deploy/k8s/backend.yaml
kubectl apply -f deploy/k8s/frontend.yaml
kubectl apply -f deploy/k8s/ingress.yaml</pre>
            </div>
            <div>
              <div class="card-title" style="margin-bottom: 8px">内网 / 离线交付要点</div>
              <div style="display: flex; flex-direction: column; gap: 10px; font-size: 13px; color: var(--text-2)">
                <div class="citation-item"><b>1. 离线镜像</b>：在联网环境构建后 docker save 导出，内网 docker load 导入</div>
                <div class="citation-item"><b>2. 数据不出域</b>：知识库、问答日志、评测结果全部落本地 SQLite/PostgreSQL 与本地磁盘</div>
                <div class="citation-item"><b>3. 本地模型</b>：对接内网 vLLM / Ollama；模型不可用时自动降级为抽取式回答</div>
                <div class="citation-item"><b>4. 资料更新</b>：管理端新增/替换文档版本后自动重建条款索引，无需重训模型</div>
                <div class="citation-item"><b>5. 灰度与回滚</b>：通过镜像 tag 与 K8s Deployment 滚动更新，保留上一版本镜像快速回滚</div>
              </div>
            </div>
          </div>
        </template>

        <!-- 接口与鉴权 -->
        <template v-if="activeTab === 'api'">
          <div class="grid-2">
            <div>
              <div class="card-title" style="margin-bottom: 10px">核心 REST API</div>
              <div class="clause-list">
                <div v-for="ep in overview.api_endpoints" :key="ep" class="clause-card" style="padding: 9px 12px">
                  <code style="font-size: 12px">{{ ep }}</code>
                </div>
              </div>
            </div>
            <div>
              <div class="card-title" style="margin-bottom: 8px">调用示例</div>
              <pre class="code-block">TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"<管理员用户名>","password":"<管理员密码>"}' \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s -X POST http://localhost:8000/api/qa/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"高处作业坠落高度基准面几米需要办理高处作业票？"}'</pre>
              <div class="alert alert-amber" style="margin-top: 12px">
                生产环境请务必通过环境变量修改 AUTH_SECRET，并通过 Nginx/Ingress 启用 HTTPS；首次部署建议在登录页完成企业管理员初始化，再在“用户与权限”中为团队成员分配独立账号。
              </div>
            </div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'

const overview = ref(null)
const error = ref('')
const activeTab = ref('system')
const tabs = [
  { key: 'system', label: '系统状态' },
  { key: 'retrieval', label: '模型与检索' },
  { key: 'deploy', label: '部署与运维' },
  { key: 'api', label: '接口与鉴权' },
]

onMounted(async () => {
  try {
    overview.value = await api('/settings/overview')
  } catch (e) {
    error.value = e.message
  }
})
</script>
