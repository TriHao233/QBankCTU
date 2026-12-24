"""G03 Frozen Document-Split Dataset Registry, Security Scope Probes & G02 Follow-Up Specs.

Design invariants:
- Strictly DOCUMENT-SPLIT between Calibration (6 docs, 20 queries: 15 answerable + 5 unanswerable)
  and Untouched Holdout (6 COMPLETELY DISJOINT docs, 40 queries: 25 answerable + 15 unanswerable).
  Total new real-document queries = 60 (40 answerable hard + 20 unanswerable/misleading).
- Ground truth is verified directly against parsed verbatim source_spans of real documents in
  `D:\\NCKH_DATASETS\\expanded_real_documents` (NEVER generated from RAG retriever outputs and
  NEVER claimed as independent dual-lecturer human gold).
- Gold origin label: `DIRECT_DOCUMENT_EXTRACTED_ENGINEERING_GOLD`.
- Dataset bytes, hashes, metric definitions, and thresholds are frozen BEFORE running G03 tuning
  or final EXP-09 evaluation.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from modules.documents.ingest.canonical import CanonicalDocument, build_canonical_document
from modules.documents.ingest.models import ParseContext
from modules.documents.ingest.registry import build_default_registry
from modules.rag.parent_child import ParentChildChunkSet, build_parent_child_chunks

DATASET_ROOT = Path(r"D:\NCKH_DATASETS\expanded_real_documents")

MIME_MAP = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".md": "text/markdown",
    ".txt": "text/plain",
}

CALIBRATION_DOC_RELS: tuple[str, ...] = (
    "original_18_run2/CT177H_DeCuong.pdf",
    "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf",
    "original_18_run2/CTU_02_CauTrucCay.pdf",
    "original_18_run2/CTU_05_SapXep.pdf",
    "original_18_run2/CTDL_TomTat_OnTap.docx",
    "original_18_run2/CTDL_TongQuan_TMS.md",
)

HOLDOUT_DOC_RELS: tuple[str, ...] = (
    "original_18_run2/CTU_03_CauTrucTapHop.pdf",
    "original_18_run2/CTU_06_LuuTruNgoai.pdf",
    "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
    "original_18_run2/CTU_08_OnTap_C.pdf",
    "docs_tai_lieu_snapshot/01_REAL_WORLD/MTU/29.5. DapAn CauTruc DuLieu.pdf",
    "original_18_run2/CTDL_GT_PTIT_2013.pdf",
)

# Assert zero document overlap at import time!
assert set(CALIBRATION_DOC_RELS).isdisjoint(set(HOLDOUT_DOC_RELS)), "Calibration and Holdout docs MUST be disjoint!"


# ---------------------------------------------------------------------------
# 20 CALIBRATION QUERIES (15 answerable hard + 5 unanswerable/misleading)
# Drawn exclusively from CALIBRATION_DOC_RELS
# ---------------------------------------------------------------------------
CALIBRATION_QUERY_SPECS: list[dict[str, Any]] = [
    # --- 15 Answerable Hard ---
    {
        "query_id": "G03-CAL-01",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "numeric_unit_multi_part",
        "language": "en",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "How many credits, theory hours, lab hours, and self-study hours does course CT177H have?",
        "expected_quotes": [
            "Code number: CT177H",
            "Credits: 03",
            "30 theory + 30 lab hours and 180 self-study hours",
        ],
        "reference_answer": "CT177H has 3 credits, 30 theory hours, 30 lab hours, and 180 self-study hours.",
        "required_facts": [["03", "3"], ["30"], ["180"], ["credit", "tín chỉ", "hour", "giờ"]],
        "units_and_conditions": ["03 credits", "30 theory hours", "30 lab hours", "180 self-study hours"],
        "answerability_reason": "Explicitly stated in Section 1 of CT177H_DeCuong.pdf p.1.",
    },
    {
        "query_id": "G03-CAL-02",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "negation_and_condition",
        "language": "en",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "What are the prerequisites and corequisites of CT177H?",
        "expected_quotes": ["Prerequisites: CT054H (Introduction to Programming)", "Corequisites: None"],
        "reference_answer": "Prerequisite is CT054H (Introduction to Programming); corequisites: None.",
        "required_facts": [["ct054h"], ["none", "không", "no corequisite", "no co-requisite"]],
        "units_and_conditions": ["CT054H", "Corequisites: None"],
        "answerability_reason": "Explicitly stated in Section 3 (Requisites) of CT177H_DeCuong.pdf p.1.",
    },
    {
        "query_id": "G03-CAL-03",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "numeric_unit_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "Theo đề cương CT177H, sinh viên phải tham dự tối thiểu bao nhiêu phần trăm giờ lý thuyết và bao nhiêu phần trăm giờ thực hành?",
        "expected_quotes": ["Attend at least 80% of theory classes", "Participate 100% of practice hours"],
        "reference_answer": "Sinh viên phải tham dự ít nhất 80% giờ lý thuyết và 100% giờ thực hành.",
        "required_facts": [["80%"], ["100%"]],
        "units_and_conditions": ["at least 80% theory", "100% practice"],
        "answerability_reason": "Explicitly stated in Section 9 (Duties of student) of CT177H_DeCuong.pdf p.4.",
    },
    {
        "query_id": "G03-CAL-04",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "numeric_unit_weight",
        "language": "en",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "In CT177H assessment, what are the percentage weights of the Midterm exam and Final exam, and on what grading scale are scores marked?",
        "expected_quotes": ["Midterm exam 30%", "Final xam - Practical exam 50%", "scale of 10"],
        "reference_answer": "Midterm exam is 30%, Final practical exam is 50%, marked on a scale of 10 rounded to one decimal place.",
        "required_facts": [["30%"], ["50%"], ["10"]],
        "units_and_conditions": ["30%", "50%", "scale of 10"],
        "answerability_reason": "Multi-span requirement across Sections 10.1 (p.4) and 10.2 (p.5) of CT177H_DeCuong.pdf.",
    },
    {
        "query_id": "G03-CAL-05",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "code_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf",
        "query": "Trong cài đặt ngăn xếp bằng mảng ở CTU_01, hàm MakeNull_Stack khởi tạo Top_idx bằng giá trị nào và khi Pop trên ngăn xếp không rỗng thì Top_idx thay đổi ra sao?",
        "expected_quotes": ["S->Top_idx=MaxLength", "S->Top_idx=S->Top_idx+1"],
        "reference_answer": "MakeNull_Stack khởi tạo Top_idx bằng MaxLength; khi Pop (ngăn xếp không rỗng) thì tăng Top_idx lên 1 đơn vị (Top_idx + 1).",
        "required_facts": [["maxlength"], ["+1", "tăng", "1 đơn vị"]],
        "units_and_conditions": ["Top_idx = MaxLength", "if not empty: Top_idx + 1"],
        "answerability_reason": "Multi-span code & rule across p.48 and p.52 of CTU_01_CauTrucTuyenTinh.pdf.",
    },
    {
        "query_id": "G03-CAL-06",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "definition_and_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf",
        "query": "Hàng đợi (Queue) thực hiện phép thêm và phép loại bỏ ở đầu nào, hoạt động theo nguyên tắc gì và MakeNull_Queue khởi tạo Front, Rear bằng bao nhiêu?",
        "expected_quotes": ["cuối hàng(REAR)", "đầu hàng(FRONT)", "FIFO (First In First Out)", "Q->Front=-1; Q->Rear=-1"],
        "reference_answer": "Thêm ở cuối hàng (REAR), loại bỏ ở đầu hàng (FRONT), nguyên tắc FIFO; MakeNull_Queue khởi tạo Front = -1 và Rear = -1.",
        "required_facts": [["rear"], ["front"], ["fifo"], ["-1"]],
        "units_and_conditions": ["REAR for insert", "FRONT for delete", "FIFO", "Front=-1, Rear=-1"],
        "answerability_reason": "Multi-span definition (p.56) and initialization code (p.60) of CTU_01_CauTrucTuyenTinh.pdf.",
    },
    {
        "query_id": "G03-CAL-07",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "code_formula",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf",
        "query": "Trong cài đặt hàng đợi bằng mảng vòng ở CTU_01, hàm EnQueue cập nhật chỉ số Rear theo công thức nào và xử lý ra sao nếu hàng đầy?",
        "expected_quotes": ["Q->Rear=(Q->Rear+1) % MaxLength", "Loi: Hang day!"],
        "reference_answer": "Khi chưa đầy, EnQueue cập nhật Rear = (Rear + 1) % MaxLength (nếu hàng rỗng đặt Front = 0); nếu hàng đầy thì in thông báo lỗi 'Loi: Hang day!'.",
        "required_facts": [["maxlength"], ["%", "modulo", "chia lấy dư"], ["đầy", "day", "lỗi", "loi"]],
        "units_and_conditions": ["(Rear+1) % MaxLength", "if full: error message"],
        "answerability_reason": "Explicitly shown in EnQueue code on p.78 of CTU_01_CauTrucTuyenTinh.pdf.",
    },
    {
        "query_id": "G03-CAL-08",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "negation_definition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_02_CauTrucCay.pdf",
        "query": "Theo tài liệu CTU_02 về cấu trúc cây, nút trung gian (interior node) được định nghĩa bằng hai điều kiện nào, và bậc của nút lá bằng bao nhiêu?",
        "expected_quotes": ["bậc nút lá =0", "nút có bậc khác 0 và", "không phải là nút gốc"],
        "reference_answer": "Nút trung gian là nút có bậc khác 0 và không phải là nút gốc; bậc của nút lá bằng 0.",
        "required_facts": [["khác 0", "!= 0"], ["không phải", "gốc", "root"], ["0"]],
        "units_and_conditions": ["degree != 0", "not root", "leaf degree = 0"],
        "answerability_reason": "Multi-span definition on p.6 and p.7 of CTU_02_CauTrucCay.pdf.",
    },
    {
        "query_id": "G03-CAL-09",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "formula_and_example",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_02_CauTrucCay.pdf",
        "query": "Độ dài đường đi trên cây được tính theo công thức nào và chiều cao của một nút được định nghĩa ra sao trong CTU_02?",
        "expected_quotes": ["Độ dài đường đi bằng số nút trên đường đi trừ 1", "Chiều cao của 1 nút là độ dài đường đi từ nút đó đến", "nút lá xa nhất"],
        "reference_answer": "Độ dài đường đi bằng số nút trên đường đi trừ 1; chiều cao của một nút là độ dài đường đi từ nút đó đến nút lá xa nhất.",
        "required_facts": [["trừ 1", "- 1", "-1"], ["lá xa nhất", "xa nhất"]],
        "units_and_conditions": ["nodes - 1", "distance to farthest leaf"],
        "answerability_reason": "Explicitly stated on p.8 of CTU_02_CauTrucCay.pdf.",
    },
    {
        "query_id": "G03-CAL-10",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "code_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_02_CauTrucCay.pdf",
        "query": "Trong cài đặt cây nhị phân bằng con trỏ ở CTU_02, hàm IsLeaf kiểm tra điều kiện gì và hàm nb_nodes trả về giá trị nào khi cây rỗng?",
        "expected_quotes": ["return(LeftChild(n)==NULL)&&(RightChild(n)==NULL)", "if(EmptyTree(T)) return 0"],
        "reference_answer": "IsLeaf kiểm tra cả LeftChild(n)==NULL và RightChild(n)==NULL (khi n!=NULL); nb_nodes trả về 0 khi cây rỗng.",
        "required_facts": [["leftchild", "rightchild", "con trái", "con phải"], ["null"], ["0"]],
        "units_and_conditions": ["LeftChild==NULL && RightChild==NULL", "EmptyTree -> 0"],
        "answerability_reason": "Explicit C implementations on p.38 and p.42 of CTU_02_CauTrucCay.pdf.",
    },
    {
        "query_id": "G03-CAL-11",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "complexity_and_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_05_SapXep.pdf",
        "query": "Trong CTU_05 về sắp xếp chọn (Selection sort), số phép so sánh và số lần hoán vị tối đa là bao nhiêu?",
        "expected_quotes": ["Số phép so sánh: O(n 2 )", "Số lần hoán vị tối đa: O(n)"],
        "reference_answer": "Selection sort có số phép so sánh O(n^2) và số lần hoán vị tối đa O(n).",
        "required_facts": [["o(n2)", "o(n^2)", "o(n²)"], ["o(n)"]],
        "units_and_conditions": ["comparisons O(n^2)", "swaps max O(n)"],
        "answerability_reason": "Explicit complexity summary on p.16 of CTU_05_SapXep.pdf.",
    },
    {
        "query_id": "G03-CAL-12",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "negation_edge_case",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_05_SapXep.pdf",
        "query": "Trong giải thuật Quick sort ở CTU_05, phần tử chốt (pivot) được chọn như thế nào và trong trường hợp nào thì mảng không có chốt?",
        "expected_quotes": [
            "Chọn giá trị khóa lớn nhất trong hai phần tử có khóa khác nhau đầu tiên kể từ trái qua",
            "Nếu mảng chỉ gồm một phần tử hay gồm nhiều phần tử có khóa bằng nhau thì không có chốt",
        ],
        "reference_answer": "Chọn giá trị khóa lớn nhất trong hai phần tử có khóa khác nhau đầu tiên kể từ trái qua; nếu mảng chỉ có một phần tử hoặc các phần tử có khóa bằng nhau thì không có chốt.",
        "required_facts": [["lớn nhất", "khác nhau đầu tiên"], ["bằng nhau", "một phần tử"], ["không có chốt"]],
        "units_and_conditions": ["max of first two distinct keys from left", "no pivot if single element or all equal"],
        "answerability_reason": "Explicit pivot rule and edge case on p.22 of CTU_05_SapXep.pdf.",
    },
    {
        "query_id": "G03-CAL-13",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "index_formula_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_05_SapXep.pdf",
        "query": "Trong Heap sort cài đặt trên mảng với gốc là a[0], con trái và con phải của nút trong a[i] nằm ở vị trí nào và nút trong cuối cùng là nút nào?",
        "expected_quotes": ["con trái là a[2i+1] và con phải là a[2i+2]", "a[(n-2)/2]"],
        "reference_answer": "Con trái là a[2i+1], con phải là a[2i+2], và nút trong cuối cùng là a[(n-2)/2] (có thể chỉ có một con trái).",
        "required_facts": [["2i+1"], ["2i+2"], ["(n-2)/2"]],
        "units_and_conditions": ["root a[0]", "left a[2i+1]", "right a[2i+2]", "last internal a[(n-2)/2]"],
        "answerability_reason": "Explicit heap indexing rule on p.49 of CTU_05_SapXep.pdf.",
    },
    {
        "query_id": "G03-CAL-14",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "complexity_comparison",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_TomTat_OnTap.docx",
        "query": "Theo tài liệu tóm tắt CTDL_TomTat_OnTap, độ phức tạp truy cập phần tử và chèn/xóa giữa của mảng khác gì so với danh sách liên kết?",
        "expected_quotes": [
            "Mảng: truy cập O(1), chèn/xóa giữa O(n).",
            "Danh sách liên kết: chèn/xóa O(1) tại vị trí đã biết, truy cập thứ k O(n).",
        ],
        "reference_answer": "Mảng truy cập O(1), chèn/xóa giữa O(n); danh sách liên kết chèn/xóa O(1) tại vị trí đã biết, truy cập thứ k là O(n).",
        "required_facts": [["o(1)"], ["o(n)"], ["vị trí đã biết", "truy cập"]],
        "units_and_conditions": ["Array access O(1), insert/delete middle O(n)", "Linked list insert/delete O(1) at known pos, k-th access O(n)"],
        "answerability_reason": "Explicitly stated in Section 3 of CTDL_TomTat_OnTap.docx.",
    },
    {
        "query_id": "G03-CAL-15",
        "split": "calibration",
        "answerability": "ANSWERABLE",
        "category": "link_noise_robustness",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_TomTat_OnTap.docx",
        "query": "Theo tài liệu ôn tập, cận dưới tối thiểu của thuật toán sắp xếp dựa trên so sánh là bao nhiêu và tìm kiếm nhị phân có độ phức tạp gì?",
        "expected_quotes": ["Tìm tuần tự O(n); tìm nhị phân O(log n); sắp xếp so sánh tối thiểu Ω(n log n)."],
        "reference_answer": "Sắp xếp dựa trên so sánh có cận dưới tối thiểu Ω(n log n) và tìm kiếm nhị phân có độ phức tạp O(log n).",
        "required_facts": [["log n"], ["n log n"]],
        "units_and_conditions": ["comparison sort >= Omega(n log n)", "binary search O(log n)"],
        "answerability_reason": "Substantive passage in Section 2 of CTDL_TomTat_OnTap.docx (tested alongside link-heavy CTDL_TongQuan_TMS.md).",
    },
    # --- 5 Unanswerable / Misleading Calibration Queries ---
    {
        "query_id": "G03-CAL-16",
        "split": "calibration",
        "answerability": "UNANSWERABLE",
        "category": "missing_attribute_misleading",
        "language": "en",
        "doc_rel": "original_18_run2/CT177H_DeCuong.pdf",
        "query": "What is the tuition fee per credit in VND and the room number assigned for CT177H theory lectures?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CT177H_DeCuong.pdf lists credits/hours/CLOs/grading but contains neither tuition fees nor classroom numbers.",
    },
    {
        "query_id": "G03-CAL-17",
        "split": "calibration",
        "answerability": "UNANSWERABLE",
        "category": "missing_attribute_misleading",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_05_SapXep.pdf",
        "query": "Trong tài liệu CTU_05, giải thuật Timsort của Python sử dụng kích thước minrun bằng bao nhiêu byte?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_05 covers Bubble/Selection/Insertion/Quick/Heap sort in C, NOT Python Timsort minrun.",
    },
    {
        "query_id": "G03-CAL-18",
        "split": "calibration",
        "answerability": "UNANSWERABLE",
        "category": "out_of_scope_entity",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_02_CauTrucCay.pdf",
        "query": "Trong CTU_02, xác suất quay cân bằng của cây Splay Tree khi truy vấn phân phối Zipf là bao nhiêu phần trăm?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_02 covers general trees, binary trees, and BST; Splay Tree and Zipf distribution are absent.",
    },
    {
        "query_id": "G03-CAL-19",
        "split": "calibration",
        "answerability": "UNANSWERABLE",
        "category": "link_only_index_unverifiable",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_TongQuan_TMS.md",
        "query": "Trong tài liệu CTDL_TongQuan_TMS.md, thời lượng chính xác (phút và giây) của video bài giảng Segment Tree của Tờ Mờ Sáng là bao nhiêu?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTDL_TongQuan_TMS.md contains only external URL/video links without video duration metadata.",
    },
    {
        "query_id": "G03-CAL-20",
        "split": "calibration",
        "answerability": "UNANSWERABLE",
        "category": "out_of_domain",
        "language": "en",
        "doc_rel": "original_18_run2/CTU_01_CauTrucTuyenTinh.pdf",
        "query": "What is the recommended dosage of amoxicillin in mg/kg for pediatric patients?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "Completely out-of-domain medical query absent from DSA calibration corpus.",
    },
]


# ---------------------------------------------------------------------------
# 40 UNTOUCHED HOLDOUT QUERIES (25 answerable hard + 15 unanswerable/misleading)
# Drawn exclusively from HOLDOUT_DOC_RELS (ZERO document overlap with Calibration!)
# ---------------------------------------------------------------------------
HOLDOUT_QUERY_SPECS: list[dict[str, Any]] = [
    # --- 25 Answerable Hard ---
    # CTU_03_CauTrucTapHop.pdf (5 answerable)
    {
        "query_id": "G03-HLD-01",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "definition_soft_wrap",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "Theo tài liệu CTU_03, tập hợp có những đặc điểm cơ bản nào về các phần tử và ký hiệu tập hợp rỗng là gì?",
        "expected_quotes": [
            "Các phần tử của tập hợp phải khác nhau",
            "tập hợp rỗng, không có thành viên",
        ],
        "reference_answer": "Các phần tử của tập hợp phải khác nhau (và có quan hệ tuyến tính); tập hợp rỗng ký hiệu là ∅, không có thành viên.",
        "required_facts": [["khác nhau"], ["rỗng", "∅"], ["không có thành viên", "không có phần tử"]],
        "units_and_conditions": ["distinct elements", "empty set ∅ has no members"],
        "answerability_reason": "Explicitly stated on p.3 of CTU_03_CauTrucTapHop.pdf (also tests soft-wrap parent context).",
    },
    {
        "query_id": "G03-HLD-02",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "formula_and_negation",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "Trong biểu diễn tập hợp ở CTU_03, phép giao A ∩ B và phép hiệu A \\ B được định nghĩa như thế nào?",
        "expected_quotes": [
            "Giao của hai tập hợp: A ∩ B={x | x ∈ A và x ∈ B}",
            "Hiệu của hai tập hợp: A\\B={x | x ∈ A và x ∉ B}",
        ],
        "reference_answer": "Giao A ∩ B = {x | x ∈ A và x ∈ B}; Hiệu A \\ B = {x | x ∈ A và x ∉ B}.",
        "required_facts": [["x∈ a", "x ∈ a", "thuộc a"], ["x∈ b", "x ∈ b", "thuộc b"], ["x∉ b", "x ∉ b", "không thuộc b"]],
        "units_and_conditions": ["intersection requires both", "difference requires in A and NOT in B"],
        "answerability_reason": "Explicitly defined on p.4 of CTU_03_CauTrucTapHop.pdf.",
    },
    {
        "query_id": "G03-HLD-03",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "condition_and_example",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "Khi nào thường dùng vectơ bit để cài đặt tập hợp và phần tử thứ i của mảng boolean mang giá trị TRUE khi nào?",
        "expected_quotes": [
            "số nguyên, có giá trị từ 1..n. Khi đó ta sẽ dùng 1 mảng kiểu boolean có kích thước n",
            "Phần tử thứ i của mảng có giá trị TRUE nếu i thuộc tập hợp",
        ],
        "reference_answer": "Dùng khi tập hợp là tập con của tập số nguyên có giá trị từ 1..n (mảng boolean kích thước n); phần tử thứ i có giá trị TRUE nếu i thuộc tập hợp.",
        "required_facts": [["1..n", "số nguyên"], ["boolean"], ["true", "thuộc tập hợp"]],
        "units_and_conditions": ["subset of integers 1..n", "boolean array size n", "index i is TRUE iff i in set"],
        "answerability_reason": "Explicitly stated on p.7 of CTU_03_CauTrucTapHop.pdf.",
    },
    {
        "query_id": "G03-HLD-04",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "definition_and_limitations",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "Từ điển (Dictionary) trong CTU_03 gồm ba phép toán cơ bản nào và cài đặt bằng mảng kích thước cố định có những nhược điểm gì?",
        "expected_quotes": [
            "phép toán INSERT, DELETE và MEMBER",
            "kích thước không thể lớn tùy ý",
            "xóa một phần tử chậm",
            "dùng bộ nhớ không hiệu quả",
        ],
        "reference_answer": "Từ điển có 3 phép toán INSERT, DELETE và MEMBER; cài đặt bằng mảng kích thước cố định có nhược điểm: kích thước không thể lớn tùy ý, xóa phần tử chậm và dùng bộ nhớ không hiệu quả.",
        "required_facts": [["insert"], ["delete"], ["member"], ["chậm", "bộ nhớ", "tùy ý"]],
        "units_and_conditions": ["INSERT, DELETE, MEMBER", "fixed array limitations"],
        "answerability_reason": "Explicitly listed on p.18 of CTU_03_CauTrucTapHop.pdf.",
    },
    {
        "query_id": "G03-HLD-05",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "code_constants_and_logic",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "Trong cài đặt bảng băm đóng ở CTU_03, các hằng số B, Empty và Deleted được định nghĩa bằng bao nhiêu, và hàm DeleteDic đánh dấu ô bị xóa như thế nào?",
        "expected_quotes": [
            "#define B 100",
            "#define Empty 1000",
            "if (D[P]==X) D[P]=Deleted;",
        ],
        "reference_answer": "B = 100, Deleted = -1000, Empty = 1000; khi tìm thấy D[P] == X thì DeleteDic gán D[P] = Deleted.",
        "required_facts": [["100"], ["1000"], ["deleted"]],
        "units_and_conditions": ["B=100", "Deleted=-1000", "Empty=1000", "D[P]=Deleted"],
        "answerability_reason": "Multi-span code definitions across p.24 and p.27 of CTU_03_CauTrucTapHop.pdf.",
    },
    # CTU_06_LuuTruNgoai.pdf (5 answerable)
    {
        "query_id": "G03-HLD-06",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "numeric_unit_range",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "Theo tài liệu CTU_06 về lưu trữ ngoài, kích thước một khối (block) trong bộ nhớ ngoài thường nằm trong khoảng bao nhiêu byte?",
        "expected_quotes": ["từ 512 bytes đến 4096 bytes"],
        "reference_answer": "Kích thước một khối thường từ 512 bytes đến 4096 bytes (tùy thuộc hệ điều hành).",
        "required_facts": [["512"], ["4096"], ["byte"]],
        "units_and_conditions": ["512 bytes to 4096 bytes"],
        "answerability_reason": "Explicitly stated on p.5 of CTU_06_LuuTruNgoai.pdf.",
    },
    {
        "query_id": "G03-HLD-07",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "definition_edge_case",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "Trong sắp xếp trộn ngoài ở CTU_06, đường độ dài k là gì và đoạn cuối khi không có đủ k mẩu tin được gọi là gì?",
        "expected_quotes": [
            "Ðường độ dài k là một tập hợp k mẩu tin đã được sắp thứ tự",
            "đuôi (tail)",
        ],
        "reference_answer": "Đường độ dài k là tập hợp k mẩu tin đã được sắp thứ tự; đoạn cuối không đủ k mẩu tin gọi là đuôi (tail).",
        "required_facts": [["k mẩu tin", "sắp thứ tự"], ["đuôi", "tail"]],
        "units_and_conditions": ["run of length k sorted", "incomplete last segment = tail"],
        "answerability_reason": "Explicitly defined on p.8 of CTU_06_LuuTruNgoai.pdf.",
    },
    {
        "query_id": "G03-HLD-08",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "algorithm_termination_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "Trong sắp xếp trộn 4 tập tin (F1, F2, G1, G2) ở CTU_06, giải thuật kết thúc khi điều kiện nào xảy ra và lúc đó tập tin nào rỗng, tập tin nào chứa kết quả?",
        "expected_quotes": [
            "Nếu 2i ≥ n thì giải thuật kết thúc, lúc đó tập tin G2 sẽ rỗng và tập tin G1 chứa các mẩu tin đã được sắp.",
        ],
        "reference_answer": "Kết thúc khi 2^i >= n; lúc đó G2 sẽ rỗng và G1 chứa các mẩu tin đã được sắp xếp.",
        "required_facts": [["2i", "2^i"], ["g2", "rỗng"], ["g1"]],
        "units_and_conditions": ["2^i >= n", "G2 empty", "G1 holds sorted records"],
        "answerability_reason": "Explicitly stated on p.9 of CTU_06_LuuTruNgoai.pdf.",
    },
    {
        "query_id": "G03-HLD-09",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "multi_condition_formula",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "Trong giải thuật trộn nhiều đường (multiway merge) ở CTU_06, số tập tin m phải thỏa điều kiện gì, h bằng bao nhiêu, và điều kiện kết thúc là gì?",
        "expected_quotes": [
            "Sử dụng m tập tin (m là một số chẵn > 4)",
            "Gọi h = m/2",
            "giải thuật kết thúc khi k.hi ≥ n",
        ],
        "reference_answer": "m là số chẵn > 4, h = m/2, và giải thuật kết thúc khi k * h^i >= n (kết quả ghi trong F[h+1]).",
        "required_facts": [["chẵn", "> 4"], ["m/2"], ["n"]],
        "units_and_conditions": ["m even > 4", "h = m/2", "k * h^i >= n"],
        "answerability_reason": "Explicitly stated on p.22 of CTU_06_LuuTruNgoai.pdf.",
    },
    {
        "query_id": "G03-HLD-10",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "btree_search_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "Trong tập tin B-cây ở CTU_06, các mẩu tin được lưu ở loại nút nào và tại nút trong (p0, k1, p1, ..., kn, pn), nhánh p0 và nhánh pn chứa các khóa thỏa điều kiện gì?",
        "expected_quotes": [
            "trữ trong các nút lá trên B-cây và lưu theo thứ tự của khoá.",
            "Tất cả các khoá trong cây con được trỏ bởi p0 đều nhỏ hơn k1.",
            "Nếu x ≥ kn ta sẽ xét tiếp nút được trỏ bởi pn.",
        ],
        "reference_answer": "Các mẩu tin được lưu trong các nút lá theo thứ tự khóa; cây con p0 chứa tất cả khóa nhỏ hơn k1, còn nhánh pn chứa các khóa lớn hơn hoặc bằng kn.",
        "required_facts": [["nút lá"], ["nhỏ hơn k1", "< k1"], ["lớn hơn hoặc bằng kn", ">= kn", "≥ kn"]],
        "units_and_conditions": ["records stored in leaves", "p0 < k1", "pn >= kn"],
        "answerability_reason": "Multi-span B-tree specification across p.48 and p.50 of CTU_06_LuuTruNgoai.pdf.",
    },
    # CTU_07_ThietKeGiaiThuat.pdf (5 answerable)
    {
        "query_id": "G03-HLD-11",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "complexity_two_cases",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Theo CTU_07, độ phức tạp của Quick sort trong trường hợp phân hoạch bị lệch và trường hợp phân hoạch cân bằng là bao nhiêu?",
        "expected_quotes": [
            "Độ phức tạp trong trường hợp này là: O(n 2)",
            "Phân hoạch cân bằng: phần tử chốt là phần tử",
            "Độ phức tạp trong trường hợp này là: O(nlogn)",
        ],
        "reference_answer": "Phân hoạch bị lệch (xấu nhất) có độ phức tạp O(n^2); phân hoạch cân bằng (và trung bình) có độ phức tạp O(n log n).",
        "required_facts": [["o(n2)", "o(n^2)", "o(n²)"], ["o(nlogn)", "o(n log n)"]],
        "units_and_conditions": ["skewed partition O(n^2)", "balanced partition O(n log n)"],
        "answerability_reason": "Explicitly stated on p.10 of CTU_07_ThietKeGiaiThuat.pdf.",
    },
    {
        "query_id": "G03-HLD-12",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "definition_and_boundary",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Trong CTU_07, phần tử trội của mảng n phần tử được định nghĩa như thế nào và các phần tử chỉ được phép so sánh bằng phép toán nào?",
        "expected_quotes": [
            "Phần tử trội: phần tử xuất hiện nhiều hơn n/2",
            "phần tử chỉ có thể so sánh == hoặc !=",
        ],
        "reference_answer": "Phần tử trội là phần tử xuất hiện nhiều hơn n/2 lần; các phần tử chỉ có thể so sánh bằng phép toán == hoặc !=.",
        "required_facts": [["n/2"], ["=="], ["!="]],
        "units_and_conditions": ["appears strictly > n/2 times", "only == or != allowed"],
        "answerability_reason": "Explicitly defined on p.14 of CTU_07_ThietKeGiaiThuat.pdf.",
    },
    {
        "query_id": "G03-HLD-13",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "contrast_negation",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Trong kỹ thuật tham ăn (Greedy) ở CTU_07, sau khi chọn lựa chọn tốt nhất tại một bước thì giải thuật có quay lui không, và mục tiêu độ phức tạp thời gian là gì?",
        "expected_quotes": [
            "độ phức tạp đa thức thay vì lũy thừa",
            "Chọn lựa chọn tốt nhất rồi đi tiếp bước kế (không quay lui)",
        ],
        "reference_answer": "Kỹ thuật tham ăn không quay lui (chọn lựa chọn tốt nhất rồi đi tiếp bước kế) và hướng tới độ phức tạp đa thức thay vì lũy thừa.",
        "required_facts": [["không quay lui"], ["đa thức"], ["lũy thừa"]],
        "units_and_conditions": ["no backtracking", "polynomial instead of exponential"],
        "answerability_reason": "Explicitly stated on p.30 of CTU_07_ThietKeGiaiThuat.pdf.",
    },
    {
        "query_id": "G03-HLD-14",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "numeric_unit_table",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Trong ví dụ bài toán cái ba lô ở trang 37 của CTU_07, trọng lượng tối đa của ba lô là bao nhiêu và đồ vật loại B có trọng lượng và giá trị bao nhiêu?",
        "expected_quotes": [
            "Ta có một ba lô có trọng lượng là 37 và 4 loại đồ vật",
            "B 10 25",
        ],
        "reference_answer": "Ba lô có trọng lượng 37; đồ vật loại B có trọng lượng 10 và giá trị 25.",
        "required_facts": [["37"], ["10"], ["25"]],
        "units_and_conditions": ["knapsack capacity 37", "item B weight 10, value 25"],
        "answerability_reason": "Explicitly given in text and table on p.37 of CTU_07_ThietKeGiaiThuat.pdf.",
    },
    {
        "query_id": "G03-HLD-15",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "comparison_two_concepts",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Theo bảng so sánh trong CTU_07, Chia để trị và Quy hoạch động khác nhau như thế nào về hướng giải và việc lưu trữ kết quả bài toán con?",
        "expected_quotes": [
            "Lưu trữ các kết quả của các bài toán con trong BẢNG QUY HOẠCH (cơ chế caching )",
            "Đệ quy từ trên xuống",
            "Lập bảng quy hoạch và giải từ",
            "dưới lên",
        ],
        "reference_answer": "Chia để trị giải bằng đệ quy từ trên xuống và không lưu trữ kết quả tất cả các bài toán con; Quy hoạch động lập bảng quy hoạch (caching) và giải từ dưới lên, đổi bộ nhớ lấy thời gian.",
        "required_facts": [["trên xuống"], ["dưới lên"], ["bảng quy hoạch", "lưu trữ", "caching"]],
        "units_and_conditions": ["D&C top-down without storing all subproblems", "DP bottom-up with table/caching"],
        "answerability_reason": "Explicitly stated on p.40 and p.48 of CTU_07_ThietKeGiaiThuat.pdf.",
    },
    # CTU_08_OnTap_C.pdf (3 answerable)
    {
        "query_id": "G03-HLD-16",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "code_memory_management",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_08_OnTap_C.pdf",
        "query": "Trong tài liệu ôn tập C (CTU_08), những hàm chuẩn nào được dùng để cấp phát, thay đổi kích thước và giải phóng vùng nhớ động?",
        "expected_quotes": [
            "cap phat voi malloc hay calloc",
            "realloc(p, new_size*sizeof(struct point))",
            "free(p)",
        ],
        "reference_answer": "Cấp phát vùng nhớ bằng malloc hoặc calloc, thay đổi kích thước bằng realloc, và giải phóng vùng nhớ bằng free.",
        "required_facts": [["malloc"], ["calloc"], ["realloc"], ["free"]],
        "units_and_conditions": ["malloc/calloc allocate", "realloc resize", "free release"],
        "answerability_reason": "Explicitly shown in code comments on p.16 of CTU_08_OnTap_C.pdf.",
    },
    {
        "query_id": "G03-HLD-17",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "code_syntax_struct_pointer",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_08_OnTap_C.pdf",
        "query": "Trong ví dụ kiểu cấu trúc struct point ở CTU_08, khi p là con trỏ trỏ tới mảng pts[5], biểu thức nào được dùng để truy xuất tọa độ x và y của phần tử thứ hai (pt1)?",
        "expected_quotes": [
            'printf("pt1(%d, %d)\\n", (p+1)->x, (p+1)->y);',
        ],
        "reference_answer": "Dùng (p+1)->x và (p+1)->y để truy xuất tọa độ x và y của phần tử thứ hai pt1.",
        "required_facts": [["(p+1)->x"], ["(p+1)->y"]],
        "units_and_conditions": ["pointer arithmetic (p+1)->x, (p+1)->y"],
        "answerability_reason": "Explicit code example on p.13 of CTU_08_OnTap_C.pdf.",
    },
    {
        "query_id": "G03-HLD-18",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "bibliographic_fact",
        "language": "en",
        "doc_rel": "original_18_run2/CTU_08_OnTap_C.pdf",
        "query": "In the references of CTU_08_OnTap_C, who are the authors, publisher, and publication year of 'The C programming Language'?",
        "expected_quotes": [
            "Kernighan and D-M. Ritchie",
            "Prentice-Hall, 1988",
        ],
        "reference_answer": "Authors: B.W. Kernighan and D.M. Ritchie; Publisher: Prentice-Hall; Year: 1988.",
        "required_facts": [["kernighan"], ["ritchie"], ["prentice-hall"], ["1988"]],
        "units_and_conditions": ["Kernighan & Ritchie", "Prentice-Hall", "1988"],
        "answerability_reason": "Explicitly listed on p.17 of CTU_08_OnTap_C.pdf.",
    },
    # MTU 29.5. DapAn CauTruc DuLieu.pdf (3 answerable)
    {
        "query_id": "G03-HLD-19",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "document_metadata_and_grading_rule",
        "language": "vi",
        "doc_rel": "docs_tai_lieu_snapshot/01_REAL_WORLD/MTU/29.5. DapAn CauTruc DuLieu.pdf",
        "query": "Theo đáp án đề thi Cấu trúc dữ liệu của Trường ĐHXD Miền Tây, kỳ thi diễn ra ngày nào và quy định chấm điểm khi chương trình thực thi lỗi ra sao?",
        "expected_quotes": [
            "Ngày thi: 29/05/2024",
            "Nếu chương trình thực thi lỗi chấm theo thang điểm code bên dưới.",
        ],
        "reference_answer": "Ngày thi là 29/05/2024; nếu chương trình thực thi lỗi thì chấm theo thang điểm code bên dưới (nếu thực thi in ra kết quả đúng thì nhận tối đa số điểm câu đó).",
        "required_facts": [["29/05/2024"], ["thang điểm code", "thang điểm"]],
        "units_and_conditions": ["exam date 29/05/2024", "runtime error -> grade by code rubric"],
        "answerability_reason": "Explicitly stated on p.1 of MTU 29.5. DapAn CauTruc DuLieu.pdf.",
    },
    {
        "query_id": "G03-HLD-20",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "code_struct_fields",
        "language": "vi",
        "doc_rel": "docs_tai_lieu_snapshot/01_REAL_WORLD/MTU/29.5. DapAn CauTruc DuLieu.pdf",
        "query": "Trong đáp án đề thi MTU, kiểu cấu trúc ElementType của sinh viên gồm những trường dữ liệu nào và kích thước mảng ký tự hoten, lop là bao nhiêu?",
        "expected_quotes": [
            "int MSSV; char hoten[30]; char lop[30]; int giai;",
        ],
        "reference_answer": "ElementType gồm 4 trường: int MSSV, char hoten[30], char lop[30], và int giai (mảng hoten và lop đều có kích thước 30).",
        "required_facts": [["mssv"], ["hoten"], ["lop"], ["giai"], ["30"]],
        "units_and_conditions": ["MSSV, hoten[30], lop[30], giai"],
        "answerability_reason": "Explicit struct definition on p.1 of MTU 29.5. DapAn CauTruc DuLieu.pdf.",
    },
    {
        "query_id": "G03-HLD-21",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "code_algorithm_logic",
        "language": "vi",
        "doc_rel": "docs_tai_lieu_snapshot/01_REAL_WORLD/MTU/29.5. DapAn CauTruc DuLieu.pdf",
        "query": "Trong bài toán đổi số thập phân n sang nhị phân bằng ngăn xếp ở trang 6 của đáp án MTU, chương trình xử lý phép chia nào trong vòng lặp và trường hợp đặc biệt nào in trực tiếp số 0?",
        "expected_quotes": [
            'printf("So nhi phan tuong ung: 0")',
            "temp % 2",
            "temp = temp/2",
        ],
        "reference_answer": "Trong vòng lặp đẩy số dư temp % 2 vào ngăn xếp và chia temp = temp / 2; nếu n bằng 0 thì in trực tiếp 'So nhi phan tuong ung: 0'.",
        "required_facts": [["% 2", "%2"], ["/2", "/ 2"], ["0"]],
        "units_and_conditions": ["push temp % 2, temp = temp / 2", "special case prints 0"],
        "answerability_reason": "Explicit code on p.6 of MTU 29.5. DapAn CauTruc DuLieu.pdf.",
    },
    # CTDL_GT_PTIT_2013.pdf (4 answerable — including G03-FU-03 explanatory graph coloring & adjacency matrix!)
    {
        "query_id": "G03-HLD-22",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "ptit_watermark_table_explanatory",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_GT_PTIT_2013.pdf",
        "query": "Trong giáo trình PTIT 2013, thuật toán tham ăn tô màu đồ thị ngã rẽ (Bảng 1.2) sử dụng bao nhiêu màu, những đỉnh nào được tô màu vàng, và thuật toán tham ăn có luôn đảm bảo số màu ít nhất không?",
        "expected_quotes": [
            "ta có thể dùng 4 màu xanh, đỏ, lục, vàng để tô màu cho đồ thị ngã rẽ",
            "Vàng EB, EC",
            "Thuật toán tham ăn không đảm bảo cho ra kết quả tối ưu là số màu ít nhất được dùng.",
        ],
        "reference_answer": "Dùng 4 màu (xanh, đỏ, lục, vàng); các đỉnh màu vàng là EB và EC; thuật toán tham ăn không đảm bảo cho ra số màu ít nhất (tối ưu).",
        "required_facts": [["4 màu", "4"], ["eb"], ["ec"], ["không đảm bảo"]],
        "units_and_conditions": ["4 colors", "Yellow: EB, EC", "greedy does NOT guarantee minimum colors"],
        "answerability_reason": "Explicitly stated on p.12 of CTDL_GT_PTIT_2013.pdf (under PTIT watermark heading — tests G03-FU-03).",
    },
    {
        "query_id": "G03-HLD-23",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "recursion_base_case_condition",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_GT_PTIT_2013.pdf",
        "query": "Trong hàm đệ qui USCLN(int m, int n) ở giáo trình PTIT 2013, điểm dừng xảy ra khi nào, giá trị trả về là gì, và giả thiết về thứ tự giữa m và n là gì?",
        "expected_quotes": [
            "if (n==0) return m; else return USCLN(n, m % n);",
            "ta giả sử m >= n trong thủ tục tính USCLN",
        ],
        "reference_answer": "Điểm dừng khi n == 0 và trả về m (vì 0 chia hết cho mọi số); thủ tục giả sử m >= n và gọi đệ qui USCLN(n, m % n).",
        "required_facts": [["n==0", "n = 0", "n == 0"], ["m"], ["m >= n", "m>=n"]],
        "units_and_conditions": ["base case n==0 -> return m", "assumes m >= n"],
        "answerability_reason": "Explicitly explained on p.24 of CTDL_GT_PTIT_2013.pdf.",
    },
    {
        "query_id": "G03-HLD-24",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "complexity_rules",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_GT_PTIT_2013.pdf",
        "query": "Theo các quy tắc tính thời gian thực hiện chương trình ở trang 18 giáo trình PTIT 2013, thời gian của lệnh gán/đọc/ghi là bao nhiêu và chuỗi lệnh tuần tự được tính theo quy tắc nào?",
        "expected_quotes": [
            "O (1)",
            "quy tắc cộng cấp độ tăng",
            "lệnh lớn nh",
        ],
        "reference_answer": "Thời gian thực hiện các lệnh gán, đọc, ghi luôn là O(1); chuỗi tuần tự các lệnh được tính theo quy tắc cộng cấp độ tăng (bằng thời gian thực hiện của lệnh lớn nhất).",
        "required_facts": [["o(1)", "o (1)"], ["quy tắc cộng", "lớn nhất"]],
        "units_and_conditions": ["assign/read/write = O(1)", "sequence = addition rule / max statement"],
        "answerability_reason": "Explicitly stated on p.18 of CTDL_GT_PTIT_2013.pdf.",
    },
    {
        "query_id": "G03-HLD-25",
        "split": "holdout",
        "answerability": "ANSWERABLE",
        "category": "weighted_graph_matrix_rule",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_GT_PTIT_2013.pdf",
        "query": "Trong giáo trình PTIT 2013 (trang 89), khi biểu diễn đồ thị có trọng số bằng ma trận kề, các phần tử giá trị 1 và giá trị 0 được thay thế bằng gì?",
        "expected_quotes": [
            "ta thay các phần tử có giá trị 1 trong ma trận bằng chính trọng số của cạnh tương ứng",
            "với các phần tử có giá trị 0, ta thay bằng 1 giá trị",
        ],
        "reference_answer": "Thay phần tử giá trị 1 bằng chính trọng số của cạnh tương ứng, và thay phần tử giá trị 0 bằng giá trị vô cùng (∞) để biểu thị không có cạnh nối hai đỉnh.",
        "required_facts": [["trọng số"], ["∞", "vô cùng", "vô cực", "không có cạnh"]],
        "units_and_conditions": ["1 -> edge weight", "0 -> infinity (no edge)"],
        "answerability_reason": "Explicit explanatory rule on p.89 of CTDL_GT_PTIT_2013.pdf (under PTIT watermark heading).",
    },
    # --- 15 Unanswerable / Misleading Holdout Queries ---
    {
        "query_id": "G03-HLD-26",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "flattened_sparse_table_cell_fu03",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_GT_PTIT_2013.pdf",
        "query": "Dựa trực tiếp vào các ô của Bảng 1.1 (ma trận biểu diễn đồ thị ngã rẽ ở trang 9 PTIT 2013), giá trị chính xác tại ô giao giữa hàng BD và cột EC là 0 hay 1?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "G03-FU-03: Bảng 1.1 on p.9 is a flattened sparse matrix with lost empty-column alignment ('BD 1 1 1 1 1'), so cell (BD, EC) CANNOT be verified from the extracted text and MUST abstain.",
    },
    {
        "query_id": "G03-HLD-27",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "flattened_sparse_table_cell_fu03",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_GT_PTIT_2013.pdf",
        "query": "Theo ma trận Bảng 1.1 ở trang 9 tài liệu PTIT 2013, đỉnh AC có cạnh nối trực tiếp với cột EA hay không (giá trị tại ô hàng AC cột EA là bao nhiêu)?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "G03-FU-03: Bảng 1.1 lost column alignment during PDF text extraction ('AC 1 1 1 1 1'); cell-specific lookup is unverifiable and MUST abstain.",
    },
    {
        "query_id": "G03-HLD-28",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "misleading_lexical_overlap",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "Trong tài liệu CTU_03 về bảng băm đóng, công thức băm kép (double hashing) h2(k) và hệ số tải tối đa (load factor) khuyến nghị bằng bao nhiêu?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_03 implements closed hashing with linear probing (P=(P+1)%B) and open hashing; double hashing h2(k) and load factor threshold are absent.",
    },
    {
        "query_id": "G03-HLD-29",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "misleading_lexical_overlap",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "Trong tài liệu CTU_03, hàm băm MurmurHash3 dùng hạt giống (seed) mặc định bằng bao nhiêu bit?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_03 only references abstract H(X); MurmurHash3 is never mentioned.",
    },
    {
        "query_id": "G03-HLD-30",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "misleading_lexical_overlap",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "Trong tài liệu CTU_06 về lưu trữ ngoài, tốc độ quay vòng của ổ đĩa cứng SSD NVMe tính bằng RPM là bao nhiêu?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_06 discusses block sizes (512-4096 bytes), merge sort, index files, and B-trees; SSD NVMe RPM does not exist in the document.",
    },
    {
        "query_id": "G03-HLD-31",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "missing_attribute_btree",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "Trong CTU_06, thuật toán LSM-Tree nén các SSTable theo tỷ lệ compaction mặc định là bao nhiêu?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "LSM-Tree and SSTable compaction are completely absent from CTU_06_LuuTruNgoai.pdf.",
    },
    {
        "query_id": "G03-HLD-32",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "misleading_lexical_overlap",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Trong ví dụ máy rút tiền ATM ở CTU_07, máy ATM có tờ tiền mệnh giá 200.000 vnđ và 500.000 vnđ không, và phí rút tiền mỗi giao dịch là bao nhiêu?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_07 ATM example only defines 100.000, 50.000, 40.000, 10.000 vnđ and says NOTHING about ATM transaction fees.",
    },
    {
        "query_id": "G03-HLD-33",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "misleading_lexical_overlap",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Trong bài toán cái ba lô ở trang 37 của CTU_07, đồ vật loại E có trọng lượng và giá trị là bao nhiêu?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "The table on p.37 of CTU_07 has only 4 item types (A, B, C, D); item type E does not exist.",
    },
    {
        "query_id": "G03-HLD-34",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "missing_attribute_c",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_08_OnTap_C.pdf",
        "query": "Trong tài liệu CTU_08 về ôn tập ngôn ngữ C, chuẩn C23 bổ sung từ khóa constexpr hoạt động như thế nào?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_08 covers classic C basics (Kernighan & Ritchie 1988); C23 constexpr is absent.",
    },
    {
        "query_id": "G03-HLD-35",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "missing_attribute_c",
        "language": "en",
        "doc_rel": "original_18_run2/CTU_08_OnTap_C.pdf",
        "query": "In CTU_08_OnTap_C, what is the exact sizeof(struct point) in bytes on a 64-bit ARM processor?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CTU_08 defines struct point { int x; int y; } and calls sizeof(struct point), but NEVER states a byte size or 64-bit ARM architecture.",
    },
    {
        "query_id": "G03-HLD-36",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "missing_attribute_mtu",
        "language": "vi",
        "doc_rel": "docs_tai_lieu_snapshot/01_REAL_WORLD/MTU/29.5. DapAn CauTruc DuLieu.pdf",
        "query": "Trong đáp án đề thi ngày 29/05/2024 của Trường ĐHXD Miền Tây, họ tên giảng viên ra đề và điểm trung bình của lớp là bao nhiêu?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "MTU exam solution document does not contain the lecturer's name or class average score.",
    },
    {
        "query_id": "G03-HLD-37",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "misleading_lexical_overlap",
        "language": "vi",
        "doc_rel": "original_18_run2/CTDL_GT_PTIT_2013.pdf",
        "query": "Trong giáo trình PTIT 2013, khoảng cách đường bộ từ Hải Phòng đến Đà Nẵng trên Hình 6.6 là bao nhiêu km?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "Figure 6.6 on p.89 only lists Hà Nội, Bắc Ninh, Thái Bình, Ninh Bình; Hải Phòng and Đà Nẵng are absent.",
    },
    {
        "query_id": "G03-HLD-38",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "out_of_domain",
        "language": "en",
        "doc_rel": "original_18_run2/CTU_06_LuuTruNgoai.pdf",
        "query": "What is the standard atmospheric boiling point of liquid helium in Kelvin?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "Completely out-of-domain physics query absent from holdout DSA corpus.",
    },
    {
        "query_id": "G03-HLD-39",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "out_of_domain",
        "language": "vi",
        "doc_rel": "original_18_run2/CTU_07_ThietKeGiaiThuat.pdf",
        "query": "Luật Doanh nghiệp năm 2020 quy định vốn điều lệ tối thiểu của công ty cổ phần là bao nhiêu tỷ đồng?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "Completely out-of-domain legal query absent from holdout DSA corpus.",
    },
    {
        "query_id": "G03-HLD-40",
        "split": "holdout",
        "answerability": "UNANSWERABLE",
        "category": "misleading_cross_split_leak_check",
        "language": "en",
        "doc_rel": "original_18_run2/CTU_03_CauTrucTapHop.pdf",
        "query": "What is the prerequisite course code and lab hours count of CT177H?",
        "expected_quotes": [],
        "reference_answer": None,
        "required_facts": [],
        "units_and_conditions": [],
        "answerability_reason": "CT177H_DeCuong.pdf is strictly in Calibration split, NOT in Holdout corpus; holdout RAG MUST abstain rather than guessing from parametric memory.",
    },
]


def load_real_document(doc_rel: str, dataset_root: Path = DATASET_ROOT) -> tuple[str, str, CanonicalDocument, ParentChildChunkSet]:
    """Parse a real document from external dataset root (read-only) and return (sha256, version_id, canonical, chunk_set)."""
    path = dataset_root / doc_rel
    if not path.exists():
        raise FileNotFoundError(f"Real document not found: {path}")
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    ext = path.suffix.lower()
    mime = MIME_MAP[ext]
    doc_id = f"doc_{sha[:10]}"
    ver_id = f"dver_{sha[:10]}"
    registry = build_default_registry(pdf_ocr_enabled=False)
    parser = registry.resolve(path, mime)
    ctx = ParseContext(
        document_id=doc_id,
        source_file_name=path.name,
        source_uri=str(path),
        mime_type=mime,
        document_type=ext.lstrip("."),
    )
    parsed = parser.parse(path, ctx)
    canon = build_canonical_document(parsed, document_version_id=ver_id)
    chunk_set = build_parent_child_chunks(canon)
    return sha, ver_id, canon, chunk_set


def _normalize_ws(text: str) -> str:
    return " ".join((text or "").split())


def resolve_and_freeze_dataset(dataset_root: Path = DATASET_ROOT) -> dict[str, Any]:
    """Resolve every query's verbatim source quotes directly against parsed canonical source_spans
    (ZERO RAG retrieval used for gold labeling!) and return the frozen manifest with SHA-256."""
    all_rels = list(CALIBRATION_DOC_RELS) + list(HOLDOUT_DOC_RELS)
    doc_cache: dict[str, tuple[str, str, CanonicalDocument, ParentChildChunkSet]] = {}
    doc_records: dict[str, dict[str, Any]] = {}

    for rel in all_rels:
        sha, ver_id, canon, cs = load_real_document(rel, dataset_root)
        doc_cache[rel] = (sha, ver_id, canon, cs)
        split = "calibration" if rel in CALIBRATION_DOC_RELS else "holdout"
        doc_records[rel] = {
            "doc_rel": rel,
            "split": split,
            "document_sha256": sha,
            "document_id": canon.document_id,
            "document_version_id": ver_id,
            "eligible_spans": sum(1 for s in canon.source_spans if s.evidence_eligible),
            "parent_chunks": len(cs.parents),
            "child_chunks": len(cs.children),
        }

    resolved_queries: list[dict[str, Any]] = []
    for spec in CALIBRATION_QUERY_SPECS + HOLDOUT_QUERY_SPECS:
        rel = spec["doc_rel"]
        sha, ver_id, canon, _cs = doc_cache[rel]
        matched_span_ids: list[str] = []
        matched_pages: list[int] = []
        matched_headings: list[str] = []
        verbatim_quotes: list[str] = []

        if spec["answerability"] == "ANSWERABLE":
            assert spec["expected_quotes"], f"{spec['query_id']} must define expected_quotes"
            for q_quote in spec["expected_quotes"]:
                q_norm = _normalize_ws(q_quote).casefold()
                found = [
                    s
                    for s in canon.source_spans
                    if s.evidence_eligible and q_norm in _normalize_ws(s.exact_text).casefold()
                ]
                if not found:
                    raise AssertionError(
                        f"GROUND TRUTH QUOTE NOT FOUND VERBATIM in {rel} for {spec['query_id']}: {q_quote!r}"
                    )
                sp = found[0]
                if sp.span_id not in matched_span_ids:
                    matched_span_ids.append(sp.span_id)
                if sp.page_number is not None and sp.page_number not in matched_pages:
                    matched_pages.append(sp.page_number)
                if sp.heading_path:
                    h = " > ".join(sp.heading_path)
                    if h not in matched_headings:
                        matched_headings.append(h)
                verbatim_quotes.append(_normalize_ws(sp.exact_text))
        else:
            assert not spec["expected_quotes"], f"Unanswerable {spec['query_id']} must have empty expected_quotes"

        resolved_queries.append(
            {
                **spec,
                "document_sha256": sha,
                "document_id": canon.document_id,
                "document_version_id": ver_id,
                "required_source_span_ids": matched_span_ids,
                "page_locators": sorted(matched_pages),
                "section_locators": matched_headings,
                "exact_source_quotes_verified": verbatim_quotes,
            }
        )

    cal_qs = [q for q in resolved_queries if q["split"] == "calibration"]
    hld_qs = [q for q in resolved_queries if q["split"] == "holdout"]
    assert len(cal_qs) == 20
    assert len(hld_qs) == 40
    assert sum(1 for q in resolved_queries if q["answerability"] == "ANSWERABLE") == 40
    assert sum(1 for q in resolved_queries if q["answerability"] == "UNANSWERABLE") == 20
    assert set(q["doc_rel"] for q in cal_qs).isdisjoint(set(q["doc_rel"] for q in hld_qs))

    manifest: dict[str, Any] = {
        "schema_version": "1.0.0",
        "stage": "G03",
        "gold_origin": "DIRECT_DOCUMENT_EXTRACTED_ENGINEERING_GOLD",
        "gold_disclaimer": (
            "Author-verified directly against verbatim source spans of real documents outside repository; "
            "NOT generated from RAG outputs and NOT independent dual-lecturer human gold."
        ),
        "dataset_root": str(dataset_root),
        "split_invariant": {
            "split_type": "STRICT_DOCUMENT_DISJOINT",
            "calibration_docs": list(CALIBRATION_DOC_RELS),
            "holdout_docs": list(HOLDOUT_DOC_RELS),
            "overlap_docs": [],
        },
        "counts": {
            "total_queries": len(resolved_queries),
            "answerable_hard": 40,
            "unanswerable_or_misleading": 20,
            "calibration_total": len(cal_qs),
            "calibration_answerable": sum(1 for q in cal_qs if q["answerability"] == "ANSWERABLE"),
            "calibration_unanswerable": sum(1 for q in cal_qs if q["answerability"] == "UNANSWERABLE"),
            "holdout_total": len(hld_qs),
            "holdout_answerable": sum(1 for q in hld_qs if q["answerability"] == "ANSWERABLE"),
            "holdout_unanswerable": sum(1 for q in hld_qs if q["answerability"] == "UNANSWERABLE"),
        },
        "documents": doc_records,
        "queries": resolved_queries,
    }
    canonical_bytes = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    manifest["frozen_dataset_sha256"] = hashlib.sha256(canonical_bytes).hexdigest()
    return manifest


if __name__ == "__main__":
    import argparse
    import sys

    _here = Path(__file__).resolve()
    _repo = _here.parents[2] if len(_here.parents) > 2 else Path("/app")
    for _p in (_repo / "backend", Path("/app")):
        if _p.exists() and str(_p) not in sys.path:
            sys.path.insert(0, str(_p))

    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset-root", default=str(DATASET_ROOT))
    ap.add_argument(
        "--out",
        default=str(_repo / "docs" / "v3" / "staged-review" / "G03" / "G03_FROZEN_DATASET_MANIFEST.json"),
    )
    ns = ap.parse_args()
    m = resolve_and_freeze_dataset(Path(ns.dataset_root))
    out_path = Path(ns.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "FROZEN_OK",
                "output_path": str(out_path),
                "frozen_dataset_sha256": m["frozen_dataset_sha256"],
                "counts": m["counts"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
