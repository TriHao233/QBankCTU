# AI ARCHITECTURE · V3.1

[05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](../review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Kiến trúc AI (Dual-LLM + Advanced Hybrid RAG + QQAF 71)

Kiến trúc AI V3 loại bỏ hoàn toàn mô hình "một LLM làm tất cả" (Single-LLM + Top-8 RAG) của AS-IS, thay bằng 5 lớp kiểm chứng liên hoàn:
1. **Lớp 1 — Document & Knowledge Intelligence:** Chuẩn hóa học liệu thành `CanonicalDocument` bất biến và xây dựng `GlobalKnowledgeMap` bao phủ 100% chương/mục (không hardcode CNTT).
2. **Lớp 2 — Hierarchical Hybrid RAG & Bounded CRAG:** Chunking Parent-Child bảo toàn công thức/bảng -> Dense (`BAAI/bge-m3` CPU) + Okapi BM25 -> RRF (`k=60`) -> Reranker -> Parent Expansion -> CRAG nội bộ tối đa 2 vòng -> Cấp nhãn ngắn `E1..En`.
3. **Lớp 3 — Blueprint & Evidence-First Generator (Model A):** CP-SAT lập ma trận khả thi -> Model A (`Qwen3.5-4B` ở Demo / 14B–32B ở Prod) sinh JSON theo 7 schema chuẩn -> Cấm citation giả -> Semantic Dedup -> Cân bằng A/B/C/D.
4. **Lớp 4 — 6-Stage Independent Evaluator (Model B + Deterministic/SymPy):** Cưỡng chế chéo họ (`Model B != Model A`, `Gemma-3-4B-IT` ở Demo) -> Deterministic/SymPy -> Blind Solver cô lập DTO -> Independent CRAG -> Response Check -> Pedagogical QQAF 71 -> Backend Hard Gate.
5. **Lớp 5 — Bounded Corrective Refinement & Mandatory Human Review:** Sửa có mục tiêu tối đa 2 vòng theo 11 remediation actions -> Mọi câu `AI_VERIFIED` bắt buộc qua kiểm duyệt giảng viên với 7 checklist trước khi thành `COMPLETE`.
