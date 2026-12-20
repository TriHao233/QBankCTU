"""P0-C Real Binary Exam Export, Spec-Compliant Moodle XML/GIFT, Per-Variant & Zero-Leakage Tests.

Verifies all Section 6 requirements of FINAL_FIX_AND_CLEANUP_PROMPT:
- Real binary %PDF- generated via ReportLab + Unicode fonts, parsed & verified with pypdf (0 answer leakage).
- Real binary PK/OOXML .docx generated via python-docx, reopened & verified (0 answer leakage).
- Spec-compliant Moodle XML for TYPE-01, TYPE-02, TYPE-03, TYPE-04, TYPE-05, TYPE-07 (0 empty multichoice, XSS-sanitized).
- Spec-compliant Moodle GIFT for compatible types.
- TYPE-06 Ordering strictly blocked with EXPORT_INCOMPATIBLE on MOODLE_XML and MOODLE_GIFT.
- Multi-variant (101 vs 102) exports preserve exact per-variant shuffling, keys, and distinct SHA-256 hashes.
- Historical exam snapshot immutability after source question modification.
"""
from __future__ import annotations

import hashlib
import io
import xml.etree.ElementTree as ET

from docx import Document
from pypdf import PdfReader

from modules.evaluation.blind_solver import BlindComparisonOutcome, BlindSolverResult
from modules.evaluation.evidence_verifier import EvidenceVerificationReport
from modules.evaluation.scoring_engine import EvaluationReport
from modules.exams.blueprint_v3 import (
    ExamBlueprintRequest,
    assemble_exam_from_bank,
    export_exam,
    generate_multi_code_variants,
)
from modules.generation.question_types_v3 import (
    ChoiceOption,
    FillInTheBlankQuestion,
    MatchingItem,
    MatchingQuestion,
    MultipleResponseQuestion,
    OrderingQuestion,
    QuestionV3,
    ResolvedEvidenceRef,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)
from modules.questions.state_machine_v3 import (
    HumanReviewChecklist,
    HumanReviewRecord,
    QuestionBankAggregate,
    QuestionVersionRecord,
)


def _wrap_complete_aggregate(q: QuestionV3) -> QuestionBankAggregate:
    ev = EvaluationReport(
        evaluation_id=f"ev_{q.question_id}",
        question_id=q.question_id,
        version_number=1,
        generator_model="qwen3.5:4b",
        generator_family="qwen3.5",
        evaluator_model="gemma3:4b",
        evaluator_family="gemma3",
        blind_solver_result=BlindSolverResult(
            question_id=q.question_id,
            version_number=1,
            evaluator_model="gemma3:4b",
            evaluator_family="gemma3",
            solvability_status="SOLVED",
            solved_response="A",
            reasoning="Verified",
        ),
        blind_comparison=BlindComparisonOutcome(agrees_with_key=True, solvability_status="SOLVED"),
        evidence_report=EvidenceVerificationReport(
            verdict="SUPPORTED",
            entailment="SUPPORTED",
            contradiction="NONE_DETECTED",
            sufficiency="SUFFICIENT",
            verifier_method="model_b_semantic_entailment",
            coverage_ratio=1.0,
            loops_executed=1,
        ),
        criterion_results=[],
        issues=[],
        group_scores={},
        weighted_score=96.0,
        hard_gate_passed=True,
        hard_gate_blockers=[],
        decision="AI_VERIFIED",
    )
    hr = HumanReviewRecord(
        review_id=f"rev_{q.question_id}",
        reviewer_id="teacher-lead-1",
        question_id=q.question_id,
        question_version_id=f"qv_{q.question_id}_v1",
        version_number=1,
        evaluation_run_id=ev.evaluation_id,
        decision="APPROVE",
        checklist=HumanReviewChecklist(
            verified_correct_answer=True,
            verified_source_evidence=True,
            verified_unambiguous_stem=True,
            verified_options_and_distractors=True,
            verified_clo_alignment=True,
            verified_bloom_and_predicted_difficulty=True,
            approved_for_designated_scope=True,
        ),
        comment="Automated workflow test approval",
        role_at_review="PHU_TRACH",
        applicable_policy_version="sod_policy_v3.0",
    )
    ver = QuestionVersionRecord(
        question_version_id=f"qv_{q.question_id}_v1",
        question_id=q.question_id,
        version_number=1,
        status="COMPLETE",
        payload=q,
        author_id="teacher-author-1",
        evaluation_report=ev,
        human_review=hr,
    )
    return QuestionBankAggregate(
        question_id=q.question_id,
        subject_id=q.subject_id,
        author_id="teacher-author-1",
        current_version_number=1,
        approved_version_number=1,
        approved_version_id=ver.question_version_id,
        bank_availability="ACTIVE",
        versions={1: ver},
    )


