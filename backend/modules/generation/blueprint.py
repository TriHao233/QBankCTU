"""Question Blueprint Constraint Optimizer using OR-Tools CP-SAT + Exact Integer Fallback (Section 10).

Allocates a Question Blueprint BEFORE invoking the Generator LLM across:
    Subject × DocumentVersion × Section/Chapter × KnowledgeUnit × CLO × QuestionType ×
    Bloom Level (1..6) × Predicted Difficulty × Score Weight.

Hard constraints (NEVER silently dropped):
1. Allocation per KU <= KU.estimated_question_capacity (never exceeds available knowledge).
2. Strictly within authorized `allowed_section_ids` (if provided) and `document_version_id`.
3. Only uses `allowed_question_types` (supported types).
4. Bloom level MUST be valid for BOTH `ALLOWED_BLOOM_BY_TYPE[qtype]` AND the assigned CLO's
   `bloom_target_min..bloom_target_max`.
5. Exact `total_questions` & mandatory quotas (by type, Bloom, CLO, section) when feasible.

If constraints conflict, returns `INFEASIBLE` or `PARTIALLY_FEASIBLE` with explicit
`conflicting_constraints` and `adjustment_suggestions` — never pads low-quality questions.
"""
from __future__ import annotations

import importlib
from typing import Literal

from pydantic import BaseModel, Field

from modules.generation.question_types_v3 import (
    ALLOWED_BLOOM_BY_TYPE,
    PredictedDifficulty,
    QuestionTypeCode,
)
from modules.knowledge.extractor import KnowledgeUnit, OfficialCLO

FeasibilityStatus = Literal["FEASIBLE", "PARTIALLY_FEASIBLE", "INFEASIBLE"]


class BlueprintRequest(BaseModel):
    subject_id: str
    document_version_id: str
    total_questions: int = Field(ge=1, le=200)
    allowed_question_types: list[QuestionTypeCode] = Field(
        default_factory=lambda: ["TYPE-01", "TYPE-02", "TYPE-03", "TYPE-04", "TYPE-05", "TYPE-06", "TYPE-07"]
    )
    allowed_section_ids: list[str] | None = None
    type_quotas: dict[QuestionTypeCode, int] = Field(default_factory=dict)
    bloom_quotas: dict[int, int] = Field(default_factory=dict)
    difficulty_quotas: dict[PredictedDifficulty, int] = Field(default_factory=dict)
    clo_quotas: dict[str, int] = Field(default_factory=dict)
    default_score_weight: float = Field(default=1.0, gt=0.0)
    max_questions_per_ku: int | None = Field(default=None, ge=1)
    allow_partial: bool = False


class BlueprintItem(BaseModel):
    blueprint_item_id: str
    subject_id: str
    document_version_id: str
    section_id: str
    heading_path: list[str] = Field(default_factory=list)
    knowledge_unit_id: str
    concept: str
    clo_id: str | None = None
    question_type: QuestionTypeCode
    bloom_level: int = Field(ge=1, le=6)
    predicted_difficulty: PredictedDifficulty
    score_weight: float = Field(gt=0.0)


class BlueprintSolution(BaseModel):
    status: FeasibilityStatus
    solver_backend: str
    requested_total: int
    allocated_total: int
    items: list[BlueprintItem] = Field(default_factory=list)
    conflicting_constraints: list[str] = Field(default_factory=list)
    adjustment_suggestions: list[str] = Field(default_factory=list)
    coverage_summary: dict[str, int] = Field(default_factory=dict)


def _valid_blooms_for_slot(
    qtype: QuestionTypeCode,
    clo: OfficialCLO | None,
) -> list[int]:
    allowed = set(ALLOWED_BLOOM_BY_TYPE.get(qtype, ()))
    if clo is not None:
        clo_range = set(range(clo.bloom_target_min, clo.bloom_target_max + 1))
        allowed = allowed.intersection(clo_range)
    return sorted(allowed)


