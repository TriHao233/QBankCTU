"""QBankCTU V3 Exam Blueprint, Constraint-Based Assembly, Safe Shuffling & Export Matrix (Section 23).

Key invariants:
1. Official Bank Gate: Exam assembly ONLY selects active, non-suspended, authorized `COMPLETE`
   approved snapshots (`agg.is_official_bank_usable()`). NEVER selects DRAFT, AI_VERIFIED,
   SUSPENDED, REJECTED, ARCHIVED, or cross-subject unauthorized questions.
2. Snapshot Immutability: Each assembled exam stores frozen `ExamSnapshotItem` copies so
   subsequent question revisions or suspensions NEVER alter historical exam records.
3. Anti-Clueing & Deduplication: Rejects duplicate stems/KUs and avoids pairing items where
   one question's answer key is directly given away in another question's stem.
4. Safe Variant Shuffling:
   - Strictly honors `shuffle_locked=True` and positional reference guards (e.g., "phương án A").
   - Records exact `question_permutation`, per-item `option_permutation`, and remapped `answer_key`.
   - Explicitly separates Multi-Code Variants (same question set) from Parallel Blueprint Exams
     (disjoint sets sharing a blueprint, explicitly marking `empirical_equivalence_verified=False`).
5. Export Compatibility Matrix:
   - Supports `PDF`, `DOCX`, `ANSWER_KEY`, `MOODLE_XML` (XSS-sanitized), and `MOODLE_GIFT`.
   - Explicitly flags `INCOMPATIBLE` combinations instead of silently converting with lossy grading!
"""
from __future__ import annotations

import io
from pathlib import Path
import random
import re
from datetime import datetime, timezone
from typing import Any, Literal
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

from pydantic import BaseModel, Field

from core.security import sanitize_moodle_html
from modules.generation.question_types_v3 import (
    ChoiceOption,
    FillInTheBlankQuestion,
    MatchingQuestion,
    MultipleResponseQuestion,
    OrderingQuestion,
    PredictedDifficulty,
    QuestionTypeCode,
    QuestionV3,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)
from modules.questions.state_machine_v3 import QuestionBankAggregate

ExportFormat = Literal["PDF", "DOCX", "ANSWER_KEY", "MOODLE_XML", "MOODLE_GIFT"]
CompatibilityLevel = Literal["FULL", "PARTIAL_WITH_WARNING", "INCOMPATIBLE"]

# Section 23 Export Compatibility Matrix (QuestionTypeCode -> ExportFormat -> (level, note))
EXPORT_COMPATIBILITY_MATRIX: dict[QuestionTypeCode, dict[ExportFormat, tuple[CompatibilityLevel, str]]] = {
    "TYPE-01": {
        "PDF": ("FULL", "Full print layout with option labels."),
        "DOCX": ("FULL", "Full Word table/paragraph layout."),
        "ANSWER_KEY": ("FULL", "Exact single option letter key."),
        "MOODLE_XML": ("FULL", "Native Moodle <question type='multichoice'> (<single>true</single>)."),
        "MOODLE_GIFT": ("FULL", "Native GIFT {=correct ~distractor} syntax."),
    },
    "TYPE-02": {
        "PDF": ("FULL", "Full print layout with multi-select instruction."),
        "DOCX": ("FULL", "Full Word layout."),
        "ANSWER_KEY": ("FULL", "Sorted multi-letter key + scoring policy."),
        "MOODLE_XML": ("FULL", "Native Moodle multichoice (<single>false</single>) with fractional weights."),
        "MOODLE_GIFT": ("PARTIAL_WITH_WARNING", "GIFT supports %weight% syntax but partial-penalty policies must be verified on import."),
    },
    "TYPE-03": {
        "PDF": ("FULL", "Full print layout."),
        "DOCX": ("FULL", "Full Word layout."),
        "ANSWER_KEY": ("FULL", "Exact True/False key."),
        "MOODLE_XML": ("FULL", "Native Moodle <question type='truefalse'>."),
        "MOODLE_GIFT": ("FULL", "Native GIFT {T} / {F} syntax."),
    },
    "TYPE-04": {
        "PDF": ("FULL", "Full print layout with blank underline (and word bank if gap_match)."),
        "DOCX": ("FULL", "Full Word layout."),
        "ANSWER_KEY": ("FULL", "Lists all accepted_answers and normalization policy."),
        "MOODLE_XML": ("PARTIAL_WITH_WARNING", "Maps to shortanswer (constructed_response) or gapselect (gap_match); custom unit/tolerance rules require Moodle verification."),
        "MOODLE_GIFT": ("PARTIAL_WITH_WARNING", "Constructed-response maps to shortanswer; gap_match word_bank is NOT natively preserved in GIFT."),
    },
    "TYPE-05": {
        "PDF": ("FULL", "Two-column matching table."),
        "DOCX": ("FULL", "Two-column Word table."),
        "ANSWER_KEY": ("FULL", "Exact pair map (1-a, 2-b, ...)."),
        "MOODLE_XML": ("FULL", "Native Moodle <question type='matching'>."),
        "MOODLE_GIFT": ("PARTIAL_WITH_WARNING", "GIFT matching supports 1-to-1 pairs; extra unmatched distractors or allow_reuse policies may be constrained."),
    },
    "TYPE-06": {
        "PDF": ("FULL", "Numbered ordering sequence block."),
        "DOCX": ("FULL", "Numbered Word sequence block."),
        "ANSWER_KEY": ("FULL", "Primary order + accepted_permutations / precedence constraints."),
        "MOODLE_XML": ("INCOMPATIBLE", "Core Moodle XML has no built-in ordering question type without third-party qtype_ordering plugin; blocked from silent lossy conversion."),
        "MOODLE_GIFT": ("INCOMPATIBLE", "Moodle GIFT format does NOT support Ordering interactions; blocked from silent lossy conversion."),
    },
    "TYPE-07": {
        "PDF": ("FULL", "Stimulus box followed by question stem and choices."),
        "DOCX": ("FULL", "Stimulus block followed by stem and choices."),
        "ANSWER_KEY": ("FULL", "Exact single/multiple key."),
        "MOODLE_XML": ("FULL", "Embeds sanitized stimulus + stem in Moodle multichoice questiontext."),
        "MOODLE_GIFT": ("PARTIAL_WITH_WARNING", "Multi-paragraph stimulus requires escaping in GIFT; single-choice supported, complex tables not preserved."),
    },
}

