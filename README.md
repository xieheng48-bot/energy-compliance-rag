# 能源企业安全合规知识库问答系统（Enterprise RAG）

面向能源企业（电力、石化、新能源场站）一线班组与安全管理人员的**安全合规知识库问答平台**。项目围绕“高合规、强溯源、宁拒勿错、内网可用”设计，提供条款级知识库、混合检索与拒答、在线引用校验、版本时效控制、抽取式降级、金标集评测、企业账号与权限管理、文件上传入库、Vue 3 企业级管理端与 Docker / Kubernetes 私有化部署。

> ⚠️ **预置模板说明**：仓库 `data/policies/` 中的文档为系统预置的示例模板文本，用于初始化演示与回归验证，**不代表任何正式法规、标准或企业制度**。企业使用前请通过“知识库管理 → 新增/上传文档”替换为获授权的现行有效资料，并重新构建评测集与阈值。

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-3.5-42b883?logo=vue.js&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![K8s](https://img.shields.io/badge/Kubernetes-ready-326CE5?logo=kubernetes&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 项目亮点

| 能力 | 实现说明 |
|---|---|
| 企业账号与权限 | 首次部署通过“初始化企业管理员”页面创建首个管理员，无默认密码；支持 admin（系统管理+知识库）/ editor（知识库维护）/ viewer（只读问答）三级角色、成员管理、启停用、重置密码、个人修改密码 |
| 登录安全 | PBKDF2-HMAC-SHA256（120,000 次迭代）+ 随机盐；HMAC 签名 Token；密码强度校验；连续 5 次登录失败锁定 5 分钟 |
| 条款级知识库 | PDF / Word / Markdown / TXT 解析与文件上传入库，按“章—节—条款（第X条）”父子分块，保留文档号、条款号、版本、生效/废止日期、适用场站与专业等元数据 |
| 混合检索 | BM25 + TF-IDF + 字符 n-gram 三路融合（纯 Python 可离线运行），带问题覆盖度惩罚；生产可无缝替换为 Milvus / Elasticsearch 稀疏+稠密混合检索 |
| 阈值拒答 | 基于匹配分数与问题覆盖度双重判断，证据不足时明确拒答并给出补充建议，不编造条款 |
| 在线引用校验 | 校验生成答案中的条款号是否存在于检索证据、回答与证据的重合度；校验失败自动降级为抽取式原文回答 |
| 版本时效控制 | 同一 `doc_id` 支持多版本并存；默认只检索当前日期现行有效版本，支持 `as_of` 指定历史日期查询，自动过滤已废止版本 |
| 抽取式降级 | 未配置大模型 / 模型异常 / 引用校验失败时，直接返回原文条款、来源与版本，离线仍可用、可溯源 |
| 可观测与审计 | 每次问答记录 `trace_id`、模式、Top 分数、耗时、引用 JSON、用户与反馈，支持审计追溯 |
| 评测与回归 | 预置 14 条回归测试集（条款问答、版本切换、无答案拒答、干扰问题），提供检索召回、引用准确率、拒答准确率、端到端通过率指标，可接入 CI |
| 企业级前端 | Vue 3 + Pinia + Vue Router：初始化/登录、运行总览、智能问答（引用/拒答提示/版本徽标/反馈）、知识库管理（在线录入 + 文件上传）、评测中心、系统设置、用户与权限页面 |
| 私有化部署 | Docker Compose 一键启动、Kubernetes 清单（滚动更新/健康检查/PVC）、Nginx 反向代理、内网离线镜像交付说明 |

## 预置回归集结果

在当前仓库自带的 14 条回归测试集（`data/golden_set.jsonl`，基于预置模板文档）上：

| 指标 | 结果 |
|---|---:|
| 条款检索召回率（Retrieval Recall） | 100% |
| 引用准确率（Citation Accuracy，含版本校验） | 100% |
| 拒答准确率（Refusal Accuracy） | 100% |
| 端到端通过率（E2E Accuracy） | 100% |
| 平均响应耗时（本地抽取式模式） | < 15 ms |

> 以上仅代表**预置回归数据集上的结果**，用于验证工程链路（检索、引用、拒答、版本过滤）是否按预期工作，不代表真实生产环境或真实法规数据上的效果。生产落地需替换为企业真实资料并重新构建评测集。

---

## 系统架构

```mermaid
flowchart LR
    U[用户 / 一线班组 / 安全管理人员] --> FE[Vue 3 企业级前端<br/>Nginx]
    FE -->|/api + Bearer Token| API[FastAPI 后端]
    API --> AUTH[PBKDF2 + HMAC 鉴权<br/>RBAC / 审计日志]
    API --> QA[RAG 问答编排]
    subgraph RAG[可信 RAG 链路]
      QA --> RET[混合检索<br/>BM25 + TF-IDF + 字符 n-gram<br/>场站/专业/生效日期过滤]
      RET --> GATE{证据是否充足?}
      GATE -- 否 --> REF[明确拒答<br/>缺失项建议]
      GATE -- 是 --> GEN[生成回答<br/>可选 LLM / 抽取式]
      GEN --> VER[在线引用校验<br/>条款号 / 原文重合度]
      VER -- 不通过/无模型 --> EXT[抽取式降级<br/>返回原文条款与来源]
      VER -- 通过 --> OUT[答案 + 条款级引用 + 版本]
    end
    QA --> DB[(SQLite / 可替换 PostgreSQL)]
    API --> KB[知识库管理<br/>多版本 / 重建索引]
    KB --> DB
    FE --> EVAL[评测中心<br/>金标集回归]
    EVAL --> QA
```

详细设计见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

---

## 目录结构

```text
energy-compliance-rag/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI 入口与 REST API
│   │   ├── config.py               # 环境变量配置
│   │   ├── db.py                   # SQLite 表结构与连接管理
│   │   ├── auth.py                 # PBKDF2 密码哈希 + HMAC 签名 Token
│   │   ├── schemas.py              # Pydantic 请求/响应模型
│   │   └── services/
│   │       ├── parser.py           # PDF/Word/Markdown/TXT 解析
│   │       ├── chunker.py          # 章—节—条款结构化分块
│   │       ├── knowledge.py        # 文档/版本/条款管理
│   │       ├── retrieval.py        # BM25 + TF-IDF + n-gram 混合检索
│   │       ├── citation.py         # 在线引用校验
│   │       ├── rag.py              # 检索→拒答→生成→校验→降级
│   │       └── evaluator.py        # 金标集评测与指标
│   ├── tests/                      # pytest 单元/接口测试
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/views/                  # 登录/总览/问答/知识库/评测/设置
│   ├── src/components/AppLayout.vue
│   ├── src/api.js / stores/auth.js / router/index.js
│   ├── nginx.conf
│   ├── Dockerfile
│   └── package.json
├── data/
│   ├── policies/                   # 预置模板知识库（示例文本，可替换/上传企业资料）
│   ├── golden_set.jsonl            # 金标评测集
│   └── app.db                      # 运行时生成（已 gitignore）
├── deploy/
│   ├── docker-compose.yml
│   └── k8s/                        # namespace / backend / frontend / ingress
├── scripts/
│   ├── ingest.py                   # 文档入库脚本
│   └── evaluate.py                 # 评测脚本
├── docs/                           # 架构/API/部署/评测/简历项目文档
├── .github/workflows/ci.yml
├── Makefile
└── .env.example
```

---

## 快速开始

### 方式一：Docker Compose 一键启动（推荐）

要求：Docker Desktop / Docker Engine + Compose v2。

```bash
cp .env.example .env
# 建议修改 .env 中的 AUTH_SECRET 与 ADMIN_PASSWORD
docker compose -f deploy/docker-compose.yml up -d --build
```

启动后访问：

- Web 管理端：<http://localhost:8080>
- 后端 API 文档：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/api/health>

**首次进入系统**：系统不预置默认账号。打开前端后会进入“初始化企业管理员”页面，填写企业名称、管理员用户名和密码（至少 8 位且包含字母和数字），完成后即可登录。也可在 `.env` 中预设 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 环境变量完成初始化。

停止并清理：

```bash
docker compose -f deploy/docker-compose.yml down
```

### 方式二：本地开发模式

要求：Python 3.11+（3.10 也可运行）、Node.js 20+。

```bash
# 1. 后端依赖
pip install -r backend/requirements.txt

# 2. 启动后端（首次启动自动初始化 SQLite 并导入 data/policies）
PYTHONPATH=. uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

# 3. 另开终端启动前端
cd frontend
npm install
npm run dev
# 访问 http://localhost:5173（Vite 已配置 /api 代理到 127.0.0.1:8000）
```

### 常用命令（Makefile）

```bash
make install          # 安装前后端依赖
make backend-dev      # 本地启动后端
make frontend-dev     # 本地启动前端
make test             # 运行 pytest（11 项测试）
make eval             # 运行回归评测
make ingest           # 导入 data/policies 文档
make compose-up       # Docker Compose 构建并启动
```

---

## 配置说明

所有配置通过环境变量注入，示例见 [.env.example](.env.example)。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `AUTH_SECRET` | `change-me-in-production` | Token 签名密钥，**生产必须修改** |
| `ORGANIZATION_NAME` | `能源企业安全合规知识库` | 企业/组织名称，用于页面展示与初始化设置 |
| `ADMIN_USERNAME` | `admin` | 可选的初始管理员用户名 |
| `ADMIN_PASSWORD` | 空 | 可选的初始管理员密码；留空时首次打开前端进入初始化向导，**不内置默认密码** |
| `TOKEN_TTL_SECONDS` | `86400` | 登录令牌有效期（秒） |
| `LLM_BASE_URL` | 空 | OpenAI 兼容接口地址，如 `http://ollama:11434/v1` |
| `LLM_API_KEY` | 空 | 大模型 API Key（本地模型可留空） |
| `LLM_MODEL` | 空 | 模型名称，如 `qwen2.5:7b`；为空时走抽取式回答 |
| `RETRIEVAL_TOP_K` | `5` | 检索候选条款数 |
| `REFUSAL_THRESHOLD` | `0.32` | 拒答阈值，基于预置回归集调参得到，真实资料需重新调参 |
| `MAX_EVIDENCE_CLAUSES` | `3` | 送入生成阶段的最大证据条数 |
| `APP_DATA_DIR` | `<repo>/data` | 数据目录（SQLite、政策文件） |

> 未配置 `LLM_BASE_URL` / `LLM_MODEL` 时，系统完全可离线运行：使用抽取式回答 + 引用校验，保证可溯源与可用性。

---

## 核心设计说明

### 1. 条款级分块与元数据

`chunker.py` 识别 `第X条`（支持 Markdown 标题前缀）并保留所属章节，输出结构化条款切片；文档级元数据包括 `doc_id`、`title`、`doc_type`、`version`、`effective_date`、`expiry_date`、`status`、`specialty`、`sites`、`source`。

### 2. 混合检索与拒答

- **BM25**：词项饱和与文档长度归一化，适合条款号、数字、专有名词精确匹配。
- **TF-IDF 余弦**：补充词项权重与语义匹配。
- **字符 n-gram**：中文无需分词，覆盖短语与局部匹配。
- **覆盖度惩罚**：`score = (0.65 * BM25_norm + 0.35 * cosine) * (0.5 + 0.5 * coverage)`，避免只命中一两个通用词（如“新能源”）就被判为相关。
- **阈值拒答**：Top 分数低于 `REFUSAL_THRESHOLD` 直接拒答，并提示补充场站、专业或确认资料是否入库。

### 3. 生成、引用校验与降级

- 配置 LLM 时，要求模型仅依据检索证据回答、必须包含条款级引用（如“第二条”），`temperature=0.1`。
- `citation.py` 在线校验：回答中引用的条款号必须全部出现在检索证据中，且回答与证据内容重合度 ≥ 8%；校验不通过或调用失败时自动降级为抽取式回答。
- 抽取式回答直接返回 Top 1–2 条条款原文，天然可溯源。

### 4. 版本有效性控制

`get_clauses(as_of)` 只保留满足 `effective_date <= as_of` 且（`expiry_date` 为空或 `>= as_of`）的文档版本，草稿状态不参与检索。预置模板数据中 `ENERGY-SAFE-001` 同时存在 v1.0（2024-01-01 ~ 2025-12-31，已废止）与 v2.0（2026-01-01 起现行有效），时间截断查询会返回对应历史版本。

### 5. 评测体系

`services/evaluator.py` 对金标集逐条执行完整问答链路，分别统计：

- `retrieval_recall`：Top-K 是否命中期望文档 + 条款 + 版本；
- `citation_accuracy`：答案引用是否落到期望文档 + 条款 + 版本；
- `refusal_accuracy`：期望拒答的用例是否被正确拒答；
- `e2e_accuracy`：端到端用例通过率；
- `avg_latency_ms`：平均响应耗时。

评测结果持久化到 `eval_runs` 表，接口 `POST /api/eval/run` 与脚本 `scripts/evaluate.py` 均可触发，可接入 CI 做回归门禁。详见 [docs/EVALUATION.md](docs/EVALUATION.md)。

---

## 核心 API

| 方法 | 路径 | 说明 | 鉴权 |
|---|---|---|---|
| GET | `/api/health` | 健康检查 | 否 |
| GET | `/api/auth/setup-status` | 检查是否需要初始化管理员、返回企业名称 | 否 |
| POST | `/api/auth/setup` | 首次初始化企业管理员 | 否（仅首次） |
| POST | `/api/auth/login` | 账号密码登录，返回 Bearer Token | 否 |
| GET | `/api/me` | 当前用户信息 | 是 |
| POST | `/api/auth/change-password` | 修改当前账号密码 | 是 |
| GET / POST / PATCH | `/api/users`、`/api/users/{id}` | 用户列表、新增成员、角色/启停用/重置密码 | 管理员 |
| GET | `/api/stats` | 总览统计（文档/条款/问答/评测/最近记录） | 是 |
| POST | `/api/qa/ask` | 合规问答（支持场站/专业/as_of 过滤） | 是 |
| POST | `/api/qa/{trace_id}/feedback` | 回答反馈（有帮助/需改进） | 是 |
| GET | `/api/qa/logs` | 问答审计日志 | 是 |
| GET | `/api/documents` | 文档列表与筛选 | 是 |
| GET | `/api/documents/{doc_id}?version=` | 文档详情与条款 | 是 |
| POST | `/api/documents` | 在线录入/更新文档并重建条款索引（管理员/编辑） | 是 |
| POST | `/api/documents/upload` | 上传 PDF/Word/Markdown/TXT 文件并解析入库（管理员/编辑） | 是 |
| DELETE | `/api/documents/{doc_id}?version=` | 删除文档（管理员/编辑） | 是 |
| GET | `/api/eval/golden` | 查看金标集 | 是 |
| GET | `/api/eval/latest` | 最近一次评测结果 | 是 |
| POST | `/api/eval/run` | 运行金标集评测 | 是 |
| GET | `/api/settings/overview` | 系统配置概览 | 是 |

完整请求/响应示例见 [docs/API.md](docs/API.md)。

### 问答接口示例

```bash
# 首次初始化管理员；或使用环境变量预设账号后直接登录
curl -s -X POST http://localhost:8000/api/auth/setup \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"YourStrongPass1","organization_name":"XX能源集团"}'

TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"YourStrongPass1"}' \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s -X POST http://localhost:8000/api/qa/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"高处作业坠落高度基准面几米需要办理高处作业票？","site":"光伏"}'
```

---

## 测试与 CI

```bash
# 单元测试 + 接口测试（11 项）
PYTHONPATH=. pytest backend/tests -q

# 金标集评测（失败用例会以非零退出码退出，可用于门禁）
PYTHONPATH=. python scripts/evaluate.py

# 前端生产构建
cd frontend && npm run build
```

GitHub Actions 配置位于 `.github/workflows/ci.yml`：自动执行后端 pytest、金标评测与前端构建。

---

## 企业级部署与安全建议

- **生产必须修改**：`AUTH_SECRET`，建议启用 HTTPS（Ingress/Nginx 证书）；不要使用默认或弱密码，首次部署通过初始化页面创建管理员并为企业成员分配独立账号。
- **账号与权限**：支持 admin（系统管理 + 知识库）/ editor（知识库维护）/ viewer（只读问答）；可在“用户与权限”中新增、停用、重置密码、调整角色。
- **数据持久化**：Docker Compose 使用命名卷 `energy_data`；K8s 使用 PVC；生产大规模建议将 SQLite 替换为 PostgreSQL，检索层替换为 Milvus/Elasticsearch（接口已解耦在 `services/retrieval.py` 与 `knowledge.py`）。
- **内网离线交付**：联网环境 `docker build` / `docker save`，内网 `docker load` 导入；模型可接内网 vLLM / Ollama，数据与日志不出域。
- **权限与审计**：当前提供管理员/普通用户基础 RBAC；`qa_logs` 记录全部问答与反馈，可对接企业日志平台。
- **建议后续增强**：文档上传接口（PDF/Word 在线解析）、SSO/LDAP 对接、请求限流、敏感词与密级过滤、RAGAS/LangSmith 追踪、更细粒度 RBAC。
- 部署细节见 [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)。

---

## 简历 / 面试材料

项目对应的简历项目经历文案、面试讲稿与高频追问见 [docs/RESUME_PROJECT.md](docs/RESUME_PROJECT.md)。

---

## Roadmap

- [ ] 在线 PDF/Word 上传与 OCR 纠错流水线
- [ ] Embedding 稠密召回 + RRF 融合 + Reranker 精排（Milvus）
- [ ] PostgreSQL + Redis 生产存储适配层
- [ ] SSO / LDAP 与更细粒度 RBAC、操作审计导出
- [ ] LangSmith / RAGAS 评测接入与可视化趋势
- [ ] 模型推理服务的超时熔断、重试与多模型路由

## License

[MIT](LICENSE)