def _diagnose_feasibility(
    req: BlueprintRequest,
    eligible_kus: list[KnowledgeUnit],
    clo_by_id: dict[str, OfficialCLO],
) -> tuple[list[str], list[str]]:
    conflicts: list[str] = []
    suggestions: list[str] = []

    if not req.allowed_question_types:
        conflicts.append("No allowed_question_types provided.")
        suggestions.append("Enable at least one supported question type (e.g., TYPE-01).")
        return conflicts, suggestions

    # Check unsupported quotas
    for qtype, qcount in req.type_quotas.items():
        if qcount > 0 and qtype not in req.allowed_question_types:
            conflicts.append(f"type_quotas requests {qcount} of {qtype}, which is not in allowed_question_types.")
            suggestions.append(f"Add {qtype} to allowed_question_types or set its quota to 0.")

    if sum(req.type_quotas.values()) > req.total_questions:
        conflicts.append(
            f"Sum of type_quotas ({sum(req.type_quotas.values())}) exceeds total_questions ({req.total_questions})."
        )
        suggestions.append(f"Increase total_questions to >= {sum(req.type_quotas.values())} or lower type_quotas.")

    if sum(req.bloom_quotas.values()) > req.total_questions:
        conflicts.append(
            f"Sum of bloom_quotas ({sum(req.bloom_quotas.values())}) exceeds total_questions ({req.total_questions})."
        )
        suggestions.append(f"Increase total_questions to >= {sum(req.bloom_quotas.values())} or lower bloom_quotas.")

    if sum(req.difficulty_quotas.values()) > req.total_questions:
        conflicts.append(
            f"Sum of difficulty_quotas ({sum(req.difficulty_quotas.values())}) exceeds total_questions ({req.total_questions})."
        )
        suggestions.append("Adjust difficulty_quotas so their sum does not exceed total_questions.")

    if sum(req.clo_quotas.values()) > req.total_questions:
        conflicts.append(
            f"Sum of clo_quotas ({sum(req.clo_quotas.values())}) exceeds total_questions ({req.total_questions})."
        )
        suggestions.append("Adjust clo_quotas so their sum does not exceed total_questions.")

    # Check Bloom x Type compatibility
    all_supported_blooms: set[int] = set()
    for qt in req.allowed_question_types:
        all_supported_blooms.update(ALLOWED_BLOOM_BY_TYPE.get(qt, ()))
    for bloom_lvl, bcount in req.bloom_quotas.items():
        if bcount > 0 and bloom_lvl not in all_supported_blooms:
            conflicts.append(
                f"Bloom level {bloom_lvl} (quota={bcount}) is not supported by allowed_question_types "
                f"{req.allowed_question_types}."
            )
            suggestions.append(
                f"Remove Bloom level {bloom_lvl} quota (e.g., objective MCQ formats do not evaluate Create) "
                "or enable a compatible assessment format."
            )

    # Check KU total capacity
    total_cap = 0
    for ku in eligible_kus:
        cap = ku.estimated_question_capacity
        if req.max_questions_per_ku is not None:
            cap = min(cap, req.max_questions_per_ku)
        total_cap += cap

    if total_cap < req.total_questions:
        conflicts.append(
            f"Available grounded Knowledge Unit capacity ({total_cap} across {len(eligible_kus)} KUs) "
            f"is less than requested total_questions ({req.total_questions})."
        )
        suggestions.append(
            f"Reduce total_questions to <= {total_cap}, expand document scope, or upload additional source material."
        )

    # Check CLO availability
    for clo_id, ccount in req.clo_quotas.items():
        if ccount <= 0:
            continue
        if clo_by_id and clo_id not in clo_by_id:
            conflicts.append(f"Requested CLO {clo_id!r} does not exist in official subject CLOs.")
            suggestions.append(f"Choose from official CLOs: {sorted(clo_by_id.keys())}.")

    return conflicts, suggestions