def _build_all_7_questions() -> list[QuestionV3]:
    ev_ref = ResolvedEvidenceRef(
        handle="E1",
        document_version_id="dver-1",
        block_id="blk-1",
        chunk_id="chk-1",
        source_span_ids=["span-1"],
        exact_source_text="Nguồn học liệu chuẩn về cấu trúc dữ liệu và hệ thống phân tán.",
        content_hash="a" * 64,
    )
    common = dict(
        version_number=1,
        subject_id="subj-ct177",
        document_version_id="dver-1",
        knowledge_unit_ids=["ku-1"],
        language="vi",
        source_evidence_handles=["E1"],
        resolved_evidences=[ev_ref],
        requested_bloom_level=2,
        generated_bloom_level=2,
    )
    return [
        SingleBestAnswerQuestion(
            **common,
            question_id="q-type01",
            stem="Cấu trúc dữ liệu ngăn xếp (Stack) hoạt động theo nguyên tắc nào <script>alert(1)</script>?",
            options=[
                ChoiceOption(option_id="A", text="Vào sau ra trước (LIFO)", rationale="SECRET_RATIONALE_T1_A"),
                ChoiceOption(option_id="B", text="Vào trước ra trước (FIFO)", rationale="SECRET_RATIONALE_T1_B"),
                ChoiceOption(option_id="C", text="Truy cập ngẫu nhiên theo chỉ mục", rationale="SECRET_RATIONALE_T1_C"),
                ChoiceOption(option_id="D", text="Sắp xếp theo khóa băm động", rationale="SECRET_RATIONALE_T1_D"),
            ],
            correct_option_id="A",
            explanation="SECRET_EXPLANATION_T1_LIFO",
        ),
        MultipleResponseQuestion(
            **common,
            question_id="q-type02",
            stem="Chọn TẤT CẢ các cơ chế đảm bảo độ tin cậy của hàng đợi công việc PostgreSQL V3:",
            options=[
                ChoiceOption(option_id="A", text="Khóa dòng FOR UPDATE SKIP LOCKED", rationale="SECRET_RAT_T2_A"),
                ChoiceOption(option_id="B", text="Mã rào đơn điệu fencing_token", rationale="SECRET_RAT_T2_B"),
                ChoiceOption(option_id="C", text="Tắt hoàn toàn cơ chế ACID", rationale="SECRET_RAT_T2_C"),
                ChoiceOption(option_id="D", text="Lưu trạng thái hoàn toàn trong RAM", rationale="SECRET_RAT_T2_D"),
            ],
            correct_option_ids=["A", "B"],
            scoring_policy="PARTIAL_CREDIT_WITH_PENALTY",
            explanation="SECRET_EXPLANATION_T2",
        ),
        TrueFalseQuestion(
            **common,
            question_id="q-type03",
            stem="Trong mô hình QBankCTU V3, tài khoản Admin được phép tự ý phê duyệt câu hỏi thành COMPLETE.",
            correct_boolean=False,
            false_basis_explanation="SECRET_FALSE_BASIS_T3_ADMIN_FORBIDDEN",
            explanation="SECRET_EXPLANATION_T3",
        ),
        FillInTheBlankQuestion(
            **common,
            question_id="q-type04",
            interaction_mode="constructed_response",
            stem="Thuật toán kết hợp thứ hạng giữa truy xuất dày đặc và BM25 được gọi là ___.",
            accepted_answers=["SECRET_KEY_RRF", "Reciprocal Rank Fusion"],
            explanation="SECRET_EXPLANATION_T4",
        ),
        MatchingQuestion(
            **common,
            question_id="q-type05",
            stem="Ghép cấu trúc dữ liệu ở Cột A với tính chất tương ứng ở Cột B:",
            left_items=[
                MatchingItem(item_id="L1", text="Ngăn xếp (Stack)"),
                MatchingItem(item_id="L2", text="Hàng đợi (Queue)"),
            ],
            right_items=[
                MatchingItem(item_id="R1", text="Nguyên lý LIFO"),
                MatchingItem(item_id="R2", text="Nguyên lý FIFO"),
                MatchingItem(item_id="R3", text="Đồ thị có hướng không chu trình"),
            ],
            correct_pairs={"L1": "R1", "L2": "R2"},
            explanation="SECRET_EXPLANATION_T5",
        ),
        OrderingQuestion(
            **common,
            question_id="q-type06",
            stem="Sắp xếp đúng thứ tự các bước trong quy trình kiểm định QBankCTU V3:",
            items=[
                MatchingItem(item_id="1", text="Phê duyệt ngân hàng (COMPLETE)"),
                MatchingItem(item_id="2", text="Kiểm định AI độc lập (AI_VERIFIED)"),
                MatchingItem(item_id="3", text="Kiểm duyệt giảng viên (HUMAN_REVIEWING)"),
            ],
            correct_order=["2", "3", "1"],
            explanation="SECRET_EXPLANATION_T6",
        ),
        ScenarioBasedQuestion(
            **common,
            question_id="q-type07",
            stimulus="Một hệ thống phân tán gặp sự cố Worker 1 bị treo 5 phút khi đang ghi dữ liệu, khiến Worker 2 nhận lại job với token cao hơn.",
            stem="Cơ chế nào ngăn Worker 1 ghi đè dữ liệu khi tỉnh dậy?",
            response_interaction="single_choice",
            options=[
                ChoiceOption(option_id="A", text="Kiểm tra fencing_token trong cùng giao dịch ghi DB", rationale="SECRET_RAT_T7_A"),
                ChoiceOption(option_id="B", text="Tăng thời gian ngủ của Worker 1", rationale="SECRET_RAT_T7_B"),
                ChoiceOption(option_id="C", text="Xóa bảng v3_jobs định kỳ", rationale="SECRET_RAT_T7_C"),
                ChoiceOption(option_id="D", text="Tắt khóa FOR UPDATE", rationale="SECRET_RAT_T7_D"),
            ],
            correct_option_ids=["A"],
            explanation="SECRET_EXPLANATION_T7",
        ),
    ]