_POSITIONAL_REF_RE = re.compile(
    r"\b(?:phương\s+án|đáp\s+án|câu|option|choice)\s+[A-F]\b",
    re.IGNORECASE,
)


class ExamBlueprintRequest(BaseModel):
    exam_id: str
    subject_id: str
    title: str
    total_questions: int = Field(ge=1, le=200)
    target_total_score: float = Field(default=10.0, gt=0.0)
    type_quotas: dict[QuestionTypeCode, int] = Field(default_factory=dict)
    bloom_quotas: dict[int, int] = Field(default_factory=dict)
    difficulty_quotas: dict[PredictedDifficulty, int] = Field(default_factory=dict)
    clo_quotas: dict[str, int] = Field(default_factory=dict)
    exclude_question_ids: set[str] = Field(default_factory=set)


class ExamSnapshotItem(BaseModel):
    position: int
    question_id: str
    approved_version_id: str
    approved_version_number: int
    score_weight: float
    question_snapshot: QuestionV3
    option_permutation: dict[str, str] = Field(default_factory=dict)  # new_label -> original_label
    remapped_answer_key: Any = None


class AssembledExam(BaseModel):
    exam_id: str
    variant_code: str = "BASE"
    variant_kind: Literal["BASE_EXAM", "MULTI_CODE_SAME_SET", "PARALLEL_BLUEPRINT_EXAM"] = "BASE_EXAM"
    subject_id: str
    title: str
    status: Literal["FEASIBLE", "INFEASIBLE"]
    items: list[ExamSnapshotItem] = Field(default_factory=list)
    total_score: float = 0.0
    question_permutation: list[str] = Field(default_factory=list)
    conflicting_constraints: list[str] = Field(default_factory=list)
    empirical_equivalence_verified: bool = False  # Section 23: False without learner calibration!
    assembled_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ExportArtifact(BaseModel):
    exam_id: str
    variant_code: str
    export_format: ExportFormat
    status: Literal["EXPORTED", "EXPORTED_WITH_WARNINGS", "BLOCKED_INCOMPATIBLE"]
    error_code: str | None = None
    filename: str = ""
    mime_type: str = "text/plain; charset=utf-8"
    byte_size: int = 0
    is_binary: bool = False
    render_version: str = "v3.1-binary"
    content: str = ""
    content_bytes: bytes | None = Field(default=None, exclude=True)
    warnings: list[str] = Field(default_factory=list)
    incompatible_items: list[dict[str, str]] = Field(default_factory=list)


def _extract_answer_text_for_clueing(q: QuestionV3) -> str:
    if isinstance(q, SingleBestAnswerQuestion):
        return next((o.text for o in q.options if o.option_id == q.correct_option_id), "")
    if isinstance(q, FillInTheBlankQuestion):
        return q.accepted_answers[0]
    return ""


def _items_clue_each_other(q1: QuestionV3, q2: QuestionV3) -> bool:
    """Detect obvious inter-item clueing where one item's substantive answer appears verbatim in another stem."""
    a1 = _extract_answer_text_for_clueing(q1).strip().lower()
    a2 = _extract_answer_text_for_clueing(q2).strip().lower()
    if len(a1) >= 12 and a1 in q2.stem.lower():
        return True
    return len(a2) >= 12 and a2 in q1.stem.lower()


def _canonical_answer_key(q: QuestionV3) -> Any:
    if isinstance(q, SingleBestAnswerQuestion):
        return q.correct_option_id
    if isinstance(q, MultipleResponseQuestion):
        return sorted(q.correct_option_ids)
    if isinstance(q, TrueFalseQuestion):
        return q.correct_boolean
    if isinstance(q, FillInTheBlankQuestion):
        return list(q.accepted_answers)
    if isinstance(q, MatchingQuestion):
        return dict(q.correct_pairs)
    if isinstance(q, OrderingQuestion):
        return list(q.correct_order)
    if isinstance(q, ScenarioBasedQuestion):
        return sorted(q.correct_option_ids)
    return None