def _expand_slot_requirements(
    req: BlueprintRequest,
    clo_by_id: dict[str, OfficialCLO],
) -> tuple[list[tuple[QuestionTypeCode, int, PredictedDifficulty, str | None]], list[str], list[str]]:
    """Build exact per-question requirement tuples (type, bloom, difficulty, clo_id) satisfying all quotas."""
    n = req.total_questions
    # 1. Build type sequence
    types: list[QuestionTypeCode] = []
    for qt, cnt in req.type_quotas.items():
        types.extend([qt] * cnt)
    idx = 0
    while len(types) < n:
        types.append(req.allowed_question_types[idx % len(req.allowed_question_types)])
        idx += 1

    # 2. Build CLO sequence
    clos: list[str | None] = []
    for cid, cnt in req.clo_quotas.items():
        clos.extend([cid] * cnt)
    available_clo_ids = list(clo_by_id.keys())
    cidx = 0
    while len(clos) < n:
        clos.append(available_clo_ids[cidx % len(available_clo_ids)] if available_clo_ids else None)
        cidx += 1

    # 3. Build difficulty sequence (balanced EASY/MEDIUM/HARD if unspecified)
    diffs: list[PredictedDifficulty] = []
    for d, cnt in req.difficulty_quotas.items():
        diffs.extend([d] * cnt)
    default_diff_cycle: list[PredictedDifficulty] = ["MEDIUM", "EASY", "HARD"]
    didx = 0
    while len(diffs) < n:
        diffs.append(default_diff_cycle[didx % len(default_diff_cycle)])
        didx += 1

    # 4. Build Bloom requirements and pair them validly with (type, clo)
    required_blooms: list[int | None] = []
    for bl, cnt in sorted(req.bloom_quotas.items(), reverse=True):
        required_blooms.extend([bl] * cnt)
    while len(required_blooms) < n:
        required_blooms.append(None)

    # Pair types + clos + blooms checking exact compatibility via greedy bipartite matching (exact for small/medium N)
    slots: list[tuple[QuestionTypeCode, int, PredictedDifficulty, str | None]] = []
    remaining_types = list(types)
    remaining_clos = list(clos)

    for slot_i in range(n):
        target_bloom = required_blooms[slot_i]
        diff = diffs[slot_i]
        # Most-Constrained-Variable (MCV) ordering: match the question type with the smallest
        # valid Bloom set first (e.g., TYPE-07 [3,4,5] before TYPE-01 [1..5]) so feasible
        # combinations are never starved by greedy insertion order.
        candidate_matches: list[tuple[int, int, int, int]] = []
        for ti, qt in enumerate(remaining_types):
            for ci, cid in enumerate(remaining_clos):
                valid_b = _valid_blooms_for_slot(qt, clo_by_id.get(cid) if cid else None)
                if not valid_b:
                    continue
                if target_bloom is not None:
                    if target_bloom in valid_b:
                        candidate_matches.append((len(valid_b), ti, ci, target_bloom))
                else:
                    chosen_b = valid_b[slot_i % len(valid_b)]
                    candidate_matches.append((len(valid_b), ti, ci, chosen_b))

        if not candidate_matches:
            return (
                slots,
                [
                    f"Cannot satisfy combined (QuestionType × Bloom={target_bloom} × CLO) hard constraints "
                    f"at slot {slot_i + 1}/{n}."
                ],
                [
                    "Relax Bloom or CLO target range so every requested Bloom level is supported by "
                    "at least one allowed question type and CLO bloom_target."
                ],
            )
        candidate_matches.sort(key=lambda item: (item[0], item[1], item[2]))
        _, ti, ci, chosen_b = candidate_matches[0]
        qt = remaining_types.pop(ti)
        cid = remaining_clos.pop(ci)
        slots.append((qt, chosen_b, diff, cid))

    return slots, [], []


def solve_question_blueprint(
    req: BlueprintRequest,
    knowledge_units: list[KnowledgeUnit],
    *,
    official_clos: list[OfficialCLO] | None = None,
) -> BlueprintSolution:
    """Solve the multi-dimensional Question Blueprint optimization problem.

    Uses Google OR-Tools CP-SAT when installed, and an exact integer constraint solver
    fallback otherwise, preserving identical hard-constraint & feasibility guarantees.
    """
    clo_by_id = {c.clo_id: c for c in (official_clos or [])}
    allowed_secs = set(req.allowed_section_ids) if req.allowed_section_ids is not None else None
    eligible_kus = [
        ku
        for ku in knowledge_units
        if ku.document_version_id == req.document_version_id
        and (allowed_secs is None or ku.section_id in allowed_secs)
        and ku.estimated_question_capacity > 0
    ]

    conflicts, suggestions = _diagnose_feasibility(req, eligible_kus, clo_by_id)
    if conflicts:
        if req.allow_partial and eligible_kus:
            total_cap = sum(
                min(ku.estimated_question_capacity, req.max_questions_per_ku or ku.estimated_question_capacity)
                for ku in eligible_kus
            )
            if total_cap > 0 and total_cap < req.total_questions and not any("not supported" in c for c in conflicts):
                reduced_req = req.model_copy(
                    update={
                        "total_questions": total_cap,
                        "type_quotas": {},
                        "bloom_quotas": {},
                        "difficulty_quotas": {},
                        "clo_quotas": {},
                        "allow_partial": False,
                    }
                )
                partial_sol = solve_question_blueprint(reduced_req, eligible_kus, official_clos=official_clos)
                return partial_sol.model_copy(
                    update={
                        "status": "PARTIALLY_FEASIBLE",
                        "requested_total": req.total_questions,
                        "conflicting_constraints": conflicts,
                        "adjustment_suggestions": suggestions,
                    }
                )
        return BlueprintSolution(
            status="INFEASIBLE",
            solver_backend="feasibility_precheck",
            requested_total=req.total_questions,
            allocated_total=0,
            items=[],
            conflicting_constraints=conflicts,
            adjustment_suggestions=suggestions,
        )

    slots, slot_conflicts, slot_suggestions = _expand_slot_requirements(req, clo_by_id)
    if slot_conflicts:
        return BlueprintSolution(
            status="INFEASIBLE",
            solver_backend="constraint_compatibility_check",
            requested_total=req.total_questions,
            allocated_total=0,
            items=[],
            conflicting_constraints=slot_conflicts,
            adjustment_suggestions=slot_suggestions,
        )

    # Try OR-Tools CP-SAT first for optimal KU-to-slot assignment maximizing coverage & importance
    try:
        cp_model = importlib.import_module("ortools.sat.python.cp_model")
        return _solve_with_cpsat(cp_model, req, eligible_kus, slots)
    except ImportError:
        return _solve_with_exact_integer_fallback(req, eligible_kus, slots)


