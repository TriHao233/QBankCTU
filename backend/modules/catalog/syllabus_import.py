"""Parse CTU English course-outline PDFs into catalog chapter/CLO drafts.

Designed for digital text PDFs in the ``COURSE OUTLINE DETAILS`` layout
(e.g. ``docs/CT177H.pdf``). OCR / Docling is intentionally out of scope:
scanned pages should be converted to text elsewhere first.
"""

from __future__ import annotations

import re
from io import BytesIO
from typing import Any

__all__ = [
    "extract_pdf_text",
    "parse_ctu_course_outline",
    "SyllabusParseError",
]

_BLOOM_VERBS: tuple[tuple[tuple[str, ...], int], ...] = (
    (("create", "design", "construct", "develop", "propose"), 6),
    (("evaluate", "assess", "critique", "justify"), 5),
    (("analyze", "analyse", "compare", "differentiate", "organize"), 4),
    (("apply", "use", "implement", "solve", "model", "demonstrate"), 3),
    (("understand", "explain", "describe", "summarize", "interpret", "classify"), 2),
    (("remember", "recall", "list", "identify", "define"), 1),
)

_SECTION_CUTOFF = re.compile(
    r"(?im)^\s*(?:6\.?\s*Brief description|7\.?\s*Course structure|8\.?\s*Teaching|"
    r"9\.?\s*Duties|10\.?\s*Assessment|11\.?\s*Learning|12\.?\s*Self-study|"
    r"Note:\s*CLO stands|Lab\s+\d+\.)\b",
)

_COURSE_LINE = re.compile(
    r"(?im)^1\.\s*Course:\s*(.+?)\s*(?:\(([^)]+)\))?\s*$",
)
_CODE_LINE = re.compile(r"(?im)^-\s*Code number:\s*([A-Za-z0-9._-]+)\s*$")
_CREDITS_LINE = re.compile(r"(?im)^-\s*Credits:\s*0*(\d+)\s*$")
_BRIEF_DESC = re.compile(
    r"(?is)6\.\s*Brief description of the course:\s*(.+?)(?=\n\s*7\.\s*Course structure:|\Z)",
)
_CLO_START = re.compile(r"(?im)^\s*(CLO\d+)\b(.*)$")
_CHAPTER_START = re.compile(r"(?im)^\s*Chapter\s+(\d+)\.\s*(.*)$")
_CHAPTER_META = re.compile(
    r"(?ix)^\s*(?:(\d+(?:\.\d+)?)\s+)?((?:CLO\d+(?:\s*[-–,]\s*CLO\d+)*(?:\s*,\s*CLO\d+(?:\s*[-–,]\s*CLO\d+)*)*)+)\s*$",
)
_CLO_TOKEN = re.compile(r"CLO\d+", re.I)
_CLO_RANGE = re.compile(r"CLO(\d+)\s*[-–]\s*CLO(\d+)", re.I)
_PO_TOKEN = re.compile(r"\b\d+(?:\.\d+[a-z]?)+(?:\.[a-z])?\b", re.I)
_SUBSECTION = re.compile(r"(?m)^\s*\d+\.\d+")
_OBJECTIVE_REF = re.compile(r"\b4\.\d(?:\s*[-–]\s*4\.\d)?\b")


class SyllabusParseError(ValueError):
    """Raised when the uploaded file cannot be treated as a CTU outline."""


def extract_pdf_text(data: bytes) -> str:
    if not data:
        raise SyllabusParseError("File đề cương trống")
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependency is required in backend
        raise SyllabusParseError("Thiếu thư viện đọc PDF (pypdf)") from exc
    try:
        reader = PdfReader(BytesIO(data))
    except Exception as exc:
        raise SyllabusParseError("Không đọc được file PDF đề cương") from exc
    pages = [(page.extract_text() or "") for page in reader.pages]
    text = "\n".join(pages).strip()
    if not text:
        raise SyllabusParseError(
            "PDF không có lớp chữ để trích (có thể là bản scan). Hãy dùng đề cương dạng văn bản số."
        )
    return text


