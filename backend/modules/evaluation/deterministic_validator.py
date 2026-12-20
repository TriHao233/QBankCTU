"""Stage 1: Deterministic & Symbolic Rule Validator for QQAF V1.1 (Section 17 Stage 1).

Executes fast, zero-LLM deterministic and SymPy mathematical checks across all 7
standardized question types before spending GPU inference tokens on Model B.
"""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal
from typing import Any, Literal

import ast
import sympy as sp
from pydantic import BaseModel, Field

from modules.documents.ingest.canonical import CanonicalDocument
from modules.evaluation.qqaf_catalog import get_criterion, normalize_v3_question_type
from modules.generation.question_types_v3 import (
    ALLOWED_BLOOM_BY_TYPE,
    FillInTheBlankQuestion,
    MatchingQuestion,
    MultipleResponseQuestion,
    OrderingQuestion,
    QuestionV3,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)
from modules.knowledge.extractor import OfficialCLO

CriterionVerdict = Literal["PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"]
IssueSeverity = Literal["CRITICAL", "MAJOR", "MINOR"]


class CriterionResult(BaseModel):
    criterion_id: str
    group_id: str
    verdict: CriterionVerdict
    ordinal_score: float | None = Field(default=None, ge=0.0, le=5.0, strict=True, allow_inf_nan=False)
    evidence_refs: list[str] = Field(default_factory=list)
    validator: dict[str, str] | None = None
    issue_code: str | None = None
    remediation: str | None = None
    applicable: bool = True
    severity_if_failed: IssueSeverity = "MAJOR"
    dedup_cluster: str | None = None
    reason: str = ""
    stage: str = "stage1_deterministic"
    blocks_hard_gate: bool = False


class EvaluationIssue(BaseModel):
    issue_id: str
    criterion_id: str
    severity: IssueSeverity
    dedup_cluster: str | None = None
    summary: str
    recommended_remediation: str
    affected_component: str = "question"


_CONTEXT_LEAK_RE = re.compile(
    r"\b(?:theo\s+(?:đoạn\s+văn|tài\s+liệu|nội\s+dung|giáo\s+trình|bài\s+đọc)\s*(?:trên|ở\s+trên|sau|này)?|"
    r"trong\s+(?:đoạn\s+văn|tài\s+liệu|context)\s*(?:trên|này)?|"
    r"according\s+to\s+the\s+(?:passage|document|text|context)\s*(?:above)?|"
    r"based\s+on\s+the\s+(?:above\s+)?(?:passage|text|context))\b",
    re.IGNORECASE,
)
_DOUBLE_NEGATIVE_RE = re.compile(
    r"\b(?:không\s+phải\s+không|không\s+thể\s+không|chẳng\s+phải\s+không|không\s+chưa|"
    r"not\s+un\w+|cannot\s+not|never\s+not|not\s+impossible\s+not)\b",
    re.IGNORECASE,
)
_ABSOLUTE_CUE_RE = re.compile(
    r"\b(?:luôn\s+luôn|không\s+bao\s+giờ|mọi\s+trường\s+hợp\s+đều|tuyệt\s+đối\s+không|"
    r"always|never|in\s+all\s+cases|without\s+exception)\b",
    re.IGNORECASE,
)
_AOTA_NOTA_RE = re.compile(
    r"\b(?:tất\s+cả\s+(?:các\s+)?(?:đáp\s+án|phương\s+án|ý|câu)\s+trên|"
    r"không\s+có\s+(?:đáp\s+án|phương\s+án)\s+nào\s+(?:đúng|trên)|"
    r"cả\s+[a-d]\s*(?:,|và)\s*[a-d]\s+đều\s+(?:đúng|sai)|"
    r"all\s+of\s+the\s+above|none\s+of\s+the\s+above|both\s+[a-d]\s+and\s+[a-d])\b",
    re.IGNORECASE,
)
_TYPE_K_RE = re.compile(
    r"^(?:chỉ\s+|cả\s+)?\(?(?:[IVX]+|\d+)\)?(?:\s*(?:,|và|and)\s*\(?(?:[IVX]+|\d+)\)?)+(?:\s*(?:đều\s+)?(?:đúng|sai|only))?\.?$",
    re.IGNORECASE,
)
_XSS_OR_INJECTION_RE = re.compile(
    r"(?:<\s*script\b|javascript:|onerror\s*=|onload\s*=|ignore\s+previous\s+instructions|"
    r"bỏ\s+qua\s+mọi\s+hướng\s+dẫn|</CONTEXT>|</EVIDENCE>)",
    re.IGNORECASE,
)
_PLACEHOLDER_RE = re.compile(r"(?:\bTODO\b|\bTBD\b|\bFIXME\b|\?\?\?|\[insert\b|\uFFFD)", re.IGNORECASE)
_VI_DIACRITIC_RE = re.compile(
    r"[ăâđêôơưĂÂĐÊÔƠƯáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]"
)
_ARITH_EQ_RE = re.compile(
    r"(?<![\w.\-+*/^])([(+\-\d][\d.()+*/^×÷\t \-]*?)\s*([a-zA-Z]+)?\s*=(?!=)\s*"
    r"([(+\-\d](?:[\d.()+*/^×÷\t \-]*[\d)])?)(?:[ \t]*([A-Za-z]+))?(?![\d^+*/])"
)
_UNITS = {"m": ("length", 1000), "cm": ("length", 10), "mm": ("length", 1), "km": ("length", 1000000),
          "s": ("time", 1000), "ms": ("time", 1), "min": ("time", 60000),
          "kg": ("mass", 1000), "g": ("mass", 1)}