def test_p0c_real_pdf_and_docx_binary_all_7_types_vietnamese_and_zero_answer_leakage():
    qs = _build_all_7_questions()
    aggs = [_wrap_complete_aggregate(q) for q in qs]
    req = ExamBlueprintRequest(exam_id="exam-all7", subject_id="subj-ct177", title="Đề thi Cấu trúc dữ liệu & Hệ phân tán", total_questions=7)
    base = assemble_exam_from_bank(req, aggs, authorized_subject_ids={"subj-ct177"})
    assert base.status == "FEASIBLE"
    variants = generate_multi_code_variants(base, variant_codes=["101", "102"], seed=2026)
    v101, v102 = variants[0], variants[1]

    # 1. Real Binary PDF check via pypdf
    pdf_101 = export_exam(v101, "PDF")
    pdf_102 = export_exam(v102, "PDF")
    assert pdf_101.status == "EXPORTED"
    assert pdf_101.is_binary is True
    assert pdf_101.mime_type == "application/pdf"
    assert pdf_101.content_bytes is not None
    assert pdf_101.content_bytes.startswith(b"%PDF-")
    assert pdf_101.byte_size == len(pdf_101.content_bytes) > 1000
    assert hashlib.sha256(pdf_101.content_bytes).hexdigest() != hashlib.sha256(pdf_102.content_bytes).hexdigest()

    reader = PdfReader(io.BytesIO(pdf_101.content_bytes))
    assert len(reader.pages) >= 1
    extracted_pdf_text = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert "101" in extracted_pdf_text
    assert "Ngăn xếp" in extracted_pdf_text or "Stack" in extracted_pdf_text
    assert "Tình huống" in extracted_pdf_text
    # ZERO answer / rationale / explanation leakage!
    for secret in [
        "SECRET_RATIONALE_T1_A",
        "SECRET_EXPLANATION_T1_LIFO",
        "SECRET_FALSE_BASIS_T3_ADMIN_FORBIDDEN",
        "SECRET_KEY_RRF",
        "SECRET_EXPLANATION_T5",
        "SECRET_EXPLANATION_T6",
        "SECRET_EXPLANATION_T7",
    ]:
        assert secret not in extracted_pdf_text, f"Leaked answer secret in student PDF: {secret}"

    # 2. Real Binary OOXML DOCX check via python-docx
    docx_101 = export_exam(v101, "DOCX")
    docx_102 = export_exam(v102, "DOCX")
    assert docx_101.status == "EXPORTED"
    assert docx_101.is_binary is True
    assert docx_101.mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert docx_101.content_bytes is not None
    assert docx_101.content_bytes.startswith(b"PK\x03\x04")
    assert hashlib.sha256(docx_101.content_bytes).hexdigest() != hashlib.sha256(docx_102.content_bytes).hexdigest()

    reopened = Document(io.BytesIO(docx_101.content_bytes))
    full_docx_text = "\n".join(p.text for p in reopened.paragraphs)
    for tbl in reopened.tables:
        for row in tbl.rows:
            full_docx_text += "\n" + " ".join(c.text for c in row.cells)
    assert len(reopened.tables) >= 1  # Matching question table rendered!
    assert "Mã đề: 101" in full_docx_text
    assert "Ngăn xếp" in full_docx_text
    for secret in [
        "SECRET_RATIONALE_T1_A",
        "SECRET_EXPLANATION_T1_LIFO",
        "SECRET_FALSE_BASIS_T3_ADMIN_FORBIDDEN",
        "SECRET_KEY_RRF",
    ]:
        assert secret not in full_docx_text, f"Leaked answer secret in student DOCX: {secret}"

    # 3. Separate Answer Key corresponds strictly to variant 101 vs 102
    key_101 = export_exam(v101, "ANSWER_KEY")
    key_102 = export_exam(v102, "ANSWER_KEY")
    assert key_101.status == "EXPORTED"
    assert "Variant: 101" in key_101.content
    assert "Variant: 102" in key_102.content
    assert key_101.content != key_102.content
    assert "q-type01@qv_q-type01_v1" in key_101.content

    # 4. TYPE-06 Ordering strictly BLOCKED with EXPORT_INCOMPATIBLE on MOODLE_XML & MOODLE_GIFT!
    xml_blocked = export_exam(v101, "MOODLE_XML")
    assert xml_blocked.status == "BLOCKED_INCOMPATIBLE"
    assert xml_blocked.error_code == "EXPORT_INCOMPATIBLE"
    assert xml_blocked.content_bytes is None
    assert any(it["question_type"] == "TYPE-06" for it in xml_blocked.incompatible_items)

    gift_blocked = export_exam(v101, "MOODLE_GIFT")
    assert gift_blocked.status == "BLOCKED_INCOMPATIBLE"
    assert gift_blocked.error_code == "EXPORT_INCOMPATIBLE"


