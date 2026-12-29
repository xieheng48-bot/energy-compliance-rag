"""RAG orchestration: retrieval -> refusal -> generation -> citation verification -> fallback."""
import json
import time
import uuid
from typing import Dict, List, Optional

import httpx

from ..config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    LLM_TIMEOUT_SECONDS,
    MAX_EVIDENCE_CLAUSES,
    REFUSAL_THRESHOLD,
    RETRIEVAL_TOP_K,
)
from ..db import get_conn, utc_now
from .citation import extract_clause_refs, verify_citations
from .knowledge import get_clauses
from .retrieval import retrieve

DISCLAIMER = "本回答仅基于当前知识库检索结果生成，正式作业请以现行有效文本及安全管理人员确认为准。"
REFUSAL_ANSWER = (
    "暂无可依据的条款：当前知识库中没有找到与该问题足够匹配的现行有效规定。"
    "为避免给出不准确的合规结论，系统不进行推测回答。建议补充场站/设备类型、作业类型或电压等级等条件，"
    "或确认相关制度文件是否已入库；涉及现场安全作业的，请联系安全管理人员确认。"
)


def _to_citation(item: Dict) -> Dict:
    return {
        "doc_id": item["doc_id"],
        "title": item["title"],
        "version": item["version"],
        "status": item["status"],
        "effective_date": item["effective_date"],
        "clause_no": item["clause_no"],
        "heading": item.get("heading", ""),
        "content": item["content"],
        "quote": item["content"][:300],
        "score": item["score"],
    }


def _extractive_answer(evidence: List[Dict]) -> str:
    lines = ["根据知识库检索到的现行有效条款："]
    seen = set()
    picked = []
    for item in evidence:
        key = (item["doc_id"], item["clause_no"])
        if key in seen:
            continue
        seen.add(key)
        picked.append(item)
        lines.append(
            f"\n《{item['title']}》（版本 {item['version']}，{item['clause_no']}）规定：\n{item['content']}"
        )
        if len(picked) >= 2:
            break
    lines.append("\n如涉及具体作业许可、电压等级或现场条件，请结合本条适用条件并联系安全管理人员确认。")
    return "\n".join(lines)


def _call_llm(question: str, evidence: List[Dict]) -> Optional[str]:
    if not (LLM_BASE_URL and LLM_MODEL):
        return None
    context_blocks = []
    for idx, item in enumerate(evidence, 1):
        context_blocks.append(
            f"[证据{idx}] 文档:{item['doc_id']} | 标题:{item['title']} | 版本:{item['version']} | "
            f"条款:{item['clause_no']} | 内容:{item['content']}"
        )
    system = (
        "你是能源企业安全合规知识库助手。只能依据给定证据回答，不得编造条款号、标准号或数字。"
        "回答必须标注引用的条款号（如：第十条），并保持简洁、准确；如果证据不足，明确说明证据不足。"
    )
    user = "问题：" + question + "\n\n检索证据：\n" + "\n".join(context_blocks)
    try:
        headers = {"Content-Type": "application/json"}
        if LLM_API_KEY:
            headers["Authorization"] = f"Bearer {LLM_API_KEY}"
        with httpx.Client(timeout=LLM_TIMEOUT_SECONDS) as client:
            resp = client.post(
                f"{LLM_BASE_URL}/chat/completions",
                headers=headers,
                json={
                    "model": LLM_MODEL,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "temperature": 0.1,
                    "max_tokens": 600,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def answer_question(
    question: str,
    site: Optional[str] = None,
    specialty: Optional[str] = None,
    as_of: Optional[str] = None,
    username: str = "anonymous",
    log: bool = True,
) -> Dict:
    started = time.perf_counter()
    trace_id = uuid.uuid4().hex[:16]
    clauses = get_clauses(site=site, specialty=specialty, as_of=as_of)
    retrieved = retrieve(question, clauses, top_k=RETRIEVAL_TOP_K)
    top_score = retrieved[0]["score"] if retrieved else 0.0

    result = {
        "trace_id": trace_id,
        "answer": "",
        "mode": "refusal",
        "citations": [],
        "top_score": top_score,
        "latency_ms": 0.0,
        "disclaimer": DISCLAIMER,
        "suggestions": [],
        "_retrieved": retrieved,
    }

    if not retrieved or top_score < REFUSAL_THRESHOLD:
        result["answer"] = REFUSAL_ANSWER
        result["mode"] = "refusal"
        missing = []
        if not site:
            missing.append("补充场站/业务类型")
        if not specialty:
            missing.append("补充专业领域（如高处作业、动火作业、电气作业）")
        missing.append("确认相关制度文件是否已入库及是否现行有效")
        result["suggestions"] = missing
    else:
        evidence = [r for r in retrieved if r["score"] >= REFUSAL_THRESHOLD][:MAX_EVIDENCE_CLAUSES]
        if not evidence:
            evidence = [retrieved[0]]
        llm_answer = _call_llm(question, evidence)
        used_llm = False
        if llm_answer:
            valid, _reason = verify_citations(llm_answer, evidence)
            if valid:
                refs = extract_clause_refs(llm_answer)
                cited_evidence = [e for e in evidence if e["clause_no"] in refs] or evidence[:1]
                result["answer"] = llm_answer
                result["mode"] = "llm"
                result["citations"] = [_to_citation(e) for e in cited_evidence]
                used_llm = True
        if not used_llm:
            result["answer"] = _extractive_answer(evidence)
            result["mode"] = "extractive"
            result["citations"] = [_to_citation(e) for e in evidence[:2]]

    result["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)

    if log:
        with get_conn() as conn:
            conn.execute(
                """INSERT INTO qa_logs (trace_id, username, question, answer, mode, citations_json,
                   top_score, latency_ms, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    trace_id,
                    username,
                    question,
                    result["answer"],
                    result["mode"],
                    json.dumps(result["citations"], ensure_ascii=False),
                    top_score,
                    result["latency_ms"],
                    utc_now(),
                ),
            )
    return result
