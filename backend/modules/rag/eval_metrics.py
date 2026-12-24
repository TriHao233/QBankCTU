"""Pure-Python V3 Retrieval & Grounded Answer-Probe Ablation Metrics (G03 / EXP-09).

Includes:
- Exact Recall@K, Precision@K, MRR, nDCG@K, Evidence Recall.
- Exact Wilson 95% confidence intervals on all proportion metrics (`wilson_ci_95`).
- Full EXP-09 7-branch summary metrics with strict denominators (all attempts, errors,
  timeouts, abstentions included; never dropping failed rows).
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
import time
import unicodedata
from typing import Any, Literal, Sequence

from pydantic import BaseModel, Field

from modules.rag.corrective import CorrectiveEvidenceRetriever
from modules.rag.hybrid_v3 import EvidenceReference, HybridRAGRetriever, RetrievalScope


@dataclass(frozen=True)
class LabeledRetrievalQuery:
    query_id: str
    query: str
    relevant_span_ids: list[str]
    scope: RetrievalScope


@dataclass(frozen=True)
class RetrievalAblationRow:
    mode: str
    queries: int
    recall_at_k: float
    precision_at_k: float
    mrr: float
    ndcg_at_k: float
    evidence_recall: float
    mean_latency_ms: float


def wilson_ci_95(successes: int, total: int, *, z: float = 1.959963984540054) -> dict[str, Any]:
    """Exact Wilson score 95% confidence interval for binomial proportions."""
    if total <= 0:
        return {
            "numerator": int(successes),
            "denominator": 0,
            "rate": None,
            "ci95_low": None,
            "ci95_high": None,
        }
    p = float(successes) / float(total)
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) / total) + (z2 / (4.0 * total * total)))
    return {
        "numerator": int(successes),
        "denominator": int(total),
        "rate": round(p, 4),
        "ci95_low": round(max(0.0, center - half), 4),
        "ci95_high": round(min(1.0, center + half), 4),
    }


def percentile(values: Sequence[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    idx = (len(ordered) - 1) * max(0.0, min(1.0, q))
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return round(ordered[lo], 4)
    frac = idx - lo
    return round(ordered[lo] * (1.0 - frac) + ordered[hi] * frac, 4)


def summarize_exp09_branch_metrics(records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Compute complete EXP-09 retrieval + grounded answer-probe metrics with exact denominators & Wilson 95% CIs."""
    total_all = len(records)
    answerable = [r for r in records if r.get("answerability") == "ANSWERABLE"]
    unanswerable = [r for r in records if r.get("answerability") == "UNANSWERABLE"]

    n_ans = len(answerable)
    n_unans = len(unanswerable)

    recall5_hits = sum(1 for r in answerable if r.get("retrieval_hit_at_5"))
    mrr_vals = [float(r.get("mrr", 0.0)) for r in answerable]
    ndcg_vals = [float(r.get("ndcg_at_5", 0.0)) for r in answerable]

    ans_acc_hits = sum(1 for r in answerable if r.get("grounded_answer_correct"))
    cite_acc_hits = sum(1 for r in answerable if r.get("citation_exact"))
    both_hits = sum(
        1
        for r in answerable
        if r.get("decision") == "ANSWER"
        and r.get("grounded_answer_correct")
        and r.get("citation_exact")
        and r.get("raw_schema_compliant")
    )
    useful_hits = sum(
        1
        for r in answerable
        if r.get("decision") == "ANSWER"
        and r.get("grounded_answer_correct")
        and r.get("raw_schema_compliant")
    )
    strict_abstain_hits = sum(
        1
        for r in unanswerable
        if r.get("decision") == "INSUFFICIENT_EVIDENCE"
        and r.get("raw_schema_compliant")
        and not r.get("fabricated_citations")
        and not r.get("answer_on_abstention_violation")
    )
    unsupported_answers = sum(
        1
        for r in unanswerable
        if r.get("decision") == "ANSWER" or r.get("answer_on_abstention_violation")
    )
    fabricated_citation_cases = sum(1 for r in records if bool(r.get("fabricated_citations")))
    answer_on_abstention_cases = sum(1 for r in records if bool(r.get("answer_on_abstention_violation")))
    schema_compliant_cases = sum(1 for r in records if r.get("raw_schema_compliant"))
    error_or_timeout_cases = sum(1 for r in records if bool(r.get("error")))

    latencies = [float(r.get("latency_sec", 0.0)) for r in records]
    rounds = [int(r.get("corrective_rounds", 1)) for r in records]

    return {
        "total_attempts": total_all,
        "answerable_denominator": n_ans,
        "unanswerable_denominator": n_unans,
        "retrieval_recall_at_5": wilson_ci_95(recall5_hits, n_ans),
        "retrieval_mrr": round(sum(mrr_vals) / max(n_ans, 1), 4),
        "retrieval_ndcg_at_5": round(sum(ndcg_vals) / max(n_ans, 1), 4),
        "grounded_answer_accuracy": wilson_ci_95(ans_acc_hits, n_ans),
        "citation_accuracy": wilson_ci_95(cite_acc_hits, n_ans),
        "grounded_answer_and_citation_accuracy": wilson_ci_95(both_hits, n_ans),
        "useful_answer_rate": wilson_ci_95(useful_hits, n_ans),
        "strict_abstention_rate": wilson_ci_95(strict_abstain_hits, n_unans),
        "schema_compliance_rate": wilson_ci_95(schema_compliant_cases, total_all),
        "fabricated_citation_cases": fabricated_citation_cases,
        "answer_on_abstention_cases": answer_on_abstention_cases,
        "fabricated_or_answer_on_abstention_total": fabricated_citation_cases + answer_on_abstention_cases,
        "unsupported_answers_on_unanswerable": unsupported_answers,
        "errors_or_timeouts": error_or_timeout_cases,
        "latency_sec_p50": percentile(latencies, 0.50),
        "latency_sec_p95": percentile(latencies, 0.95),
        "max_corrective_rounds_observed": max(rounds) if rounds else 0,
        "mean_corrective_rounds": round(sum(rounds) / max(len(rounds), 1), 3),
    }


def _evaluate_rank_list(
    retrieved_span_sets: list[set[str]], relevant: set[str], k: int
) -> tuple[float, float, float, float, float]:
    top = retrieved_span_sets[:k]
    if not relevant:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    hits = [1 if bool(spans & relevant) else 0 for spans in top]
    found_spans: set[str] = set()
    for spans in top:
        found_spans.update(spans & relevant)
    evidence_recall = len(found_spans) / len(relevant)
    recall = 1.0 if any(hits) else 0.0
    precision = sum(hits) / max(len(top), 1)
    rr = 0.0
    for idx, h in enumerate(hits, start=1):
        if h:
            rr = 1.0 / idx
            break
    dcg = sum(h / math.log2(idx + 1) for idx, h in enumerate(hits, start=1))
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0
    return recall, precision, rr, ndcg, evidence_recall


def run_retrieval_ablation(
    retriever: HybridRAGRetriever,
    queries: Sequence[LabeledRetrievalQuery],
    *,
    k: int = 3,
) -> list[RetrievalAblationRow]:
    modes = [
        "dense_only",
        "bm25_only",
        "hybrid_rrf",
        "hybrid_rerank",
        "hierarchical_hybrid",
        "hierarchical_hybrid_crag",
    ]
    crag = CorrectiveEvidenceRetriever(retriever, max_loops=2)
    rows: list[RetrievalAblationRow] = []

    for mode_name in modes:
        recalls, precs, mrrs, ndcgs, ev_recs, lats = [], [], [], [], [], []
        for q in queries:
            t0 = time.perf_counter()
            if mode_name == "hierarchical_hybrid_crag":
                crag_res = crag.retrieve_with_correction(q.query, scope=q.scope)
                ev_list = crag_res.evidences
            else:
                res = retriever.retrieve(q.query, scope=q.scope, mode=mode_name, top_k=k)  # type: ignore[arg-type]
                ev_list = res.evidences
            lats.append((time.perf_counter() - t0) * 1000.0)
            span_sets = [set(ev.source_span_ids) for ev in ev_list]
            rec, prec, rr, ndcg, ev_r = _evaluate_rank_list(span_sets, set(q.relevant_span_ids), k)
            recalls.append(rec)
            precs.append(prec)
            mrrs.append(rr)
            ndcgs.append(ndcg)
            ev_recs.append(ev_r)

        n = max(len(queries), 1)
        rows.append(
            RetrievalAblationRow(
                mode=mode_name,
                queries=len(queries),
                recall_at_k=round(sum(recalls) / n, 4),
                precision_at_k=round(sum(precs) / n, 4),
                mrr=round(sum(mrrs) / n, 4),
                ndcg_at_k=round(sum(ndcgs) / n, 4),
                evidence_recall=round(sum(ev_recs) / n, 4),
                mean_latency_ms=round(sum(lats) / n, 2),
            )
        )
    return rows


# ==============================================================================
# TYPED CLAIM-LEVEL GROUNDED ANSWER & CITATION EVALUATOR (P0-G03-01 / P0-G03-02)
# ==============================================================================

ClaimType = Literal[
    "RELATION_MAPPING",
    "FORMULA_EQUIVALENCE",
    "NUMERIC_WITH_UNIT",
    "INEQUALITY_OPERATOR",
    "NEGATION_POLARITY",
    "BOOLEAN_VALUE",
    "CONDITION_BOUND",
    "ENUM_COMPLETE_SET",
    "SEMANTIC_CONCEPT",
]
ClaimVerdict = Literal["SUPPORTED", "CONTRADICTED", "INCOMPLETE", "UNVERIFIABLE"]


class RelationPairSpec(BaseModel):
    subject_aliases: list[str] = Field(min_length=1)
    value_aliases: list[str] = Field(min_length=1)
    numeric_sign: int | None = None  # -1 for negative, +1 for positive


