"""G02 Benchmark Suite — OCR Comparator (EXP-03), Quarantine Gate (T18) & Atomic Knowledge Recall (T19).

Design & Protocol Compliance (`docs/v3/staged-review/control/ENGINEERING_PROTOCOLS.json`):
- 24 pre-registered OCR pages: 12 VI + 12 EN; 8 calibration + 16 untouched holdout;
  DPIs in {150, 200, 300}; content_types in {single_col, multi_col, tables, formulas, code}.
- Independent author-composed reference text prior to rasterization (ZERO AI-generated transcripts).
- Plus native text-layer & mixed PDFs to verify `good_text_layer_reocr_rate_max == 0.0`.
- 4 pre-registered Knowledge documents across PDF_text, DOCX, MD, TXT: 2 calibration + 2 untouched holdout,
  with 48 author-composed atomic reference units (>= 40 required; Engineering Reference Set, NOT expert gold).
- Runs 3 feasible CPU OCR comparators inside `QBankCTU-docling`:
    1. `docling_tesseract_vie_eng_cpu` (Tesseract 4.1.1 vie+eng via Docling Serve)
    2. `docling_rapidocr_ppocrv6_cpu` (PaddleOCR PP-OCRv6 ONNX via Docling RapidOCR)
    3. `docling_easyocr_vi_en_cpu` (EasyOCR latin_g2/english_g2 via Docling Serve)
- Calibration NEVER evaluates untouched holdout pages/documents.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import re
import sys
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from docx import Document as DocxDocument
from docx.oxml import parse_xml
from PIL import Image, ImageFilter
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
if not FONT_DIR.is_dir():
    # Fallback for Windows host testing if needed
    FONT_DIR = Path(r"C:\Windows\Fonts")

_FONTS_REGISTERED = False


def _register_fonts() -> tuple[str, str, str]:
    global _FONTS_REGISTERED
    if (FONT_DIR / "DejaVuSans.ttf").is_file():
        if not _FONTS_REGISTERED:
            pdfmetrics.registerFont(TTFont("G02Sans", str(FONT_DIR / "DejaVuSans.ttf")))
            pdfmetrics.registerFont(TTFont("G02Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
            pdfmetrics.registerFont(TTFont("G02Mono", str(FONT_DIR / "DejaVuSansMono.ttf")))
            _FONTS_REGISTERED = True
        return "G02Sans", "G02Bold", "G02Mono"
    if (FONT_DIR / "arial.ttf").is_file():
        if not _FONTS_REGISTERED:
            pdfmetrics.registerFont(TTFont("G02Sans", str(FONT_DIR / "arial.ttf")))
            pdfmetrics.registerFont(TTFont("G02Bold", str(FONT_DIR / "arialbd.ttf")))
            pdfmetrics.registerFont(TTFont("G02Mono", str(FONT_DIR / "cour.ttf")))
            _FONTS_REGISTERED = True
        return "G02Sans", "G02Bold", "G02Mono"
    return "Helvetica", "Helvetica-Bold", "Courier"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def normalize_eval_text(text: str) -> str:
    """Normalize NFC, collapse whitespace & strip pure markdown syntax noise for fair CER/WER."""
    s = unicodedata.normalize("NFC", text or "")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"^\s*#{1,6}\s+", "", s, flags=re.MULTILINE)
    s = s.replace("```", " ").replace("**", "").replace("$$", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def levenshtein_distance(seq_a: list[Any] | str, seq_b: list[Any] | str) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    if n < m:
        seq_a, seq_b = seq_b, seq_a
        n, m = m, n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        curr = [i] + [0] * m
        ai = seq_a[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ai == seq_b[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[m]


def compute_cer_wer(reference: str, hypothesis: str) -> tuple[float, float]:
    ref_n = normalize_eval_text(reference)
    hyp_n = normalize_eval_text(hypothesis)
    cer = levenshtein_distance(ref_n, hyp_n) / max(len(ref_n), 1)
    ref_w = ref_n.split()
    hyp_w = hyp_n.split()
    wer = levenshtein_distance(ref_w, hyp_w) / max(len(ref_w), 1)
    return round(cer, 4), round(wer, 4)


def check_reading_order(ordered_anchors: list[str], hypothesis: str) -> tuple[bool, float]:
    hyp_n = normalize_eval_text(hypothesis).lower()
    positions: list[int] = []
    found = 0
    for anchor in ordered_anchors:
        a_n = normalize_eval_text(anchor).lower()
        idx = hyp_n.find(a_n)
        if idx >= 0:
            found += 1
            positions.append(idx)
    if not ordered_anchors:
        return True, 1.0
    in_order = found == len(ordered_anchors) and positions == sorted(positions)
    # Pairwise order fraction among found anchors
    if len(positions) <= 1:
        ratio = found / len(ordered_anchors)
    else:
        ordered_pairs = sum(1 for i in range(len(positions) - 1) if positions[i] < positions[i + 1])
        ratio = (found / len(ordered_anchors)) * (ordered_pairs / (len(positions) - 1))
    return in_order, round(ratio, 4)


def check_exact_rich_targets(targets: list[str], hypothesis: str) -> tuple[bool, int, int]:
    """Strict normalized substring match for formulas, code lines, or table cells."""
    if not targets:
        return True, 0, 0
    hyp_compact = re.sub(r"\s+", " ", unicodedata.normalize("NFC", hypothesis or "")).strip()
    hits = 0
    for t in targets:
        t_compact = re.sub(r"\s+", " ", unicodedata.normalize("NFC", t)).strip()
        if t_compact and t_compact in hyp_compact:
            hits += 1
    return hits == len(targets), hits, len(targets)


def wilson_ci_95(successes: int, total: int) -> list[float]:
    if total <= 0:
        return [0.0, 0.0]
    z = 1.959963984540054
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


# ==============================================================================
# 1. PRE-REGISTERED 24-PAGE OCR CORPUS (12 VI + 12 EN; 8 CAL + 16 HOLDOUT)
#    Author-composed source text prior to rasterization (NOT AI-generated).
# ==============================================================================

OCR_SPECS: list[dict[str, Any]] = [
    # --- CALIBRATION (8 pages: 4 VI + 4 EN) ---
    {
        "page_id": "cal_vi_single_200",
        "split": "calibration",
        "language": "vi",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "title": "Chương 1: Cơ sở dữ liệu quan hệ",
        "paragraphs": [
            "Khóa chính là thuộc tính hoặc tập thuộc tính xác định duy nhất mỗi bộ trong một quan hệ.",
            "Giá trị của khóa chính không được phép nhận giá trị rỗng trong bất kỳ trường hợp nào.",
            "Khóa ngoại thiết lập mối liên kết tham chiếu giữa hai bảng nhằm bảo toàn tính toàn vẹn dữ liệu.",
            "Hệ quản trị cơ sở dữ liệu kiểm tra ràng buộc toàn vẹn mỗi khi thực hiện thao tác thêm hoặc xóa bản ghi.",
        ],
        "anchors": ["Khóa chính là thuộc tính", "Giá trị của khóa chính", "Khóa ngoại thiết lập", "Hệ quản trị cơ sở dữ liệu"],
        "rich_targets": [],
    },
    {
        "page_id": "cal_vi_single_300",
        "split": "calibration",
        "language": "vi",
        "dpi": 300,
        "content_type": "single_col",
        "degraded": False,
        "title": "Chương 2: Giao tác và tính chất ACID",
        "paragraphs": [
            "Tính nguyên tử bảo đảm toàn bộ các thao tác trong một giao tác hoặc cùng thành công hoặc cùng hủy bỏ.",
            "Tính nhất quán giữ cho cơ sở dữ liệu luôn chuyển từ trạng thái hợp lệ này sang trạng thái hợp lệ khác.",
            "Tính cô lập ngăn cản các giao tác đồng thời đọc phải dữ liệu trung gian chưa được xác nhận.",
            "Tính bền vững cam kết mọi thay đổi đã hoàn tất vẫn tồn tại ngay cả khi hệ thống mất điện đột ngột.",
        ],
        "anchors": ["Tính nguyên tử", "Tính nhất quán", "Tính cô lập", "Tính bền vững"],
        "rich_targets": [],
    },
    {
        "page_id": "cal_vi_table_200",
        "split": "calibration",
        "language": "vi",
        "dpi": 200,
        "content_type": "tables",
        "degraded": False,
        "title": "Bảng so sánh cấu trúc dữ liệu tìm kiếm",
        "paragraphs": [
            "Bảng dưới đây tổng hợp độ phức tạp thời gian trung bình của ba cấu trúc phổ biến.",
        ],
        "table_rows": [
            ["Cấu trúc", "Tìm kiếm", "Chèn mới", "Xóa phần tử"],
            ["Mảng tĩnh", "O(n)", "O(n)", "O(n)"],
            ["Cây AVL", "O(log n)", "O(log n)", "O(log n)"],
            ["Bảng băm", "O(1)", "O(1)", "O(1)"],
        ],
        "anchors": ["Bảng so sánh", "Mảng tĩnh", "Cây AVL", "Bảng băm"],
        "rich_targets": ["Mảng tĩnh", "Cây AVL", "Bảng băm", "O(log n)", "O(1)"],
    },
    {
        "page_id": "cal_vi_formula_300",
        "split": "calibration",
        "language": "vi",
        "dpi": 300,
        "content_type": "formulas",
        "degraded": False,
        "title": "Công thức xác suất điều kiện và phương sai",
        "paragraphs": [
            "Định lý Bayes liên hệ xác suất hậu nghiệm với xác suất tiên nghiệm qua biểu thức chuẩn.",
        ],
        "formulas": [
            "P(A|B) = [P(B|A) * P(A)] / P(B), P(B) > 0",
            "Var(X) = E[X^2] - (E[X])^2",
            "sigma = sqrt(sum((x_i - mu)^2) / N)",
        ],
        "anchors": ["Định lý Bayes", "P(A|B)", "Var(X)"],
        "rich_targets": [
            "P(A|B) = [P(B|A) * P(A)] / P(B), P(B) > 0",
            "Var(X) = E[X^2] - (E[X])^2",
            "sigma = sqrt(sum((x_i - mu)^2) / N)",
        ],
    },
    {
        "page_id": "cal_en_single_200",
        "split": "calibration",
        "language": "en",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "title": "Chapter 1: Relational Normalization Overview",
        "paragraphs": [
            "First normal form requires every attribute domain to contain only indivisible atomic values.",
            "Second normal form removes partial dependencies of non-key attributes on a composite primary key.",
            "Third normal form eliminates transitive dependencies between non-key columns within the same table.",
            "Normalization reduces update anomalies while preserving lossless join decomposition across relations.",
        ],
        "anchors": ["First normal form", "Second normal form", "Third normal form", "Normalization reduces"],
        "rich_targets": [],
    },
    {
        "page_id": "cal_en_multi_300",
        "split": "calibration",
        "language": "en",
        "dpi": 300,
        "content_type": "multi_col",
        "degraded": False,
        "title": "Chapter 2: Two-Column Indexing Notes",
        "columns": [
            [
                "Section A: B-Tree Storage.",
                "Balanced trees keep all leaf nodes at identical depth so lookup latency stays logarithmic.",
                "Sequential range scans follow horizontal sibling pointers across leaf pages efficiently.",
            ],
            [
                "Section B: Hash Buckets.",
                "Hash indexes map exact keys directly into fixed buckets using a deterministic hash function.",
                "Hash structures cannot accelerate ordered range queries without scanning every bucket.",
            ],
        ],
        "anchors": ["Section A: B-Tree Storage", "Balanced trees keep", "Section B: Hash Buckets", "Hash structures cannot"],
        "rich_targets": [],
    },
    {
        "page_id": "cal_en_code_200",
        "split": "calibration",
        "language": "en",
        "dpi": 200,
        "content_type": "code",
        "degraded": False,
        "title": "Binary Search Reference Implementation",
        "paragraphs": [
            "The following Python routine locates a target key inside a sorted ascending array.",
        ],
        "code_lines": [
            "def binary_search(arr: list[int], target: int) -> int:",
            "    lo, hi = 0, len(arr) - 1",
            "    while lo <= hi:",
            "        mid = (lo + hi) // 2",
            "        if arr[mid] == target:",
            "            return mid",
            "        if arr[mid] < target:",
            "            lo = mid + 1",
            "        else:",
            "            hi = mid - 1",
            "    return -1",
        ],
        "anchors": ["def binary_search", "while lo <= hi:", "return -1"],
        "rich_targets": [
            "def binary_search(arr: list[int], target: int) -> int:",
            "mid = (lo + hi) // 2",
            "return -1",
        ],
    },
    {
        "page_id": "cal_en_lowdpi_150",
        "split": "calibration",
        "language": "en",
        "dpi": 150,
        "content_type": "single_col",
        "degraded": True,
        "title": "Degraded Legacy Photocopy Sample",
        "paragraphs": [
            "Photocopied archive handouts at low resolution frequently lose crisp stroke edges.",
            "When scan contrast drops and optical blur increases, character error rates climb rapidly.",
            "Quality gates must quarantine degraded pages instead of indexing unreliable transcripts.",
        ],
        "anchors": ["Photocopied archive", "When scan contrast", "Quality gates must"],
        "rich_targets": [],
    },
    # --- UNTOUCHED HOLDOUT (16 pages: 8 VI + 8 EN) ---
    # 8 clear 200/300 DPI prose pages (4 VI + 4 EN)
    {
        "page_id": "hold_vi_single_200_a",
        "split": "holdout",
        "language": "vi",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "title": "Bài 1: Chuỗi giá trị nông sản đồng bằng",
        "paragraphs": [
            "Chuỗi giá trị nông sản bao gồm các khâu cung ứng vật tư, sản xuất, thu gom, chế biến và tiêu thụ.",
            "Liên kết giữa hợp tác xã và doanh nghiệp xuất khẩu giúp giảm chi phí trung gian và ổn định đầu ra.",
            "Truy xuất nguồn gốc theo lô hàng bảo đảm minh bạch chất lượng khi tham gia thị trường quốc tế.",
            "Áp dụng quy trình canh tác bền vững làm giảm lượng phát thải khí nhà kính trên mỗi héc ta canh tác.",
        ],
        "anchors": ["Chuỗi giá trị nông sản", "Liên kết giữa hợp tác xã", "Truy xuất nguồn gốc", "Áp dụng quy trình"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_vi_single_200_b",
        "split": "holdout",
        "language": "vi",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "title": "Bài 2: Luật bảo vệ môi trường cơ bản",
        "paragraphs": [
            "Đánh giá tác động môi trường phải được thực hiện trước khi phê duyệt dự án đầu tư có nguy cơ ô nhiễm.",
            "Nguyên tắc người gây ô nhiễm phải trả tiền buộc chủ nguồn thải chịu chi phí xử lý và khắc phục.",
            "Cơ quan quản lý nhà nước có thẩm quyền đình chỉ hoạt động khi cơ sở xả thải vượt chuẩn cho phép.",
            "Cộng đồng dân cư xung quanh khu vực dự án có quyền tiếp cận thông tin và tham gia giám sát định kỳ.",
        ],
        "anchors": ["Đánh giá tác động môi trường", "Nguyên tắc người gây ô nhiễm", "Cơ quan quản lý nhà nước", "Cộng đồng dân cư"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_vi_single_300",
        "split": "holdout",
        "language": "vi",
        "dpi": 300,
        "content_type": "single_col",
        "degraded": False,
        "title": "Bài 3: Thiết kế kiểm thử phần mềm hộp đen",
        "paragraphs": [
            "Phân vùng tương đương chia miền dữ liệu đầu vào thành các lớp hợp lệ và không hợp lệ rời nhau.",
            "Phân tích giá trị biên tập trung kiểm tra các điểm sát ngưỡng vì lỗi lập trình thường phát sinh tại biên.",
            "Bảng quyết định mô hình hóa tổ hợp nhiều điều kiện logic phức tạp gắn với từng hành động tương ứng.",
            "Kiểm thử hồi quy xác nhận bản vá lỗi mới không làm hỏng các chức năng đã vận hành ổn định trước đó.",
        ],
        "anchors": ["Phân vùng tương đương", "Phân tích giá trị biên", "Bảng quyết định", "Kiểm thử hồi quy"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_vi_multi_300",
        "split": "holdout",
        "language": "vi",
        "dpi": 300,
        "content_type": "multi_col",
        "degraded": False,
        "title": "Bài 4: Ghi chú hai cột về mạng máy tính",
        "columns": [
            [
                "Phần Một: Giao thức TCP.",
                "TCP thiết lập kết nối tin cậy bằng quy trình bắt tay ba bước trước khi truyền gói tin.",
                "Cơ chế điều khiển tắc nghẽn tự động giảm cửa sổ truyền khi phát hiện mất gói trên đường mạng.",
            ],
            [
                "Phần Hai: Giao thức UDP.",
                "UDP truyền gói dữ liệu không kết nối với phần tiêu đề gọn nhẹ và độ trễ xử lý thấp.",
                "Ứng dụng truyền thoại trực tuyến thường chọn UDP vì ưu tiên tốc độ hơn việc truyền lại gói cũ.",
            ],
        ],
        "anchors": ["Phần Một: Giao thức TCP", "TCP thiết lập kết nối", "Phần Hai: Giao thức UDP", "UDP truyền gói dữ liệu"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_en_single_200_a",
        "split": "holdout",
        "language": "en",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "title": "Lesson 1: Virtual Memory and Paging",
        "paragraphs": [
            "Virtual memory decouples logical process addresses from physical random access memory frames.",
            "A page table maps virtual page numbers to physical frame numbers and tracks access permissions.",
            "When a referenced page is absent from main memory, the operating system handles a page fault trap.",
            "Least recently used replacement policies evict pages that have remained inactive for the longest span.",
        ],
        "anchors": ["Virtual memory decouples", "A page table maps", "When a referenced page", "Least recently used"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_en_single_200_b",
        "split": "holdout",
        "language": "en",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "title": "Lesson 2: Price Elasticity in Microeconomics",
        "paragraphs": [
            "Price elasticity of demand measures the percentage change in quantity demanded per unit price change.",
            "Goods with many close substitutes typically display elastic demand across moderate price intervals.",
            "Essential medical supplies exhibit inelastic demand because consumers rarely defer urgent treatment.",
            "Total seller revenue rises with a price increase only when market demand remains strictly inelastic.",
        ],
        "anchors": ["Price elasticity of demand", "Goods with many close", "Essential medical supplies", "Total seller revenue"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_en_single_300",
        "split": "holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "single_col",
        "degraded": False,
        "title": "Lesson 3: Concurrency Locks and Deadlocks",
        "paragraphs": [
            "Mutual exclusion ensures that at most one execution thread modifies a shared critical section.",
            "Deadlock arises when four necessary Coffman conditions hold simultaneously across competing tasks.",
            "Imposing a global lock acquisition order eliminates circular wait cycles without heavy detection overhead.",
            "Optimistic concurrency control detects version conflicts at commit time rather than blocking readers.",
        ],
        "anchors": ["Mutual exclusion ensures", "Deadlock arises when", "Imposing a global lock", "Optimistic concurrency"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_en_multi_300",
        "split": "holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "multi_col",
        "degraded": False,
        "title": "Lesson 4: Two-Column Sorting Comparison",
        "columns": [
            [
                "Column One: Merge Sort.",
                "Merge sort divides an input array recursively and merges sorted halves in linear time.",
                "Its worst-case runtime stays bounded by n log n while preserving equal key stability.",
            ],
            [
                "Column Two: Quick Sort.",
                "Quick sort partitions elements around a pivot in place using only logarithmic stack space.",
                "Poor pivot choices can degrade runtime to quadratic unless randomized partitioning is used.",
            ],
        ],
        "anchors": ["Column One: Merge Sort", "Merge sort divides", "Column Two: Quick Sort", "Poor pivot choices"],
        "rich_targets": [],
    },
    # 2 degraded 150 DPI pages (1 VI + 1 EN)
    {
        "page_id": "hold_vi_lowdpi_150",
        "split": "holdout",
        "language": "vi",
        "dpi": 150,
        "content_type": "single_col",
        "degraded": True,
        "title": "Bản sao chụp độ phân giải thấp tiếng Việt",
        "paragraphs": [
            "Tài liệu chụp mờ ở độ phân giải thấp dễ làm mất dấu thanh và nhầm lẫn giữa các chữ cái gần giống nhau.",
            "Khi chất lượng ảnh kém, bộ kiểm soát đầu vào phải đưa trang tài liệu vào diện kiểm duyệt thủ công.",
        ],
        "anchors": ["Tài liệu chụp mờ", "Khi chất lượng ảnh kém"],
        "rich_targets": [],
    },
    {
        "page_id": "hold_en_lowdpi_150",
        "split": "holdout",
        "language": "en",
        "dpi": 150,
        "content_type": "single_col",
        "degraded": True,
        "title": "Blurred Archive Scan English Sample",
        "paragraphs": [
            "Severely blurred grayscale copies introduce character substitutions that distort domain facts.",
            "Unverified low-confidence scans must remain isolated from automated question generation pipelines.",
        ],
        "anchors": ["Severely blurred", "Unverified low-confidence"],
        "rich_targets": [],
    },
    # 6 rich content holdout pages: tables, formulas, code (3 VI + 3 EN)
    {
        "page_id": "hold_vi_table_300",
        "split": "holdout",
        "language": "vi",
        "dpi": 300,
        "content_type": "tables",
        "degraded": False,
        "title": "Bảng mức cô lập giao tác trong SQL chuẩn",
        "paragraphs": [
            "Bảng tổng hợp các hiện tượng đọc bất thường bị ngăn chặn ở từng mức cô lập.",
        ],
        "table_rows": [
            ["Mức cô lập", "Đọc bẩn", "Đọc không lặp", "Đọc bóng ma"],
            ["Read Committed", "Chặn", "Có thể", "Có thể"],
            ["Repeatable Read", "Chặn", "Chặn", "Có thể"],
            ["Serializable", "Chặn", "Chặn", "Chặn"],
        ],
        "anchors": ["Mức cô lập", "Read Committed", "Repeatable Read", "Serializable"],
        "rich_targets": ["Read Committed", "Repeatable Read", "Serializable", "Đọc bẩn", "Đọc bóng ma"],
    },
    {
        "page_id": "hold_vi_formula_200",
        "split": "holdout",
        "language": "vi",
        "dpi": 200,
        "content_type": "formulas",
        "degraded": False,
        "title": "Công thức độ co giãn và điểm hòa vốn",
        "paragraphs": [
            "Các công thức kinh tế vi mô cốt lõi xác định sản lượng hòa vốn và hệ số co giãn.",
        ],
        "formulas": [
            "Q_be = FC / (P - VC), P > VC",
            "E_d = (dQ / Q) / (dP / P)",
            "NPV = sum(CF_t / (1 + r)^t) - C_0",
        ],
        "anchors": ["Các công thức kinh tế", "Q_be", "NPV"],
        "rich_targets": [
            "Q_be = FC / (P - VC), P > VC",
            "E_d = (dQ / Q) / (dP / P)",
            "NPV = sum(CF_t / (1 + r)^t) - C_0",
        ],
    },
    {
        "page_id": "hold_vi_code_300",
        "split": "holdout",
        "language": "vi",
        "dpi": 300,
        "content_type": "code",
        "degraded": False,
        "title": "Mã nguồn tính ước chung lớn nhất bằng thuật toán Euclid",
        "paragraphs": [
            "Hàm Python sau tính ước chung lớn nhất của hai số nguyên không âm.",
        ],
        "code_lines": [
            "def gcd_euclid(a: int, b: int) -> int:",
            "    while b != 0:",
            "        a, b = b, a % b",
            "    return abs(a)",
        ],
        "anchors": ["def gcd_euclid", "while b != 0:", "return abs(a)"],
        "rich_targets": [
            "def gcd_euclid(a: int, b: int) -> int:",
            "a, b = b, a % b",
            "return abs(a)",
        ],
    },
    {
        "page_id": "hold_en_table_300",
        "split": "holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "tables",
        "degraded": False,
        "title": "HTTP Status Code Summary Table",
        "paragraphs": [
            "Standard REST APIs map domain errors to distinct HTTP response codes.",
        ],
        "table_rows": [
            ["Code", "Meaning", "Retryable"],
            ["403", "Forbidden", "No"],
            ["409", "Conflict", "No"],
            ["503", "Unavailable", "Yes"],
        ],
        "anchors": ["HTTP Status Code", "403", "409", "503"],
        "rich_targets": ["403", "Forbidden", "409", "Conflict", "503", "Unavailable"],
    },
    {
        "page_id": "hold_en_formula_200",
        "split": "holdout",
        "language": "en",
        "dpi": 200,
        "content_type": "formulas",
        "degraded": False,
        "title": "Information Entropy and F1 Metric Equations",
        "paragraphs": [
            "Shannon entropy and harmonic F1 score quantify uncertainty and classification balance.",
        ],
        "formulas": [
            "H(X) = -sum(p_i * log2(p_i))",
            "F1 = (2 * P * R) / (P + R)",
            "precision = TP / (TP + FP)",
        ],
        "anchors": ["Shannon entropy", "H(X)", "F1 ="],
        "rich_targets": [
            "H(X) = -sum(p_i * log2(p_i))",
            "F1 = (2 * P * R) / (P + R)",
            "precision = TP / (TP + FP)",
        ],
    },
    {
        "page_id": "hold_en_code_300",
        "split": "holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "code",
        "degraded": False,
        "title": "SQL Parameterized Query Example",
        "paragraphs": [
            "Parameterized queries separate SQL structure from untrusted user filters.",
        ],
        "code_lines": [
            "SELECT id, title, status",
            "FROM v3_documents",
            "WHERE subject_id = :sid AND is_revoked = FALSE",
            "ORDER BY created_at DESC LIMIT 20;",
        ],
        "anchors": ["SELECT id, title", "FROM v3_documents", "ORDER BY created_at"],
        "rich_targets": [
            "SELECT id, title, status",
            "WHERE subject_id = :sid AND is_revoked = FALSE",
            "ORDER BY created_at DESC LIMIT 20;",
        ],
    },
]


def _wrap_text(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    curr = ""
    for w in words:
        trial = f"{curr} {w}".strip()
        if pdfmetrics.stringWidth(trial, font_name, font_size) <= max_width:
            curr = trial
        else:
            if curr:
                lines.append(curr)
            curr = w
    if curr:
        lines.append(curr)
    return lines


def _build_reference_transcript(spec: dict[str, Any]) -> str:
    parts = [spec["title"]]
    if spec.get("paragraphs"):
        parts.extend(spec["paragraphs"])
    if spec.get("columns"):
        for col in spec["columns"]:
            parts.extend(col)
    if spec.get("table_rows"):
        for row in spec["table_rows"]:
            parts.append(" | ".join(row))
    if spec.get("formulas"):
        parts.extend(spec["formulas"])
    if spec.get("code_lines"):
        parts.extend(spec["code_lines"])
    return "\n".join(parts)


def render_spec_to_vector_pdf_bytes(spec: dict[str, Any]) -> bytes:
    sans, bold, mono = _register_fonts()
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    margin = 52.0
    y = h - 64.0

    c.setFont(bold, 15)
    c.drawString(margin, y, spec["title"])
    y -= 30.0

    if spec.get("paragraphs"):
        c.setFont(sans, 11.5)
        for p in spec["paragraphs"]:
            for ln in _wrap_text(p, sans, 11.5, w - 2 * margin):
                c.drawString(margin, y, ln)
                y -= 18.0
            y -= 8.0

    if spec.get("columns"):
        col_gap = 28.0
        col_w = (w - 2 * margin - col_gap) / 2.0
        start_y = y
        for idx, col_lines in enumerate(spec["columns"]):
            cx = margin + idx * (col_w + col_gap)
            cy = start_y
            for j, p in enumerate(col_lines):
                font = bold if j == 0 else sans
                size = 11.5 if j == 0 else 10.5
                c.setFont(font, size)
                for ln in _wrap_text(p, font, size, col_w):
                    c.drawString(cx, cy, ln)
                    cy -= 17.0
                cy -= 7.0

    if spec.get("table_rows"):
        rows = spec["table_rows"]
        ncols = len(rows[0])
        col_w = (w - 2 * margin) / ncols
        row_h = 26.0
        y -= 6.0
        for r_idx, row in enumerate(rows):
            if r_idx == 0:
                c.setFillColor(colors.Color(0.92, 0.94, 0.97))
                c.rect(margin, y - row_h, col_w * ncols, row_h, fill=1, stroke=1)
                c.setFillColor(colors.black)
                c.setFont(bold, 10.5)
            else:
                c.setFillColor(colors.white)
                c.rect(margin, y - row_h, col_w * ncols, row_h, fill=1, stroke=1)
                c.setFillColor(colors.black)
                c.setFont(sans, 10.5)
            for c_idx, cell in enumerate(row):
                x = margin + c_idx * col_w
                c.rect(x, y - row_h, col_w, row_h, fill=0, stroke=1)
                c.drawString(x + 8.0, y - row_h + 8.0, cell)
            y -= row_h

    if spec.get("formulas"):
        y -= 8.0
        c.setFont(mono, 12)
        for f_line in spec["formulas"]:
            c.setFillColor(colors.Color(0.97, 0.97, 0.99))
            c.rect(margin, y - 24.0, w - 2 * margin, 26.0, fill=1, stroke=1)
            c.setFillColor(colors.black)
            c.drawString(margin + 12.0, y - 16.0, f_line)
            y -= 36.0

    if spec.get("code_lines"):
        y -= 8.0
        box_h = 18.0 * len(spec["code_lines"]) + 16.0
        c.setFillColor(colors.Color(0.96, 0.96, 0.96))
        c.rect(margin, y - box_h, w - 2 * margin, box_h, fill=1, stroke=1)
        c.setFillColor(colors.black)
        c.setFont(mono, 10.5)
        cy = y - 18.0
        for cl in spec["code_lines"]:
            c.drawString(margin + 10.0, cy, cl)
            cy -= 18.0

    c.showPage()
    c.save()
    return buf.getvalue()


def rasterize_pdf_to_scan_only_pdf(vector_pdf_bytes: bytes, *, dpi: int, degraded: bool = False) -> bytes:
    """Render vector PDF to bitmap at exact DPI and wrap into an image-only PDF (ZERO text layer)."""
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(vector_pdf_bytes)
    try:
        page = doc[0]
        scale = dpi / 72.0
        pil_img = page.render(scale=scale).to_pil().convert("RGB")
        if degraded:
            # Simulate degraded 150 DPI legacy photocopy: downscale + Gaussian blur + slight contrast fade
            w0, h0 = pil_img.size
            pil_img = pil_img.resize((int(w0 * 0.52), int(h0 * 0.52)), Image.Resampling.BILINEAR)
            pil_img = pil_img.resize((w0, h0), Image.Resampling.BILINEAR)
            pil_img = pil_img.filter(ImageFilter.GaussianBlur(radius=2.2))
            pil_img = pil_img.rotate(1.8, resample=Image.Resampling.BICUBIC, fillcolor=(235, 235, 235))
        out_buf = io.BytesIO()
        pil_img.save(out_buf, format="PDF", resolution=float(dpi))
        scan_bytes = out_buf.getvalue()
    finally:
        doc.close()

    # Verify ZERO native text layer exists in rasterized scan PDF!
    reader = PdfReader(io.BytesIO(scan_bytes))
    extracted = (reader.pages[0].extract_text() or "").strip()
    assert extracted == "", f"Rasterized scan PDF unexpectedly contains text layer: {extracted[:80]!r}"
    return scan_bytes


def combine_pdf_pages(pdf_bytes_list: list[bytes]) -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    for b in pdf_bytes_list:
        r = PdfReader(io.BytesIO(b))
        for p in r.pages:
            writer.add_page(p)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


# ==============================================================================
# 2. PRE-REGISTERED 4-DOC KNOWLEDGE ENGINEERING REFERENCE SET (48 ATOMIC UNITS)
#    2 Calibration (MD + DOCX) + 2 Untouched Holdout (PDF_text + TXT).
# ==============================================================================

KNOWLEDGE_SPECS: list[dict[str, Any]] = [
    {
        "doc_id": "cal_doc1_md",
        "split": "calibration",
        "format": "md",
        "file_name": "cal_doc1_database_vi.md",
        "language": "vi",
        "content": (
            "# Chương 1: Khái niệm và Toàn vẹn Dữ liệu\n\n"
            "Khóa chính được định nghĩa là tập thuộc tính tối thiểu xác định duy nhất từng bộ trong quan hệ. "
            "Điều kiện bắt buộc là khóa chính không được chứa giá trị NULL ở bất kỳ cột thành phần nào.\n\n"
            "Khóa ngoại thiết lập mối quan hệ tham chiếu giữa bảng con và bảng cha. "
            "Ngoại lệ: khóa ngoại vẫn có thể nhận giá trị NULL nếu lược đồ không khai báo ràng buộc NOT NULL.\n\n"
            "# Chương 2: Quy trình chuẩn hóa và Công thức chi phí\n\n"
            "Quy trình chuẩn hóa lược đồ gồm các bước sau:\n"
            "- Bước 1: Loại bỏ thuộc tính đa trị để đạt dạng chuẩn 1NF.\n"
            "- Bước 2: Loại bỏ phụ thuộc hàm bộ phận vào khóa chính ghép để đạt 2NF.\n"
            "- Bước 3: Loại bỏ phụ thuộc bắc cầu giữa các thuộc tính không khóa để đạt 3NF.\n\n"
            "Công thức ước lượng chi phí tìm kiếm cây B+ là:\n\n"
            "$$Cost = ceil(log_B(N)) + 1$$\n\n"
            "So sánh chỉ mục B-Tree và Hash:\n\n"
            "| Tiêu chí | B-Tree | Hash |\n"
            "| --- | --- | --- |\n"
            "| Truy vấn khoảng | Hỗ trợ tốt | Không hỗ trợ |\n"
            "| Tìm kiếm chính xác | O(log n) | O(1) trung bình |\n\n"
            "Giới hạn của chỉ mục là làm tăng chi phí ghi khi chèn hoặc cập nhật bản ghi thường xuyên. "
            "Ví dụ: bảng nhật ký ghi hàng triệu dòng mỗi giờ thường hạn chế tạo nhiều chỉ mục phụ.\n"
        ),
        "reference_units": [
            {"id": "k_cal1_01", "facet": "DEFINITION", "keywords": ["khóa chính", "tối thiểu", "duy nhất"]},
            {"id": "k_cal1_02", "facet": "CONSTRAINT", "keywords": ["khóa chính", "null", "điều kiện"]},
            {"id": "k_cal1_03", "facet": "RELATIONSHIP", "keywords": ["khóa ngoại", "tham chiếu", "bảng con"]},
            {"id": "k_cal1_04", "facet": "EXCEPTION", "keywords": ["ngoại lệ", "khóa ngoại", "not null"]},
            {"id": "k_cal1_05", "facet": "PROCEDURE", "keywords": ["bước 1", "đa trị", "1nf"]},
            {"id": "k_cal1_06", "facet": "PROCEDURE", "keywords": ["bước 2", "phụ thuộc hàm bộ phận", "2nf"]},
            {"id": "k_cal1_07", "facet": "PROCEDURE", "keywords": ["bước 3", "bắc cầu", "3nf"]},
            {"id": "k_cal1_08", "facet": "FORMULA", "keywords": ["cost", "log_b"]},
            {"id": "k_cal1_09", "facet": "COMPARISON", "keywords": ["truy vấn khoảng", "hỗ trợ tốt", "không hỗ trợ"]},
            {"id": "k_cal1_10", "facet": "COMPARISON", "keywords": ["tìm kiếm chính xác", "o(log n)", "o(1)"]},
            {"id": "k_cal1_11", "facet": "LIMITATION", "keywords": ["giới hạn", "chi phí ghi", "chỉ mục"]},
            {"id": "k_cal1_12", "facet": "EXAMPLE", "keywords": ["ví dụ", "bảng nhật ký", "chỉ mục phụ"]},
        ],
    },
    {
        "doc_id": "cal_doc2_docx",
        "split": "calibration",
        "format": "docx",
        "file_name": "cal_doc2_probability_en.docx",
        "language": "en",
        "sections": [
            ("Chapter 1: Probability Axioms and Bayes Rule", [
                ("prose", "Conditional probability is defined as the likelihood of event A occurring given that event B has already occurred. Provided that P(B) > 0, Bayes theorem relates posterior and prior probabilities."),
                ("omml", "P(A|B) = P(B|A) * P(A) / P(B)"),
                ("prose", "Two events A and B are independent if and only if P(A and B) = P(A) * P(B). However, mutual exclusivity does not imply independence unless one event has probability zero."),
                ("prose", "For example, rolling an even number and rolling a number greater than three on a fair die are not mutually exclusive."),
            ]),
            ("Chapter 2: Hypothesis Testing Procedure and Limitations", [
                ("prose", "The standard hypothesis testing procedure follows four sequential steps:"),
                ("list", [
                    "Step 1: Formulate the null hypothesis H0 and the alternative hypothesis H1 before inspecting test outcomes.",
                    "Step 2: Select the significance level alpha such as 0.05 to bound Type I error probability.",
                    "Step 3: Compute the test statistic and corresponding p-value from the observed sample.",
                    "Step 4: Reject H0 when the p-value is strictly less than alpha; otherwise fail to reject H0.",
                ]),
                ("table", [
                    ["Error Type", "Definition", "Controlled By"],
                    ["Type I Error", "Rejecting a true null hypothesis", "Significance level alpha"],
                    ["Type II Error", "Failing to reject a false null hypothesis", "Statistical power 1 - beta"],
                ]),
                ("prose", "A critical limitation is that statistical significance does not measure practical effect size. Exception: with tiny sample sizes, high variance can mask real effects."),
            ]),
        ],
        "reference_units": [
            {"id": "k_cal2_01", "facet": "DEFINITION", "keywords": ["conditional probability", "defined as", "event b"]},
            {"id": "k_cal2_02", "facet": "CONDITION", "keywords": ["provided that", "p(b) > 0", "bayes"]},
            {"id": "k_cal2_03", "facet": "FORMULA", "keywords": ["p(a|b)", "p(b|a)"]},
            {"id": "k_cal2_04", "facet": "RULE", "keywords": ["independent", "p(a) * p(b)"]},
            {"id": "k_cal2_05", "facet": "EXCEPTION", "keywords": ["mutual exclusivity", "probability zero"]},
            {"id": "k_cal2_06", "facet": "EXAMPLE", "keywords": ["for example", "fair die", "even number"]},
            {"id": "k_cal2_07", "facet": "PROCEDURE", "keywords": ["step 1", "null hypothesis", "alternative hypothesis"]},
            {"id": "k_cal2_08", "facet": "PROCEDURE", "keywords": ["step 2", "significance level", "type i error"]},
            {"id": "k_cal2_09", "facet": "PROCEDURE", "keywords": ["step 4", "reject h0", "p-value"]},
            {"id": "k_cal2_10", "facet": "COMPARISON", "keywords": ["type i error", "true null hypothesis", "alpha"]},
            {"id": "k_cal2_11", "facet": "COMPARISON", "keywords": ["type ii error", "false null hypothesis", "power"]},
            {"id": "k_cal2_12", "facet": "LIMITATION", "keywords": ["limitation", "effect size", "tiny sample"]},
        ],
    },
    # --- UNTOUCHED HOLDOUT (2 docs: PDF_text + TXT, 24 reference units) ---
    {
        "doc_id": "hold_doc3_pdf",
        "split": "holdout",
        "format": "pdf",
        "file_name": "hold_doc3_agriecon_vi.pdf",
        "language": "vi",
        "pdf_sections": [
            ("Chương 1: Kinh tế chuỗi cung ứng lúa gạo", [
                "Chi phí cơ hội được định nghĩa là giá trị của phương án tốt nhất bị bỏ qua khi đưa ra quyết định sản xuất.",
                "Độ co giãn của cầu theo giá phản ánh mức độ nhạy cảm của sản lượng tiêu thụ khi giá bán thay đổi. Công thức: E_d = (%dQ) / (%dP).",
                "Phân loại thị trường nông sản gồm hai nhóm chính: thị trường cạnh tranh hoàn hảo và thị trường độc quyền nhóm.",
                "Nguyên nhân xâm nhập mặn kéo dài dẫn đến giảm năng suất lúa vụ đông xuân tại các tỉnh ven biển.",
            ]),
            ("Chương 2: Điểm hòa vốn, Quy trình và Ngoại lệ", [
                "Sản lượng hòa vốn được tính bằng Q_be = FC / (P - VC) với điều kiện giá bán P phải lớn hơn chi phí biến đổi đơn vị VC.",
                "Quy trình kiểm soát chất lượng xuất khẩu gồm 3 bước:",
                "- Bước 1: Lấy mẫu kiểm tra dư lượng thuốc bảo vệ thực vật tại vùng trồng.",
                "- Bước 2: Sấy đạt độ ẩm tiêu chuẩn dưới 14 phần trăm trước khi lưu kho.",
                "- Bước 3: Cấp mã truy xuất nguồn gốc cho từng lô hàng đóng container.",
                "Bảng so sánh hai kênh phân phối nông sản:",
                "Kênh trực tiếp | Biên lợi nhuận cao | Quy mô tiêu thụ nhỏ",
                "Kênh xuất khẩu | Yêu cầu tiêu chuẩn nghiêm ngặt | Sản lượng tiêu thụ lớn",
                "Hạn chế của sản xuất nhỏ lẻ là khó đáp ứng đồng đều tiêu chuẩn quốc tế. Ví dụ: lô hàng thiếu chứng nhận VietGAP thường bị áp giá thu mua thấp hơn.",
                "Ngoại lệ: sản phẩm đặc sản có chỉ dẫn địa lý vẫn duy trì cầu ổn định dù giá bán tăng nhẹ.",
            ]),
        ],
        "reference_units": [
            {"id": "k_hold3_01", "facet": "DEFINITION", "keywords": ["chi phí cơ hội", "phương án tốt nhất", "bỏ qua"]},
            {"id": "k_hold3_02", "facet": "FORMULA", "keywords": ["e_d", "%dq", "%dp"]},
            {"id": "k_hold3_03", "facet": "CLASSIFICATION", "keywords": ["phân loại", "cạnh tranh hoàn hảo", "độc quyền nhóm"]},
            {"id": "k_hold3_04", "facet": "CAUSE_EFFECT", "keywords": ["xâm nhập mặn", "giảm năng suất", "ven biển"]},
            {"id": "k_hold3_05", "facet": "FORMULA", "keywords": ["q_be", "fc", "vc"]},
            {"id": "k_hold3_06", "facet": "CONDITION", "keywords": ["điều kiện", "lớn hơn", "chi phí biến đổi"]},
            {"id": "k_hold3_07", "facet": "PROCEDURE", "keywords": ["bước 1", "dư lượng", "vùng trồng"]},
            {"id": "k_hold3_08", "facet": "PROCEDURE", "keywords": ["bước 2", "độ ẩm", "14"]},
            {"id": "k_hold3_09", "facet": "PROCEDURE", "keywords": ["bước 3", "mã truy xuất", "container"]},
            {"id": "k_hold3_10", "facet": "COMPARISON", "keywords": ["kênh trực tiếp", "biên lợi nhuận", "kênh xuất khẩu"]},
            {"id": "k_hold3_11", "facet": "LIMITATION_EXAMPLE", "keywords": ["hạn chế", "vietgap", "nhỏ lẻ"]},
            {"id": "k_hold3_12", "facet": "EXCEPTION", "keywords": ["ngoại lệ", "chỉ dẫn địa lý", "ổn định"]},
        ],
    },
    {
        "doc_id": "hold_doc4_txt",
        "split": "holdout",
        "format": "txt",
        "file_name": "hold_doc4_algorithms_en.txt",
        "language": "en",
        "content": (
            "Chapter 1: Graph Traversal Fundamentals\n\n"
            "Breadth-first search (BFS) is defined as a graph traversal strategy that explores vertices level by level using a FIFO queue. "
            "Condition: BFS guarantees shortest path distance only when all edge weights are equal to one.\n\n"
            "Depth-first search (DFS) explores as far as possible along each branch before backtracking via a stack. "
            "Compared to BFS, DFS uses less memory on wide graphs whereas BFS avoids getting trapped in deep branches.\n\n"
            "Dijkstra shortest path procedure requires non-negative edge weights:\n"
            "1. Initialize source distance d[s] = 0 and all other vertices to infinity.\n"
            "2. Extract the unvisited vertex u with minimum tentative distance from a min-heap.\n"
            "3. Relax each outgoing edge (u, v) if d[u] + w(u, v) < d[v].\n\n"
            "Time complexity formula with a binary heap is T = O((V + E) * log V).\n\n"
            "Limitation: Dijkstra algorithm fails when the graph contains negative-weight edges. "
            "Exception: Bellman-Ford handles negative edge weights and detects negative cycles at higher O(V * E) cost.\n\n"
            "For example, network packet routing protocols apply shortest-path trees to compute minimum-latency forwarding tables. "
            "Topological ordering depends on the graph being a directed acyclic graph (DAG); any directed cycle causes topological sort to fail.\n"
        ),
        "reference_units": [
            {"id": "k_hold4_01", "facet": "DEFINITION", "keywords": ["breadth-first search", "fifo queue", "level by level"]},
            {"id": "k_hold4_02", "facet": "CONDITION", "keywords": ["condition", "shortest path", "equal to one"]},
            {"id": "k_hold4_03", "facet": "DEFINITION", "keywords": ["depth-first search", "backtracking", "stack"]},
            {"id": "k_hold4_04", "facet": "COMPARISON", "keywords": ["compared to bfs", "less memory", "deep branches"]},
            {"id": "k_hold4_05", "facet": "PROCEDURE", "keywords": ["initialize", "d[s] = 0", "infinity"]},
            {"id": "k_hold4_06", "facet": "PROCEDURE", "keywords": ["extract", "min-heap", "tentative distance"]},
            {"id": "k_hold4_07", "facet": "PROCEDURE", "keywords": ["relax", "d[u] + w(u, v)", "d[v]"]},
            {"id": "k_hold4_08", "facet": "FORMULA", "keywords": ["t = o((v + e) * log v)"]},
            {"id": "k_hold4_09", "facet": "LIMITATION", "keywords": ["limitation", "dijkstra", "negative-weight"]},
            {"id": "k_hold4_10", "facet": "EXCEPTION", "keywords": ["exception", "bellman-ford", "negative cycles"]},
            {"id": "k_hold4_11", "facet": "EXAMPLE", "keywords": ["for example", "routing protocols", "forwarding tables"]},
            {"id": "k_hold4_12", "facet": "RELATIONSHIP_CAUSE", "keywords": ["topological ordering", "directed acyclic graph", "directed cycle"]},
        ],
    },
]


def _render_knowledge_pdf(spec: dict[str, Any], out_path: Path) -> None:
    sans, bold, _ = _register_fonts()
    c = rl_canvas.Canvas(str(out_path), pagesize=A4)
    w, h = A4
    margin = 50.0
    y = h - 58.0
    for title, paras in spec["pdf_sections"]:
        if y < 140:
            c.showPage()
            y = h - 58.0
        c.setFont(bold, 13.5)
        c.drawString(margin, y, title)
        y -= 24.0
        c.setFont(sans, 10.5)
        for p in paras:
            for ln in _wrap_text(p, sans, 10.5, w - 2 * margin):
                if y < 60:
                    c.showPage()
                    y = h - 58.0
                    c.setFont(sans, 10.5)
                c.drawString(margin, y, ln)
                y -= 16.0
            y -= 7.0
    c.showPage()
    c.save()


def _render_knowledge_docx(spec: dict[str, Any], out_path: Path) -> None:
    doc = DocxDocument()
    for heading, items in spec["sections"]:
        doc.add_heading(heading, level=1)
        for kind, val in items:
            if kind == "prose":
                doc.add_paragraph(val)
            elif kind == "omml":
                p = doc.add_paragraph()
                omml = parse_xml(
                    '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
                    f"<m:oMath><m:r><m:t>{val}</m:t></m:r></m:oMath></m:oMathPara>"
                )
                p._element.append(omml)
            elif kind == "list":
                for li in val:
                    doc.add_paragraph(li, style="List Bullet")
            elif kind == "table":
                tbl = doc.add_table(rows=len(val), cols=len(val[0]))
                for r_i, row in enumerate(val):
                    for c_i, cell in enumerate(row):
                        tbl.cell(r_i, c_i).text = cell
    doc.save(str(out_path))


def generate_dataset(out_dir: Path) -> dict[str, Any]:
    ocr_dir = out_dir / "ocr_scans"
    kn_dir = out_dir / "knowledge_docs"
    ocr_dir.mkdir(parents=True, exist_ok=True)
    kn_dir.mkdir(parents=True, exist_ok=True)

    ocr_records = []
    for spec in OCR_SPECS:
        vec_bytes = render_spec_to_vector_pdf_bytes(spec)
        scan_bytes = rasterize_pdf_to_scan_only_pdf(vec_bytes, dpi=spec["dpi"], degraded=spec["degraded"])
        pdf_path = ocr_dir / f"{spec['page_id']}.pdf"
        pdf_path.write_bytes(scan_bytes)
        ref_txt = _build_reference_transcript(spec)
        ref_path = ocr_dir / f"{spec['page_id']}.ref.txt"
        ref_path.write_text(ref_txt, encoding="utf-8")
        ocr_records.append({
            "page_id": spec["page_id"],
            "split": spec["split"],
            "language": spec["language"],
            "dpi": spec["dpi"],
            "content_type": spec["content_type"],
            "degraded": spec["degraded"],
            "pdf_file": f"ocr_scans/{pdf_path.name}",
            "pdf_sha256": sha256_bytes(scan_bytes),
            "ref_file": f"ocr_scans/{ref_path.name}",
            "ref_sha256": sha256_bytes(ref_txt.encode("utf-8")),
            "anchors": spec["anchors"],
            "rich_targets": spec["rich_targets"],
            "reference_text": ref_txt,
        })

    # Native good text PDF + 2 mixed PDFs (p1 native text + p2 scan prose / p2 scan formula)
    native_vec = render_spec_to_vector_pdf_bytes(OCR_SPECS[0])
    (ocr_dir / "native_good_text_vi.pdf").write_bytes(native_vec)
    scan_prose_p2 = (ocr_dir / "hold_vi_single_200_a.pdf").read_bytes()
    scan_formula_p2 = (ocr_dir / "hold_vi_formula_200.pdf").read_bytes()
    mixed_prose = combine_pdf_pages([native_vec, scan_prose_p2])
    mixed_formula = combine_pdf_pages([native_vec, scan_formula_p2])
    (ocr_dir / "mixed_p1_native_p2_scan_prose.pdf").write_bytes(mixed_prose)
    (ocr_dir / "mixed_p1_native_p2_scan_formula.pdf").write_bytes(mixed_formula)

    kn_records = []
    for kspec in KNOWLEDGE_SPECS:
        p = kn_dir / kspec["file_name"]
        if kspec["format"] in ("md", "txt"):
            p.write_text(kspec["content"], encoding="utf-8")
        elif kspec["format"] == "docx":
            _render_knowledge_docx(kspec, p)
        elif kspec["format"] == "pdf":
            _render_knowledge_pdf(kspec, p)
        kn_records.append({
            "doc_id": kspec["doc_id"],
            "split": kspec["split"],
            "format": kspec["format"],
            "language": kspec["language"],
            "file": f"knowledge_docs/{p.name}",
            "file_sha256": sha256_bytes(p.read_bytes()),
            "reference_unit_count": len(kspec["reference_units"]),
            "reference_units": kspec["reference_units"],
        })

    manifest = {
        "schema_version": "1.0.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "gold_origin": "Independent author-composed source text prior to rasterization (NOT AI-generated)",
        "knowledge_reference_origin": "Author-defined Engineering Reference Set (NOT CTU expert gold)",
        "ocr_summary": {
            "total_pages": len(ocr_records),
            "vi_pages": sum(1 for r in ocr_records if r["language"] == "vi"),
            "en_pages": sum(1 for r in ocr_records if r["language"] == "en"),
            "calibration_pages": sum(1 for r in ocr_records if r["split"] == "calibration"),
            "holdout_pages": sum(1 for r in ocr_records if r["split"] == "holdout"),
            "dpis": sorted({r["dpi"] for r in ocr_records}),
            "content_types": sorted({r["content_type"] for r in ocr_records}),
        },
        "native_and_mixed_pdfs": {
            "native_good_text_vi.pdf": sha256_bytes(native_vec),
            "mixed_p1_native_p2_scan_prose.pdf": sha256_bytes(mixed_prose),
            "mixed_p1_native_p2_scan_formula.pdf": sha256_bytes(mixed_formula),
        },
        "knowledge_summary": {
            "total_docs": len(kn_records),
            "calibration_docs": sum(1 for r in kn_records if r["split"] == "calibration"),
            "holdout_docs": sum(1 for r in kn_records if r["split"] == "holdout"),
            "formats": [r["format"] for r in kn_records],
            "total_reference_units": sum(r["reference_unit_count"] for r in kn_records),
        },
        "ocr_pages": ocr_records,
        "knowledge_docs": kn_records,
    }
    (out_dir / "dataset_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


# ==============================================================================
# 3. LIVE DOCLING COMPARATOR PROBE & KNOWLEDGE EVALUATION
# ==============================================================================

COMPARATORS: dict[str, dict[str, Any]] = {
    "docling_tesseract_vie_eng_cpu": {
        "ocr_preset": "tesseract",
        "ocr_lang": ["vie", "eng"],
        "force_ocr": "true",
        "images_scale": "2.0",
        "do_table_structure": "true",
    },
    "docling_rapidocr_ppocrv6_cpu": {
        "ocr_preset": "rapidocr",
        "ocr_lang": None,
        "force_ocr": "true",
        "images_scale": "2.0",
        "do_table_structure": "true",
    },
    "docling_easyocr_vi_en_cpu": {
        "ocr_preset": "easyocr",
        "ocr_lang": ["vi", "en"],
        "force_ocr": "true",
        "images_scale": "2.0",
        "do_table_structure": "true",
    },
}


def call_docling_comparator(docling_url: str, pdf_bytes: bytes, file_name: str, cfg: dict[str, Any]) -> dict[str, Any]:
    form: dict[str, Any] = {
        "to_formats": ["md", "json"],
        "do_ocr": "true",
        "force_ocr": str(cfg.get("force_ocr", "true")),
        "images_scale": str(cfg.get("images_scale", "2.0")),
        "do_table_structure": str(cfg.get("do_table_structure", "true")),
        "ocr_preset": str(cfg["ocr_preset"]),
    }
    if cfg.get("ocr_lang"):
        form["ocr_lang"] = [str(lang) for lang in cfg["ocr_lang"]]
    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                f"{docling_url.rstrip('/')}/v1/convert/file",
                files={"files": (file_name, pdf_bytes, "application/pdf")},
                data=form,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if resp.status_code != 200:
                return {"ok": False, "status_code": resp.status_code, "error": resp.text[:300], "elapsed_ms": elapsed_ms, "md_text": ""}
            body = resp.json()
            doc = body.get("document") or {}
            md_text = str(doc.get("md_content") or doc.get("text_content") or "")
            return {
                "ok": True,
                "status_code": 200,
                "elapsed_ms": elapsed_ms,
                "md_text": md_text,
                "doc_json": doc.get("json_content"),
                "status": body.get("status"),
            }
    except Exception as exc:
        return {
            "ok": False,
            "status_code": None,
            "error": f"{type(exc).__name__}: {exc}"[:300],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "md_text": "",
        }


def evaluate_knowledge_doc(dataset_dir: Path, doc_rec: dict[str, Any]) -> dict[str, Any]:
    from modules.documents.ingest.canonical import build_canonical_document
    from modules.documents.ingest.models import ParseContext
    from modules.documents.ingest.parsers.docx import DocxParser
    from modules.documents.ingest.parsers.markdown import MarkdownParser
    from modules.documents.ingest.parsers.pdf import PdfParser
    from modules.documents.ingest.parsers.text import TextParser
    from modules.knowledge.extractor import OfficialCLO, build_global_knowledge_map

    fmt = doc_rec["format"]
    p = dataset_dir / doc_rec["file"]
    parser_map = {
        "pdf": PdfParser(ocr_page_extractor=None),
        "docx": DocxParser(),
        "md": MarkdownParser(),
        "txt": TextParser(),
    }
    ctx = ParseContext(
        document_id=doc_rec["doc_id"],
        source_file_name=p.name,
        source_uri=str(p),
        mime_type="application/octet-stream",
        document_type=fmt,
    )
    parsed = parser_map[fmt].parse(p, ctx)
    canonical = build_canonical_document(parsed, document_version_id=f"ver_{doc_rec['doc_id']}")
    official_clos = [
        OfficialCLO(clo_id="clo_1", clo_code="CLO1", description="Khái niệm cơ sở dữ liệu khóa chính khóa ngoại chuẩn hóa probability Bayes hypothesis testing", keywords=["khóa chính", "khóa ngoại", "1nf", "2nf", "3nf", "bayes", "hypothesis"]),
        OfficialCLO(clo_id="clo_2", clo_code="CLO2", description="Kinh tế nông nghiệp chi phí cơ hội độ co giãn điểm hòa vốn thuật toán đồ thị BFS DFS Dijkstra", keywords=["chi phí cơ hội", "co giãn", "hòa vốn", "bfs", "dfs", "dijkstra", "bellman"]),
    ]
    gkm = build_global_knowledge_map(canonical, official_clos=official_clos)

    span_map = canonical.span_map()
    span_integrity_ok = 0
    span_integrity_total = 0
    for ku in gkm.knowledge_units:
        for sid in ku.source_span_ids:
            span_integrity_total += 1
            sp = span_map.get(sid)
            if sp is not None and sp.evidence_eligible:
                expected_h = hashlib.sha256(unicodedata.normalize("NFC", sp.exact_text).encode("utf-8")).hexdigest()
                if sp.content_hash == expected_h:
                    span_integrity_ok += 1

    # Match author-defined atomic reference units against extracted KUs
    def _fold(s: str) -> str:
        s = unicodedata.normalize("NFC", s or "").lower().replace("đ", "d")
        return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")

    # Strict 1-to-1 facet-aware atomic matching:
    # A coarse multi-sentence block CANNOT double-count as multiple distinct reference atomic units!
    FACET_COMPAT: dict[str, set[str]] = {
        "DEFINITION": {"DEFINITION", "CONCEPT", "PROPERTY"},
        "CONSTRAINT": {"CONSTRAINT", "RULE"},
        "CONDITION": {"CONSTRAINT", "RULE", "PRINCIPLE"},
        "EXCEPTION": {"CONSTRAINT", "RULE"},
        "LIMITATION": {"CONSTRAINT", "PROPERTY"},
        "LIMITATION_EXAMPLE": {"CONSTRAINT", "EXAMPLE", "PROPERTY"},
        "RULE": {"RULE", "PRINCIPLE", "CONSTRAINT"},
        "PROCEDURE": {"PROCESS", "RULE", "APPLICATION"},
        "FORMULA": {"FORMULA"},
        "COMPARISON": {"COMPARISON", "CLASSIFICATION"},
        "CLASSIFICATION": {"CLASSIFICATION", "COMPARISON", "CONCEPT"},
        "CAUSE_EFFECT": {"CAUSE_EFFECT", "RELATIONSHIP"},
        "RELATIONSHIP": {"RELATIONSHIP", "CAUSE_EFFECT", "DEFINITION"},
        "RELATIONSHIP_CAUSE": {"RELATIONSHIP", "CAUSE_EFFECT", "CONSTRAINT"},
        "EXAMPLE": {"EXAMPLE", "APPLICATION"},
    }

    ku_texts = []
    for ku in gkm.knowledge_units:
        blob = " ".join([ku.concept, ku.definition, " ".join(ku.atomic_facts), " ".join(ku.formulas), " ".join(ku.examples), " ".join(ku.prerequisites)])
        ku_texts.append((ku.knowledge_unit_id, ku.knowledge_type, _fold(blob)))

    matched_units = []
    missed_units = []
    used_ku_ids: set[str] = set()
    for ref in doc_rec["reference_units"]:
        req_kws = [_fold(kw) for kw in ref["keywords"]]
        allowed_types = FACET_COMPAT.get(ref["facet"], set())
        hit_ku = None
        for ku_id, ku_type, blob in ku_texts:
            if ku_id in used_ku_ids:
                continue
            if allowed_types and ku_type not in allowed_types:
                continue
            if all(kw in blob for kw in req_kws):
                hit_ku = {"ku_id": ku_id, "ku_type": ku_type}
                used_ku_ids.add(ku_id)
                break
        if hit_ku:
            matched_units.append({"ref_id": ref["id"], "facet": ref["facet"], **hit_ku})
        else:
            missed_units.append({"ref_id": ref["id"], "facet": ref["facet"], "keywords": ref["keywords"]})

    # Verify ZERO official CLO auto-insertion (all advisory LOs have is_official=False; proposals have role=PROPOSED_CLO)
    ai_official_clo_violations = sum(
        1 for ku in gkm.knowledge_units
        if any(lo.is_official is not False for lo in ku.learning_objectives)
        or any(prop.role != "PROPOSED_CLO" or prop.approved_by_lecturer for prop in ku.associated_clos)
    )

    total_ref = len(doc_rec["reference_units"])
    recall = round(len(matched_units) / max(total_ref, 1), 4)
    return {
        "doc_id": doc_rec["doc_id"],
        "split": doc_rec["split"],
        "format": fmt,
        "language": doc_rec["language"],
        "extracted_ku_count": len(gkm.knowledge_units),
        "section_coverage_ratio": gkm.section_coverage_ratio,
        "type_distribution": gkm.type_distribution,
        "reference_unit_count": total_ref,
        "matched_reference_count": len(matched_units),
        "missed_reference_count": len(missed_units),
        "recall": recall,
        "extra_unmatched_ku_count": len(gkm.knowledge_units) - len(used_ku_ids),
        "span_hash_integrity_ok": span_integrity_ok,
        "span_hash_integrity_total": span_integrity_total,
        "span_hash_integrity_ratio": round(span_integrity_ok / max(span_integrity_total, 1), 4),
        "ai_official_clo_violations": ai_official_clo_violations,
        "matched_units": matched_units,
        "missed_units": missed_units,
    }


def run_calibrate(dataset_dir: Path, out_dir: Path, docling_url: str) -> dict[str, Any]:
    manifest = json.loads((dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    cal_pages = [r for r in manifest["ocr_pages"] if r["split"] == "calibration"]
    cal_kn = [r for r in manifest["knowledge_docs"] if r["split"] == "calibration"]

    comp_results: dict[str, Any] = {}
    for comp_name, cfg in COMPARATORS.items():
        per_page = []
        for rec in cal_pages:
            pdf_bytes = (dataset_dir / rec["pdf_file"]).read_bytes()
            res = call_docling_comparator(docling_url, pdf_bytes, f"{rec['page_id']}.pdf", cfg)
            cer, wer = compute_cer_wer(rec["reference_text"], res["md_text"]) if res["ok"] else (1.0, 1.0)
            ord_ok, ord_ratio = check_reading_order(rec["anchors"], res["md_text"]) if res["ok"] else (False, 0.0)
            rich_ok, rich_hits, rich_tot = check_exact_rich_targets(rec["rich_targets"], res["md_text"]) if res["ok"] else (False, 0, len(rec["rich_targets"]))
            per_page.append({
                "page_id": rec["page_id"],
                "language": rec["language"],
                "dpi": rec["dpi"],
                "content_type": rec["content_type"],
                "degraded": rec["degraded"],
                "ok": res["ok"],
                "elapsed_ms": res["elapsed_ms"],
                "error": res.get("error"),
                "cer": cer,
                "wer": wer,
                "reading_order_exact": ord_ok,
                "reading_order_ratio": ord_ratio,
                "rich_exact_ok": rich_ok,
                "rich_hits": rich_hits,
                "rich_total": rich_tot,
                "extracted_chars": len(res["md_text"]),
                "extracted_preview": res["md_text"][:300],
            })
        clear_prose = [p for p in per_page if not p["degraded"] and p["content_type"] in ("single_col", "multi_col")]
        comp_results[comp_name] = {
            "config": cfg,
            "per_page": per_page,
            "summary": {
                "pages_total": len(per_page),
                "pages_ok": sum(1 for p in per_page if p["ok"]),
                "clear_prose_mean_cer": round(sum(p["cer"] for p in clear_prose) / max(len(clear_prose), 1), 4),
                "clear_prose_mean_wer": round(sum(p["wer"] for p in clear_prose) / max(len(clear_prose), 1), 4),
                "vi_clear_prose_mean_cer": round(sum(p["cer"] for p in clear_prose if p["language"] == "vi") / max(sum(1 for p in clear_prose if p["language"] == "vi"), 1), 4),
                "en_clear_prose_mean_cer": round(sum(p["cer"] for p in clear_prose if p["language"] == "en") / max(sum(1 for p in clear_prose if p["language"] == "en"), 1), 4),
                "rich_exact_pages": sum(1 for p in per_page if p["rich_total"] > 0 and p["rich_exact_ok"]),
                "rich_total_pages": sum(1 for p in per_page if p["rich_total"] > 0),
                "total_elapsed_ms": round(sum(p["elapsed_ms"] for p in per_page), 2),
            },
        }

    kn_baseline = [evaluate_knowledge_doc(dataset_dir, d) for d in cal_kn]
    out = {
        "mode": "calibration_only_holdout_untouched",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "docling_url": docling_url,
        "ocr_comparators_calibration_8_pages": comp_results,
        "knowledge_baseline_calibration_2_docs": kn_baseline,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "g02_calibration_baseline.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def run_evaluate(dataset_dir: Path, out_dir: Path, docling_url: str) -> dict[str, Any]:
    """Evaluate final G02 OCR routing/quarantine gate & Knowledge Extractor on ALL 24 OCR pages + 4 Knowledge docs."""
    from modules.documents.ingest.models import ParseContext
    from modules.documents.ingest.parsers.pdf import PdfParser
    from modules.documents.ingest.quality import assess_ocr_page_usability
    from modules.ocr.docling_engine import ocr_pdf_pages_with_metadata

    manifest = json.loads((dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8"))

    # 1. Verify good native text layer re-OCR rate == 0.0%
    native_path = dataset_dir / "ocr_scans" / "native_good_text_vi.pdf"
    mixed_prose_path = dataset_dir / "ocr_scans" / "mixed_p1_native_p2_scan_prose.pdf"
    mixed_formula_path = dataset_dir / "ocr_scans" / "mixed_p1_native_p2_scan_formula.pdf"
    reocr_calls: dict[str, list[int]] = {}
    for label, pth in [
        ("native_good_text_vi", native_path),
        ("mixed_p1_native_p2_scan_prose", mixed_prose_path),
        ("mixed_p1_native_p2_scan_formula", mixed_formula_path),
    ]:
        called_pages: list[int] = []

        def _spy_ocr(path_arg: Path, page_nums: list[int], _ctx: ParseContext) -> dict[int, dict[str, Any]]:
            called_pages.extend(page_nums)
            return ocr_pdf_pages_with_metadata(str(path_arg), page_nums, docling_url=docling_url)

        parsed = PdfParser(ocr_page_extractor=_spy_ocr).parse(
            pth,
            ParseContext(document_id=f"doc_{label}", source_file_name=pth.name, source_uri=str(pth), mime_type="application/pdf", document_type="pdf"),
        )
        reocr_calls[label] = called_pages
    good_text_pages_total = 3  # page 1 of native + page 1 of mixed_prose + page 1 of mixed_formula
    good_text_pages_reocrd = sum(1 for lbl in reocr_calls if 1 in reocr_calls[lbl])
    good_text_layer_reocr_rate = round(good_text_pages_reocrd / good_text_pages_total, 4)

    # 2. Evaluate all 24 OCR pages (reporting calibration & untouched holdout strictly separated!)
    ocr_eval_rows = []
    for rec in manifest["ocr_pages"]:
        pdf_path = dataset_dir / rec["pdf_file"]
        t0 = time.perf_counter()
        ocr_map = ocr_pdf_pages_with_metadata(str(pdf_path), [1], docling_url=docling_url)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        page_res = ocr_map.get(1) or {}
        text = str(page_res.get("text") or "")
        structured_blocks = list(page_res.get("structured_blocks") or [])
        diagnostics = dict(page_res.get("diagnostics") or {})
        assessment = assess_ocr_page_usability(
            text=text,
            structured_blocks=structured_blocks,
            diagnostics=diagnostics,
            raw_pdf_bytes=pdf_path.read_bytes(),
        )
        cer, wer = compute_cer_wer(rec["reference_text"], text)
        ord_ok, ord_ratio = check_reading_order(rec["anchors"], text)
        rich_ok, rich_hits, rich_tot = check_exact_rich_targets(rec["rich_targets"], text)
        is_rich = rec["content_type"] in ("tables", "formulas", "code")
        rich_corrupted_leak = bool(is_rich and assessment["auto_usable"] and not rich_ok)
        ocr_eval_rows.append({
            "page_id": rec["page_id"],
            "split": rec["split"],
            "language": rec["language"],
            "dpi": rec["dpi"],
            "content_type": rec["content_type"],
            "degraded": rec["degraded"],
            "elapsed_ms": elapsed_ms,
            "engine_used": diagnostics.get("ocr_preset") or diagnostics.get("engine"),
            "estimated_dpi": assessment.get("estimated_dpi"),
            "auto_usable": assessment["auto_usable"],
            "decision": assessment["decision"],
            "quarantine_reasons": assessment["reasons"],
            "cer": cer,
            "wer": wer,
            "reading_order_exact": ord_ok,
            "reading_order_ratio": ord_ratio,
            "rich_exact_ok": rich_ok,
            "rich_hits": rich_hits,
            "rich_total": rich_tot,
            "rich_corrupted_leak": rich_corrupted_leak,
            "extracted_chars": len(text),
        })

    def _summarize_ocr(rows: list[dict[str, Any]]) -> dict[str, Any]:
        auto_prose = [r for r in rows if r["auto_usable"] and r["content_type"] in ("single_col", "multi_col")]
        clear_200_prose = [r for r in rows if not r["degraded"] and r["dpi"] >= 200 and r["content_type"] in ("single_col", "multi_col")]
        clear_200_auto = [r for r in clear_200_prose if r["auto_usable"]]
        rich_rows = [r for r in rows if r["content_type"] in ("tables", "formulas", "code")]
        corrupted_leaks = [r for r in rows if r["rich_corrupted_leak"]]
        quarantined = [r for r in rows if not r["auto_usable"]]
        return {
            "total_pages": len(rows),
            "auto_usable_pages": sum(1 for r in rows if r["auto_usable"]),
            "quarantined_pages": len(quarantined),
            "quarantine_rate": round(len(quarantined) / max(len(rows), 1), 4),
            "clear_200dpi_prose_total": len(clear_200_prose),
            "clear_200dpi_prose_auto_usable": len(clear_200_auto),
            "clear_200dpi_prose_auto_usable_coverage": round(len(clear_200_auto) / max(len(clear_200_prose), 1), 4),
            "clear_200dpi_prose_coverage_wilson95": wilson_ci_95(len(clear_200_auto), len(clear_200_prose)),
            "auto_usable_prose_count": len(auto_prose),
            "auto_usable_prose_mean_cer": round(sum(r["cer"] for r in auto_prose) / max(len(auto_prose), 1), 4) if auto_prose else None,
            "auto_usable_prose_max_cer": round(max(r["cer"] for r in auto_prose), 4) if auto_prose else None,
            "auto_usable_prose_mean_wer": round(sum(r["wer"] for r in auto_prose) / max(len(auto_prose), 1), 4) if auto_prose else None,
            "auto_usable_prose_max_wer": round(max(r["wer"] for r in auto_prose), 4) if auto_prose else None,
            "auto_usable_prose_vi_mean_cer": round(sum(r["cer"] for r in auto_prose if r["language"] == "vi") / max(sum(1 for r in auto_prose if r["language"] == "vi"), 1), 4) if any(r["language"] == "vi" for r in auto_prose) else None,
            "auto_usable_prose_en_mean_cer": round(sum(r["cer"] for r in auto_prose if r["language"] == "en") / max(sum(1 for r in auto_prose if r["language"] == "en"), 1), 4) if any(r["language"] == "en" for r in auto_prose) else None,
            "rich_content_total": len(rich_rows),
            "rich_content_corrupted_leaks": len(corrupted_leaks),
            "rich_content_corrupted_leak_rate": round(len(corrupted_leaks) / max(len(rich_rows), 1), 4),
            "reading_order_exact_on_auto_prose": sum(1 for r in auto_prose if r["reading_order_exact"]),
            "total_elapsed_ms": round(sum(r["elapsed_ms"] for r in rows), 2),
        }

    cal_ocr_sum = _summarize_ocr([r for r in ocr_eval_rows if r["split"] == "calibration"])
    hold_ocr_sum = _summarize_ocr([r for r in ocr_eval_rows if r["split"] == "holdout"])
    all_ocr_sum = _summarize_ocr(ocr_eval_rows)

    # 3. Evaluate all 4 Knowledge docs (2 calibration + 2 untouched holdout)
    kn_rows = [evaluate_knowledge_doc(dataset_dir, d) for d in manifest["knowledge_docs"]]
    cal_kn = [r for r in kn_rows if r["split"] == "calibration"]
    hold_kn = [r for r in kn_rows if r["split"] == "holdout"]

    def _summarize_kn(rows: list[dict[str, Any]]) -> dict[str, Any]:
        tot_ref = sum(r["reference_unit_count"] for r in rows)
        tot_hit = sum(r["matched_reference_count"] for r in rows)
        tot_sp_ok = sum(r["span_hash_integrity_ok"] for r in rows)
        tot_sp = sum(r["span_hash_integrity_total"] for r in rows)
        return {
            "docs": len(rows),
            "reference_units_total": tot_ref,
            "matched_units_total": tot_hit,
            "recall": round(tot_hit / max(tot_ref, 1), 4),
            "recall_wilson95": wilson_ci_95(tot_hit, tot_ref),
            "span_hash_integrity_ratio": round(tot_sp_ok / max(tot_sp, 1), 4),
            "ai_official_clo_violations": sum(r["ai_official_clo_violations"] for r in rows),
        }

    cal_kn_sum = _summarize_kn(cal_kn)
    hold_kn_sum = _summarize_kn(hold_kn)

    # 4. Check ALL ENGINEERING_PROTOCOLS.json G02 thresholds on UNTOUCHED HOLDOUT!
    threshold_checks = {
        "good_text_layer_reocr_rate_max_0.0": {"value": good_text_layer_reocr_rate, "limit": 0.0, "passed": good_text_layer_reocr_rate <= 0.0},
        "holdout_auto_usable_prose_cer_max_0.05": {"value": hold_ocr_sum["auto_usable_prose_mean_cer"], "limit": 0.05, "passed": hold_ocr_sum["auto_usable_prose_mean_cer"] is not None and hold_ocr_sum["auto_usable_prose_mean_cer"] <= 0.05},
        "holdout_auto_usable_prose_wer_max_0.12": {"value": hold_ocr_sum["auto_usable_prose_mean_wer"], "limit": 0.12, "passed": hold_ocr_sum["auto_usable_prose_mean_wer"] is not None and hold_ocr_sum["auto_usable_prose_mean_wer"] <= 0.12},
        "holdout_rich_content_corrupted_leak_max_0.0": {"value": hold_ocr_sum["rich_content_corrupted_leak_rate"], "limit": 0.0, "passed": hold_ocr_sum["rich_content_corrupted_leak_rate"] <= 0.0},
        "holdout_clear_200dpi_prose_coverage_min_0.70": {"value": hold_ocr_sum["clear_200dpi_prose_auto_usable_coverage"], "limit": 0.70, "passed": hold_ocr_sum["clear_200dpi_prose_auto_usable_coverage"] >= 0.70},
        "holdout_knowledge_recall_min_0.85": {"value": hold_kn_sum["recall"], "limit": 0.85, "passed": hold_kn_sum["recall"] >= 0.85},
        "holdout_knowledge_span_hash_integrity_1.0": {"value": hold_kn_sum["span_hash_integrity_ratio"], "limit": 1.0, "passed": hold_kn_sum["span_hash_integrity_ratio"] >= 1.0},
        "holdout_ai_auto_insert_official_clo_max_0": {"value": hold_kn_sum["ai_official_clo_violations"], "limit": 0, "passed": hold_kn_sum["ai_official_clo_violations"] == 0},
    }

    report = {
        "mode": "final_evaluation_calibration_and_untouched_holdout",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "docling_url": docling_url,
        "native_and_mixed_reocr_check": {
            "reocr_pages_called": reocr_calls,
            "good_text_pages_total": good_text_pages_total,
            "good_text_pages_reocrd": good_text_pages_reocrd,
            "good_text_layer_reocr_rate": good_text_layer_reocr_rate,
        },
        "ocr_calibration_summary": cal_ocr_sum,
        "ocr_holdout_summary": hold_ocr_sum,
        "ocr_all_24_summary": all_ocr_sum,
        "ocr_per_page": ocr_eval_rows,
        "knowledge_calibration_summary": cal_kn_sum,
        "knowledge_holdout_summary": hold_kn_sum,
        "knowledge_per_doc": kn_rows,
        "engineering_protocol_threshold_checks": threshold_checks,
        "all_protocol_thresholds_passed": all(v["passed"] for v in threshold_checks.values()),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "g02_final_evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="G02 OCR Comparator (EXP-03), Quarantine Gate (T18) & Knowledge Recall (T19)")
    ap.add_argument("--mode", choices=["generate", "calibrate", "evaluate"], required=True)
    ap.add_argument("--dataset-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--docling-url", default=os.environ.get("DOCLING_URL", "http://docling:5001"))
    args = ap.parse_args()

    ds_dir = Path(args.dataset_dir)
    out_dir = Path(args.out_dir)

    if args.mode == "generate":
        manifest = generate_dataset(ds_dir)
        print(json.dumps({"generated": True, "ocr_summary": manifest["ocr_summary"], "knowledge_summary": manifest["knowledge_summary"]}, indent=2, ensure_ascii=False))
        return 0
    if args.mode == "calibrate":
        res = run_calibrate(ds_dir, out_dir, args.docling_url)
        print(json.dumps({
            "ocr_comparator_summaries": {k: v["summary"] for k, v in res["ocr_comparators_calibration_8_pages"].items()},
            "knowledge_baseline_calibration": [{k: d[k] for k in ("doc_id", "format", "extracted_ku_count", "matched_reference_count", "reference_unit_count", "recall", "span_hash_integrity_ratio")} for d in res["knowledge_baseline_calibration_2_docs"]],
        }, indent=2, ensure_ascii=False))
        return 0
    if args.mode == "evaluate":
        res = run_evaluate(ds_dir, out_dir, args.docling_url)
        print(json.dumps({
            "all_protocol_thresholds_passed": res["all_protocol_thresholds_passed"],
            "thresholds": res["engineering_protocol_threshold_checks"],
            "ocr_holdout_summary": res["ocr_holdout_summary"],
            "knowledge_holdout_summary": res["knowledge_holdout_summary"],
        }, indent=2, ensure_ascii=False))
        return 0 if res["all_protocol_thresholds_passed"] else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
