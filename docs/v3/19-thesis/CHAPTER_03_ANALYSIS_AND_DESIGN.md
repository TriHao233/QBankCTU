# CHAPTER 03 ANALYSIS AND DESIGN · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# CHƯƠNG 3. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG

## 3.1. Yêu cầu Nghiệp vụ, Tác nhân, Use Case và Quy tắc Nghiệp vụ
Hệ thống định nghĩa 3 vai trò thực thi tách biệt (`Teacher [THAM_GIA]`, `Subject Lead [PHU_TRACH]`, `Admin`), 12 Use Case cốt lõi (`UC-01..UC-12` — Sơ đồ `D09`) và 46 quy tắc nghiệp vụ bất biến (`BR-001..BR-046` trong `docs/v3/01-business/BUSINESS_RULE_CATALOG.md`). Quy tắc trọng yếu nhất gồm: Admin tuyệt đối không sinh hay duyệt câu hỏi (`BR-002`); AI không bao giờ tự duyệt `COMPLETE` (`BR-027`); mọi câu hỏi phải neo vào bằng chứng nguồn có SHA-256 (`BR-011`); và `empirical_difficulty = NULL` khi chưa có dữ liệu thi (`BR-018`).

## 3.2. Kiến trúc Phần mềm & Công nghệ
QBankCTU V3 áp dụng kiến trúc **Modular Monolith kết hợp Hexagonal Ports** (`ADR-001`, Sơ đồ `D01–D08`):
- 9 module nghiệp vụ độc lập trong `backend/modules/` kết nối hạ tầng qua 9 `Protocol` trong `backend/core/interfaces.py`.
- 25 quyết định kiến trúc quan trọng được lập luận kèm ma trận so sánh khách quan trong `docs/v3/17-adr/ADR-001.md..ADR-025.md`.

## 3.3. Thiết kế Cơ sở Dữ liệu Hợp nhất
Hợp nhất mục tiêu về **PostgreSQL 17 + pgvector HNSW (`vector(1024)`)** qua 4 migration additive `0026..0029` (419 cột trong `DATA_DICTIONARY.csv`, Sơ đồ `D32–D38`):
- Giữ nguyên toàn vẹn `0001..0025` và chế độ rollback an toàn cho MongoDB/ChromaDB legacy.
- Bổ sung hàng đợi bền vững `v3_jobs` dùng `SELECT FOR UPDATE SKIP LOCKED`, `idempotency_key` duy nhất và `fencing_token` đơn điệu chống split-brain (Sơ đồ `D47`).

## 3.4. Thiết kế AI Pipeline, Generator, Independent Evaluator & QQAF 71
- **Document & Knowledge (Sơ đồ `D19–D20`):** `CanonicalDocument` (không bịa số trang DOCX/MD/TXT) -> `GlobalKnowledgeMap` bao phủ 100% chương/mục -> Advisory CLO Alignment.
- **Advanced Hybrid RAG (Sơ đồ `D21–D23`):** Parent-Child Chunking -> `BAAI/bge-m3` CPU + Okapi BM25 -> RRF (`k=60`) -> Reranker -> Parent Expansion -> CRAG nội bộ <= 2 vòng -> Server handles `E1..En`.
- **Blueprint & Generator (Sơ đồ `D24–D26`):** CP-SAT tối ưu ma trận -> Evidence-First Model A cho 7 schema chuẩn -> Cấm citation giả -> Semantic Dedup -> Cân bằng vị trí đáp án A/B/C/D.
- **6-Stage Evaluator & QQAF 71 (Sơ đồ `D27–D31`):** Khóa chéo họ `Model B != Model A` -> Deterministic/SymPy -> Blind Solver cô lập DTO -> Independent CRAG -> Response Check -> Pedagogical Model B -> Backend Scoring (`Q = Σ w_g * S_g`, Applicability Matrix, `UNKNOWN != PASS`, `dedup_cluster`, Hard Quality Gate) -> Targeted Refinement <= 2 vòng.

## 3.5. Thiết kế State Machine, Human Review, Exam Assembly & Bảo mật
- **State Machine hai trục (Sơ đồ `D48–D53`):** Tách `QuestionLifecycleStatus` (9 trạng thái) khỏi `BankAvailabilityStatus` (`UNLISTED`/`ACTIVE`/`SUSPENDED`/`ARCHIVED`).
- **Human Review (Sơ đồ `D14`, `D43`):** Optimistic lock + claim độc quyền + 7 checklist mặc định `False` + SoD policy + cấm bỏ qua lỗi Critical.
- **Exam Assembly & Export (Sơ đồ `D17–D18`, `D45–D46`):** Chỉ chọn `COMPLETE`+`ACTIVE`, anti-clueing, snapshot bất biến, Safe Shuffle bảo toàn ánh xạ đáp án và `EXPORT_COMPATIBILITY_MATRIX` chặn chuyển đổi mất ngữ nghĩa chấm.
- **Bảo mật 6 lớp (Sơ đồ `D08`):** Vá trọn bộ 12 lỗ hổng `SEC-01..12` theo OWASP API & LLM Top 10.
