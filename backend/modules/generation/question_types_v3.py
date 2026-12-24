"""Standardized V3 Question Taxonomy & Discriminated-Union Schemas (Sections 12, 13, 14).

Supports all 7 QBankCTU question types with strict Pydantic v2 validation:
- TYPE-01: Single Best Answer (trac_nghiem)
- TYPE-02: Multiple Response (nhieu_dap_an)
- TYPE-03: True/False (dung_sai)
- TYPE-04: Fill-in-the-blank (dien_khuyet) — distinguishing constructed_response vs gap_match
- TYPE-05: Matching (ghep_cot) — with reuse policy & unambiguous bijection/mapping
- TYPE-06: Ordering (sap_xep) — with accepted_permutations & precedence_constraints
- TYPE-07: Scenario-based Question (tinh_huong) — single_choice or multiple_response interaction
"""
from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field, model_validator

QuestionTypeCode = Literal[
    "TYPE-01",
    "TYPE-02",
    "TYPE-03",
    "TYPE-04",
    "TYPE-05",
    "TYPE-06",
    "TYPE-07",
]

LEGACY_SLUG_TO_TYPE_CODE: dict[str, QuestionTypeCode] = {
    "trac_nghiem": "TYPE-01",
    "nhieu_dap_an": "TYPE-02",
    "dung_sai": "TYPE-03",
    "dien_khuyet": "TYPE-04",
    "ghep_cot": "TYPE-05",
    "sap_xep": "TYPE-06",
    "tinh_huong": "TYPE-07",
}

TYPE_CODE_TO_LEGACY_SLUG: dict[QuestionTypeCode, str] = {
    v: k for k, v in LEGACY_SLUG_TO_TYPE_CODE.items()
}

# Revised Bloom's Taxonomy allowed levels per standardized question type (Sections 12.8 & 13).
# Deliberately does NOT claim objective MCQ formats validly assess Level 6 (Create).
ALLOWED_BLOOM_BY_TYPE: dict[QuestionTypeCode, tuple[int, ...]] = {
    "TYPE-01": (1, 2, 3, 4, 5),
    "TYPE-02": (1, 2, 3, 4, 5),
    "TYPE-03": (1, 2, 3),
    "TYPE-04": (1, 2, 3),
    "TYPE-05": (1, 2, 3),
    "TYPE-06": (2, 3, 4),
    "TYPE-07": (3, 4, 5),
}

KnowledgeDimension = Literal["FACTUAL", "CONCEPTUAL", "PROCEDURAL", "METACOGNITIVE"]
PredictedDifficulty = Literal["EASY", "MEDIUM", "HARD"]
QuestionLanguage = Literal["vi", "en"]


class ResolvedEvidenceRef(BaseModel):
    handle: str  # E1, E2, ...
    document_version_id: str
    block_id: str
    chunk_id: str
    source_span_ids: list[str] = Field(min_length=1)
    exact_source_text: str
    content_hash: str
    page_numbers: list[int] = Field(default_factory=list)


class ChoiceOption(BaseModel):
    option_id: str  # e.g., "A", "B", "C", "D"
    text: str = Field(min_length=1)
    rationale: str = ""
    distractor_strategy: str | None = None


class NormalizationPolicy(BaseModel):
    case_sensitive: bool = False
    strip_whitespace: bool = True
    ignore_punctuation: bool = True
    normalize_unicode_nfc: bool = True
    numeric_tolerance: float | None = None
    unit_equivalents: list[str] = Field(default_factory=list)