def parse_ctu_course_outline(text: str, *, source_filename: str = "") -> dict[str, Any]:
    normalized = _normalize_text(text)
    if not re.search(r"(?i)course\s+outline|course\s+learning\s+outcomes|1\.\s*Course:", normalized):
        raise SyllabusParseError(
            "File không giống đề cương tiếng Anh của CTU (thiếu mục Course / Course learning outcomes)."
        )

    warnings: list[str] = []
    subject_code = _first_group(_CODE_LINE, normalized)
    subject_name = _course_name(normalized)
    credits = _credits(normalized)
    description = _brief_description(normalized)

    clos = _parse_clos(normalized, warnings)
    chapters = _parse_chapters(normalized, warnings)
    _link_chapters_and_clos(chapters, clos)

    if not clos and not chapters:
        raise SyllabusParseError("Không tìm thấy CLO hoặc chương trong đề cương")
    if not clos:
        warnings.append("Không trích được CLO; chỉ có chương.")
    if not chapters:
        warnings.append("Không trích được chương lý thuyết; chỉ có CLO.")

    return {
        "subject_code": subject_code,
        "subject_name": subject_name,
        "description": description[:2000] if description else "",
        "credits": credits,
        "chapters": chapters,
        "clos": clos,
        "warnings": warnings,
        "source_filename": source_filename or "",
    }


def _normalize_text(text: str) -> str:
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _first_group(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text)
    return match.group(1).strip() if match else None


def _course_name(text: str) -> str | None:
    match = _COURSE_LINE.search(text)
    if not match:
        return None
    english = (match.group(1) or "").strip(" -")
    vietnamese = (match.group(2) or "").strip()
    if vietnamese and english:
        return f"{vietnamese} ({english})"
    return vietnamese or english or None


def _credits(text: str) -> int | None:
    match = _CREDITS_LINE.search(text)
    if not match:
        return None
    try:
        value = int(match.group(1))
    except ValueError:
        return None
    return value if 1 <= value <= 20 else None


def _brief_description(text: str) -> str:
    match = _BRIEF_DESC.search(text)
    if not match:
        return ""
    body = re.sub(r"\s+", " ", match.group(1)).strip()
    return body


