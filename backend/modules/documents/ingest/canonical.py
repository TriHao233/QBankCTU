"""QBankCTU V3 Canonical Document Representation (Section 8.2).

Converts any ParsedDocument (PDF, DOCX, legacy DOC->DOCX, Markdown, TXT) into a
uniform, immutable-versioned CanonicalDocument containing:
- Hierarchical Sections (maintaining multi-level heading_path without flattening).
- Typed ContentBlocks with required V3 metadata (block_id, document_version_id,
  parent_id, block_type, heading_path, reading_order, content, nullable page_number,
  bounding_box, source_offsets, content_hash, extraction_method, extraction_status,
  review_status, extraction_version).
- Canonical SourceSpans (exact anchor for evidence grounding & citation verification).
- Explicit ExtractionIssues for unreadable/low-confidence content (never silently dropped
  and never eligible as question evidence until verified).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from modules.documents.ingest.models import ContentBlock, ParsedDocument

PAGED_DOCUMENT_TYPES = frozenset({"pdf"})

ExtractionStatus = Literal["EXTRACTED", "LOW_CONFIDENCE", "UNREADABLE", "EDITED_BY_LECTURER"]
ReviewStatus = Literal["UNREVIEWED", "VERIFIED", "NEEDS_REVIEW", "REJECTED"]
IssueSeverity = Literal["INFO", "WARNING", "ERROR", "CRITICAL"]


class CanonicalSourceSpan(BaseModel):
    span_id: str
    document_version_id: str
    block_id: str
    section_id: str
    heading_path: list[str] = Field(default_factory=list)
    page_number: int | None = None
    bounding_box: list[float] | None = None
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    source_offsets: dict[str, Any] = Field(default_factory=dict)
    exact_text: str
    content_hash: str
    evidence_eligible: bool = True


class ExtractionIssue(BaseModel):
    issue_id: str
    document_version_id: str
    block_id: str | None = None
    page_number: int | None = None
    severity: IssueSeverity
    code: str
    message: str
    extraction_method: str | None = None
    blocks_evidence_use: bool = True


class CanonicalBlock(BaseModel):
    block_id: str
    document_version_id: str
    parent_id: str
    block_type: str
    heading_path: list[str] = Field(default_factory=list)
    heading_level: int | None = None
    reading_order: int = Field(ge=0)
    content: str
    structured_content: dict[str, Any] | list[Any] | None = None
    page_number: int | None = None
    bounding_box: list[float] | None = None
    source_offsets: dict[str, Any] = Field(default_factory=dict)
    content_hash: str
    extraction_method: str
    extraction_status: ExtractionStatus = "EXTRACTED"
    review_status: ReviewStatus = "UNREVIEWED"
    extraction_version: str = "v3.0"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    asset_ids: list[str] = Field(default_factory=list)
    span_id: str
    evidence_eligible: bool = True


class CanonicalSection(BaseModel):
    section_id: str
    document_version_id: str
    parent_section_id: str | None = None
    title: str
    level: int = Field(ge=0, le=6)
    heading_path: list[str] = Field(default_factory=list)
    reading_order: int = Field(ge=0)
    block_ids: list[str] = Field(default_factory=list)
    child_section_ids: list[str] = Field(default_factory=list)


class CanonicalAsset(BaseModel):
    asset_id: str
    document_version_id: str
    asset_type: str
    status: str
    storage_uri: str | None = None
    source_caption: str | None = None
    content_sha256: str | None = None
    page_number: int | None = None
    reason: str | None = None


class CanonicalDocument(BaseModel):
    document_id: str
    document_version_id: str
    document_type: str
    source_file_name: str
    source_uri: str
    extraction_version: str = "v3.0"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    language_hint: str = "unknown"
    metadata: dict[str, Any] = Field(default_factory=dict)
    sections: list[CanonicalSection] = Field(default_factory=list)
    blocks: list[CanonicalBlock] = Field(default_factory=list)
    source_spans: list[CanonicalSourceSpan] = Field(default_factory=list)
    assets: list[CanonicalAsset] = Field(default_factory=list)
    extraction_issues: list[ExtractionIssue] = Field(default_factory=list)

    def eligible_blocks(self) -> list[CanonicalBlock]:
        return [b for b in self.blocks if b.evidence_eligible and b.content.strip()]

    def span_map(self) -> dict[str, CanonicalSourceSpan]:
        return {s.span_id: s for s in self.source_spans}

    def section_map(self) -> dict[str, CanonicalSection]:
        return {s.section_id: s for s in self.sections}

    def block_map(self) -> dict[str, CanonicalBlock]:
        return {b.block_id: b for b in self.blocks}


_VIETNAMESE_DIACRITIC_RE = re.compile(
    r"[ăâđêôơưĂÂĐÊÔƠƯáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]"
)
_HEADING_PREFIX_RE = re.compile(r"^\s*(#{1,6})\s+")
_CHAPTER_LEVEL_RE = re.compile(r"^\s*(?:chương|chuong|chapter|phần|phan|part)\s+(?:[ivxlcdm]+|\d+)\b", re.IGNORECASE)
_NUMBERED_SUBHEADING_RE = re.compile(r"^\s*(\d+(?:\.\d+){1,4})\b")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", text).encode("utf-8")).hexdigest()


def _infer_heading_level(block: ContentBlock) -> int:
    if isinstance(block.structured_content, dict):
        lvl = block.structured_content.get("heading_level") or block.structured_content.get("level")
        if isinstance(lvl, int) and 1 <= lvl <= 6:
            return lvl
    text = block.content.strip()
    md_match = _HEADING_PREFIX_RE.match(text)
    if md_match:
        return len(md_match.group(1))
    if _CHAPTER_LEVEL_RE.match(text):
        return 1
    num_match = _NUMBERED_SUBHEADING_RE.match(text)
    if num_match:
        depth = len(num_match.group(1).split("."))
        return max(1, min(6, depth))
    return 2


def _clean_heading_title(text: str) -> str:
    cleaned = _HEADING_PREFIX_RE.sub("", text.strip()).strip()
    return cleaned or "Untitled Section"


def _detect_language_hint(text: str) -> str:
    sample = text[:8000]
    if not sample.strip():
        return "unknown"
    vi_hits = len(_VIETNAMESE_DIACRITIC_RE.findall(sample))
    ascii_words = len(re.findall(r"\b[A-Za-z]{3,}\b", sample))
    if vi_hits >= 5 and ascii_words >= 30 and (vi_hits / max(len(sample), 1)) < 0.03:
        return "multilingual"
    if vi_hits >= 5:
        return "vi"
    if ascii_words >= 5:
        return "en"
    return "unknown"


def _effective_page_number(document_type: str, raw_page_number: int | None) -> int | None:
    """Section 8.2: Never invent fake page numbers for TXT, Markdown, or DOCX."""
    if document_type.lower().strip() not in PAGED_DOCUMENT_TYPES:
        return None
    if isinstance(raw_page_number, int) and raw_page_number >= 1:
        return raw_page_number
    return None


def build_canonical_document(
    parsed: ParsedDocument,
    *,
    document_version_id: str,
    extraction_version: str = "v3.0",
    low_confidence_threshold: float = 0.45,
) -> CanonicalDocument:
    """Build a CanonicalDocument with hierarchical sections, source spans, and extraction issues."""
    doc_type = (parsed.document_type or "unknown").lower().strip()
    root_section_id = f"{document_version_id}:sec:root"
    root_section = CanonicalSection(
        section_id=root_section_id,
        document_version_id=document_version_id,
        parent_section_id=None,
        title=parsed.source_file_name or "Document Root",
        level=0,
        heading_path=[],
        reading_order=0,
    )
    sections: list[CanonicalSection] = [root_section]
    section_by_id: dict[str, CanonicalSection] = {root_section_id: root_section}
    # Stack of (level, section_id, title)
    heading_stack: list[tuple[int, str, str]] = [(0, root_section_id, root_section.title)]

    canonical_blocks: list[CanonicalBlock] = []
    source_spans: list[CanonicalSourceSpan] = []
    issues: list[ExtractionIssue] = []

    reading_order = 0
    global_char_cursor = 0
    section_counter = 0
    issue_counter = 0
    full_text_chunks: list[str] = []

    for unit in parsed.units:
        unit_page = _effective_page_number(doc_type, unit.page_number)
        if not unit.content_blocks:
            issue_counter += 1
            issues.append(
                ExtractionIssue(
                    issue_id=f"{document_version_id}:issue:{issue_counter}",
                    document_version_id=document_version_id,
                    block_id=None,
                    page_number=unit_page,
                    severity="ERROR",
                    code="EMPTY_DOCUMENT_UNIT",
                    message=(
                        f"Unit {unit.unit_number} produced no readable content blocks; "
                        "flagged for lecturer review instead of silently discarding."
                    ),
                    blocks_evidence_use=True,
                )
            )
            continue

        for raw_block in unit.content_blocks:
            content = unicodedata.normalize("NFC", raw_block.content or "")
            block_page = _effective_page_number(doc_type, raw_block.provenance.page_number or unit_page)
            confidence = float(raw_block.provenance.confidence)
            extraction_method = raw_block.provenance.extraction_method or raw_block.provenance.extractor or "unknown"

            # Determine extraction_status and review_status strictly without silently dropping.
            extraction_status: ExtractionStatus = "EXTRACTED"
            review_status: ReviewStatus = "UNREVIEWED"
            evidence_eligible = True

            if raw_block.validation_status == "failed" or not content.strip():
                extraction_status = "UNREADABLE"
                review_status = "NEEDS_REVIEW"
                evidence_eligible = False
                issue_counter += 1
                issues.append(
                    ExtractionIssue(
                        issue_id=f"{document_version_id}:issue:{issue_counter}",
                        document_version_id=document_version_id,
                        block_id=raw_block.block_id,
                        page_number=block_page,
                        severity="ERROR",
                        code="UNREADABLE_CONTENT_BLOCK",
                        message=(
                            f"Block {raw_block.block_id} failed extraction or is empty; "
                            "blocked from evidence grounding until verified."
                        ),
                        extraction_method=extraction_method,
                        blocks_evidence_use=True,
                    )
                )
            elif raw_block.validation_status == "needs_review" or confidence < low_confidence_threshold:
                extraction_status = "LOW_CONFIDENCE"
                review_status = "NEEDS_REVIEW"
                # Low-confidence blocks below threshold are flagged and excluded from evidence until verified.
                evidence_eligible = confidence >= low_confidence_threshold and raw_block.validation_status != "failed"
                issue_counter += 1
                issues.append(
                    ExtractionIssue(
                        issue_id=f"{document_version_id}:issue:{issue_counter}",
                        document_version_id=document_version_id,
                        block_id=raw_block.block_id,
                        page_number=block_page,
                        severity="WARNING",
                        code="LOW_CONFIDENCE_EXTRACTION",
                        message=(
                            f"Block {raw_block.block_id} extracted with confidence={confidence:.2f} "
                            f"(validation={raw_block.validation_status}); lecturer verification recommended."
                        ),
                        extraction_method=extraction_method,
                        blocks_evidence_use=not evidence_eligible,
                    )
                )

            heading_level: int | None = None
            if raw_block.block_type == "heading" and content.strip():
                heading_level = _infer_heading_level(raw_block)
                title = _clean_heading_title(content)
                while len(heading_stack) > 1 and heading_stack[-1][0] >= heading_level:
                    heading_stack.pop()
                parent_sec_id = heading_stack[-1][1]
                section_counter += 1
                sec_id = f"{document_version_id}:sec:{section_counter}"
                new_path = [entry[2] for entry in heading_stack[1:]] + [title]
                new_section = CanonicalSection(
                    section_id=sec_id,
                    document_version_id=document_version_id,
                    parent_section_id=parent_sec_id,
                    title=title,
                    level=heading_level,
                    heading_path=new_path,
                    reading_order=reading_order,
                )
                sections.append(new_section)
                section_by_id[sec_id] = new_section
                section_by_id[parent_sec_id].child_section_ids.append(sec_id)
                heading_stack.append((heading_level, sec_id, title))

            current_section_id = heading_stack[-1][1]
            current_heading_path = section_by_id[current_section_id].heading_path
            char_start = global_char_cursor
            char_end = char_start + len(content)
            global_char_cursor = char_end + 2  # account for block delimiter spacing
            content_hash = _sha256_text(content)
            span_id = f"{document_version_id}:span:{reading_order}:{raw_block.block_id[:12]}"

            merged_offsets = dict(raw_block.provenance.source_location or {})
            merged_offsets.setdefault("unit_number", unit.unit_number)
            merged_offsets["canonical_char_start"] = char_start
            merged_offsets["canonical_char_end"] = char_end

            cblock = CanonicalBlock(
                block_id=raw_block.block_id,
                document_version_id=document_version_id,
                parent_id=current_section_id,
                block_type=raw_block.block_type,
                heading_path=list(current_heading_path),
                heading_level=heading_level,
                reading_order=reading_order,
                content=content,
                structured_content=raw_block.structured_content,
                page_number=block_page,
                bounding_box=raw_block.provenance.bbox,
                source_offsets=merged_offsets,
                content_hash=content_hash,
                extraction_method=extraction_method,
                extraction_status=extraction_status,
                review_status=review_status,
                extraction_version=extraction_version,
                confidence=confidence,
                asset_ids=list(raw_block.asset_ids),
                span_id=span_id,
                evidence_eligible=evidence_eligible,
            )
            canonical_blocks.append(cblock)
            section_by_id[current_section_id].block_ids.append(cblock.block_id)

            source_spans.append(
                CanonicalSourceSpan(
                    span_id=span_id,
                    document_version_id=document_version_id,
                    block_id=cblock.block_id,
                    section_id=current_section_id,
                    heading_path=list(current_heading_path),
                    page_number=block_page,
                    bounding_box=cblock.bounding_box,
                    char_start=char_start,
                    char_end=char_end,
                    source_offsets=merged_offsets,
                    exact_text=content,
                    content_hash=content_hash,
                    evidence_eligible=evidence_eligible,
                )
            )
            full_text_chunks.append(content)
            reading_order += 1

    canonical_assets: list[CanonicalAsset] = []
    for asset in parsed.assets:
        canonical_assets.append(
            CanonicalAsset(
                asset_id=asset.asset_id,
                document_version_id=document_version_id,
                asset_type=asset.asset_type,
                status=asset.status,
                storage_uri=asset.storage_uri,
                source_caption=asset.source_caption,
                content_sha256=asset.content_sha256,
                page_number=_effective_page_number(doc_type, asset.provenance.page_number),
                reason=asset.reason,
            )
        )
        if asset.status in {"failed", "unsupported"}:
            issue_counter += 1
            issues.append(
                ExtractionIssue(
                    issue_id=f"{document_version_id}:issue:{issue_counter}",
                    document_version_id=document_version_id,
                    block_id=None,
                    page_number=_effective_page_number(doc_type, asset.provenance.page_number),
                    severity="WARNING",
                    code=f"ASSET_{asset.status.upper()}",
                    message=asset.reason or f"Asset {asset.asset_id} has status={asset.status}.",
                    blocks_evidence_use=False,
                )
            )

    if not canonical_blocks:
        issue_counter += 1
        issues.append(
            ExtractionIssue(
                issue_id=f"{document_version_id}:issue:{issue_counter}",
                document_version_id=document_version_id,
                block_id=None,
                page_number=None,
                severity="CRITICAL",
                code="DOCUMENT_NO_READABLE_CONTENT",
                message="Document yielded zero readable content blocks; cannot proceed to knowledge extraction.",
                blocks_evidence_use=True,
            )
        )

    return CanonicalDocument(
        document_id=parsed.document_id,
        document_version_id=document_version_id,
        document_type=doc_type,
        source_file_name=parsed.source_file_name,
        source_uri=parsed.source_uri,
        extraction_version=extraction_version,
        language_hint=_detect_language_hint("\n".join(full_text_chunks)),
        metadata={
            "stats": dict(parsed.stats or {}),
            "unit_count": len(parsed.units),
            "block_count": len(canonical_blocks),
            "section_count": len(sections),
            "eligible_block_count": sum(1 for b in canonical_blocks if b.evidence_eligible),
            "issue_count": len(issues),
        },
        sections=sections,
        blocks=canonical_blocks,
        source_spans=source_spans,
        assets=canonical_assets,
        extraction_issues=issues,
    )


def apply_lecturer_ocr_edit(
    doc: CanonicalDocument,
    *,
    block_id: str,
    new_content: str,
    new_document_version_id: str,
    editor_id: str,
    reason: str = "lecturer_ocr_correction",
) -> CanonicalDocument:
    """Create a new immutable CanonicalDocument version with a lecturer's OCR/text correction."""
    normalized = unicodedata.normalize("NFC", new_content or "")
    new_hash = _sha256_text(normalized)
    found = False

    new_blocks: list[CanonicalBlock] = []
    new_spans: list[CanonicalSourceSpan] = []
    span_by_block = {s.block_id: s for s in doc.source_spans}

    for block in doc.blocks:
        if block.block_id == block_id:
            found = True
            updated_span_id = f"{new_document_version_id}:span:{block.reading_order}:{block.block_id[:12]}"
            updated_block = block.model_copy(
                update={
                    "document_version_id": new_document_version_id,
                    "content": normalized,
                    "content_hash": new_hash,
                    "extraction_status": "EDITED_BY_LECTURER",
                    "review_status": "VERIFIED",
                    "confidence": 1.0,
                    "span_id": updated_span_id,
                    "evidence_eligible": bool(normalized.strip()),
                }
            )
            new_blocks.append(updated_block)
            old_span = span_by_block[block.block_id]
            new_spans.append(
                old_span.model_copy(
                    update={
                        "span_id": updated_span_id,
                        "document_version_id": new_document_version_id,
                        "exact_text": normalized,
                        "content_hash": new_hash,
                        "char_end": old_span.char_start + len(normalized),
                        "evidence_eligible": bool(normalized.strip()),
                    }
                )
            )
        else:
            updated_span_id = f"{new_document_version_id}:span:{block.reading_order}:{block.block_id[:12]}"
            new_blocks.append(
                block.model_copy(
                    update={"document_version_id": new_document_version_id, "span_id": updated_span_id}
                )
            )
            old_span = span_by_block[block.block_id]
            new_spans.append(
                old_span.model_copy(
                    update={"span_id": updated_span_id, "document_version_id": new_document_version_id}
                )
            )

    if not found:
        raise KeyError(f"Block {block_id} not found in document version {doc.document_version_id}")

    new_sections = [
        s.model_copy(update={"document_version_id": new_document_version_id}) for s in doc.sections
    ]
    new_assets = [
        a.model_copy(update={"document_version_id": new_document_version_id}) for a in doc.assets
    ]
    # Clear issues resolved by lecturer verification on the edited block
    remaining_issues = [
        issue.model_copy(update={"document_version_id": new_document_version_id})
        for issue in doc.extraction_issues
        if issue.block_id != block_id
    ]
    new_meta = dict(doc.metadata)
    new_meta["parent_version_id"] = doc.document_version_id
    new_meta["last_edit"] = {
        "block_id": block_id,
        "editor_id": editor_id,
        "reason": reason,
        "edited_at": datetime.now(timezone.utc).isoformat(),
    }
    new_meta["eligible_block_count"] = sum(1 for b in new_blocks if b.evidence_eligible)
    new_meta["issue_count"] = len(remaining_issues)

    return CanonicalDocument(
        document_id=doc.document_id,
        document_version_id=new_document_version_id,
        document_type=doc.document_type,
        source_file_name=doc.source_file_name,
        source_uri=doc.source_uri,
        extraction_version=doc.extraction_version,
        language_hint=doc.language_hint,
        metadata=new_meta,
        sections=new_sections,
        blocks=new_blocks,
        source_spans=new_spans,
        assets=new_assets,
        extraction_issues=remaining_issues,
    )