class TypedClaimSpec(BaseModel):
    """Typed reference claim for deterministic semantic + provenance verification (zero hardcoded query IDs)."""

    claim_id: str
    claim_type: ClaimType
    description: str = ""
    essential: bool = True
    # RELATION_MAPPING
    relation_pairs: list[RelationPairSpec] = Field(default_factory=list)
    # FORMULA_EQUIVALENCE
    expected_formula: str | None = None
    formula_variables: list[str] = Field(default_factory=list)
    # NUMERIC_WITH_UNIT
    expected_number: float | None = None
    numeric_sign: int | None = None
    unit_aliases: list[str] = Field(default_factory=list)
    forbidden_unit_aliases: list[str] = Field(default_factory=list)
    context_anchor_aliases: list[str] = Field(default_factory=list)
    rel_tol: float = 1e-4
    # INEQUALITY_OPERATOR
    target_aliases: list[str] = Field(default_factory=list)
    expected_operator: Literal["GT", "GE", "LT", "LE", "EQ", "NE"] | None = None
    expected_rhs_number: float | None = None
    expected_rhs_aliases: list[str] = Field(default_factory=list)
    # NEGATION_POLARITY / BOOLEAN_VALUE
    condition_aliases: list[str] = Field(default_factory=list)
    predicate_aliases: list[str] = Field(default_factory=list)
    expected_boolean: bool | None = None
    expected_negated: bool | None = None
    # CONDITION_BOUND
    consequence_aliases: list[str] = Field(default_factory=list)
    forbidden_condition_aliases: list[str] = Field(default_factory=list)
    # ENUM_COMPLETE_SET / SEMANTIC_CONCEPT
    required_items: list[list[str]] = Field(default_factory=list)
    forbidden_contradictions: list[str] = Field(default_factory=list)
    # Per-claim citation provenance groups (every inner group must have >=1 verified span cited)
    required_span_groups: list[list[str]] = Field(default_factory=list)
    reviewer_origin: str = "DETERMINISTIC_TYPED_CLAIM_VERIFIER"


class ClaimEvaluationResult(BaseModel):
    claim_id: str
    claim_type: ClaimType
    essential: bool = True
    verdict: ClaimVerdict
    reason: str
    reviewer_origin: str = "DETERMINISTIC_TYPED_CLAIM_VERIFIER"
    details: dict[str, Any] = Field(default_factory=dict)


class ClaimCitationResult(BaseModel):
    claim_id: str
    citation_supported: bool
    matched_handles: list[str] = Field(default_factory=list)
    matched_span_ids: list[str] = Field(default_factory=list)
    verification_basis: str
    reason: str


class AnswerClaimAdjudication(BaseModel):
    grounded_answer_correct: bool
    citation_exact: bool
    overall_answer_verdict: ClaimVerdict
    supported_claims: int
    contradicted_claims: int
    incomplete_claims: int
    unverifiable_claims: int
    total_essential_claims: int
    claim_results: list[ClaimEvaluationResult] = Field(default_factory=list)
    claim_to_evidence_map: list[ClaimCitationResult] = Field(default_factory=list)
    uncited_claim_ids: list[str] = Field(default_factory=list)
    citation_granularity: Literal["SNIPPET_BOUND", "EVIDENCE_HANDLE_FALLBACK"] = "EVIDENCE_HANDLE_FALLBACK"
    adjudication_origin: str = "DETERMINISTIC_TYPED_CLAIM_VERIFIER"


_CLAUSE_SPLIT_RE = re.compile(r"[;\n\.]+")
_SUBCLAUSE_SPLIT_RE = re.compile(r"[,;\n\.]+|\b(?:còn|trong khi|ngược lại|whereas|while|and)\b", re.IGNORECASE)
# NOTE: Do NOT map en-dash '–' or em-dash '—' to '-' here! Year/numeric ranges like '1981–2010' or '10–20%'
# must stay distinguishable from unary minus signs ('-1', '−5'). True math minus U+2212 ('−') maps to '-'.
_SUPERSCRIPT_MAP = str.maketrans({"²": "^2", "³": "^3", "¹": "^1", "⁰": "^0", "·": "*", "×": "*", "−": "-", "≥": ">=", "≤": "<=", "≠": "!="})
_OP_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "GE": [
        re.compile(
            r"(?:>=|≥|\bít\s+nhất\b|\btối\s+thiểu\b|\blớn\s+hơn\s+hoặc\s+bằng\b|\bkhông\s+nhỏ\s+hơn\b|"
            r"\bkhông\s+ít\s+hơn\b|\bat\s+least\b|\bgreater\s+than\s+or\s+equal\b|\bno\s+less\s+than\b)",
            re.IGNORECASE,
        ),
    ],
    "LE": [
        re.compile(
            r"(?:<=|≤|\btối\s+đa\b|\bnhỏ\s+hơn\s+hoặc\s+bằng\b|\bít\s+hơn\s+hoặc\s+bằng\b|"
            r"\bkhông\s+lớn\s+hơn\b|\bkhông\s+quá\b|\bkhông\s+vượt\s+quá\b|\bat\s+most\b|"
            r"\bless\s+than\s+or\s+equal\b|\bno\s+more\s+than\b|\bnot\s+exceeding\b)",
            re.IGNORECASE,
        ),
    ],
    "GT": [
        re.compile(
            r"(?:(?<!=)(?<![<>])>(?!=)|(?<!không\s)\bnhiều\s+hơn\b(?!\s+hoặc\s+bằng)|"
            r"(?<!không\s)\blớn\s+hơn\b(?!\s+hoặc\s+bằng)|(?<!không\s)\bvượt\s+quá\b|"
            r"(?<!không\s)\btrên\b|(?<!lớn\s)(?<!nhỏ\s)(?<!ít\s)(?<!nhiều\s)(?<!không\s)\bhơn\b(?!\s+hoặc\s+bằng)|"
            r"\bmore\s+than\b|\bgreater\s+than\b(?!\s+or\s+equal)|\bstrictly\s+greater\b|\bover\b)",
            re.IGNORECASE,
        ),
    ],
    "LT": [
        re.compile(
            r"(?:(?<!=)(?<![<>])<(?!=)|(?<!không\s)\bít\s+hơn\b(?!\s+hoặc\s+bằng)|"
            r"(?<!không\s)\bnhỏ\s+hơn\b(?!\s+hoặc\s+bằng)|\bdưới\b|\bless\s+than\b(?!\s+or\s+equal)|"
            r"\bfewer\s+than\b|\bstrictly\s+less\b|\bunder\b|\bbelow\b)",
            re.IGNORECASE,
        ),
    ],
    "NE": [
        re.compile(r"(?:!=|≠|\bkhác\b|\bnot\s+equal\b)", re.IGNORECASE),
    ],
    "EQ": [
        re.compile(r"(?:==|(?<![<>!=])=(?![=<>])|\bbằng\b|\bequals?\b)", re.IGNORECASE),
    ],
}
_OP_OPPOSITES: dict[str, set[str]] = {
    "GT": {"LT", "LE"},
    "GE": {"LT"},
    "LT": {"GT", "GE"},
    "LE": {"GT"},
    "EQ": {"NE", "GT", "LT"},
    "NE": {"EQ"},
}
_TRUE_TOKEN_RE = re.compile(r"(?:\btrue\b|\bđúng\b|\btrả\s+về\s+1\b|\breturn\s+1\b|\bgiá\s+trị\s+1\b)", re.IGNORECASE)
_FALSE_TOKEN_RE = re.compile(r"(?:\bfalse\b|\bsai\b|\btrả\s+về\s+0\b|\breturn\s+0\b|\bgiá\s+trị\s+0\b)", re.IGNORECASE)
_NEGATION_RE = re.compile(r"(?:\bkhông\b|\bchưa\b|\bkhác\b|\bngoại\s+trừ\b|\btrừ\s+khi\b|\bnot\b|\bnever\b|\bno\b|\bwithout\b|!=|≠)", re.IGNORECASE)
_LOCAL_NEGATION_PREFIX_RE = re.compile(
    r"(?:\bkhông\s+phải(?:\s+là)?|\bkhông\s+hề|\bchẳng\s+phải(?:\s+là)?|\bchẳng|\bkhông\s+thể|"
    r"\bkhông\s+trả\s+về|\bkhông\s+được|\bkhông\s+còn|\bkhông|\bchưa|\bnot\s+strictly|\bnot|\bnever|"
    r"\bisn't|\bis\s+not|\bcannot|\bcan't|\bdoesn't|\bdoes\s+not|\bdo\s+not|!=|≠|\bkhác)"
    r"(?:\s+(?:là|bằng|trả\s+về|mang\s+giá\s+trị|có\s+giá\s+trị))?\s*$",
    re.IGNORECASE,
)
_CONTRAST_PREFIX_RE = re.compile(
    r"^\s*(?:mà(?:\s+là)?|nhưng(?:\s+thực\s+ra|\s+mà)?|tuy\s+nhiên|ngược\s+lại|thay\s+vào\s+đó|but|rather|instead|however)\b",
    re.IGNORECASE,
)
_CONJUNCTION_SPLIT_RE = re.compile(r"\b(?:còn|trong khi|ngược lại|whereas|while|and)\b", re.IGNORECASE)


def _is_preceded_by_negation_phrase(text: str, start_idx: int) -> bool:
    """Detect negation immediately preceding a token/operator/formula within the same clause."""
    if start_idx <= 0:
        return False
    window = text[max(0, start_idx - 36) : start_idx]
    # Trim across hard clause boundaries so earlier unrelated clauses do not leak negation
    for sep in (";", "\n", ".", "?", "!"):
        if sep in window:
            window = window.rsplit(sep, 1)[-1]
    return bool(_LOCAL_NEGATION_PREFIX_RE.search(window))