def _parse_clos(text: str, warnings: list[str]) -> list[dict[str, Any]]:
    start = re.search(r"(?im)5\.\s*Course learning outcomes\s*:", text)
    if not start:
        warnings.append("Không thấy mục 5. Course learning outcomes.")
        return []
    section = text[start.end() :]
    end = _SECTION_CUTOFF.search(section)
    if end:
        section = section[: end.start()]

    current_type = "KIEN_THUC"
    items: list[dict[str, Any]] = []
    pending: dict[str, Any] | None = None

    def flush() -> None:
        nonlocal pending
        if not pending:
            return
        description = re.sub(r"\s+", " ", pending["description"]).strip(" -;")
        description = _OBJECTIVE_REF.sub("", description)
        description = re.sub(r"\s+", " ", description).strip(" -;")
        # Drop trailing PO / objective residue that leaked into the description.
        description = re.sub(
            rf"(?:,?\s*{_PO_TOKEN.pattern})+\s*$",
            "",
            description,
            flags=re.I,
        ).strip(" -,;")
        description = re.sub(r"(?:,?\s*2\.1\.a\.c)+\s*$", "", description, flags=re.I).strip(" -,;")
        if len(description) < 3:
            warnings.append(f"CLO {pending['clo_code']} thiếu mô tả; đã bỏ qua.")
            pending = None
            return
        if len(description) > 500:
            description = description[:497].rstrip() + "..."
            warnings.append(f"CLO {pending['clo_code']}: mô tả bị cắt còn 500 ký tự.")
        bloom = infer_bloom_target(description) if pending["clo_type"] != "TU_CHU_TRACH_NHIEM" else None
        items.append(
            {
                "clo_code": pending["clo_code"],
                "description": description,
                "clo_type": pending["clo_type"],
                "bloom_target": bloom,
                "target_weight": 1.0,
                "chapter_codes": [],
                "plo_codes": _clean_plo_codes(pending["plo_codes"]),
            }
        )
        pending = None

    for raw_line in section.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lowered = line.lower()
        if lowered in {"knowledge", "kiến thức"}:
            flush()
            current_type = "KIEN_THUC"
            continue
        if lowered in {"skills", "kỹ năng"}:
            flush()
            current_type = "KY_NANG"
            continue
        if "attitude" in lowered or "autonomy" in lowered or "trách nhiệm" in lowered:
            flush()
            current_type = "TU_CHU_TRACH_NHIEM"
            continue
        if re.fullmatch(r"(?i)CLO\s*s|Descriptions?|Objective\s*s|POs?", line):
            continue

        clo_match = _CLO_START.match(line)
        if clo_match:
            flush()
            code = clo_match.group(1).upper()
            rest = clo_match.group(2).strip()
            pending = {
                "clo_code": code,
                "description": rest,
                "clo_type": current_type,
                "plo_codes": _extract_plo_codes(rest),
            }
            continue

        if pending is None:
            continue
        pending["plo_codes"].extend(_extract_plo_codes(line))
        compact = line.replace(",", " ").strip()
        if _OBJECTIVE_REF.fullmatch(compact) or _PO_TOKEN.fullmatch(compact):
            continue
        if re.fullmatch(r"(?i)(?:CLO\d+\s*[-–,]\s*)*CLO\d+", line):
            continue
        # Skip pure objective/PO residue lines like "4.1 2.1.1a," or "2.1.a.c,"
        residue = _PO_TOKEN.sub(" ", _OBJECTIVE_REF.sub(" ", line))
        residue = re.sub(r"[,;\s]+", "", residue)
        if not residue:
            continue
        if not re.search(r"[A-Za-zÀ-ỹ]", line):
            continue
        if _OBJECTIVE_REF.search(line) and not re.search(r"[A-Za-z]{4,}", line):
            continue
        pending["description"] = f"{pending['description']} {line}".strip()

    flush()

    # Keep the first occurrence of each CLO code (later sections can re-mention codes).
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        code = item["clo_code"].upper()
        if code in seen:
            continue
        seen.add(code)
        deduped.append(item)
    if items and len(deduped) < len(items):
        warnings.append("Đã bỏ các dòng CLO trùng mã sau lần xuất hiện đầu.")

    if deduped:
        weight = round(1.0 / len(deduped), 4)
        for item in deduped:
            item["target_weight"] = weight
    return deduped


def _parse_chapters(text: str, warnings: list[str]) -> list[dict[str, Any]]:
    start = re.search(r"(?im)7\.1\.\s*Theory\b|7\.\s*Course structure\s*:", text)
    if not start:
        warnings.append("Không thấy mục 7. Course structure / 7.1 Theory.")
        return []
    section = text[start.start() :]
    lab = re.search(r"(?im)^\s*7\.2\.\s*Computer lab\b", section)
    if lab:
        section = section[: lab.start()]

    chapters: list[dict[str, Any]] = []
    pending: dict[str, Any] | None = None

    def flush() -> None:
        nonlocal pending
        if not pending:
            return
        name = re.sub(r"\s+", " ", pending["chapter_name"]).strip(" -")
        if not name:
            warnings.append(f"Chương {pending['sequence_no']} thiếu tên; đã bỏ qua.")
            pending = None
            return
        if len(name) > 200:
            name = name[:197].rstrip() + "..."
        chapters.append(
            {
                "chapter_code": f"C{pending['sequence_no']}",
                "chapter_name": name,
                "sequence_no": pending["sequence_no"],
                "clo_codes": sorted(set(pending["clo_codes"]), key=_clo_sort_key),
            }
        )
        pending = None

    for raw_line in section.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if re.fullmatch(r"(?i)Content|Hours|CLOs?", line):
            continue
        chapter_match = _CHAPTER_START.match(line)
        if chapter_match:
            flush()
            seq = int(chapter_match.group(1))
            rest = chapter_match.group(2).strip()
            clo_codes = expand_clo_refs(rest)
            # If the title line already embeds hours + CLO tokens, strip them.
            title = re.sub(
                r"(?i)\s+\d+(?:\.\d+)?\s+(?:CLO\d+(?:\s*[-–,]\s*CLO\d+)*(?:\s*,\s*)*)+\s*$",
                "",
                rest,
            ).strip()
            title = re.sub(r"(?i)\s+(?:CLO\d+(?:\s*[-–,]\s*CLO\d+)*(?:\s*,\s*)*)+\s*$", "", title).strip()
            pending = {
                "sequence_no": seq,
                "chapter_name": title or rest,
                "clo_codes": clo_codes,
            }
            continue
        if pending is None:
            continue
        meta = _CHAPTER_META.match(line)
        if meta and (meta.group(2) or "").strip():
            pending["clo_codes"].extend(expand_clo_refs(meta.group(2)))
            continue
        if _SUBSECTION.match(line):
            continue
        if expand_clo_refs(line) and not re.search(r"[A-Za-zÀ-ỹ]{4,}", re.sub(r"(?i)CLO\d+", "", line)):
            pending["clo_codes"].extend(expand_clo_refs(line))
            continue
        pending["chapter_name"] = f"{pending['chapter_name']} {line}".strip()

    flush()
    return chapters


