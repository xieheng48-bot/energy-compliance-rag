"""Online citation verification for generated answers."""
import re
from typing import Dict, List, Tuple

from .retrieval import tokenize

CLAUSE_REF_RE = re.compile(r"第[一二三四五六七八九十百千零〇\d]+条")


def extract_clause_refs(answer: str) -> set:
    return set(CLAUSE_REF_RE.findall(answer or ""))


def verify_citations(answer: str, evidence: List[Dict]) -> Tuple[bool, str]:
    """Verify generated answer cites real clauses from retrieved evidence and stays grounded."""
    if not answer or len(answer.strip()) < 12:
        return False, "回答内容过短"
    refs = extract_clause_refs(answer)
    if not refs:
        return False, "回答未包含条款级引用"
    evidence_nos = {e.get("clause_no") for e in evidence}
    unknown = refs - evidence_nos
    if unknown:
        return False, f"引用了证据中不存在的条款: {','.join(sorted(unknown))}"
    # Grounding check: answer tokens should overlap with evidence text.
    ans_tokens = set(tokenize(answer))
    ev_tokens = set()
    for item in evidence:
        ev_tokens.update(tokenize(item.get("content", "")))
    if not ans_tokens:
        return False, "无法解析回答内容"
    overlap = len(ans_tokens & ev_tokens) / max(1, len(ans_tokens))
    if overlap < 0.08:
        return False, "回答与检索证据内容重合度过低"
    return True, "ok"
