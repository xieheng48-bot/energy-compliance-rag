# 架构设计说明

## 1. 设计目标

本系统面向能源企业安全合规问答场景，核心约束：

1. **高合规、强溯源**：每个回答必须落到具体文档、条款与版本；
2. **宁拒勿错**：证据不足时明确拒答，不允许模型自由发挥；
3. **规则时效性**：只使用现行有效版本，支持按历史日期回看；
4. **内网可用**：无公网大模型时必须能降级为抽取式回答；
5. **可评测、可回归**：知识库更新后能重新跑金标集验证效果；
6. **交付友好**：单机 Docker Compose 可运行，K8s 可横向扩展。

## 2. 分层架构

```text
┌──────────────────────────────────────────────────────────┐
│ 前端层  Vue 3 + Pinia + Vue Router + Nginx               │
│ 登录 / 运行总览 / 智能问答 / 知识库 / 评测中心 / 系统设置 │
└──────────────────────────┬───────────────────────────────┘
                           │ HTTPS /api (Bearer Token)
┌──────────────────────────▼───────────────────────────────┐
│ 接入层  FastAPI + Pydantic                               │
│ 鉴权依赖 / 参数校验 / 统一异常 / CORS / REST API          │
└──────────────────────────┬───────────────────────────────┘
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
┌───────────────┐  ┌───────────────┐  ┌──────────────────┐
│ 知识库服务     │  │ RAG 编排服务   │  │ 评测服务          │
│ parser        │  │ retrieval     │  │ evaluator        │
│ chunker       │  │ refusal       │  │ golden_set       │
│ knowledge     │  │ citation      │  │ metrics          │
│ 版本/元数据    │  │ llm/extractive│  │ 评测报告          │
└───────┬───────┘  └───────┬───────┘  └────────┬─────────┘
        └──────────────────┼───────────────────┘
                           ▼
              ┌──────────────────────────┐
              │ SQLite（可替换 PostgreSQL）│
              │ documents / clauses /     │
              │ qa_logs / eval_runs /     │
              │ users                     │
              └──────────────────────────┘
```

## 3. 数据模型

| 表 | 说明 | 关键字段 |
|---|---|---|
| `users` | 用户与权限 | `username`、`password_hash`(PBKDF2)、`role` |
| `documents` | 文档版本记录 | `doc_id` + `version` 唯一、`effective_date`、`expiry_date`、`status`、`specialty`、`sites`、`content` |
| `clauses` | 条款切片 | `document_id`、`clause_no`、`heading`、`content`、`order_index` |
| `qa_logs` | 问答审计 | `trace_id`、`question`、`answer`、`mode`、`citations_json`、`top_score`、`latency_ms`、`feedback` |
| `eval_runs` | 评测记录 | `metrics_json`、`details_json`、`created_at` |

`documents` 采用 `UNIQUE(doc_id, version)`，允许同一制度多版本并存，配合日期过滤实现版本时效控制。

## 4. 核心链路

### 4.1 文档入库

```text
file → parser (frontmatter/md/txt/pdf/docx)
     → chunker (按 第X条 识别条款 + 章节归属 + 长条款滑窗切分)
     → knowledge.ingest_document (按 doc_id+version upsert，旧条款重建)
     → documents / clauses
```

- `第X条` 通过正则识别，支持 `### 第一条 ...` 形式；
- 超长条款（>700 字）按 80 字重叠切分，保留 `clause_no`；
- 无条款编号文本按段落回退分块；
- `doc_id + version` 相同视为更新，重新生成条款并替换。

### 4.2 检索与拒答

`get_clauses(site, specialty, as_of)` 先做元数据过滤：

- 排除 `status = draft`；
- `effective_date <= as_of` 且（`expiry_date` 为空或 `>= as_of`）；
- 场站：文档 `sites` 包含所选场站，或标注为 `通用/全部`；
- 专业：与所选专业一致，或文档标注为 `通用`。

`retrieve()` 对过滤后的条款计算：

1. **BM25**：`tokenize` 生成中文 2/3-gram 与英文/数字 token，饱和归一化 `bm25/(bm25+3)`；
2. **TF-IDF 余弦**：与 BM25 共享词表统计；
3. **覆盖度惩罚**：`coverage = |query_tokens ∩ doc_tokens| / |query_tokens|`；
4. **融合得分**：`score = (0.65 * bm25_norm + 0.35 * tfidf_cos) * (0.5 + 0.5 * coverage)`。

得分小于 `REFUSAL_THRESHOLD`（默认 0.32）直接拒答，返回补充建议；否则取得分 ≥ 阈值的前 `MAX_EVIDENCE_CLAUSES` 条作为证据。

### 4.3 生成、引用校验与降级

```text
evidence + question
  ├─ 配置 LLM → OpenAI 兼容接口（system 约束仅依据证据 + 必须带条款引用 + temperature 0.1）
  │      → citation.verify_citations:
  │           1) 回答必须含“第X条”引用
  │           2) 引用的条款号必须全部在证据中
  │           3) 回答与证据 token 重合度 ≥ 0.08
  │      → 通过: mode=llm, citations=被引用证据
  │      → 失败: 降级抽取式
  └─ 未配置/调用失败 → 抽取式: 返回 Top 1–2 条条款原文 + 引用元数据, mode=extractive
```

所有响应带统一免责声明；拒答模式 `citations=[]`。

### 4.4 评测

对金标集每条用例执行完整 `answer_question(log=False)`，核对：

- 检索命中：Top-K 中是否存在 `expected_doc_id + expected_clause + expected_version`；
- 引用命中：返回 citations 中是否存在期望文档+条款+版本；
- 拒答：`expected_behavior=refuse` 且 `mode=refusal`；
- 端到端：可回答用例需引用命中且非拒答；拒答用例需正确拒答。

结果包含汇总指标 + 逐条明细，落库 `eval_runs`。

## 5. 安全设计

- 密码使用 PBKDF2-HMAC-SHA256（120,000 次迭代）+ 随机盐存储；
- 无状态 Token 使用 HMAC-SHA256 签名并带过期时间；
- 所有业务接口（除健康检查与登录）强制 Bearer 鉴权；
- 知识库写操作要求 `admin` 角色；
- 问答记录包含用户、问题、引用与耗时，便于审计追溯；
- 生产建议通过 Ingress/Nginx 终止 TLS，并替换默认密钥与账号。

## 6. 扩展与演进路径

| 当前实现 | 生产规模化演进 |
|---|---|
| SQLite 本地存储 | PostgreSQL（业务/审计）+ Redis（缓存/限流） |
| 纯 Python BM25/TF-IDF | Milvus / Elasticsearch 稀疏+稠密混合检索 + RRF + Reranker |
| 进程内同步检索 | 向量库服务化 + 异步索引重建任务队列（Celery） |
| 单实例后端 | 无状态 FastAPI 多副本 + K8s HPA |
| 基础 RBAC | 对接企业 SSO/LDAP，按密级/场站做权限过滤（召回前置过滤） |
| 本地日志 | LangSmith / OpenTelemetry 追踪与指标监控 |

以上扩展不影响对外 API 与前端协议，核心替换点集中在 `services/knowledge.py`、`services/retrieval.py` 与 `services/rag.py`。