def _link_chapters_and_clos(chapters: list[dict[str, Any]], clos: list[dict[str, Any]]) -> None:
    by_code = {item["clo_code"].upper(): item for item in clos}
    for chapter in chapters:
        for clo_code in chapter.get("clo_codes") or []:
            clo = by_code.get(clo_code.upper())
            if clo and chapter["chapter_code"] not in clo["chapter_codes"]:
                clo["chapter_codes"].append(chapter["chapter_code"])
    for clo in clos:
        clo["chapter_codes"] = sorted(clo["chapter_codes"], key=_chapter_sort_key)


def expand_clo_refs(value: str) -> list[str]:
    if not value:
        return []
    codes: list[str] = []
    for start, end in _CLO_RANGE.findall(value):
        low, high = int(start), int(end)
        if low > high:
            low, high = high, low
        for number in range(low, high + 1):
            codes.append(f"CLO{number}")
    for token in _CLO_TOKEN.findall(value):
        codes.append(token.upper())
    # Preserve order, drop duplicates.
    return list(dict.fromkeys(codes))


def infer_bloom_target(description: str) -> int | None:
    lowered = (description or "").strip().lower()
    if not lowered:
        return None
    for verbs, level in _BLOOM_VERBS:
        if any(re.search(rf"\b{re.escape(verb)}\b", lowered) for verb in verbs):
            return level
    if lowered.startswith("be conscious"):
        return 2
    return 2


def _extract_plo_codes(value: str) -> list[str]:
    # Drop objective refs (4.1) before collecting PO-like tokens.
    cleaned = _OBJECTIVE_REF.sub(" ", value or "")
    return _clean_plo_codes(_PO_TOKEN.findall(cleaned))


def _clean_plo_codes(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in values:
        token = (raw or "").strip().lower()
        if not token:
            continue
        # Objectives (4.x) and subsection numbers (1.1 without letter) are not PLOs.
        if re.fullmatch(r"4\.\d", token):
            continue
        has_letter = bool(re.search(r"[a-z]", token))
        # Keep CTU-style POs (2.1.1a) or short lettered ones (2.3b); drop bare 1.1 subsection numbers.
        if token.count(".") < 2 and not has_letter:
            continue
        cleaned.append(token)
    return list(dict.fromkeys(cleaned))


def _clo_sort_key(code: str) -> tuple[int, str]:
    match = re.search(r"(\d+)", code or "")
    return (int(match.group(1)) if match else 0, code or "")


def _chapter_sort_key(code: str) -> tuple[int, str]:
    match = re.search(r"(\d+)", code or "")
    return (int(match.group(1)) if match else 0, code or "")
