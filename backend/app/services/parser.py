"""Document parser supporting Markdown/TXT, PDF and DOCX."""
from pathlib import Path
from typing import Tuple, Dict

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".pdf", ".docx"}


def parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    text = text.lstrip("\ufeff")
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            meta: Dict[str, str] = {}
            for line in parts[1].strip().splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    meta[key.strip()] = value.strip().strip('"').strip("'")
            return meta, parts[2].strip()
    return {}, text.strip()


def parse_pdf(path: Path) -> str:
    import fitz  # PyMuPDF

    doc = fitz.open(str(path))
    return "\n".join(page.get_text() for page in doc).strip()


def parse_docx(path: Path) -> str:
    from docx import Document

    doc = Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()


def parse_file(path: Path) -> Tuple[Dict[str, str], str]:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported file type: {suffix}")
    if suffix in {".md", ".markdown", ".txt"}:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        return parse_frontmatter(raw)
    if suffix == ".pdf":
        return {}, parse_pdf(path)
    return {}, parse_docx(path)
