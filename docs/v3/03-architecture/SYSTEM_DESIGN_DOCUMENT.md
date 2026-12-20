# SYSTEM DESIGN DOCUMENT · V3.1

[05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](../review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Tài liệu Thiết kế Hệ thống (SDD)

## 1. Phong cách Kiến trúc: Modular Monolith kết hợp Hexagonal Ports (ADR-001)
QBankCTU V3 kế thừa nền tảng FastAPI + React 18 và tái cấu trúc nội bộ theo **Modular Monolith** với 9 ranh giới module nghiệp vụ rõ ràng, giao tiếp hạ tầng qua 9 `Protocol` trong `backend/core/interfaces.py`:
`DocumentParserPort`, `ObjectStoragePort`, `VectorStorePort`, `EmbeddingProviderPort`, `RerankingProviderPort`, `GeneratorProviderPort`, `EvaluatorProviderPort`, `PersistentJobQueuePort`, `ExamExporterPort`.

## 2. Luồng Dữ liệu Chính (Data Flow)
`Upload (Magic Bytes) -> CanonicalDocument (SHA-256 Spans) -> GlobalKnowledgeMap (100% Sections) + Parent-Child Hybrid Index (BGE-M3 CPU + Okapi BM25) -> CP-SAT Question Blueprint -> Evidence-First Generator (Model A, handles E1..En) -> 6-Stage Independent Evaluator (Model B + Blind Solver + CRAG + QQAF 71) -> Targeted Refinement (<=2 rounds) -> Mandatory Human Review (7 Checklist + SoD) -> Official Question Bank (COMPLETE & ACTIVE) -> Exam Blueprint & Frozen Snapshots -> Safe Shuffled Variants & Export Compatibility Matrix`.

## 3. Chiến lược Xử lý Bất đồng bộ & Tin cậy
- Hàng đợi bền vững `v3_jobs` trên PostgreSQL sử dụng `SELECT ... FOR UPDATE SKIP LOCKED`, `idempotency_key` duy nhất trên job đang hoạt động, cơ chế `heartbeat` gia hạn lease, `fencing_token` đơn điệu chống split-brain, và `DEAD_LETTER` sau `max_attempts` (`backend/core/pg_queue.py`).
- Outbox event (`backend/core/outbox.py`) bổ sung giới hạn `OUTBOX_MAX_ATTEMPTS = 5` -> `DEAD_LETTER`, tránh vòng lặp vô hạn.
- Export PDF Playwright (`backend/modules/exams/pdf_service.py`) bảo vệ bằng `asyncio.Semaphore(2)` và timeout 60s.
- Health probes tách biệt `/healthz` (liveness) và `/readyz` (readiness) kèm `X-Request-Id` tracing trong `backend/main.py`.
