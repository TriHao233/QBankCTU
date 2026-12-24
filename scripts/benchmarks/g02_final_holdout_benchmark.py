"""G02 Run 2 — Pre-Registered Untouched Final Confirmation Holdout Benchmark (T18 / T19 / EXP-03).

Strictly separates dataset registration (--mode register) from single-shot evaluation (--mode evaluate):
- 16 brand-new untouched OCR holdout pages (8 VI + 8 EN):
  * 8 clear >=200 DPI prose pages (4 VI + 4 EN, single_col & multi_col)
  * 2 blurred high-DPI 200 DPI scans (1 VI + 1 EN, GaussianBlur radius 2.2 — separating blur from low DPI)
  * 2 degraded low-DPI 150 DPI scans (1 VI + 1 EN)
  * 4 rich-content scans (tables, formulas, code — 2 VI + 2 EN)
- 3 brand-new native/mixed PDFs verifying 0.0% re-OCR on good native text layers.
- 2 brand-new untouched Knowledge holdout documents (Engineering Reference Set, NOT CTU expert gold):
  * Software Testing & QA (VI PDF, 12 reference units)
  * Operating Systems File Systems & Storage (EN TXT, 12 reference units)
- Verifies input file SHA-256 against the frozen manifest before evaluation and persists FULL raw OCR transcripts,
  structured JSON blocks, visual diagnostics, input/output hashes, and per-KU provenance/unmatched analysis.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Reuse deterministic rendering & metric helpers from g02_ocr_knowledge_benchmark (unchanged)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import g02_ocr_knowledge_benchmark as base_bm  # noqa: E402


FINAL_OCR_SPECS: list[dict[str, Any]] = [
    # --- 4 Clear VI prose >=200 DPI (3 single_col + 1 multi_col) ---
    {
        "page_id": "fh_vi_single_200_a",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Bài 1: Nguyên lý lập lịch tiến trình trong hệ điều hành",
        "paragraphs": [
            "Bộ lập lịch CPU lựa chọn tiến trình sẵn sàng tiếp theo để cấp phát bộ xử lý nhằm tối ưu hiệu suất hệ thống.",
            "Thuật toán xoay vòng phân bổ lát thời gian cố định cho từng tiến trình để đảm bảo tính công bằng tương tác.",
            "Thời gian chờ trung bình giảm đáng kể khi các tác vụ ngắn được ưu tiên hoàn thành trước các tác vụ dài.",
            "Chuyển ngữ cảnh lưu trạng thái thanh ghi của tiến trình hiện tại trước khi khôi phục tiến trình kế tiếp.",
        ],
        "anchors": ["Bộ lập lịch CPU", "Thuật toán xoay vòng", "Thời gian chờ trung bình", "Chuyển ngữ cảnh"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_vi_single_200_b",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Bài 2: Quản trị chuỗi cung ứng nông sản hiện đại",
        "paragraphs": [
            "Chuỗi cung ứng nông sản liên kết nông dân, hợp tác xã, đơn vị chế biến và hệ thống phân phối bán lẻ.",
            "Truy xuất nguồn gốc điện tử cho phép người tiêu dùng kiểm chứng vùng trồng và nhật ký chăm sóc sản phẩm.",
            "Bảo quản lạnh sau thu hoạch giúp giảm tỷ lệ tổn thất khối lượng và giữ ổn định giá trị dinh dưỡng.",
            "Hợp đồng bao tiêu dài hạn hạn chế rủi ro biến động giá thị trường cho cả nông hộ lẫn doanh nghiệp xuất khẩu.",
        ],
        "anchors": ["Chuỗi cung ứng nông sản", "Truy xuất nguồn gốc", "Bảo quản lạnh sau thu hoạch", "Hợp đồng bao tiêu"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_vi_single_300",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 300,
        "content_type": "single_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Bài 3: An toàn thông tin và xác thực đa nhân tố",
        "paragraphs": [
            "Xác thực đa nhân tố yêu cầu người dùng cung cấp ít nhất hai bằng chứng độc lập trước khi truy cập hệ thống.",
            "Mã hóa đầu cuối bảo vệ nội dung thông điệp trên đường truyền khỏi nguy cơ nghe lén và sửa đổi trái phép.",
            "Nguyên tắc đặc quyền tối thiểu giới hạn quyền truy cập của mỗi tài khoản trong đúng phạm vi công việc được giao.",
            "Ghi nhật ký kiểm toán không thể chỉnh sửa hỗ trợ phát hiện sớm hành vi xâm nhập và điều tra sự cố bảo mật.",
        ],
        "anchors": ["Xác thực đa nhân tố", "Mã hóa đầu cuối", "Nguyên tắc đặc quyền tối thiểu", "Ghi nhật ký kiểm toán"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_vi_multi_300",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 300,
        "content_type": "multi_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Bài 4: So sánh kiến trúc nguyên khối và vi dịch vụ",
        "columns": [
            [
                "Cột một: Kiến trúc nguyên khối.",
                "Ứng dụng nguyên khối đóng gói toàn bộ giao diện, nghiệp vụ và truy cập dữ liệu trong một tiến trình duy nhất.",
                "Mô hình này đơn giản khi kiểm thử cục bộ nhưng khó mở rộng độc lập từng phân hệ tải cao.",
            ],
            [
                "Cột hai: Kiến trúc vi dịch vụ.",
                "Hệ thống vi dịch vụ tách nghiệp vụ thành các dịch vụ nhỏ giao tiếp qua giao thức mạng chuẩn hóa.",
                "Mỗi dịch vụ có thể triển khai riêng biệt nhưng đòi hỏi giám sát phân tán và quản lý độ trễ mạng.",
            ],
        ],
        "anchors": ["Cột một: Kiến trúc nguyên khối", "Ứng dụng nguyên khối", "Cột hai: Kiến trúc vi dịch vụ", "Hệ thống vi dịch vụ"],
        "rich_targets": [],
    },
    # --- 4 Clear EN prose >=200 DPI (3 single_col + 1 multi_col) ---
    {
        "page_id": "fh_en_single_200_a",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Lecture 1: Principles of Software Modularity",
        "paragraphs": [
            "High cohesion keeps closely related responsibilities grouped within a single maintainable software module.",
            "Low coupling minimizes hidden dependencies across modules so internal changes rarely break external callers.",
            "Clear interface contracts allow engineering teams to test individual components independently before integration.",
            "Automated regression suites guard core invariants whenever requirements evolve over successive release cycles.",
        ],
        "anchors": ["High cohesion keeps", "Low coupling minimizes", "Clear interface contracts", "Automated regression suites"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_en_single_200_b",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Lecture 2: Renewable Energy Grid Integration",
        "paragraphs": [
            "Solar and wind generators exhibit variable power output driven by diurnal irradiance and seasonal weather patterns.",
            "Grid-scale battery storage smooths rapid supply fluctuations and provides fast frequency stabilization services.",
            "Smart inverters regulate reactive power flow to maintain voltage profiles within permissible distribution limits.",
            "Demand response programs shift flexible industrial loads toward hours with abundant low-cost clean generation.",
        ],
        "anchors": ["Solar and wind generators", "Grid-scale battery storage", "Smart inverters regulate", "Demand response programs"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_en_single_300",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "single_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Lecture 3: Cryptographic Hash Functions in Practice",
        "paragraphs": [
            "A cryptographic hash function maps arbitrary binary messages onto fixed-length digests deterministically.",
            "Collision resistance ensures that finding two distinct inputs sharing identical output digests remains infeasible.",
            "Preimage resistance prevents attackers from reconstructing original payloads solely from published digest values.",
            "Content-addressed storage relies on secure digests to verify stored files against silent corruption or tampering.",
        ],
        "anchors": ["A cryptographic hash function", "Collision resistance ensures", "Preimage resistance prevents", "Content-addressed storage"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_en_multi_300",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "multi_col",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Lecture 4: Symmetric and Asymmetric Encryption",
        "columns": [
            [
                "Column One: Symmetric Ciphers.",
                "Symmetric encryption uses one shared secret key for both encrypting plaintext and decrypting ciphertext.",
                "Hardware acceleration enables high throughput suitable for bulk file and network stream protection.",
            ],
            [
                "Column Two: Asymmetric Ciphers.",
                "Public-key cryptography pairs a public encryption key with a private key held strictly by the owner.",
                "Digital signatures authenticate message origin and preserve integrity across untrusted communication links.",
            ],
        ],
        "anchors": ["Column One: Symmetric Ciphers", "Symmetric encryption uses", "Column Two: Asymmetric Ciphers", "Digital signatures authenticate"],
        "rich_targets": [],
    },
    # --- 2 Blurred HIGH-DPI (200 DPI!) scans — isolating blur from low-DPI (P1-01) ---
    {
        "page_id": "fh_vi_blur_200",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": True,
        "blur_radius": 2.2,
        "title": "Bản quét 200 DPI bị mất nét quang học tiếng Việt",
        "paragraphs": [
            "Trang tài liệu được quét ở mức hai trăm điểm ảnh mỗi inch nhưng ống kính mất nét làm nhòe biên chữ.",
            "Bộ kiểm định hình ảnh phải phát hiện độ mờ cạnh chữ dù độ phân giải danh nghĩa đạt chuẩn và chuyển sang kiểm duyệt.",
        ],
        "anchors": ["Trang tài liệu được quét", "Bộ kiểm định hình ảnh"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_en_blur_200",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 200,
        "content_type": "single_col",
        "degraded": True,
        "blur_radius": 2.2,
        "title": "Out-of-Focus 200 DPI Blurred Scan English Sample",
        "paragraphs": [
            "High nominal scan resolution cannot compensate for optical defocus that blurs character edges across lines.",
            "Visual sharpness diagnostics must quarantine blurred high-resolution scans before indexing into the evidence store.",
        ],
        "anchors": ["High nominal scan resolution", "Visual sharpness diagnostics"],
        "rich_targets": [],
    },
    # --- 2 Low-DPI 150 DPI scans (1 VI + 1 EN) ---
    {
        "page_id": "fh_vi_lowdpi_150",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 150,
        "content_type": "single_col",
        "degraded": True,
        "blur_radius": 0.0,
        "title": "Bản sao chụp 150 DPI độ phân giải thấp",
        "paragraphs": [
            "Ảnh quét độ phân giải thấp thường làm biến dạng dấu phụ tiếng Việt và gây sai lệch thuật ngữ chuyên ngành.",
            "Hệ thống phải tự động cách ly các trang dưới ngưỡng phân giải tối thiểu để giảng viên xác nhận.",
        ],
        "anchors": ["Ảnh quét độ phân giải thấp", "Hệ thống phải tự động cách ly"],
        "rich_targets": [],
    },
    {
        "page_id": "fh_en_lowdpi_150",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 150,
        "content_type": "single_col",
        "degraded": True,
        "blur_radius": 0.0,
        "title": "Low Resolution 150 DPI Archive Scan",
        "paragraphs": [
            "Low resolution archival scans degrade fine typography and introduce subtle recognition errors in technical terms.",
            "The ingestion gate must block low-DPI pages from automatic indexing until a lecturer reviews the transcript.",
        ],
        "anchors": ["Low resolution archival scans", "The ingestion gate must block"],
        "rich_targets": [],
    },
    # --- 4 Rich-content scans (tables, formulas, code — 2 VI + 2 EN) ---
    {
        "page_id": "fh_vi_table_300",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 300,
        "content_type": "tables",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Bảng so sánh các thuật toán sắp xếp phổ biến",
        "paragraphs": ["Bảng tóm tắt độ phức tạp thời gian và tính ổn định của ba thuật toán sắp xếp."],
        "table_rows": [
            ["Thuật toán", "Trung bình", "Xấu nhất", "Ổn định"],
            ["Merge Sort", "O(n log n)", "O(n log n)", "Có"],
            ["Quick Sort", "O(n log n)", "O(n^2)", "Không"],
            ["Heap Sort", "O(n log n)", "O(n log n)", "Không"],
        ],
        "anchors": ["Thuật toán", "Merge Sort", "Quick Sort", "Heap Sort"],
        "rich_targets": ["Merge Sort", "Quick Sort", "Heap Sort", "O(n log n)", "O(n^2)"],
    },
    {
        "page_id": "fh_vi_formula_200",
        "split": "final_untouched_holdout",
        "language": "vi",
        "dpi": 200,
        "content_type": "formulas",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Công thức đánh giá hiệu năng hệ thống phân tán",
        "paragraphs": ["Định luật Amdahl và công thức Little mô tả giới hạn tăng tốc và hàng đợi."],
        "formulas": [
            "S(N) = 1 / ((1 - p) + p / N)",
            "L = lambda * W",
            "U = lambda / mu, lambda < mu",
        ],
        "anchors": ["Định luật Amdahl", "S(N)", "L = lambda"],
        "rich_targets": ["S(N) = 1 / ((1 - p) + p / N)", "L = lambda * W", "U = lambda / mu, lambda < mu"],
    },
    {
        "page_id": "fh_en_table_300",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "tables",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "CPU Cache Write Policy Comparison",
        "paragraphs": ["Hardware caches trade bus traffic against memory consistency complexity."],
        "table_rows": [
            ["Policy", "Memory Update", "Dirty Bit"],
            ["Write-Through", "Immediate", "Not Needed"],
            ["Write-Back", "On Eviction", "Required"],
        ],
        "anchors": ["CPU Cache Write Policy", "Write-Through", "Write-Back"],
        "rich_targets": ["Write-Through", "Immediate", "Write-Back", "On Eviction", "Required"],
    },
    {
        "page_id": "fh_en_code_300",
        "split": "final_untouched_holdout",
        "language": "en",
        "dpi": 300,
        "content_type": "code",
        "degraded": False,
        "blur_radius": 0.0,
        "title": "Iterative Binary Search Implementation",
        "paragraphs": ["The following Python function locates a target integer inside a sorted list."],
        "code_lines": [
            "def binary_search(nums: list[int], target: int) -> int:",
            "    lo, hi = 0, len(nums) - 1",
            "    while lo <= hi:",
            "        mid = (lo + hi) // 2",
            "        if nums[mid] == target:",
            "            return mid",
            "        lo, hi = (mid + 1, hi) if nums[mid] < target else (lo, mid - 1)",
            "    return -1",
        ],
        "anchors": ["def binary_search", "while lo <= hi:", "return -1"],
        "rich_targets": ["def binary_search(nums: list[int], target: int) -> int:", "mid = (lo + hi) // 2", "return -1"],
    },
]


FINAL_KNOWLEDGE_SPECS: list[dict[str, Any]] = [
    {
        "doc_id": "fh_kn_qa_vi",
        "split": "final_untouched_holdout",
        "format": "pdf",
        "language": "vi",
        "domain": "Software Testing & Quality Assurance (VI)",
        "pdf_sections": [
            (
                "1. Khái niệm và phân loại kiểm thử phần mềm",
                [
                    "Kiểm thử đơn vị được định nghĩa là kỹ thuật xác minh hành vi đúng đắn của từng hàm hoặc mô-đun độc lập.",
                    "Điều kiện để kiểm thử đơn vị đáng tin cậy là môi trường chạy phải cô lập và có thể lặp lại xác định.",
                    "Phân loại mức độ kiểm thử gồm kiểm thử đơn vị, kiểm thử tích hợp, kiểm thử hệ thống và kiểm thử chấp nhận.",
                    "So sánh với kiểm thử hộp đen, kiểm thử hộp trắng khai thác trực tiếp cấu trúc nhánh bên trong mã nguồn.",
                ],
            ),
            (
                "2. Quy trình kiểm thử hồi quy và công thức bao phủ",
                [
                    "Bước 1: Xác định tập các ca kiểm thử chịu ảnh hưởng bởi thay đổi mã nguồn vừa thực hiện.",
                    "Bước 2: Thực thi tự động toàn bộ bộ hồi quy trong môi trường tích hợp liên tục sạch.",
                    "Bước 3: Phân tích mọi lỗi mới phát sinh và đối chiếu với nhật ký thay đổi phiên bản.",
                    "Độ bao phủ nhánh được tính bằng công thức C_branch = (B_exec / B_total) * 100%.",
                    "Nguyên nhân chính dẫn đến lỗi hồi quy là sự phụ thuộc ẩn giữa các mô-đun dùng chung trạng thái.",
                    "Hạn chế của kiểm thử tự động là không thể chứng minh hoàn toàn sự vắng mặt của mọi khiếm khuyết.",
                    "Ngoại lệ: đối với lỗi giao diện thị giác tinh vi, đánh giá thủ công của con người vẫn là cần thiết.",
                    "Ví dụ: chạy bộ kiểm thử API sau khi nâng cấp thư viện mã hóa để bảo đảm không hỏng xác thực.",
                ],
            ),
        ],
        "reference_units": [
            {"id": "fh_qa_01", "facet": "DEFINITION", "keywords": ["kiểm thử đơn vị", "hành vi đúng đắn", "độc lập"]},
            {"id": "fh_qa_02", "facet": "CONDITION", "keywords": ["điều kiện", "cô lập", "lặp lại"]},
            {"id": "fh_qa_03", "facet": "CLASSIFICATION", "keywords": ["phân loại", "tích hợp", "chấp nhận"]},
            {"id": "fh_qa_04", "facet": "COMPARISON", "keywords": ["so sánh", "hộp đen", "hộp trắng"]},
            {"id": "fh_qa_05", "facet": "PROCEDURE", "keywords": ["bước 1", "ca kiểm thử", "thay đổi mã nguồn"]},
            {"id": "fh_qa_06", "facet": "PROCEDURE", "keywords": ["bước 2", "hồi quy", "tích hợp liên tục"]},
            {"id": "fh_qa_07", "facet": "PROCEDURE", "keywords": ["bước 3", "lỗi mới", "nhật ký thay đổi"]},
            {"id": "fh_qa_08", "facet": "FORMULA", "keywords": ["c_branch = (b_exec / b_total)"]},
            {"id": "fh_qa_09", "facet": "CAUSE_EFFECT", "keywords": ["nguyên nhân", "lỗi hồi quy", "phụ thuộc ẩn"]},
            {"id": "fh_qa_10", "facet": "LIMITATION", "keywords": ["hạn chế", "vắng mặt", "khiếm khuyết"]},
            {"id": "fh_qa_11", "facet": "EXCEPTION", "keywords": ["ngoại lệ", "giao diện thị giác", "thủ công"]},
            {"id": "fh_qa_12", "facet": "EXAMPLE", "keywords": ["ví dụ", "kiểm thử api", "thư viện mã hóa"]},
        ],
    },
    {
        "doc_id": "fh_kn_osfs_en",
        "split": "final_untouched_holdout",
        "format": "txt",
        "language": "en",
        "domain": "Operating Systems File Systems & Storage (EN)",
        "content": (
            "CHAPTER 1: FILE SYSTEMS AND CRASH CONSISTENCY\n\n"
            "An inode is defined as a persistent metadata structure storing file ownership, permissions, timestamps, and block pointers.\n"
            "Condition: a hard link can reference a target inode only when both directory entries reside inside the same file system volume.\n"
            "Compared to contiguous allocation, indexed allocation avoids external fragmentation at the cost of extra metadata block lookups.\n"
            "Storage allocation strategies are classified into contiguous allocation, linked allocation, and indexed allocation.\n\n"
            "Write-ahead journaling procedure:\n"
            "1. Write metadata updates and transaction checksum into the sequential journal area on disk.\n"
            "2. Flush a journal commit block once all metadata records reach durable non-volatile storage.\n"
            "3. Checkpoint the committed metadata updates into their final home locations in the file system.\n\n"
            "Effective disk access time follows the formula T_eff = h * T_cache + (1 - h) * T_disk.\n"
            "Power failure mid-update causes structural metadata inconsistency unless journaling or copy-on-write is enforced.\n"
            "Limitation: metadata-only journaling protects file system structure but does not guarantee newly written file data blocks are flushed first.\n"
            "Exception: read-only mounted snapshots require no journal replay because their storage blocks never mutate.\n"
            "For example, PostgreSQL combines its own write-ahead log with fsync calls to survive sudden host crashes.\n"
        ),
        "reference_units": [
            {"id": "fh_os_01", "facet": "DEFINITION", "keywords": ["inode", "metadata structure", "block pointers"]},
            {"id": "fh_os_02", "facet": "CONDITION", "keywords": ["condition", "hard link", "same file system"]},
            {"id": "fh_os_03", "facet": "COMPARISON", "keywords": ["compared to contiguous", "indexed allocation", "fragmentation"]},
            {"id": "fh_os_04", "facet": "CLASSIFICATION", "keywords": ["classified into", "contiguous", "linked"]},
            {"id": "fh_os_05", "facet": "PROCEDURE", "keywords": ["metadata updates", "journal area"]},
            {"id": "fh_os_06", "facet": "PROCEDURE", "keywords": ["journal commit block", "non-volatile"]},
            {"id": "fh_os_07", "facet": "PROCEDURE", "keywords": ["checkpoint", "final home locations"]},
            {"id": "fh_os_08", "facet": "FORMULA", "keywords": ["t_eff = h * t_cache"]},
            {"id": "fh_os_09", "facet": "CAUSE_EFFECT", "keywords": ["power failure", "causes", "inconsistency"]},
            {"id": "fh_os_10", "facet": "LIMITATION", "keywords": ["limitation", "metadata-only journaling", "data blocks"]},
            {"id": "fh_os_11", "facet": "EXCEPTION", "keywords": ["exception", "read-only mounted snapshots", "journal replay"]},
            {"id": "fh_os_12", "facet": "EXAMPLE", "keywords": ["for example", "postgresql", "fsync"]},
        ],
    },
]


def _rasterize_with_optional_blur(vec_bytes: bytes, *, dpi: int, degraded: bool, blur_radius: float) -> bytes:
    if blur_radius > 0.0:
        from PIL import ImageFilter
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(vec_bytes)
        try:
            pil = pdf[0].render(scale=float(dpi) / 72.0).to_pil().convert("RGB")
        finally:
            pdf.close()
        pil = pil.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        out = io.BytesIO()
        pil.save(out, format="PDF", resolution=float(dpi))
        return out.getvalue()
    return base_bm.rasterize_pdf_to_scan_only_pdf(vec_bytes, dpi=dpi, degraded=degraded)


def register_final_holdout(ds_dir: Path) -> dict[str, Any]:
    ocr_dir = ds_dir / "ocr_scans"
    kn_dir = ds_dir / "knowledge_docs"
    ocr_dir.mkdir(parents=True, exist_ok=True)
    kn_dir.mkdir(parents=True, exist_ok=True)

    ocr_records = []
    for spec in FINAL_OCR_SPECS:
        vec = base_bm.render_spec_to_vector_pdf_bytes(spec)
        scan = _rasterize_with_optional_blur(
            vec,
            dpi=int(spec["dpi"]),
            degraded=bool(spec["degraded"]),
            blur_radius=float(spec.get("blur_radius") or 0.0),
        )
        pdf_path = ocr_dir / f"{spec['page_id']}.pdf"
        pdf_path.write_bytes(scan)
        ref_txt = base_bm._build_reference_transcript(spec)
        ref_path = ocr_dir / f"{spec['page_id']}.ref.txt"
        ref_path.write_text(ref_txt, encoding="utf-8")
        ocr_records.append({
            "page_id": spec["page_id"],
            "split": spec["split"],
            "language": spec["language"],
            "dpi": spec["dpi"],
            "content_type": spec["content_type"],
            "degraded": spec["degraded"],
            "blur_radius": spec.get("blur_radius", 0.0),
            "pdf_file": f"ocr_scans/{spec['page_id']}.pdf",
            "pdf_sha256": hashlib.sha256(scan).hexdigest(),
            "ref_file": f"ocr_scans/{spec['page_id']}.ref.txt",
            "ref_sha256": hashlib.sha256(ref_txt.encode("utf-8")).hexdigest(),
            "reference_text": ref_txt,
            "anchors": spec["anchors"],
            "rich_targets": spec["rich_targets"],
        })

    # 3 native/mixed PDFs for good_text_layer_reocr_rate check
    from pypdf import PdfReader, PdfWriter

    native_spec = FINAL_OCR_SPECS[0]
    native_vec = base_bm.render_spec_to_vector_pdf_bytes(native_spec)
    native_path = ocr_dir / "fh_native_good_vi.pdf"
    native_path.write_bytes(native_vec)

    def _build_mixed(p1_bytes: bytes, p2_bytes: bytes, out_p: Path) -> str:
        w = PdfWriter()
        w.add_page(PdfReader(io.BytesIO(p1_bytes)).pages[0])
        w.add_page(PdfReader(io.BytesIO(p2_bytes)).pages[0])
        b = io.BytesIO()
        w.write(b)
        raw = b.getvalue()
        out_p.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    mixed_prose_p = ocr_dir / "fh_mixed_prose.pdf"
    mixed_formula_p = ocr_dir / "fh_mixed_formula.pdf"
    mixed_prose_sha = _build_mixed(native_vec, (ocr_dir / "fh_en_single_200_a.pdf").read_bytes(), mixed_prose_p)
    mixed_formula_sha = _build_mixed(native_vec, (ocr_dir / "fh_vi_formula_200.pdf").read_bytes(), mixed_formula_p)

    kn_records = []
    for spec in FINAL_KNOWLEDGE_SPECS:
        ext = spec["format"]
        fname = f"{spec['doc_id']}.{ext}"
        out_p = kn_dir / fname
        if ext == "pdf":
            base_bm._render_knowledge_pdf(spec, out_p)
        else:
            out_p.write_text(spec["content"], encoding="utf-8")
        kn_records.append({
            "doc_id": spec["doc_id"],
            "split": spec["split"],
            "format": ext,
            "language": spec["language"],
            "domain": spec["domain"],
            "file": f"knowledge_docs/{fname}",
            "file_sha256": hashlib.sha256(out_p.read_bytes()).hexdigest(),
            "reference_units": spec["reference_units"],
        })

    manifest = {
        "schema_version": "1.0.0",
        "purpose": "G02 Run 2 Pre-Registered Untouched Final Confirmation Holdout (Engineering Reference Set, NOT CTU expert gold)",
        "registered_utc": datetime.now(timezone.utc).isoformat(),
        "ocr_summary": {
            "total_pages": len(ocr_records),
            "vi_pages": sum(1 for r in ocr_records if r["language"] == "vi"),
            "en_pages": sum(1 for r in ocr_records if r["language"] == "en"),
            "clear_200plus_prose_pages": sum(1 for r in ocr_records if not r["degraded"] and r["content_type"] in ("single_col", "multi_col")),
            "blurred_high_dpi_200_pages": sum(1 for r in ocr_records if r["blur_radius"] > 0.0),
            "low_dpi_150_pages": sum(1 for r in ocr_records if r["dpi"] == 150),
            "rich_content_pages": sum(1 for r in ocr_records if r["content_type"] in ("tables", "formulas", "code")),
        },
        "native_and_mixed_pdfs": {
            "fh_native_good_vi": {"file": "ocr_scans/fh_native_good_vi.pdf", "sha256": hashlib.sha256(native_vec).hexdigest()},
            "fh_mixed_prose": {"file": "ocr_scans/fh_mixed_prose.pdf", "sha256": mixed_prose_sha},
            "fh_mixed_formula": {"file": "ocr_scans/fh_mixed_formula.pdf", "sha256": mixed_formula_sha},
        },
        "ocr_pages": ocr_records,
        "knowledge_summary": {
            "total_docs": len(kn_records),
            "total_reference_units": sum(len(r["reference_units"]) for r in kn_records),
            "formats": [r["format"] for r in kn_records],
            "dataset_label": "Engineering Reference Set (NOT CTU expert gold dataset)",
        },
        "knowledge_docs": kn_records,
    }
    (ds_dir / "final_holdout_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    all_hashes = {}
    for f in sorted(ds_dir.rglob("*")):
        if f.is_file() and f.name != "final_holdout_files_sha256.json":
            rel = f.relative_to(ds_dir).as_posix()
            all_hashes[rel] = {"size_bytes": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    (ds_dir / "final_holdout_files_sha256.json").write_text(json.dumps(all_hashes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def evaluate_final_holdout(ds_dir: Path, out_dir: Path, docling_url: str) -> dict[str, Any]:
    from modules.documents.ingest.canonical import build_canonical_document
    from modules.documents.ingest.models import ParseContext
    from modules.documents.ingest.parsers.pdf import PdfParser
    from modules.documents.ingest.parsers.text import TextParser
    from modules.documents.ingest.quality import assess_ocr_page_usability
    from modules.knowledge.extractor import OfficialCLO, build_global_knowledge_map
    from modules.ocr.docling_engine import ocr_pdf_pages_with_metadata

    manifest = json.loads((ds_dir / "final_holdout_manifest.json").read_text(encoding="utf-8"))
    frozen_hashes = json.loads((ds_dir / "final_holdout_files_sha256.json").read_text(encoding="utf-8"))

    # Fail-closed check: verify every frozen input file byte-for-byte before evaluating!
    for rel, meta in frozen_hashes.items():
        p = ds_dir / rel
        actual_sha = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual_sha == meta["sha256"], f"Frozen dataset file mutated: {rel}"

    # 1. Good native text layer re-OCR check
    reocr_calls: dict[str, list[int]] = {}
    for label, meta in manifest["native_and_mixed_pdfs"].items():
        pth = ds_dir / meta["file"]
        called: list[int] = []

        def _spy(path_arg: Path, page_nums: list[int], _ctx: ParseContext) -> dict[int, dict[str, Any]]:
            called.extend(page_nums)
            return ocr_pdf_pages_with_metadata(str(path_arg), page_nums, docling_url=docling_url)

        PdfParser(ocr_page_extractor=_spy).parse(
            pth,
            ParseContext(document_id=f"doc_{label}", source_file_name=pth.name, source_uri=str(pth), mime_type="application/pdf", document_type="pdf"),
        )
        reocr_calls[label] = called

    good_total = len(manifest["native_and_mixed_pdfs"])
    good_reocrd = sum(1 for lbl in reocr_calls if 1 in reocr_calls[lbl])
    reocr_rate = round(good_reocrd / max(good_total, 1), 4)

    # 2. Evaluate all 16 brand-new untouched OCR pages with FULL raw transcripts & structured JSON
    ocr_rows = []
    for rec in manifest["ocr_pages"]:
        pdf_path = ds_dir / rec["pdf_file"]
        pdf_bytes = pdf_path.read_bytes()
        input_sha = hashlib.sha256(pdf_bytes).hexdigest()
        assert input_sha == rec["pdf_sha256"]

        t0 = time.perf_counter()
        ocr_map = ocr_pdf_pages_with_metadata(str(pdf_path), [1], docling_url=docling_url)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        page_res = ocr_map.get(1) or {}
        raw_text = str(page_res.get("text") or "")
        structured_blocks = list(page_res.get("structured_blocks") or [])
        diagnostics = dict(page_res.get("diagnostics") or {})
        assessment = assess_ocr_page_usability(
            text=raw_text,
            structured_blocks=structured_blocks,
            diagnostics=diagnostics,
            raw_pdf_bytes=pdf_bytes,
        )
        cer, wer = base_bm.compute_cer_wer(rec["reference_text"], raw_text)
        ord_ok, ord_ratio = base_bm.check_reading_order(rec["anchors"], raw_text)
        rich_ok, rich_hits, rich_tot = base_bm.check_exact_rich_targets(rec["rich_targets"], raw_text)
        is_rich = rec["content_type"] in ("tables", "formulas", "code")
        rich_leak = bool(is_rich and assessment["auto_usable"] and not rich_ok)

        ocr_rows.append({
            "page_id": rec["page_id"],
            "language": rec["language"],
            "dpi": rec["dpi"],
            "content_type": rec["content_type"],
            "degraded": rec["degraded"],
            "blur_radius": rec.get("blur_radius", 0.0),
            "input_pdf_sha256": input_sha,
            "reference_text_sha256": rec["ref_sha256"],
            "ocr_profile": {
                "engine": diagnostics.get("engine"),
                "ocr_preset": diagnostics.get("ocr_preset"),
                "ocr_langs": diagnostics.get("ocr_langs"),
                "images_scale": diagnostics.get("images_scale"),
            },
            "elapsed_ms": elapsed_ms,
            "raw_ocr_text": raw_text,
            "raw_ocr_text_sha256": hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
            "reference_text": rec["reference_text"],
            "structured_blocks": structured_blocks,
            "diagnostics": diagnostics,
            "usability_assessment": assessment,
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
            "rich_corrupted_leak": rich_leak,
        })

    auto_prose = [r for r in ocr_rows if r["auto_usable"] and r["content_type"] in ("single_col", "multi_col")]
    clear_200 = [r for r in ocr_rows if not r["degraded"] and r["dpi"] >= 200 and r["content_type"] in ("single_col", "multi_col")]
    clear_200_auto = [r for r in clear_200 if r["auto_usable"]]
    blurred_high_dpi = [r for r in ocr_rows if r["blur_radius"] > 0.0]
    low_dpi_rows = [r for r in ocr_rows if r["dpi"] == 150]
    rich_rows = [r for r in ocr_rows if r["content_type"] in ("tables", "formulas", "code")]
    rich_leaks = [r for r in ocr_rows if r["rich_corrupted_leak"]]

    ocr_summary = {
        "total_pages": len(ocr_rows),
        "auto_usable_pages": sum(1 for r in ocr_rows if r["auto_usable"]),
        "quarantined_pages": sum(1 for r in ocr_rows if not r["auto_usable"]),
        "clear_200dpi_prose_total": len(clear_200),
        "clear_200dpi_prose_auto_usable": len(clear_200_auto),
        "clear_200dpi_prose_auto_usable_coverage": round(len(clear_200_auto) / max(len(clear_200), 1), 4),
        "clear_200dpi_prose_coverage_wilson95": base_bm.wilson_ci_95(len(clear_200_auto), len(clear_200)),
        "blurred_high_dpi_200_total": len(blurred_high_dpi),
        "blurred_high_dpi_200_quarantined": sum(1 for r in blurred_high_dpi if not r["auto_usable"]),
        "low_dpi_150_total": len(low_dpi_rows),
        "low_dpi_150_quarantined": sum(1 for r in low_dpi_rows if not r["auto_usable"]),
        "auto_usable_prose_count": len(auto_prose),
        "auto_usable_prose_mean_cer": round(sum(r["cer"] for r in auto_prose) / max(len(auto_prose), 1), 4) if auto_prose else None,
        "auto_usable_prose_max_cer": round(max(r["cer"] for r in auto_prose), 4) if auto_prose else None,
        "auto_usable_prose_mean_wer": round(sum(r["wer"] for r in auto_prose) / max(len(auto_prose), 1), 4) if auto_prose else None,
        "auto_usable_prose_max_wer": round(max(r["wer"] for r in auto_prose), 4) if auto_prose else None,
        "auto_usable_prose_vi_mean_cer": round(sum(r["cer"] for r in auto_prose if r["language"] == "vi") / max(sum(1 for r in auto_prose if r["language"] == "vi"), 1), 4) if any(r["language"] == "vi" for r in auto_prose) else None,
        "auto_usable_prose_en_mean_cer": round(sum(r["cer"] for r in auto_prose if r["language"] == "en") / max(sum(1 for r in auto_prose if r["language"] == "en"), 1), 4) if any(r["language"] == "en" for r in auto_prose) else None,
        "rich_content_total": len(rich_rows),
        "rich_content_corrupted_leaks": len(rich_leaks),
        "rich_content_corrupted_leak_rate": round(len(rich_leaks) / max(len(rich_rows), 1), 4),
        "reading_order_exact_on_auto_prose": sum(1 for r in auto_prose if r["reading_order_exact"]),
        "total_elapsed_ms": round(sum(r["elapsed_ms"] for r in ocr_rows), 2),
    }

    # 3. Evaluate 2 brand-new untouched Knowledge holdout docs with FULL raw KU + unmatched analysis
    kn_rows = []
    sample_clos = [
        OfficialCLO(clo_id="clo_fh_1", clo_code="CLO1", description="Trình bày khái niệm, quy trình, công thức và điều kiện kiểm thử / hệ thống tệp", keywords=["kiểm thử", "hồi quy", "inode", "journaling", "allocation"]),
    ]
    for rec in manifest["knowledge_docs"]:
        ev = base_bm.evaluate_knowledge_doc(ds_dir, rec)
        # Also extract raw KUs + exact span substring proof + unmatched breakdown
        pth = ds_dir / rec["file"]
        fmt = rec["format"]
        parser = PdfParser() if fmt == "pdf" else TextParser()
        mime = "application/pdf" if fmt == "pdf" else "text/plain"
        parsed = parser.parse(pth, ParseContext(document_id=rec["doc_id"], source_file_name=pth.name, source_uri=str(pth), mime_type=mime, document_type=fmt))
        can = build_canonical_document(parsed, document_version_id=f"dver_{rec['doc_id']}")
        km = build_global_knowledge_map(can, official_clos=sample_clos)
        span_map = can.span_map()
        block_map = {b.block_id: b for b in can.blocks}
        matched_ids = {m["ku_id"] for m in ev["matched_units"]}
        seen_stmts: set[str] = set()
        raw_kus = []
        unmatched_details = []
        dup_count = 0
        sub_ok = 0
        sub_tot = 0
        for ku in km.knowledge_units:
            sk = " ".join(ku.atomic_facts).strip().lower()
            is_dup = sk in seen_stmts
            if is_dup:
                dup_count += 1
            seen_stmts.add(sk)
            sp_list = []
            for sid in ku.source_span_ids:
                sub_tot += 1
                sp = span_map[sid]
                blk = block_map.get(sp.block_id)
                h_ok = (sp.content_hash == hashlib.sha256(sp.exact_text.encode("utf-8")).hexdigest())
                in_blk = bool(blk and sp.exact_text.strip() in blk.content)
                if h_ok and in_blk and sp.evidence_eligible:
                    sub_ok += 1
                sp_list.append({"span_id": sid, "char_start": sp.char_start, "char_end": sp.char_end, "content_hash": sp.content_hash, "hash_ok": h_ok, "substring_ok": in_blk})
            ku_entry = {
                "knowledge_unit_id": ku.knowledge_unit_id,
                "knowledge_type": ku.knowledge_type,
                "concept": ku.concept,
                "atomic_facts": ku.atomic_facts,
                "matched_to_reference": ku.knowledge_unit_id in matched_ids,
                "is_duplicate_statement": is_dup,
                "source_spans": sp_list,
                "associated_clos": [{"code": p.official_clo_code, "role": p.role, "approved": p.approved_by_lecturer} for p in ku.associated_clos],
            }
            raw_kus.append(ku_entry)
            if ku.knowledge_unit_id not in matched_ids:
                unmatched_details.append({
                    "knowledge_unit_id": ku.knowledge_unit_id,
                    "knowledge_type": ku.knowledge_type,
                    "statement": " ".join(ku.atomic_facts)[:220],
                    "category": "DUPLICATE_STATEMENT" if is_dup else "SUPPLEMENTAL_GROUNDED_FACT_OR_DUAL_FACET_SPLIT",
                    "grounded_in_source": all(s["hash_ok"] and s["substring_ok"] for s in sp_list),
                })
        ev["file_sha256"] = rec["file_sha256"]
        ev["duplicate_statement_count"] = dup_count
        ev["span_substring_and_hash_ok"] = sub_ok
        ev["span_substring_and_hash_total"] = sub_tot
        ev["unmatched_ku_details"] = unmatched_details
        ev["raw_knowledge_units"] = raw_kus
        kn_rows.append(ev)

    tot_ref = sum(r["reference_unit_count"] for r in kn_rows)
    tot_hit = sum(r["matched_reference_count"] for r in kn_rows)
    tot_sp_ok = sum(r["span_substring_and_hash_ok"] for r in kn_rows)
    tot_sp = sum(r["span_substring_and_hash_total"] for r in kn_rows)
    tot_clo_viol = sum(r["ai_official_clo_violations"] for r in kn_rows)
    kn_summary = {
        "docs": len(kn_rows),
        "dataset_label": "Engineering Reference Set (NOT CTU expert gold dataset)",
        "reference_units_total": tot_ref,
        "matched_units_total": tot_hit,
        "extracted_ku_total": sum(r["extracted_ku_count"] for r in kn_rows),
        "recall": round(tot_hit / max(tot_ref, 1), 4),
        "recall_wilson95": base_bm.wilson_ci_95(tot_hit, tot_ref),
        "span_hash_and_substring_integrity_ok": tot_sp_ok,
        "span_hash_and_substring_integrity_total": tot_sp,
        "span_hash_integrity_ratio": round(tot_sp_ok / max(tot_sp, 1), 4),
        "ai_official_clo_violations": tot_clo_viol,
    }

    checks = {
        "good_text_layer_reocr_rate_max_0.0": {"value": reocr_rate, "limit": 0.0, "passed": reocr_rate <= 0.0},
        "auto_usable_prose_cer_max_0.05": {"value": ocr_summary["auto_usable_prose_mean_cer"], "limit": 0.05, "passed": ocr_summary["auto_usable_prose_mean_cer"] is not None and ocr_summary["auto_usable_prose_mean_cer"] <= 0.05},
        "auto_usable_prose_wer_max_0.12": {"value": ocr_summary["auto_usable_prose_mean_wer"], "limit": 0.12, "passed": ocr_summary["auto_usable_prose_mean_wer"] is not None and ocr_summary["auto_usable_prose_mean_wer"] <= 0.12},
        "auto_usable_rich_content_corrupted_leak_max_0.0": {"value": ocr_summary["rich_content_corrupted_leak_rate"], "limit": 0.0, "passed": ocr_summary["rich_content_corrupted_leak_rate"] <= 0.0},
        "clear_200dpi_prose_min_auto_usable_coverage_0.70": {"value": ocr_summary["clear_200dpi_prose_auto_usable_coverage"], "limit": 0.70, "passed": ocr_summary["clear_200dpi_prose_auto_usable_coverage"] >= 0.70},
        "blurred_high_dpi_200_quarantined_all": {"value": ocr_summary["blurred_high_dpi_200_quarantined"], "limit": ocr_summary["blurred_high_dpi_200_total"], "passed": ocr_summary["blurred_high_dpi_200_quarantined"] == ocr_summary["blurred_high_dpi_200_total"]},
        "knowledge_unit_recall_holdout_min_0.85": {"value": kn_summary["recall"], "limit": 0.85, "passed": kn_summary["recall"] >= 0.85},
        "knowledge_span_hash_integrity_1.0": {"value": kn_summary["span_hash_integrity_ratio"], "limit": 1.0, "passed": kn_summary["span_hash_integrity_ratio"] >= 1.0},
        "ai_auto_insert_official_clo_max_0": {"value": kn_summary["ai_official_clo_violations"], "limit": 0, "passed": kn_summary["ai_official_clo_violations"] == 0},
    }

    report = {
        "mode": "final_untouched_holdout_single_shot",
        "evaluated_utc": datetime.now(timezone.utc).isoformat(),
        "registered_utc": manifest["registered_utc"],
        "docling_url": docling_url,
        "frozen_dataset_hashes_verified": True,
        "native_and_mixed_reocr_check": {
            "reocr_pages_called": reocr_calls,
            "good_text_pages_total": good_total,
            "good_text_pages_reocrd": good_reocrd,
            "good_text_layer_reocr_rate": reocr_rate,
        },
        "ocr_final_holdout_summary": ocr_summary,
        "ocr_final_holdout_per_page": ocr_rows,
        "knowledge_final_holdout_summary": kn_summary,
        "knowledge_final_holdout_per_doc": kn_rows,
        "protocol_threshold_checks": checks,
        "all_checks_passed": all(v["passed"] for v in checks.values()),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "g02_final_untouched_holdout_results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="G02 Run 2 Pre-Registered Untouched Final Confirmation Holdout")
    ap.add_argument("--mode", choices=["register", "evaluate"], required=True)
    ap.add_argument("--dataset-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--docling-url", default=os.environ.get("DOCLING_URL", "http://docling:5001"))
    args = ap.parse_args()

    if args.mode == "register":
        m = register_final_holdout(Path(args.dataset_dir))
        print(json.dumps({"registered": True, "registered_utc": m["registered_utc"], "ocr_summary": m["ocr_summary"], "knowledge_summary": m["knowledge_summary"]}, indent=2, ensure_ascii=False))
        return 0
    if args.mode == "evaluate":
        r = evaluate_final_holdout(Path(args.dataset_dir), Path(args.out_dir), args.docling_url)
        print(json.dumps({
            "all_checks_passed": r["all_checks_passed"],
            "checks": r["protocol_threshold_checks"],
            "ocr_summary": r["ocr_final_holdout_summary"],
            "knowledge_summary": r["knowledge_final_holdout_summary"],
        }, indent=2, ensure_ascii=False))
        return 0 if r["all_checks_passed"] else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
