"""Lightweight hybrid retrieval: BM25 + TF-IDF cosine over char n-grams/alnum tokens.

In production this interface can be swapped with Milvus/Elasticsearch dense+sparse retrieval
without changing the RAG layer.
"""
import math
import re
from collections import Counter
from typing import Dict, List

TOKEN_RE = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
CJK_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text: str) -> List[str]:
    text = (text or "").lower()
    tokens = [m.group() for m in TOKEN_RE.finditer(text)]
    for seg in CJK_RE.findall(text):
        if len(seg) == 1:
            tokens.append(seg)
        for n in (2, 3):
            for i in range(len(seg) - n + 1):
                tokens.append(seg[i : i + n])
    return tokens


def _doc_tokens(clause: Dict) -> List[str]:
    text = " ".join(
        [
            str(clause.get("title", "")),
            str(clause.get("doc_type", "")),
            str(clause.get("specialty", "")),
            str(clause.get("heading", "")),
            str(clause.get("clause_no", "")),
            str(clause.get("content", "")),
        ]
    )
    return tokenize(text)


def _bm25(query_tokens: List[str], docs_tokens: List[List[str]], k1: float = 1.5, b: float = 0.75) -> List[float]:
    n_docs = len(docs_tokens)
    if n_docs == 0:
        return []
    avgdl = sum(len(d) for d in docs_tokens) / n_docs or 1.0
    df = Counter()
    for doc in docs_tokens:
        df.update(set(doc))
    scores = []
    for doc in docs_tokens:
        tf = Counter(doc)
        dl = len(doc) or 1
        score = 0.0
        for token in query_tokens:
            if token not in tf:
                continue
            freq = df.get(token, 0)
            idf = math.log(1 + (n_docs - freq + 0.5) / (freq + 0.5))
            score += idf * tf[token] * (k1 + 1) / (tf[token] + k1 * (1 - b + b * dl / avgdl))
        scores.append(score)
    return scores


def _tfidf_cosine(query_tokens: List[str], docs_tokens: List[List[str]]) -> List[float]:
    if not docs_tokens:
        return []
    n_docs = len(docs_tokens)
    df = Counter()
    for doc in docs_tokens:
        df.update(set(doc))

    def idf(token: str) -> float:
        return math.log(1 + (n_docs - df.get(token, 0) + 0.5) / (df.get(token, 0) + 0.5))

    q_tf = Counter(query_tokens)
    q_vec = {t: (1 + math.log(v)) * idf(t) for t, v in q_tf.items()}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
    scores = []
    for doc in docs_tokens:
        d_tf = Counter(doc)
        dot = 0.0
        d_norm_sq = 0.0
        for t, v in d_tf.items():
            w = (1 + math.log(v)) * idf(t)
            d_norm_sq += w * w
            if t in q_vec:
                dot += q_vec[t] * w
        scores.append(dot / (q_norm * (math.sqrt(d_norm_sq) or 1.0)))
    return scores


def retrieve(question: str, clauses: List[Dict], top_k: int = 5) -> List[Dict]:
    if not clauses:
        return []
    q_tokens = tokenize(question)
    if not q_tokens:
        return []
    docs_tokens = [_doc_tokens(c) for c in clauses]
    bm25_raw = _bm25(q_tokens, docs_tokens)
    tfidf_cos = _tfidf_cosine(q_tokens, docs_tokens)

    results = []
    q_unique = set(q_tokens)
    for clause, bm25, cos, doc_tokens in zip(clauses, bm25_raw, tfidf_cos, docs_tokens):
        if bm25 <= 0 and cos <= 0:
            continue
        # Saturating BM25 keeps scores comparable across queries so refusal thresholds work.
        bm25_norm = bm25 / (bm25 + 3.0) if bm25 > 0 else 0.0
        coverage = len(q_unique & set(doc_tokens)) / max(1, len(q_unique))
        base = 0.65 * bm25_norm + 0.35 * cos
        # Penalize clauses that only match a small fraction of the question (out-of-domain queries).
        combined = base * (0.5 + 0.5 * coverage)
        if combined <= 0:
            continue
        item = dict(clause)
        item["score"] = round(min(1.0, combined), 4)
        item["bm25"] = round(bm25_norm, 4)
        item["tfidf"] = round(cos, 4)
        item["coverage"] = round(coverage, 4)
        results.append(item)
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]