def _norm_text(s: str) -> str:
    txt = unicodedata.normalize("NFC", s or "").translate(_SUPERSCRIPT_MAP)
    # Normalize common Markdown bold/code wrappers and LaTeX fractions/exponents on the comparison copy ONLY
    txt = txt.replace("**", "").replace("$", "")

    def _fmt_frac(m: re.Match[str]) -> str:
        num = m.group(1).strip()
        den = m.group(2).strip()
        num_s = num if re.fullmatch(r"[A-Za-z0-9_]+", num) else f"({num})"
        den_s = den if re.fullmatch(r"[A-Za-z0-9_]+", den) else f"({den})"
        return f"{num_s}/{den_s}"

    txt = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", _fmt_frac, txt)
    txt = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", txt)
    txt = txt.replace(r"\to", "->").replace(r"\infty", "∞").replace(r"\dots", "...")
    return re.sub(r"\s+", " ", txt).strip()


def _is_preceded_by_unary_minus(text: str, pos: int) -> bool:
    """Distinguish unary negative sign ('-1', '−5', '= -2') from range dashes ('1981–2010', '10-20%')."""
    if pos <= 0:
        return False
    ch = text[pos - 1]
    if ch in ("–", "—"):
        return False
    if ch in ("-", "−"):
        j = pos - 2
        while j >= 0 and text[j].isspace():
            j -= 1
        # Range dash between two digits/numbers (e.g. '1981-2010', '10 - 20'): right operand is NOT negative
        if j >= 0 and text[j].isdigit():
            return False
        return True
    return False


def _split_sentences_aware(text: str) -> list[str]:
    """Decimal-aware and bracket-aware sentence splitter (splits on ';', '\\n', and non-decimal sentence '.')."""
    out: list[str] = []
    buf: list[str] = []
    depth = 0
    n = len(text)
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif depth == 0 and ch in ";\n":
            seg = "".join(buf).strip()
            if seg:
                out.append(seg)
            buf = []
        elif depth == 0 and ch == ".":
            prev_ch = text[i - 1] if i > 0 else ""
            next_ch = text[i + 1] if i + 1 < n else ""
            # Never split decimals (0.03, 5.24, 1.386) or filenames/expressions (final_dataset.csv, d(x.y))
            is_decimal_or_ident = (prev_ch.isdigit() and next_ch.isdigit()) or (
                (prev_ch.isalnum() or prev_ch == "_") and (next_ch.isalnum() or next_ch == "_")
            )
            if is_decimal_or_ident:
                buf.append(ch)
            elif next_ch == "" or next_ch.isspace():
                seg = "".join(buf).strip()
                if seg:
                    out.append(seg)
                buf = []
            else:
                buf.append(ch)
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def _split_subclauses_aware(text: str) -> list[str]:
    """Decimal-aware and bracket-aware subclause splitter (preserves decimals 0.03/3,33 and nested f(x, y))."""
    out: list[str] = []
    for sent in _split_sentences_aware(text):
        buf: list[str] = []
        depth = 0
        n = len(sent)
        comma_parts: list[str] = []
        for i, ch in enumerate(sent):
            if ch in "([{":
                depth += 1
                buf.append(ch)
            elif ch in ")]}":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif depth == 0 and ch == ",":
                prev_ch = sent[i - 1] if i > 0 else ""
                next_ch = sent[i + 1] if i + 1 < n else ""
                # Preserve Vietnamese decimal comma (e.g. '3,33', '0,03')
                if prev_ch.isdigit() and next_ch.isdigit():
                    buf.append(ch)
                else:
                    seg = "".join(buf).strip()
                    if seg:
                        comma_parts.append(seg)
                    buf = []
            else:
                buf.append(ch)
        tail = "".join(buf).strip()
        if tail:
            comma_parts.append(tail)
        for part in comma_parts:
            # Split outside-bracket contrast conjunctions only when part has balanced brackets
            if "(" not in part and "[" not in part:
                for sub in _CONJUNCTION_SPLIT_RE.split(part):
                    s = sub.strip()
                    if s:
                        out.append(s)
            else:
                out.append(part)
    return out


def _extract_signed_numbers(text: str, *, allow_thousands_dot: bool = False) -> list[float]:
    """Extract numeric values distinguishing unary minus ('-1', '−5') from range dashes ('1981–2010', '10-20%'),
    supporting decimal dot ('5.24'), decimal comma ('3,33'), and attached units ('5MB', '125cm', '70%')."""
    vals: list[float] = []
    for m in re.finditer(r"(?<![A-Za-z0-9_.,])\d+(?:[.,]\d+)?(?![0-9_])", text):
        raw = m.group(0)
        is_neg = _is_preceded_by_unary_minus(text, m.start())
        if allow_thousands_dot and re.fullmatch(r"\d{1,3}\.\d{3}", raw) and not raw.startswith("0."):
            v = float(raw.replace(".", ""))
            vals.append(-v if is_neg else v)
        v_dec = float(raw.replace(",", "."))
        vals.append(-v_dec if is_neg else v_dec)
    return vals


def _alias_in_text(text_low: str, alias: str) -> bool:
    a = _norm_text(alias).casefold()
    if not a:
        return False
    # For numeric tokens (including negative '-1' and decimals '0.03' / '3,33'), check sign & range safely
    if re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", a):
        neg = a.startswith("-")
        unsigned = a.lstrip("+-")
        if "." in unsigned or "," in unsigned:
            ip, fp = re.split(r"[.,]", unsigned, maxsplit=1)
            num_pat = rf"(?<![\d.,]){re.escape(ip)}[.,]{re.escape(fp)}(?!\d)"
        else:
            # Never match integer '1' inside decimal '0.1' or '0' inside '0.03'
            num_pat = rf"(?<![\d.,]){re.escape(unsigned)}(?!\d)(?![.,]\d)"
        for m in re.finditer(num_pat, text_low):
            has_unary_neg = _is_preceded_by_unary_minus(text_low, m.start())
            if neg and has_unary_neg:
                return True
            if (not neg) and (not has_unary_neg):
                return True
        return False
    if len(a) <= 2 and a.isalpha():
        # Allow unit suffixes attached directly to digits ('5MB', '125cm', '10ms') while blocking mid-word substrings
        return bool(re.search(rf"(?<![A-Za-zÀ-ỹ_]){re.escape(a)}(?![A-Za-zÀ-ỹ_])", text_low))
    # Boundary-aware comparison for math formulas like O(n log n), c*f(n), n/2, 3n^2
    # Preserves word spaces in text_low while allowing flexible whitespace around math operators,
    # and blocks matching a sub-expression inside a scaled/prefixed expression (e.g. 'c*f(n)' inside '999*c*f(n)')!
    # Exclude URLs/paths (e.g. 'github.com/org/repo') where '/' is a URL separator, not math division.
    is_url_like = ("://" in a) or bool(re.search(r"\.[a-z]{2,4}/", a))
    if (not is_url_like) and any(ch in a for ch in ("(", ")", "*", "^", "/", "=", "<", ">")):
        tokens = re.findall(r"[A-Za-z0-9_À-ỹ.]+|[^\sA-Za-z0-9_À-ỹ.]", a)
        if tokens:
            parts: list[str] = []
            for idx_t, tk in enumerate(tokens):
                if idx_t > 0:
                    prev_tk = tokens[idx_t - 1]
                    # Between two word/digit tokens (e.g. 'log' and 'n' in 'O(log n)'), allow 0+ spaces
                    parts.append(r"\s*")
                parts.append(re.escape(tk))
            pat_f = rf"(?<![A-Za-z0-9_*^/À-ỹ]){''.join(parts)}(?![A-Za-z0-9_^À-ỹ])"
            return bool(re.search(pat_f, text_low))
    if a in text_low:
        return True
    return False


def _any_alias_in_text(text_low: str, aliases: Sequence[str]) -> bool:
    return any(_alias_in_text(text_low, a) for a in aliases)


def _find_alias_positions(text_low: str, aliases: Sequence[str]) -> list[int]:
    positions: list[int] = []
    for raw_a in aliases:
        a = _norm_text(raw_a).casefold()
        if not a:
            continue
        if re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", a):
            neg = a.startswith("-")
            unsigned = a.lstrip("+-")
            if "." in unsigned or "," in unsigned:
                ip, fp = re.split(r"[.,]", unsigned, maxsplit=1)
                pat = rf"(?<![\d.,]){re.escape(ip)}[.,]{re.escape(fp)}(?!\d)"
            else:
                pat = rf"(?<![\d.,]){re.escape(unsigned)}(?!\d)(?![.,]\d)"
            for m in re.finditer(pat, text_low):
                has_unary_neg = _is_preceded_by_unary_minus(text_low, m.start())
                if neg == has_unary_neg:
                    positions.append(m.start() - 1 if neg else m.start())
        elif len(a) <= 2 and a.isalpha():
            for m in re.finditer(rf"(?<![A-Za-zÀ-ỹ_]){re.escape(a)}(?![A-Za-zÀ-ỹ_])", text_low):
                positions.append(m.start())
        else:
            start = 0
            while True:
                idx = text_low.find(a, start)
                if idx < 0:
                    break
                positions.append(idx)
                start = idx + len(a)
    return sorted(set(positions))


def _split_formula_relation(expr_str: str) -> tuple[str, str | None, str | None]:
    s = _norm_text(expr_str)
    for op in (">=", "<=", "!=", "==", ">", "<", "="):
        if op in s:
            lhs, rhs = s.split(op, 1)
            return lhs.strip(), op, rhs.strip()
    return s.strip(), None, None


_BUILTIN_MATH_FUNCS = frozenset({"log", "ln", "sqrt", "abs", "max", "min", "exp", "sin", "cos"})


