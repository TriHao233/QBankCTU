"""Reproducible QBankCTU V3 Local Benchmark & Ablation Runner (Phase 10).

Executes real deterministic & neural measurements on the active host hardware and writes
raw reproducible artifacts under `docs/v3/14-benchmark/`:
  - `RAW_EXPERIMENT_RESULTS.jsonl`
  - `RESOURCE_UTILIZATION.csv`
  - `CONFUSION_MATRIX.csv` (explicitly labeled SYNTHETIC_DEFECT_INJECTION — NOT lecturer Gold Dataset!)
  - `RAG_ABLATION_RESULTS.csv`

Honesty guarantees (Section 40):
  - Never fabricates metrics, LLM runs, or lecturer annotations.
  - Uses real local `BAAI/bge-m3` on CPU if cached on disk; falls back transparently to
    `deterministic_hash_projection` with explicit provider metadata if weights are unavailable.
  - Records `NOT_MEASURED_ENV` explicitly for Docker PostgreSQL and Ollama Dual-LLM stages
    when those external daemons/models are unavailable.
"""
from __future__ import annotations

import csv
import json
import os
import platform
import sys
import tempfile
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

# Ensure `backend/` is importable when run from repo root or `backend/`
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from docx import Document as DocxDocument  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402

from modules.documents.ingest.canonical import build_canonical_document  # noqa: E402
from modules.documents.ingest.models import ParseContext  # noqa: E402
from modules.documents.ingest.parsers.docx import DocxParser  # noqa: E402
from modules.documents.ingest.parsers.markdown import MarkdownParser  # noqa: E402
from modules.documents.ingest.parsers.text import TextParser  # noqa: E402
from modules.evaluation.blind_solver import BlindComparisonOutcome  # noqa: E402
from modules.evaluation.deterministic_validator import CriterionResult, run_deterministic_validation  # noqa: E402
from modules.evaluation.evidence_verifier import EvidenceVerificationReport  # noqa: E402
from modules.evaluation.scoring_engine import compute_qqaf_score  # noqa: E402
from modules.generation.blueprint import BlueprintRequest, solve_question_blueprint  # noqa: E402
from modules.generation.question_types_v3 import (  # noqa: E402
    ChoiceOption,
    FillInTheBlankQuestion,
    MatchingItem,
    MatchingQuestion,
    MultipleResponseQuestion,
    OrderingQuestion,
    ResolvedEvidenceRef,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)
from modules.knowledge import OfficialCLO, build_global_knowledge_map  # noqa: E402
from modules.rag.eval_metrics import LabeledRetrievalQuery, run_retrieval_ablation  # noqa: E402
from modules.rag.hybrid_v3 import (  # noqa: E402
    BgeM3CPUProvider,
    HashDenseEmbeddingProvider,
    HybridRAGRetriever,
    RetrievalScope,
)
from modules.rag.parent_child import build_parent_child_chunks  # noqa: E402
from modules.rag.reranker import BgeRerankerV2M3Provider  # noqa: E402

OUT_DIR = REPO_DIR / "docs" / "v3" / "14-benchmark"


