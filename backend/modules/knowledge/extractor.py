"""Domain-agnostic Global Knowledge Map & Advisory CLO Alignment (Section 9).

Design invariants:
1. Traverses EVERY eligible section & block of a CanonicalDocument — never relies
   on Top-K whole-document retrieval (which caused the AS-IS Top-8 blind spot).
2. Zero domain hardcoding: works identically across IT, Economics, Law, Medicine,
   Agriculture, Engineering, Education, etc.
3. Every KnowledgeUnit MUST cite valid, evidence-eligible `source_span_ids` from the
   target `document_version_id`. Unverified LLM speculation is never stored as verified fact.
4. Strict CLO separation (Section 9.3): distinguishes Official CLO, AI-suggested
   Learning Objective (`is_official=False`), Requested CLO, Evaluated CLO, and Approved CLO.
   AI can only propose/evaluate CLO links with rationale and evidence — never mint official CLOs.
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from modules.documents.ingest.canonical import (
    CanonicalBlock,
    CanonicalDocument,
    CanonicalSourceSpan,
)

KnowledgeType = Literal[
    "DEFINITION",
    "CONCEPT",
    "PROPERTY",
    "PRINCIPLE",
    "RULE",
    "PROCESS",
    "CAUSE_EFFECT",
    "COMPARISON",
    "CLASSIFICATION",
    "FORMULA",
    "EXAMPLE",
    "APPLICATION",
    "RELATIONSHIP",
    "CONSTRAINT",
]

ALL_KNOWLEDGE_TYPES: tuple[KnowledgeType, ...] = (
    "DEFINITION",
    "CONCEPT",
    "PROPERTY",
    "PRINCIPLE",
    "RULE",
    "PROCESS",
    "CAUSE_EFFECT",
    "COMPARISON",
    "CLASSIFICATION",
    "FORMULA",
    "EXAMPLE",
    "APPLICATION",
    "RELATIONSHIP",
    "CONSTRAINT",
)

VerificationStatus = Literal["UNVERIFIED", "EVIDENCE_GROUNDED", "LECTURER_VERIFIED", "REJECTED"]
ExtractionStatus = Literal["EXTRACTED", "PARTIAL", "NEEDS_REVIEW"]
CLOAlignmentRole = Literal["REQUESTED_CLO", "PROPOSED_CLO", "EVALUATED_CLO", "APPROVED_CLO"]


class KnowledgeRelationship(BaseModel):
    source_concept: str
    relation_type: str  # e.g., IS_A, PART_OF, CAUSES, CONTRASTS_WITH, PREREQUISITE_OF, APPLIES_TO
    target_concept: str
    source_span_ids: list[str] = Field(min_length=1)


class AISuggestedLearningObjective(BaseModel):
    """Advisory learning objective inferred from source text; NEVER an official institutional CLO."""

    objective_id: str
    description: str
    suggested_bloom_level: int = Field(ge=1, le=6)
    is_official: Literal[False] = False
    source_span_ids: list[str] = Field(min_length=1)


class OfficialCLO(BaseModel):
    """Authoritative Course Learning Outcome defined by CTU / faculty / subject syllabus."""

    clo_id: str
    clo_code: str
    description: str
    bloom_target_min: int = Field(default=1, ge=1, le=6)
    bloom_target_max: int = Field(default=6, ge=1, le=6)
    keywords: list[str] = Field(default_factory=list)
    is_official: Literal[True] = True


class CLOAlignmentProposal(BaseModel):
    """Advisory or reviewed link between a KnowledgeUnit/Question and an OfficialCLO."""

    official_clo_id: str
    official_clo_code: str
    role: CLOAlignmentRole = "PROPOSED_CLO"
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str
    evidence_span_ids: list[str] = Field(min_length=1)
    approved_by_lecturer: bool = False


class KnowledgeUnit(BaseModel):
    knowledge_unit_id: str
    document_version_id: str
    section_id: str
    heading_path: list[str] = Field(default_factory=list)
    knowledge_type: KnowledgeType
    concept: str
    definition: str = ""
    atomic_facts: list[str] = Field(default_factory=list)
    relationships: list[KnowledgeRelationship] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    formulas: list[str] = Field(default_factory=list)
    learning_objectives: list[AISuggestedLearningObjective] = Field(default_factory=list)
    source_span_ids: list[str] = Field(min_length=1)
    extraction_status: ExtractionStatus = "EXTRACTED"
    importance: float = Field(default=0.5, ge=0.0, le=1.0)
    estimated_question_capacity: int = Field(default=1, ge=1, le=20)
    associated_clos: list[CLOAlignmentProposal] = Field(default_factory=list)
    verification_status: VerificationStatus = "EVIDENCE_GROUNDED"

    @field_validator("source_span_ids")
    @classmethod
    def _require_non_empty_spans(cls, value: list[str]) -> list[str]:
        cleaned = [s.strip() for s in value if s and s.strip()]
        if not cleaned:
            raise ValueError("KnowledgeUnit must cite at least one valid source_span_id")
        return cleaned


class GlobalKnowledgeMap(BaseModel):
    document_id: str
    document_version_id: str
    total_sections_scanned: int
    eligible_blocks_scanned: int
    skipped_unreadable_blocks: int
    knowledge_units: list[KnowledgeUnit] = Field(default_factory=list)
    section_coverage_ratio: float = Field(ge=0.0, le=1.0)
    type_distribution: dict[str, int] = Field(default_factory=dict)

    def units_by_section(self, section_id: str) -> list[KnowledgeUnit]:
        return [u for u in self.knowledge_units if u.section_id == section_id]

    def total_question_capacity(self) -> int:
        return sum(u.estimated_question_capacity for u in self.knowledge_units)


# --- Domain-agnostic linguistic cues (Vietnamese + English) ---
_DEF_RE = re.compile(
    r"\b(?:là\s+một|được\s+định\s+nghĩa|định\s+nghĩa|khái\s+niệm|gọi\s+là|is\s+defined\s+as|refers\s+to|means\s+that|is\s+a\s+(?:method|process|technique|structure|algorithm|concept|model|measure|property))\b",
    re.IGNORECASE,
)
_PRINCIPLE_RE = re.compile(r"\b(?:nguyên\s+lý|nguyên\s+tắc|định\s+lý|định\s+luật|principle|theorem|law\s+of)\b", re.IGNORECASE)
_RULE_RE = re.compile(r"\b(?:quy\s+tắc|quy\s+định|điều\s+khoản|luật\s+định|rule|regulation|must\s+satisfy|if\s+and\s+only\s+if|guarantees)\b", re.IGNORECASE)
_STEP_HEAD_RE = re.compile(r"^\s*(?:[-•*+]\s*)?(?:\d+[.)]\s+|(?:bước|step|giai\s+đoạn|phase)\s+\d+\s*[:.)-])", re.IGNORECASE)
_PROCESS_RE = re.compile(r"(?:^\s*\d+[.)]\s+|\b(?:quy\s+trình|các\s+bước|bước\s+\d+|trình\s+tự|giai\s+đoạn|process|step\s+\d+|workflow|procedure)\b)", re.IGNORECASE)
_CAUSE_EFFECT_RE = re.compile(r"\b(?:nguyên\s+nhân|dẫn\s+đến|gây\s+ra|hệ\s+quả|kết\s+quả\s+là|causes|leads\s+to|results\s+in|therefore)\b", re.IGNORECASE)
_COMPARISON_RE = re.compile(r"\b(?:so\s+sánh|khác\s+nhau|tương\s+tự|ưu\s+điểm|nhược\s+điểm|compared\s+to|whereas|in\s+contrast|versus|vs\.)\b", re.IGNORECASE)
_CLASSIFICATION_RE = re.compile(r"\b(?:phân\s+loại|chia\s+thành|gồm\s+có|gồm\s+hai|các\s+loại|classified\s+into|types\s+of|categories)\b", re.IGNORECASE)
_EXAMPLE_RE = re.compile(r"\b(?:ví\s+dụ|thí\s+dụ|chẳng\s+hạn|minh\s+họa|for\s+example|e\.g\.|such\s+as|for\s+instance)\b", re.IGNORECASE)
_APPLICATION_RE = re.compile(r"\b(?:ứng\s+dụng|áp\s+dụng|thực\s+tiễn|triển\s+khai|application|applied\s+to|used\s+in\s+practice)\b", re.IGNORECASE)
_CONSTRAINT_RE = re.compile(r"\b(?:điều\s+kiện|ràng\s+buộc|giới\s+hạn|hạn\s+chế|ngoại\s+lệ|không\s+được(?!\s+định\s+nghĩa)|constraint|limitation|condition|exception|provided\s+that|subject\s+to|unless|does\s+not\s+imply|fails\s+when|only\s+when)\b", re.IGNORECASE)
_PROPERTY_RE = re.compile(r"\b(?:tính\s+chất|đặc\s+điểm|thuộc\s+tính|đặc\s+trưng|phản\s+ánh|property|characteristic|attribute)\b", re.IGNORECASE)
_RELATIONSHIP_RE = re.compile(r"\b(?:mối\s+quan\s+hệ|liên\s+hệ|tham\s+chiếu|tương\s+tác|phụ\s+thuộc|relationship|depends\s+on|correlated\s+with)\b", re.IGNORECASE)
_FORMULA_INLINE_RE = re.compile(r"(?:\$\$[\s\S]+?\$\$|[A-Za-z_][A-Za-z0-9_()\s]{0,12}=\s*[^,.;\n]{2,80})")
_PREREQ_RE = re.compile(r"\b(?:trước\s+hết|dựa\s+trên|yêu\s+cầu\s+kiến\s+thức|requires|prerequisite|builds\s+on)\b", re.IGNORECASE)
_LIST_ITEM_PREFIX_RE = re.compile(r"^\s*(?:[-•*+]|\d+[.)])\s+")


def _normalize_fold(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text or "").lower()
    nfc = nfc.replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", nfc)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _tokenize_set(text: str) -> set[str]:
    folded = _normalize_fold(text)
    return {tok for tok in re.findall(r"[a-z0-9_]{2,}", folded) if len(tok) >= 2}


def _classify_text_facet(text: str, block_type: str = "prose") -> KnowledgeType:
    if block_type == "formula":
        return "FORMULA"
    if block_type == "table":
        return "COMPARISON"
    if block_type == "code":
        return "APPLICATION"
    if _STEP_HEAD_RE.match(text):
        return "PROCESS"
    if _EXAMPLE_RE.search(text):
        return "EXAMPLE"
    if _PROCESS_RE.search(text):
        return "PROCESS"
    if _CONSTRAINT_RE.search(text):
        return "CONSTRAINT"
    if _DEF_RE.search(text):
        return "DEFINITION"
    if _RULE_RE.search(text):
        return "RULE"
    if _FORMULA_INLINE_RE.search(text) and ("=" in text):
        return "FORMULA"
    if _COMPARISON_RE.search(text):
        return "COMPARISON"
    if _CLASSIFICATION_RE.search(text):
        return "CLASSIFICATION"
    if _CAUSE_EFFECT_RE.search(text):
        return "CAUSE_EFFECT"
    if _PRINCIPLE_RE.search(text):
        return "PRINCIPLE"
    if _RELATIONSHIP_RE.search(text):
        return "RELATIONSHIP"
    if _APPLICATION_RE.search(text):
        return "APPLICATION"
    if _PROPERTY_RE.search(text):
        return "PROPERTY"
    return "CONCEPT"


def _classify_knowledge_type(block: CanonicalBlock) -> KnowledgeType:
    return _classify_text_facet(block.content, block.block_type)


def _decompose_block_into_atomic_segments(block: CanonicalBlock) -> list[tuple[str, KnowledgeType]]:
    """Decompose multi-facet blocks (multi-sentence prose, multi-item lists, structured tables)
    into grounded atomic knowledge segments while keeping single-sentence blocks as 1 KU.
    """
    # 1. Structured table: emit 1 atomic COMPARISON unit per data row (with header labels when available)
    if block.block_type == "table" and isinstance(block.structured_content, dict):
        rows = block.structured_content.get("rows")
        if isinstance(rows, list) and len(rows) >= 2 and all(isinstance(r, list) for r in rows):
            headers = [str(c).strip() for c in rows[0]]
            data_rows = rows[1:]
            if len(data_rows) >= 2:
                segments: list[tuple[str, KnowledgeType]] = []
                for row in data_rows:
                    cells = [str(c).strip() for c in row]
                    if not any(cells):
                        continue
                    if len(headers) == len(cells):
                        rendered = "; ".join(f"{h}: {v}" for h, v in zip(headers, cells) if v)
                    else:
                        rendered = " | ".join(c for c in cells if c)
                    segments.append((rendered, "COMPARISON"))
                if segments:
                    return segments

    # 2. Formula or code block: single atomic unit
    if block.block_type in {"formula", "code"}:
        return [(block.content.strip(), _classify_text_facet(block.content, block.block_type))]

    # 3. Multi-item list block (or prose block containing both prose paragraphs and numbered/bulleted lines):
    # Decompose prose paragraphs via sentence-level facet splitting AND emit each list item as an atomic unit.
    raw_lines = [ln.strip() for ln in block.content.splitlines() if ln.strip()]
    list_lines = [ln for ln in raw_lines if _LIST_ITEM_PREFIX_RE.match(ln)]
    if block.block_type == "list" and len(raw_lines) >= 2:
        return [(ln, _classify_text_facet(ln, "prose")) for ln in raw_lines if len(ln) >= 6]
    if len(list_lines) >= 2:
        segments: list[tuple[str, KnowledgeType]] = []
        prose_buf: list[str] = []

        def _flush_prose_buf() -> None:
            if not prose_buf:
                return
            para_text = " ".join(prose_buf).strip()
            prose_buf.clear()
            if len(para_text) < 12:
                return
            for s in _split_sentences(para_text):
                if len(s) < 12 or s.endswith(":"):
                    continue
                st = _classify_text_facet(s, "prose")
                if st == "CONSTRAINT" and _FORMULA_INLINE_RE.search(s) and ("=" in s):
                    segments.append((s, "FORMULA"))
                    segments.append((s, "CONSTRAINT"))
                else:
                    segments.append((s, st))

        for raw_ln in block.content.splitlines():
            stripped = raw_ln.strip()
            if not stripped:
                _flush_prose_buf()
                continue
            if _LIST_ITEM_PREFIX_RE.match(stripped):
                _flush_prose_buf()
                cleaned = _LIST_ITEM_PREFIX_RE.sub("", stripped).strip()
                ktype = "PROCESS" if re.match(r"^\s*(?:\d+[.)]|[-•*+]?\s*(?:bước|step)\s+\d+)", stripped, re.IGNORECASE) else _classify_text_facet(cleaned, "prose")
                segments.append((stripped, ktype))
            else:
                prose_buf.append(stripped)
        _flush_prose_buf()
        if segments:
            return segments

    # 4. Multi-sentence prose block: split when sentences express distinct atomic knowledge facets
    sentences = _split_sentences(block.content)
    if len(sentences) <= 1:
        text = " ".join(block.content.split()).strip()
        ktype = _classify_text_facet(text, block.block_type)
        if ktype == "CONSTRAINT" and _FORMULA_INLINE_RE.search(text) and ("=" in text):
            m = _FORMULA_INLINE_RE.search(text)
            expr = m.group(0).strip() if m else ""
            if expr and len(expr) >= 5:
                return [(text, "FORMULA"), (text, "CONSTRAINT")]
        return [(text, ktype)]

    typed_sents: list[tuple[str, KnowledgeType]] = []
    for s in sentences:
        st = _classify_text_facet(s, "prose")
        if st == "CONSTRAINT" and _FORMULA_INLINE_RE.search(s) and ("=" in s):
            typed_sents.append((s, "FORMULA"))
            typed_sents.append((s, "CONSTRAINT"))
        else:
            typed_sents.append((s, st))
    distinct_types = {t for _, t in typed_sents}
    if len(distinct_types) >= 2 or any(
        t in {"DEFINITION", "CONSTRAINT", "RULE", "FORMULA", "EXAMPLE", "COMPARISON", "PROCESS", "CAUSE_EFFECT", "RELATIONSHIP", "CLASSIFICATION"}
        for _, t in typed_sents
    ):
        return typed_sents
    return [(block.content.strip(), _classify_text_facet(block.content, block.block_type))]


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences while reflowing soft PDF/TXT line wraps inside paragraphs."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    paragraphs = re.split(r"\n{2,}", normalized)
    results: list[str] = []
    for para in paragraphs:
        # Join soft line wraps inside a paragraph, except before list/heading/table markers
        reflowed = re.sub(
            r"(?<![.!?:;\n])\n(?!\s*(?:[-•*+]|\d+[.)]|#|\|))",
            " ",
            para.strip(),
        )
        reflowed = re.sub(r"[ \t]{2,}", " ", reflowed)
        for part in re.split(r"(?<=[.!?])\s+|\n+", reflowed):
            cleaned = part.strip()
            if len(cleaned) >= 8:
                results.append(cleaned)
    return results


def _extract_concept_name(block: CanonicalBlock, section_title: str) -> str:
    content = block.content.strip()
    # Try "X là ..." or "X: ..." pattern
    colon_match = re.match(r"^([^:\n]{3,80}):\s+\S", content)
    if colon_match:
        return colon_match.group(1).strip(" -•*#")
    def_match = re.match(r"^([^,.!\n]{3,70}?)\s+(?:là\s+một|là|được\s+định\s+nghĩa|is\s+defined\s+as|refers\s+to)\b", content, re.IGNORECASE)
    if def_match:
        return def_match.group(1).strip(" -•*#")
    if block.heading_path:
        return block.heading_path[-1]
    return section_title or content[:60]


def _suggested_bloom_for_type(ktype: KnowledgeType) -> int:
    mapping: dict[KnowledgeType, int] = {
        "DEFINITION": 1,
        "CONCEPT": 2,
        "PROPERTY": 2,
        "CLASSIFICATION": 2,
        "EXAMPLE": 2,
        "RULE": 3,
        "FORMULA": 3,
        "PROCESS": 3,
        "APPLICATION": 3,
        "COMPARISON": 4,
        "CAUSE_EFFECT": 4,
        "RELATIONSHIP": 4,
        "PRINCIPLE": 4,
        "CONSTRAINT": 5,
    }
    return mapping.get(ktype, 2)


def _estimate_capacity(ktype: KnowledgeType, atomic_facts: list[str], formulas: list[str], examples: list[str]) -> int:
    base = 1
    if len(atomic_facts) >= 3:
        base += 1
    if len(atomic_facts) >= 6:
        base += 1
    if formulas:
        base += 1
    if examples:
        base += 1
    if ktype in {"COMPARISON", "PROCESS", "CLASSIFICATION", "CAUSE_EFFECT", "FORMULA"}:
        base += 1
    return max(1, min(8, base))


def _importance_score(block: CanonicalBlock, ktype: KnowledgeType, atomic_facts: list[str]) -> float:
    score = 0.45
    if ktype in {"DEFINITION", "PRINCIPLE", "FORMULA", "PROCESS", "RULE", "CAUSE_EFFECT", "COMPARISON"}:
        score += 0.20
    if block.block_type in {"formula", "table"}:
        score += 0.15
    score += min(0.20, 0.04 * len(atomic_facts))
    if block.heading_path:
        score += 0.05
    return round(min(1.0, score), 3)


def build_global_knowledge_map(
    doc: CanonicalDocument,
    *,
    official_clos: list[OfficialCLO] | None = None,
) -> GlobalKnowledgeMap:
    """Traverse ALL eligible sections and blocks of a CanonicalDocument to build a Global Knowledge Map.

    Eliminates the AS-IS Top-8 retrieval blind spot while maintaining strict evidence grounding.
    """
    section_map = doc.section_map()
    span_map: dict[str, CanonicalSourceSpan] = doc.span_map()
    knowledge_units: list[KnowledgeUnit] = []
    skipped_unreadable = 0
    eligible_scanned = 0
    covered_sections: set[str] = set()
    sections_with_content: set[str] = set()

    # Track prior concept per section for lightweight grounded relationship extraction
    section_prev_concept: dict[str, str] = {}

    for block in doc.blocks:
        if block.block_type == "heading":
            continue
        if not block.evidence_eligible or not block.content.strip():
            skipped_unreadable += 1
            continue

        span = span_map.get(block.span_id)
        if span is None or not span.evidence_eligible:
            skipped_unreadable += 1
            continue

        eligible_scanned += 1
        sections_with_content.add(block.parent_id)
        section = section_map.get(block.parent_id)
        section_title = section.title if section else doc.source_file_name

        atomic_segments = _decompose_block_into_atomic_segments(block)
        for seg_idx, (seg_text, ktype) in enumerate(atomic_segments):
            seg_block = block.model_copy(update={"content": seg_text}) if len(atomic_segments) > 1 else block
            concept = _extract_concept_name(seg_block, section_title)
            sentences = _split_sentences(seg_text)
            atomic_facts = sentences if sentences else [seg_text.strip()]

            definition = sentences[0] if (ktype == "DEFINITION" and sentences) else (
                atomic_facts[0] if ktype in {"CONCEPT", "PRINCIPLE", "RULE", "CONSTRAINT"} else ""
            )
            formulas: list[str] = []
            if block.block_type == "formula" or ktype == "FORMULA":
                if block.block_type == "formula":
                    formulas.append(seg_text.strip())
                else:
                    for m in _FORMULA_INLINE_RE.finditer(seg_text):
                        expr = m.group(0).strip()
                        if expr not in formulas:
                            formulas.append(expr)
                    if not formulas:
                        formulas.append(seg_text.strip())
            else:
                for m in _FORMULA_INLINE_RE.finditer(seg_text):
                    expr = m.group(0).strip()
                    if expr not in formulas:
                        formulas.append(expr)

            examples = [s for s in sentences if _EXAMPLE_RE.search(s)]
            prerequisites = [s for s in sentences if _PREREQ_RE.search(s)]

            relationships: list[KnowledgeRelationship] = []
            prev_concept = section_prev_concept.get(block.parent_id)
            if prev_concept and prev_concept != concept:
                rel_type = (
                    "CONTRASTS_WITH"
                    if ktype == "COMPARISON"
                    else "CAUSES"
                    if ktype == "CAUSE_EFFECT"
                    else "ILLUSTRATES"
                    if ktype == "EXAMPLE"
                    else "RELATED_TO"
                )
                relationships.append(
                    KnowledgeRelationship(
                        source_concept=prev_concept,
                        relation_type=rel_type,
                        target_concept=concept,
                        source_span_ids=[block.span_id],
                    )
                )
            section_prev_concept[block.parent_id] = concept

            ku_seed = (
                f"{doc.document_version_id}:{block.block_id}:{concept}"
                if len(atomic_segments) == 1
                else f"{doc.document_version_id}:{block.block_id}:{seg_idx}:{ktype}:{concept}"
            )
            ku_digest = hashlib.sha256(ku_seed.encode()).hexdigest()[:16]
            ku_id = f"ku_{ku_digest}"

            bloom_hint = _suggested_bloom_for_type(ktype)
            lo_verb = {
                1: "Trình bày/nhận diện được",
                2: "Giải thích/phân biệt được",
                3: "Vận dụng được",
                4: "Phân tích/so sánh được",
                5: "Đánh giá được",
                6: "Thiết kế/đề xuất được",
            }[bloom_hint]
            advisory_lo = AISuggestedLearningObjective(
                objective_id=f"lo_ai_{ku_digest}",
                description=f"{lo_verb} {concept} dựa trên tài liệu nguồn.",
                suggested_bloom_level=bloom_hint,
                is_official=False,
                source_span_ids=[block.span_id],
            )

            ku = KnowledgeUnit(
                knowledge_unit_id=ku_id,
                document_version_id=doc.document_version_id,
                section_id=block.parent_id,
                heading_path=list(block.heading_path),
                knowledge_type=ktype,
                concept=concept,
                definition=definition,
                atomic_facts=atomic_facts,
                relationships=relationships,
                prerequisites=prerequisites,
                examples=examples,
                formulas=formulas,
                learning_objectives=[advisory_lo],
                source_span_ids=[block.span_id],
                extraction_status="EXTRACTED" if block.extraction_status != "LOW_CONFIDENCE" else "NEEDS_REVIEW",
                importance=_importance_score(seg_block, ktype, atomic_facts),
                estimated_question_capacity=_estimate_capacity(ktype, atomic_facts, formulas, examples),
                associated_clos=[],
                verification_status="EVIDENCE_GROUNDED" if block.review_status != "VERIFIED" else "LECTURER_VERIFIED",
            )
            knowledge_units.append(ku)
        covered_sections.add(block.parent_id)

    if official_clos:
        knowledge_units = align_knowledge_units_to_clos(knowledge_units, official_clos)

    type_dist: dict[str, int] = {}
    for ku in knowledge_units:
        type_dist[ku.knowledge_type] = type_dist.get(ku.knowledge_type, 0) + 1

    coverage_ratio = (
        round(len(covered_sections) / len(sections_with_content), 4)
        if sections_with_content
        else 0.0
    )

    return GlobalKnowledgeMap(
        document_id=doc.document_id,
        document_version_id=doc.document_version_id,
        total_sections_scanned=len(doc.sections),
        eligible_blocks_scanned=eligible_scanned,
        skipped_unreadable_blocks=skipped_unreadable,
        knowledge_units=knowledge_units,
        section_coverage_ratio=coverage_ratio,
        type_distribution=type_dist,
    )


def align_knowledge_units_to_clos(
    knowledge_units: list[KnowledgeUnit],
    official_clos: list[OfficialCLO],
    *,
    min_score: float = 0.08,
    max_proposals_per_ku: int = 2,
) -> list[KnowledgeUnit]:
    """Propose advisory CLO alignments against authoritative OfficialCLOs (Section 9.3).

    Never creates or modifies OfficialCLOs; every proposal includes rationale and source_span_ids.
    """
    if not official_clos:
        return knowledge_units

    clo_tokens: list[tuple[OfficialCLO, set[str]]] = []
    for clo in official_clos:
        bag = _tokenize_set(clo.description + " " + " ".join(clo.keywords) + " " + clo.clo_code)
        clo_tokens.append((clo, bag))

    aligned: list[KnowledgeUnit] = []
    for ku in knowledge_units:
        ku_text = " ".join(
            [ku.concept, ku.definition, " ".join(ku.heading_path), " ".join(ku.atomic_facts[:4])]
        )
        ku_bag = _tokenize_set(ku_text)
        proposals: list[CLOAlignmentProposal] = []
        if ku_bag:
            scored: list[tuple[float, OfficialCLO, list[str]]] = []
            for clo, cbag in clo_tokens:
                if not cbag:
                    continue
                overlap = sorted(ku_bag.intersection(cbag))
                if not overlap:
                    continue
                # Cosine-like overlap normalized by sqrt(|ku| * |clo|)
                score = len(overlap) / math.sqrt(len(ku_bag) * len(cbag))
                if score >= min_score:
                    scored.append((min(0.99, round(score, 3)), clo, overlap[:6]))
            scored.sort(key=lambda item: item[0], reverse=True)
            for score, clo, matched_terms in scored[:max_proposals_per_ku]:
                proposals.append(
                    CLOAlignmentProposal(
                        official_clo_id=clo.clo_id,
                        official_clo_code=clo.clo_code,
                        role="PROPOSED_CLO",
                        confidence=score,
                        rationale=(
                            f"Advisory alignment to official {clo.clo_code} based on overlapping "
                            f"grounded terms: {', '.join(matched_terms)}."
                        ),
                        evidence_span_ids=list(ku.source_span_ids),
                        approved_by_lecturer=False,
                    )
                )
        aligned.append(ku.model_copy(update={"associated_clos": proposals}))
    return aligned