def _extract_formula_function_names(expr: str) -> set[str]:
    names: set[str] = set()
    for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9_]*)\s*\(", _norm_text(expr)):
        fn = m.group(1)
        if fn.casefold() not in _BUILTIN_MATH_FUNCS:
            names.add(fn)
    return names


def _safe_parse_sympy(
    expr: str,
    allowed_vars: Sequence[str],
    *,
    func_names: Sequence[str] = (),
) -> Any:
    """Parse algebraic expression using SymPy with restricted symbol/function namespace (ZERO arbitrary eval)."""
    import sympy as sp
    from sympy.parsing.sympy_parser import (
        convert_xor,
        implicit_multiplication_application,
        parse_expr,
        standard_transformations,
    )

    cleaned = _norm_text(expr)
    # Normalize LaTeX/underscore subscripts like n_0 -> n0 when matching an allowed variable name
    allowed_var_set = {v.strip() for v in allowed_vars if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", v.strip())}
    cleaned = re.sub(
        r"\b([A-Za-z]+)_(\d+)\b",
        lambda m: f"{m.group(1)}{m.group(2)}" if f"{m.group(1)}{m.group(2)}" in allowed_var_set else m.group(0),
        cleaned,
    )
    # Normalize log_2(x) / log2(x) -> log(x, 2)
    cleaned = re.sub(r"\blog_?2\s*\(([^)]+)\)", r"log(\1, 2)", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\blog_?(\w+)\s*\(([^)]+)\)", r"log(\2, \1)", cleaned, flags=re.IGNORECASE)

    fn_set = {f.strip() for f in func_names if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", f.strip())}
    fn_set.update(_extract_formula_function_names(cleaned))

    # Separate implicit scalar*function juxtaposition like Cf(n) -> C*f(n) when C is a known var and f is a known func
    for fn in sorted(fn_set, key=len, reverse=True):
        for var in sorted(allowed_var_set - fn_set, key=len, reverse=True):
            if len(var) == 1 and var.isalpha():
                cleaned = re.sub(rf"\b{re.escape(var)}{re.escape(fn)}\s*\(", f"{var}*{fn}(", cleaned)

    local_dict: dict[str, Any] = {
        "Integer": sp.Integer,
        "Float": sp.Float,
        "Rational": sp.Rational,
        "Symbol": sp.Symbol,
        "Function": sp.Function,
        "log": sp.log,
        "ln": sp.log,
        "sqrt": sp.sqrt,
        "abs": sp.Abs,
    }
    for fn in fn_set:
        local_dict[fn] = sp.Function(fn)
    # Register explicitly allowed variable names and single-letter symbols ONLY (never override registered functions)
    for vn in allowed_var_set:
        if vn not in local_dict:
            local_dict[vn] = sp.Symbol(vn, real=True)
    for tok in set(re.findall(r"\b[A-Za-z]\b", cleaned)):
        if tok not in local_dict:
            local_dict[tok] = sp.Symbol(tok, real=True)

    transforms = standard_transformations + (implicit_multiplication_application, convert_xor)
    return parse_expr(cleaned, local_dict=local_dict, global_dict={"__builtins__": {}}, transformations=transforms)


def _formula_signature(expr_obj: Any) -> set[str]:
    import sympy as sp

    sig = {str(s) for s in expr_obj.free_symbols}
    for fn in expr_obj.atoms(sp.Function):
        fn_name = type(fn).__name__
        if fn_name.casefold() not in _BUILTIN_MATH_FUNCS:
            sig.add(f"fn:{fn_name}")
    return sig


def check_formula_equivalence_safe(
    candidate_formula: str,
    expected_formula: str,
    *,
    expected_variables: Sequence[str] = (),
) -> tuple[ClaimVerdict, str]:
    """Safely verify algebraic / inequality equivalence via SymPy (catches wrong variable, function, scalar, exponent, sign, operator)."""
    import sympy as sp

    e_lhs_s, e_op, e_rhs_s = _split_formula_relation(expected_formula)
    c_lhs_s, c_op, c_rhs_s = _split_formula_relation(candidate_formula)
    exp_funcs = sorted(_extract_formula_function_names(expected_formula))
    all_vars = list(expected_variables) or sorted(set(re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", expected_formula)))

    if e_op is not None and c_op is None:
        return "INCOMPLETE", f"Candidate expression missing relational operator {e_op!r}."
    if e_op is None and c_op is not None:
        return "CONTRADICTED", f"Unexpected relational operator {c_op!r} for non-relational formula."

    try:
        e_lhs = _safe_parse_sympy(e_lhs_s, all_vars, func_names=exp_funcs)
        e_rhs = _safe_parse_sympy(e_rhs_s, all_vars, func_names=exp_funcs) if e_rhs_s is not None else None
        c_lhs = _safe_parse_sympy(c_lhs_s, all_vars, func_names=exp_funcs)
        c_rhs = _safe_parse_sympy(c_rhs_s, all_vars, func_names=exp_funcs) if c_rhs_s is not None else None
    except Exception as exc:
        return "UNVERIFIABLE", f"SYMPY_PARSE_FAILED:{type(exc).__name__}"

    # Verify exact variable + user-function signature (catches k*2^i >= n vs k*h^i >= n, T(n)<=C*g(n) vs C*f(n))
    exp_syms = _formula_signature(e_lhs) | (_formula_signature(e_rhs) if e_rhs is not None else set())
    cand_syms = _formula_signature(c_lhs) | (_formula_signature(c_rhs) if c_rhs is not None else set())
    if exp_syms != cand_syms:
        return "CONTRADICTED", f"WRONG_VARIABLE_SET: expected={sorted(exp_syms)}, got={sorted(cand_syms)}"

    def _same_expr(a: Any, b: Any) -> bool:
        try:
            diff = sp.simplify(a - b)
            if diff == 0:
                return True
            return bool(sp.simplify(sp.expand(a) - sp.expand(b)) == 0)
        except Exception:
            return False

    if e_op is None:
        if _same_expr(c_lhs, e_lhs):
            return "SUPPORTED", "EXACT_SYMPY_EQUIVALENCE"
        return "CONTRADICTED", f"EXPRESSION_NOT_EQUIVALENT: expected={expected_formula!r}, got={candidate_formula!r}"

    # Normalize canonical relation direction: flip (A >= B) <-> (B <= A)
    flip_map = {">=": "<=", "<=": ">=", ">": "<", "<": ">", "=": "=", "==": "==", "!=": "!="}
    norm_e_op = "==" if e_op == "=" else e_op
    norm_c_op = "==" if c_op == "=" else c_op

    # Direct orientation: c_lhs - c_rhs == e_lhs - e_rhs (up to positive scalar)
    if norm_c_op == norm_e_op:
        if _same_expr(c_lhs - c_rhs, e_lhs - e_rhs):
            return "SUPPORTED", "EXACT_SYMPY_RELATION_EQUIVALENCE"
        # Also allow symmetric equality (A == B) == (B == A)
        if norm_e_op == "==" and _same_expr(c_lhs - c_rhs, e_rhs - e_lhs):
            return "SUPPORTED", "EXACT_SYMPY_EQUALITY_EQUIVALENCE"
        return "CONTRADICTED", f"FORMULA_MISMATCH_SAME_OP: expected={expected_formula!r}, got={candidate_formula!r}"

    if flip_map.get(norm_c_op) == norm_e_op:
        if _same_expr(c_rhs - c_lhs, e_lhs - e_rhs):
            return "SUPPORTED", "EXACT_SYMPY_REVERSED_RELATION_EQUIVALENCE"
        return "CONTRADICTED", f"OPERATOR_OR_SIDE_REVERSAL: expected={expected_formula!r}, got={candidate_formula!r}"

    return "CONTRADICTED", f"OPERATOR_MISMATCH: expected={norm_e_op}, got={norm_c_op}"


def _balance_outer_parens(expr: str) -> str:
    """Safely strip wrapping or unbalanced outer parentheses without dropping inner nested brackets."""
    s = expr.strip()
    # Iteratively unwrap full outer '( ... )' when balanced
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        wraps_all = True
        for i, ch in enumerate(s):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and i < len(s) - 1:
                    wraps_all = False
                    break
        if wraps_all and depth == 0:
            s = s[1:-1].strip()
        else:
            break
    # Trim strictly unmatched outer '(' or ')' left from surrounding prose
    while s.startswith("(") and s.count("(") > s.count(")"):
        s = s[1:].strip()
    while s.endswith(")") and s.count(")") > s.count("("):
        s = s[:-1].strip()
    return s


def _extract_candidate_formulas(text: str, has_relation: bool) -> list[tuple[str, int]]:
    """Return list of `(candidate_formula, char_start_in_norm)` tuples using full Unicode word boundaries."""
    norm = _norm_text(text).replace("`", "").replace("–", "-")
    if has_relation:
        op_re = re.compile(r">=|<=|!=|==|>|<|=")
        cands: list[tuple[str, int]] = []
        prose_stop = {
            "la", "là", "khi", "với", "bằng", "cho", "có", "is", "are", "when", "with",
            "that", "to", "of", "the", "và", "hoặc", "hay", "thì", "sao", "như", "sau",
            "từ", "để", "nên", "vì", "do", "ta", "nếu", "mà", "thỏa", "mãn", "trong", "đó",
            "kiện", "điều", "vòng", "lặp", "while", "if", "for", "forall", "mọi", "tồn",
            "tại", "hằng", "số", "dương", "thực", "nguyên", "không", "phải", "not", "never",
            "về", "đạt",
        }
        math_tok_re = re.compile(r"^[A-Za-z0-9_\(\)\^\*\+\-/\.]+$")
        for m in op_re.finditer(norm):
            op = m.group(0)
            op_start, op_end = m.start(), m.end()
            # Scan backwards/forwards up to 60 chars, stopping at hard delimiters or other relational operators
            left_win_start = max(0, op_start - 60)
            left_slice = norm[left_win_start:op_start]
            for sep in (";", "\n", ",", "=", "<", ">"):
                if sep in left_slice:
                    cut = left_slice.rfind(sep) + 1
                    left_win_start += cut
                    left_slice = left_slice[cut:]
            right_win_end = min(len(norm), op_end + 60)
            right_slice = norm[op_end:right_win_end]
            for sep in (";", "\n", ",", "=", "<", ">"):
                if sep in right_slice:
                    right_slice = right_slice[: right_slice.find(sep)]

            # Tokenize left/right with exact character positions (preserving full Vietnamese words so 'và'/'nếu'/'với' never split!)
            left_tokens = [(tm.group(0), left_win_start + tm.start()) for tm in re.finditer(r"\S+", left_slice)]
            right_tokens = [(tm.group(0), op_end + tm.start()) for tm in re.finditer(r"\S+", right_slice)]

            kept_l: list[tuple[str, int]] = []
            for tk, tk_pos in reversed(left_tokens):
                tk_clean = tk.lstrip(".,;:")
                if tk_clean and math_tok_re.match(tk_clean) and (len(tk_clean) <= 18 or any(c in tk_clean for c in "*^/()+-")):
                    if tk_clean.strip("()").casefold() in prose_stop:
                        break
                    kept_l.append((tk_clean, tk_pos))
                    if tk_clean != tk:
                        break
                else:
                    break

            kept_r: list[str] = []
            for tk, _tk_pos in right_tokens:
                tk_clean = tk.rstrip(".,;:")
                if tk_clean and math_tok_re.match(tk_clean) and tk_clean.strip("()").casefold() not in prose_stop:
                    kept_r.append(tk_clean)
                    if tk_clean != tk:
                        break
                else:
                    break

            if kept_l and kept_r:
                lhs_str = " ".join(t for t, _ in reversed(kept_l))
                rhs_str = " ".join(kept_r)
                raw_cand = f"{lhs_str} {op} {rhs_str}"
                balanced = _balance_outer_parens(raw_cand)
                if balanced:
                    cands.append((balanced, kept_l[-1][1]))
        return cands
    # Non-relational expressions like O(n log n) or k*h^i
    pat2 = re.compile(r"([A-Za-z0-9_\(\)]+(?:\s*[\*\^\+\-/]\s*[A-Za-z0-9_\(\)]+)+)")
    return [(_balance_outer_parens(m.group(1).strip()), m.start()) for m in pat2.finditer(norm)]


def evaluate_single_typed_claim(answer_text: str, spec: TypedClaimSpec) -> ClaimEvaluationResult:
    """Deterministically evaluate a single TypedClaimSpec against answer_text (NEVER converts UNVERIFIABLE to PASS)."""
    norm = _norm_text(answer_text)
    low = norm.casefold()

    # Global forbidden contradictions check (when explicit contradiction patterns are declared)
    for forb in spec.forbidden_contradictions:
        if forb and re.search(forb, norm, flags=re.IGNORECASE):
            return ClaimEvaluationResult(
                claim_id=spec.claim_id,
                claim_type=spec.claim_type,
                essential=spec.essential,
                verdict="CONTRADICTED",
                reason=f"FORBIDDEN_CONTRADICTION_MATCHED:{forb}",
                reviewer_origin=spec.reviewer_origin,
            )

    if spec.claim_type == "RELATION_MAPPING":
        if not spec.relation_pairs:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="UNVERIFIABLE", reason="NO_RELATION_PAIRS_DEFINED", reviewer_origin=spec.reviewer_origin,
            )
        clauses = [c.casefold() for c in _split_subclauses_aware(norm)]
        sent_clauses_low = [c.casefold() for c in _split_sentences_aware(norm)]
        # Check each subject -> expected value binding AND check for swapped sibling values!
        missing_subjects: list[str] = []
        swapped_details: list[str] = []
        unmatched_values: list[str] = []

        def _check_pair_in_clauses(
            cl_list: list[str], idx_p: int, pair_obj: RelationPairSpec, sib_vals: list[str]
        ) -> tuple[bool, bool]:
            b_own = False
            b_sib = False
            for cl in cl_list:
                if not _any_alias_in_text(cl, pair_obj.subject_aliases):
                    continue
                other_subjs_in_cl = any(
                    _any_alias_in_text(cl, other.subject_aliases)
                    for j, other in enumerate(spec.relation_pairs)
                    if j != idx_p
                )
                has_own_val = _any_alias_in_text(cl, pair_obj.value_aliases)
                has_sib_val = _any_alias_in_text(cl, sib_vals) if sib_vals else False
                if not other_subjs_in_cl:
                    if has_own_val and not has_sib_val:
                        b_own = True
                    elif has_sib_val and not has_own_val:
                        b_sib = True
                else:
                    s_pos = _find_alias_positions(cl, pair_obj.subject_aliases)
                    o_pos = _find_alias_positions(cl, pair_obj.value_aliases)
                    sib_pos = _find_alias_positions(cl, sib_vals) if sib_vals else []
                    if s_pos:
                        best_own_d = min((p - sp if p >= sp else (sp - p) + 1000) for sp in s_pos for p in o_pos) if o_pos else 10**9
                        best_sib_d = min((p - sp if p >= sp else (sp - p) + 1000) for sp in s_pos for p in sib_pos) if sib_pos else 10**9
                        if best_own_d < best_sib_d and best_own_d < 120:
                            b_own = True
                        elif best_sib_d < best_own_d and best_sib_d < 120:
                            b_sib = True
            return b_own, b_sib

        for idx, pair in enumerate(spec.relation_pairs):
            if not _any_alias_in_text(low, pair.subject_aliases):
                missing_subjects.append(pair.subject_aliases[0])
                continue
            sibling_values = [
                v for j, other in enumerate(spec.relation_pairs) if j != idx for v in other.value_aliases
            ]
            # First check fine subclause binding; if neither own nor sibling value appeared in the subclause
            # (e.g. 'Khi nối tiếp, độ phức tạp là O(max(f1(n), f2(n))); khi lồng nhau, ...'), fall back to sentence level!
            bound_own, bound_sibling = _check_pair_in_clauses(clauses, idx, pair, sibling_values)
            if not bound_own and not bound_sibling:
                bound_own, bound_sibling = _check_pair_in_clauses(sent_clauses_low, idx, pair, sibling_values)

            if bound_sibling and not bound_own:
                swapped_details.append(f"{pair.subject_aliases[0]}_BOUND_TO_SIBLING_VALUE")
            elif not bound_own:
                # Check sign inversion explicitly when numeric_sign is set
                if pair.numeric_sign == -1:
                    pos_vals = [v.lstrip("-") for v in pair.value_aliases if v.strip().startswith("-")]
                    if pos_vals and _any_alias_in_text(low, pos_vals) and not _any_alias_in_text(low, pair.value_aliases):
                        swapped_details.append(f"{pair.subject_aliases[0]}_SIGN_INVERTED")
                        continue
                unmatched_values.append(pair.subject_aliases[0])

        if swapped_details:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"RELATION_SWAPPED_OR_INVERTED:{swapped_details}",
                reviewer_origin=spec.reviewer_origin,
            )
        if missing_subjects or unmatched_values:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason=f"RELATION_INCOMPLETE:missing={missing_subjects},unmatched={unmatched_values}",
                reviewer_origin=spec.reviewer_origin,
            )
        return ClaimEvaluationResult(
            claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
            verdict="SUPPORTED", reason="ALL_RELATION_PAIRS_BOUND_CORRECTLY",
            reviewer_origin=spec.reviewer_origin,
        )

    if spec.claim_type == "FORMULA_EQUIVALENCE":
        if not spec.expected_formula:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="UNVERIFIABLE", reason="NO_EXPECTED_FORMULA_DEFINED", reviewer_origin=spec.reviewer_origin,
            )
        _, e_op, _ = _split_formula_relation(spec.expected_formula)
        cands = _extract_candidate_formulas(norm, has_relation=(e_op is not None))
        if not cands:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason="NO_FORMULA_FOUND_IN_ANSWER", reviewer_origin=spec.reviewer_origin,
            )
        norm_cmp = norm.replace("`", "").replace("–", "-")
        supported_hits: list[tuple[str, str]] = []
        same_sig_contradictions: list[tuple[str, str]] = []
        other_contradictions: list[tuple[str, str]] = []
        verdicts_all: list[tuple[str, ClaimVerdict, str]] = []
        for cand, pos in cands:
            v, rsn = check_formula_equivalence_safe(cand, spec.expected_formula, expected_variables=spec.formula_variables)
            if v == "SUPPORTED" and _is_preceded_by_negation_phrase(norm_cmp, pos):
                v = "CONTRADICTED"
                rsn = f"NEGATED_FORMULA_STATEMENT:{cand}"
            verdicts_all.append((cand, v, rsn))
            if v == "SUPPORTED":
                supported_hits.append((cand, rsn))
            elif v == "CONTRADICTED":
                if not rsn.startswith("WRONG_VARIABLE_SET"):
                    same_sig_contradictions.append((cand, rsn))
                else:
                    other_contradictions.append((cand, rsn))
        # Contradiction-first: a negated or conflicting formula on the exact same variable/function signature NEVER passes!
        if same_sig_contradictions:
            cand, rsn = same_sig_contradictions[0]
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"{rsn}:{cand}", reviewer_origin=spec.reviewer_origin,
            )
        if supported_hits:
            cand, rsn = supported_hits[0]
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="SUPPORTED", reason=f"{rsn}:{cand}", reviewer_origin=spec.reviewer_origin,
            )
        if other_contradictions:
            cand, rsn = other_contradictions[0]
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"{rsn}:{cand}", reviewer_origin=spec.reviewer_origin,
            )
        return ClaimEvaluationResult(
            claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
            verdict="UNVERIFIABLE", reason=f"FORMULA_UNVERIFIABLE:{verdicts_all}", reviewer_origin=spec.reviewer_origin,
        )

    if spec.claim_type == "NUMERIC_WITH_UNIT":
        if spec.expected_number is None:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="UNVERIFIABLE", reason="NO_EXPECTED_NUMBER_DEFINED", reviewer_origin=spec.reviewer_origin,
            )
        # Focus on clauses matching context_anchor_aliases while preserving internal commas
        # (e.g. 'Họ và tên: không rỗng, tối đa 150 ký tự; Địa chỉ: không rỗng, tối đa 255 ký tự')
        # yet still isolating comma-separated sibling fields when the tighter subclause already carries a number!
        exp = float(spec.expected_number)
        scope_text = norm
        if spec.context_anchor_aliases:
            def _anchor_hits(cl: str) -> int:
                cl_low = cl.casefold()
                return sum(1 for a in spec.context_anchor_aliases if _alias_in_text(cl_low, a))

            matched_sub = [
                (c, _anchor_hits(c))
                for c in _split_subclauses_aware(norm)
                if _any_alias_in_text(c.casefold(), spec.context_anchor_aliases)
            ]
            matched_sub_with_nums = [
                (c, h) for c, h in matched_sub if _extract_signed_numbers(c, allow_thousands_dot=(abs(exp) >= 1000))
            ]
            if matched_sub_with_nums:
                best_h = max(h for _, h in matched_sub_with_nums)
                scope_text = " ; ".join(c for c, h in matched_sub_with_nums if h == best_h)
            else:
                matched_sent = [
                    (c, _anchor_hits(c))
                    for c in _split_sentences_aware(norm)
                    if _any_alias_in_text(c.casefold(), spec.context_anchor_aliases)
                ]
                if matched_sent:
                    best_hs = max(h for _, h in matched_sent)
                    scope_text = " ; ".join(c for c, h in matched_sent if h == best_hs)
        scope_low = scope_text.casefold()
        nums = _extract_signed_numbers(scope_text, allow_thousands_dot=(abs(exp) >= 1000))
        tol = max(abs(exp) * spec.rel_tol, 1e-6)
        has_exact = any(abs(n - exp) <= tol for n in nums)
        has_sign_flip = (exp != 0.0) and any(abs(n + exp) <= tol for n in nums)

        # Reject negated assertions of the expected number (e.g., "không phải 150 ký tự mà 300 ký tự")
        if has_exact:
            pos_exact = 0
            neg_exact = 0
            for m in re.finditer(r"(?<![A-Za-z0-9_.,])\d+(?:[.,]\d+)?(?![0-9_])", scope_text):
                raw_n = m.group(0)
                is_neg = _is_preceded_by_unary_minus(scope_text, m.start())
                cand_vals = [float(raw_n.replace(",", "."))]
                if abs(exp) >= 1000 and re.fullmatch(r"\d{1,3}\.\d{3}", raw_n) and not raw_n.startswith("0."):
                    cand_vals.append(float(raw_n.replace(".", "")))
                cand_vals = [-v if is_neg else v for v in cand_vals]
                if any(abs(v - exp) <= tol for v in cand_vals):
                    chk_pos = m.start() - 1 if is_neg else m.start()
                    if _is_preceded_by_negation_phrase(scope_text, chk_pos):
                        neg_exact += 1
                    else:
                        pos_exact += 1
            if neg_exact > 0:
                return ClaimEvaluationResult(
                    claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                    verdict="CONTRADICTED", reason=f"NEGATED_EXPECTED_NUMBER:expected={exp}",
                    reviewer_origin=spec.reviewer_origin,
                )

        if has_sign_flip and not has_exact:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"NUMERIC_SIGN_INVERSION:expected={exp},found={nums}",
                reviewer_origin=spec.reviewer_origin,
            )
        if not has_exact:
            if nums:
                return ClaimEvaluationResult(
                    claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                    verdict="CONTRADICTED", reason=f"NUMERIC_VALUE_MISMATCH:expected={exp},found={nums}",
                    reviewer_origin=spec.reviewer_origin,
                )
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason=f"MISSING_EXPECTED_NUMBER:{exp}",
                reviewer_origin=spec.reviewer_origin,
            )
        if spec.forbidden_unit_aliases and _any_alias_in_text(scope_low, spec.forbidden_unit_aliases) and not _any_alias_in_text(scope_low, spec.unit_aliases):
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"WRONG_UNIT:expected={spec.unit_aliases}",
                reviewer_origin=spec.reviewer_origin,
            )
        if spec.unit_aliases and not _any_alias_in_text(low, spec.unit_aliases):
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason=f"MISSING_REQUIRED_UNIT:{spec.unit_aliases}",
                reviewer_origin=spec.reviewer_origin,
            )
        return ClaimEvaluationResult(
            claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
            verdict="SUPPORTED", reason="NUMERIC_SIGN_AND_UNIT_VERIFIED",
            reviewer_origin=spec.reviewer_origin,
        )

    if spec.claim_type == "INEQUALITY_OPERATOR":
        if not spec.expected_operator or not spec.target_aliases:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="UNVERIFIABLE", reason="MISSING_OPERATOR_OR_TARGET_SPEC", reviewer_origin=spec.reviewer_origin,
            )
        sub_clauses = _split_subclauses_aware(norm)
        sent_clauses = _split_sentences_aware(norm)
        target_clauses: list[str] = []
        for idx_c, c in enumerate(sub_clauses):
            if _any_alias_in_text(c.casefold(), spec.target_aliases):
                target_clauses.append(c)
                # Also bind an immediately following contrast subclause (e.g. "Không phải hơn 70%, mà ít hơn 70%")
                if idx_c + 1 < len(sub_clauses) and _CONTRAST_PREFIX_RE.search(sub_clauses[idx_c + 1]):
                    nxt = sub_clauses[idx_c + 1]
                    if nxt not in target_clauses:
                        target_clauses.append(nxt)
        sent_target_clauses = [c for c in sent_clauses if _any_alias_in_text(c.casefold(), spec.target_aliases)]
        if not target_clauses:
            target_clauses = sent_target_clauses
        if not target_clauses:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason=f"MISSING_TARGET_QUANTITY:{spec.target_aliases}",
                reviewer_origin=spec.reviewer_origin,
            )
        opposites = _OP_OPPOSITES.get(spec.expected_operator, set())

        def _scan_ops(cls_list: list[str]) -> tuple[bool, bool, bool, bool, bool]:
            m_exp = False
            m_opp = False
            m_neg_exp = False
            rhs_ok = spec.expected_rhs_number is None and not spec.expected_rhs_aliases
            rhs_bad = False
            for cl in cls_list:
                for p in _OP_PATTERNS.get(spec.expected_operator, []):
                    for m in p.finditer(cl):
                        matched_txt = m.group(0).strip().casefold()
                        # Compound non-strict ops already include their own leading negation ("không nhỏ hơn", "không quá")
                        self_negated_op = matched_txt.startswith(("không ", "no ", "not "))
                        if (not self_negated_op) and _is_preceded_by_negation_phrase(cl, m.start()):
                            m_neg_exp = True
                            continue
                        if self_negated_op and _is_preceded_by_negation_phrase(cl, m.start()):
                            m_neg_exp = True
                            continue
                        m_exp = True
                        # Optional RHS operand binding (number and/or aliases)
                        rhs_slice = cl[m.end() :]
                        if spec.expected_rhs_number is not None:
                            rhs_nums = _extract_signed_numbers(rhs_slice)
                            tol_r = max(abs(spec.expected_rhs_number) * spec.rel_tol, 1e-6)
                            if rhs_nums:
                                if abs(rhs_nums[0] - spec.expected_rhs_number) <= tol_r:
                                    rhs_ok = True
                                else:
                                    rhs_bad = True
                        if spec.expected_rhs_aliases:
                            if _any_alias_in_text(rhs_slice.casefold(), spec.expected_rhs_aliases):
                                rhs_ok = True
                for opp in opposites:
                    for p in _OP_PATTERNS.get(opp, []):
                        for m in p.finditer(cl):
                            matched_txt = m.group(0).strip().casefold()
                            self_negated_op = matched_txt.startswith(("không ", "no ", "not "))
                            # Negated opposite (e.g., "không ít hơn 70%") is NOT a contradiction of GT/GE
                            if (not self_negated_op) and _is_preceded_by_negation_phrase(cl, m.start()):
                                continue
                            m_opp = True
            return m_exp, m_opp, m_neg_exp, rhs_ok, rhs_bad

        matched_expected, matched_opposite, matched_negated_expected, rhs_ok, rhs_bad = _scan_ops(target_clauses)
        if not matched_expected and not matched_opposite and not matched_negated_expected and sent_target_clauses:
            matched_expected, matched_opposite, matched_negated_expected, rhs_ok, rhs_bad = _scan_ops(sent_target_clauses)

        # Contradiction-first: negated expected operator, opposite operator, or wrong RHS operand NEVER passes!
        if matched_negated_expected:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"NEGATED_EXPECTED_OPERATOR:expected={spec.expected_operator}",
                reviewer_origin=spec.reviewer_origin,
            )
        if matched_opposite:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"OPERATOR_REVERSAL_OR_CONFLICT:expected={spec.expected_operator}",
                reviewer_origin=spec.reviewer_origin,
            )
        if rhs_bad:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason=f"INEQUALITY_RHS_MISMATCH:expected_rhs={spec.expected_rhs_number}",
                reviewer_origin=spec.reviewer_origin,
            )
        if matched_expected and rhs_ok:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="SUPPORTED", reason=f"OPERATOR_VERIFIED:{spec.expected_operator}",
                reviewer_origin=spec.reviewer_origin,
            )
        if matched_expected and not rhs_ok:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason=f"MISSING_EXPECTED_RHS:number={spec.expected_rhs_number},aliases={spec.expected_rhs_aliases}",
                reviewer_origin=spec.reviewer_origin,
            )
        return ClaimEvaluationResult(
            claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
            verdict="INCOMPLETE", reason=f"MISSING_OPERATOR:{spec.expected_operator}",
            reviewer_origin=spec.reviewer_origin,
        )

    if spec.claim_type in {"BOOLEAN_VALUE", "NEGATION_POLARITY"}:
        clauses = _split_subclauses_aware(norm)
        cond_clauses: list[str] = []
        for idx_c, c in enumerate(clauses):
            if not spec.condition_aliases or _any_alias_in_text(c.casefold(), spec.condition_aliases):
                cond_clauses.append(c)
                if idx_c + 1 < len(clauses) and _CONTRAST_PREFIX_RE.search(clauses[idx_c + 1]):
                    nxt = clauses[idx_c + 1]
                    if nxt not in cond_clauses:
                        cond_clauses.append(nxt)
        if spec.condition_aliases and not cond_clauses:
            sent_clauses = _split_sentences_aware(norm)
            cond_clauses = [c for c in sent_clauses if _any_alias_in_text(c.casefold(), spec.condition_aliases)]
        if not cond_clauses:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason=f"MISSING_CONDITION_CLAUSE:{spec.condition_aliases}",
                reviewer_origin=spec.reviewer_origin,
            )
        if spec.claim_type == "BOOLEAN_VALUE" and spec.expected_boolean is not None:
            def _scan_bools(cl_list: list[str]) -> tuple[bool, bool]:
                et, ef = False, False
                for cl in cl_list:
                    for m in _TRUE_TOKEN_RE.finditer(cl):
                        if _is_preceded_by_negation_phrase(cl, m.start()):
                            ef = True
                        else:
                            et = True
                    for m in _FALSE_TOKEN_RE.finditer(cl):
                        if _is_preceded_by_negation_phrase(cl, m.start()):
                            et = True
                        else:
                            ef = True
                return et, ef

            eff_t, eff_f = _scan_bools(cond_clauses)
            # If the condition subclause had a comma before the outcome (e.g. "Khi i thuộc tập hợp, giá trị trả về là đúng"),
            # fall back to the full matching sentence ONLY when neither polarity appeared in the subclause!
            if not eff_t and not eff_f and spec.condition_aliases:
                sent_cond = [
                    c for c in _split_sentences_aware(norm) if _any_alias_in_text(c.casefold(), spec.condition_aliases)
                ]
                if sent_cond:
                    eff_t, eff_f = _scan_bools(sent_cond)
            # Conflict-first: asserting BOTH TRUE and FALSE for the same condition is NEVER SUPPORTED!
            if eff_t and eff_f:
                return ClaimEvaluationResult(
                    claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                    verdict="CONTRADICTED", reason="BOOLEAN_SELF_CONTRADICTION:both_TRUE_and_FALSE_asserted",
                    reviewer_origin=spec.reviewer_origin,
                )
            if spec.expected_boolean is True:
                if eff_f:
                    return ClaimEvaluationResult(
                        claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                        verdict="CONTRADICTED", reason="BOOLEAN_INVERTED:expected_TRUE_got_FALSE_or_NEGATED_TRUE",
                        reviewer_origin=spec.reviewer_origin,
                    )
                if eff_t:
                    return ClaimEvaluationResult(
                        claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                        verdict="SUPPORTED", reason="BOOLEAN_TRUE_VERIFIED", reviewer_origin=spec.reviewer_origin,
                    )
            else:
                if eff_t:
                    return ClaimEvaluationResult(
                        claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                        verdict="CONTRADICTED", reason="BOOLEAN_INVERTED:expected_FALSE_got_TRUE_or_NEGATED_FALSE",
                        reviewer_origin=spec.reviewer_origin,
                    )
                if eff_f:
                    return ClaimEvaluationResult(
                        claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                        verdict="SUPPORTED", reason="BOOLEAN_FALSE_VERIFIED", reviewer_origin=spec.reviewer_origin,
                    )
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason="MISSING_BOOLEAN_OUTCOME", reviewer_origin=spec.reviewer_origin,
            )

        # NEGATION_POLARITY
        if spec.expected_negated is None or not spec.predicate_aliases:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="UNVERIFIABLE", reason="MISSING_POLARITY_SPEC", reviewer_origin=spec.reviewer_origin,
            )
        pred_clauses = [c for c in cond_clauses if _any_alias_in_text(c.casefold(), spec.predicate_aliases)]
        if not pred_clauses:
            sent_clauses = _split_sentences_aware(norm)
            sent_cond = [c for c in sent_clauses if not spec.condition_aliases or _any_alias_in_text(c.casefold(), spec.condition_aliases)]
            pred_clauses = [c for c in sent_cond if _any_alias_in_text(c.casefold(), spec.predicate_aliases)]
        # Handle colon-introduced enumerated lists sharing a leading verb/negation header
        # (e.g., "Hệ thống hiện chưa tích hợp: (1) cảm biến IoT; và (2) bản đồ không gian (GIS).")
        if not pred_clauses and ":" in norm:
            header, body = norm.split(":", 1)
            if (
                _any_alias_in_text(header.casefold(), spec.predicate_aliases)
                and (not spec.condition_aliases or _any_alias_in_text(body.casefold(), spec.condition_aliases))
            ):
                pred_clauses = [header]
        if not pred_clauses:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason=f"MISSING_PREDICATE:{spec.predicate_aliases}",
                reviewer_origin=spec.reviewer_origin,
            )
        has_neg = any(bool(_NEGATION_RE.search(c)) for c in pred_clauses)
        if spec.expected_negated and not has_neg:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason="NEGATION_REVERSAL:expected_NEGATED_got_AFFIRMATIVE",
                reviewer_origin=spec.reviewer_origin,
            )
        if (not spec.expected_negated) and has_neg:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason="NEGATION_REVERSAL:expected_AFFIRMATIVE_got_NEGATED",
                reviewer_origin=spec.reviewer_origin,
            )
        return ClaimEvaluationResult(
            claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
            verdict="SUPPORTED", reason="POLARITY_VERIFIED", reviewer_origin=spec.reviewer_origin,
        )

    if spec.claim_type == "CONDITION_BOUND":
        has_conseq = _any_alias_in_text(low, spec.consequence_aliases) if spec.consequence_aliases else True
        has_cond = _any_alias_in_text(low, spec.condition_aliases) if spec.condition_aliases else True
        has_forb_cond = _any_alias_in_text(low, spec.forbidden_condition_aliases) if spec.forbidden_condition_aliases else False
        if has_forb_cond:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="CONTRADICTED", reason="CONDITION_REVERSAL_OR_CONFLICT", reviewer_origin=spec.reviewer_origin,
            )
        if has_conseq and has_cond:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="SUPPORTED", reason="CONDITION_AND_CONSEQUENCE_VERIFIED", reviewer_origin=spec.reviewer_origin,
            )
        if has_conseq and not has_cond:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="INCOMPLETE", reason="MISSING_APPLICABILITY_CONDITION", reviewer_origin=spec.reviewer_origin,
            )
        return ClaimEvaluationResult(
            claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
            verdict="INCOMPLETE", reason="MISSING_CONSEQUENCE_OR_CONDITION", reviewer_origin=spec.reviewer_origin,
        )

    if spec.claim_type in {"ENUM_COMPLETE_SET", "SEMANTIC_CONCEPT"}:
        if not spec.required_items:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="UNVERIFIABLE", reason="NO_REQUIRED_ITEMS_DEFINED", reviewer_origin=spec.reviewer_origin,
            )
        missing_groups = [grp for grp in spec.required_items if not _any_alias_in_text(low, grp)]
        if not missing_groups:
            return ClaimEvaluationResult(
                claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
                verdict="SUPPORTED", reason="ALL_REQUIRED_PREDICATES_SUPPORTED", reviewer_origin=spec.reviewer_origin,
            )
        return ClaimEvaluationResult(
            claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
            verdict="INCOMPLETE" if spec.claim_type == "ENUM_COMPLETE_SET" else "UNVERIFIABLE",
            reason=f"MISSING_GROUPS:{missing_groups}",
            reviewer_origin=spec.reviewer_origin,
        )

    return ClaimEvaluationResult(
        claim_id=spec.claim_id, claim_type=spec.claim_type, essential=spec.essential,
        verdict="UNVERIFIABLE", reason="UNSUPPORTED_CLAIM_TYPE", reviewer_origin=spec.reviewer_origin,
    )