def assemble_exam_from_bank(
    req: ExamBlueprintRequest,
    bank_aggregates: list[QuestionBankAggregate],
    *,
    authorized_subject_ids: set[str],
    variant_kind: Literal["BASE_EXAM", "PARALLEL_BLUEPRINT_EXAM"] = "BASE_EXAM",
) -> AssembledExam:
    """Select ONLY eligible, active, authorized COMPLETE snapshots satisfying exam blueprint constraints."""
    if req.subject_id not in authorized_subject_ids:
        return AssembledExam(
            exam_id=req.exam_id,
            variant_kind=variant_kind,
            subject_id=req.subject_id,
            title=req.title,
            status="INFEASIBLE",
            conflicting_constraints=[f"Actor is not authorized to assemble exams for subject {req.subject_id}."],
        )

    # Hard security & quality pool filter: ONLY active COMPLETE bank snapshots of target subject
    pool: list[QuestionBankAggregate] = [
        agg
        for agg in bank_aggregates
        if agg.subject_id == req.subject_id
        and agg.is_official_bank_usable()
        and agg.question_id not in req.exclude_question_ids
    ]

    if len(pool) < req.total_questions:
        return AssembledExam(
            exam_id=req.exam_id,
            variant_kind=variant_kind,
            subject_id=req.subject_id,
            title=req.title,
            status="INFEASIBLE",
            conflicting_constraints=[
                f"Only {len(pool)} active COMPLETE questions available for subject {req.subject_id}, "
                f"fewer than requested {req.total_questions}."
            ],
        )

    # Deterministic backtracking / greedy constraint-guided selection enforcing quotas, unique KUs, and anti-clueing
    rem_type = dict(req.type_quotas)
    rem_bloom = dict(req.bloom_quotas)
    rem_diff = dict(req.difficulty_quotas)
    rem_clo = dict(req.clo_quotas)

    selected: list[QuestionBankAggregate] = []
    used_stems: set[str] = set()

    def _matches_needed_quota(agg: QuestionBankAggregate) -> int:
        app = agg.approved_version()
        assert app is not None
        q = app.payload
        score = 0
        if rem_type.get(q.question_type, 0) > 0:
            score += 4
        eff_bloom = q.approved_bloom_level or q.generated_bloom_level
        if rem_bloom.get(eff_bloom, 0) > 0:
            score += 4
        if rem_diff.get(q.predicted_difficulty, 0) > 0:
            score += 2
        eff_clo = q.approved_clo_id or q.requested_clo_id
        if eff_clo and rem_clo.get(eff_clo, 0) > 0:
            score += 3
        return score

    remaining_pool = list(pool)
    while len(selected) < req.total_questions and remaining_pool:
        # Sort by quota satisfaction priority
        remaining_pool.sort(key=lambda a: (-_matches_needed_quota(a), a.question_id))
        chosen: QuestionBankAggregate | None = None
        for idx, cand in enumerate(remaining_pool):
            app = cand.approved_version()
            assert app is not None
            q = app.payload
            norm_stem = q.stem.strip().lower()
            if norm_stem in used_stems:
                continue
            if any(
                _items_clue_each_other(q, sel_app.payload)
                for s in selected
                if (sel_app := s.approved_version()) is not None
            ):
                continue
            chosen = remaining_pool.pop(idx)
            break
        if chosen is None:
            break
        selected.append(chosen)
        app = chosen.approved_version()
        assert app is not None
        q = app.payload
        used_stems.add(q.stem.strip().lower())
        if rem_type.get(q.question_type, 0) > 0:
            rem_type[q.question_type] -= 1
        eff_bloom = q.approved_bloom_level or q.generated_bloom_level
        if rem_bloom.get(eff_bloom, 0) > 0:
            rem_bloom[eff_bloom] -= 1
        if rem_diff.get(q.predicted_difficulty, 0) > 0:
            rem_diff[q.predicted_difficulty] -= 1
        eff_clo = q.approved_clo_id or q.requested_clo_id
        if eff_clo and rem_clo.get(eff_clo, 0) > 0:
            rem_clo[eff_clo] -= 1

    conflicts: list[str] = []
    if len(selected) < req.total_questions:
        conflicts.append(
            f"Could only assemble {len(selected)}/{req.total_questions} non-duplicate, non-clueing COMPLETE items."
        )
    for qt, rem in rem_type.items():
        if rem > 0:
            conflicts.append(f"Unmet question_type quota for {qt}: short by {rem}.")
    for bl, rem in rem_bloom.items():
        if rem > 0:
            conflicts.append(f"Unmet Bloom level {bl} quota: short by {rem}.")
    for df, rem in rem_diff.items():
        if rem > 0:
            conflicts.append(f"Unmet difficulty quota for {df}: short by {rem}.")
    for cid, rem in rem_clo.items():
        if rem > 0:
            conflicts.append(f"Unmet CLO quota for {cid}: short by {rem}.")

    if conflicts:
        return AssembledExam(
            exam_id=req.exam_id,
            variant_kind=variant_kind,
            subject_id=req.subject_id,
            title=req.title,
            status="INFEASIBLE",
            conflicting_constraints=conflicts,
        )

    # Normalize score weights precisely to req.target_total_score
    raw_weights = [
        sel_app.payload.score_weight
        for s in selected
        if (sel_app := s.approved_version()) is not None
    ]
    raw_sum = sum(raw_weights) or 1.0
    items: list[ExamSnapshotItem] = []
    for pos, agg in enumerate(selected, start=1):
        app = agg.approved_version()
        assert app is not None
        # Deep frozen snapshot copy!
        snap = app.payload.model_copy(deep=True)
        norm_w = round(req.target_total_score * (snap.score_weight / raw_sum), 4)
        items.append(
            ExamSnapshotItem(
                position=pos,
                question_id=agg.question_id,
                approved_version_id=app.question_version_id,
                approved_version_number=app.version_number,
                score_weight=norm_w,
                question_snapshot=snap,
                option_permutation={},
                remapped_answer_key=_canonical_answer_key(snap),
            )
        )
    # Adjust rounding residual on final item so total_score matches target_total_score exactly
    if items:
        current_sum = sum(i.score_weight for i in items)
        residual = round(req.target_total_score - current_sum, 4)
        items[-1].score_weight = round(items[-1].score_weight + residual, 4)

    return AssembledExam(
        exam_id=req.exam_id,
        variant_code="BASE",
        variant_kind=variant_kind,
        subject_id=req.subject_id,
        title=req.title,
        status="FEASIBLE",
        items=items,
        total_score=round(sum(i.score_weight for i in items), 4),
        question_permutation=[i.question_id for i in items],
        empirical_equivalence_verified=False,
    )


def _is_option_shuffle_safe(q: QuestionV3) -> bool:
    if q.shuffle_locked:
        return False
    if isinstance(q, (SingleBestAnswerQuestion, MultipleResponseQuestion, ScenarioBasedQuestion)):
        texts = [o.text for o in q.options]
        return not any(_POSITIONAL_REF_RE.search(t) for t in texts)
    return False