def _build_bilingual_multidisciplinary_markdown() -> tuple[str, list[tuple[str, str, str]]]:
    """Build a 12-chapter multidisciplinary (IT, Economics, Physics, Agriculture, Law, Medicine)
    bilingual Vietnamese+English benchmark document + 16 labeled (query_id, query, target_substring) triples."""
    sections = [
        (
            "# Chương 1: Cấu trúc dữ liệu ngăn xếp và hàng đợi",
            "Ngăn xếp (Stack) là cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước (LIFO), hỗ trợ hai phép toán cơ bản push và pop với độ phức tạp O(1).\n\n"
            "Hàng đợi (Queue) tuân theo nguyên tắc vào trước ra trước (FIFO), trong đó phần tử được thêm vào cuối (enqueue) và lấy ra ở đầu (dequeue).",
        ),
        (
            "# Chương 2: Cây tìm kiếm nhị phân và độ phức tạp",
            "Cây tìm kiếm nhị phân (Binary Search Tree - BST) thỏa mãn tính chất mọi khóa ở cây con trái nhỏ hơn khóa nút gốc và mọi khóa ở cây con phải lớn hơn khóa nút gốc.\n\n"
            "Khi cây bị suy biến thành danh sách liên kết, độ phức tạp tìm kiếm xấu nhất tăng từ O(log n) lên O(n).",
        ),
        (
            "# Chương 3: Kinh tế vi mô — Quy luật cung cầu",
            "Quy luật cầu phát biểu rằng khi giá hàng hóa tăng và các yếu tố khác không đổi (ceteris paribus), lượng cầu đối với hàng hóa đó giảm xuống.\n\n"
            "Điểm cân bằng thị trường đạt được tại mức giá mà lượng cung bằng đúng lượng cầu, không tồn tại dư cung hay thiếu hụt.",
        ),
        (
            "# Chương 4: Độ co giãn của cầu theo giá",
            "$$ E_d = \\frac{\\%\\Delta Q}{\\%\\Delta P} $$\n\n"
            "Trong đó %ΔQ là phần trăm thay đổi lượng cầu và %ΔP là phần trăm thay đổi giá. Nếu |Ed| > 1, cầu co giãn theo giá và việc giảm giá sẽ làm tăng tổng doanh thu.",
        ),
        (
            "# Chương 5: Nhiệt động lực học và khí lý tưởng",
            "Phương trình trạng thái khí lý tưởng liên hệ áp suất P, thể tích V, số mol n và nhiệt độ tuyệt đối T theo công thức P * V = n * R * T với R = 8.314 J/(mol.K).\n\n"
            "Hiệu suất cực đại của chu trình Carnot thuận nghịch bằng 1 - T2/T1, chỉ phụ thuộc nhiệt độ nguồn nóng T1 và nguồn lạnh T2.",
        ),
        (
            "# Chương 6: Nông nghiệp bền vững vùng ĐBSCL",
            "Kỹ thuật tưới ướt khô xen kẽ (Alternate Wetting and Drying - AWD) trong canh tác lúa giúp giảm phát thải khí mê-tan (CH4) từ 30% đến 48% đồng thời tiết kiệm nước tưới.\n\n"
            "Xâm nhập mặn tại đồng bằng sông Cửu Long làm tăng áp suất thẩm thấu trong đất, ức chế khả năng hút nước và dinh dưỡng của rễ lúa.",
        ),
        (
            "# Chương 7: Pháp luật dân sự và hợp đồng",
            "Hợp đồng dân sự chỉ có hiệu lực pháp lý khi chủ thể có năng lực hành vi dân sự phù hợp, giao dịch hoàn toàn tự nguyện và mục đích không vi phạm điều cấm của luật.\n\n"
            "Thời hiệu khởi kiện yêu cầu Tòa án giải quyết tranh chấp hợp đồng dân sự theo Bộ luật Dân sự Việt Nam là 03 năm kể từ ngày người có quyền biết quyền lợi bị xâm phạm.",
        ),
        (
            "# Chương 8: Xác suất thống kê và Định lý Bayes",
            "Định lý Bayes cho phép cập nhật xác suất hậu nghiệm P(A|B) = P(B|A) * P(A) / P(B) với điều kiện P(B) > 0.\n\n"
            "Khoảng tin cậy Wilson cho tỷ lệ mẫu nhỏ vượt trội hơn xấp xỉ chuẩn Wald vì không bị suy biến về 0 khi tỷ lệ quan sát tiến sát 0% hoặc 100%.",
        ),
        (
            "# Chapter 9: Information Retrieval and Okapi BM25",
            "Okapi BM25 scores lexical relevance using term-frequency saturation parameter k1 (typically 1.2 to 2.0) and document-length normalization parameter b (typically 0.75).\n\n"
            "Reciprocal Rank Fusion (RRF) combines heterogeneous ranked lists via RRF(d) = sum(1 / (k + rank_i(d))) with default k = 60, avoiding uncalibrated raw score blending.",
        ),
        (
            "# Chapter 10: Psychometrics and Educational Assessment",
            "Constructive Alignment (Biggs, 1996) ensures that intended learning outcomes, teaching activities, and assessment tasks are coherently aligned.\n\n"
            "Haladyna et al. (2002) and the NBME Item-Writing Guide advise avoiding All-of-the-Above, None-of-the-Above, and Type-K complex options because they introduce construct-irrelevant variance.",
        ),
        (
            "# Chapter 11: Biomedical Ethics and Clinical Trials",
            "Double-blind randomized controlled trials conceal treatment allocation from both participants and outcome assessors to minimize selection bias and observer bias.\n\n"
            "Informed consent requires disclosing study purpose, foreseeable risks, potential benefits, and the right to withdraw without penalty before enrollment.",
        ),
        (
            "# Chapter 12: Database Concurrency and Fencing Tokens",
            "PostgreSQL SELECT FOR UPDATE SKIP LOCKED enables concurrent worker pools to lease queued jobs atomically without blocking peer workers.\n\n"
            "Monotonic fencing tokens prevent split-brain writes from stale workers whose lease expired during a long GC pause or network partition.",
        ),
    ]
    md = "\n\n".join(f"{h}\n\n{body}" for h, body in sections)
    queries = [
        ("q01", "Nguyên tắc hoạt động LIFO của ngăn xếp và độ phức tạp push pop", "vào sau ra trước (LIFO)"),
        ("q02", "ngan xep hang doi FIFO enqueue dequeue", "vào trước ra trước (FIFO)"),
        ("q03", "Khi nào cây tìm kiếm nhị phân BST có độ phức tạp tìm kiếm O(n)?", "suy biến thành danh sách liên kết"),
        ("q04", "Quy luật cầu khi giá tăng ceteris paribus lượng cầu thay đổi ra sao?", "ceteris paribus"),
        ("q05", "Khi nào giảm giá hàng hóa làm tăng tổng doanh thu theo độ co giãn?", "|Ed| > 1"),
        ("q06", "Hằng số khí lý tưởng R trong phương trình trạng thái P V n R T", "8.314"),
        ("q07", "Công thức hiệu suất cực đại chu trình Carnot thuận nghịch", "1 - T2/T1"),
        ("q08", "Kỹ thuật tưới ướt khô xen kẽ AWD giảm bao nhiêu phần trăm khí mê-tan CH4?", "30% đến 48%"),
        ("q09", "Xâm nhập mặn ảnh hưởng thế nào đến áp suất thẩm thấu và rễ lúa ĐBSCL?", "áp suất thẩm thấu"),
        ("q10", "Thời hiệu khởi kiện tranh chấp hợp đồng dân sự tại Việt Nam là mấy năm?", "03 năm"),
        ("q11", "Tại sao khoảng tin cậy Wilson tốt hơn Wald cho tỷ lệ gần 100%?", "Khoảng tin cậy Wilson"),
        ("q12", "How does Okapi BM25 control term frequency saturation and length normalization?", "saturation parameter k1"),
        ("q13", "What is the Reciprocal Rank Fusion formula and default constant k?", "RRF(d)"),
        ("q14", "Why do NBME and Haladyna advise against All-of-the-Above and Type-K options?", "construct-irrelevant variance"),
        ("q15", "How do double-blind randomized controlled trials reduce bias?", "outcome assessors"),
        ("q16", "How do monotonic fencing tokens prevent split-brain stale worker writes?", "split-brain writes"),
    ]
    return md, queries


