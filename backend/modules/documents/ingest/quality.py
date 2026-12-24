from __future__ import annotations

import math
import re
from collections import Counter
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from modules.documents.ingest.models import ParsedDocument


VALID_ASSET_STATUSES = {"stored", "reference_only", "unsupported", "failed"}
PROTECTED_BLOCK_TYPES = {"table", "code", "formula"}
TYPED_BLOCK_TYPES = {"table", "code", "formula", "image", "diagram", "caption"}


@dataclass
class QualityReport:
    status: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.status != "quality_failed"

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "metrics": dict(self.metrics),
        }


def text_quality_metrics(value: str) -> dict[str, float | int]:
    text = unicodedata.normalize("NFC", value or "")
    tokens = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    alpha_tokens = [token for token in tokens if token.isalpha()]
    single_alpha = sum(len(token) == 1 for token in alpha_tokens)
    controls = sum(unicodedata.category(char) == "Cc" and char not in "\n\r\t" for char in text)
    non_whitespace = len("".join(text.split()))
    code_symbols = sum(char in "{}[]();=<>+-*/" for char in text)
    return {
        "characters": len(text),
        "non_whitespace_characters": non_whitespace,
        "tokens": len(tokens),
        "single_alpha_ratio": round(single_alpha / max(len(alpha_tokens), 1), 6),
        "replacement_ratio": round(text.count("\ufffd") / max(len(text), 1), 6),
        "control_ratio": round(controls / max(len(text), 1), 6),
        "whitespace_ratio": round(1.0 - non_whitespace / max(len(text), 1), 6),
        "code_symbol_ratio": round(code_symbols / max(non_whitespace, 1), 6),
    }


def text_quality_score(value: str) -> float:
    metrics = text_quality_metrics(value)
    density = min(float(metrics["non_whitespace_characters"]) / 150.0, 1.0)
    score = density
    code_discount = max(0.15, 1.0 - min(float(metrics["code_symbol_ratio"]) * 8.0, 0.85))
    score -= min(float(metrics["single_alpha_ratio"]) * 1.5 * code_discount, 0.8)
    score -= min(float(metrics["replacement_ratio"]) * 20.0, 1.0)
    score -= min(float(metrics["control_ratio"]) * 20.0, 1.0)
    score -= max(float(metrics["whitespace_ratio"]) - 0.55, 0.0)
    return round(max(0.0, min(score, 1.0)), 6)