def test_p0c_moodle_xml_and_gift_spec_compliant_for_all_6_compatible_types_and_xss_safe():
    qs_6 = [q for q in _build_all_7_questions() if q.question_type != "TYPE-06"]
    for item in qs_6:
        if isinstance(item, FillInTheBlankQuestion):
            item.normalization_policy.ignore_punctuation = False
        if isinstance(item, MatchingQuestion):
            item.left_items.append(MatchingItem(item_id="L3", text="DAG"))
            item.correct_pairs["L3"] = "R3"
    aggs = [_wrap_complete_aggregate(q) for q in qs_6]
    req = ExamBlueprintRequest(exam_id="exam-moodle6", subject_id="subj-ct177", title="Đề Moodle 6 dạng", total_questions=6, target_total_score=6)
    base = assemble_exam_from_bank(req, aggs, authorized_subject_ids={"subj-ct177"})
    v101 = generate_multi_code_variants(base, variant_codes=["101"], seed=2026)[0]

    xml_art = export_exam(v101, "MOODLE_XML")
    assert xml_art.status in {"EXPORTED", "EXPORTED_WITH_WARNINGS"}
    assert xml_art.content_bytes is not None
    assert "<script>" not in xml_art.content.lower()  # XSS stripped!

    root = ET.fromstring(xml_art.content_bytes)
    q_elems = [el for el in root.findall("question") if el.attrib.get("type") != "category"]
    assert len(q_elems) == 6
    by_type = {}
    for el in q_elems:
        t = el.attrib["type"]
        by_type.setdefault(t, []).append(el)
        # ZERO empty question elements allowed (audit P0-C failure check!)
        if t == "matching":
            assert len(el.findall("subquestion")) >= 2
        else:
            assert len(el.findall("answer")) >= 2

    assert len(by_type["multichoice"]) == 3  # TYPE-01, TYPE-02, TYPE-07
    assert len(by_type["truefalse"]) == 1    # TYPE-03
    assert len(by_type["shortanswer"]) == 1  # TYPE-04
    assert len(by_type["matching"]) == 1     # TYPE-05

    # Verify TYPE-04 shortanswer contains ALL accepted answers
    sa_texts = {a.findtext("text") for a in by_type["shortanswer"][0].findall("answer")}
    assert {"SECRET_KEY_RRF", "Reciprocal Rank Fusion"} == sa_texts

    # Verify TYPE-05 matching contains 3 matched pairs = 3 subquestions
    assert len(by_type["matching"][0].findall("subquestion")) == 3

    # Verify TYPE-02 multiple response positive fractions sum to 100
    mr_nodes = [el for el in by_type["multichoice"] if el.findtext("single") == "false"]
    assert len(mr_nodes) == 1
    pos_sum = sum(float(a.attrib["fraction"]) for a in mr_nodes[0].findall("answer") if float(a.attrib["fraction"]) > 0)
    assert abs(pos_sum - 100.0) < 0.01

    # Verify Moodle GIFT exports cleanly
    gift_art = export_exam(v101, "MOODLE_GIFT")
    assert gift_art.status in {"EXPORTED", "EXPORTED_WITH_WARNINGS"}
    assert "->" in gift_art.content  # Matching syntax present
    assert "{F}" in gift_art.content  # True/False syntax present