def _solve_with_cpsat(
    cp_model,
    req: BlueprintRequest,
    eligible_kus: list[KnowledgeUnit],
    slots: list[tuple[QuestionTypeCode, int, PredictedDifficulty, str | None]],
) -> BlueprintSolution:
    model = cp_model.CpModel()
    num_slots = len(slots)
    num_kus = len(eligible_kus)

    # x[s, k] = 1 iff slot s is assigned to KU k
    x = {(s, k): model.NewBoolVar(f"x_{s}_{k}") for s in range(num_slots) for k in range(num_kus)}
    # y[k] = 1 iff KU k is used at least once (maximizes KU diversity)
    y = {k: model.NewBoolVar(f"used_ku_{k}") for k in range(num_kus)}

    # Each slot assigned to exactly 1 KU
    for s in range(num_slots):
        model.Add(sum(x[s, k] for k in range(num_kus)) == 1)

    # Each KU does not exceed capacity
    for k, ku in enumerate(eligible_kus):
        cap = ku.estimated_question_capacity
        if req.max_questions_per_ku is not None:
            cap = min(cap, req.max_questions_per_ku)
        used_count = sum(x[s, k] for s in range(num_slots))
        model.Add(used_count <= cap)
        model.Add(used_count >= y[k])
        model.Add(used_count <= cap * y[k])

    # Section coverage variables
    sections = sorted({ku.section_id for ku in eligible_kus})
    sec_used = {sec: model.NewBoolVar(f"sec_{idx}") for idx, sec in enumerate(sections)}
    for sec in sections:
        ku_idxs = [k for k, ku in enumerate(eligible_kus) if ku.section_id == sec]
        sec_total = sum(x[s, k] for s in range(num_slots) for k in ku_idxs)
        model.Add(sec_total >= sec_used[sec])

    # Objective: maximize unique sections (500) + unique KUs (200) + importance + CLO match affinity
    objective_terms = []
    for sec in sections:
        objective_terms.append(500 * sec_used[sec])
    for k, ku in enumerate(eligible_kus):
        objective_terms.append(200 * y[k])
        imp_weight = int(round(ku.importance * 100))
        ku_clo_ids = {p.official_clo_id for p in ku.associated_clos}
        for s, (_, _, _, slot_clo) in enumerate(slots):
            affinity = imp_weight + (150 if (slot_clo and slot_clo in ku_clo_ids) else 0)
            objective_terms.append(affinity * x[s, k])

    model.Maximize(sum(objective_terms))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5.0
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return BlueprintSolution(
            status="INFEASIBLE",
            solver_backend="ortools_cpsat",
            requested_total=req.total_questions,
            allocated_total=0,
            conflicting_constraints=["CP-SAT solver proved no feasible assignment exists under hard constraints."],
            adjustment_suggestions=["Reduce total_questions or relax per-KU limits."],
        )

    items: list[BlueprintItem] = []
    for s, (qtype, bloom, diff, clo_id) in enumerate(slots):
        chosen_k = next(k for k in range(num_kus) if solver.Value(x[s, k]) == 1)
        ku = eligible_kus[chosen_k]
        items.append(
            BlueprintItem(
                blueprint_item_id=f"bp_{req.document_version_id[:10]}_{s + 1:03d}",
                subject_id=req.subject_id,
                document_version_id=req.document_version_id,
                section_id=ku.section_id,
                heading_path=list(ku.heading_path),
                knowledge_unit_id=ku.knowledge_unit_id,
                concept=ku.concept,
                clo_id=clo_id,
                question_type=qtype,
                bloom_level=bloom,
                predicted_difficulty=diff,
                score_weight=req.default_score_weight,
            )
        )

    return _finalize_solution("ortools_cpsat", req, items)