def validate_parsed_document(document: ParsedDocument) -> QualityReport:
    errors: list[str] = []
    warnings: list[str] = []
    block_count = 0
    for unit in document.units:
        if unit.quality.get("status") == "quality_failed":
            errors.append(
                f"unit {unit.unit_number}: {unit.quality.get('reason') or 'extraction quality failed'}"
            )
        for block in unit.content_blocks:
            block_count += 1
            provenance = block.provenance
            if not provenance.source_file_name:
                errors.append(f"{block.block_id}: missing source_file_name")
            if not provenance.source_uri or not provenance.document_id:
                errors.append(f"{block.block_id}: missing source identity")
            if provenance.page_number is None and not provenance.source_location:
                errors.append(f"{block.block_id}: missing source location")
            if block.block_type == "code" and block.content.count("```") % 2:
                errors.append(f"{block.block_id}: unbalanced code fence")
            if block.part_count and block.block_type in PROTECTED_BLOCK_TYPES and not block.continuation_of:
                errors.append(f"{block.block_id}: protected continuation missing parent")
            if block.validation_status == "failed":
                errors.append(f"{block.block_id}: block validation failed")
            elif block.validation_status == "needs_review":
                warnings.append(f"{block.block_id}: block needs review")
            if block.block_type == "table":
                rows = block.structured_content.get("rows") if isinstance(block.structured_content, dict) else None
                if not isinstance(rows, list) or not rows or not all(isinstance(row, list) for row in rows):
                    errors.append(f"{block.block_id}: table cell grid missing")
                else:
                    widths = {len(row) for row in rows}
                    if len(widths) != 1:
                        errors.append(f"{block.block_id}: table cell grid is ragged")
                if block.provenance.page_number is not None and block.provenance.bbox is None:
                    warnings.append(f"{block.block_id}: table bbox missing")
            if block.block_type == "formula":
                formula = block.structured_content if isinstance(block.structured_content, dict) else {}
                if not any(formula.get(key) for key in ("raw", "latex", "mathml", "omml")):
                    errors.append(f"{block.block_id}: formula raw representation missing")
                if block.provenance.bbox is None and block.provenance.page_number is not None:
                    warnings.append(f"{block.block_id}: formula bbox missing")
            if block.block_type in {"image", "diagram"} and not block.asset_ids:
                errors.append(f"{block.block_id}: visual block missing source asset")
            if block.block_type == "caption" and not block.content.strip():
                errors.append(f"{block.block_id}: empty caption")
    for asset in document.assets:
        if asset.status not in VALID_ASSET_STATUSES:
            errors.append(f"{asset.asset_id}: invalid asset status")
        if asset.status in {"unsupported", "failed"} and not asset.reason:
            errors.append(f"{asset.asset_id}: asset failure reason missing")
        if asset.validation_status == "failed":
            errors.append(f"{asset.asset_id}: asset validation failed")
        elif asset.validation_status == "needs_review":
            warnings.append(f"{asset.asset_id}: asset needs review")
        if asset.status in {"stored", "reference_only"} and not asset.storage_uri:
            errors.append(f"{asset.asset_id}: asset storage/reference URI missing")
        if asset.status in {"stored", "reference_only"} and not asset.content_sha256:
            warnings.append(f"{asset.asset_id}: asset content hash missing")
        if asset.provenance.page_number is not None and asset.provenance.bbox is None:
            warnings.append(f"{asset.asset_id}: asset bbox missing")
        if asset.derived_description and not asset.derived_description.model_version:
            errors.append(f"{asset.asset_id}: derived description model version missing")
        if asset.derived_description and asset.derived_description.text == asset.source_content:
            warnings.append(f"{asset.asset_id}: derived description duplicates source content")
    if not document.units:
        errors.append("document has no units")
    if not block_count:
        errors.append("document has no content blocks")
    metrics = {
        "units": len(document.units),
        "blocks": block_count,
        "assets": len(document.assets),
    }
    status = "quality_failed" if errors else "needs_review" if warnings else "passed"
    return QualityReport(status, errors, warnings, metrics)


def validate_chunks(chunks: list[dict]) -> QualityReport:
    errors: list[str] = []
    warnings: list[str] = []
    content_counts = Counter(chunk.get("content") or "" for chunk in chunks)
    duplicate_groups = sum(count > 1 for content, count in content_counts.items() if content.strip())
    if duplicate_groups:
        warnings.append(f"{duplicate_groups} exact duplicate content groups; source occurrences retained")
    long_whitespace = 0
    if not chunks:
        errors.append("no chunks generated")
    for chunk in chunks:
        metadata = chunk.get("metadata") or {}
        chunk_id = chunk.get("chunk_id") or "unknown"
        if not metadata.get("source_file_name"):
            errors.append(f"{chunk_id}: missing source_file_name")
        if not metadata.get("document_id") or not metadata.get("source_uri"):
            errors.append(f"{chunk_id}: missing source identity")
        if not metadata.get("page_marks") and not metadata.get("source_locations"):
            errors.append(f"{chunk_id}: missing source location")
        content = chunk.get("content") or ""
        if not content.strip():
            errors.append(f"{chunk_id}: empty chunk")
        if re.search(r"[ \t]{20,}", content):
            long_whitespace += 1
            warnings.append(f"{chunk_id}: long layout whitespace; verify protected content")
        if metadata.get("content_type") == "code" and content.count("```") % 2:
            errors.append(f"{chunk_id}: unbalanced code fence")
        if metadata.get("part_count") and metadata.get("content_type") in PROTECTED_BLOCK_TYPES:
            if not metadata.get("continuation_of"):
                errors.append(f"{chunk_id}: protected continuation missing parent")
        if "failed" in (metadata.get("validation_statuses") or []):
            errors.append(f"{chunk_id}: contains failed source block")
        elif metadata.get("requires_review"):
            warnings.append(f"{chunk_id}: contains source block needing review")
    return QualityReport(
        "quality_failed" if errors else "needs_review" if warnings else "passed",
        errors,
        warnings,
        {
            "chunks": len(chunks),
            "exact_duplicate_groups": duplicate_groups,
            "duplicate_chunks": sum(count - 1 for content, count in content_counts.items() if content.strip()),
            "long_whitespace_chunks": long_whitespace,
        },
    )


