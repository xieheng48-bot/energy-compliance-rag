"""Document parser supporting Markdown/TXT, PDF and DOCX."""
import io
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


def parse_bytes(filename: str, data: bytes, default_title: str = "") -> Tuple[Dict[str, str], str]:
    """Parse an uploaded file in memory. Supports PDF, DOCX, Markdown and TXT."""
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError("仅支持上传 PDF、Word(.docx)、Markdown(.md) 或 TXT 文件")
    meta: Dict[str, str] = {}
    if suffix in {".md", ".markdown", ".txt"}:
        meta, body = parse_frontmatter(data.decode("utf-8", errors="ignore"))
    elif suffix == ".pdf":
        import fitz

        doc = fitz.open(stream=data, filetype="pdf")
        body = "\n".join(page.get_text() for page in doc).strip()
    else:
        from docx import Document

        doc = Document(io.BytesIO(data))
        body = "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()
    if not body.strip():
        raise ValueError("未能从文件中解析出有效文本；扫描件请先进行 OCR 后再上传")
    stem = Path(filename).stem
    meta.setdefault("doc_id", stem)
    meta.setdefault("title", default_title or stem)
    return meta, body