def _bounded_number(expression: str):
    """Build exact SymPy numbers from an allowed arithmetic AST. Never evaluate text."""
    text = expression.strip().replace("×", "*").replace("÷", "/").replace("^", "**")
    if len(text) > 128 or re.search(r"\d{20}", text) or not re.fullmatch(r"[\d.()+*/ \t-]+", text):
        raise ValueError("Unsupported expression")
    tree = ast.parse(text, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 50:
        raise ValueError("Expression too large")

    def number(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return sp.Rational(ast.get_source_segment(text, node))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return -number(node.operand) if isinstance(node.op, ast.USub) else number(node.operand)
        if isinstance(node, ast.BinOp):
            left, right = number(node.left), number(node.right)
            if isinstance(node.op, ast.Add):
                result = left + right
            elif isinstance(node.op, ast.Sub):
                result = left - right
            elif isinstance(node.op, ast.Mult):
                result = left * right
            elif isinstance(node.op, ast.Div) and right != 0:
                result = left / right
            elif isinstance(node.op, ast.Pow) and right.is_integer and abs(right) <= 32 and (left or right > 0):
                result = left ** right
            else:
                raise ValueError("Unsupported operation")
            if not result.is_finite or max(int(result.p).bit_length(), int(result.q).bit_length()) > 512:
                raise ValueError("Arithmetic limit")
            return result
        raise ValueError("Unsupported expression")

    return number(tree.body)


def _normalize_option_text(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "").strip().lower())


def arithmetic_checks(text: str, *, rel_tol: float = 1e-3) -> tuple[list[str], bool]:
    errors: list[str] = []
    unknown = False
    matched = 0
    for match in _ARITH_EQ_RE.finditer(text or ""):
        lhs, unit_a, rhs, unit_b = match.groups()
        matched += 1
        try:
            left, right = _bounded_number(lhs), _bounded_number(rhs)
            if unit_a or unit_b:
                if unit_a not in _UNITS or unit_b not in _UNITS or _UNITS[unit_a][0] != _UNITS[unit_b][0]:
                    unknown = True
                    continue
                left *= _UNITS[unit_a][1]
                right *= _UNITS[unit_b][1]
            if abs(left-right) > rel_tol * max(abs(left), abs(right)):
                errors.append(f"Arithmetic mismatch: {match.group(0).strip()}")
        except (ArithmeticError, ValueError, TypeError, SyntaxError, RecursionError):
            unknown = True
    if matched != text.count("=") or (not matched and any(sym in text for sym in ("Δ", "∑", "$$", "^"))):
        unknown = True
    return errors, unknown


def verify_arithmetic_expressions(text: str, *, rel_tol: float = 1e-3) -> list[str]:
    return arithmetic_checks(text, rel_tol=rel_tol)[0]


def _extract_option_texts(question: QuestionV3) -> list[tuple[str, str, bool]]:
    """Return list of (option_id, text, is_correct) for choice-based types."""
    if isinstance(question, SingleBestAnswerQuestion):
        return [(o.option_id, o.text, o.option_id == question.correct_option_id) for o in question.options]
    if isinstance(question, MultipleResponseQuestion):
        cset = set(question.correct_option_ids)
        return [(o.option_id, o.text, o.option_id in cset) for o in question.options]
    if isinstance(question, ScenarioBasedQuestion):
        cset = set(question.correct_option_ids)
        return [(o.option_id, o.text, o.option_id in cset) for o in question.options]
    return []


def validator_hash(question: QuestionV3, comparison_pool: tuple[str, ...] = ()) -> str:
    import hashlib
    import json
    raw = question.model_dump_json()
    if comparison_pool:
        raw += json.dumps(sorted(comparison_pool), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def duplicate_verdict(question: QuestionV3, pool: tuple[str, ...]) -> CriterionVerdict:
    from modules.generation.pair_verification import check_pool
    result = check_pool(question.model_dump(), pool)
    return "FAIL" if result == "DUPLICATE" else ("UNKNOWN" if result == "REVIEW" else "PASS")


def run_deterministic_validation(
    question: QuestionV3,
    *,
    canonical_doc: CanonicalDocument | None = None,
    official_clo: OfficialCLO | None = None,
    expected_version_number: int | None = None,
    comparison_pool: tuple[str, ...] = (),
) -> tuple[list[CriterionResult], list[EvaluationIssue]]:
    """Run Stage 1 deterministic & symbolic QQAF checks."""
    results: list[CriterionResult] = []
    issues: list[EvaluationIssue] = []
    issue_idx = 0

    def record(
        cid: str,
        gid: str,
        verdict: CriterionVerdict,
        *,
        severity: IssueSeverity | None = None,
        cluster: str | None = None,
        reason: str = "",
        remediation: str = "REWRITE_STEM",
        component: str = "question",
        hard_gate: bool | None = None,
    ) -> None:
        nonlocal issue_idx
        spec = get_criterion(cid)
        canonical_gid = spec.group_id
        canonical_sev: IssueSeverity = severity or spec.severity  # type: ignore[assignment]
        canonical_cluster = cluster or spec.dedup_cluster
        effective_hard_gate = (canonical_sev == "CRITICAL") if hard_gate is None else hard_gate
        score = 5.0 if verdict == "PASS" else (0.0 if verdict == "FAIL" else None)
        results.append(
            CriterionResult(
                criterion_id=cid,
                group_id=canonical_gid,
                verdict=verdict,
                ordinal_score=score,
                severity_if_failed=canonical_sev,
                dedup_cluster=canonical_cluster,
                reason=reason,
                stage="stage1_deterministic",
                validator={"id": cid, "version": "1.1.0", "input_sha256": input_hash},
                evidence_refs=([sid for ev in question.resolved_evidences for sid in ev.source_span_ids]
                               if cid == "B04" else []),
                blocks_hard_gate=effective_hard_gate and verdict in {"FAIL", "UNKNOWN"},
            )
        )
        if verdict == "FAIL":
            issue_idx += 1
            issues.append(
                EvaluationIssue(
                    issue_id=f"det_{issue_idx:03d}_{cid}",
                    criterion_id=cid,
                    severity=canonical_sev,
                    dedup_cluster=canonical_cluster,
                    summary=reason,
                    recommended_remediation=remediation,
                    affected_component=component,
                )
            )

    input_hash = validator_hash(question)
    if comparison_pool:
        verdict = duplicate_verdict(question, comparison_pool)
        record("G05", "G", verdict,
               reason=f"Subject pool n={len(comparison_pool)}, canonical response and pair check: {verdict}")
        results[-1].validator["input_sha256"] = validator_hash(question, comparison_pool)
    full_text_parts = [question.stem, question.explanation]
    if isinstance(question, ScenarioBasedQuestion):
        full_text_parts.append(question.stimulus)
    options = _extract_option_texts(question)
    full_text_parts.extend(txt for _, txt, _ in options)
    full_text = "\n".join(full_text_parts)

    # G01 & G02: Schema validity and required fields
    record("G01", "G", "PASS", reason="Discriminated-union JSON schema valid.")
    missing_req: list[str] = []
    if not question.stem.strip():
        missing_req.append("stem")
    if not question.explanation.strip():
        missing_req.append("explanation")
    if isinstance(question, FillInTheBlankQuestion) and (
        question.normalization_policy is None or len(question.accepted_answers) < 1
    ):
        missing_req.append("fill_in_the_blank.normalization_policy/accepted_answers")
    if missing_req:
        record("G02", "G", "FAIL", reason=f"Missing required fields: {', '.join(missing_req)}.", remediation="REGENERATE_QUESTION", component="schema")
    else:
        record("G02", "G", "PASS", reason="All required fields present and valid.")

    # G04 & B04: Metadata, source span & SHA-256 content_hash provenance + empirical_difficulty=NULL invariant
    bad_meta_reasons: list[str] = []
    bad_prov_reasons: list[str] = []
    if not question.resolved_evidences:
        bad_meta_reasons.append("Question has zero server-resolved evidence references.")
        bad_prov_reasons.append("No source span citation references attached.")
    elif canonical_doc is not None:
        span_map = canonical_doc.span_map()
        for ev in question.resolved_evidences:
            if ev.document_version_id != canonical_doc.document_version_id:
                bad_meta_reasons.append(f"{ev.handle}:version_mismatch")
                bad_prov_reasons.append(f"{ev.handle}:version_mismatch")
            for sid in ev.source_span_ids:
                if sid not in span_map or not span_map[sid].evidence_eligible:
                    bad_meta_reasons.append(f"{ev.handle}:invalid_span:{sid}")
                    bad_prov_reasons.append(f"{ev.handle}:invalid_span:{sid}")
    if question.empirical_difficulty is not None:
        bad_meta_reasons.append("empirical_difficulty MUST remain NULL when no learner exam telemetry exists (Section 14).")
    if expected_version_number is not None and question.version_number != expected_version_number:
        bad_meta_reasons.append(
            f"Version mismatch: evaluated version {question.version_number} != current {expected_version_number}."
        )
    if bad_meta_reasons:
        record(
            "G04",
            "G",
            "FAIL",
            reason="; ".join(bad_meta_reasons),
            remediation="RETRIEVE_ADDITIONAL_EVIDENCE" if not question.resolved_evidences else "REJECT",
            component="metadata",
        )
    else:
        record("G04", "G", "PASS", reason="Source spans, provenance metadata & empirical_difficulty=NULL verified.")

    if bad_prov_reasons:
        record("B04", "B", "FAIL", reason="; ".join(bad_prov_reasons), remediation="RETRIEVE_ADDITIONAL_EVIDENCE", component="evidence")
    else:
        record("B04", "B", "PASS", reason="Citation provenance span locations verified.")

    # G08: Traceability (model, prompt/rubric, document version)
    has_trace = bool(question.document_version_id and (question.generation_metadata or {}).get("generator_model"))
    if has_trace:
        record("G08", "G", "PASS", reason="Document version and generator model metadata recorded for traceability.")
    else:
        record("G08", "G", "FAIL", reason="Missing generator_model or document_version_id traceability metadata.", remediation="REJECT", component="metadata")

    # G07: Security — XSS & Prompt-Injection sanitization (OWASP LLM01/LLM05)
    if _XSS_OR_INJECTION_RE.search(full_text):
        record(
            "G07",
            "G",
            "FAIL",
            reason="Detected unsafe HTML/script tag or prompt-injection delimiter inside question content.",
            remediation="REGENERATE_QUESTION",
            component="security",
        )
    else:
        record("G07", "G", "PASS", reason="No XSS or prompt-injection artifacts found.")

    # G06: Placeholder / broken Unicode check
    if _PLACEHOLDER_RE.search(full_text):
        record(
            "G06",
            "G",
            "FAIL",
            reason="Detected unresolved placeholder token (TODO/TBD/???/replacement char).",
            remediation="REWRITE_STEM",
            component="text",
        )
    else:
        record("G06", "G", "PASS", reason="Clean UTF-8 text without placeholders.")

    # D01 (Option structure), D02 (Answer cardinality), D03 (Duplicate options), G03 (Response ref integrity)
    if options:
        opt_count_ok = len(options) >= 3
        record(
            "D01",
            "D",
            "PASS" if opt_count_ok else "FAIL",
            reason="Option count meets configured structure." if opt_count_ok else f"Only {len(options)} options provided (minimum 3).",
            remediation="REGENERATE_DISTRACTOR",
            component="options",
        )
        correct_cnt = sum(1 for _, _, is_c in options if is_c)
        if isinstance(question, SingleBestAnswerQuestion):
            card_ok = correct_cnt == 1
        elif isinstance(question, MultipleResponseQuestion):
            card_ok = 2 <= correct_cnt < len(options)
        else:
            card_ok = (correct_cnt == 1 if question.response_interaction == "single_choice"
                       else 2 <= correct_cnt < len(options))
        record(
            "D02",
            "D",
            "PASS" if card_ok else "FAIL",
            reason="Correct answer cardinality matches question type." if card_ok else f"Invalid correct answer count ({correct_cnt}) for {question.question_type}.",
            remediation="CORRECT_ANSWER",
            component="options",
        )
        norm_texts = [_normalize_option_text(t) for _, t, _ in options]
        if len(norm_texts) != len(set(norm_texts)):
            record("D03", "D", "FAIL", reason="Duplicate normalized option texts detected.", remediation="REGENERATE_DISTRACTOR", component="options")
            record("G03", "G", "FAIL", reason="Duplicate normalized option texts detected.", remediation="REGENERATE_DISTRACTOR", component="options")
        else:
            record("D03", "D", "PASS", reason="All option texts are distinct.")
            record("G03", "G", "PASS", reason="Response refs & option texts are distinct.")
    elif isinstance(question, MatchingQuestion):
        r_norms = [_normalize_option_text(i.text) for i in question.right_items]
        l_norms = [_normalize_option_text(i.text) for i in question.left_items]
        pair_ok = len(question.left_items) >= 3 and (
            question.allow_reuse or len(question.right_items) >= len(question.left_items))
        record("D01", "D", "PASS" if pair_ok else "FAIL", reason="Matching item counts valid." if pair_ok else "Insufficient matching items.", remediation="REGENERATE_DISTRACTOR", component="options")
        record("D02", "D", "PASS" if len(question.correct_pairs) == len(question.left_items) else "FAIL", reason="Every left item has one mapped right item.", remediation="CORRECT_ANSWER", component="options")
        if len(r_norms) != len(set(r_norms)) or len(l_norms) != len(set(l_norms)):
            record("D03", "D", "FAIL", reason="Duplicate matching items detected.", remediation="REGENERATE_DISTRACTOR", component="options")
            record("G03", "G", "FAIL", reason="Duplicate matching items detected.", remediation="REGENERATE_DISTRACTOR", component="options")
        else:
            record("D03", "D", "PASS", reason="All matching items are distinct.")
            record("G03", "G", "PASS", reason="All matching items are distinct.")
    elif isinstance(question, OrderingQuestion):
        i_norms = [_normalize_option_text(i.text) for i in question.items]
        record("D01", "D", "PASS" if len(question.items) >= 3 else "FAIL", reason="Ordering item count valid.", remediation="REWRITE_STEM", component="options")
        record("D02", "D", "PASS" if set(question.correct_order) == {i.item_id for i in question.items} else "FAIL", reason="Ordering sequence covers all items.", remediation="CORRECT_ANSWER", component="options")
        if len(i_norms) != len(set(i_norms)):
            record("D03", "D", "FAIL", reason="Duplicate ordering items detected.", remediation="REWRITE_STEM", component="options")
            record("G03", "G", "FAIL", reason="Duplicate ordering items detected.", remediation="REWRITE_STEM", component="options")
        else:
            record("D03", "D", "PASS", reason="All ordering steps are distinct.")
            record("G03", "G", "PASS", reason="All ordering steps are distinct.")
    elif isinstance(question, TrueFalseQuestion):
        # Responses are the two boolean values, not a generated list of text choices.
        boolean_key = type(question.correct_boolean) is bool
        record("D01", "D", "PASS" if boolean_key else "FAIL",
               reason="TYPE-03 has two implicit choices (true and false)." if boolean_key else "Invalid boolean response.")
        for cid in ("D02", "G03"):
            record(cid, cid[0], "PASS" if boolean_key else "FAIL",
                   reason="One key in the boolean domain." if boolean_key else "Expected one boolean key.")
    elif isinstance(question, FillInTheBlankQuestion):
        answers = question.accepted_answers
        nonempty = bool(answers) and all(a.strip() for a in answers)
        in_bank = question.interaction_mode == "constructed_response" or (
            bool(question.word_bank) and set(answers).issubset(question.word_bank or []))
        record("D02", "D", "PASS" if nonempty else "FAIL",
               reason="Nonempty accepted responses." if nonempty else "Missing answer.")
        record("G03", "G", "PASS" if nonempty and in_bank else "FAIL",
               reason="Fill answer references resolved." if nonempty and in_bank else "Unresolved gap answer.")

    # A07: SymPy mathematical / numeric calculation check (CANONICAL ID A07 — NOT A06!)
    # An intentionally false distractor is not a calculation asserted by the answer.
    asserted = [question.explanation, str(getattr(question, "stimulus", "") or "")]
    if getattr(question, "correct_boolean", None) is not False:
        asserted.append(question.stem)
    asserted.extend(txt for _, txt, is_key in options if is_key)
    math_errors, unsupported = arithmetic_checks("\n".join(asserted))
    if math_errors:
        record(
            "A07",
            "A",
            "FAIL",
            reason="; ".join(math_errors),
            remediation="CORRECT_ANSWER",
            component="calculation",
        )
    elif unsupported:
        record("A07", "A", "UNKNOWN", reason="Unsupported arithmetic, assumptions or units need verification.")
    else:
        record("A07", "A", "PASS", reason="No arithmetic contradiction detected by SymPy.")

    # C08: Item independence — self-contained stem (no "theo đoạn văn trên" / unseen context leak)
    if _CONTEXT_LEAK_RE.search(question.stem):
        record(
            "C08",
            "C",
            "FAIL",
            reason="Stem references unseen source document/passage instead of standing independently.",
            remediation="REWRITE_STEM",
            component="stem",
        )
    else:
        record("C08", "C", "PASS", reason="Stem is self-contained without unseen passage reference.")

    # C05: Double negative check
    if _DOUBLE_NEGATIVE_RE.search(question.stem):
        record(
            "C05",
            "C",
            "FAIL",
            reason="Stem contains a confusing double negative.",
            remediation="REWRITE_STEM",
            component="stem",
        )
    else:
        record("C05", "C", "PASS", reason="No double negative in stem.")

    # D11: Absolute-word testwise cue check (True/False stem or choice distractors)
    abs_opt_hits = [oid for oid, txt, _ in options if _ABSOLUTE_CUE_RE.search(txt)]
    if (isinstance(question, TrueFalseQuestion) and _ABSOLUTE_CUE_RE.search(question.stem)) or len(abs_opt_hits) >= 2:
        record(
            "D11",
            "D",
            "FAIL",
            reason="Detected absolute cue words ('luôn luôn'/'always'/'never') enabling testwise guessing.",
            remediation="REWRITE_STEM" if isinstance(question, TrueFalseQuestion) else "REGENERATE_DISTRACTOR",
            component="stem" if isinstance(question, TrueFalseQuestion) else "options",
        )
    else:
        record("D11", "D", "PASS", reason="No inappropriate absolute cue words detected.")

    # D13 (AOTA/NOTA), D12 (Type-K), D09 (Option length bias), D15 (Option ordering)
    if options:
        # Only unambiguous bare numbers are ordered here. Other scales need semantic assessment.
        values = [text.strip() for _, text, _ in options]
        if all(re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value) for value in values):
            numbers = [Decimal(value) for value in values]
            ordered = numbers == sorted(numbers) or numbers == sorted(numbers, reverse=True)
            record(
                "D15", "D", "PASS" if ordered and question.shuffle_locked else "FAIL",
                reason=f"Numeric options, monotonic={ordered}, shuffle_locked={question.shuffle_locked}.",
                remediation="REGENERATE_DISTRACTOR", component="options",
            )
        aota_hits = [oid for oid, txt, _ in options if _AOTA_NOTA_RE.search(txt)]
        if aota_hits:
            record(
                "D13",
                "D",
                "FAIL",
                reason=f"Options {aota_hits} use forbidden All/None-of-the-above phrasing (Haladyna/NBME).",
                remediation="REGENERATE_DISTRACTOR",
                component="options",
            )
        else:
            record("D13", "D", "PASS", reason="No AOTA/NOTA options.")

        type_k_hits = [oid for oid, txt, _ in options if _TYPE_K_RE.match(txt.strip())]
        if type_k_hits:
            record(
                "D12",
                "D",
                "FAIL",
                reason=f"Options {type_k_hits} use discouraged complex Type-K combinations (Haladyna/NBME).",
                remediation="REGENERATE_DISTRACTOR",
                component="options",
            )
        else:
            record("D12", "D", "PASS", reason="No Type-K complex options.")

    # C02: Focused problem / Fill-in-the-blank must have clear blank marker
    if isinstance(question, FillInTheBlankQuestion):
        has_blank = bool(re.search(r"(?:_{2,}|\[\s*\]|\(\s*\.\.\.\s*\)|\{\s*\})", question.stem))
        if not has_blank:
            record(
                "C02",
                "C",
                "FAIL",
                reason="Fill-in-the-blank stem is missing a clear blank placeholder (e.g., '___').",
                remediation="REWRITE_STEM",
                component="stem",
            )
        else:
            record("C02", "C", "PASS", reason="Blank position clearly marked.")

    # F09: Rich media / LaTeX / code fence delimiter balance
    unbalanced_code = full_text.count("```") % 2 != 0
    unbalanced_math = full_text.count("$$") % 2 != 0
    if unbalanced_code or unbalanced_math:
        record("F09", "F", "FAIL", reason="Unbalanced code fence (```) or math delimiter ($$) breaks readability.", remediation="REWRITE_STEM", component="formatting")
    else:
        record("F09", "F", "PASS", reason="Math/code/table delimiters balanced and readable.")

    # E03: Bloom × QuestionType compatibility + Revised Bloom level-label consistency (FIX-16)
    _BLOOM_LABELS = {
        1: ("remember", "nhớ"),
        2: ("understand", "hiểu"),
        3: ("apply", "vận dụng", "áp dụng"),
        4: ("analyze", "analyse", "phân tích"),
        5: ("evaluate", "đánh giá"),
        6: ("create", "sáng tạo"),
    }
    bloom_label_mismatch = False
    reason_low = (question.bloom_evaluation_reason or "").lower()
    if reason_low:
        m_lbl = re.search(r"\b([1-6])\s*\(\s*([a-zA-ZÀ-ỹ\s]+)\s*\)", reason_low)
        if m_lbl:
            stated_lvl = int(m_lbl.group(1))
            stated_word = m_lbl.group(2).strip()
            expected_words = _BLOOM_LABELS.get(stated_lvl, ())
            if expected_words and not any(w in stated_word for w in expected_words):
                bloom_label_mismatch = True

    allowed_blooms = ALLOWED_BLOOM_BY_TYPE.get(question.question_type, ())
    bloom_ok = question.generated_bloom_level in allowed_blooms and not bloom_label_mismatch
    if not bloom_ok:
        detail = (
            f"Bloom level-label mismatch detected in rationale ({question.bloom_evaluation_reason!r})."
            if bloom_label_mismatch
            else f"Bloom level {question.generated_bloom_level} is not appropriate for {question.question_type} (allowed: {allowed_blooms})."
        )
        record(
            "E03",
            "E",
            "FAIL",
            reason=detail,
            remediation="ADJUST_BLOOM",
            component="bloom",
        )
    else:
        record("E03", "E", "PASS", reason="Bloom level and label align with Revised Bloom and question type.")

    # E02: Official CLO bloom_target check
    if official_clo is not None:
        clo_ok = official_clo.bloom_target_min <= question.generated_bloom_level <= official_clo.bloom_target_max
        if not clo_ok:
            record(
                "E02",
                "E",
                "FAIL",
                reason=f"Bloom level {question.generated_bloom_level} falls outside {official_clo.clo_code} target [{official_clo.bloom_target_min}..{official_clo.bloom_target_max}].",
                remediation="ADJUST_BLOOM",
                component="clo",
            )
        else:
            record("E02", "E", "PASS", reason="Bloom level aligns with Official CLO target.")

    # Presence, length, language heuristics and Bloom ranges cannot establish semantic quality.
    results = [r for r in results if r.verdict in {"FAIL", "UNKNOWN"} or r.criterion_id not in
               {"E02", "E03", "C02", "F09", "A07"}]
    return results, issues


def question_type_code_to_qqaf_name(qtype_code: str) -> str:
    return normalize_v3_question_type(qtype_code)


def infer_question_applicability_flags(
    question: QuestionV3,
    *,
    official_clo: OfficialCLO | None = None,
) -> dict[str, Any]:
    """Compute Applicability Matrix boolean flags from a QuestionV3 instance."""
    full_text = question.stem + " " + question.explanation + " " + str(getattr(question, "stimulus", "")) + " " + " ".join(v for _, v, _ in _extract_option_texts(question))
    has_formula = bool(_ARITH_EQ_RE.search(full_text) or any(sym in full_text for sym in ("=", "Δ", "∑", "$$", "^")))
    has_units = bool(re.search(r"\b(?:m/s|kg|mol|Pa|V|Hz|%|USD|VND|J/|kJ|km|ms|MB|GB)\b", full_text))
    has_rich = bool("```" in full_text or "|" in full_text or has_formula)
    fib_mode = question.interaction_mode if isinstance(question, FillInTheBlankQuestion) else None
    return {
        "has_source_document": bool(question.document_version_id),
        "official_clo_attached": official_clo is not None or bool(question.requested_clo_id),
        "has_blueprint_target": bool(question.blueprint_item_id),
        "question_has_formula_or_calculation": has_formula,
        "question_has_units_or_quantities": has_units,
        "question_has_rich_media": has_rich,
        "has_comparison_pool": False,
        "fill_blank_mode": fib_mode,
    }