# ==============================================================================
# G02 OCR Usability & Fail-Closed Rich-Content Quarantine Gate (T18 / EXP-03)
# ==============================================================================

_OCR_HTML_ENTITY_RE = re.compile(r"&#\d+;|&(?:amp|lt|gt|nbsp|quot);")
_OCR_CODE_LINE_RE = re.compile(
    r"(?:^\s*```|^\s*(?:def\s+[A-Za-z_]\w*\s*\(|class\s+[A-Za-z_]\w*\s*[:(]|for\s+[A-Za-z_]\w*\s+in\s+|while\s+[^.\n]+:\s*$|return\s+[\w\(\[\-\'\"]|import\s+[A-Za-z_]\w*|from\s+[A-Za-z_][\w.]*\s+import\s+|#include\s*<)|"
    r"\b(?:SELECT\s+.+\s+FROM\s+|INSERT\s+INTO\s+|UPDATE\s+\w+\s+SET\s+|DELETE\s+FROM\s+|ORDER\s+BY\s+|GROUP\s+BY\s+)|=>|->|!=|==|;\s*$)",
    re.MULTILINE,
)
_OCR_FORMULA_CUE_RE = re.compile(
    r"(?:\$\$|\b(?:sqrt|sum|log2|log|ln|sin|cos|tan|lim|sigma|Var|NPV|E_d|Q_be)\s*[\(=]|[A-Za-z_][A-Za-z0-9_()\s]{0,16}=\s*[^=\n]{2,}|[∑√≤≥±×÷^])"
)
_OCR_TABLE_MD_RE = re.compile(r"^\s*\|.+\|.+\|\s*$", re.MULTILINE)
_OCR_GARBLED_ALNUM_RE = re.compile(r"\b(?:[A-Z]\d{3,}|\d{5,}\s+[A-Z]\d{3,}|[a-z]{2,}\d+[a-z]{2,})\b")


def estimate_pdf_page_dpi(raw_pdf_bytes: bytes | None, page_index: int = 0) -> float | None:
    """Estimate effective scan DPI of a rasterized PDF page from its largest /Image XObject."""
    if not raw_pdf_bytes:
        return None
    try:
        import io
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_pdf_bytes), strict=False)
        if page_index < 0 or page_index >= len(reader.pages):
            return None
        page = reader.pages[page_index]
        media = page.mediabox
        page_w_in = max(float(media.width) / 72.0, 0.1)
        page_h_in = max(float(media.height) / 72.0, 0.1)
        resources = page.get("/Resources")
        if hasattr(resources, "get_object"):
            resources = resources.get_object()
        if not resources or not hasattr(resources, "get"):
            return None
        xobjects = resources.get("/XObject")
        if hasattr(xobjects, "get_object"):
            xobjects = xobjects.get_object()
        if not xobjects or not hasattr(xobjects, "values"):
            return None
        best_dpi: float | None = None
        for raw_obj in xobjects.values():
            obj = raw_obj.get_object() if hasattr(raw_obj, "get_object") else raw_obj
            if not obj or not hasattr(obj, "get"):
                continue
            if str(obj.get("/Subtype") or "") != "/Image":
                continue
            w_px = int(obj.get("/Width") or 0)
            h_px = int(obj.get("/Height") or 0)
            if w_px <= 0 or h_px <= 0:
                continue
            dpi = min(w_px / page_w_in, h_px / page_h_in)
            if best_dpi is None or dpi > best_dpi:
                best_dpi = dpi
        return round(best_dpi, 2) if best_dpi is not None else None
    except Exception:
        return None


