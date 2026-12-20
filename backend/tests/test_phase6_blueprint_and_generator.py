"""Phase 6 tests: CP-SAT Question Blueprint, 7 Question Types, Evidence-First Generator & Prompt Fixes."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.models import DocumentUnit, ParsedDocument, ParseContext
from modules.documents.ingest.parsers.common import make_block
from modules.generation.blueprint import BlueprintRequest, solve_question_blueprint
from modules.generation.generator_v3 import (
    EvidenceFirstGenerator,
    SemanticQuestionDeduplicator,
    balance_answer_positions,
    build_evidence_first_prompts,
)
from modules.generation.question_types_v3 import (
    ChoiceOption,
    FillInTheBlankQuestion,
    MatchingItem,
    MatchingQuestion,
    MultipleResponseQuestion,
    OrderingQuestion,
    QuestionV3,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)
from modules.knowledge import OfficialCLO, build_global_knowledge_map
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope
from modules.rag.parent_child import build_parent_child_chunks


def _sample_canonical_and_gkm():
    ctx = ParseContext(
        document_id="doc-econ-1",
        source_file_name="microeconomics.md",
        source_uri="/uploads/microeconomics.md",
        mime_type="text/markdown",
        document_type="md",
    )
    blocks = [
        make_block(ctx, location_key="b0", index=0, block_type="heading", content="Chương 1: Cung và Cầu", source_location={"line": 1}, extractor="md", extraction_method="md", structured_content={"heading_level": 1}),
        make_block(ctx, location_key="b1", index=1, block_type="prose", content="Quy luật cầu phát biểu rằng khi giá hàng hóa tăng và các yếu tố khác không đổi thì lượng cầu giảm.", source_location={"line": 3}, extractor="md", extraction_method="md"),
        make_block(ctx, location_key="b2", index=2, block_type="heading", content="Chương 2: Độ co giãn", source_location={"line": 6}, extractor="md", extraction_method="md", structured_content={"heading_level": 1}),
        make_block(ctx, location_key="b3", index=3, block_type="formula", content="Ed = (%ΔQ) / (%ΔP)", source_location={"line": 8}, extractor="md", extraction_method="md"),
        make_block(ctx, location_key="b4", index=4, block_type="prose", content="Trong đó %ΔQ là phần trăm thay đổi lượng cầu và %ΔP là phần trăm thay đổi mức giá.", source_location={"line": 10}, extractor="md", extraction_method="md"),
    ]
    parsed = ParsedDocument(
        document_id="doc-econ-1",
        document_type="md",
        source_file_name="microeconomics.md",
        source_uri="/uploads/microeconomics.md",
        units=[DocumentUnit(unit_number=1, page_number=None, raw_text="\n".join(b.content for b in blocks), content_blocks=blocks)],
    )
    canonical = build_canonical_document(parsed, document_version_id="ver-econ-1")
    clos = [
        OfficialCLO(clo_id="clo-1", clo_code="CLO1", description="Giải thích quy luật cung cầu và độ co giãn theo giá", bloom_target_min=1, bloom_target_max=4, keywords=["cầu", "giá", "co giãn"]),
    ]
    gkm = build_global_knowledge_map(canonical, official_clos=clos)
    return canonical, gkm, clos


def test_all_seven_standardized_question_type_schemas():
    adapter = TypeAdapter(QuestionV3)
    base = dict(
        subject_id="subj-1",
        document_version_id="ver-1",
        knowledge_unit_ids=["ku-1"],
        language="vi",
        explanation="Giải thích có dẫn chứng từ tài liệu nguồn.",
        source_evidence_handles=["E1"],
        requested_bloom_level=2,
        generated_bloom_level=2,
    )

    q1 = adapter.validate_python(
        {
            **base,
            "question_id": "q1",
            "question_type": "TYPE-01",
            "stem": "Khi giá tăng và các yếu tố khác không đổi, lượng cầu thay đổi thế nào?",
            "options": [
                {"option_id": "A", "text": "Giảm xuống", "rationale": "Đúng theo quy luật cầu"},
                {"option_id": "B", "text": "Tăng lên", "rationale": "Ngược quy luật cầu"},
                {"option_id": "C", "text": "Không đổi", "rationale": "Chỉ đúng khi co giãn bằng 0"},
                {"option_id": "D", "text": "Bằng không", "rationale": "Không có cơ sở"},
            ],
            "correct_option_id": "A",
        }
    )
    assert isinstance(q1, SingleBestAnswerQuestion)

    q2 = adapter.validate_python(
        {
            **base,
            "question_id": "q2",
            "question_type": "TYPE-02",
            "stem": "Chọn hai yếu tố ảnh hưởng đến độ co giãn của cầu theo giá:",
            "options": [
                {"option_id": "A", "text": "Mức độ sẵn có của hàng hóa thay thế"},
                {"option_id": "B", "text": "Tỷ trọng chi tiêu trong thu nhập"},
                {"option_id": "C", "text": "Màu sắc logo doanh nghiệp"},
            ],
            "correct_option_ids": ["A", "B"],
        }
    )
    assert isinstance(q2, MultipleResponseQuestion)
    # Reject all-correct TYPE-02
    with pytest.raises(ValidationError):
        MultipleResponseQuestion(
            **base,
            question_id="q2-bad",
            stem="Chọn tất cả phương án đúng về quy luật cầu:",
            options=[
                ChoiceOption(option_id="A", text="1"),
                ChoiceOption(option_id="B", text="2"),
                ChoiceOption(option_id="C", text="3"),
            ],
            correct_option_ids=["A", "B", "C"],
        )

    q3 = adapter.validate_python(
        {
            **base,
            "question_id": "q3",
            "question_type": "TYPE-03",
            "stem": "Khi giá tăng và ceteris paribus, lượng cầu sẽ tăng theo.",
            "correct_boolean": False,
            "false_basis_explanation": "Theo quy luật cầu, lượng cầu giảm khi giá tăng.",
        }
    )
    assert isinstance(q3, TrueFalseQuestion)

    # TYPE-04 distinguishes constructed_response vs gap_match
    q4a = adapter.validate_python(
        {
            **base,
            "question_id": "q4a",
            "question_type": "TYPE-04",
            "interaction_mode": "constructed_response",
            "stem": "Độ co giãn của cầu theo giá bằng %ΔQ chia cho ___.",
            "accepted_answers": ["%ΔP", "phần trăm thay đổi giá"],
        }
    )
    assert isinstance(q4a, FillInTheBlankQuestion) and q4a.interaction_mode == "constructed_response"
    with pytest.raises(ValidationError):
        FillInTheBlankQuestion(
            **base,
            question_id="q4-bad",
            interaction_mode="gap_match",
            stem="Điền vào chỗ trống ___.",
            accepted_answers=["%ΔP"],
            word_bank=None,
        )

    q5 = adapter.validate_python(
        {
            **base,
            "question_id": "q5",
            "question_type": "TYPE-05",
            "stem": "Ghép khái niệm với công thức tương ứng.",
            "left_items": [MatchingItem(item_id="1", text="Độ co giãn"), MatchingItem(item_id="2", text="Doanh thu")],
            "right_items": [MatchingItem(item_id="a", text="%ΔQ/%ΔP"), MatchingItem(item_id="b", text="P × Q")],
            "correct_pairs": {"1": "a", "2": "b"},
        }
    )
    assert isinstance(q5, MatchingQuestion)

    q6 = adapter.validate_python(
        {
            **base,
            "question_id": "q6",
            "question_type": "TYPE-06",
            "stem": "Sắp xếp các bước phân tích cân bằng thị trường.",
            "items": [
                MatchingItem(item_id="s1", text="Xác định đường cầu và cung ban đầu"),
                MatchingItem(item_id="s2", text="Xác định hướng dịch chuyển"),
                MatchingItem(item_id="s3", text="Tìm điểm cân bằng mới"),
            ],
            "correct_order": ["s1", "s2", "s3"],
        }
    )
    assert isinstance(q6, OrderingQuestion)

    q7 = adapter.validate_python(
        {
            **base,
            "question_id": "q7",
            "question_type": "TYPE-07",
            "requested_bloom_level": 3,
            "generated_bloom_level": 3,
            "stimulus": "Giá cà phê tại thị trường địa phương tăng 10% làm lượng cầu giảm 20% trong khi các yếu tố khác không đổi.",
            "stem": "Độ co giãn của cầu theo giá trong tình huống trên là bao nhiêu?",
            "response_interaction": "single_choice",
            "options": [
                {"option_id": "A", "text": "-2"},
                {"option_id": "B", "text": "-0.5"},
                {"option_id": "C", "text": "0.5"},
                {"option_id": "D", "text": "-10"},
            ],
            "correct_option_ids": ["A"],
        }
    )
    assert isinstance(q7, ScenarioBasedQuestion)


def test_blueprint_solver_feasible_infeasible_and_partial():
    _, gkm, clos = _sample_canonical_and_gkm()

    # 1. Feasible solve covering both chapters
    req_ok = BlueprintRequest(
        subject_id="subj-econ",
        document_version_id="ver-econ-1",
        total_questions=3,
        allowed_question_types=["TYPE-01", "TYPE-03", "TYPE-04"],
        type_quotas={"TYPE-01": 1, "TYPE-03": 1, "TYPE-04": 1},
        bloom_quotas={1: 1, 2: 1, 3: 1},
    )
    sol_ok = solve_question_blueprint(req_ok, gkm.knowledge_units, official_clos=clos)
    assert sol_ok.status == "FEASIBLE"
    assert sol_ok.allocated_total == 3
    assert sol_ok.coverage_summary["unique_sections"] == 2

    # 2. Infeasible: Bloom 6 (Create) requested for TYPE-01 (MCQ) — MUST NOT silently drop constraint!
    req_bloom6 = BlueprintRequest(
        subject_id="subj-econ",
        document_version_id="ver-econ-1",
        total_questions=2,
        allowed_question_types=["TYPE-01"],
        bloom_quotas={6: 1},
    )
    sol_bloom6 = solve_question_blueprint(req_bloom6, gkm.knowledge_units, official_clos=clos)
    assert sol_bloom6.status == "INFEASIBLE"
    assert sol_bloom6.conflicting_constraints
    assert sol_bloom6.adjustment_suggestions

    # 3. Over-capacity with allow_partial=True returns PARTIALLY_FEASIBLE instead of fabricating items
    req_over = BlueprintRequest(
        subject_id="subj-econ",
        document_version_id="ver-econ-1",
        total_questions=50,
        allowed_question_types=["TYPE-01"],
        allow_partial=True,
    )
    sol_partial = solve_question_blueprint(req_over, gkm.knowledge_units, official_clos=clos)
    assert sol_partial.status == "PARTIALLY_FEASIBLE"
    assert 0 < sol_partial.allocated_total < 50
    assert sol_partial.conflicting_constraints


class _StubLLM:
    model_name = "qwen3.5:4b"
    model_family = "qwen3.5"

    def __init__(self, responses: list[dict]):
        self._responses = list(responses)

    def generate_json(self, system_prompt: str, user_prompt: str, schema: dict) -> dict:
        return self._responses.pop(0)


def test_evidence_first_generator_rejects_fabricated_citation_and_duplicates():
    canonical, gkm, clos = _sample_canonical_and_gkm()
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(build_parent_child_chunks(canonical), subject_id="subj-econ")
    scope = RetrievalScope(allowed_document_version_ids=["ver-econ-1"], subject_id="subj-econ")

    sol = solve_question_blueprint(
        BlueprintRequest(subject_id="subj-econ", document_version_id="ver-econ-1", total_questions=3, allowed_question_types=["TYPE-01"]),
        gkm.knowledge_units,
        official_clos=clos,
    )
    ku_map = {ku.knowledge_unit_id: ku for ku in gkm.knowledge_units}

    valid_q = {
        "question_id": "q-valid-1",
        "question_type": "TYPE-01",
        "stem": "Theo quy luật cầu, khi giá hàng hóa tăng và các yếu tố khác không đổi thì lượng cầu thay đổi ra sao?",
        "options": [
            {"option_id": "A", "text": "Lượng cầu giảm"},
            {"option_id": "B", "text": "Lượng cầu tăng"},
            {"option_id": "C", "text": "Lượng cầu không đổi"},
            {"option_id": "D", "text": "Đường cung dịch sang trái"},
        ],
        "correct_option_id": "A",
        "explanation": "Quy luật cầu nêu rõ giá tăng làm lượng cầu giảm khi các yếu tố khác không đổi.",
        "source_evidence_handles": ["E1"],
        "generated_bloom_level": 2,
    }
    fabricated_q = {**valid_q, "question_id": "q-fab-2", "stem": "Một câu hỏi khác có mã dẫn chứng bịa đặt?", "source_evidence_handles": ["E99"]}
    duplicate_q = {**valid_q, "question_id": "q-dup-3"}

    gen = EvidenceFirstGenerator(
        retriever=retriever,
        llm_client=_StubLLM([valid_q, fabricated_q, duplicate_q]),
        deduplicator=SemanticQuestionDeduplicator(),
    )

    o1 = gen.generate_for_blueprint_item(sol.items[0], ku_map[sol.items[0].knowledge_unit_id], scope=scope, language="vi")
    assert o1.status == "GENERATED_DRAFT"
    assert o1.question is not None
    assert o1.question.empirical_difficulty is None
    assert o1.question.resolved_evidences[0].handle == "E1"

    # Fabricated handle E99 must be REJECTED (never silently swapped to E1!)
    o2 = gen.generate_for_blueprint_item(sol.items[1], ku_map[sol.items[1].knowledge_unit_id], scope=scope, language="vi")
    assert o2.status == "REJECTED_FABRICATED_CITATION"
    assert o2.question is None

    # Exact duplicate must be REJECTED (zero keep_duplicates bypass!)
    o3 = gen.generate_for_blueprint_item(sol.items[2], ku_map[sol.items[2].knowledge_unit_id], scope=scope, language="vi")
    assert o3.status == "REJECTED_DUPLICATE"
    assert o3.question is None


def test_answer_position_balancer_eliminates_b_bias_and_respects_shuffle_lock():
    biased = []
    for i in range(12):
        biased.append(
            SingleBestAnswerQuestion(
                question_id=f"q-{i}",
                subject_id="subj-1",
                document_version_id="ver-1",
                knowledge_unit_ids=["ku-1"],
                stem=f"Câu hỏi kiểm tra cân bằng vị trí đáp án số {i}?",
                explanation="Giải thích hợp lệ.",
                source_evidence_handles=["E1"],
                requested_bloom_level=2,
                generated_bloom_level=2,
                options=[
                    ChoiceOption(option_id="A", text="Nhiễu 1", rationale="Sai"),
                    ChoiceOption(option_id="B", text="Đáp án đúng thực sự", rationale="Đúng"),
                    ChoiceOption(option_id="C", text="Nhiễu 2", rationale="Sai"),
                    ChoiceOption(option_id="D", text="Nhiễu 3", rationale="Sai"),
                ],
                correct_option_id="B",
                shuffle_locked=(i == 11),
            )
        )
    balanced = balance_answer_positions(biased, seed=7)
    # Item 11 was shuffle_locked -> MUST stay at B
    assert balanced[11].correct_option_id == "B"
    # Unlocked 11 items distributed evenly across A/B/C/D (max count 3, min count 2)
    counts = Counter(q.correct_option_id for q in balanced[:11])
    assert set(counts.keys()) == {"A", "B", "C", "D"}
    assert max(counts.values()) <= 3
    # Every question's correct_option_id still points to "Đáp án đúng thực sự"!
    for q in balanced:
        correct_opt = next(o for o in q.options if o.option_id == q.correct_option_id)
        assert correct_opt.text == "Đáp án đúng thực sự"
        assert correct_opt.rationale == "Đúng"


def test_v3_prompt_builder_domain_neutral_and_evidence_grounded():
    canonical, gkm, _ = _sample_canonical_and_gkm()
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(build_parent_child_chunks(canonical), subject_id="subj-econ")
    scope = RetrievalScope(allowed_document_version_ids=["ver-econ-1"], subject_id="subj-econ")
    ku = gkm.knowledge_units[0]
    req = BlueprintRequest(
        subject_id="subj-econ",
        document_version_id="ver-econ-1",
        total_questions=1,
        allowed_question_types=["TYPE-01"],
    )
    bp = solve_question_blueprint(req, gkm.knowledge_units)
    ev_res = retriever.retrieve(ku.concept, scope=scope, top_k=2)
    sys_p, user_p = build_evidence_first_prompts(bp.items[0], ku, ev_res.evidences, language="vi")
    assert "Công nghệ thông tin" not in sys_p
    assert "E1" in user_p
    assert "TYPE-01" in user_p

def test_language_contract_rejects_clear_mismatch_but_keeps_quoted_examples():
    from modules.generation.generator_v3 import clear_language_mismatch

    assert clear_language_mismatch("Các nguyên tắc nào đúng với cấu trúc này?", "en")
    assert clear_language_mismatch("Which of the following statements is true?", "vi")
    assert not clear_language_mismatch('Which rule explains “các thao tác nào được chọn” in this example?', "en")
    assert not clear_language_mismatch("Hãy mô tả phép toán FOR UPDATE SKIP LOCKED.", "vi")