def generate_multi_code_variants(
    base_exam: AssembledExam,
    *,
    variant_codes: list[str],
    seed: int = 2026,
) -> list[AssembledExam]:
    """Generate multiple shuffled exam codes from the SAME question set with exact bijection answer mapping."""
    if base_exam.status != "FEASIBLE":
        raise ValueError("Cannot generate variants from an INFEASIBLE exam.")

    variants: list[AssembledExam] = []
    for v_idx, code in enumerate(variant_codes):
        rng = random.Random(seed + v_idx * 97)
        shuffled_items = [item.model_copy(deep=True) for item in base_exam.items]
        rng.shuffle(shuffled_items)

        out_items: list[ExamSnapshotItem] = []
        for pos, item in enumerate(shuffled_items, start=1):
            q = item.question_snapshot
            opt_perm: dict[str, str] = {}
            if _is_option_shuffle_safe(q) and isinstance(
                q, (SingleBestAnswerQuestion, MultipleResponseQuestion, ScenarioBasedQuestion)
            ):
                orig_labels = [o.option_id for o in q.options]
                orig_opts = list(q.options)
                rng.shuffle(orig_opts)
                new_opts: list[ChoiceOption] = []
                old_to_new: dict[str, str] = {}
                for new_lbl, orig_opt in zip(orig_labels, orig_opts, strict=True):
                    old_to_new[orig_opt.option_id] = new_lbl
                    opt_perm[new_lbl] = orig_opt.option_id
                    new_opts.append(orig_opt.model_copy(update={"option_id": new_lbl}))

                if isinstance(q, SingleBestAnswerQuestion):
                    q = q.model_copy(
                        update={"options": new_opts, "correct_option_id": old_to_new[q.correct_option_id]}
                    )
                else:
                    remapped_ids = sorted(old_to_new[cid] for cid in q.correct_option_ids)
                    q = q.model_copy(update={"options": new_opts, "correct_option_ids": remapped_ids})

            out_items.append(
                ExamSnapshotItem(
                    position=pos,
                    question_id=item.question_id,
                    approved_version_id=item.approved_version_id,
                    approved_version_number=item.approved_version_number,
                    score_weight=item.score_weight,
                    question_snapshot=q,
                    option_permutation=opt_perm,
                    remapped_answer_key=_canonical_answer_key(q),
                )
            )

        variants.append(
            AssembledExam(
                exam_id=base_exam.exam_id,
                variant_code=code,
                variant_kind="MULTI_CODE_SAME_SET",
                subject_id=base_exam.subject_id,
                title=f"{base_exam.title} — Mã đề {code}",
                status="FEASIBLE",
                items=out_items,
                total_score=base_exam.total_score,
                question_permutation=[i.question_id for i in out_items],
                empirical_equivalence_verified=False,
            )
        )
    return variants


_PDF_FONTS_REGISTERED = False
_PDF_FONT_REGULAR = "Helvetica"
_PDF_FONT_BOLD = "Helvetica-Bold"


def _ensure_pdf_unicode_fonts() -> tuple[str, str]:
    """Register a real Unicode TrueType font (DejaVuSans on Linux Docker, Arial/SegoeUI on Windows) for Vietnamese PDFs."""
    global _PDF_FONTS_REGISTERED, _PDF_FONT_REGULAR, _PDF_FONT_BOLD
    if _PDF_FONTS_REGISTERED:
        return _PDF_FONT_REGULAR, _PDF_FONT_BOLD

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = [
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf")),
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")),
    ]
    for reg_path, bold_path in candidates:
        if reg_path.exists():
            try:
                pdfmetrics.registerFont(TTFont("QBankUnicode", str(reg_path)))
                _PDF_FONT_REGULAR = "QBankUnicode"
                if bold_path.exists():
                    pdfmetrics.registerFont(TTFont("QBankUnicode-Bold", str(bold_path)))
                    _PDF_FONT_BOLD = "QBankUnicode-Bold"
                else:
                    _PDF_FONT_BOLD = "QBankUnicode"
                break
            except Exception:
                continue
    _PDF_FONTS_REGISTERED = True
    return _PDF_FONT_REGULAR, _PDF_FONT_BOLD


def _safe_filename(exam_id: str, variant_code: str, ext: str) -> str:
    clean_exam = re.sub(r"[^A-Za-z0-9_-]+", "_", exam_id).strip("_") or "exam"
    clean_var = re.sub(r"[^A-Za-z0-9_-]+", "_", variant_code).strip("_") or "BASE"
    return f"qbankctu_{clean_exam}_ma_{clean_var}.{ext}"


def _moodle_fraction(pct: float) -> str:
    """Format Moodle percentage fraction strictly (e.g. 50, 33.33333, 25, -50)."""
    if abs(pct - round(pct)) < 1e-4:
        return str(int(round(pct)))
    return f"{pct:.5f}".rstrip("0").rstrip(".")


def _escape_gift(text: str) -> str:
    """Escape special Moodle GIFT control characters."""
    out = (text or "").replace("\\", "\\\\")
    for ch in ("~", "=", "#", "{", "}", ":"):
        out = out.replace(ch, f"\\{ch}")
    return out.replace("\n", "\\n")


