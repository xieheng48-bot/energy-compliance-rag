# API 文档

基础路径：`/api`（本地后端 `http://localhost:8000`，Docker Compose 前端代理 `/api`）。
除 `GET /api/health` 与 `POST /api/auth/login` 外，其余接口均需请求头：

```http
Authorization: Bearer <access_token>
```

---

## 1. 初始化、认证与用户

### GET /api/auth/setup-status（无需鉴权）

返回是否需要初始化企业管理员及组织名称：

```json
{"needs_setup": false, "organization_name": "XX能源集团有限公司", "app_name": "能源企业安全合规知识库问答系统", "version": "1.1.0"}
```

### POST /api/auth/setup（无需鉴权，仅首次可用）

```json
{"username": "admin", "password": "YourStrongPass1", "display_name": "安全管理员", "organization_name": "XX能源集团有限公司"}
```

系统已存在用户时返回 `400`；成功后返回 Token 与用户信息。密码需至少 8 位且包含字母和数字。

### POST /api/auth/login

请求：

```json
{"username": "admin", "password": "YourStrongPass1"}
```

响应：

```json
{
  "access_token": "<token>",
  "token_type": "bearer",
  "user": {"id": 1, "username": "admin", "role": "admin", "display_name": "系统管理员"}
}
```

鉴权失败返回 `401`；同一用户名连续 5 次失败后锁定 5 分钟，返回 `429`。

### POST /api/auth/change-password

```json
{"old_password": "OldPass123", "new_password": "NewPass456"}
```

### 用户与权限管理（仅 admin）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/users` | 用户列表（不返回密码哈希） |
| POST | `/api/users` | 新增成员：`username`、`password`、`display_name`、`role`（admin/editor/viewer） |
| PATCH | `/api/users/{id}` | 修改显示名、角色、启停用 `is_active`、重置密码 `new_password`；不能停用或降级当前登录账号 |

### GET /api/me

返回当前登录用户信息。

---

## 2. 系统与统计

### GET /api/health（无需鉴权）

```json
{"status": "ok", "app": "能源企业安全合规知识库问答系统", "version": "1.0.0"}
```

### GET /api/stats

返回：

```json
{
  "documents": 7,
  "clauses": 44,
  "qa_count": 12,
  "mode_distribution": [{"mode": "extractive", "count": 10}],
  "latest_eval": {"total": 14, "e2e_accuracy": 1.0, "...": "..."},
  "recent_logs": [
    {
      "trace_id": "a1b2c3...",
      "question": "高处作业...",
      "answer": "...",
      "mode": "extractive",
      "citations": [{"doc_id": "ENERGY-SAFE-001", "clause_no": "第二条", "version": "2.0"}],
      "top_score": 0.5943,
      "latency_ms": 8.2,
      "created_at": "2026-12-28T..."
    }
  ],
  "specialties": ["作业安全", "应急管理", "..."],
  "sites": ["光伏", "储能", "石化", "风电"]
}
```

### GET /api/settings/overview

返回应用版本、LLM 配置状态、检索参数、存储、鉴权信息与接口列表，用于“系统设置”页面展示（不返回任何密钥）。

---

## 3. 智能问答

### POST /api/qa/ask

请求字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `question` | string | 是 | 问题，1–1000 字 |
| `site` | string | 否 | 场站/业务类型筛选，如 `光伏` / `储能` |
| `specialty` | string | 否 | 专业领域筛选，如 `作业安全` |
| `as_of` | string | 否 | 规则生效日期 `YYYY-MM-DD`，默认当天 |

请求示例：

```json
{
  "question": "按2025年的规定，高处作业坠落高度基准面几米需要办理高处作业票？",
  "as_of": "2025-06-01"
}
```

响应示例（抽取式）：

```json
{
  "trace_id": "2f6d...",
  "answer": "根据知识库检索到的现行有效条款：\n\n《新能源场站作业安全管理规定（示例）》（版本 1.0，第二条）规定：\n第二条 高处作业管理\n坠落高度基准面 1.5 米及以上...",
  "mode": "extractive",
  "citations": [
    {
      "doc_id": "ENERGY-SAFE-001",
      "title": "新能源场站作业安全管理规定（示例）",
      "version": "1.0",
      "status": "abolished",
      "effective_date": "2024-01-01",
      "clause_no": "第二条",
      "heading": "第二章 作业许可与现场控制",
      "content": "第二条 高处作业管理\n坠落高度基准面 1.5 米及以上...",
      "quote": "...",
      "score": 0.5581
    }
  ],
  "top_score": 0.5581,
  "latency_ms": 8.2,
  "disclaimer": "本回答仅基于当前知识库检索结果生成，正式作业请以现行有效文本及安全管理人员确认为准。",
  "suggestions": []
}
```