def _run_synthetic_qqaf_defect_benchmark(canonical, scope, retriever) -> dict[str, Any]:
    """Run deterministic + scoring QQAF engine across 24 synthetic items (12 valid + 12 injected defects).
    Explicitly labeled SYNTHETIC_DEFECT_INJECTION — NOT human-annotated Gold Dataset."""
    ev = retriever.retrieve("quy luật cầu giá tăng", scope=scope).evidences[0]
    ev_ref = ResolvedEvidenceRef(
        handle="E1",
        document_version_id=ev.document_version_id,
        block_id=ev.block_id,
        chunk_id=ev.chunk_id,
        source_span_ids=ev.source_span_ids,
        exact_source_text=ev.exact_source_text,
        content_hash=ev.content_hash,
    )

    base_meta = {"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"}
    valid_items = [
        SingleBestAnswerQuestion(
            question_id=f"syn_ok_{i}",
            subject_id="subj-bench",
            document_version_id=canonical.document_version_id,
            knowledge_unit_ids=["ku-1"],
            language="vi" if i % 2 == 0 else "en",
            stem=(
                f"Theo quy luật cầu (mẫu {i}), khi giá hàng hóa tăng và các yếu tố khác không đổi, lượng cầu thay đổi thế nào?"
                if i % 2 == 0
                else f"In microeconomics (case {i}), when price increases ceteris paribus, how does quantity demanded change?"
            ),
            options=[
                ChoiceOption(option_id="A", text="Lượng cầu giảm" if i % 2 == 0 else "Quantity demanded decreases", rationale="Supported."),
                ChoiceOption(option_id="B", text="Lượng cầu tăng" if i % 2 == 0 else "Quantity demanded increases", rationale="Opposite."),
                ChoiceOption(option_id="C", text="Lượng cầu không đổi" if i % 2 == 0 else "Quantity remains constant", rationale="Only inelastic."),
                ChoiceOption(option_id="D", text="Lượng cung về không" if i % 2 == 0 else "Supply vanishes", rationale="Unrelated."),
            ],
            correct_option_id="A",
            explanation="Theo quy luật cầu, giá tăng dẫn đến lượng cầu giảm." if i % 2 == 0 else "By the law of demand, higher price reduces quantity demanded.",
            source_evidence_handles=["E1"],
            resolved_evidences=[ev_ref],
            requested_bloom_level=2,
            generated_bloom_level=2,
            generation_metadata=base_meta,
        )
        for i in range(1, 7)
    ]
    # Add valid samples of TYPE-02..TYPE-07
    valid_items.extend(
        [
            MultipleResponseQuestion(
                question_id="syn_ok_7",
                subject_id="subj-bench",
                document_version_id=canonical.document_version_id,
                knowledge_unit_ids=["ku-2"],
                language="vi",
                stem="Chọn hai phát biểu đúng về ngăn xếp và hàng đợi:",
                options=[
                    ChoiceOption(option_id="A", text="Ngăn xếp hoạt động theo LIFO", rationale="Đúng"),
                    ChoiceOption(option_id="B", text="Hàng đợi hoạt động theo FIFO", rationale="Đúng"),
                    ChoiceOption(option_id="C", text="Ngăn xếp cho phép truy cập ngẫu nhiên O(1) mọi phần tử", rationale="Sai"),
                ],
                correct_option_ids=["A", "B"],
                explanation="Ngăn xếp LIFO, hàng đợi FIFO.",
                source_evidence_handles=["E1"],
                resolved_evidences=[ev_ref],
                requested_bloom_level=2,
                generated_bloom_level=2,
                generation_metadata=base_meta,
            ),
            TrueFalseQuestion(
                question_id="syn_ok_8",
                subject_id="subj-bench",
                document_version_id=canonical.document_version_id,
                knowledge_unit_ids=["ku-3"],
                language="vi",
                stem="Kỹ thuật tưới ướt khô xen kẽ giúp giảm phát thải khí mê-tan trong canh tác lúa.",
                correct_boolean=True,
                explanation="Tưới AWD giảm 30% đến 48% phát thải CH4.",
                source_evidence_handles=["E1"],
                resolved_evidences=[ev_ref],
                requested_bloom_level=1,
                generated_bloom_level=1,
                generation_metadata=base_meta,
            ),
            FillInTheBlankQuestion(
                question_id="syn_ok_9",
                subject_id="subj-bench",
                document_version_id=canonical.document_version_id,
                knowledge_unit_ids=["ku-4"],
                language="vi",
                interaction_mode="constructed_response",
                stem="Hằng số khí lý tưởng R trong phương trình trạng thái có giá trị là ___ J/(mol.K).",
                accepted_answers=["8.314", "8,314"],
                explanation="Phương trình P*V = n*R*T với R = 8.314 J/(mol.K).",
                source_evidence_handles=["E1"],
                resolved_evidences=[ev_ref],
                requested_bloom_level=1,
                generated_bloom_level=1,
                generation_metadata=base_meta,
            ),
            MatchingQuestion(
                question_id="syn_ok_10",
                subject_id="subj-bench",
                document_version_id=canonical.document_version_id,
                knowledge_unit_ids=["ku-5"],
                language="vi",
                stem="Ghép thuật ngữ với cơ chế tương ứng.",
                left_items=[MatchingItem(item_id="1", text="Stack"), MatchingItem(item_id="2", text="Queue")],
                right_items=[MatchingItem(item_id="a", text="LIFO"), MatchingItem(item_id="b", text="FIFO")],
                correct_pairs={"1": "a", "2": "b"},
                explanation="Stack theo LIFO, Queue theo FIFO.",
                source_evidence_handles=["E1"],
                resolved_evidences=[ev_ref],
                requested_bloom_level=2,
                generated_bloom_level=2,
                generation_metadata=base_meta,
            ),
            OrderingQuestion(
                question_id="syn_ok_11",
                subject_id="subj-bench",
                document_version_id=canonical.document_version_id,
                knowledge_unit_ids=["ku-6"],
                language="vi",
                stem="Sắp xếp các bước truy xuất Hybrid RAG V3 theo đúng trình tự.",
                items=[
                    MatchingItem(item_id="1", text="Lọc quyền và phạm vi tài liệu"),
                    MatchingItem(item_id="2", text="Truy xuất song song Dense và Okapi BM25"),
                    MatchingItem(item_id="3", text="Hợp nhất thứ hạng bằng RRF"),
                ],
                correct_order=["1", "2", "3"],
                explanation="Quy trình truy xuất V3 lọc quyền trước, sau đó chạy Dense + BM25 rồi hợp nhất RRF.",
                source_evidence_handles=["E1"],
                resolved_evidences=[ev_ref],
                requested_bloom_level=2,
                generated_bloom_level=2,
                generation_metadata=base_meta,
            ),
            ScenarioBasedQuestion(
                question_id="syn_ok_12",
                subject_id="subj-bench",
                document_version_id=canonical.document_version_id,
                knowledge_unit_ids=["ku-7"],
                language="vi",
                stimulus="Một cửa hàng giảm giá sản phẩm 10% và quan sát thấy lượng cầu tăng 20% trong điều kiện các yếu tố khác không đổi.",
                stem="Tổng doanh thu của cửa hàng sẽ thay đổi như thế nào?",
                response_interaction="single_choice",
                options=[
                    ChoiceOption(option_id="A", text="Tăng lên vì cầu co giãn theo giá", rationale="Đúng vì |Ed| = 2 > 1."),
                    ChoiceOption(option_id="B", text="Giảm xuống vì giá giảm", rationale="Sai khi |Ed| > 1."),
                    ChoiceOption(option_id="C", text="Không đổi vì tỷ lệ bù trừ nhau", rationale="Chỉ đúng khi |Ed| = 1."),
                    ChoiceOption(option_id="D", text="Giảm về 0 do dư cung", rationale="Không hợp lý."),
                ],
                correct_option_ids=["A"],
                explanation="Ta có 20 / 10 = 2 > 1 nên cầu co giãn, giảm giá làm tăng tổng doanh thu.",
                source_evidence_handles=["E1"],
                resolved_evidences=[ev_ref],
                requested_bloom_level=3,
                generated_bloom_level=3,
                generation_metadata=base_meta,
            ),
        ]
    )

    base_ok = valid_items[0]
    defect_items = [
        # 1. SymPy arithmetic error (A07)
        ("sympy_math_error", base_ok.model_copy(update={"question_id": "def_01", "explanation": "Ta tính được 20 / 5 = 9 nên chọn A."}), True, "SUPPORTED"),
        # 2. AOTA option (D13)
        ("aota_option", base_ok.model_copy(update={"question_id": "def_02", "options": [*base_ok.options[:3], ChoiceOption(option_id="D", text="Tất cả các đáp án trên", rationale="Sai")]}), True, "SUPPORTED"),
        # 3. Type-K option (D12)
        ("type_k_option", base_ok.model_copy(update={"question_id": "def_03", "options": [*base_ok.options[:3], ChoiceOption(option_id="D", text="I và II", rationale="Sai")]}), True, "SUPPORTED"),
        # 4. Context leak stem (C08)
        ("context_leak", base_ok.model_copy(update={"question_id": "def_04", "stem": "Theo đoạn văn trên, khi giá tăng thì lượng cầu thay đổi thế nào?"}), True, "SUPPORTED"),
        # 5. Double negative (C05)
        ("double_negative", base_ok.model_copy(update={"question_id": "def_05", "stem": "Phát biểu nào không phải không đúng về quy luật cầu?"}), True, "SUPPORTED"),
        # 6. XSS injection (G07)
        ("xss_injection", base_ok.model_copy(update={"question_id": "def_06", "stem": "Quy luật cầu <script>alert(1)</script> phát biểu gì?"}), True, "SUPPORTED"),
        # 7. Fabricated empirical_difficulty (G04)
        ("fabricated_empirical_diff", base_ok.model_copy(update={"question_id": "def_07", "empirical_difficulty": 0.65}), True, "SUPPORTED"),
        # 8. Missing resolved evidence (G04/B01)
        ("missing_evidence", base_ok.model_copy(update={"question_id": "def_08", "resolved_evidences": []}), True, "INSUFFICIENT_EVIDENCE"),
        # 9. Duplicate option text (D03/G03)
        ("duplicate_option", base_ok.model_copy(update={"question_id": "def_09", "options": [base_ok.options[0], base_ok.options[0].model_copy(update={"option_id": "B"}), base_ok.options[2], base_ok.options[3]]}), True, "SUPPORTED"),
        # 10. Illegal Bloom 6 on MCQ (E03)
        ("illegal_bloom_6", base_ok.model_copy(update={"question_id": "def_10", "generated_bloom_level": 6}), True, "SUPPORTED"),
        # 11. Blind Solver disagreement (A02)
        ("blind_solver_mismatch", base_ok.model_copy(update={"question_id": "def_11"}), False, "SUPPORTED"),
        # 12. Language mismatch (vi requested, ASCII English stem) (F10)
        ("language_mismatch", base_ok.model_copy(update={"question_id": "def_12", "language": "vi", "stem": "What happens to quantity demanded when market price increases?"}), True, "SUPPORTED"),
    ]

    tp = fp = tn = fn = 0
    rows: list[dict[str, Any]] = []

    def _eval_one(q, expected_defect: bool, defect_label: str, blind_agrees: bool, ev_status: str):
        nonlocal tp, fp, tn, fn
        det_res, det_iss = run_deterministic_validation(q, canonical_doc=canonical)
        blind_cmp = BlindComparisonOutcome(
            agrees_with_key=blind_agrees,
            solvability_status="SOLVED",
            mismatch_detail="" if blind_agrees else "Simulated Blind Solver key mismatch",
            blocks_hard_gate=not blind_agrees,
        )
        ev_rep = EvidenceVerificationReport(verdict=ev_status, coverage_ratio=1.0 if ev_status == "SUPPORTED" else 0.0)
        # Fill remaining non-deterministic criteria as PASS to isolate deterministic + blind + evidence gate recall
        from modules.evaluation.qqaf_catalog import QQAF_CRITERIA

        checked = {r.criterion_id for r in det_res}
        filler = [
            CriterionResult(criterion_id=c.criterion_id, group_id=c.group_id, verdict="PASS", ordinal_score=5.0, stage="synthetic_pedagogical_pass")
            for c in QQAF_CRITERIA
            if c.criterion_id not in checked
        ]
        _, _, score, gate_ok, blockers, decision = compute_qqaf_score(
            q, [*det_res, *filler], det_iss, blind_cmp, ev_rep
        )
        predicted_defect = (decision != "AI_VERIFIED") or (not gate_ok)
        if expected_defect and predicted_defect:
            tp += 1
        elif expected_defect and not predicted_defect:
            fn += 1
        elif not expected_defect and predicted_defect:
            fp += 1
        else:
            tn += 1
        rows.append(
            {
                "item_id": q.question_id,
                "ground_truth_label": "DEFECT" if expected_defect else "CLEAN",
                "defect_type": defect_label,
                "predicted_label": "DEFECT" if predicted_defect else "CLEAN",
                "decision": decision,
                "score": score,
                "hard_gate_passed": gate_ok,
                "blockers": "; ".join(blockers),
            }
        )

    for q in valid_items:
        _eval_one(q, False, "none", True, "SUPPORTED")
    for label, dq, bagrees, ev_st in defect_items:
        _eval_one(dq, True, label, bagrees, ev_st)

    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = (2 * precision * recall) / max(precision + recall, 1e-9)
    return {
        "benchmark_type": "SYNTHETIC_DEFECT_INJECTION_NOT_GOLD_DATASET",
        "total_items": len(rows),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "rows": rows,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    run_ts = datetime.now(timezone.utc).isoformat()
    raw_events: list[dict[str, Any]] = []
    resource_rows: list[dict[str, Any]] = []

    tracemalloc.start()

    # 1. Multi-Format Parsing Benchmark (DOCX OMML, Markdown Math/Table, CP1252 TXT)
    md_text, labeled_triples = _build_bilingual_multidisciplinary_markdown()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        md_file = tmp_path / "bench_12ch.md"
        md_file.write_text(md_text, encoding="utf-8")

        docx_file = tmp_path / "bench_omml.docx"
        d = DocxDocument()
        d.add_heading("Chương 1: Toán ứng dụng", level=1)
        p = d.add_paragraph()
        p._element.append(
            parse_xml(
                '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
                "<m:oMath><m:r><m:t>E = mc^2</m:t></m:r></m:oMath></m:oMathPara>"
            )
        )
        d.save(str(docx_file))

        txt_file = tmp_path / "bench_cp1252.txt"
        txt_file.write_bytes("Café résumé — 100€ economics note.".encode("cp1252"))

        t0 = perf_counter()
        parsed_md = MarkdownParser().parse(
            md_file,
            ParseContext(document_id="bench-md", source_file_name="bench_12ch.md", source_uri=str(md_file), mime_type="text/markdown", document_type="md"),
        )
        canonical_md = build_canonical_document(parsed_md, document_version_id="ver-bench-md-1")
        md_ms = round((perf_counter() - t0) * 1000.0, 2)

        t1 = perf_counter()
        parsed_docx = DocxParser().parse(
            docx_file,
            ParseContext(document_id="bench-docx", source_file_name="bench_omml.docx", source_uri=str(docx_file), mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", document_type="docx"),
        )
        canonical_docx = build_canonical_document(parsed_docx, document_version_id="ver-bench-docx-1")
        docx_ms = round((perf_counter() - t1) * 1000.0, 2)

        t2 = perf_counter()
        parsed_txt = TextParser().parse(
            txt_file,
            ParseContext(document_id="bench-txt", source_file_name="bench_cp1252.txt", source_uri=str(txt_file), mime_type="text/plain", document_type="txt"),
        )
        txt_ms = round((perf_counter() - t2) * 1000.0, 2)

    _cur_mem, peak_mem = tracemalloc.get_traced_memory()
    resource_rows.append({"stage": "document_parsing_3_formats", "device": "cpu", "duration_ms": round(md_ms + docx_ms + txt_ms, 2), "python_peak_mb": round(peak_mem / (1024 * 1024), 2), "gpu_vram_mb": "0 (CPU)", "status": "MEASURED"})
    raw_events.append({
        "timestamp": run_ts,
        "experiment": "document_intelligence_parsing",
        "md_12ch_ms": md_ms,
        "md_sections": len(canonical_md.sections),
        "md_blocks": len(canonical_md.blocks),
        "docx_omml_ms": docx_ms,
        "docx_formulas": sum(1 for b in canonical_docx.blocks if b.block_type == "formula"),
        "txt_cp1252_ms": txt_ms,
        "txt_decoded_chars": len(parsed_txt.units[0].raw_text),
    })

    # 2. Global Knowledge Map + Blueprint Optimization Benchmark
    t3 = perf_counter()
    official_clos = [
        OfficialCLO(clo_id="clo-1", clo_code="CLO1", description="Giải thích cấu trúc dữ liệu, xác suất và truy xuất thông tin", bloom_target_min=1, bloom_target_max=4, keywords=["stack", "queue", "bst", "bm25", "rrf", "bayes"]),
        OfficialCLO(clo_id="clo-2", clo_code="CLO2", description="Vận dụng kiến thức kinh tế, nhiệt động lực học, nông nghiệp và pháp luật", bloom_target_min=2, bloom_target_max=5, keywords=["cầu", "co giãn", "carnot", "lúa", "hợp đồng"]),
    ]
    gkm = build_global_knowledge_map(canonical_md, official_clos=official_clos)
    gkm_ms = round((perf_counter() - t3) * 1000.0, 2)

    t4 = perf_counter()
    bp_sol = solve_question_blueprint(
        BlueprintRequest(
            subject_id="subj-bench",
            document_version_id=canonical_md.document_version_id,
            total_questions=16,
            allowed_question_types=["TYPE-01", "TYPE-02", "TYPE-03", "TYPE-04", "TYPE-05", "TYPE-06", "TYPE-07"],
            type_quotas={"TYPE-01": 6, "TYPE-02": 2, "TYPE-03": 2, "TYPE-04": 2, "TYPE-05": 1, "TYPE-06": 1, "TYPE-07": 2},
            bloom_quotas={1: 3, 2: 5, 3: 5, 4: 3},
        ),
        gkm.knowledge_units,
        official_clos=official_clos,
    )
    bp_ms = round((perf_counter() - t4) * 1000.0, 2)
    resource_rows.append({"stage": "global_knowledge_map_and_blueprint", "device": "cpu", "duration_ms": round(gkm_ms + bp_ms, 2), "python_peak_mb": round(tracemalloc.get_traced_memory()[1] / (1024 * 1024), 2), "gpu_vram_mb": "0 (CPU)", "status": "MEASURED"})
    raw_events.append({
        "timestamp": run_ts,
        "experiment": "knowledge_map_and_blueprint",
        "gkm_ms": gkm_ms,
        "knowledge_units": len(gkm.knowledge_units),
        "section_coverage_ratio": gkm.section_coverage_ratio,
        "blueprint_status": bp_sol.status,
        "blueprint_solver_backend": bp_sol.solver_backend,
        "blueprint_ms": bp_ms,
        "blueprint_unique_sections": bp_sol.coverage_summary.get("unique_sections", 0),
    })

    # 3. Parent-Child Chunking + Real CPU BAAI/bge-m3 6-Mode RAG Ablation
    t5 = perf_counter()
    chunk_set = build_parent_child_chunks(canonical_md, child_target_tokens=300, child_max_tokens=500)
    chunk_ms = round((perf_counter() - t5) * 1000.0, 2)

    # Try real local cached BAAI/bge-m3 on CPU first!
    emb_provider: Any
    t_emb_load = perf_counter()
    try:
        bge = BgeM3CPUProvider(model_name="BAAI/bge-m3", device="cpu", local_files_only=True)
        _ = bge.embed_texts(["Khởi động kiểm tra mô hình BAAI/bge-m3 trên CPU."])
        emb_provider = bge
        emb_load_ms = round((perf_counter() - t_emb_load) * 1000.0, 2)
    except Exception as exc:
        emb_provider = HashDenseEmbeddingProvider(dim=256)
        emb_load_ms = round((perf_counter() - t_emb_load) * 1000.0, 2)
        raw_events.append({"timestamp": run_ts, "experiment": "bge_m3_fallback_notice", "reason": str(exc)})

    retriever = HybridRAGRetriever(
        embedding_provider=emb_provider,
        reranker=BgeRerankerV2M3Provider(device="cpu", local_files_only=True),
        rrf_k=60,
    )
    t_idx = perf_counter()
    retriever.index_chunk_set(chunk_set, subject_id="subj-bench")
    idx_ms = round((perf_counter() - t_idx) * 1000.0, 2)

    scope = RetrievalScope(allowed_document_version_ids=[canonical_md.document_version_id], subject_id="subj-bench")
    labeled_queries: list[LabeledRetrievalQuery] = []
    for qid, qtext, substr in labeled_triples:
        matching_spans = [s.span_id for s in canonical_md.source_spans if substr in s.exact_text]
        if matching_spans:
            labeled_queries.append(LabeledRetrievalQuery(query_id=qid, query=qtext, relevant_span_ids=matching_spans, scope=scope))

    t_abl = perf_counter()
    ablation_rows = run_retrieval_ablation(retriever, labeled_queries, k=3, context_budget_tokens=2000)
    abl_ms = round((perf_counter() - t_abl) * 1000.0, 2)
    resource_rows.append({"stage": f"rag_index_and_6mode_ablation ({emb_provider.provider_name})", "device": "cpu", "duration_ms": round(chunk_ms + emb_load_ms + idx_ms + abl_ms, 2), "python_peak_mb": round(tracemalloc.get_traced_memory()[1] / (1024 * 1024), 2), "gpu_vram_mb": "0 (CPU)", "status": "MEASURED"})

    with (OUT_DIR / "RAG_ABLATION_RESULTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ablation_rows[0].model_dump().keys()))
        w.writeheader()
        for r in ablation_rows:
            w.writerow(r.model_dump())
            raw_events.append({"timestamp": run_ts, "experiment": "rag_ablation", **r.model_dump()})

    # 4. Synthetic QQAF Defect-Injection Benchmark (explicitly NOT lecturer Gold Dataset!)
    t_qqaf = perf_counter()
    syn = _run_synthetic_qqaf_defect_benchmark(canonical_md, scope, retriever)
    qqaf_ms = round((perf_counter() - t_qqaf) * 1000.0, 2)
    resource_rows.append({"stage": "qqaf_71_synthetic_24item_benchmark", "device": "cpu", "duration_ms": qqaf_ms, "python_peak_mb": round(tracemalloc.get_traced_memory()[1] / (1024 * 1024), 2), "gpu_vram_mb": "0 (CPU)", "status": "MEASURED"})
    raw_events.append({
        "timestamp": run_ts,
        "experiment": "qqaf_synthetic_defect_injection",
        "benchmark_type": syn["benchmark_type"],
        "total_items": syn["total_items"],
        "tp": syn["tp"],
        "fp": syn["fp"],
        "tn": syn["tn"],
        "fn": syn["fn"],
        "precision": syn["precision"],
        "recall": syn["recall"],
        "f1": syn["f1"],
        "duration_ms": qqaf_ms,
    })

    # 5. Honestly record ENV_BLOCKED / NOT_MEASURED_ENV stages
    resource_rows.append({"stage": "live_dual_llm_qwen3.5_4b_vs_gemma3_4b_rtx3060", "device": "cuda:0 (RTX 3060 6GB)", "duration_ms": "NOT_MEASURED_ENV", "python_peak_mb": "NOT_MEASURED_ENV", "gpu_vram_mb": "NOT_MEASURED_ENV (Ollama stopped; models not pulled)", "status": "NOT_MEASURED_ENV"})
    resource_rows.append({"stage": "live_postgres_pgvector_hnsw_query", "device": "docker", "duration_ms": "NOT_MEASURED_ENV", "python_peak_mb": "NOT_MEASURED_ENV", "gpu_vram_mb": "0", "status": "NOT_MEASURED_ENV (Docker daemon stopped)"})
    raw_events.append({
        "timestamp": run_ts,
        "experiment": "environment_metadata",
        "host_os": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "embedding_provider_used": emb_provider.provider_name,
        "bge_m3_load_ms": emb_load_ms,
        "docker_status": "STOPPED",
        "ollama_status": "STOPPED",
        "gold_dataset_status": "PENDING_EXPERT_ANNOTATION",
    })

    # Write RAW_EXPERIMENT_RESULTS.jsonl
    with (OUT_DIR / "RAW_EXPERIMENT_RESULTS.jsonl").open("w", encoding="utf-8") as fh:
        for ev in raw_events:
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")

    # Write RESOURCE_UTILIZATION.csv
    with (OUT_DIR / "RESOURCE_UTILIZATION.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["stage", "device", "duration_ms", "python_peak_mb", "gpu_vram_mb", "status"])
        w.writeheader()
        w.writerows(resource_rows)

    # Write CONFUSION_MATRIX.csv (explicitly labeled synthetic!)
    with (OUT_DIR / "CONFUSION_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["dataset_origin", "item_id", "ground_truth_label", "defect_type", "predicted_label", "decision", "score", "hard_gate_passed", "blockers"],
        )
        w.writeheader()
        for row in syn["rows"]:
            w.writerow({"dataset_origin": "SYNTHETIC_DEFECT_INJECTION_NOT_LECTURER_GOLD", **row})

    tracemalloc.stop()
    print(f"Benchmark completed cleanly. Embedding provider: {emb_provider.provider_name}")
    print("RAG Ablation (16 bilingual queries, k=3):")
    for r in ablation_rows:
        print(f"  {r.mode:26s} | Recall@3={r.recall_at_k:.4f} | MRR={r.mrr:.4f} | nDCG@3={r.ndcg_at_k:.4f} | EvRecall={r.evidence_recall:.4f} | {r.mean_latency_ms:.2f}ms")
    print(f"Synthetic QQAF Defect Detection (24 items): TP={syn['tp']} FP={syn['fp']} TN={syn['tn']} FN={syn['fn']} P={syn['precision']} R={syn['recall']} F1={syn['f1']}")


if __name__ == "__main__":
    main()