def _render_student_pdf_bytes(exam: AssembledExam) -> bytes:
    """Render a real binary %PDF- student exam sheet using ReportLab + Unicode TrueType fonts.
    GUARANTEE: ZERO answer keys, ZERO rationales, ZERO explanations leaked into student sheet!
    """
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_reg, font_bold = _ensure_pdf_unicode_fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"{exam.title} (Ma de {exam.variant_code})",
        author="QBankCTU V3",
    )
    st_title = ParagraphStyle("Title", fontName=font_bold, fontSize=14, leading=18, spaceAfter=4)
    st_meta = ParagraphStyle("Meta", fontName=font_reg, fontSize=10, leading=14, textColor=colors.HexColor("#334155"), spaceAfter=10)
    st_q = ParagraphStyle("Question", fontName=font_bold, fontSize=10.5, leading=14.5, spaceBefore=6, spaceAfter=3)
    st_body = ParagraphStyle("Body", fontName=font_reg, fontSize=10, leading=14, leftIndent=10, spaceAfter=2)
    st_stim = ParagraphStyle(
        "Stimulus",
        fontName=font_reg,
        fontSize=9.8,
        leading=13.8,
        leftIndent=8,
        rightIndent=8,
        backColor=colors.HexColor("#F1F5F9"),
        borderPadding=6,
        spaceAfter=4,
    )

    story: list[Any] = [
        Paragraph(xml_escape(exam.title), st_title),
        Paragraph(
            xml_escape(
                f"Mã đề: {exam.variant_code} | Học phần: {exam.subject_id} | "
                f"Số câu: {len(exam.items)} | Tổng điểm: {exam.total_score}"
            ),
            st_meta,
        ),
        Paragraph(
            xml_escape("Họ và tên sinh viên: .............................................   MSSV: ........................"),
            st_meta,
        ),
        Spacer(1, 4),
    ]

    for it in exam.items:
        q = it.question_snapshot
        if isinstance(q, ScenarioBasedQuestion):
            story.append(Paragraph(f"<b>Tình huống (Câu {it.position}):</b> {xml_escape(q.stimulus)}", st_stim))

        header_line = f"Câu {it.position} ({it.score_weight} điểm): {xml_escape(q.stem)}"
        story.append(Paragraph(header_line, st_q))

        if isinstance(q, SingleBestAnswerQuestion):
            for opt in q.options:
                story.append(Paragraph(f"{xml_escape(opt.option_id)}. {xml_escape(opt.text)}", st_body))
        elif isinstance(q, MultipleResponseQuestion):
            story.append(Paragraph("<i>(Chọn tất cả các phương án đúng)</i>", st_body))
            for opt in q.options:
                story.append(Paragraph(f"[ ] {xml_escape(opt.option_id)}. {xml_escape(opt.text)}", st_body))
        elif isinstance(q, TrueFalseQuestion):
            story.append(Paragraph("[ ] Đúng (True)          [ ] Sai (False)", st_body))
        elif isinstance(q, FillInTheBlankQuestion):
            if q.interaction_mode == "gap_match" and q.word_bank:
                bank_txt = " | ".join(q.word_bank)
                story.append(Paragraph(f"<i>Ngân hàng từ:</i> {xml_escape(bank_txt)}", st_body))
            story.append(Paragraph("Trả lời: _______________________________________________", st_body))
        elif isinstance(q, MatchingQuestion):
            rows_tbl = [[Paragraph("<b>Cột A</b>", st_body), Paragraph("<b>Cột B</b>", st_body)]]
            max_len = max(len(q.left_items), len(q.right_items))
            for idx in range(max_len):
                l_txt = f"{q.left_items[idx].item_id}. {q.left_items[idx].text}" if idx < len(q.left_items) else ""
                r_txt = f"{q.right_items[idx].item_id}. {q.right_items[idx].text}" if idx < len(q.right_items) else ""
                rows_tbl.append([Paragraph(xml_escape(l_txt), st_body), Paragraph(xml_escape(r_txt), st_body)])
            tbl = Table(rows_tbl, colWidths=[82 * mm, 82 * mm])
            tbl.setStyle(
                TableStyle(
                    [
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(tbl)
            story.append(Paragraph("Ghép cặp (VD: L1-R?, L2-R?...): _________________________________", st_body))
        elif isinstance(q, OrderingQuestion):
            story.append(Paragraph("<i>(Sắp xếp các mục sau theo đúng thứ tự)</i>", st_body))
            for oi in q.items:
                story.append(Paragraph(f"({xml_escape(oi.item_id)}) {xml_escape(oi.text)}", st_body))
            story.append(Paragraph("Thứ tự đúng: _____ -> _____ -> _____ -> _____", st_body))
        elif isinstance(q, ScenarioBasedQuestion):
            hint = "(Chọn 1 phương án đúng nhất)" if q.response_interaction == "single_choice" else "(Chọn tất cả phương án đúng)"
            story.append(Paragraph(f"<i>{hint}</i>", st_body))
            for opt in q.options:
                prefix = "[ ] " if q.response_interaction == "multiple_response" else ""
                story.append(Paragraph(f"{prefix}{xml_escape(opt.option_id)}. {xml_escape(opt.text)}", st_body))

        story.append(Spacer(1, 5))

    doc.build(story)
    return buf.getvalue()


def _render_student_docx_bytes(exam: AssembledExam) -> bytes:
    """Render a real binary OOXML .docx student exam sheet using python-docx (ZERO answer leakage)."""
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "DejaVu Sans"
    style.font.size = Pt(10.5)

    doc.add_heading(exam.title, level=1)
    doc.add_paragraph(
        f"Mã đề: {exam.variant_code} | Học phần: {exam.subject_id} | "
        f"Số câu: {len(exam.items)} | Tổng điểm: {exam.total_score}"
    )
    doc.add_paragraph("Họ và tên sinh viên: .............................................   MSSV: ........................")

    for it in exam.items:
        q = it.question_snapshot
        if isinstance(q, ScenarioBasedQuestion):
            p_stim = doc.add_paragraph()
            r_lbl = p_stim.add_run(f"Tình huống (Câu {it.position}): ")
            r_lbl.bold = True
            p_stim.add_run(q.stimulus)

        p_q = doc.add_paragraph()
        r_q = p_q.add_run(f"Câu {it.position} ({it.score_weight} điểm): {q.stem}")
        r_q.bold = True

        if isinstance(q, SingleBestAnswerQuestion):
            for opt in q.options:
                doc.add_paragraph(f"    {opt.option_id}. {opt.text}")
        elif isinstance(q, MultipleResponseQuestion):
            doc.add_paragraph("    (Chọn tất cả các phương án đúng)")
            for opt in q.options:
                doc.add_paragraph(f"    [ ] {opt.option_id}. {opt.text}")
        elif isinstance(q, TrueFalseQuestion):
            doc.add_paragraph("    [ ] Đúng (True)          [ ] Sai (False)")
        elif isinstance(q, FillInTheBlankQuestion):
            if q.interaction_mode == "gap_match" and q.word_bank:
                doc.add_paragraph(f"    Ngân hàng từ: {' | '.join(q.word_bank)}")
            doc.add_paragraph("    Trả lời: _______________________________________________")
        elif isinstance(q, MatchingQuestion):
            max_len = max(len(q.left_items), len(q.right_items))
            tbl = doc.add_table(rows=max_len + 1, cols=2)
            tbl.style = "Table Grid"
            tbl.rows[0].cells[0].text = "Cột A"
            tbl.rows[0].cells[1].text = "Cột B"
            for idx in range(max_len):
                tbl.rows[idx + 1].cells[0].text = (
                    f"{q.left_items[idx].item_id}. {q.left_items[idx].text}" if idx < len(q.left_items) else ""
                )
                tbl.rows[idx + 1].cells[1].text = (
                    f"{q.right_items[idx].item_id}. {q.right_items[idx].text}" if idx < len(q.right_items) else ""
                )
            doc.add_paragraph("    Ghép cặp: _______________________________________________")
        elif isinstance(q, OrderingQuestion):
            doc.add_paragraph("    (Sắp xếp theo đúng thứ tự)")
            for oi in q.items:
                doc.add_paragraph(f"    ({oi.item_id}) {oi.text}")
            doc.add_paragraph("    Thứ tự đúng: _____ -> _____ -> _____ -> _____")
        elif isinstance(q, ScenarioBasedQuestion):
            for opt in q.options:
                prefix = "[ ] " if q.response_interaction == "multiple_response" else ""
                doc.add_paragraph(f"    {prefix}{opt.option_id}. {opt.text}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _render_moodle_xml(exam: AssembledExam) -> str:
    """Render spec-compliant Moodle XML for TYPE-01,02,03,04,05,07 (ZERO empty multichoice fallback!)."""
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', "<quiz>"]
    parts.append(
        f'  <question type="category"><category><text>$course$/top/{xml_escape(exam.subject_id)}/{xml_escape(exam.variant_code)}</text></category></question>'
    )
    for it in exam.items:
        q = it.question_snapshot
        safe_stem = sanitize_moodle_html(q.stem)
        safe_expl = sanitize_moodle_html(q.explanation)
        safe_name = xml_escape(f"{exam.variant_code}_Q{it.position:02d}_{it.question_id}_v{it.approved_version_number}")

        if isinstance(q, SingleBestAnswerQuestion):
            parts.append(f'  <question type="multichoice"><name><text>{safe_name}</text></name>')
            parts.append(f'    <questiontext format="html"><text><![CDATA[<p>{safe_stem}</p>]]></text></questiontext>')
            parts.append(f'    <generalfeedback format="html"><text><![CDATA[<p>{safe_expl}</p>]]></text></generalfeedback>')
            parts.append(f"    <defaultgrade>{it.score_weight}</defaultgrade><single>true</single><shuffleanswers>false</shuffleanswers>")
            for opt in q.options:
                frac = "100" if opt.option_id == q.correct_option_id else "0"
                safe_opt = sanitize_moodle_html(opt.text)
                parts.append(f'    <answer fraction="{frac}" format="html"><text><![CDATA[{safe_opt}]]></text></answer>')
            parts.append("  </question>")
        elif isinstance(q, MultipleResponseQuestion):
            correct_set = set(q.correct_option_ids)
            n_correct = max(len(correct_set), 1)
            n_wrong = max(len(q.options) - len(correct_set), 1)
            pos_frac = _moodle_fraction(100.0 / n_correct)
            neg_frac = (
                _moodle_fraction(-100.0 / n_wrong)
                if q.scoring_policy == "PARTIAL_CREDIT_WITH_PENALTY"
                else "0"
            )
            parts.append(f'  <question type="multichoice"><name><text>{safe_name}</text></name>')
            parts.append(f'    <questiontext format="html"><text><![CDATA[<p>{safe_stem}</p>]]></text></questiontext>')
            parts.append(f'    <generalfeedback format="html"><text><![CDATA[<p>{safe_expl}</p>]]></text></generalfeedback>')
            parts.append(f"    <defaultgrade>{it.score_weight}</defaultgrade><single>false</single><shuffleanswers>false</shuffleanswers>")
            for opt in q.options:
                frac = pos_frac if opt.option_id in correct_set else neg_frac
                safe_opt = sanitize_moodle_html(opt.text)
                parts.append(f'    <answer fraction="{frac}" format="html"><text><![CDATA[{safe_opt}]]></text></answer>')
            parts.append("  </question>")
        elif isinstance(q, TrueFalseQuestion):
            parts.append(f'  <question type="truefalse"><name><text>{safe_name}</text></name>')
            parts.append(f'    <questiontext format="html"><text><![CDATA[<p>{safe_stem}</p>]]></text></questiontext>')
            parts.append(f'    <generalfeedback format="html"><text><![CDATA[<p>{safe_expl}</p>]]></text></generalfeedback>')
            parts.append(f"    <defaultgrade>{it.score_weight}</defaultgrade>")
            t_f = "100" if q.correct_boolean else "0"
            f_f = "0" if q.correct_boolean else "100"
            parts.append(f'    <answer fraction="{t_f}" format="moodle_auto_format"><text>true</text></answer>')
            parts.append(f'    <answer fraction="{f_f}" format="moodle_auto_format"><text>false</text></answer>')
            parts.append("  </question>")
        elif isinstance(q, FillInTheBlankQuestion):
            usecase = "1" if q.normalization_policy.case_sensitive else "0"
            parts.append(f'  <question type="shortanswer"><name><text>{safe_name}</text></name>')
            parts.append(f'    <questiontext format="html"><text><![CDATA[<p>{safe_stem}</p>]]></text></questiontext>')
            parts.append(f'    <generalfeedback format="html"><text><![CDATA[<p>{safe_expl}</p>]]></text></generalfeedback>')
            parts.append(f"    <defaultgrade>{it.score_weight}</defaultgrade><usecase>{usecase}</usecase>")
            for ans in q.accepted_answers:
                parts.append(f'    <answer fraction="100" format="moodle_auto_format"><text>{xml_escape(ans)}</text></answer>')
            parts.append("  </question>")
        elif isinstance(q, MatchingQuestion):
            l_map = {li.item_id: li.text for li in q.left_items}
            r_map = {ri.item_id: ri.text for ri in q.right_items}
            used_right: set[str] = set()
            parts.append(f'  <question type="matching"><name><text>{safe_name}</text></name>')
            parts.append(f'    <questiontext format="html"><text><![CDATA[<p>{safe_stem}</p>]]></text></questiontext>')
            parts.append(f'    <generalfeedback format="html"><text><![CDATA[<p>{safe_expl}</p>]]></text></generalfeedback>')
            parts.append(f"    <defaultgrade>{it.score_weight}</defaultgrade><shuffleanswers>false</shuffleanswers>")
            for lid, rid in q.correct_pairs.items():
                used_right.add(rid)
                l_safe = sanitize_moodle_html(l_map.get(lid, lid))
                r_safe = xml_escape(r_map.get(rid, rid))
                parts.append(
                    f'    <subquestion format="html"><text><![CDATA[{l_safe}]]></text>'
                    f"<answer><text>{r_safe}</text></answer></subquestion>"
                )
            # Include unmatched distractor right items per Moodle matching XML specification
            for ri in q.right_items:
                if ri.item_id not in used_right:
                    parts.append(
                        f'    <subquestion format="html"><text></text>'
                        f"<answer><text>{xml_escape(ri.text)}</text></answer></subquestion>"
                    )
            parts.append("  </question>")
        elif isinstance(q, ScenarioBasedQuestion):
            safe_stim = sanitize_moodle_html(q.stimulus)
            is_single = q.response_interaction == "single_choice"
            correct_set = set(q.correct_option_ids)
            n_correct = max(len(correct_set), 1)
            n_wrong = max(len(q.options) - len(correct_set), 1)
            pos_frac = "100" if is_single else _moodle_fraction(100.0 / n_correct)
            neg_frac = "0" if is_single else _moodle_fraction(-100.0 / n_wrong)
            parts.append(f'  <question type="multichoice"><name><text>{safe_name}</text></name>')
            parts.append(
                f'    <questiontext format="html"><text><![CDATA[<div class="scenario">{safe_stim}</div><p>{safe_stem}</p>]]></text></questiontext>'
            )
            parts.append(f'    <generalfeedback format="html"><text><![CDATA[<p>{safe_expl}</p>]]></text></generalfeedback>')
            parts.append(
                f"    <defaultgrade>{it.score_weight}</defaultgrade><single>{'true' if is_single else 'false'}</single><shuffleanswers>false</shuffleanswers>"
            )
            for opt in q.options:
                frac = pos_frac if opt.option_id in correct_set else neg_frac
                safe_opt = sanitize_moodle_html(opt.text)
                parts.append(f'    <answer fraction="{frac}" format="html"><text><![CDATA[{safe_opt}]]></text></answer>')
            parts.append("  </question>")
        else:
            raise ValueError(f"EXPORT_INCOMPATIBLE: unsupported question type for MOODLE_XML: {q.question_type}")

    parts.append("</quiz>")
    xml_text = "\n".join(parts)
    # Validate strict XML well-formedness before returning
    ET.fromstring(xml_text.encode("utf-8"))
    return xml_text


def _render_moodle_gift(exam: AssembledExam) -> str:
    """Render spec-compliant Moodle GIFT for TYPE-01,02,03,04,05,07 (TYPE-06 blocked upfront)."""
    blocks = [f"// QBankCTU V3 GIFT Export — {exam.title} (Variant: {exam.variant_code})"]
    for it in exam.items:
        q = it.question_snapshot
        qname = f"{exam.variant_code}_Q{it.position:02d}_{it.question_id}_v{it.approved_version_number}"
        if isinstance(q, SingleBestAnswerQuestion):
            opts_str = " ".join(
                f"{'=' if o.option_id == q.correct_option_id else '~'}{_escape_gift(o.text)}" for o in q.options
            )
            blocks.append(f"::{qname}:: {_escape_gift(q.stem)} {{{opts_str}}}")
        elif isinstance(q, MultipleResponseQuestion):
            cset = set(q.correct_option_ids)
            pos = _moodle_fraction(100.0 / max(len(cset), 1))
            neg = _moodle_fraction(-100.0 / max(len(q.options) - len(cset), 1)) if q.scoring_policy == "PARTIAL_CREDIT_WITH_PENALTY" else "0"
            opts_str = " ".join(
                f"~%{pos if o.option_id in cset else neg}%{_escape_gift(o.text)}" for o in q.options
            )
            blocks.append(f"::{qname}:: {_escape_gift(q.stem)} {{{opts_str}}}")
        elif isinstance(q, TrueFalseQuestion):
            blocks.append(f"::{qname}:: {_escape_gift(q.stem)} {{{'T' if q.correct_boolean else 'F'}}}")
        elif isinstance(q, FillInTheBlankQuestion):
            ans_str = " ".join(f"={_escape_gift(a)}" for a in q.accepted_answers)
            blocks.append(f"::{qname}:: {_escape_gift(q.stem)} {{{ans_str}}}")
        elif isinstance(q, MatchingQuestion):
            l_map = {li.item_id: li.text for li in q.left_items}
            r_map = {ri.item_id: ri.text for ri in q.right_items}
            pairs_str = " ".join(
                f"={_escape_gift(l_map.get(lid, lid))} -> {_escape_gift(r_map.get(rid, rid))}"
                for lid, rid in q.correct_pairs.items()
            )
            blocks.append(f"::{qname}:: {_escape_gift(q.stem)} {{{pairs_str}}}")
        elif isinstance(q, ScenarioBasedQuestion):
            combined = f"{_escape_gift(q.stimulus)}\\n{_escape_gift(q.stem)}"
            cset = set(q.correct_option_ids)
            if q.response_interaction == "single_choice":
                opts_str = " ".join(f"{'=' if o.option_id in cset else '~'}{_escape_gift(o.text)}" for o in q.options)
            else:
                pos = _moodle_fraction(100.0 / max(len(cset), 1))
                neg = _moodle_fraction(-100.0 / max(len(q.options) - len(cset), 1))
                opts_str = " ".join(f"~%{pos if o.option_id in cset else neg}%{_escape_gift(o.text)}" for o in q.options)
            blocks.append(f"::{qname}:: {combined} {{{opts_str}}}")
        else:
            raise ValueError(f"EXPORT_INCOMPATIBLE: unsupported question type for MOODLE_GIFT: {q.question_type}")
    return "\n\n".join(blocks)


def export_exam(exam: AssembledExam, export_format: ExportFormat) -> ExportArtifact:
    """Export an assembled exam/variant into real binary PDF/DOCX or spec-compliant Moodle XML/GIFT/Answer Key."""
    warnings: list[str] = []
    incompatibles: list[dict[str, str]] = []

    for item in exam.items:
        qt = item.question_snapshot.question_type
        level, note = EXPORT_COMPATIBILITY_MATRIX[qt][export_format]
        if export_format in {"MOODLE_XML", "MOODLE_GIFT"}:
            q = item.question_snapshot
            if ((isinstance(q, MultipleResponseQuestion) and q.scoring_policy == "ALL_OR_NOTHING")
                    or (isinstance(q, ScenarioBasedQuestion) and q.response_interaction == "multiple_response")):
                level, note = "INCOMPATIBLE", "Moodle không bảo toàn cách chấm đúng toàn bộ tập đáp án."
            if isinstance(q, FillInTheBlankQuestion):
                policy = q.normalization_policy
                if (q.interaction_mode == "gap_match" or policy.numeric_tolerance is not None
                        or policy.unit_equivalents or policy.ignore_punctuation or not policy.strip_whitespace
                        or (policy.case_sensitive and export_format == "MOODLE_GIFT")
                        or any("*" in answer for answer in q.accepted_answers)):
                    level, note = "INCOMPATIBLE", "Không bảo toàn ngân hàng từ hoặc quy tắc chuẩn hóa đáp án."
            if isinstance(q, MatchingQuestion) and (q.allow_reuse or len(q.left_items) < 3
                                                    or len(q.left_items) != len(q.right_items)):
                level, note = "INCOMPATIBLE", "Không bảo toàn quy tắc ghép cặp và tái sử dụng."
            if export_format == "MOODLE_GIFT" and item.score_weight != 1:
                level, note = "INCOMPATIBLE", "GIFT không lưu điểm tối đa của câu hỏi."
        if level == "INCOMPATIBLE":
            incompatibles.append({"question_id": item.question_id, "question_type": qt, "reason": note})
        elif level == "PARTIAL_WITH_WARNING":
            warnings.append(f"[{item.question_id}/{qt}] {note}")

    if incompatibles:
        return ExportArtifact(
            exam_id=exam.exam_id,
            variant_code=exam.variant_code,
            export_format=export_format,
            status="BLOCKED_INCOMPATIBLE",
            error_code="EXPORT_INCOMPATIBLE",
            content="",
            content_bytes=None,
            warnings=warnings,
            incompatible_items=incompatibles,
        )

    if export_format == "PDF":
        raw_bytes = _render_student_pdf_bytes(exam)
        return ExportArtifact(
            exam_id=exam.exam_id,
            variant_code=exam.variant_code,
            export_format="PDF",
            status="EXPORTED_WITH_WARNINGS" if warnings else "EXPORTED",
            filename=_safe_filename(exam.exam_id, exam.variant_code, "pdf"),
            mime_type="application/pdf",
            byte_size=len(raw_bytes),
            is_binary=True,
            content="",
            content_bytes=raw_bytes,
            warnings=warnings,
        )

    if export_format == "DOCX":
        raw_bytes = _render_student_docx_bytes(exam)
        return ExportArtifact(
            exam_id=exam.exam_id,
            variant_code=exam.variant_code,
            export_format="DOCX",
            status="EXPORTED_WITH_WARNINGS" if warnings else "EXPORTED",
            filename=_safe_filename(exam.exam_id, exam.variant_code, "docx"),
            mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            byte_size=len(raw_bytes),
            is_binary=True,
            content="",
            content_bytes=raw_bytes,
            warnings=warnings,
        )

    if export_format == "ANSWER_KEY":
        lines = [
            f"# ANSWER KEY — {exam.title} (Variant: {exam.variant_code})",
            f"# Exam ID: {exam.exam_id} | Subject: {exam.subject_id} | Total Score: {exam.total_score}",
        ]
        for it in exam.items:
            perm_str = f" | Perm={it.option_permutation}" if it.option_permutation else ""
            lines.append(
                f"{it.position}. [{it.question_id}@{it.approved_version_id}] "
                f"Type={it.question_snapshot.question_type} | Key={it.remapped_answer_key} | "
                f"Score={it.score_weight}{perm_str}"
            )
        content = "\n".join(lines)
        raw_bytes = content.encode("utf-8")
        return ExportArtifact(
            exam_id=exam.exam_id,
            variant_code=exam.variant_code,
            export_format="ANSWER_KEY",
            status="EXPORTED_WITH_WARNINGS" if warnings else "EXPORTED",
            filename=_safe_filename(exam.exam_id, exam.variant_code, "answer_key.txt"),
            mime_type="text/plain; charset=utf-8",
            byte_size=len(raw_bytes),
            is_binary=False,
            content=content,
            content_bytes=raw_bytes,
            warnings=warnings,
        )

    if export_format == "MOODLE_XML":
        content = _render_moodle_xml(exam)
        raw_bytes = content.encode("utf-8")
        return ExportArtifact(
            exam_id=exam.exam_id,
            variant_code=exam.variant_code,
            export_format="MOODLE_XML",
            status="EXPORTED_WITH_WARNINGS" if warnings else "EXPORTED",
            filename=_safe_filename(exam.exam_id, exam.variant_code, "moodle.xml"),
            mime_type="application/xml; charset=utf-8",
            byte_size=len(raw_bytes),
            is_binary=False,
            content=content,
            content_bytes=raw_bytes,
            warnings=warnings,
        )

    # MOODLE_GIFT
    content = _render_moodle_gift(exam)
    raw_bytes = content.encode("utf-8")
    return ExportArtifact(
        exam_id=exam.exam_id,
        variant_code=exam.variant_code,
        export_format="MOODLE_GIFT",
        status="EXPORTED_WITH_WARNINGS" if warnings else "EXPORTED",
        filename=_safe_filename(exam.exam_id, exam.variant_code, "gift.txt"),
        mime_type="text/plain; charset=utf-8",
        byte_size=len(raw_bytes),
        is_binary=False,
        content=content,
        content_bytes=raw_bytes,
        warnings=warnings,
    )