class BaseQuestionV3(BaseModel):
    question_id: str
    version_number: int = Field(default=1, ge=1)
    subject_id: str
    document_version_id: str
    blueprint_item_id: str | None = None
    knowledge_unit_ids: list[str] = Field(min_length=1)
    language: QuestionLanguage = "vi"

    stem: str = Field(min_length=5)
    explanation: str = Field(min_length=5)
    source_evidence_handles: list[str] = Field(min_length=1)
    resolved_evidences: list[ResolvedEvidenceRef] = Field(default_factory=list)

    # Revised Bloom's Taxonomy provenance (Section 13)
    requested_bloom_level: int = Field(ge=1, le=6)
    generated_bloom_level: int = Field(ge=1, le=6)
    evaluated_bloom_level: int | None = Field(default=None, ge=1, le=6)
    approved_bloom_level: int | None = Field(default=None, ge=1, le=6)
    bloom_evaluation_reason: str = ""
    knowledge_dimension: KnowledgeDimension = "CONCEPTUAL"

    # CLO alignment provenance (Section 9.3)
    requested_clo_id: str | None = None
    proposed_clo_id: str | None = None
    evaluated_clo_id: str | None = None
    approved_clo_id: str | None = None

    # Difficulty separation (Section 14): empirical_difficulty MUST stay None until learner data exists
    predicted_difficulty: PredictedDifficulty = "MEDIUM"
    empirical_difficulty: float | None = None
    score_weight: float = Field(default=1.0, gt=0.0)

    # Shuffling & immutability metadata
    shuffle_locked: bool = False
    generation_metadata: dict[str, Any] = Field(default_factory=dict)


class SingleBestAnswerQuestion(BaseQuestionV3):
    question_type: Literal["TYPE-01"] = "TYPE-01"
    options: list[ChoiceOption] = Field(min_length=3, max_length=6)
    correct_option_id: str

    @model_validator(mode="after")
    def _validate_single_key(self) -> SingleBestAnswerQuestion:
        ids = [o.option_id for o in self.options]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate option_id in TYPE-01 options")
        if self.correct_option_id not in ids:
            raise ValueError(f"correct_option_id {self.correct_option_id!r} not in options {ids}")
        return self


class MultipleResponseQuestion(BaseQuestionV3):
    question_type: Literal["TYPE-02"] = "TYPE-02"
    options: list[ChoiceOption] = Field(min_length=3, max_length=8)
    correct_option_ids: list[str] = Field(min_length=2)
    scoring_policy: Literal["ALL_OR_NOTHING", "PARTIAL_CREDIT_NO_PENALTY", "PARTIAL_CREDIT_WITH_PENALTY"] = (
        "PARTIAL_CREDIT_WITH_PENALTY"
    )
    min_correct_policy: int = Field(default=2, ge=1)

    @model_validator(mode="after")
    def _validate_multi_keys(self) -> MultipleResponseQuestion:
        ids = [o.option_id for o in self.options]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate option_id in TYPE-02 options")
        correct_set = set(self.correct_option_ids)
        if len(correct_set) != len(self.correct_option_ids) or len(correct_set) < self.min_correct_policy:
            raise ValueError("TYPE-02 requires distinct correct options meeting policy")
        if not correct_set.issubset(set(ids)):
            raise ValueError("correct_option_ids contains unknown option_id")
        if len(correct_set) == len(ids):
            raise ValueError("TYPE-02 cannot have ALL options correct by default (must include >=1 distractor)")
        return self


class TrueFalseQuestion(BaseQuestionV3):
    question_type: Literal["TYPE-03"] = "TYPE-03"
    correct_boolean: bool
    false_basis_explanation: str | None = None
    shuffle_locked: bool = True

    @model_validator(mode="after")
    def _validate_false_basis(self) -> TrueFalseQuestion:
        if self.correct_boolean is False and not (self.false_basis_explanation or self.explanation).strip():
            raise ValueError("TYPE-03 False items must provide evidence-grounded contradiction explanation")
        return self


class FillInTheBlankQuestion(BaseQuestionV3):
    question_type: Literal["TYPE-04"] = "TYPE-04"
    interaction_mode: Literal["constructed_response", "gap_match"] = "constructed_response"
    accepted_answers: list[str] = Field(min_length=1)
    normalization_policy: NormalizationPolicy = Field(default_factory=NormalizationPolicy)
    word_bank: list[str] | None = None

    @model_validator(mode="after")
    def _validate_fib_mode(self) -> FillInTheBlankQuestion:
        if not all(ans.strip() for ans in self.accepted_answers):
            raise ValueError("Empty fill answer")
        if self.interaction_mode == "gap_match":
            if not self.word_bank or len(self.word_bank) < 2:
                raise ValueError("TYPE-04 gap_match requires a word_bank with at least 2 choices")
            if len(set(self.word_bank)) != len(self.word_bank) or not all(x.strip() for x in self.word_bank):
                raise ValueError("Gap choices must be distinct and nonempty")
            if not all(ans in self.word_bank for ans in self.accepted_answers):
                raise ValueError("TYPE-04 gap_match word_bank must include every accepted answer")
        return self