拒答响应示例（`mode=refusal`）：

```json
{
  "trace_id": "9a8b...",
  "answer": "暂无可依据的条款：当前知识库中没有找到与该问题足够匹配的现行有效规定。...",
  "mode": "refusal",
  "citations": [],
  "top_score": 0.1744,
  "latency_ms": 3.1,
  "disclaimer": "...",
  "suggestions": ["补充场站/业务类型", "补充专业领域（如高处作业、动火作业、电气作业）", "确认相关制度文件是否已入库及是否现行有效"]
}
```

`mode` 取值：`llm`（大模型生成且引用校验通过）、`extractive`（抽取式回答/降级）、`refusal`（拒答）。

### POST /api/qa/{trace_id}/feedback

```json
{"rating": "helpful", "comment": "回答准确"}
```

`rating` 取值 `helpful` / `unhelpful`。返回 `{"message": "反馈已记录"}`。

### GET /api/qa/logs?limit=20

返回最近的问答审计日志（limit 1–100）。

---

## 4. 知识库管理

### GET /api/documents?keyword=&specialty=&status=

返回文档版本列表，每项包含 `doc_id`、`title`、`doc_type`、`version`、`effective_date`、`expiry_date`、`status`、`specialty`、`sites`、`source`、`clause_count`。

### GET /api/documents/{doc_id}?version=2.0

返回指定版本文档详情及 `clauses` 条款列表；未传 `version` 时返回最新生效日期版本。

### POST /api/documents（管理员 / 编辑）

```json
{
  "doc_id": "ENERGY-SAFE-007",
  "title": "新能源场站安全检查制度（示例）",
  "doc_type": "企业制度",
  "version": "1.0",
  "effective_date": "2026-12-01",
  "expiry_date": null,
  "status": "effective",
  "specialty": "作业安全",
  "sites": "光伏,风电,储能",
  "source": "手动录入",
  "content": "## 第一章 总则\n### 第一条 ..."
}
```

同 `doc_id + version` 已存在时视为更新并重建条款索引。返回入库结果与条款数量。

### POST /api/documents/upload（管理员 / 编辑）

`multipart/form-data` 上传文件并解析入库，支持 `.pdf`、`.docx`、`.md`、`.markdown`、`.txt`，单文件 ≤ 20MB：

| 字段 | 说明 |
|---|---|
| `file` | 上传文件（必填） |
| `doc_id` / `title` / `effective_date` | 文档编号、标题、生效日期（必填） |
| `version` / `status` / `doc_type` / `specialty` / `sites` / `expiry_date` / `source` | 元数据（可选） |

```bash
curl -X POST http://localhost:8000/api/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@./安全管理制度.pdf" \
  -F "doc_id=ENERGY-SAFE-100" \
  -F "title=安全管理制度" \
  -F "version=1.0" \
  -F "effective_date=2026-12-01" \
  -F "specialty=作业安全" \
  -F "sites=光伏,风电,储能"
```

### DELETE /api/documents/{doc_id}?version=1.0（管理员 / 编辑）

不传 `version` 时删除该 `doc_id` 的所有版本及条款。

---

## 5. 评测

### GET /api/eval/golden

返回 `data/golden_set.jsonl` 内容列表。

### POST /api/eval/run

请求可为空对象或 `{"as_of": "2026-12-28"}`（全局基准日期，可被用例自身的 `as_of` 覆盖）。

响应：

```json
{
  "run_id": 1,
  "created_at": "2026-12-28T...",
  "metrics": {
    "total": 14,
    "retrieval_recall": 1.0,
    "citation_accuracy": 1.0,
    "refusal_accuracy": 1.0,
    "e2e_accuracy": 1.0,
    "avg_latency_ms": 8.2,
    "answerable_cases": 10,
    "refusal_cases": 4
  },
  "details": [
    {
      "id": "Q-001",
      "question": "...",
      "expected_behavior": "answer",
      "actual_mode": "extractive",
      "retrieval_hit": true,
      "citation_hit": true,
      "passed": true,
      "citations": [{"doc_id": "ENERGY-SAFE-001", "version": "2.0", "clause_no": "第二条", "title": "..."}]
    }
  ]
}
```

### GET /api/eval/latest

返回最近一次评测结果；未运行时返回 `{"message": "尚未运行评测"}`。

---

## 6. 错误格式

统一错误响应：

```json
{"detail": "错误说明"}
```

常见状态码：`400` 参数/入库错误、`401` 未登录/登录失败、`403` 权限不足、`404` 资源不存在、`500` 服务内部错误。