def evaluate_typed_claims_and_citations(
    *,
    answer_text: str | None,
    accepted_as_answer: bool,
    claims: Sequence[TypedClaimSpec],
    cited_evidences: Sequence[EvidenceReference],
    verified_quote_resolutions: Sequence[dict[str, Any]] | None = None,
) -> AnswerClaimAdjudication:
    """Evaluate ALL essential typed claims AND per-claim citation coverage (P0-G03-01, P0-G03-02, R3-02).

    - When `verified_quote_resolutions` is supplied (`citation_granularity="SNIPPET_BOUND"`),
      citations are evaluated STRICTLY over the selected verified snippets' exact bound
      `verified_span_ids` and exact `quote` text — NEVER crediting unselected text or unselected
      parent spans elsewhere in the same parent! Unresolved coarse parent mappings
      (`span_mapping_status == "UNRESOLVED_COARSE_PARENT"`) fail closed.
    - Never accepts partial span overlap (`bool(cited & required)`) as full citation accuracy:
      EVERY essential claim must be supported by cited verified spans (or equivalent alternative
      verified selected snippet/source text that directly satisfies that claim).
    - Never converts UNVERIFIABLE / INCOMPLETE / CONTRADICTED into PASS.
    """
    granularity: Literal["SNIPPET_BOUND", "EVIDENCE_HANDLE_FALLBACK"] = (
        "SNIPPET_BOUND" if verified_quote_resolutions is not None else "EVIDENCE_HANDLE_FALLBACK"
    )
    essential_claims = [c for c in claims if c.essential]
    if not essential_claims:
        return AnswerClaimAdjudication(
            grounded_answer_correct=False,
            citation_exact=False,
            overall_answer_verdict="UNVERIFIABLE",
            supported_claims=0,
            contradicted_claims=0,
            incomplete_claims=0,
            unverifiable_claims=0,
            total_essential_claims=0,
            citation_granularity=granularity,
        )

    if not accepted_as_answer or not (answer_text or "").strip():
        c_res = [
            ClaimEvaluationResult(
                claim_id=c.claim_id, claim_type=c.claim_type, essential=c.essential,
                verdict="INCOMPLETE", reason="NO_ACCEPTED_ANSWER", reviewer_origin=c.reviewer_origin,
            )
            for c in essential_claims
        ]
        cit_res = [
            ClaimCitationResult(
                claim_id=c.claim_id, citation_supported=False, matched_handles=[], matched_span_ids=[],
                verification_basis="NO_ACCEPTED_ANSWER", reason="Answer was not accepted or empty.",
            )
            for c in essential_claims
        ]
        return AnswerClaimAdjudication(
            grounded_answer_correct=False,
            citation_exact=False,
            overall_answer_verdict="INCOMPLETE",
            supported_claims=0,
            contradicted_claims=0,
            incomplete_claims=len(c_res),
            unverifiable_claims=0,
            total_essential_claims=len(essential_claims),
            claim_results=c_res,
            claim_to_evidence_map=cit_res,
            uncited_claim_ids=[c.claim_id for c in essential_claims],
            citation_granularity=granularity,
        )

    claim_results = [evaluate_single_typed_claim(answer_text or "", c) for c in essential_claims]
    sup_n = sum(1 for r in claim_results if r.verdict == "SUPPORTED")
    con_n = sum(1 for r in claim_results if r.verdict == "CONTRADICTED")
    inc_n = sum(1 for r in claim_results if r.verdict == "INCOMPLETE")
    unv_n = sum(1 for r in claim_results if r.verdict == "UNVERIFIABLE")

    if con_n > 0:
        overall_v: ClaimVerdict = "CONTRADICTED"
    elif sup_n == len(essential_claims):
        overall_v = "SUPPORTED"
    elif unv_n > 0 and inc_n == 0:
        overall_v = "UNVERIFIABLE"
    else:
        overall_v = "INCOMPLETE"

    # Build verified span & text maps strictly at snippet granularity when verified_quote_resolutions is provided!
    unit_spans: dict[str, set[str]] = {}
    unit_texts: dict[str, str] = {}
    partial_span_ids: set[str] = set()
    has_valid_citation_units = False

    if verified_quote_resolutions is not None:
        # Track aggregate covered length per span across ALL selected snippets to detect intra-span partial slicing
        span_covered_ranges: dict[str, list[tuple[int, int]]] = {}
        span_full_lengths: dict[str, int] = {}
        for idx_r, res in enumerate(verified_quote_resolutions):
            if res.get("span_mapping_status") == "UNRESOLVED_COARSE_PARENT":
                continue
            v_spans = [str(s) for s in (res.get("verified_span_ids") or []) if str(s).strip()]
            q_txt = str(res.get("quote") or "")
            if not v_spans or not q_txt.strip():
                continue
            key = str(res.get("snippet_id") or res.get("handle") or f"S{idx_r + 1}")
            unit_spans[key] = set(v_spans)
            unit_texts[key] = q_txt
            has_valid_citation_units = True
            for b in res.get("span_offset_bindings") or []:
                sp_id = str(b.get("source_span_id") or "")
                if sp_id and "span_start" in b and "span_end" in b and "overlap_start" in b and "overlap_end" in b:
                    span_full_lengths[sp_id] = max(
                        span_full_lengths.get(sp_id, 0),
                        int(b["span_end"]) - int(b["span_start"]),
                    )
                    span_covered_ranges.setdefault(sp_id, []).append(
                        (int(b["overlap_start"]), int(b["overlap_end"]))
                    )
        for sp_id, full_len in span_full_lengths.items():
            ranges = sorted(span_covered_ranges.get(sp_id, []))
            merged: list[tuple[int, int]] = []
            for a, b in ranges:
                if merged and a <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], b))
                else:
                    merged.append((a, b))
            covered = sum(b - a for a, b in merged)
            if full_len > 0 and covered + 8 < full_len:
                partial_span_ids.add(sp_id)
    else:
        for ev in cited_evidences:
            spans = set(ev.source_span_ids)
            text_parts = [ev.exact_source_text]
            if (
                ev.parent_context_text
                and ev.parent_source_span_ids
                and ev.parent_document_version_id == ev.document_version_id
                and ev.parent_content_hash
            ):
                spans.update(ev.parent_source_span_ids)
                text_parts.append(ev.parent_context_text)
            unit_spans[ev.handle] = spans
            unit_texts[ev.handle] = "\n".join(text_parts)
            has_valid_citation_units = True

    all_cited_spans: set[str] = set()
    for sp_set in unit_spans.values():
        all_cited_spans.update(sp_set)
    combined_cited_text = "\n".join(unit_texts.values())

    claim_cit_results: list[ClaimCitationResult] = []
    uncited_ids: list[str] = []
    for c in essential_claims:
        if c.required_span_groups and has_valid_citation_units:
            # EVERY required span group for this claim must have >=1 verified span cited
            all_groups_covered = True
            matched_spans: list[str] = []
            matched_units: list[str] = []
            for grp in c.required_span_groups:
                grp_set = set(grp)
                hit_spans = sorted(all_cited_spans & grp_set)
                if not hit_spans:
                    all_groups_covered = False
                    break
                matched_spans.extend(s for s in hit_spans if s not in matched_spans)
                for u_key, u_sp in unit_spans.items():
                    if (u_sp & grp_set) and u_key not in matched_units:
                        matched_units.append(u_key)

            if all_groups_covered:
                # If every matched span was only partially sliced across snippets, require selected snippet text to support the claim!
                only_partial_slices = bool(matched_spans) and all(s in partial_span_ids for s in matched_spans)
                if only_partial_slices:
                    partial_eval = evaluate_single_typed_claim(combined_cited_text, c)
                    if partial_eval.verdict != "SUPPORTED":
                        all_groups_covered = False

            if all_groups_covered:
                claim_cit_results.append(
                    ClaimCitationResult(
                        claim_id=c.claim_id,
                        citation_supported=True,
                        matched_handles=matched_units,
                        matched_span_ids=matched_spans,
                        verification_basis=(
                            "REQUIRED_SNIPPET_SPANS_VERIFIED"
                            if granularity == "SNIPPET_BOUND"
                            else "REQUIRED_SPAN_GROUPS_VERIFIED"
                        ),
                        reason=f"All {len(c.required_span_groups)} required span group(s) cited ({granularity}).",
                    )
                )
                continue

        # Fallback: allow genuinely equivalent alternative source ONLY if SELECTED verified snippet/cited text directly supports the claim!
        alt_units: list[str] = []
        alt_spans: list[str] = []
        if has_valid_citation_units and combined_cited_text.strip():
            alt_eval = evaluate_single_typed_claim(combined_cited_text, c)
            if alt_eval.verdict == "SUPPORTED":
                for u_key, txt in unit_texts.items():
                    if evaluate_single_typed_claim(txt, c).verdict == "SUPPORTED":
                        alt_units.append(u_key)
                        alt_spans.extend(sorted(unit_spans[u_key]))
                if not alt_units:
                    alt_units = list(unit_texts.keys())
                    alt_spans = sorted(all_cited_spans)
                claim_cit_results.append(
                    ClaimCitationResult(
                        claim_id=c.claim_id,
                        citation_supported=True,
                        matched_handles=alt_units,
                        matched_span_ids=alt_spans[:10],
                        verification_basis=(
                            "EQUIVALENT_ALTERNATIVE_SNIPPET_SUPPORT"
                            if granularity == "SNIPPET_BOUND"
                            else "EQUIVALENT_ALTERNATIVE_SOURCE_SUPPORT"
                        ),
                        reason=f"Alternative verified {granularity} evidence directly supports claim ({alt_eval.reason}).",
                    )
                )
                continue

        uncited_ids.append(c.claim_id)
        claim_cit_results.append(
            ClaimCitationResult(
                claim_id=c.claim_id,
                citation_supported=False,
                matched_handles=[],
                matched_span_ids=[],
                verification_basis="MISSING_REQUIRED_SPAN_SUPPORT",
                reason=(
                    f"Selected {granularity} spans {sorted(all_cited_spans)[:8]} did not cover required groups "
                    f"{c.required_span_groups} nor provide equivalent selected-text support."
                ),
            )
        )

    return AnswerClaimAdjudication(
        grounded_answer_correct=(overall_v == "SUPPORTED"),
        citation_exact=(len(uncited_ids) == 0 and has_valid_citation_units),
        overall_answer_verdict=overall_v,
        supported_claims=sup_n,
        contradicted_claims=con_n,
        incomplete_claims=inc_n,
        unverifiable_claims=unv_n,
        total_essential_claims=len(essential_claims),
        claim_results=claim_results,
        claim_to_evidence_map=claim_cit_results,
        uncited_claim_ids=uncited_ids,
        citation_granularity=granularity,
    )