def test_p0c_historical_exam_snapshot_immutable_after_source_question_edit():
    qs_6 = [q for q in _build_all_7_questions() if q.question_type != "TYPE-06"]
    for item in qs_6:
        if isinstance(item, FillInTheBlankQuestion):
            item.normalization_policy.ignore_punctuation = False
        if isinstance(item, MatchingQuestion):
            item.left_items.append(MatchingItem(item_id="L3", text="DAG"))
            item.correct_pairs["L3"] = "R3"
    aggs = [_wrap_complete_aggregate(q) for q in qs_6]
    req = ExamBlueprintRequest(exam_id="exam-immut", subject_id="subj-ct177", title="Đề bất biến", total_questions=6)
    base = assemble_exam_from_bank(req, aggs, authorized_subject_ids={"subj-ct177"})
    v101 = generate_multi_code_variants(base, variant_codes=["101"], seed=2026)[0]

    before_docx = export_exam(v101, "DOCX")
    before_sha = hashlib.sha256(before_docx.content_bytes or b"").hexdigest()

    # Mutate original aggregate stem after exam assembly -> exam snapshot MUST stay unchanged!
    qs_6[0].stem = "MUTATED STEM AFTER EXAM ASSEMBLY"
    after_docx = export_exam(v101, "DOCX")
    after_sha = hashlib.sha256(after_docx.content_bytes or b"").hexdigest()
    assert before_sha == after_sha
    reopened = Document(io.BytesIO(after_docx.content_bytes or b""))
    assert "MUTATED STEM AFTER EXAM ASSEMBLY" not in "\n".join(p.text for p in reopened.paragraphs)

def test_block_moodle_scoring_loss():
    for question in _build_all_7_questions():
        if isinstance(question, MultipleResponseQuestion):
            question.scoring_policy = "ALL_OR_NOTHING"
        elif not isinstance(question, (FillInTheBlankQuestion, MatchingQuestion)):
            continue
        request = ExamBlueprintRequest(exam_id="parity", subject_id="subj-ct177", title="Parity", total_questions=1)
        exam = assemble_exam_from_bank(request, [_wrap_complete_aggregate(question)], authorized_subject_ids={"subj-ct177"})
        for fmt in ("MOODLE_GIFT", "MOODLE_XML"):
            artifact = export_exam(exam, fmt)
            assert artifact.error_code == "EXPORT_INCOMPATIBLE" and not artifact.content_bytes


def test_all_response_subsets_match_moodle_fraction_policy():
    import re
    from itertools import product

    question = next(q for q in _build_all_7_questions() if isinstance(q, MultipleResponseQuestion))
    req = ExamBlueprintRequest(exam_id="fractions", subject_id="subj-ct177", title="Parity",
                               total_questions=1, target_total_score=1)
    exam = assemble_exam_from_bank(req, [_wrap_complete_aggregate(question)], authorized_subject_ids={"subj-ct177"})
    for variant in generate_multi_code_variants(exam, variant_codes=["101", "102"], seed=15):
        q = variant.items[0].question_snapshot
        xml = ET.fromstring(export_exam(variant, "MOODLE_XML").content_bytes)
        fractions = [float(a.attrib["fraction"]) for a in xml.findall(".//answer")]
        gift = export_exam(variant, "MOODLE_GIFT").content
        gift_fractions = list(map(float, re.findall(r"~%(-?[\d.]+)%", gift)))
        assert fractions == gift_fractions and len(fractions) == len(q.options)
        assert float(xml.find(".//defaultgrade").text) == 1
        for mask in product([0, 1], repeat=len(q.options)):
            selected = {o.option_id for o, chosen in zip(q.options, mask) if chosen}
            correct = set(q.correct_option_ids)
            expected = max(0, len(selected & correct)/len(correct) -
                           len(selected - correct)/(len(q.options) - len(correct)))
            actual = max(0, sum(f for f, chosen in zip(fractions,mask) if chosen)/100)
            assert actual == expected
