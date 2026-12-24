"""
Docling OCR Engine — gọi Docling container qua HTTP API.

Được chọn qua PDF_OCR_ENGINE=docling, không tự fallback EasyOCR. Output: Markdown có cấu trúc
(heading, table, code block, formula).
"""

import json
import logging
import os
from pathlib import Path
import re
import tempfile
import time
from typing import Any

import requests
from pypdf import PdfReader, PdfWriter

from core.config import settings

logger = logging.getLogger(__name__)

SUPPORTED_RAPIDOCR_BACKENDS = {"onnxruntime", "openvino", "paddle", "torch"}


def is_docling_available() -> bool:
    """Kiểm tra Docling service có hoạt động."""
    try:
        resp = requests.get(f"{settings.docling_url}/health", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False


def _ocr_form_data() -> tuple[list[tuple[str, str]], str]:
    """Build a validated Docling OCR request without combining conflicting fields."""

    preset = settings.docling_ocr_preset or "auto"
    backend = settings.docling_ocr_backend or "onnxruntime"
    languages = list(settings.docling_ocr_languages)

    if preset != "rapidocr" or backend == "onnxruntime":
        fields = [("ocr_preset", preset)]
        fields.extend(("ocr_lang", language) for language in languages)
        return fields, backend

    if backend not in SUPPORTED_RAPIDOCR_BACKENDS:
        raise ValueError(f"Unsupported RapidOCR backend: {backend}")

    custom_config: dict[str, Any] = {"kind": "rapidocr", "backend": backend}
    if languages:
        custom_config["lang"] = languages
    return [("ocr_custom_config", json.dumps(custom_config, ensure_ascii=True))], backend


def ocr_pdf(file_path: str, *, force_ocr: bool = True) -> dict[str, Any]:
    """
    Gửi PDF tới Docling qua API bất đồng bộ, chờ kết quả và nhận về Markdown có cấu trúc.

    ``force_ocr=True`` for scanned/inadequate pages; set False only for optional
    layout enrichment of pages that already have a usable text layer.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File không tồn tại: {file_path}")

    started_at = time.perf_counter()
    logger.info("Gửi tài liệu tới Docling Async: %s", path.name)

    ocr_fields, requested_ocr_backend = _ocr_form_data()
    form_data: list[tuple[str, str]] = [
        ("to_formats", "md"),
        ("to_formats", "json"),
        ("do_ocr", "true"),
        ("force_ocr", "true" if force_ocr else "false"),
        ("images_scale", str(settings.docling_images_scale)),
        ("table_mode", settings.docling_table_mode),
        ("do_table_structure", str(settings.docling_do_table_structure).lower()),
        ("include_images", str(settings.docling_include_images).lower()),
    ]
    form_data.extend(ocr_fields)

    submit_started_at = time.perf_counter()
    with open(file_path, "rb") as f:
        response = requests.post(
            f"{settings.docling_url}/v1/convert/file/async",
            files={"files": (path.name, f, "application/pdf")},
            data=form_data,
            timeout=settings.docling_timeout,
        )
    response.raise_for_status()
    submit_ms = (time.perf_counter() - submit_started_at) * 1000
    task_id = response.json().get("task_id")
    if not task_id:
        raise RuntimeError("Không nhận được task_id từ Docling")

    logger.info("Docling Task ID: %s. Đang chờ xử lý...", task_id)

    status_url = f"{settings.docling_url}/v1/status/poll/{task_id}"
    poll_count = 0
    wait_started_at = time.perf_counter()
    deadline = wait_started_at + settings.docling_timeout
    while True:
        if time.perf_counter() >= deadline:
            raise TimeoutError("Docling job exceeded the configured timeout")
        poll_resp = requests.get(status_url, timeout=10)
        poll_resp.raise_for_status()
        poll_count += 1
        status_data = poll_resp.json()
        status = status_data.get("task_status")

        if status in {"success", "partial_success"}:
            break
        if status in {"failure", "skipped"}:
            logger.error("Docling task %s failed with status %s", task_id, status)
            raise RuntimeError(f"Docling job failed with status: {status}")

        time.sleep(max(settings.docling_poll_seconds, 0.1))

    wait_ms = (time.perf_counter() - wait_started_at) * 1000

    logger.info("Docling Task %s hoàn tất. Đang tải kết quả...", task_id)
    result_started_at = time.perf_counter()
    result_resp = requests.get(f"{settings.docling_url}/v1/result/{task_id}", timeout=60)
    result_resp.raise_for_status()
    result = result_resp.json()
    result_ms = (time.perf_counter() - result_started_at) * 1000

    document = result.get("document", {})
    markdown = document.get("md_content") or document.get("text_content") or ""

    pages = result.get("pages") or document.get("pages") or _pages_from_docling_json(document)
    if not pages:
        pages = _split_markdown_to_pages(markdown)

    logger.info(
        "Docling hoàn tất: %d trang, %d ký tự",
        len(pages),
        len(markdown),
    )

    return {
        "markdown": markdown,
        "pages": pages,
        "metadata": result.get("metadata") or {},
        "timings_ms": {
            "docling_submit": round(submit_ms, 2),
            "docling_wait": round(wait_ms, 2),
            "docling_result_download": round(result_ms, 2),
            "docling_total": round((time.perf_counter() - started_at) * 1000, 2),
        },
        "diagnostics": {
            "poll_count": poll_count,
            "task_status": status,
            "server_processing_seconds": result.get("processing_time"),
            "server_timings": result.get("timings") or {},
            "ocr_preset": settings.docling_ocr_preset,
            "ocr_backend": requested_ocr_backend,
            "page_count": len(pages),
        },
        "raw_document": document,
        "structured_blocks": _blocks_from_docling_json(document),
    }


def _load_docling_json(document: dict[str, Any]) -> dict[str, Any] | None:
    raw = document.get("json_content") or document.get("json")
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None
    return None


def _table_to_markdown(item: dict[str, Any]) -> str:
    data = item.get("data") or {}
    cells = data.get("table_cells") or []
    if not cells:
        return str(item.get("text") or "").strip()

    row_count = max(
        (int(cell.get("end_row_offset_idx", cell.get("start_row_offset_idx", 0))) for cell in cells),
        default=0,
    )
    col_count = max(
        (int(cell.get("end_col_offset_idx", cell.get("start_col_offset_idx", 0))) for cell in cells),
        default=0,
    )
    if row_count <= 0 or col_count <= 0:
        return str(item.get("text") or "").strip()

    grid = [["" for _ in range(col_count)] for _ in range(row_count)]
    for cell in cells:
        row = int(cell.get("start_row_offset_idx", 0))
        col = int(cell.get("start_col_offset_idx", 0))
        if 0 <= row < row_count and 0 <= col < col_count:
            grid[row][col] = str(cell.get("text") or "").replace("|", "\\|").strip()
    header = "| " + " | ".join(grid[0]) + " |"
    separator = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    body = ["| " + " | ".join(row) + " |" for row in grid[1:]]
    return "\n".join([header, separator, *body])


def _render_docling_item(item: dict[str, Any]) -> str:
    label = str(item.get("label") or "").lower()
    text = str(item.get("text") or "").strip()
    if label == "table":
        return _table_to_markdown(item)
    if not text:
        return ""
    if label == "title":
        return f"# {text}"
    if label in {"section_header", "heading"}:
        level = min(max(int(item.get("level") or 2), 1), 3)
        return f"{'#' * level} {text}"
    if label == "list_item":
        return f"- {text}"
    if label == "code":
        return f"```\n{text}\n```"
    if label in {"formula", "equation"}:
        return f"$$\n{text}\n$$"
    return text


def _rendered_provenance_parts(item: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """Split Docling text items that span pages using their source char spans."""

    provenance = [entry for entry in item.get("prov") or [] if isinstance(entry, dict)]
    if not provenance:
        return [({}, _render_docling_item(item))]
    source_text = str(item.get("text") or item.get("orig") or "")
    if len(provenance) == 1 or not source_text:
        return [(provenance[0], _render_docling_item(item))]

    parts: list[tuple[dict[str, Any], str]] = []
    for entry in provenance:
        span = entry.get("charspan")
        if not isinstance(span, (list, tuple)) or len(span) != 2:
            continue
        try:
            start, end = int(span[0]), int(span[1])
        except (TypeError, ValueError):
            continue
        if start < 0 or end <= start or end > len(source_text):
            continue
        sliced = dict(item)
        sliced["text"] = source_text[start:end]
        sliced["orig"] = source_text[start:end]
        rendered = _render_docling_item(sliced)
        if rendered:
            parts.append((entry, rendered))
    return parts or [(provenance[0], _render_docling_item(item))]


def _blocks_from_docling_json(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Return lossless-enough typed block descriptors from Docling JSON.

    The original JSON remains authoritative in ``raw_document``. These records
    only provide a stable adapter boundary for downstream parsing.
    """
    payload = _load_docling_json(document)
    if not payload:
        return []
    blocks: list[dict[str, Any]] = []
    seen_refs: set[str] = set()

    def resolve_ref(reference: str) -> Any:
        current: Any = payload
        for token in reference.removeprefix("#/").split("/"):
            if not token:
                continue
            token = token.replace("~1", "/").replace("~0", "~")
            try:
                current = current[int(token)] if isinstance(current, list) else current[token]
            except (KeyError, IndexError, TypeError, ValueError):
                return None
        return current

    def visit(raw_item: Any) -> None:
        if not isinstance(raw_item, dict):
            return
        reference = raw_item.get("$ref")
        if isinstance(reference, str):
            if reference in seen_refs:
                return
            seen_refs.add(reference)
            visit(resolve_ref(reference))
            return
        children = raw_item.get("children") or []
        if children:
            for child in children:
                visit(child)
            return
        label = str(raw_item.get("label") or "text").lower()
        for provenance, rendered in _rendered_provenance_parts(raw_item):
            if not rendered and label not in {"picture", "image"}:
                continue
            blocks.append(
                {
                    "block_type": {
                        "title": "heading",
                        "section_header": "heading",
                        "heading": "heading",
                        "list_item": "list",
                        "table": "table",
                        "code": "code",
                        "formula": "formula",
                        "equation": "formula",
                        "picture": "image",
                        "image": "image",
                        "caption": "caption",
                    }.get(label, "prose"),
                    "content": rendered,
                    "page_number": int(provenance.get("page_no") or 1),
                    "bbox": provenance.get("bbox"),
                    "label": label,
                    "structured_content": (
                        raw_item.get("data")
                        if label == "table"
                        else {"raw": rendered, "source_format": label}
                        if label in {"formula", "equation"}
                        else None
                    ),
                }
            )

    visit(payload.get("body") or {})
    return blocks


def ocr_pdf_pages(file_path: str, page_numbers: list[int]) -> dict[int, dict[str, Any]]:
    """Run Docling only for selected source pages and remap provenance.

    This prevents a single scanned/image page from forcing OCR over every good
    text-layer page in a mixed PDF.
    """
    if not page_numbers:
        return {}
    reader = PdfReader(file_path, strict=False)
    selected = sorted(set(page_numbers))
    if selected[0] < 1 or selected[-1] > len(reader.pages):
        raise ValueError("Selected OCR page is outside the PDF page range")
    writer = PdfWriter()
    for page_number in selected:
        writer.add_page(reader.pages[page_number - 1])
    handle = tempfile.NamedTemporaryFile(prefix="qbank-ocr-pages-", suffix=".pdf", delete=False)
    temp_path = Path(handle.name)
    try:
        with handle:
            writer.write(handle)
        # Selected pages are already filtered to OCR/layout needs; force OCR for
        # scan/inadequate pages so Docling does not trust an empty text layer.
        result = ocr_pdf(str(temp_path), force_ocr=True)
    finally:
        try:
            os.remove(temp_path)
        except FileNotFoundError:
            pass

    relative_pages = {
        int(page.get("page_number", index)): page
        for index, page in enumerate(result.get("pages") or [], start=1)
        if isinstance(page, dict)
    }
    relative_blocks: dict[int, list[dict]] = {}
    for block in result.get("structured_blocks") or []:
        relative_blocks.setdefault(int(block.get("page_number") or 1), []).append(block)

    mapped: dict[int, dict[str, Any]] = {}
    for relative_number, original_number in enumerate(selected, start=1):
        page = relative_pages.get(relative_number) or {}
        blocks = []
        for block in relative_blocks.get(relative_number, []):
            mapped_block = dict(block)
            mapped_block["page_number"] = original_number
            blocks.append(mapped_block)
        mapped[original_number] = {
            "text": page.get("text") or page.get("content") or "",
            "original_text": page.get("original_text") or page.get("text") or "",
            "formula_blocks": page.get("formula_blocks") or [],
            "structured_blocks": blocks,
            "diagnostics": result.get("diagnostics") or {},
        }
    if selected and result.get("raw_document"):
        mapped[selected[0]]["raw_document"] = result["raw_document"]
    return mapped


def _validate_docling_structured_json(doc_json: Any, md_text: str) -> tuple[bool, list[str]]:
    """Strictly validate Docling Serve `json_content` against the pinned Docling contract.

    Rules (G02 P0-02):
    - `doc_json` must be a dict explicitly containing `texts`, `tables`, and `pictures` as lists
      (missing collections are NEVER defaulted to empty lists).
    - Every item in `texts`, `tables`, and `pictures` must be a dict; each `texts` item must have
      a non-empty string `label` (and string/None `text`/`orig` if present).
    - Optional `body` (if present) must be a dict; `groups` (if present) must be a list of dicts.
    - If Markdown has visible non-comment text content, `texts` MUST NOT be empty.
    - If Markdown is non-empty at all, at least one of `texts`/`tables`/`pictures` must be non-empty.
    """
    errors: list[str] = []
    if not isinstance(doc_json, dict):
        return False, ["DOCLING_JSON_NOT_OBJECT"]

    for req_key in ("texts", "tables", "pictures"):
        if req_key not in doc_json:
            errors.append(f"DOCLING_JSON_MISSING_KEY:{req_key}")
        elif not isinstance(doc_json.get(req_key), list):
            errors.append(f"DOCLING_JSON_INVALID_TYPE:{req_key}")

    if "body" in doc_json and doc_json["body"] is not None and not isinstance(doc_json["body"], dict):
        errors.append("DOCLING_JSON_INVALID_TYPE:body")
    if "groups" in doc_json and doc_json["groups"] is not None:
        if not isinstance(doc_json["groups"], list) or not all(isinstance(g, dict) for g in doc_json["groups"]):
            errors.append("DOCLING_JSON_INVALID_TYPE:groups")

    if errors:
        return False, errors

    texts_raw = doc_json["texts"]
    tables_raw = doc_json["tables"]
    pictures_raw = doc_json["pictures"]

    for idx, item in enumerate(texts_raw):
        if not isinstance(item, dict):
            errors.append(f"DOCLING_TEXTS_ITEM_NOT_OBJECT:{idx}")
            break
        label = item.get("label")
        if not isinstance(label, str) or not label.strip():
            errors.append(f"DOCLING_TEXTS_ITEM_MISSING_LABEL:{idx}")
            break
        for tf in ("text", "orig"):
            if tf in item and item[tf] is not None and not isinstance(item[tf], str):
                errors.append(f"DOCLING_TEXTS_ITEM_INVALID_TEXT_FIELD:{idx}:{tf}")
                break

    for idx, item in enumerate(tables_raw):
        if not isinstance(item, dict):
            errors.append(f"DOCLING_TABLES_ITEM_NOT_OBJECT:{idx}")
            break

    for idx, item in enumerate(pictures_raw):
        if not isinstance(item, dict):
            errors.append(f"DOCLING_PICTURES_ITEM_NOT_OBJECT:{idx}")
            break

    md_stripped = (md_text or "").strip()
    md_without_comments = re.sub(r"<!--.*?-->", "", md_stripped, flags=re.DOTALL).strip()
    if md_without_comments and len(texts_raw) == 0:
        errors.append("DOCLING_STRUCTURED_TEXTS_EMPTY_FOR_NONEMPTY_MARKDOWN")
    elif md_stripped and (len(texts_raw) == 0 and len(tables_raw) == 0 and len(pictures_raw) == 0):
        errors.append("DOCLING_STRUCTURED_COLLECTIONS_ALL_EMPTY_FOR_NONEMPTY_MARKDOWN")

    return len(errors) == 0, errors


def ocr_pdf_pages_with_metadata(
    file_path: str,
    page_numbers: list[int],
    *,
    docling_url: str | None = None,
    ocr_preset: str = "tesseract",
    ocr_langs: tuple[str, ...] = ("vie", "eng"),
    images_scale: float = 2.0,
    timeout_sec: float = 120.0,
) -> dict[int, dict[str, Any]]:
    """Run Docling Serve synchronously per selected page with explicit OCR profile and full structured metadata.

    Selected winner from G02 EXP-03 calibration: `tesseract` (`vie` + `eng`), `force_ocr=true`,
    `images_scale=2.0`, `do_table_structure=true`, requesting BOTH `md` and `json` so downstream
    quality gates can inspect detected tables, formulas, code, pictures, and bboxes accurately.
    """
    if not page_numbers:
        return {}
    import io
    import httpx

    base_url = (docling_url or settings.docling_url).rstrip("/")
    reader = PdfReader(file_path, strict=False)
    selected = sorted(set(page_numbers))
    if selected[0] < 1 or selected[-1] > len(reader.pages):
        raise ValueError("Selected OCR page is outside the PDF page range")

    mapped: dict[int, dict[str, Any]] = {}
    with httpx.Client(timeout=timeout_sec) as client:
        for page_number in selected:
            writer = PdfWriter()
            writer.add_page(reader.pages[page_number - 1])
            buf = io.BytesIO()
            writer.write(buf)
            page_pdf_bytes = buf.getvalue()

            form_data: dict[str, Any] = {
                "to_formats": ["md", "json"],
                "do_ocr": "true",
                "force_ocr": "true",
                "images_scale": str(images_scale),
                "do_table_structure": "true",
                "ocr_preset": ocr_preset,
            }
            if ocr_langs:
                form_data["ocr_lang"] = list(ocr_langs)

            t0 = time.perf_counter()
            resp = client.post(
                f"{base_url}/v1/convert/file",
                files={"files": (f"page-{page_number}.pdf", page_pdf_bytes, "application/pdf")},
                data=form_data,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            resp.raise_for_status()
            body = resp.json()
            if not isinstance(body, dict):
                body = {}
            docling_status = body.get("status")
            docling_status_ok = str(docling_status or "").strip().lower() == "success"

            document = body.get("document")
            if not isinstance(document, dict):
                document = {}
            md_text = str(document.get("md_content") or document.get("text_content") or "")

            doc_json = _load_docling_json(document)
            json_structure_valid, structure_errors = _validate_docling_structured_json(doc_json, md_text)
            structured_metadata_verified = bool(docling_status_ok and json_structure_valid)

            raw_blocks = _blocks_from_docling_json(document) if structured_metadata_verified else []
            remapped_blocks = []
            for blk in raw_blocks:
                mb = dict(blk)
                mb["page_number"] = page_number
                remapped_blocks.append(mb)

            if structured_metadata_verified and isinstance(doc_json, dict):
                tables_raw = doc_json["tables"]
                pictures_raw = doc_json["pictures"]
                texts_raw = doc_json["texts"]
                table_count: int | None = len(tables_raw)
                picture_count: int | None = len(pictures_raw)
                formula_count: int | None = sum(
                    1 for t in texts_raw if str(t.get("label") or "").lower() in {"formula", "equation"}
                )
                code_count: int | None = sum(
                    1 for t in texts_raw if str(t.get("label") or "").lower() == "code"
                )
            else:
                table_count = None
                picture_count = None
                formula_count = None
                code_count = None

            mapped[page_number] = {
                "text": md_text.strip(),
                "original_text": md_text.strip(),
                "raw_page_pdf_bytes": page_pdf_bytes,
                "formula_blocks": [b for b in remapped_blocks if b.get("block_type") == "formula"],
                "structured_blocks": remapped_blocks,
                "diagnostics": {
                    "engine": "docling",
                    "ocr_preset": ocr_preset,
                    "ocr_langs": list(ocr_langs),
                    "images_scale": images_scale,
                    "elapsed_ms": elapsed_ms,
                    "docling_status": docling_status,
                    "docling_status_ok": docling_status_ok,
                    "json_structure_valid": json_structure_valid,
                    "structured_validation_errors": structure_errors,
                    "structured_metadata_verified": structured_metadata_verified,
                    "fallback_text_only": False,
                    "table_count": table_count,
                    "picture_count": picture_count,
                    "formula_count": formula_count,
                    "code_count": code_count,
                },
            }
    return mapped


def _pages_from_docling_json(document: dict[str, Any]) -> list[dict[str, Any]]:
    payload = _load_docling_json(document)
    if not payload:
        return []

    page_parts: dict[int, list[str]] = {}
    seen_refs: set[str] = set()

    def resolve_ref(reference: str) -> Any:
        current: Any = payload
        for token in reference.removeprefix("#/").split("/"):
            if not token:
                continue
            token = token.replace("~1", "/").replace("~0", "~")
            try:
                current = current[int(token)] if isinstance(current, list) else current[token]
            except (KeyError, IndexError, TypeError, ValueError):
                return None
        return current

    def visit(raw_item: Any) -> None:
        if not isinstance(raw_item, dict):
            return
        reference = raw_item.get("$ref")
        if isinstance(reference, str):
            if reference in seen_refs:
                return
            seen_refs.add(reference)
            visit(resolve_ref(reference))
            return

        children = raw_item.get("children") or []
        if children:
            for child in children:
                visit(child)
            return

        for provenance, rendered in _rendered_provenance_parts(raw_item):
            if not rendered:
                continue
            page_number = int(provenance.get("page_no") or 1)
            page_parts.setdefault(max(page_number, 1), []).append(rendered)

    visit(payload.get("body") or {})
    if not page_parts:
        fallback_items: list[dict[str, Any]] = []
        for collection_name in ("texts", "tables", "key_value_items"):
            values = payload.get(collection_name) or []
            if isinstance(values, list):
                fallback_items.extend(value for value in values if isinstance(value, dict))
        fallback_items.sort(
            key=lambda item: (
                int(((item.get("prov") or [{}])[0]).get("page_no") or 1),
                -float((((item.get("prov") or [{}])[0]).get("bbox") or {}).get("t") or 0),
            )
        )
        for item in fallback_items:
            visit(item)

    return [
        {
            "page_number": page_number,
            "text": "\n\n".join(parts).strip(),
            "original_text": "\n\n".join(parts).strip(),
            "formula_blocks": [],
        }
        for page_number, parts in sorted(page_parts.items())
    ]


def _split_markdown_to_pages(markdown: str) -> list[dict[str, Any]]:
    """
    Nếu Docling trả markdown nguyên khối (không chia trang),
    tạo 1 page duy nhất chứa toàn bộ nội dung.
    """
    if not markdown.strip():
        return []
    return [
        {
            "page_number": 1,
            "text": markdown.strip(),
            "original_text": markdown.strip(),
            "formula_blocks": [],
        }
    ]
