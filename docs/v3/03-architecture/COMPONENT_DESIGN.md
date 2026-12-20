# COMPONENT DESIGN · V3.1

[05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](../review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thiết kế Chi tiết các Thành phần (Component Design)

| Thành phần | Đường dẫn mã nguồn thực tế | Trách nhiệm chính | Hợp đồng đầu vào / đầu ra |
|---|---|---|---|
| **Security Guard** | `backend/core/security.py` | Chống SSRF IP nội bộ, whitelist `MOODLE_TOKEN_*`, lọc XSS HTML, escape delimiter prompt, escape Mongo regex, kiểm tra magic-bytes & ZIP-bomb | Pure deterministic validators; ném `ValueError` khi vi phạm |
| **Fenced Job Queue** | `backend/core/pg_queue.py` | `enqueue` idempotent, `lease_next` (`SKIP LOCKED`), `heartbeat`, `complete` kiểm tra `fencing_token`, `fail_or_dead_letter` | `JobRecord` + `fencing_token: int` |
| **Canonical Document Builder** | `backend/modules/documents/ingest/canonical.py` | Hợp nhất PDF/DOCX/DOC/MD/TXT về cây Section + Block + SourceSpan + ExtractionIssue; hiệu chỉnh OCR tạo version mới | `ParsedDocument -> CanonicalDocument` |
| **Global Knowledge Map** | `backend/modules/knowledge/extractor.py` | Quét toàn bộ block hợp lệ -> 14 loại `KnowledgeUnit` + `CLOAlignmentProposal` advisory | `CanonicalDocument -> GlobalKnowledgeMap` |
| **Parent-Child & Hybrid RAG** | `backend/modules/rag/parent_child.py`, `bm25.py`, `reranker.py`, `hybrid_v3.py`, `corrective.py` | Chunking 2 tầng, Okapi BM25 Việt-Anh, `BAAI/bge-m3` CPU, RRF `k=60`, Reranker, CRAG <= 2 vòng, ánh xạ `E1..En` | `RetrievalScope -> RetrievalResult / CorrectiveRetrievalResult` |
| **Blueprint Optimizer** | `backend/modules/generation/blueprint.py` | Tối ưu phân bổ câu hỏi bằng OR-Tools CP-SAT hoặc bộ giải nguyên chính xác fallback | `BlueprintRequest -> BlueprintSolution` |
| **Evidence-First Generator** | `backend/modules/generation/question_types_v3.py`, `generator_v3.py` | 7 schema discriminated-union, từ chối citation giả, cân bằng A/B/C/D, semantic dedup | `BlueprintItem -> GenerationOutcome` |
| **Independent Evaluator & QQAF 71** | `backend/modules/evaluation/qqaf_catalog.py`, `deterministic_validator.py`, `blind_solver.py`, `evidence_verifier.py`, `scoring_engine.py`, `refinement.py`, `gpu_scheduler.py` | Kiểm định chéo họ 6 giai đoạn, Blind Solver cô lập DTO, tính điểm 71 tiêu chí + Hard Gate, sửa lỗi <= 2 vòng, lập lịch GPU tuần tự | `QuestionV3 -> EvaluationReport / RefinementLoopResult` |
| **Review & Official Bank** | `backend/modules/questions/state_machine_v3.py` | State machine 9 trạng thái tách `bank_availability`, SoD, 7 checklist bắt buộc, optimistic lock, revision bất biến, thu hồi nguồn | `QuestionBankAggregate`, `HumanReviewRecord` |
| **Exam Assembly & Export** | `backend/modules/exams/blueprint_v3.py` | Chọn câu `COMPLETE`+`ACTIVE`, anti-clueing, snapshot bất biến, Safe Shuffle bảo toàn ánh xạ đáp án, Ma trận tương thích 5 định dạng | `AssembledExam`, `ExportArtifact` |
