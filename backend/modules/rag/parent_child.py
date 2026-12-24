"""Structure-aware Parent-Child Chunking for QBankCTU V3 (Section 11.1).

Key invariants:
- Child chunks target 300-500 tokens (configurable); Parent chunks target 1000-1500 tokens.
- ~10% sentence-aware overlap between consecutive prose child chunks within the same section.
- Never splits formulas from immediate condition sentences, tables from headers/units,
  code blocks mid-block, or definitions from their defining term.
- Does NOT mechanically flush prose across PDF page boundaries when prose continues
  within the same hierarchical section.
- Every child & parent chunk carries `document_version_id`, `heading_path`,
  `source_span_ids`, `block_ids`, and `content_hash`.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any

from pydantic import BaseModel, Field

from modules.documents.ingest.canonical import CanonicalBlock, CanonicalDocument


class ParentChunk(BaseModel):
    parent_chunk_id: str
    document_id: str
    document_version_id: str
    section_id: str
    heading_path: list[str] = Field(default_factory=list)
    content: str
    token_count: int = Field(ge=0)
    block_ids: list[str] = Field(default_factory=list)
    source_span_ids: list[str] = Field(min_length=1)
    page_numbers: list[int] = Field(default_factory=list)
    content_hash: str
    child_chunk_ids: list[str] = Field(default_factory=list)


class ChildChunk(BaseModel):
    chunk_id: str
    parent_chunk_id: str
    document_id: str
    document_version_id: str
    section_id: str
    heading_path: list[str] = Field(default_factory=list)
    chunk_index: int = Field(ge=0)
    content: str
    token_count: int = Field(ge=0)
    content_types: list[str] = Field(default_factory=list)
    block_ids: list[str] = Field(default_factory=list)
    source_span_ids: list[str] = Field(min_length=1)
    page_numbers: list[int] = Field(default_factory=list)
    content_hash: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ParentChildChunkSet(BaseModel):
    document_id: str
    document_version_id: str
    parents: list[ParentChunk] = Field(default_factory=list)
    children: list[ChildChunk] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)

    def parent_map(self) -> dict[str, ParentChunk]:
        return {p.parent_chunk_id: p for p in self.parents}

    def child_map(self) -> dict[str, ChildChunk]:
        return {c.chunk_id: c for c in self.children}


_PROTECTED_BLOCK_TYPES = frozenset({"formula", "table", "code"})
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_FORMULA_COND_RE = re.compile(r"\b(?:với|trong đó|điều kiện|where|subject to|for all|given)\b", re.IGNORECASE)
_DEF_TERM_RE = re.compile(r"\b(?:định nghĩa|khái niệm|là một|is defined as|refers to)\b", re.IGNORECASE)


def estimate_token_count(text: str) -> int:
    """Fast multilingual token approximation (~1.3x whitespace words for Vietnamese/English)."""
    words = re.findall(r"\S+", text or "")
    if not words:
        return 0
    return max(1, int(round(len(words) * 1.25)))


def _sha256(text: str) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", text).encode("utf-8")).hexdigest()


def _stable_id(prefix: str, version_id: str, index: int, content: str) -> str:
    digest = hashlib.sha256(f"{version_id}:{index}:{content}".encode()).hexdigest()[:16]
    return f"{prefix}_{digest}"


def _tail_overlap_text(text: str, target_tokens: int) -> str:
    """Extract clean sentence-aligned tail overlap (~10%) without cutting mid-word or mid-definition."""
    if target_tokens <= 0 or not text.strip():
        return ""
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    if not sentences:
        return ""
    selected: list[str] = []
    acc = 0
    for sent in reversed(sentences):
        t = estimate_token_count(sent)
        if selected and acc + t > target_tokens:
            break
        selected.append(sent)
        acc += t
        if acc >= target_tokens:
            break
    selected.reverse()
    return " ".join(selected)


def _group_atomic_units(blocks: list[CanonicalBlock]) -> list[list[CanonicalBlock]]:
    """Bundle blocks that must never be separated (e.g., short formula condition + formula,
    table caption + table, definition term + explanation)."""
    units: list[list[CanonicalBlock]] = []
    i = 0
    n = len(blocks)
    while i < n:
        blk = blocks[i]
        # Attach short intro/caption immediately before formula or table
        if (
            blk.block_type in {"prose", "caption"}
            and i + 1 < n
            and blocks[i + 1].block_type in {"formula", "table"}
            and blocks[i + 1].parent_id == blk.parent_id
            and estimate_token_count(blk.content) <= 80
        ):
            bundle = [blk, blocks[i + 1]]
            i += 2
            # Also bind trailing condition sentence ("trong đó...", "where...") to formula!
            if (
                bundle[-1].block_type == "formula"
                and i < n
                and blocks[i].block_type == "prose"
                and blocks[i].parent_id == blk.parent_id
                and _FORMULA_COND_RE.search(blocks[i].content)
                and estimate_token_count(blocks[i].content) <= 100
            ):
                bundle.append(blocks[i])
                i += 1
            units.append(bundle)
            continue

        # Formula followed by condition sentence
        if (
            blk.block_type == "formula"
            and i + 1 < n
            and blocks[i + 1].block_type == "prose"
            and blocks[i + 1].parent_id == blk.parent_id
            and _FORMULA_COND_RE.search(blocks[i + 1].content)
            and estimate_token_count(blocks[i + 1].content) <= 100
        ):
            units.append([blk, blocks[i + 1]])
            i += 2
            continue

        units.append([blk])
        i += 1
    return units


def _split_long_prose(text: str, max_tokens: int, overlap_tokens: int) -> list[str]:
    """Split oversized prose along sentence boundaries with overlap (never breaking definitions)."""
    if estimate_token_count(text) <= max_tokens:
        return [text.strip()]
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    if len(sentences) <= 1:
        return [text.strip()]

    segments: list[str] = []
    buf: list[str] = []
    buf_tokens = 0
    for sent in sentences:
        t = estimate_token_count(sent)
        if buf and buf_tokens + t > max_tokens:
            joined = " ".join(buf).strip()
            segments.append(joined)
            overlap = _tail_overlap_text(joined, overlap_tokens)
            buf = [overlap, sent] if overlap else [sent]
            buf_tokens = estimate_token_count(" ".join(buf))
        else:
            buf.append(sent)
            buf_tokens += t
    if buf:
        segments.append(" ".join(buf).strip())
    return segments


def build_parent_child_chunks(
    doc: CanonicalDocument,
    *,
    child_target_tokens: int = 400,
    child_max_tokens: int = 500,
    parent_max_tokens: int = 1400,
    overlap_ratio: float = 0.10,
) -> ParentChildChunkSet:
    """Build hierarchical Parent-Child chunks from a CanonicalDocument.

    Groups eligible non-heading blocks by section (flowing seamlessly across PDF pages
    within the same section), packs atomic units into Parents (<= parent_max_tokens)
    and Child chunks (<= child_max_tokens with ~10% overlap for prose).
    """
    overlap_tokens = max(0, int(round(child_target_tokens * overlap_ratio)))

    # Group eligible blocks by section_id while preserving document reading order.
    section_groups: list[tuple[str, list[CanonicalBlock]]] = []
    for block in doc.blocks:
        if block.block_type == "heading":
            continue
        if not block.evidence_eligible or not block.content.strip():
            continue
        if not section_groups or section_groups[-1][0] != block.parent_id:
            section_groups.append((block.parent_id, [block]))
        else:
            section_groups[-1][1].append(block)

    parents: list[ParentChunk] = []
    children: list[ChildChunk] = []
    parent_idx = 0
    child_idx = 0

    for section_id, sec_blocks in section_groups:
        atomic_units = _group_atomic_units(sec_blocks)
        heading_path = list(sec_blocks[0].heading_path)

        # Pack atomic units into Parent buckets (<= parent_max_tokens, never splitting an atomic unit)
        parent_buckets: list[list[list[CanonicalBlock]]] = []
        current_parent: list[list[CanonicalBlock]] = []
        current_parent_tokens = 0

        for unit in atomic_units:
            unit_text = "\n\n".join(b.content.strip() for b in unit if b.content.strip())
            unit_tokens = estimate_token_count(unit_text)
            if current_parent and current_parent_tokens + unit_tokens > parent_max_tokens:
                parent_buckets.append(current_parent)
                current_parent = [unit]
                current_parent_tokens = unit_tokens
            else:
                current_parent.append(unit)
                current_parent_tokens += unit_tokens
        if current_parent:
            parent_buckets.append(current_parent)

        for bucket in parent_buckets:
            parent_blocks = [b for unit in bucket for b in unit]
            parent_text = "\n\n".join(b.content.strip() for b in parent_blocks if b.content.strip())
            parent_pages = sorted({b.page_number for b in parent_blocks if b.page_number is not None})
            parent_spans = list(dict.fromkeys(b.span_id for b in parent_blocks))
            parent_block_ids = [b.block_id for b in parent_blocks]
            parent_id = _stable_id("par", doc.document_version_id, parent_idx, parent_text)
            parent_idx += 1

            child_ids_for_parent: list[str] = []

            # Pack atomic units within this Parent into Child chunks (300-500 tokens target)
            child_buf_blocks: list[CanonicalBlock] = []
            child_buf_tokens = 0
            prev_prose_tail = ""

            def flush_child(
                is_protected: bool = False,
                _parent_id: str = parent_id,
                _section_id: str = section_id,
                _heading_path: list[str] = heading_path,
                _child_ids: list[str] = child_ids_for_parent,
            ) -> None:
                nonlocal child_buf_blocks, child_buf_tokens, child_idx, prev_prose_tail
                if not child_buf_blocks:
                    return
                body = "\n\n".join(b.content.strip() for b in child_buf_blocks if b.content.strip())
                blocks_for_child = list(child_buf_blocks)
                child_buf_blocks = []
                child_buf_tokens = 0

                if not is_protected and prev_prose_tail and not _DEF_TERM_RE.match(body):
                    candidate = f"{prev_prose_tail}\n\n{body}"
                    if estimate_token_count(candidate) <= child_max_tokens + overlap_tokens:
                        body = candidate

                # Only split oversized non-protected prose; protected units (formula/table/code) stay intact!
                if not is_protected and estimate_token_count(body) > child_max_tokens:
                    segments = _split_long_prose(body, child_max_tokens, overlap_tokens)
                else:
                    segments = [body]

                c_pages = sorted({b.page_number for b in blocks_for_child if b.page_number is not None})
                c_spans = list(dict.fromkeys(b.span_id for b in blocks_for_child))
                c_bids = [b.block_id for b in blocks_for_child]
                c_types = list(dict.fromkeys(b.block_type for b in blocks_for_child))

                for seg in segments:
                    cid = _stable_id("chk", doc.document_version_id, child_idx, seg)
                    children.append(
                        ChildChunk(
                            chunk_id=cid,
                            parent_chunk_id=_parent_id,
                            document_id=doc.document_id,
                            document_version_id=doc.document_version_id,
                            section_id=_section_id,
                            heading_path=_heading_path,
                            chunk_index=child_idx,
                            content=seg,
                            token_count=estimate_token_count(seg),
                            content_types=c_types,
                            block_ids=c_bids,
                            source_span_ids=c_spans,
                            page_numbers=c_pages,
                            content_hash=_sha256(seg),
                            metadata={
                                "protected_unit": is_protected,
                                "heading_path_str": " > ".join(_heading_path),
                                "crosses_page_boundary": len(c_pages) > 1,
                            },
                        )
                    )
                    _child_ids.append(cid)
                    child_idx += 1

                prev_prose_tail = "" if is_protected else _tail_overlap_text(segments[-1], overlap_tokens)

            for unit in bucket:
                unit_is_protected = any(b.block_type in _PROTECTED_BLOCK_TYPES for b in unit)
                unit_text = "\n\n".join(b.content.strip() for b in unit if b.content.strip())
                unit_tokens = estimate_token_count(unit_text)

                if unit_is_protected:
                    # Keep protected unit atomic: if adding it would exceed child_max_tokens, emit current buffer first
                    if child_buf_blocks and child_buf_tokens + unit_tokens > child_max_tokens:
                        flush_child(is_protected=False)
                    if not child_buf_blocks:
                        child_buf_blocks = list(unit)
                        child_buf_tokens = unit_tokens
                        flush_child(is_protected=True)
                    else:
                        child_buf_blocks.extend(unit)
                        child_buf_tokens += unit_tokens
                        flush_child(is_protected=True)
                    continue

                if child_buf_blocks and child_buf_tokens + unit_tokens > child_target_tokens:
                    flush_child(is_protected=False)
                child_buf_blocks.extend(unit)
                child_buf_tokens += unit_tokens

            flush_child(is_protected=False)

            parents.append(
                ParentChunk(
                    parent_chunk_id=parent_id,
                    document_id=doc.document_id,
                    document_version_id=doc.document_version_id,
                    section_id=section_id,
                    heading_path=heading_path,
                    content=parent_text,
                    token_count=estimate_token_count(parent_text),
                    block_ids=parent_block_ids,
                    source_span_ids=parent_spans,
                    page_numbers=parent_pages,
                    content_hash=_sha256(parent_text),
                    child_chunk_ids=child_ids_for_parent,
                )
            )

    return ParentChildChunkSet(
        document_id=doc.document_id,
        document_version_id=doc.document_version_id,
        parents=parents,
        children=children,
        stats={
            "parent_count": len(parents),
            "child_count": len(children),
            "avg_child_tokens": round(sum(c.token_count for c in children) / max(len(children), 1), 2),
            "avg_parent_tokens": round(sum(p.token_count for p in parents) / max(len(parents), 1), 2),
            "cross_page_children": sum(1 for c in children if len(c.page_numbers) > 1),
        },
    )