class MatchingItem(BaseModel):
    item_id: str
    text: str = Field(min_length=1)


class MatchingQuestion(BaseQuestionV3):
    question_type: Literal["TYPE-05"] = "TYPE-05"
    left_items: list[MatchingItem] = Field(min_length=2)
    right_items: list[MatchingItem] = Field(min_length=2)
    correct_pairs: dict[str, str] = Field(min_length=2)
    allow_reuse: bool = False

    @model_validator(mode="after")
    def _validate_matching(self) -> MatchingQuestion:
        left_ids = {i.item_id for i in self.left_items}
        right_ids = {i.item_id for i in self.right_items}
        if len(left_ids) != len(self.left_items) or len(right_ids) != len(self.right_items):
            raise ValueError("Duplicate item id in matching")
        if set(self.correct_pairs.keys()) != left_ids:
            raise ValueError("TYPE-05 correct_pairs keys must match all left_items")
        if not set(self.correct_pairs.values()).issubset(right_ids):
            raise ValueError("TYPE-05 correct_pairs references unknown right_item")
        if not self.allow_reuse and len(set(self.correct_pairs.values())) != len(self.correct_pairs):
            raise ValueError("TYPE-05 allow_reuse=False forbids mapping multiple left_items to the same right_item")
        return self


class OrderingQuestion(BaseQuestionV3):
    question_type: Literal["TYPE-06"] = "TYPE-06"
    items: list[MatchingItem] = Field(min_length=3)
    correct_order: list[str] = Field(min_length=3)
    accepted_permutations: list[list[str]] = Field(default_factory=list)
    precedence_constraints: list[tuple[str, str]] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_ordering(self) -> OrderingQuestion:
        item_ids = [i.item_id for i in self.items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("Duplicate item_id in TYPE-06 items")
        if set(self.correct_order) != set(item_ids) or len(self.correct_order) != len(item_ids):
            raise ValueError("TYPE-06 correct_order must be an exact permutation of items")
        for a, b in self.precedence_constraints:
            if a not in item_ids or b not in item_ids or any(
                a not in seq or b not in seq or seq.index(a) >= seq.index(b)
                for seq in [self.correct_order, *self.accepted_permutations]
            ):
                raise ValueError("Invalid or conflicting ordering constraints")
        for perm in self.accepted_permutations:
            if set(perm) != set(item_ids) or len(perm) != len(item_ids):
                raise ValueError("Every accepted_permutation must be a valid permutation of items")
        return self


class ScenarioBasedQuestion(BaseQuestionV3):
    question_type: Literal["TYPE-07"] = "TYPE-07"
    stimulus: str = Field(min_length=20)
    response_interaction: Literal["single_choice", "multiple_response"] = "single_choice"
    options: list[ChoiceOption] = Field(min_length=3, max_length=8)
    correct_option_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_scenario(self) -> ScenarioBasedQuestion:
        ids = {o.option_id for o in self.options}
        if len(ids) != len(self.options):
            raise ValueError("Duplicate option_id in TYPE-07 options")
        if not set(self.correct_option_ids).issubset(ids):
            raise ValueError("TYPE-07 correct_option_ids references unknown option")
        if self.response_interaction == "single_choice" and len(self.correct_option_ids) != 1:
            raise ValueError("TYPE-07 single_choice requires exactly 1 correct_option_id")
        if self.response_interaction == "multiple_response":
            if len(self.correct_option_ids) < 2 or len(self.correct_option_ids) >= len(self.options):
                raise ValueError("TYPE-07 multiple_response requires >=2 correct options and >=1 distractor")
        return self


QuestionV3 = Annotated[
    Union[
        SingleBestAnswerQuestion,
        MultipleResponseQuestion,
        TrueFalseQuestion,
        FillInTheBlankQuestion,
        MatchingQuestion,
        OrderingQuestion,
        ScenarioBasedQuestion,
    ],
    Field(discriminator="question_type"),
]