def _estimate_scan_blur_and_grid(raw_pdf_bytes: bytes | None, page_index: int = 0) -> dict[str, float | bool | None]:
    """Compute lightweight CPU visual diagnostics (sharpness & ruled-box/table line density) on a scanned PDF page."""
    if not raw_pdf_bytes:
        return {"visual_probe_ok": False, "edge_energy": None, "edge_fg_mean": None, "has_ruled_boxes": None}
    try:
        from PIL import ImageFilter, ImageStat
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(raw_pdf_bytes)
        try:
            if page_index < 0 or page_index >= len(pdf):
                return {"visual_probe_ok": False, "edge_energy": None, "edge_fg_mean": None, "has_ruled_boxes": None}
            page = pdf[page_index]
            gray = page.render(scale=1.5).to_pil().convert("L")
            edges = gray.filter(ImageFilter.FIND_EDGES)
            edge_std = float(ImageStat.Stat(edges).stddev[0])
            # Whitespace-invariant stroke edge sharpness on foreground edge pixels (calibrated on G02 calibration split)
            hist = edges.histogram()
            fg_sum = sum(v * c for v, c in enumerate(hist) if v >= 15)
            fg_cnt = sum(c for v, c in enumerate(hist) if v >= 15)
            fg_mean = round(fg_sum / fg_cnt, 2) if fg_cnt > 0 else 0.0
            # Detect long continuous dark horizontal lines (typical of ruled tables / formula boxes / code boxes)
            w, h = gray.size
            pix = gray.load()
            long_h_lines = 0
            min_run = int(w * 0.45)
            for y in range(0, h, 2):
                run = 0
                best_run = 0
                for x in range(0, w, 2):
                    if pix[x, y] < 160:
                        run += 2
                        if run > best_run:
                            best_run = run
                    else:
                        run = 0
                if best_run >= min_run:
                    long_h_lines += 1
            return {
                "visual_probe_ok": True,
                "edge_energy": round(edge_std, 2),
                "edge_fg_mean": fg_mean,
                "has_ruled_boxes": long_h_lines >= 2,
            }
        finally:
            pdf.close()
    except Exception:
        return {"visual_probe_ok": False, "edge_energy": None, "edge_fg_mean": None, "has_ruled_boxes": None}


def _is_finite_nonneg_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value)) and float(value) >= 0.0


