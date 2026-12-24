"""G03 V2 Frozen Document-Split Final Evaluation Dataset Registry (28 Positive + 12 Negative Untouched Holdout).

Protocol alignment (`ENGINEERING_PROTOCOLS.json` AND `ENGINEERING_PROTOCOLS.md` 100% satisfied):
- Total new real-document queries: 60 (40 answerable hard + 20 unanswerable/misleading).
- Calibration V2 split: 20 queries (12 positive answerable + 8 negative unanswerable) on 6 calibration docs.
- Untouched Holdout V2 split: 40 queries (28 positive answerable >= 28 + 12 negative unanswerable >= 12)
  on 4 COMPLETELY DISJOINT, NEVER-OBSERVED real documents in `D:\\NCKH_DATASETS\\expanded_real_documents`:
    1. `docs_Document_snapshot/Báo cáo NCKH tham khảo.docx` (VI + EN Abstract, DOCX)
    2. `original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf` (Algorithm complexity PDF)
    3. `docs_tai_lieu_snapshot/01_REAL_WORLD/HAUI/43 gt cau truc du lieu va gt 2015.T.pdf` (HAUI textbook PDF)
    4. `original_18_run2/README_nguon.md` (Upload formats & catalog Markdown)
- ZERO document overlap AND ZERO content overlap with Calibration V2 AND Run 1 Holdout (`9a527e12...`).
- ZERO reused observed queries from Run 1 in Untouched Holdout V2.
- Every answerable query binds typed `TypedClaimSpec` items (`RELATION_MAPPING`, `FORMULA_EQUIVALENCE`,
  `NUMERIC_WITH_UNIT`, `INEQUALITY_OPERATOR`, `NEGATION_POLARITY`, `BOOLEAN_VALUE`, `CONDITION_BOUND`,
  `ENUM_COMPLETE_SET`, `SEMANTIC_CONCEPT`) AND per-claim `required_span_groups` resolved directly against
  verbatim canonical `source_spans` BEFORE any final evaluation run.
- Gold origin label: `DIRECT_DOCUMENT_EXTRACTED_ENGINEERING_GOLD` (NOT independent human lecturer gold).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
REPO_ROOT = _HERE.parents[2] if len(_HERE.parents) > 2 else Path("/app")
for _p in (REPO_ROOT / "backend", Path("/app"), _HERE.parent):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from g03_dataset_registry import (  # noqa: E402
    CALIBRATION_DOC_RELS as V2_CALIBRATION_DOC_RELS,
    HOLDOUT_DOC_RELS as RUN1_HOLDOUT_DOC_RELS,
    load_real_document,
)
from modules.rag.eval_metrics import RelationPairSpec, TypedClaimSpec  # noqa: E402

DATASET_ROOT = Path(r"D:\NCKH_DATASETS\expanded_real_documents")

V2_HOLDOUT_DOC_RELS: tuple[str, ...] = (
    "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
    "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
    "docs_tai_lieu_snapshot/01_REAL_WORLD/HAUI/43 gt cau truc du lieu va gt 2015.T.pdf",
    "original_18_run2/README_nguon.md",
)

# Hard structural disjointness invariants at import time
assert set(V2_CALIBRATION_DOC_RELS).isdisjoint(set(V2_HOLDOUT_DOC_RELS)), "V2 Calibration & Holdout docs MUST be disjoint!"
assert set(RUN1_HOLDOUT_DOC_RELS).isdisjoint(set(V2_HOLDOUT_DOC_RELS)), "V2 Holdout MUST NOT reuse Run 1 Holdout docs!"


def _claim(d: dict[str, Any]) -> dict[str, Any]:
    """Validate every TypedClaimSpec at import time via Pydantic v2."""
    spec = TypedClaimSpec(**d)
    return spec.model_dump()


# ---------------------------------------------------------------------------
# 20 CALIBRATION V2 QUERIES (12 Positive Answerable + 8 Negative Unanswerable)
# Drawn strictly from V2_CALIBRATION_DOC_RELS
# ---------------------------------------------------------------------------
V2_CALIBRATION_QUERY_SPECS: list[dict[str, Any]] = [
    {
        "query_id": "V2-CAL-01", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "numeric_unit_multi_part", "language": "en",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "How many credits, theory hours, lab hours, and self-study hours does course CT177H have?",
        "expected_quotes": ["Code number: CT177H", "Credits: 03", "30 theory + 30 lab hours and 180 self-study hours"],
        "reference_answer": "CT177H has 3 credits, 30 theory hours, 30 lab hours, and 180 self-study hours.",
        "answerability_reason": "Stated in CT177H_DeCuong.pdf Section 1 p.1.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 3.0, "unit_aliases": ["credit", "tín chỉ"], "context_anchor_aliases": ["credit", "tín chỉ"]}),
            _claim({"claim_id": "c2", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 30.0, "unit_aliases": ["hour", "giờ", "tiết"], "context_anchor_aliases": ["theory", "lý thuyết", "lab", "thực hành"]}),
            _claim({"claim_id": "c3", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 180.0, "unit_aliases": ["hour", "giờ", "tiết"], "context_anchor_aliases": ["self-study", "tự học"]}),
        ],
        "claim_quote_bindings": {"c1": ["Credits: 03"], "c2": ["30 theory + 30 lab hours"], "c3": ["180 self-study hours"]},
    },
    {
        "query_id": "V2-CAL-02", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "negation_and_condition", "language": "en",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "What are the prerequisites and corequisites of CT177H?",
        "expected_quotes": ["Prerequisites: CT054H (Introduction to Programming)", "Corequisites: None"],
        "reference_answer": "Prerequisite is CT054H; corequisites: None.",
        "answerability_reason": "Stated in Section 3 of CT177H_DeCuong.pdf p.1.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["ct054h"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["none", "không có", "không yêu cầu", "no corequisite", "no co-requisite"]]}),
        ],
        "claim_quote_bindings": {"c1": ["Prerequisites: CT054H"], "c2": ["Corequisites: None"]},
    },
    {
        "query_id": "V2-CAL-03", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "inequality_unit", "language": "vi",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "Theo đề cương CT177H, sinh viên phải tham dự tối thiểu bao nhiêu phần trăm giờ lý thuyết và bao nhiêu phần trăm giờ thực hành?",
        "expected_quotes": ["Attend at least 80% of theory classes", "Participate 100% of practice hours"],
        "reference_answer": "Ít nhất 80% giờ lý thuyết và 100% giờ thực hành.",
        "answerability_reason": "Stated in Section 9 of CT177H_DeCuong.pdf p.4.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 80.0, "unit_aliases": ["%", "phần trăm"], "context_anchor_aliases": ["lý thuyết", "theory"]}),
            _claim({"claim_id": "c2", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 100.0, "unit_aliases": ["%", "phần trăm"], "context_anchor_aliases": ["thực hành", "practice"]}),
        ],
        "claim_quote_bindings": {"c1": ["Attend at least 80% of theory classes"], "c2": ["Participate 100% of practice hours"]},
    },
    {
        "query_id": "V2-CAL-04", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "en",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "In CT177H assessment, what are the percentage weights of the Midterm exam and Final practical exam?",
        "expected_quotes": ["Midterm exam 30%", "Final xam - Practical exam 50%"],
        "reference_answer": "Midterm exam is 30% and Final practical exam is 50%.",
        "answerability_reason": "Stated in Section 10.1 of CT177H_DeCuong.pdf p.4.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["midterm", "giữa kỳ"], "value_aliases": ["30%"]},
                    {"subject_aliases": ["final", "cuối kỳ", "practical"], "value_aliases": ["50%"]},
                ],
            }),
        ],
        "claim_quote_bindings": {"c1": ["Midterm exam 30%", "Final xam - Practical exam 50%"]},
    },
    {
        "query_id": "V2-CAL-05", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf",
        "query": "Trong CTU_01, Hàng đợi (Queue) thực hiện phép thêm và phép loại bỏ ở đầu nào, theo nguyên tắc gì và MakeNull_Queue khởi tạo Front, Rear bằng bao nhiêu?",
        "expected_quotes": ["cuối hàng(REAR)", "đầu hàng(FRONT)", "FIFO (First In First Out)", "Q->Front=-1; Q->Rear=-1"],
        "reference_answer": "Thêm ở cuối hàng (REAR), xóa ở đầu hàng (FRONT), nguyên tắc FIFO; MakeNull_Queue khởi tạo Front = -1 và Rear = -1.",
        "answerability_reason": "Multi-span p.56 & p.60 of CTU_01_CauTrucTuyenTinh.pdf.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["thêm", "chèn", "insert", "enqueue"], "value_aliases": ["rear", "cuối hàng"]},
                    {"subject_aliases": ["xóa", "loại bỏ", "delete", "dequeue"], "value_aliases": ["front", "đầu hàng"]},
                ],
            }),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["fifo"]]}),
            _claim({"claim_id": "c3", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": -1.0, "numeric_sign": -1, "context_anchor_aliases": ["front", "rear", "makenull_queue"]}),
        ],
        "claim_quote_bindings": {"c1": ["cuối hàng(REAR)", "đầu hàng(FRONT)"], "c2": ["FIFO (First In First Out)"], "c3": ["Q->Front=-1; Q->Rear=-1"]},
    },
    {
        "query_id": "V2-CAL-06", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "code_condition", "language": "vi",
        "doc_rel": "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf",
        "query": "Trong cài đặt ngăn xếp bằng mảng ở CTU_01, MakeNull_Stack khởi tạo Top_idx bằng gì và khi Pop ngăn xếp không rỗng thì Top_idx thay đổi thế nào?",
        "expected_quotes": ["S->Top_idx=MaxLength", "S->Top_idx=S->Top_idx+1"],
        "reference_answer": "MakeNull_Stack khởi tạo Top_idx = MaxLength; khi Pop tăng Top_idx thêm 1.",
        "answerability_reason": "p.48 & p.52 of CTU_01_CauTrucTuyenTinh.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["maxlength"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["+1", "+ 1", "tăng 1", "tăng lên 1", "tăng thêm 1"]]}),
        ],
        "claim_quote_bindings": {"c1": ["S->Top_idx=MaxLength"], "c2": ["S->Top_idx=S->Top_idx+1"]},
    },
    {
        "query_id": "V2-CAL-07", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "condition_bound", "language": "vi",
        "doc_rel": "original_18_run2/CTU_02_CauTrucCay.pdf",
        "query": "Theo tài liệu CTU_02 về cấu trúc cây, nút trung gian (interior node) được định nghĩa bằng hai điều kiện nào, và bậc của nút lá bằng bao nhiêu?",
        "expected_quotes": ["bậc nút lá =0", "nút có bậc khác 0 và", "không phải là nút gốc"],
        "reference_answer": "Nút trung gian có bậc khác 0 và không phải là nút gốc; bậc của nút lá bằng 0.",
        "answerability_reason": "CTU_02_CauTrucCay.pdf p.6-7 basic tree terminology.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 0.0, "context_anchor_aliases": ["lá", "leaf", "bậc"]}),
            _claim({"claim_id": "c2", "claim_type": "NEGATION_POLARITY", "condition_aliases": ["trung gian", "interior"], "predicate_aliases": ["nút gốc", "gốc", "root"], "expected_negated": True}),
        ],
        "claim_quote_bindings": {"c1": ["bậc nút lá =0"], "c2": ["nút có bậc khác 0 và", "không phải là nút gốc"]},
    },
    {
        "query_id": "V2-CAL-08", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "formula_and_example", "language": "vi",
        "doc_rel": "original_18_run2/CTU_02_CauTrucCay.pdf",
        "query": "Độ dài đường đi trên cây được tính theo công thức nào và chiều cao của một nút được định nghĩa ra sao trong CTU_02?",
        "expected_quotes": ["Độ dài đường đi bằng số nút trên đường đi trừ 1", "Chiều cao của 1 nút là độ dài đường đi từ nút đó đến", "nút lá xa nhất"],
        "reference_answer": "Độ dài đường đi bằng số nút trên đường đi trừ 1; chiều cao của một nút là độ dài đường đi từ nút đó đến nút lá xa nhất.",
        "answerability_reason": "CTU_02_CauTrucCay.pdf p.8.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["trừ 1", "- 1", "-1"], ["lá xa nhất", "xa nhất"]]}),
        ],
        "claim_quote_bindings": {"c1": ["Độ dài đường đi bằng số nút trên đường đi trừ 1", "nút lá xa nhất"]},
    },
    {
        "query_id": "V2-CAL-09", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "original_18_run2/CTU_05_SapXep.pdf",
        "query": "Trong CTU_05 về sắp xếp chọn (Selection sort), số phép so sánh và số lần hoán vị tối đa là bao nhiêu?",
        "expected_quotes": ["Số phép so sánh: O(n 2 )", "Số lần hoán vị tối đa: O(n)"],
        "reference_answer": "Selection sort có số phép so sánh O(n^2) và số lần hoán vị tối đa O(n).",
        "answerability_reason": "CTU_05_SapXep.pdf p.16.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["so sánh", "comparison"], "value_aliases": ["o(n^2)", "o(n2)", "o(n²)", "o(n 2 )"]},
                    {"subject_aliases": ["hoán vị", "swap"], "value_aliases": ["o(n)"]},
                ],
            }),
        ],
        "claim_quote_bindings": {"c1": ["Số phép so sánh: O(n 2 )", "Số lần hoán vị tối đa: O(n)"]},
    },
    {
        "query_id": "V2-CAL-10", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "original_18_run2/CTU_05_SapXep.pdf",
        "query": "Trong Heap sort cài đặt trên mảng với gốc là a[0] ở CTU_05, con trái và con phải của nút trong a[i] nằm ở vị trí nào và nút trong cuối cùng là nút nào?",
        "expected_quotes": ["con trái là a[2i+1] và con phải là a[2i+2]", "a[(n-2)/2]"],
        "reference_answer": "Con trái là a[2i+1], con phải là a[2i+2], và nút trong cuối cùng là a[(n-2)/2].",
        "answerability_reason": "CTU_05_SapXep.pdf p.49.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["con trái", "left"], "value_aliases": ["2i+1", "2i + 1"]},
                    {"subject_aliases": ["con phải", "right"], "value_aliases": ["2i+2", "2i + 2"]},
                ],
            }),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["(n-2)/2", "(n - 2)/2", "(n - 2) / 2"]]}),
        ],
        "claim_quote_bindings": {"c1": ["con trái là a[2i+1] và con phải là a[2i+2]"], "c2": ["a[(n-2)/2]"]},
    },
    {
        "query_id": "V2-CAL-11", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "original_18_run2/CTDL_TomTat_OnTap.docx",
        "query": "Theo tài liệu CTDL_TomTat_OnTap.docx, độ phức tạp truy cập phần tử và chèn/xóa giữa của mảng khác gì so với danh sách liên kết?",
        "expected_quotes": ["Mảng: truy cập O(1), chèn/xóa giữa O(n).", "Danh sách liên kết: chèn/xóa O(1) tại vị trí đã biết, truy cập thứ k O(n)."],
        "reference_answer": "Mảng truy cập O(1), chèn/xóa giữa O(n); danh sách liên kết chèn/xóa O(1) tại vị trí đã biết, truy cập thứ k O(n).",
        "answerability_reason": "Section 3 of CTDL_TomTat_OnTap.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["o(1)"], ["o(n)"], ["vị trí đã biết"]]}),
        ],
        "claim_quote_bindings": {"c1": ["Mảng: truy cập O(1), chèn/xóa giữa O(n).", "Danh sách liên kết: chèn/xóa O(1) tại vị trí đã biết, truy cập thứ k O(n)."]},
    },
    {
        "query_id": "V2-CAL-12", "split": "calibration", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "original_18_run2/CTDL_TomTat_OnTap.docx",
        "query": "Theo CTDL_TomTat_OnTap.docx, cận dưới tối thiểu của thuật toán sắp xếp so sánh là bao nhiêu và tìm kiếm nhị phân có độ phức tạp gì?",
        "expected_quotes": ["Tìm tuần tự O(n); tìm nhị phân O(log n); sắp xếp so sánh tối thiểu Ω(n log n)."],
        "reference_answer": "Sắp xếp so sánh tối thiểu Ω(n log n) và tìm kiếm nhị phân O(log n).",
        "answerability_reason": "Section 2 of CTDL_TomTat_OnTap.docx.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["nhị phân", "binary"], "value_aliases": ["o(log n)", "o(logn)"]},
                    {"subject_aliases": ["sắp xếp", "sort"], "value_aliases": ["n log n", "nlogn"]},
                ],
            }),
        ],
        "claim_quote_bindings": {"c1": ["Tìm tuần tự O(n); tìm nhị phân O(log n); sắp xếp so sánh tối thiểu Ω(n log n)."]},
    },
    # --- 8 Negative Unanswerable Calibration Queries ---
    {"query_id": "V2-CAL-13", "split": "calibration", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "en", "doc_rel": "original_18_run2/CT177H_DeCuong.pdf", "query": "What is the tuition fee per credit in VND stated in the CT177H syllabus?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Tuition fee is not present in CT177H_DeCuong.pdf.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-CAL-14", "split": "calibration", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf", "query": "Trong CTU_01, độ phức tạp bộ nhớ của Skip List nhiều tầng với xác suất p = 0.25 là bao nhiêu?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Skip List is absent from CTU_01.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-CAL-15", "split": "calibration", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "original_18_run2/CTU_02_CauTrucCay.pdf", "query": "Trong CTU_02, thuật toán Splay Tree dùng phép xoay Zig-Zag tốn bao nhiêu nanosecond trên CPU Intel?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Splay Tree CPU timing is absent from CTU_02.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-CAL-16", "split": "calibration", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "original_18_run2/CTU_05_SapXep.pdf", "query": "Trong CTU_05, TimSort của Python sử dụng minrun tối thiểu bằng bao nhiêu phần tử?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "TimSort is absent from CTU_05.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-CAL-17", "split": "calibration", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "en", "doc_rel": None, "query": "What is the default maximum WAL segment size in PostgreSQL 17?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "PostgreSQL internals are outside the calibration corpus.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-CAL-18", "split": "calibration", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "vi", "doc_rel": None, "query": "Giao thức TLS 1.3 loại bỏ những thuật toán trao đổi khóa cũ nào so với TLS 1.2?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "TLS 1.3 is outside the calibration corpus.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-CAL-19", "split": "calibration", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "en", "doc_rel": None, "query": "How many parameters does the Llama-3.1-70B-Instruct transformer model have?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "LLM architecture details are outside the calibration corpus.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-CAL-20", "split": "calibration", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "vi", "doc_rel": None, "query": "Điểm sôi tiêu chuẩn của oxy lỏng ở áp suất 1 atm là bao nhiêu độ Kelvin?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Cryogenic physics is outside the calibration corpus.", "claims": [], "claim_quote_bindings": {}},
]


# ---------------------------------------------------------------------------
# 40 BRAND-NEW UNTOUCHED HOLDOUT V2 QUERIES (28 Positive >= 28 + 12 Negative >= 12)
# Drawn strictly from V2_HOLDOUT_DOC_RELS (ZERO overlap with Calibration V2 OR Run 1 Holdout!)
# ---------------------------------------------------------------------------
V2_HOLDOUT_QUERY_SPECS: list[dict[str, Any]] = [
    # === DOC 1: Báo cáo NCKH tham khảo.docx (14 Positive: V2-HLD-01 .. V2-HLD-14) ===
    {
        "query_id": "V2-HLD-01", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_unit_inequality", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Theo báo cáo NCKH dự đoán năng suất lúa, Đồng bằng sông Cửu Long chiếm bao nhiêu phần trăm diện tích gieo trồng, sản lượng lúa, gạo xuất khẩu và nguồn lương thực trong nước?",
        "expected_quotes": ["chiếm 52% diện tích gieo trồng, đóng góp 50% sản lượng lúa, 90% gạo xuất khẩu và hơn 70% nguồn lương thực trong nước"],
        "reference_answer": "ĐBSCL chiếm 52% diện tích gieo trồng, đóng góp 50% sản lượng lúa, 90% gạo xuất khẩu và hơn 70% nguồn lương thực trong nước.",
        "answerability_reason": "Explicitly stated in Báo cáo NCKH tham khảo.docx Introduction.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 52.0, "unit_aliases": ["%", "phần trăm"], "context_anchor_aliases": ["diện tích"]}),
            _claim({"claim_id": "c2", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 50.0, "unit_aliases": ["%", "phần trăm"], "context_anchor_aliases": ["sản lượng"]}),
            _claim({"claim_id": "c3", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 90.0, "unit_aliases": ["%", "phần trăm"], "context_anchor_aliases": ["xuất khẩu"]}),
            _claim({"claim_id": "c4", "claim_type": "INEQUALITY_OPERATOR", "target_aliases": ["70%", "70 %"], "expected_operator": "GT"}),
        ],
        "claim_quote_bindings": {
            "c1": ["52% diện tích gieo trồng"],
            "c2": ["50% sản lượng lúa"],
            "c3": ["90% gạo xuất khẩu"],
            "c4": ["hơn 70% nguồn lương thực trong nước"],
        },
    },
    {
        "query_id": "V2-HLD-02", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "relation_mapping_en", "language": "en",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "According to the English Abstract of the rice yield prediction report, which technologies are used for the user interface, processing logic, data storage, weather API, and machine learning model?",
        "expected_quotes": ["developed using ReactJS for the user interface and NodeJS for processing logic, with data stored in MySQL", "WeatherAPI.com API to collect weather data, and the rice yield prediction model is built using Scikit-learn (Sklearn) in Python"],
        "reference_answer": "ReactJS for user interface, NodeJS for processing logic, MySQL for data storage, WeatherAPI.com API for weather data, and Scikit-learn (Sklearn) in Python for the prediction model.",
        "answerability_reason": "Explicitly stated in the English Abstract of Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["user interface", "ui", "giao diện"], "value_aliases": ["reactjs", "react.js", "react"]},
                    {"subject_aliases": ["processing logic", "logic", "xử lý"], "value_aliases": ["nodejs", "node.js"]},
                    {"subject_aliases": ["data stored", "storage", "lưu trữ"], "value_aliases": ["mysql"]},
                ],
            }),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["weatherapi.com", "weatherapi"], ["scikit-learn", "sklearn"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["ReactJS for the user interface and NodeJS for processing logic, with data stored in MySQL"],
            "c2": ["WeatherAPI.com API to collect weather data, and the rice yield prediction model is built using Scikit-learn"],
        },
    },
    {
        "query_id": "V2-HLD-03", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "enum_and_negation", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trong phạm vi nghiên cứu của báo cáo NCKH dự đoán năng suất lúa, nghiên cứu tiến hành trên ba vụ mùa chính nào và những yếu tố nào được nêu rõ là KHÔNG xem xét?",
        "expected_quotes": ["ba vụ mùa chính gồm Đông Xuân, Hè Thu và Thu Đông", "đề tài không xem xét các yếu tố như phân bón hay sâu bệnh"],
        "reference_answer": "Ba vụ mùa chính là Đông Xuân, Hè Thu và Thu Đông; đề tài không xem xét các yếu tố phân bón và sâu bệnh.",
        "answerability_reason": "Multi-span scope section in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["đông xuân"], ["hè thu"], ["thu đông"]]}),
            _claim({"claim_id": "c2", "claim_type": "NEGATION_POLARITY", "condition_aliases": ["phân bón", "sâu bệnh"], "predicate_aliases": ["xem xét", "đưa vào", "xét đến", "tính đến"], "expected_negated": True}),
            _claim({"claim_id": "c3", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["phân bón"], ["sâu bệnh"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["ba vụ mùa chính gồm Đông Xuân, Hè Thu và Thu Đông"],
            "c2": ["đề tài không xem xét các yếu tố như phân bón hay sâu bệnh"],
            "c3": ["đề tài không xem xét các yếu tố như phân bón hay sâu bệnh"],
        },
    },
    {
        "query_id": "V2-HLD-04", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "enum_and_definition", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trong báo cáo NCKH, dữ liệu nghiên cứu được lấy từ hai nguồn chính nào (ở trạng thái đã hay chưa qua xử lý) và các từ viết tắt GEE, NDVI, EVI đại diện cho cụm từ tiếng Anh nào?",
        "expected_quotes": ["hai nguồn chính gồm Google Earth Engine và Cục Thống kê Việt Nam, đều ở dạng chưa qua xử lý", "Google Earth Engine", "Normalized Difference Vegetation Index", "Enhanced Vegetation Index"],
        "reference_answer": "Hai nguồn chính là Google Earth Engine và Cục Thống kê Việt Nam (đều ở dạng chưa qua xử lý); GEE = Google Earth Engine, NDVI = Normalized Difference Vegetation Index, EVI = Enhanced Vegetation Index.",
        "answerability_reason": "Multi-span across abbreviations table and scope section of Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["google earth engine"], ["cục thống kê việt nam"], ["chưa qua xử lý", "nguyên bản", "thô"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["normalized difference vegetation index"], ["enhanced vegetation index"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["hai nguồn chính gồm Google Earth Engine và Cục Thống kê Việt Nam, đều ở dạng chưa qua xử lý"],
            "c2": ["Normalized Difference Vegetation Index", "Enhanced Vegetation Index"],
        },
    },
    {
        "query_id": "V2-HLD-05", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trong báo cáo NCKH dự đoán năng suất lúa, MongoDB và MySQL mỗi hệ quản trị CSDL được dùng để lưu trữ loại dữ liệu nào?",
        "expected_quotes": ["MongoDB: Lưu trữ dữ liệu phi cấu trúc và đa phương thức", "MySQL: Lưu trữ dữ liệu quan hệ có cấu trúc"],
        "reference_answer": "MongoDB lưu trữ dữ liệu phi cấu trúc/đa phương thức (và thông tin đăng nhập, xác thực); MySQL lưu trữ dữ liệu quan hệ có cấu trúc (người dùng, mẫu ruộng, lịch sử dự đoán).",
        "answerability_reason": "Database architecture section of Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["mongodb"], "value_aliases": ["phi cấu trúc", "đa phương thức", "nhật ký", "đăng nhập", "xác thực", "jwt", "nosql"]},
                    {"subject_aliases": ["mysql"], "value_aliases": ["quan hệ", "có cấu trúc", "mẫu ruộng", "lịch sử dự đoán", "giao dịch"]},
                ],
            }),
        ],
        "claim_quote_bindings": {
            "c1": ["MongoDB: Lưu trữ dữ liệu phi cấu trúc và đa phương thức", "MySQL: Lưu trữ dữ liệu quan hệ có cấu trúc"],
        },
    },
    {
        "query_id": "V2-HLD-06", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_and_entities", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Theo Chương 1 báo cáo NCKH, nền tảng Nodejs được tạo bởi ai, từ năm nào, và xây dựng trên những nền tảng kỹ thuật nào?",
        "expected_quotes": ["Nodejs là một nền tảng được xây dựng trên V8 JavaScript engine của Google, libUV", "tạo bởi Ryan Dahl từ năm 2009"],
        "reference_answer": "Nodejs do Ryan Dahl tạo ra từ năm 2009, xây dựng trên V8 JavaScript engine của Google và libUV.",
        "answerability_reason": "Chapter 1 Nodejs description in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["ryan dahl"], ["v8"], ["libuv"]]}),
            _claim({"claim_id": "c2", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 2009.0, "unit_aliases": ["năm", "2009"]}),
        ],
        "claim_quote_bindings": {
            "c1": ["Nodejs là một nền tảng được xây dựng trên V8 JavaScript engine của Google, libUV", "tạo bởi Ryan Dahl từ năm 2009"],
            "c2": ["tạo bởi Ryan Dahl từ năm 2009"],
        },
    },
    {
        "query_id": "V2-HLD-07", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "enum_and_concept", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Theo Chương 1 báo cáo NCKH, thuật toán XGBoost tối ưu hóa hàm mất mát dựa trên đạo hàm bậc mấy và giảm overfitting thông qua cơ chế regularization nào?",
        "expected_quotes": ["tối ưu hóa hàm mất mát dựa trên đạo hàm bậc hai (second-order gradient)", "giảm thiểu hiện tượng quá khớp (overfitting) thông qua các cơ chế regularization (L1 và L2)"],
        "reference_answer": "XGBoost tối ưu hàm mất mát bằng đạo hàm bậc hai (second-order gradient) và giảm overfitting bằng regularization L1 và L2.",
        "answerability_reason": "Multi-span XGBoost theory section in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["bậc hai", "bậc 2", "second-order"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["l1"], ["l2"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["tối ưu hóa hàm mất mát dựa trên đạo hàm bậc hai (second-order gradient)"],
            "c2": ["cơ chế regularization (L1 và L2)"],
        },
    },
    {
        "query_id": "V2-HLD-08", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_unit_multi_span", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trong thí nghiệm XGBoost của báo cáo NCKH, tập dữ liệu final_dataset.csv gồm bao nhiêu mẫu và bao nhiêu thuộc tính đầu vào, được chia tỷ lệ Train+Validation và Test là bao nhiêu (số mẫu tương ứng) với random_state nào?",
        "expected_quotes": ["final_dataset.csv, gồm 1.386 mẫu với 16 thuộc tính đầu vào", "Train + Validation): 90% dữ liệu (1.247 mẫu)", "Test): 10% dữ liệu (139 mẫu)", "random_state=42"],
        "reference_answer": "final_dataset.csv gồm 1.386 mẫu với 16 thuộc tính đầu vào; chia Train + Validation 90% (1.247 mẫu) và Test 10% (139 mẫu) với random_state=42.",
        "answerability_reason": "Multi-span dataset split section in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["1.386", "1386"], ["16"]]}),
            _claim({
                "claim_id": "c2", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["train", "huấn luyện"], "value_aliases": ["90%", "1.247", "1247"]},
                    {"subject_aliases": ["test", "kiểm tra"], "value_aliases": ["10%", "139"]},
                ],
            }),
            _claim({"claim_id": "c3", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 42.0, "context_anchor_aliases": ["random_state"]}),
        ],
        "claim_quote_bindings": {
            "c1": ["final_dataset.csv, gồm 1.386 mẫu với 16 thuộc tính đầu vào"],
            "c2": ["Train + Validation): 90% dữ liệu (1.247 mẫu)", "Test): 10% dữ liệu (139 mẫu)"],
            "c3": ["random_state=42"],
        },
    },
    {
        "query_id": "V2-HLD-09", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_unit_multi_part", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trong quá trình tối ưu siêu tham số XGBoost bằng GridSearchCV ở báo cáo NCKH, số fold cross-validation, tổng số tổ hợp tham số khảo sát và tổng số lượt huấn luyện tương ứng là bao nhiêu?",
        "expected_quotes": ["GridSearchCV với 5-fold cross-validation", "Tổng cộng có 128 tổ hợp tham số, tương ứng với 640 lượt huấn luyện (128 × 5-fold)"],
        "reference_answer": "5-fold cross-validation, 128 tổ hợp tham số, tương ứng 640 lượt huấn luyện.",
        "answerability_reason": "Hyperparameter optimization section of Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 5.0, "unit_aliases": ["fold", "5-fold"]}),
            _claim({"claim_id": "c2", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 128.0, "unit_aliases": ["tổ hợp", "combination"]}),
            _claim({"claim_id": "c3", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 640.0, "unit_aliases": ["lượt", "lần", "run", "train"]}),
        ],
        "claim_quote_bindings": {
            "c1": ["GridSearchCV với 5-fold cross-validation"],
            "c2": ["Tổng cộng có 128 tổ hợp tham số, tương ứng với 640 lượt huấn luyện"],
            "c3": ["Tổng cộng có 128 tổ hợp tham số, tương ứng với 640 lượt huấn luyện"],
        },
    },
    {
        "query_id": "V2-HLD-10", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Bộ siêu tham số tối ưu của mô hình XGBoost trong báo cáo NCKH có giá trị cụ thể bao nhiêu cho n_estimators, max_depth, learning_rate, reg_alpha và reg_lambda?",
        "expected_quotes": ["'colsample_bytree': 0.8,  'learning_rate': 0.03,  'max_depth': 6,  'n_estimators': 500,  'reg_alpha': 0.1,  'reg_lambda': 1,  'subsample': 0.8"],
        "reference_answer": "n_estimators = 500, max_depth = 6, learning_rate = 0.03, reg_alpha = 0.1, reg_lambda = 1.",
        "answerability_reason": "Optimal hyperparameter dictionary in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["n_estimators"], "value_aliases": ["500"]},
                    {"subject_aliases": ["max_depth"], "value_aliases": ["6"]},
                    {"subject_aliases": ["learning_rate"], "value_aliases": ["0.03"]},
                    {"subject_aliases": ["reg_alpha"], "value_aliases": ["0.1"]},
                    {"subject_aliases": ["reg_lambda"], "value_aliases": ["1"]},
                ],
            }),
        ],
        "claim_quote_bindings": {
            "c1": ["'learning_rate': 0.03,  'max_depth': 6,  'n_estimators': 500,  'reg_alpha': 0.1,  'reg_lambda': 1"],
        },
    },
    {
        "query_id": "V2-HLD-11", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_unit_relation", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trên tập kiểm tra (Test set cuối cùng, Bảng 24) của báo cáo NCKH, mô hình XGBoost đạt giá trị RMSE, MAE (kèm đơn vị sai số dự đoán tính theo tạ/ha) và R² bằng bao nhiêu?",
        "expected_quotes": ["| RMSE | 5.2352 |", "| MAE | 3.3372 |", "| R² | 0.8445 |", "±5.2 tạ/ha"],
        "reference_answer": "RMSE = 5.2352 (khoảng ±5.2 tạ/ha), MAE = 3.3372 (khoảng 3.3 tạ/ha), R² = 0.8445.",
        "answerability_reason": "Table 24 and following interpretation lines in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["rmse"], "value_aliases": ["5.2352", "5.24", "5.23", "5.2"]},
                    {"subject_aliases": ["mae"], "value_aliases": ["3.3372", "3.34", "3.33", "3.3"]},
                    {"subject_aliases": ["r²", "r2", "r^2"], "value_aliases": ["0.8445", "0.84"]},
                ],
            }),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["tạ/ha", "tạ / ha"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["| RMSE | 5.2352 |"],
            "c2": ["±5.2 tạ/ha"],
        },
    },
    {
        "query_id": "V2-HLD-12", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_unit_bounds", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trong chức năng quản lý thông tin cá nhân của báo cáo NCKH, các ràng buộc dữ liệu đầu vào đối với Họ và tên, Số điện thoại, Địa chỉ và Avatar là gì?",
        "expected_quotes": ["Họ và tên: Không rỗng, tối đa 150 ký tự", "Số điện thoại: 10 chữ số, bắt đầu bằng 0", "Địa chỉ: Không rỗng, tối đa 255 ký tự", "Avatar (nếu có): Định dạng jpg/png, kích thước ≤ 5MB"],
        "reference_answer": "Họ và tên tối đa 150 ký tự (không rỗng); số điện thoại 10 chữ số bắt đầu bằng 0; địa chỉ tối đa 255 ký tự (không rỗng); Avatar định dạng jpg/png, kích thước <= 5MB.",
        "answerability_reason": "Input validation rules for personal profile in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 150.0, "unit_aliases": ["ký tự"], "context_anchor_aliases": ["họ và tên", "họ tên"]}),
            _claim({"claim_id": "c2", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 10.0, "unit_aliases": ["chữ số", "số"], "context_anchor_aliases": ["điện thoại"]}),
            _claim({"claim_id": "c3", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 255.0, "unit_aliases": ["ký tự"], "context_anchor_aliases": ["địa chỉ"]}),
            _claim({"claim_id": "c4", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 5.0, "unit_aliases": ["mb"], "forbidden_unit_aliases": ["gb", "kb"], "context_anchor_aliases": ["avatar"]}),
        ],
        "claim_quote_bindings": {
            "c1": ["Họ và tên: Không rỗng, tối đa 150 ký tự"],
            "c2": ["Số điện thoại: 10 chữ số, bắt đầu bằng 0"],
            "c3": ["Địa chỉ: Không rỗng, tối đa 255 ký tự"],
            "c4": ["Avatar (nếu có): Định dạng jpg/png, kích thước ≤ 5MB"],
        },
    },
    {
        "query_id": "V2-HLD-13", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "negation_and_limitations", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Trong phần hạn chế ở Phần III Kết luận của báo cáo NCKH, hệ thống hiện CHƯA tích hợp hai công nghệ/tính năng trực tiếp nào về dữ liệu đồng ruộng và trực quan hóa bản đồ?",
        "expected_quotes": ["chưa có khả năng kết nối và thu thập trực tiếp dữ liệu cảm biến IoT tại đồng ruộng", "chưa tích hợp bản đồ không gian (GIS)"],
        "reference_answer": "Hệ thống chưa tích hợp cảm biến IoT thời gian thực tại đồng ruộng và chưa tích hợp bản đồ không gian (GIS).",
        "answerability_reason": "Limitations section in Part III of Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NEGATION_POLARITY", "condition_aliases": ["iot", "cảm biến"], "predicate_aliases": ["tích hợp", "kết nối", "thu thập", "khả năng"], "expected_negated": True}),
            _claim({"claim_id": "c2", "claim_type": "NEGATION_POLARITY", "condition_aliases": ["gis", "bản đồ"], "predicate_aliases": ["tích hợp", "hỗ trợ", "có"], "expected_negated": True}),
            _claim({"claim_id": "c3", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["iot"], ["gis"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["chưa có khả năng kết nối và thu thập trực tiếp dữ liệu cảm biến IoT tại đồng ruộng"],
            "c2": ["chưa tích hợp bản đồ không gian (GIS)"],
            "c3": ["chưa có khả năng kết nối và thu thập trực tiếp dữ liệu cảm biến IoT tại đồng ruộng", "chưa tích hợp bản đồ không gian (GIS)"],
        },
    },
    {
        "query_id": "V2-HLD-14", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_unit_enum", "language": "vi",
        "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx",
        "query": "Theo phần Các nghiên cứu ngoài nước (Bài báo [3]) trong báo cáo NCKH, dữ liệu khí hậu được thu thập từ bao nhiêu trạm khí tượng, ở quốc gia nào, trong giai đoạn nào, và xử lý bằng những mô hình nào?",
        "expected_quotes": ["75 trạm khí tượng tại Trung Quốc (1981–2010) được xử lý bằng hồi quy tuyến tính bội (MLR) và ba thuật toán học máy gồm BP, SVM và RF"],
        "reference_answer": "75 trạm khí tượng tại Trung Quốc giai đoạn 1981–2010, xử lý bằng MLR và ba thuật toán học máy BP, SVM và RF.",
        "answerability_reason": "Related foreign studies section in Báo cáo NCKH tham khảo.docx.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": 75.0, "unit_aliases": ["trạm"]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["trung quốc"], ["1981"], ["2010"], ["mlr", "hồi quy tuyến tính bội"], ["bp"], ["svm"], ["rf"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["75 trạm khí tượng tại Trung Quốc (1981–2010)"],
            "c2": ["75 trạm khí tượng tại Trung Quốc (1981–2010) được xử lý bằng hồi quy tuyến tính bội (MLR) và ba thuật toán học máy gồm BP, SVM và RF"],
        },
    },

    # === DOC 2: CTU_04_DoPhucTapGiaiThuat.pdf (10 Positive: V2-HLD-15 .. V2-HLD-24) ===
    {
        "query_id": "V2-HLD-15", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "formula_and_condition", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Theo slide CTU_04 (trang 6), định nghĩa hàm T(n) có tỷ suất tăng f(n) yêu cầu tồn tại hằng C và n0 thỏa mãn điều kiện và bất đẳng thức nào?",
        "expected_quotes": ["T(n) có tỷ suất tăng f(n) nếu tồn tại hằng C > 0", "T(n)                ≤  Cf(n)     ∀  n   ≥  n0"],
        "reference_answer": "Tồn tại hằng C > 0 và n0 sao cho T(n) <= C * f(n) với mọi n >= n0.",
        "answerability_reason": "Formal Big-O growth-rate definition on p.6 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "INEQUALITY_OPERATOR", "target_aliases": ["c", "hằng c"], "expected_operator": "GT"}),
            _claim({"claim_id": "c2", "claim_type": "INEQUALITY_OPERATOR", "target_aliases": ["cf(n)", "c*f(n)", "c.f(n)", "c f(n)"], "expected_operator": "LE"}),
            _claim({"claim_id": "c3", "claim_type": "INEQUALITY_OPERATOR", "target_aliases": ["n0", "n_0"], "expected_operator": "GE"}),
        ],
        "claim_quote_bindings": {
            "c1": ["T(n) có tỷ suất tăng f(n) nếu tồn tại hằng C > 0"],
            "c2": ["Cf(n)"],
            "c3": ["n0"],
        },
    },
    {
        "query_id": "V2-HLD-16", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "numeric_and_rule", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Trong ví dụ chứng minh tỷ suất tăng của T(n) = 3n^3 + 2n là n^3 ở trang 8 CTU_04, slide chọn hằng số C và n0 bằng bao nhiêu, và quy tắc cho hàm đa thức T(n) là gì?",
        "expected_quotes": ["Chọn C = 5, chọn n0 = 0", "T(n) là đa thức của n thì tỷ suất tăng là bậc cao"],
        "reference_answer": "Chọn C = 5 và n0 = 0; quy tắc: nếu T(n) là đa thức của n thì tỷ suất tăng là bậc cao nhất của n.",
        "answerability_reason": "p.8 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["c"], "value_aliases": ["5"]},
                    {"subject_aliases": ["n0", "n_0"], "value_aliases": ["0"]},
                ],
            }),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["bậc cao nhất"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["Chọn C = 5, chọn n0 = 0"],
            "c2": ["T(n) là đa thức của n thì tỷ suất tăng là bậc cao"],
        },
    },
    {
        "query_id": "V2-HLD-17", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "relation_and_inequality", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Ở trang 9 CTU_04 khi so sánh P1 có T1(n) = 100n^2 và P2 có T2(n) = 5n^3, quan hệ giữa T1(n) và T2(n) như thế nào khi n <= 20 và khi n > 20?",
        "expected_quotes": ["Xét nếu n         ≤  20 thì T1(n)         ≥  T2(n)", "Xét nếu n > 20 thì T1(n) < T2(n)"],
        "reference_answer": "Khi n <= 20 thì T1(n) >= T2(n); khi n > 20 thì T1(n) < T2(n).",
        "answerability_reason": "p.9 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["n <= 20", "n ≤ 20", "nhỏ hơn hoặc bằng 20"], "value_aliases": ["t1(n) >= t2(n)", "t1(n) ≥ t2(n)", "lớn hơn hoặc bằng t2"]},
                    {"subject_aliases": ["n > 20", "lớn hơn 20"], "value_aliases": ["t1(n) < t2(n)", "nhỏ hơn t2"]},
                ],
            }),
        ],
        "claim_quote_bindings": {
            "c1": ["≤  20 thì T1(n)", "Xét nếu n > 20 thì T1(n) < T2(n)"],
        },
    },
    {
        "query_id": "V2-HLD-18", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "relation_mapping", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Theo quy tắc cộng và quy tắc nhân ở trang 12 CTU_04 với P1 có O(f1(n)) và P2 có O(f2(n)), độ phức tạp khi P1 và P2 thực thi nối tiếp nhau và khi lồng nhau lần lượt là gì?",
        "expected_quotes": ["Thời gian thực thi P1 và P2 nối tiếp nhau sẽ là:", "O(max(f1(n), f2(n))", "Thời gian thực thi P1 và P2 lồng nhau", "O(f1(n)            ×  f2(n))"],
        "reference_answer": "Nối tiếp nhau: O(max(f1(n), f2(n))); lồng nhau: O(f1(n) * f2(n)).",
        "answerability_reason": "p.12 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["nối tiếp", "quy tắc cộng"], "value_aliases": ["max(f1(n), f2(n))", "max(f1(n),f2(n))", "o(max(f1(n), f2(n)))"]},
                    {"subject_aliases": ["lồng nhau", "quy tắc nhân"], "value_aliases": ["f1(n) * f2(n)", "f1(n)*f2(n)", "f1(n) × f2(n)", "o(f1(n) * f2(n))", "o(f1(n)*f2(n))"]},
                ],
            }),
        ],
        "claim_quote_bindings": {
            "c1": ["O(max(f1(n), f2(n))", "Thời gian thực thi P1 và P2 lồng nhau"],
        },
    },
    {
        "query_id": "V2-HLD-19", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "negation_and_rules", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Theo trang 15 và 16 CTU_04, thời gian của các lệnh cơ bản (đọc, ghi, gán, so sánh) và lệnh if-else là bao nhiêu, và Cách 2 tính độ phức tạp KHÔNG áp dụng cho loại chương trình nào?",
        "expected_quotes": ["Đọc (read, scanf), ghi (write, printf), lệnh gán, so sánh:", "max (lệnh 1, lệnh 2) + điều kiện", "Cách 2: không áp dụng cho chương trình đệ quy"],
        "reference_answer": "Lệnh cơ bản là hằng số O(1); lệnh if-else là max(lệnh 1, lệnh 2) + điều kiện; Cách 2 không áp dụng cho chương trình đệ quy.",
        "answerability_reason": "p.15 & p.16 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["o(1)", "hằng số"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["max"], ["điều kiện"]]}),
            _claim({"claim_id": "c3", "claim_type": "NEGATION_POLARITY", "condition_aliases": ["cách 2"], "predicate_aliases": ["đệ quy", "áp dụng"], "expected_negated": True}),
        ],
        "claim_quote_bindings": {
            "c1": ["Đọc (read, scanf), ghi (write, printf), lệnh gán, so sánh:"],
            "c2": ["max (lệnh 1, lệnh 2) + điều kiện"],
            "c3": ["Cách 2: không áp dụng cho chương trình đệ quy"],
        },
    },
    {
        "query_id": "V2-HLD-20", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "code_sign_condition", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Trong mã nguồn hàm tim_kiem_nhi_phan ở trang 19 CTU_04, vòng lặp while chạy với điều kiện gì và hàm trả về giá trị bao nhiêu khi không tìm thấy x?",
        "expected_quotes": ["while (i <= j)", "return -1; // khong tim thay"],
        "reference_answer": "Vòng lặp while chạy với điều kiện i <= j và hàm trả về -1 khi không tìm thấy.",
        "answerability_reason": "Binary search C code on p.19 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "FORMULA_EQUIVALENCE", "expected_formula": "i <= j", "formula_variables": ["i", "j"]}),
            _claim({"claim_id": "c2", "claim_type": "NUMERIC_WITH_UNIT", "expected_number": -1.0, "numeric_sign": -1, "context_anchor_aliases": ["không tìm thấy", "trả về", "return"]}),
        ],
        "claim_quote_bindings": {
            "c1": ["while (i <= j)"],
            "c2": ["return -1; // khong tim thay"],
        },
    },
    {
        "query_id": "V2-HLD-21", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "condition_bound_code", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Trong hàm đệ quy giai_thua(int n) ở trang 21 CTU_04, điều kiện dừng là gì, trả về giá trị bao nhiêu, và nhánh else gọi đệ quy theo biểu thức nào?",
        "expected_quotes": ["if (n == 0)", "return 1;", "return n * giai_thua(n – 1);"],
        "reference_answer": "Khi n == 0 thì trả về 1; nhánh else trả về n * giai_thua(n - 1).",
        "answerability_reason": "Factorial recursion code on p.21 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "CONDITION_BOUND", "consequence_aliases": ["1", "trả về 1", "return 1"], "condition_aliases": ["n == 0", "n = 0", "n==0", "n bằng 0"], "forbidden_condition_aliases": ["n != 0", "n khác 0"]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["giai_thua(n - 1)", "giai_thua(n-1)", "giai_thua(n – 1)"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["if (n == 0)"],
            "c2": ["return n * giai_thua(n – 1);"],
        },
    },
    {
        "query_id": "V2-HLD-22", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "formula_and_limit", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Ở trang 31 CTU_04, tổng cấp số nhân S = 1 + a + a^2 + ... + a^n bằng công thức nào và khi n tiến ra vô cùng thì S tiến về biểu thức nào?",
        "expected_quotes": ["S = 1 + a + a2 + a3 + … + an = (an+1 -1)/(a-1)", "S tiến về 1/(1-a)"],
        "reference_answer": "S = (a^(n+1) - 1)/(a - 1), và khi n -> ∞ thì S tiến về 1/(1 - a).",
        "answerability_reason": "Geometric series identities on p.31 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["(a^(n+1)", "(an+1", "a^(n+1)"], ["a-1", "a - 1"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["1/(1-a)", "1 / (1 - a)", "1/(1 - a)"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["(an+1 -1)/(a-1)"],
            "c2": ["S tiến về 1/(1-a)"],
        },
    },
    {
        "query_id": "V2-HLD-23", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "formula_and_negation", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Theo trang 38 CTU_04, hàm d(n) được gọi là hàm có tính chất nhân (multiplicative function) khi thỏa mãn đẳng thức nào, và giữa d(n) = n^2 với d(n) = 3n^2 hàm nào là hàm nhân, hàm nào KHÔNG phải hàm nhân?",
        "expected_quotes": ["Hàm d(n) có tính nhân nếu và chỉ nếu d(x.y) =", "d(n) = n 2 là hàm nhân", "d(n) = 3n       2 không phải là hàm nhân"],
        "reference_answer": "d(x*y) = d(x)*d(y); d(n) = n^2 là hàm nhân, còn d(n) = 3n^2 không phải là hàm nhân.",
        "answerability_reason": "Multiplicative function definition and examples on p.38 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["d(x.y)", "d(x*y)", "d(xy)", "d(x·y)"], ["d(x)", "d(y)"]]}),
            _claim({"claim_id": "c2", "claim_type": "NEGATION_POLARITY", "condition_aliases": ["3n^2", "3n2", "3n 2", "3*n^2"], "predicate_aliases": ["hàm nhân", "tính nhân", "multiplicative"], "expected_negated": True}),
            _claim({"claim_id": "c3", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["n^2", "n2", "n 2"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["Hàm d(n) có tính nhân nếu và chỉ nếu d(x.y) ="],
            "c2": ["không phải là hàm nhân"],
            "c3": ["là hàm nhân"],
        },
    },
    {
        "query_id": "V2-HLD-24", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "multi_span_recurrence", "language": "vi",
        "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf",
        "query": "Trong CTU_04, với phương pháp chia để trị (trang 34) bài toán kích thước n được phân rã thành a bài toán con kích thước bao nhiêu và chi phí tổng hợp là gì, đồng thời phương trình BT4-1: T(n) = T(n/2) + 1 (T(1)=1) ở trang 49 có nghiệm độ phức tạp T(n) bằng bao nhiêu?",
        "expected_quotes": ["Một bài toán lớn có kích thước n, thành a bài", "Thời gian tổng hợp a bài toán con tốn d(n) thời", "T(n) = O(n log b alog b n) = O(n log1 logn) = O(logn)"],
        "reference_answer": "Phân rã thành a bài toán con kích thước n/b với thời gian tổng hợp d(n); phương trình T(n) = T(n/2) + 1 có độ phức tạp O(log n).",
        "answerability_reason": "Multi-span across p.34 and p.49 of CTU_04_DoPhucTapGiaiThuat.pdf.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["n/b", "n / b"], ["d(n)"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["o(logn)", "o(log n)"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["Một bài toán lớn có kích thước n, thành a bài", "Thời gian tổng hợp a bài toán con tốn d(n) thời"],
            "c2": ["O(logn)"],
        },
    },

    # === DOC 3: HAUI 2015 textbook (2 Positive: V2-HLD-25 .. V2-HLD-26) ===
    {
        "query_id": "V2-HLD-25", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "enum_two_pillars", "language": "vi",
        "doc_rel": "docs_tai_lieu_snapshot/01_REAL_WORLD/HAUI/43 gt cau truc du lieu va gt 2015.T.pdf",
        "query": "Theo mục 1.1 của giáo trình Cấu trúc dữ liệu và Giải thuật (ĐH Công nghiệp Hà Nội 2015), để xây dựng một mô hình tin học phản ánh bài toán thực tế cần chú trọng đến hai vấn đề nào?",
        "expected_quotes": ["Tổ chức biểu diễn các đổi tượng thực tế", "Xây dựng các thao tác xừ lý dữ liệu"],
        "reference_answer": "Hai vấn đề cần chú trọng là: (1) Tổ chức biểu diễn các đối tượng thực tế, và (2) Xây dựng các thao tác xử lý dữ liệu.",
        "answerability_reason": "Section 1.1 p.10 of HAUI 2015 textbook.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["tổ chức biểu diễn", "biểu diễn các đối tượng", "biểu diễn các đổi tượng"]]}),
            _claim({"claim_id": "c2", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["xây dựng các thao tác", "thao tác xử lý dữ liệu", "thao tác xừ lý dữ liệu"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["Tổ chức biểu diễn các đổi tượng thực tế"],
            "c2": ["Xây dựng các thao tác xừ lý dữ liệu"],
        },
    },
    {
        "query_id": "V2-HLD-26", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "relation_mapping_chapters", "language": "vi",
        "doc_rel": "docs_tai_lieu_snapshot/01_REAL_WORLD/HAUI/43 gt cau truc du lieu va gt 2015.T.pdf",
        "query": "Theo Lời nói đầu của giáo trình Cấu trúc dữ liệu và Giải thuật (HAUI 2015), năm chương của giáo trình lần lượt trình bày về những chủ đề chính nào?",
        "expected_quotes": ["Chương 1. Tổng quan về cấu trúc dữ liệu và giải thuật", "Chương 2. Đệ quy", "Chương 3. Danh sách tuyển tinh", "Chương 4. Cây, một dạng cấu trúc dữ liệu phi tuyến tính", "Chương 5. sắp xếp và tìm kiếm"],
        "reference_answer": "Chương 1: Tổng quan về CTDL và giải thuật; Chương 2: Đệ quy; Chương 3: Danh sách tuyến tính; Chương 4: Cây (cấu trúc phi tuyến tính); Chương 5: Sắp xếp và tìm kiếm.",
        "answerability_reason": "Preface p.8-9 of HAUI 2015 textbook.",
        "claims": [
            _claim({
                "claim_id": "c1", "claim_type": "RELATION_MAPPING",
                "relation_pairs": [
                    {"subject_aliases": ["chương 1"], "value_aliases": ["tổng quan"]},
                    {"subject_aliases": ["chương 2"], "value_aliases": ["đệ quy"]},
                    {"subject_aliases": ["chương 3"], "value_aliases": ["danh sách"]},
                    {"subject_aliases": ["chương 4"], "value_aliases": ["cây", "phi tuyến"]},
                    {"subject_aliases": ["chương 5"], "value_aliases": ["sắp xếp", "tìm kiếm"]},
                ],
            }),
        ],
        "claim_quote_bindings": {
            "c1": ["Chương 1. Tổng quan về cấu trúc dữ liệu và giải thuật", "Chương 2. Đệ quy", "Chương 4. Cây, một dạng cấu trúc dữ liệu phi tuyến tính", "Chương 5. sắp xếp và tìm kiếm"],
        },
    },

    # === DOC 4: README_nguon.md (2 Positive: V2-HLD-27 .. V2-HLD-28) ===
    {
        "query_id": "V2-HLD-27", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "enum_complete_formats", "language": "vi",
        "doc_rel": "original_18_run2/README_nguon.md",
        "query": "Theo mục Định dạng hệ thống hỗ trợ upload trong README_nguon.md, hệ thống hỗ trợ chính xác những phần mở rộng tệp nào?",
        "expected_quotes": [".pdf, .docx, .doc, .md, .markdown, .txt"],
        "reference_answer": "Hệ thống hỗ trợ 6 định dạng: .pdf, .docx, .doc, .md, .markdown, .txt.",
        "answerability_reason": "Explicitly listed at the end of README_nguon.md.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [[".pdf", "pdf"], [".docx", "docx"], [".doc"], [".md"], [".markdown", "markdown"], [".txt", "txt"]]}),
        ],
        "claim_quote_bindings": {
            "c1": [".pdf, .docx, .doc, .md, .markdown, .txt"],
        },
    },
    {
        "query_id": "V2-HLD-28", "split": "holdout", "answerability": "ANSWERABLE",
        "category": "enum_and_url", "language": "vi",
        "doc_rel": "original_18_run2/README_nguon.md",
        "query": "Theo README_nguon.md, mục Giáo trình / bài giảng PTIT liệt kê những tệp PDF nào và địa chỉ URL nguồn GitHub công khai là gì?",
        "expected_quotes": ["CTDL_GT_PTIT_GiaoTrinh.pdf", "CTDL_GT_PTIT_BaiGiang_2016.pdf", "CTDL_GT_PTIT_2013.pdf", "https://github.com/0xl4p/Giao-Trinh-PTIT"],
        "reference_answer": "Ba tệp PDF: CTDL_GT_PTIT_GiaoTrinh.pdf, CTDL_GT_PTIT_BaiGiang_2016.pdf, CTDL_GT_PTIT_2013.pdf; nguồn GitHub: https://github.com/0xl4p/Giao-Trinh-PTIT.",
        "answerability_reason": "PTIT section of README_nguon.md.",
        "claims": [
            _claim({"claim_id": "c1", "claim_type": "ENUM_COMPLETE_SET", "required_items": [["ctdl_gt_ptit_giaotrinh.pdf"], ["ctdl_gt_ptit_baigiang_2016.pdf"], ["ctdl_gt_ptit_2013.pdf"], ["github.com/0xl4p/giao-trinh-ptit"]]}),
        ],
        "claim_quote_bindings": {
            "c1": ["CTDL_GT_PTIT_GiaoTrinh.pdf", "https://github.com/0xl4p/Giao-Trinh-PTIT"],
        },
    },

    # === 12 HARD UNANSWERABLE / MISLEADING NEGATIVE HOLDOUT V2 QUERIES (V2-HLD-29 .. V2-HLD-40) ===
    {"query_id": "V2-HLD-29", "split": "holdout", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx", "query": "Trong báo cáo NCKH dự đoán năng suất lúa, mô hình lai LSTM–XGBoost đã huấn luyện đạt giá trị RMSE và R² bằng bao nhiêu trên tập kiểm tra?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "LSTM-XGBoost is only mentioned as future extension; no trained metrics exist.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-30", "split": "holdout", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx", "query": "Trong báo cáo NCKH, quá trình chạy 640 lượt huấn luyện GridSearchCV tiêu tốn chính xác bao nhiêu phút GPU trên card NVIDIA RTX nào?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "GPU hardware model and wall-clock training minutes are not reported.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-31", "split": "holdout", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "en", "doc_rel": "docs_Document_snapshot/Báo cáo NCKH tham khảo.docx", "query": "What is the exact monthly API subscription cost in USD for WeatherAPI.com used in the rice yield prediction report?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "WeatherAPI pricing is absent from the report.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-32", "split": "holdout", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "original_18_run2/CTU_04_DoPhucTapGiaiThuat.pdf", "query": "Trong CTU_04, định lý Akra–Bazzi cho phương trình đệ quy có bước chia không đều được chứng minh ở trang nào và công thức tích phân cụ thể ra sao?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Akra-Bazzi theorem does not appear in CTU_04.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-33", "split": "holdout", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "docs_tai_lieu_snapshot/01_REAL_WORLD/HAUI/43 gt cau truc du lieu va gt 2015.T.pdf", "query": "Giáo trình Cấu trúc dữ liệu và Giải thuật HAUI 2015 có mã số ISBN-13 và giá bìa niêm yết bao nhiêu nghìn đồng?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "ISBN-13 and cover price are not present in the HAUI PDF excerpt.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-34", "split": "holdout", "answerability": "UNANSWERABLE", "category": "misleading_lexical", "language": "vi", "doc_rel": "original_18_run2/README_nguon.md", "query": "Theo README_nguon.md, giới hạn dung lượng tối đa tính theo MB cho mỗi tệp PDF upload là bao nhiêu?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Upload size limit in MB is not stated in README_nguon.md.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-35", "split": "holdout", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "en", "doc_rel": None, "query": "What is the amortized time complexity of decrease-key in a Fibonacci heap?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Fibonacci heap is absent from all 4 holdout documents.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-36", "split": "holdout", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "vi", "doc_rel": None, "query": "Thuật toán đồng thuận Raft bầu chọn Leader bằng cơ chế Election Timeout trong khoảng bao nhiêu mili-giây?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Raft consensus is completely outside the holdout corpus.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-37", "split": "holdout", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "en", "doc_rel": None, "query": "Which PEP proposed making the Global Interpreter Lock optional in CPython 3.13?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "CPython PEP 703 is outside the holdout corpus.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-38", "split": "holdout", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "en", "doc_rel": None, "query": "What is the standard atmospheric boiling point of liquid nitrogen in Kelvin?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Physics constants are outside the holdout corpus.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-39", "split": "holdout", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "vi", "doc_rel": None, "query": "Trong kiến trúc Transformer gốc năm 2017, chiều vector d_model và số attention heads của cấu hình base là bao nhiêu?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "Transformer architecture hyperparameters are outside the holdout corpus.", "claims": [], "claim_quote_bindings": {}},
    {"query_id": "V2-HLD-40", "split": "holdout", "answerability": "UNANSWERABLE", "category": "out_of_corpus", "language": "vi", "doc_rel": None, "query": "Trong PostgreSQL pgvector, tham số mặc định ef_construction khi xây chỉ mục HNSW là bao nhiêu?", "expected_quotes": [], "reference_answer": None, "answerability_reason": "pgvector HNSW parameters are outside the holdout corpus.", "claims": [], "claim_quote_bindings": {}},
]

assert len(V2_CALIBRATION_QUERY_SPECS) == 20
assert sum(1 for q in V2_CALIBRATION_QUERY_SPECS if q["answerability"] == "ANSWERABLE") == 12
assert sum(1 for q in V2_CALIBRATION_QUERY_SPECS if q["answerability"] == "UNANSWERABLE") == 8
assert len(V2_HOLDOUT_QUERY_SPECS) == 40
assert sum(1 for q in V2_HOLDOUT_QUERY_SPECS if q["answerability"] == "ANSWERABLE") == 28
assert sum(1 for q in V2_HOLDOUT_QUERY_SPECS if q["answerability"] == "UNANSWERABLE") == 12


def _norm_ws(s: str) -> str:
    return " ".join((s or "").split()).casefold()


def build_final_eval_dataset_v2_manifest(
    dataset_root: Path = DATASET_ROOT,
) -> dict[str, Any]:
    """Parse all 10 V2 documents, resolve exact verbatim spans AND per-claim required_span_groups, and freeze SHA-256."""
    docs_meta: dict[str, dict[str, Any]] = {}
    canon_by_rel: dict[str, Any] = {}
    for split_name, rels in (("calibration", V2_CALIBRATION_DOC_RELS), ("holdout", V2_HOLDOUT_DOC_RELS)):
        for rel in rels:
            sha, ver_id, canon, cset = load_real_document(rel, dataset_root=dataset_root)
            docs_meta[rel] = {
                "doc_rel": rel,
                "split": split_name,
                "document_sha256": sha,
                "document_id": f"doc_{sha[:10]}",
                "document_version_id": ver_id,
                "eligible_spans": len(canon.source_spans),
                "parent_chunks": len(cset.parents),
                "child_chunks": len(cset.children),
            }
            canon_by_rel[rel] = canon

    resolved_queries: list[dict[str, Any]] = []
    for spec in V2_CALIBRATION_QUERY_SPECS + V2_HOLDOUT_QUERY_SPECS:
        q = dict(spec)
        rel = q.get("doc_rel")
        if q["answerability"] == "ANSWERABLE":
            assert rel and rel in canon_by_rel, f"Missing doc_rel for {q['query_id']}"
            canon = canon_by_rel[rel]
            q["document_sha256"] = docs_meta[rel]["document_sha256"]
            q["document_id"] = docs_meta[rel]["document_id"]
            q["document_version_id"] = docs_meta[rel]["document_version_id"]

            def _find_spans_for_quote(quote_str: str) -> list[tuple[str, int | None, list[str], str]]:
                qn = _norm_ws(quote_str)
                hits: list[tuple[str, int | None, list[str], str]] = []
                for sp in canon.source_spans:
                    if qn in _norm_ws(sp.exact_text):
                        hits.append((sp.span_id, sp.page_number, list(sp.heading_path or []), sp.exact_text))
                return hits

            req_spans: list[str] = []
            page_locs: list[int] = []
            sec_locs: list[str] = []
            verified_quotes: list[str] = []
            for quote_str in q["expected_quotes"]:
                hits = _find_spans_for_quote(quote_str)
                if not hits:
                    raise RuntimeError(f"Unmatched expected_quote for {q['query_id']} in {rel}: {quote_str!r}")
                for sid, pg, hp, txt in hits[:2]:
                    if sid not in req_spans:
                        req_spans.append(sid)
                    if pg is not None and pg not in page_locs:
                        page_locs.append(pg)
                    sec_s = " > ".join(hp)
                    if sec_s and sec_s not in sec_locs:
                        sec_locs.append(sec_s)
                verified_quotes.append(hits[0][3])

            # Bind per-claim required_span_groups!
            enriched_claims: list[dict[str, Any]] = []
            bindings = q.get("claim_quote_bindings", {})
            for c_dict in q["claims"]:
                c_copy = dict(c_dict)
                c_quotes = bindings.get(c_copy["claim_id"], q["expected_quotes"])
                span_groups: list[list[str]] = []
                for cq in c_quotes:
                    c_hits = _find_spans_for_quote(cq)
                    if not c_hits:
                        raise RuntimeError(f"Unmatched claim quote for {q['query_id']}:{c_copy['claim_id']}: {cq!r}")
                    span_groups.append([h[0] for h in c_hits[:3]])
                c_copy["required_span_groups"] = span_groups
                enriched_claims.append(c_copy)

            q["claims"] = enriched_claims
            q["required_source_span_ids"] = req_spans
            q["page_locators"] = sorted(page_locs)
            q["section_locators"] = sec_locs[:5]
            q["exact_source_quotes_verified"] = verified_quotes
        else:
            q["document_sha256"] = docs_meta[rel]["document_sha256"] if rel and rel in docs_meta else None
            q["document_id"] = docs_meta[rel]["document_id"] if rel and rel in docs_meta else None
            q["document_version_id"] = docs_meta[rel]["document_version_id"] if rel and rel in docs_meta else None
            q["required_source_span_ids"] = []
            q["page_locators"] = []
            q["section_locators"] = []
            q["exact_source_quotes_verified"] = []
        resolved_queries.append(q)

    manifest: dict[str, Any] = {
        "schema_version": "2.0.0",
        "stage": "G03",
        "dataset_version": "V2_FINAL_PROTOCOL_COMPLIANT",
        "gold_origin": "DIRECT_DOCUMENT_EXTRACTED_ENGINEERING_GOLD",
        "gold_disclaimer": (
            "Ground truth is extracted directly from verbatim canonical source spans of real documents in "
            "D:\\NCKH_DATASETS\\expanded_real_documents with typed claim specifications verified deterministically. "
            "NOT generated from RAG outputs and NOT independent dual-lecturer human gold."
        ),
        "dataset_root": str(dataset_root),
        "split_invariant": {
            "calibration_docs": list(V2_CALIBRATION_DOC_RELS),
            "holdout_docs": list(V2_HOLDOUT_DOC_RELS),
            "overlap_docs_cal_vs_holdout": sorted(set(V2_CALIBRATION_DOC_RELS) & set(V2_HOLDOUT_DOC_RELS)),
            "overlap_docs_run1_holdout_vs_v2_holdout": sorted(set(RUN1_HOLDOUT_DOC_RELS) & set(V2_HOLDOUT_DOC_RELS)),
            "zero_reused_observed_queries": True,
        },
        "counts": {
            "total_queries": len(resolved_queries),
            "answerable_hard": sum(1 for q in resolved_queries if q["answerability"] == "ANSWERABLE"),
            "unanswerable_or_misleading": sum(1 for q in resolved_queries if q["answerability"] == "UNANSWERABLE"),
            "calibration_total": len(V2_CALIBRATION_QUERY_SPECS),
            "calibration_answerable": sum(1 for q in V2_CALIBRATION_QUERY_SPECS if q["answerability"] == "ANSWERABLE"),
            "calibration_unanswerable": sum(1 for q in V2_CALIBRATION_QUERY_SPECS if q["answerability"] == "UNANSWERABLE"),
            "holdout_total": len(V2_HOLDOUT_QUERY_SPECS),
            "holdout_answerable": sum(1 for q in V2_HOLDOUT_QUERY_SPECS if q["answerability"] == "ANSWERABLE"),
            "holdout_unanswerable": sum(1 for q in V2_HOLDOUT_QUERY_SPECS if q["answerability"] == "UNANSWERABLE"),
        },
        "protocol_compliance": {
            "json_total_60_40_20_20_40": True,
            "markdown_holdout_positive_ge_28": True,
            "markdown_holdout_negative_ge_12": True,
        },
        "documents": docs_meta,
        "queries": resolved_queries,
    }
    canon_bytes = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    manifest["frozen_dataset_v2_sha256"] = hashlib.sha256(canon_bytes).hexdigest()
    return manifest


def freeze_v2_manifest_to_disk(output_path: Path, dataset_root: Path = DATASET_ROOT) -> dict[str, Any]:
    manifest = build_final_eval_dataset_v2_manifest(dataset_root=dataset_root)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset-root", default=str(DATASET_ROOT))
    ap.add_argument("--out", default=str(REPO_ROOT / "docs/v3/staged-review/G03/G03_FINAL_EVAL_DATASET_V2_MANIFEST.json"))
    args = ap.parse_args()
    m = freeze_v2_manifest_to_disk(Path(args.out), dataset_root=Path(args.dataset_root))
    print(json.dumps({"counts": m["counts"], "protocol_compliance": m["protocol_compliance"], "frozen_dataset_v2_sha256": m["frozen_dataset_v2_sha256"]}, indent=2))
