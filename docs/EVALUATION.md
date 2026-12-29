# 评测方法与结果

## 1. 金标集格式

`data/golden_set.jsonl` 每行一条 JSON：

```json
{
  "id": "Q-001",
  "question": "高处作业坠落高度基准面几米需要办理高处作业票？",
  "expected_behavior": "answer",
  "expected_doc_id": "ENERGY-SAFE-001",
  "expected_clause": "第二条",
  "expected_version": "2.0"
}
```

拒答用例：

```json
{
  "id": "Q-011",
  "question": "今天北京的天气怎么样？",
  "expected_behavior": "refuse"
}
```

可选字段：

- `as_of`：仅对该用例生效的规则生效日期（用于验证历史版本）；
- `site` / `specialty`：检索过滤条件。

## 2. 指标定义

| 指标 | 定义 |
|---|---|
| `retrieval_recall` | 可回答用例中，Top-K 检索结果命中期望 `doc_id + clause_no + version` 的比例 |
| `citation_accuracy` | 可回答用例中，最终回答引用命中期望 `doc_id + clause_no + version` 的比例 |
| `refusal_accuracy` | 拒答用例中，系统返回 `mode=refusal` 的比例 |
| `e2e_accuracy` | 全部用例通过比例；可回答用例要求引用命中且非拒答，拒答用例要求正确拒答 |
| `avg_latency_ms` | 单次问答链路平均耗时 |

## 3. 预置回归集当前结果

运行：

```bash
PYTHONPATH=. python scripts/evaluate.py
```

结果（本地抽取式模式，基于预置模板文档）：

```json
{
  "total": 14,
  "retrieval_recall": 1.0,
  "citation_accuracy": 1.0,
  "refusal_accuracy": 1.0,
  "e2e_accuracy": 1.0,
  "avg_latency_ms": 8.2,
  "answerable_cases": 10,
  "refusal_cases": 4
}
```

用例覆盖：

- 高处作业、动火作业、受限空间、两票三制、停电安全措施、安全距离、储能热失控、事故报告、特种作业持证、受限空间氧气检测；
- 版本切换：`as_of=2025-06-01` 时命中 `ENERGY-SAFE-001 v1.0`（1.5 米），默认日期命中 `v2.0`（2 米）；
- 拒答：天气、写诗、股票收盘价、食堂菜单。

> 该结果只说明工程链路在当前预置模板数据上按设计工作，**不构成生产效果承诺**。替换为真实企业法规/制度后，应重新标注评测集并重跑阈值调参。

## 4. 阈值调参方法

1. 收集或构造四类问题：有明确答案、无答案、版本差异、近似条款干扰；
2. 对拒答阈值（`REFUSAL_THRESHOLD`）做网格扫描，例如 `0.20 ~ 0.50` 步长 `0.02`；
3. 同时观察可回答用例的引用准确率与拒答用例的拒答率，选择误答最低且召回不受明显损失的平衡点；
4. 把最终配置固定到 `.env`，并将 `scripts/evaluate.py` 加入 CI 作为回归门禁。

当前预置回归集上，可回答用例最低 Top 分数约 0.42，拒答用例最高约 0.24，默认阈值 0.32 位于间隔区间。

## 5. 后续增强

- 引入语义匹配评测（Embedding 相似度 / 人工复核）评估答案表达质量，而不仅是引用命中；
- 增加“引用片段是否真实支持结论”的细粒度标注；
- 接入 RAGAS / LangSmith 做追踪与在线评测；
- 构建分层指标体系：L1 数据/接口契约与冒烟、L2 检索/单步、L3 端到端任务、L4 线上灰度与反馈监控。