def assess_ocr_page_usability(
    *,
    text: str,
    structured_blocks: list[dict] | None = None,
    diagnostics: dict | None = None,
    raw_pdf_bytes: bytes | None = None,
    page_index: int = 0,
    min_auto_dpi: float = 180.0,
    min_quality_score: float = 0.72,
    min_edge_energy: float = 18.0,
    min_edge_fg_mean: float = 135.0,
) -> dict:
    """Fail-closed OCR page usability & rich-content quarantine gate (G02 T18 / EXP-03).

    Guarantees:
    - Clear >=200 DPI sharp VI/EN prose with verified Docling structured metadata passes as `AUTO_USABLE`.
    - Text-only fallback, Docling partial/failure status, malformed/missing structured JSON, unknown DPI,
      unavailable visual diagnostics, or blurred/degraded scans (even at >=200 DPI) fail CLOSED into `QUARANTINED`.
    - Scanned tables, formulas, code blocks, pictures, or ruled-box structures are ALWAYS quarantined
      for lecturer verification so zero corrupted rich content leaks into auto-usable RAG/generation.
    """
    normalized = unicodedata.normalize("NFC", text or "").strip()
    metrics = text_quality_metrics(normalized)
    score = text_quality_score(normalized)
    reasons: list[str] = []

    if int(metrics["non_whitespace_characters"]) < 40:
        reasons.append("OCR_TEXT_TOO_SHORT_OR_EMPTY")
    if float(metrics["replacement_ratio"]) > 0.01:
        reasons.append("OCR_REPLACEMENT_CHARACTERS_DETECTED")
    if float(metrics["control_ratio"]) > 0.005:
        reasons.append("OCR_CONTROL_CHARACTERS_DETECTED")
    if float(metrics["single_alpha_ratio"]) > 0.08:
        reasons.append("OCR_EXCESSIVE_FRAGMENTED_SINGLE_CHARS")
    if score < min_quality_score:
        reasons.append(f"OCR_QUALITY_SCORE_BELOW_FLOOR:{score:.3f}<{min_quality_score:.2f}")

    diag = diagnostics if isinstance(diagnostics, dict) else {}

    # P0-01: Fail-closed verification of Docling structured OCR contract (NEVER equate UNKNOWN with VERIFIED_ABSENT)
    if diag.get("fallback_text_only") is True:
        reasons.append("OCR_TEXT_ONLY_FALLBACK_UNVERIFIED_STRUCTURE")
    docling_status = diag.get("docling_status")
    if diag.get("docling_status_ok") is False or (
        "docling_status" in diag and str(docling_status or "").strip().lower() != "success"
    ):
        reasons.append(f"DOCLING_STATUS_NOT_SUCCESS:{docling_status if docling_status is not None else 'missing'}")
    if diag.get("json_structure_valid") is False:
        reasons.append("DOCLING_JSON_STRUCTURE_MISSING_OR_MALFORMED")
    if diag.get("structured_metadata_verified") is not True:
        reasons.append("OCR_STRUCTURED_METADATA_UNVERIFIED")

    count_keys = ("table_count", "formula_count", "code_count", "picture_count")
    if not all(type(diag.get(k)) is int and diag.get(k) >= 0 for k in count_keys):
        reasons.append("OCR_RICH_CONTENT_COUNTS_UNKNOWN")

    # P1-01: Fail-closed DPI verification (missing/unknown/non-finite DPI cannot pass as AUTO_USABLE)
    est_dpi = estimate_pdf_page_dpi(raw_pdf_bytes, page_index=page_index)
    if est_dpi is None and diag.get("estimated_dpi") is not None and not isinstance(diag.get("estimated_dpi"), bool):
        try:
            cand_dpi = float(diag["estimated_dpi"])
            if math.isfinite(cand_dpi) and cand_dpi > 0.0:
                est_dpi = cand_dpi
        except (TypeError, ValueError):
            est_dpi = None
    if est_dpi is None or not math.isfinite(float(est_dpi)):
        reasons.append("SCAN_DPI_UNKNOWN")
    elif est_dpi < min_auto_dpi:
        reasons.append(f"LOW_SCAN_DPI:{est_dpi:.1f}<{min_auto_dpi:.1f}")

    # P1-01: Fail-closed visual sharpness & ruled-box verification (strict finite values for all required fields)
    if raw_pdf_bytes:
        visual = _estimate_scan_blur_and_grid(raw_pdf_bytes, page_index=page_index)
    elif diag.get("visual_probe_ok") is True:
        visual = {
            "visual_probe_ok": True,
            "edge_energy": diag.get("edge_energy"),
            "edge_fg_mean": diag.get("edge_fg_mean"),
            "has_ruled_boxes": diag.get("has_ruled_boxes"),
        }
    else:
        visual = {"visual_probe_ok": False, "edge_energy": None, "edge_fg_mean": None, "has_ruled_boxes": None}

    if visual.get("visual_probe_ok") is not True:
        reasons.append("VISUAL_DIAGNOSTICS_UNAVAILABLE")
    else:
        raw_ruled = visual.get("has_ruled_boxes")
        if not isinstance(raw_ruled, bool):
            reasons.append("VISUAL_DIAGNOSTICS_MALFORMED:has_ruled_boxes")
        elif raw_ruled:
            reasons.append("SCANNED_RULED_BOX_OR_TABLE_DETECTED")

        raw_edge_energy = visual.get("edge_energy")
        if not _is_finite_nonneg_number(raw_edge_energy):
            reasons.append("VISUAL_DIAGNOSTICS_MALFORMED:edge_energy")
        else:
            edge_energy = float(raw_edge_energy)
            if edge_energy < min_edge_energy:
                reasons.append(f"SCAN_IMAGE_BLUR_OR_LOW_EDGE_ENERGY:{edge_energy}<{min_edge_energy:.1f}")

        raw_edge_fg_mean = visual.get("edge_fg_mean")
        if not _is_finite_nonneg_number(raw_edge_fg_mean):
            reasons.append("VISUAL_DIAGNOSTICS_MALFORMED:edge_fg_mean")
        else:
            edge_fg_mean = float(raw_edge_fg_mean)
            if edge_fg_mean < min_edge_fg_mean:
                reasons.append(f"SCAN_STROKE_BLUR_DETECTED:{edge_fg_mean:.2f}<{min_edge_fg_mean:.1f}")

    # Structured block rich-content check from Docling JSON
    rich_block_types: set[str] = set()
    for blk in structured_blocks or []:
        if not isinstance(blk, dict):
            continue
        btype = str(blk.get("block_type") or "").lower()
        blabel = str(blk.get("label") or "").lower()
        if btype in {"table", "formula", "code", "image", "diagram"} or blabel in {"table", "formula", "equation", "code", "picture", "image"}:
            rich_block_types.add(btype or blabel)
    for diag_key, tag in (
        ("table_count", "table"),
        ("formula_count", "formula"),
        ("code_count", "code"),
        ("picture_count", "picture"),
    ):
        val = diag.get(diag_key)
        if type(val) is int and val > 0:
            rich_block_types.add(tag)
    if rich_block_types:
        reasons.append(f"SCANNED_RICH_CONTENT_REQUIRES_VERIFICATION:{','.join(sorted(rich_block_types))}")

    # Text/Markdown safety net for formulas, code, tables, HTML entities, or garbled alphanumeric tokens
    if _OCR_HTML_ENTITY_RE.search(normalized):
        reasons.append("OCR_HTML_ENTITY_ARTIFACT_DETECTED")
    if _OCR_TABLE_MD_RE.search(normalized):
        reasons.append("SCANNED_TABLE_MARKDOWN_DETECTED")
    if _OCR_CODE_LINE_RE.search(normalized):
        reasons.append("SCANNED_CODE_PATTERN_DETECTED")
    if _OCR_FORMULA_CUE_RE.search(normalized):
        reasons.append("SCANNED_FORMULA_PATTERN_DETECTED")
    if _OCR_GARBLED_ALNUM_RE.search(normalized):
        reasons.append("OCR_GARBLED_ALPHANUMERIC_TOKEN_DETECTED")

    # Deduplicate reasons preserving order
    dedup_reasons = list(dict.fromkeys(reasons))
    auto_usable = len(dedup_reasons) == 0
    return {
        "auto_usable": auto_usable,
        "decision": "AUTO_USABLE" if auto_usable else "QUARANTINED",
        "reasons": dedup_reasons,
        "quality_score": score,
        "estimated_dpi": est_dpi,
        "visual": visual,
        "text_metrics": metrics,
        "rich_block_types": sorted(rich_block_types),
    }

