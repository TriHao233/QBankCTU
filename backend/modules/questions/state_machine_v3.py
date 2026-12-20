"""QBankCTU V3 Human Review, Versioning & Official Question Bank State Machine (Sections 20-22).

Core invariants:
1. Decouples Question Version Lifecycle (`DRAFT`, `AI_EVALUATING`, `AI_VERIFIED`,
   `HUMAN_REVIEWING`, `NEEDS_REVISION`, `AI_FAILED`, `COMPLETE`, `REJECTED`, `ARCHIVED`)
   from Question Bank Entry Availability (`UNLISTED`, `ACTIVE`, `SUSPENDED`, `ARCHIVED`).
2. Strict transition matrix: ZERO shortcuts bypassing AI Evaluation or Human Review.
   AI score >= 90 NEVER auto-approves to `COMPLETE`.
3. Mandatory 7-item Human Review Checklist (defaulting strictly to `False`, never pre-ticked).
4. Lecturers CANNOT override unresolved `CRITICAL` issues or failed Hard Quality Gate.
5. Versioned Separation of Duties (SoD) policy + Admin NEVER reviews/approves questions.
6. Optimistic locking on `expected_version_number` prevents reviewing stale versions or concurrent double-claims.
7. Editing a `COMPLETE` question spawns an immutable `DRAFT` revision (`version + 1`) while preserving
   the approved snapshot; severe domain/source errors immediately suspend Bank Availability (`SUSPENDED`).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from modules.evaluation.scoring_engine import EvaluationReport
from modules.generation.question_types_v3 import QuestionV3

QuestionLifecycleStatus = Literal[
    "DRAFT",
    "AI_EVALUATING",
    "AI_VERIFIED",
    "HUMAN_REVIEWING",
    "NEEDS_REVISION",
    "AI_FAILED",
    "COMPLETE",
    "REJECTED",
    "ARCHIVED",
]

BankAvailabilityStatus = Literal["UNLISTED", "ACTIVE", "SUSPENDED", "ARCHIVED"]
ReviewDecision = Literal["APPROVE", "REQUEST_REVISION", "REJECT"]


class StateTransitionError(ValueError):
    """Raised on illegal lifecycle transition or violated workflow guard."""


class ReviewAuthorizationError(PermissionError):
    """Raised on RBAC, Subject Membership, Admin-cannot-review, or Separation of Duties violation."""


class ConcurrencyConflictError(RuntimeError):
    """Raised on optimistic lock version mismatch or concurrent review claim."""


ALLOWED_TRANSITIONS: dict[QuestionLifecycleStatus, frozenset[QuestionLifecycleStatus]] = {
    "DRAFT": frozenset({"AI_EVALUATING"}),
    "AI_EVALUATING": frozenset({"AI_VERIFIED", "NEEDS_REVISION", "AI_FAILED", "DRAFT"}),
    "NEEDS_REVISION": frozenset({"DRAFT"}),
    "AI_FAILED": frozenset({"DRAFT"}),
    "AI_VERIFIED": frozenset({"HUMAN_REVIEWING"}),
    "HUMAN_REVIEWING": frozenset({"COMPLETE", "NEEDS_REVISION", "REJECTED", "AI_VERIFIED"}),
    "COMPLETE": frozenset({"ARCHIVED"}),
    "REJECTED": frozenset({"ARCHIVED"}),
    "ARCHIVED": frozenset(),
}


class ReviewPolicy(BaseModel):
    policy_version: str = "sod_policy_v3.0"
    forbid_admin_review: bool = True
    require_independent_reviewer: bool = True
    allow_author_self_review_when_sole_lecturer: bool = False


class ReviewerActor(BaseModel):
    user_id: str
    role: Literal["Admin", "Teacher"]
    subject_roles: dict[str, Literal["PHU_TRACH", "THAM_GIA"]] = Field(default_factory=dict)


class HumanReviewChecklist(BaseModel):
    """Mandatory 7-item professional checklist (Section 21). Strictly defaults to False (never pre-checked!)."""

    verified_correct_answer: bool = False
    verified_source_evidence: bool = False
    verified_unambiguous_stem: bool = False
    verified_options_and_distractors: bool = False
    verified_clo_alignment: bool = False
    verified_bloom_and_predicted_difficulty: bool = False
    approved_for_designated_scope: bool = False

    def all_checked(self) -> bool:
        return all(
            [
                self.verified_correct_answer,
                self.verified_source_evidence,
                self.verified_unambiguous_stem,
                self.verified_options_and_distractors,
                self.verified_clo_alignment,
                self.verified_bloom_and_predicted_difficulty,
                self.approved_for_designated_scope,
            ]
        )

    def missing_items(self) -> list[str]:
        return [name for name, val in self.model_dump().items() if not val]


class HumanReviewRecord(BaseModel):
    review_id: str
    reviewer_id: str
    question_id: str
    question_version_id: str
    version_number: int
    evaluation_run_id: str
    decision: ReviewDecision
    checklist: HumanReviewChecklist
    comment: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    role_at_review: str
    applicable_policy_version: str


class QuestionVersionRecord(BaseModel):
    question_version_id: str
    question_id: str
    version_number: int
    status: QuestionLifecycleStatus = "DRAFT"
    payload: QuestionV3
    author_id: str
    evaluation_report: EvaluationReport | None = None
    claimed_by_reviewer_id: str | None = None
    human_review: HumanReviewRecord | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class QuestionBankAggregate(BaseModel):
    """Single-database aggregate separating working version lifecycle from official approved bank availability."""

    question_id: str
    subject_id: str
    author_id: str
    shared_scope: Literal["PRIVATE", "SUBJECT", "DEPARTMENT"] = "SUBJECT"
    current_version_number: int = 1
    approved_version_number: int | None = None
    approved_version_id: str | None = None
    bank_availability: BankAvailabilityStatus = "UNLISTED"
    suspension_reason: str | None = None
    versions: dict[int, QuestionVersionRecord] = Field(default_factory=dict)
    audit_log: list[dict[str, str]] = Field(default_factory=list)

    def current_version(self) -> QuestionVersionRecord:
        return self.versions[self.current_version_number]

    def approved_version(self) -> QuestionVersionRecord | None:
        if self.approved_version_number is None:
            return None
        return self.versions.get(self.approved_version_number)

    def is_official_bank_usable(self) -> bool:
        app = self.approved_version()
        if app is None:
            return False
        return (
            self.bank_availability == "ACTIVE"
            and self.approved_version_id == app.question_version_id
            and app.status == "COMPLETE"
            and app.evaluation_report is not None
            and app.evaluation_report.hard_gate_passed
            and app.evaluation_report.decision == "AI_VERIFIED"
            and app.human_review is not None
            and app.human_review.decision == "APPROVE"
        )


def _assert_transition(cur: QuestionLifecycleStatus, nxt: QuestionLifecycleStatus) -> None:
    if nxt not in ALLOWED_TRANSITIONS.get(cur, frozenset()):
        raise StateTransitionError(f"Illegal lifecycle transition: {cur} -> {nxt}")


def _assert_reviewer_authorized(
    agg: QuestionBankAggregate,
    actor: ReviewerActor,
    policy: ReviewPolicy,
    *,
    is_sole_subject_lecturer: bool = False,
) -> str:
    if policy.forbid_admin_review and actor.role == "Admin":
        raise ReviewAuthorizationError("Admin accounts are strictly forbidden from reviewing or approving questions.")
    subj_role = actor.subject_roles.get(agg.subject_id)
    if subj_role is None:
        raise ReviewAuthorizationError(
            f"Unauthorized cross-subject review attempt by {actor.user_id} on subject {agg.subject_id}."
        )
    if actor.user_id == agg.author_id:
        if policy.require_independent_reviewer and not (
            policy.allow_author_self_review_when_sole_lecturer and is_sole_subject_lecturer
        ):
            raise ReviewAuthorizationError(
                f"Separation of Duties violation ({policy.policy_version}): author {actor.user_id} "
                "cannot self-review this question."
            )
    return f"{actor.role}:{subj_role}"


class QuestionLifecycleService:
    """Enforces V3 Question Lifecycle, Human Review, Revision & Suspension governance."""

    def __init__(self, policy: ReviewPolicy | None = None) -> None:
        self.policy = policy or ReviewPolicy()
        self._store: dict[str, QuestionBankAggregate] = {}

    def create_draft(self, question: QuestionV3, *, author_id: str) -> QuestionBankAggregate:
        vid = f"{question.question_id}:v{question.version_number}"
        vrec = QuestionVersionRecord(
            question_version_id=vid,
            question_id=question.question_id,
            version_number=question.version_number,
            status="DRAFT",
            payload=question,
            author_id=author_id,
        )
        agg = QuestionBankAggregate(
            question_id=question.question_id,
            subject_id=question.subject_id,
            author_id=author_id,
            current_version_number=question.version_number,
            versions={question.version_number: vrec},
            audit_log=[{"event": "CREATED_DRAFT", "version": str(question.version_number), "actor": author_id}],
        )
        self._store[question.question_id] = agg
        return agg

    def start_ai_evaluation(self, question_id: str, *, expected_version: int) -> QuestionVersionRecord:
        agg = self._get(question_id)
        v = self._check_version(agg, expected_version)
        _assert_transition(v.status, "AI_EVALUATING")
        v.status = "AI_EVALUATING"
        agg.audit_log.append({"event": "AI_EVAL_STARTED", "version": str(v.version_number)})
        return v

    def record_ai_evaluation_result(
        self,
        question_id: str,
        report: EvaluationReport,
        *,
        expected_version: int,
    ) -> QuestionVersionRecord:
        agg = self._get(question_id)
        v = self._check_version(agg, expected_version)
        if report.version_number != v.version_number:
            raise ConcurrencyConflictError(
                f"Evaluation report version {report.version_number} != current version {v.version_number}."
            )
        # Technical incomplete/error evaluation returns version safely to DRAFT for retry
        # (never falsely marking content as AI_FAILED and never granting AI_VERIFIED).
        if report.decision in {"EVALUATION_INCOMPLETE", "EVALUATION_ERROR"}:
            target: QuestionLifecycleStatus = "DRAFT"
        else:
            target = report.decision  # type: ignore[assignment]
        _assert_transition(v.status, target)
        v.evaluation_report = report
        v.status = target
        agg.audit_log.append(
            {
                "event": f"AI_EVAL_{report.decision}",
                "version": str(v.version_number),
                "score": str(report.weighted_score),
            }
        )
        return v

    def claim_for_human_review(
        self,
        question_id: str,
        *,
        actor: ReviewerActor,
        expected_version: int,
        is_sole_subject_lecturer: bool = False,
    ) -> QuestionVersionRecord:
        agg = self._get(question_id)
        v = self._check_version(agg, expected_version)
        _assert_reviewer_authorized(agg, actor, self.policy, is_sole_subject_lecturer=is_sole_subject_lecturer)
        if v.status == "HUMAN_REVIEWING" and v.claimed_by_reviewer_id and v.claimed_by_reviewer_id != actor.user_id:
            raise ConcurrencyConflictError(
                f"Concurrent review conflict: version {v.version_number} is already claimed by {v.claimed_by_reviewer_id}."
            )
        _assert_transition(v.status, "HUMAN_REVIEWING")
        if v.evaluation_report is None or not v.evaluation_report.hard_gate_passed:
            raise StateTransitionError("Cannot enter Human Review without a passing AI Evaluation Hard Gate.")
        v.status = "HUMAN_REVIEWING"
        v.claimed_by_reviewer_id = actor.user_id
        agg.audit_log.append({"event": "REVIEW_CLAIMED", "version": str(v.version_number), "actor": actor.user_id})
        return v

    def release_review_claim(
        self,
        question_id: str,
        *,
        actor: ReviewerActor,
        expected_version: int,
    ) -> QuestionVersionRecord:
        agg = self._get(question_id)
        v = self._check_version(agg, expected_version)
        if v.status != "HUMAN_REVIEWING":
            raise StateTransitionError(f"Cannot release claim from status {v.status}")
        if v.claimed_by_reviewer_id != actor.user_id:
            raise ReviewAuthorizationError("Only the claiming reviewer can release this review claim.")
        _assert_transition(v.status, "AI_VERIFIED")
        v.status = "AI_VERIFIED"
        v.claimed_by_reviewer_id = None
        agg.audit_log.append({"event": "REVIEW_RELEASED", "version": str(v.version_number), "actor": actor.user_id})
        return v

    def submit_human_review(
        self,
        question_id: str,
        *,
        actor: ReviewerActor,
        expected_version: int,
        decision: ReviewDecision,
        checklist: HumanReviewChecklist,
        comment: str = "",
        is_sole_subject_lecturer: bool = False,
    ) -> HumanReviewRecord:
        agg = self._get(question_id)
        v = self._check_version(agg, expected_version)
        role_at_review = _assert_reviewer_authorized(
            agg, actor, self.policy, is_sole_subject_lecturer=is_sole_subject_lecturer
        )
        if v.status != "HUMAN_REVIEWING":
            raise StateTransitionError(
                f"Cannot submit human review in status {v.status}; must claim AI_VERIFIED version first."
            )
        if v.claimed_by_reviewer_id != actor.user_id:
            raise ConcurrencyConflictError(
                f"Version {v.version_number} is claimed by {v.claimed_by_reviewer_id}, not {actor.user_id}."
            )
        if v.evaluation_report is None:
            raise StateTransitionError("Missing AI EvaluationReport; cannot complete human review.")

        if decision == "APPROVE":
            if not checklist.all_checked():
                raise StateTransitionError(
                    f"Cannot APPROVE: mandatory checklist incomplete ({checklist.missing_items()})."
                )
            has_critical = any(
                r.verdict in {"FAIL", "UNKNOWN"} and (r.severity_if_failed == "CRITICAL" or r.blocks_hard_gate)
                for r in v.evaluation_report.criterion_results
            )
            if not v.evaluation_report.hard_gate_passed or has_critical:
                raise StateTransitionError(
                    "Lecturers CANNOT override unresolved CRITICAL evaluation issues or failed Hard Quality Gate."
                )
            target_status: QuestionLifecycleStatus = "COMPLETE"
        elif decision == "REQUEST_REVISION":
            target_status = "NEEDS_REVISION"
        else:
            target_status = "REJECTED"

        _assert_transition(v.status, target_status)
        rec = HumanReviewRecord(
            review_id=f"rev_{question_id}_v{v.version_number}_{actor.user_id}",
            reviewer_id=actor.user_id,
            question_id=question_id,
            question_version_id=v.question_version_id,
            version_number=v.version_number,
            evaluation_run_id=v.evaluation_report.evaluation_id,
            decision=decision,
            checklist=checklist,
            comment=comment,
            role_at_review=role_at_review,
            applicable_policy_version=self.policy.policy_version,
        )
        v.human_review = rec
        v.status = target_status
        v.claimed_by_reviewer_id = None

        if decision == "APPROVE":
            # Stamp approved Bloom/CLO immutably on the approved snapshot
            v.payload = v.payload.model_copy(
                update={
                    "approved_bloom_level": v.evaluation_report.evaluated_bloom_level or v.payload.generated_bloom_level,
                    "approved_clo_id": v.payload.requested_clo_id or v.payload.proposed_clo_id,
                }
            )
            agg.approved_version_number = v.version_number
            agg.approved_version_id = v.question_version_id
            agg.bank_availability = "ACTIVE"
            agg.suspension_reason = None

        agg.audit_log.append(
            {"event": f"HUMAN_REVIEW_{decision}", "version": str(v.version_number), "actor": actor.user_id}
        )
        return rec

    def create_revision(
        self,
        question_id: str,
        *,
        updated_payload: QuestionV3,
        editor_id: str,
        suspend_active_due_to_critical_error: bool = False,
        suspension_reason: str | None = None,
    ) -> QuestionVersionRecord:
        """Create an immutable new DRAFT version without overwriting any prior or approved snapshot."""
        agg = self._get(question_id)
        cur = agg.current_version()
        if cur.status not in {"COMPLETE", "NEEDS_REVISION", "AI_FAILED"}:
            raise StateTransitionError(f"Cannot spawn new revision from status {cur.status}")

        next_ver = max(agg.versions.keys()) + 1
        new_payload = updated_payload.model_copy(
            update={"version_number": next_ver, "empirical_difficulty": None}
        )
        vid = f"{question_id}:v{next_ver}"
        vrec = QuestionVersionRecord(
            question_version_id=vid,
            question_id=question_id,
            version_number=next_ver,
            status="DRAFT",
            payload=new_payload,
            author_id=editor_id,
        )
        agg.versions[next_ver] = vrec
        agg.current_version_number = next_ver

        if suspend_active_due_to_critical_error and agg.bank_availability == "ACTIVE":
            agg.bank_availability = "SUSPENDED"
            agg.suspension_reason = suspension_reason or "Suspended pending critical domain/source revision."

        agg.audit_log.append(
            {
                "event": "REVISION_CREATED",
                "version": str(next_ver),
                "actor": editor_id,
                "suspended_active": str(suspend_active_due_to_critical_error),
            }
        )
        return vrec

    def suspend_approved_version(self, question_id: str, *, actor_id: str, reason: str) -> QuestionBankAggregate:
        agg = self._get(question_id)
        if agg.approved_version_id is None:
            raise StateTransitionError("No approved version exists to suspend.")
        agg.bank_availability = "SUSPENDED"
        agg.suspension_reason = reason
        agg.audit_log.append({"event": "BANK_SUSPENDED", "actor": actor_id, "reason": reason})
        return agg

    def revoke_source_document_version(self, document_version_id: str, *, actor_id: str, reason: str) -> list[str]:
        """Source revocation handler (Section 36): immediately suspends all active bank entries grounded in revoked doc version."""
        suspended_ids: list[str] = []
        for agg in self._store.values():
            app = agg.approved_version()
            if app and app.payload.document_version_id == document_version_id and agg.bank_availability == "ACTIVE":
                agg.bank_availability = "SUSPENDED"
                agg.suspension_reason = f"Source document {document_version_id} revoked: {reason}"
                agg.audit_log.append({"event": "SOURCE_REVOCATION_SUSPENDED", "actor": actor_id, "reason": reason})
                suspended_ids.append(agg.question_id)
        return suspended_ids

    def query_official_bank(
        self,
        *,
        authorized_subject_ids: set[str],
        subject_id: str | None = None,
        question_type: str | None = None,
        bloom_level: int | None = None,
        language: str | None = None,
    ) -> list[QuestionBankAggregate]:
        """Backend-enforced official Question Bank query (Section 22)."""
        results: list[QuestionBankAggregate] = []
        for agg in self._store.values():
            if not agg.is_official_bank_usable():
                continue
            if agg.subject_id not in authorized_subject_ids:
                continue
            if subject_id and agg.subject_id != subject_id:
                continue
            app = agg.approved_version()
            if app is None:
                continue
            if question_type and app.payload.question_type != question_type:
                continue
            if bloom_level and (app.payload.approved_bloom_level or app.payload.generated_bloom_level) != bloom_level:
                continue
            if language and app.payload.language != language:
                continue
            results.append(agg)
        return results

    def _get(self, question_id: str) -> QuestionBankAggregate:
        if question_id not in self._store:
            raise KeyError(f"Question {question_id} not found")
        return self._store[question_id]

    @staticmethod
    def _check_version(agg: QuestionBankAggregate, expected_version: int) -> QuestionVersionRecord:
        if agg.current_version_number != expected_version:
            raise ConcurrencyConflictError(
                f"Optimistic lock failed: expected version {expected_version}, current is {agg.current_version_number}."
            )
        return agg.current_version()
