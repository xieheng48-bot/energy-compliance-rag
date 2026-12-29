"""Clause-aware chunker preserving 第X条 structure and chapter headings."""
import re
from typing import List, Dict

CLAUSE_RE = re.compile(r"^\s*(?:#{1,4}\s*)?(第[一二三四五六七八九十百千零〇\d]+条)\s*(.*)$")
HEADING_RE = re.compile(r"^\s*(#{1,4})\s+(.+?)\s*$")
MAX_CHUNK_CHARS = 700
OVERLAP_CHARS = 80


def _split_long(text: str) -> List[str]:
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + MAX_CHUNK_CHARS)
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = end - OVERLAP_CHARS
    return [c for c in chunks if c]


def chunk_clauses(body: str) -> List[Dict[str, str]]:
    """Return [{clause_no, heading, content}] from markdown/plain text."""
    clauses: List[Dict] = []
    chapter = ""
    current = None

    def flush():
        nonlocal current
        if current and current["content"].strip():
            for idx, piece in enumerate(_split_long(current["content"].strip())):
                clauses.append(
                    {
                        "clause_no": current["clause_no"],
                        "heading": current["heading"],
                        "content": piece,
                        "part": idx,
                    }
                )
        current = None

    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        clause_match = CLAUSE_RE.match(line)
        if clause_match:
            flush()
            current = {
                "clause_no": clause_match.group(1),
                "heading": chapter,
                "content": f"{clause_match.group(1)} {clause_match.group(2)}".strip(),
            }
            continue
        heading_match = HEADING_RE.match(line)
        if heading_match:
            flush()
            chapter = heading_match.group(2).strip()
            continue
        if current is None:
            current = {"clause_no": "前言", "heading": chapter, "content": line}
        else:
            current["content"] += "\n" + line
    flush()

    if not clauses:
        # Plain paragraph fallback
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        for i, p in enumerate(paragraphs, 1):
            for piece in _split_long(p):
                clauses.append({"clause_no": f"段落{i}", "heading": "", "content": piece, "part": 0})
    return clauses if clauses else [{"clause_no": "全文", "heading": "", "content": body.strip(), "part": 0}]