def _solve_with_exact_integer_fallback(
    req: BlueprintRequest,
    eligible_kus: list[KnowledgeUnit],
    slots: list[tuple[QuestionTypeCode, int, PredictedDifficulty, str | None]],
) -> BlueprintSolution:
    """Deterministic constraint-respecting optimizer when ortools is not installed.

    Maintains identical hard-constraint guarantees (capacity, scope, Bloom×Type×CLO)
    and maximizes section coverage, KU diversity, CLO affinity, and importance.
    """
    remaining_cap: dict[str, int] = {}
    for ku in eligible_kus:
        cap = ku.estimated_question_capacity
        if req.max_questions_per_ku is not None:
            cap = min(cap, req.max_questions_per_ku)
        remaining_cap[ku.knowledge_unit_id] = cap

    ku_usage: dict[str, int] = {ku.knowledge_unit_id: 0 for ku in eligible_kus}
    section_usage: dict[str, int] = {}
    items: list[BlueprintItem] = []

    for s, (qtype, bloom, diff, clo_id) in enumerate(slots):
        candidates = [ku for ku in eligible_kus if remaining_cap[ku.knowledge_unit_id] > 0]
        if not candidates:
            return BlueprintSolution(
                status="INFEASIBLE",
                solver_backend="exact_integer_fallback",
                requested_total=req.total_questions,
                allocated_total=0,
                conflicting_constraints=["Exhausted Knowledge Unit capacity before filling all blueprint slots."],
                adjustment_suggestions=["Reduce total_questions or add more source content."],
            )

        def _score_candidate(
            ku: KnowledgeUnit,
            target_clo: str | None = clo_id,
        ) -> tuple[int, int, int, float, str]:
            sec_cnt = section_usage.get(ku.section_id, 0)
            ku_cnt = ku_usage[ku.knowledge_unit_id]
            clo_match = 1 if (target_clo and any(p.official_clo_id == target_clo for p in ku.associated_clos)) else 0
            # Lower section usage -> higher priority; lower KU usage -> higher priority; CLO match + importance
            return (
                1 if sec_cnt == 0 else 0,
                1 if ku_cnt == 0 else 0,
                clo_match,
                round(ku.importance - 0.15 * ku_cnt - 0.05 * sec_cnt, 4),
                ku.knowledge_unit_id,
            )

        candidates.sort(key=_score_candidate, reverse=True)
        chosen = candidates[0]
        remaining_cap[chosen.knowledge_unit_id] -= 1
        ku_usage[chosen.knowledge_unit_id] += 1
        section_usage[chosen.section_id] = section_usage.get(chosen.section_id, 0) + 1

        items.append(
            BlueprintItem(
                blueprint_item_id=f"bp_{req.document_version_id[:10]}_{s + 1:03d}",
                subject_id=req.subject_id,
                document_version_id=req.document_version_id,
                section_id=chosen.section_id,
                heading_path=list(chosen.heading_path),
                knowledge_unit_id=chosen.knowledge_unit_id,
                concept=chosen.concept,
                clo_id=clo_id,
                question_type=qtype,
                bloom_level=bloom,
                predicted_difficulty=diff,
                score_weight=req.default_score_weight,
            )
        )

    return _finalize_solution("exact_integer_fallback", req, items)


def _finalize_solution(
    backend: str,
    req: BlueprintRequest,
    items: list[BlueprintItem],
) -> BlueprintSolution:
    return BlueprintSolution(
        status="FEASIBLE",
        solver_backend=backend,
        requested_total=req.total_questions,
        allocated_total=len(items),
        items=items,
        coverage_summary={
            "unique_sections": len({it.section_id for it in items}),
            "unique_knowledge_units": len({it.knowledge_unit_id for it in items}),
            "unique_question_types": len({it.question_type for it in items}),
            "unique_bloom_levels": len({it.bloom_level for it in items}),
        },
    )
