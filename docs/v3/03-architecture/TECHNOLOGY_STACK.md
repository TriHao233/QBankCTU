# TECHNOLOGY STACK · V3.1

[04_TECHNOLOGY_STACK_AND_ADR](../review-package/04_TECHNOLOGY_STACK_AND_ADR.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| ID | Chức năng | Thiết kế | Quyết định gốc | Lý do gốc | Kết luận | ID |
| --- | --- | --- | --- | --- | --- | --- |
| T01 | Kiến trúc | Modular Monolith + dedicated persistent workers + model serving adapters | SELECTED | Một authority nghiệp vụ, tránh phân tán transaction và nhiều service không cần thiết. | PASS | active-code |
| T02 | Phân lớp | Clean/Hexagonal boundaries, domain modules, Repository, Unit of Work | SELECTED | Tách business rules khỏi DB, HTTP, AI; không áp dụng pattern máy móc. | PASS | active-code |
| T03 | Frontend | React + TypeScript strict + Vite | SELECTED | SPA quản trị; không có yêu cầu SSR/SEO đủ mạnh để giữ Next.js. | PASS | browser, frontend-build |
| T04 | UI | Tailwind CSS + shadcn/ui | SELECTED | UI thống nhất, dễ bảo trì và kiểm soát accessibility. | FAIL | browser, thiếu audit accessibility |
| T05 | Frontend data | TanStack Query + React Hook Form + Zod | SELECTED | Server state, form và validation rõ ràng; backend vẫn là authority. | PASS | frontend-test, frontend-lint |
| T06 | Backend | Python + FastAPI + Pydantic | SELECTED | API có schema và phù hợp hệ sinh thái AI. | PASS | inventory, 07 |
| T07 | Data access | SQLAlchemy 2.x stable + psycopg 3; SQL trực tiếp có tham số cho truy vấn đặc biệt | SELECTED | ORM và driver bổ trợ nhau; transaction rõ; kiểm soát vector/queue SQL. | PASS | pytest, live-db |
| T08 | Migration | Alembic + SQL migration khi cần | SELECTED | Version hóa, upgrade và clean install tái lập; không sửa migration đã áp dụng. | PASS | db-restore, tests |
| T09 | Business database | PostgreSQL, schema thiết kế lại theo invariants | SELECTED | Quan hệ, FK, transaction, concurrency, audit và versioning. | PASS | db-after, cas-after |
| T10 | Vector database | pgvector; exact search khi corpus nhỏ, HNSW khi có lợi | BENCHMARK EXP-01 | So sánh Qdrant; pgvector giảm operational complexity. Đo filtered recall và latency. | DECISION_VERIFIED | EXP-01 |
| T11 | Job queue | PostgreSQL persistent queue; Celery + Redis là đối chứng | BENCHMARK EXP-02 | Chọn giải pháp vượt fault-injection và phù hợp RAM; không cố giữ queue tự viết nếu không an toàn. | PASS | EXP-02, pytest QF01–08 |
| T12 | Job reliability | Durable job state, lease/heartbeat/fencing hoặc cơ chế tương đương, idempotency, retry, cancellation, outbox | FIXED | At-least-once execution có side effects idempotent; không tuyên bố exactly-once khi chưa chứng minh. | PASS | EXP-02, pytest QF01–08 |
| T13 | Workflow | Explicit pipeline + finite state machine | SELECTED | Quy trình xác định trước, dễ test. LangGraph chỉ dùng nếu lợi ích rõ. | PASS | EXP-02, pytest QF01–08 |
| T14 | Object storage | Content-addressed filesystem + persistent Docker volume (Demo); S3-compatible (Production) | SELECTED | Dữ liệu file lớn độc lập với container; checksum và access control. MinIO chỉ là ứng viên S3-compatible. | PASS | cas-after, mixed |
| T15 | Cache | Không Redis mặc định; cache có giới hạn | OPTIONAL | Giảm dịch vụ và RAM; nếu Celery dùng Redis thì Redis trở thành dependency có chủ đích. | NOT_REQUIRED | EXP-02, pytest QF01–08 |
| T16 | Document representation | Canonical Document Schema + versioned source spans | FIXED | Giữ cấu trúc, truy vết và không mất ngữ cảnh. | PASS | EXP-04 |
| T17 | Parsing | Docling + format-specific parser (PDFium/PyMuPDF, python-docx/OMML, markdown-it-py, charset-normalizer) | BENCHMARK EXP-04 | Đo preservation của text, heading, bảng, công thức, code và reading order. Kiểm tra license. | PASS | EXP-04 |
| T18 | OCR | Docling OCR backend / PaddleOCR / Tesseract, CPU mặc định Demo | BENCHMARK EXP-03 | Chọn theo CER/WER VI/EN, layout/table và RAM; không OCR lại text layer tốt. | FAIL | EXP-03 |
| T19 | Knowledge intelligence | Atomic Knowledge Extraction + Global Knowledge Map + CLO mapping | FIXED capability | Bao phủ toàn bộ nội dung đủ điều kiện, mỗi đơn vị có chứng cứ. | FAIL | live-db, thiếu đối soát độ phủ toàn văn |
| T20 | Chunking | Structure-aware parent-child, token-aware | BENCHMARK EXP-08 | So với fixed-size và structure-aware không phân cấp. | DECISION_VERIFIED | EXP-08/09 |
| T21 | Embedding | BAAI/bge-m3, CPU Demo, profile vector/version | BENCHMARK EXP-05 | Đa ngôn ngữ; so model nhỏ hơn nếu RAM/tốc độ tốt hơn mà giữ chất lượng. | PASS | EXP-05 |
| T22 | Lexical/sparse | Okapi BM25 vs BGE-M3 sparse; thử tokenizer VI/EN | BENCHMARK EXP-06 | Không đồng nhất BM25, sparse model và ts_rank; so trên tập evidence labels. | DECISION_VERIFIED | EXP-06 |
| T23 | Fusion | RRF | SELECTED | Kết hợp thứ hạng không phụ thuộc thang raw score; kiểm chứng k. | PASS | bge, pytest phase5 |
| T24 | Reranker | BAAI/bge-reranker-v2-m3; always-on vs adaptive vs none | BENCHMARK EXP-07 | Chỉ bỏ/bật có điều kiện nếu evidence quality không suy giảm; không bypass verification. | DECISION_VERIFIED | EXP-07 |
| T25 | RAG | Hierarchical Hybrid Corrective; adaptive reranking/retrieval là ứng viên cải tiến | BENCHMARK EXP-09 | Retrieval có quyền, evidence-first, xử lý thiếu/mâu thuẫn; đo lợi ích từng thành phần. | FAIL | EXP-08/09 |
| T26 | Generation/exam planning | OR-Tools CP-SAT | SELECTED | Ràng buộc số lượng, CLO, Bloom, coverage, score; so exact solver nếu cần. | PASS | live-db, pytest phase6 |
| T27 | Generator Demo | Qwen3.5-4B GGUF Q4_K_M | BENCHMARK EXP-10 | Ứng viên đã có inference trong báo cáo trước, chưa chứng minh chất lượng tối ưu. | DECISION_VERIFIED | EXP-10 |
| T28 | Evaluator Demo | Gemma 3 4B IT GGUF Q4_K_M | BENCHMARK EXP-11 | Model độc lập khác họ; chọn theo false acceptance/critical recall và VI/EN. | FAIL | EXP-11 |
| T29 | Dual-LLM | Hai checkpoint độc lập, ưu tiên khác model family | FIXED | Hạn chế tự chấm; không đảm bảo lỗi độc lập tuyệt đối. | PASS | live-db.blind_attempts |
| T30 | Local serving | Ollama trong Docker (llama.cpp là đối chứng nếu có lợi) | SELECTED | Quản lý model và lifecycle; constrained output khi runtime hỗ trợ. | PASS | inventory |
| T31 | Production serving | vLLM + GPU phù hợp, BF16 hoặc quantization đã kiểm chứng | BENCHMARK | Qwen3.6-27B và Gemma 3 27B IT là ứng viên Root V3, kiểm tra model card/tồn tại/license trước khi chọn; không bắt tải trên Demo. | BLOCKED | gate production |
| T32 | Generation | Evidence-first multi-stage, structured JSON Schema, type-specific validators | FIXED | Sinh từ kiến thức/bằng chứng; không canned fallback. Có thể gộp inference calls. | FAIL | EXP-10 |
| T33 | Distractors | Misconception-based, concept confusion, condition/step errors | FIXED capability | Có rationale vì sao sai; phân biệt misconception quan sát được và giả thuyết AI. | FAIL | live-db.claim_verdicts, pytest P0A |
| T34 | Answer verification | Answer-free independent retrieval + evidence-grounded blind solver | FIXED | Lưu lời giải trước khi reveal key; verify từng response component. | FAIL | live-db.blind_attempts |
| T35 | Math | SymPy + deterministic checks trong phạm vi hỗ trợ | SELECTED | Kiểm tra chính xác khi có thể; không coi lỗi parse là sai toán; không eval code tùy ý. | FAIL | live-db.claim_verdicts, pytest P0A |
| T36 | Deduplication | SHA-256 + MinHash/LSH (khi có lợi) + RapidFuzz + BGE-M3 | BENCHMARK EXP-12 | Exact hash, candidate retrieval, lexical và semantic khác vai trò; không ép mọi bước trên mọi câu. | FAIL | EXP-12 |
| T37 | Pedagogy | Revised Bloom, official CLO alignment, predicted difficulty | FIXED | Không gán Bloom theo động từ; không bịa độ khó thực nghiệm. | FAIL | 20, catalog |
| T38 | QQAF | 71 tiêu chí baseline + type-specific extension, weighted score + Hard Gate | FIXED | Rubric có version và evidence; backend quyết định; expert validation cần thiết. | PASS | 20, catalog |
| T39 | Evaluation strategy | Deterministic + blind solver + semantic verification + grouped QQAF | BENCHMARK EXP-13 | So cách nhóm tiêu chí, không được bỏ blind independence hay gate. | FAIL | live-db.claim_verdicts, pytest P0A |
| T40 | Refinement | Bounded targeted correction, immutable version mới | FIXED | Lưu lịch sử; mặc định tối đa 2 vòng tự sửa. | FAIL | recheck, live-db v3 chưa qua |
| T41 | Human review | Authorized lecturer, checklist, immutable reviewed version | FIXED | Không AI approval, manual override hoặc bulk bypass. | FAIL | pytest QF, thiếu phê duyệt mới |
| T42 | Resource scheduling | Stage-based model load/unload, CPU retrieval/OCR, một LLM GPU | BENCHMARK EXP-14 | Giảm áp lực RAM/VRAM; thử bounded residency và batching. | FAIL | inventory |
| T43 | Authentication | OIDC, Keycloak tuned là baseline thử nghiệm; provider local nhẹ hơn nếu đáp ứng đầy đủ IAM | BENCHMARK EXP-15 | OIDC chuẩn, offline sau bootstrap; không tự chế token protocol, không tin client claims về membership. | DECISION_VERIFIED | protocol, EXP-15 |
| T44 | Authorization | RBAC + resource ownership + subject membership + organization scope | FIXED | Server-side policy từ database, kiểm tra mọi resource. | FAIL | protocol, admin, pytest security, thiếu ma trận org đầy đủ |
| T45 | API | REST + OpenAPI + SSE, `/api/v3/*` | FIXED | Không `/api/v1/v3/*`; 202 + persistent jobs cho tác vụ dài. | PASS | live, browser, 07 |
| T46 | Logging/Tracing | Structlog + OpenTelemetry | SELECTED | Structured logs, correlation, trace và metrics. | FAIL | live-db.worker_trace, thiếu backend thu thập |
| T47 | AI monitoring | Langfuse research/production profile nếu có ích | OPTIONAL | Prompt/inference/evaluation tracing; không bắt chạy trên Demo. | NOT_REQUIRED | live-db.worker_trace, thiếu backend thu thập |
| T48 | AI benchmarks | Custom evaluation + DeepEval nếu phù hợp + expert gold labels | SELECTED | Custom QQAF/metrics là chính, framework không thay chuyên gia. | FAIL | pytest, browser, locust |
| T49 | Tests | Pytest + Vitest + Playwright + Locust | SELECTED | Unit, integration, browser, load, fault injection và reproducibility. | PASS | pytest, browser, locust |
| T50 | Deployment | Docker Compose, Nginx static/reverse proxy, Demo/Research/Production/Test profiles | FIXED | Toàn bộ runtime trong container; dependency health, volume, GPU và version pinning. | PASS | inventory |
| T51 | Release management | Latest stable tương thích, exact lockfiles, image digests/model revisions | FIXED | Không floating latest; security/compatibility/reproducibility trước version mới. | FAIL | gate production |
| T52 | Data safety | Backup/restore, immutable version và exam snapshot, audit | FIXED | Không mất dữ liệu; không auto migrate legacy APPROVED thành COMPLETE. | PASS | cas-after, mixed |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Kiến trúc Công nghệ Thực tế (Actual Technology Stack)

| Tầng | Công nghệ hiện hành & Đã kiểm chứng trong Repo | Phiên bản thực tế | Ghi chú trạng thái |
|---|---|---|---|
| **Frontend** | React 18, React Router 7, Vite 8, ESLint 9, Node built-in test runner, Firebase Web Auth | React 18, Vite 8.2.2, Node 24.21.0 | 23 màn hình JS/JSX hoạt động ổn định, 113/113 test PASS, ESLint 0 warning (`DEC-14` / `ADR-025`: lộ trình nâng cấp TS/Tailwind tăng tiến, không đập bỏ viết lại) |
| **Backend API** | Python 3.11, FastAPI, Uvicorn, Pydantic v2, SlowAPI, PyMongo, psycopg 3 | Python 3.11.9, FastAPI 0.141.1, Pydantic 2.11.7, psycopg 3.3.6 | 140+ routes OpenAPI, 69/69 pytest PASS, Ruff 0 error |
| **Database & Vector** | PostgreSQL 17 + `pgvector` HNSW (target chính trong `docker-compose.yml` & migrations `0026–0029`); MongoDB & ChromaDB giữ chế độ rollback bảo vệ | `pgvector/pgvector:pg17` | Migrations `0001..0029`; Docker daemon đang tắt trên máy test hiện tại (`ENV_BLOCKED`) |
| **Document AI** | `pypdf`, `python-docx` (OMML XPath `local-name`), `markdown-it-py`, `charset-normalizer`, Docling Serve, LibreOffice | `pypdf 6.16.2`, `python-docx 1.2.0`, `charset-normalizer 3.4.7` | Đã vá toàn bộ lỗi parser AS-IS và kiểm thử hồi quy |
| **RAG & Math** | `sentence-transformers` (`BAAI/bge-m3` trên CPU), Okapi BM25 tự cài đặt chuẩn, `BAAI/bge-reranker-v2-m3` adapter, `sympy` | `torch 2.6.0+cu124`, `sentence-transformers 3.4.1`, `sympy 1.13.1` | `BAAI/bge-m3` đã chạy đo thực tế trên CPU (0 MB VRAM) |
| **LLM Serving** | Ollama / OpenAI-compatible vLLM adapter; Demo: `Qwen3.5-4B` (Model A) & `Gemma-3-4B-IT` (Model B) | Local Ollama runtime | Tách qua `SequentialStageGPUScheduler`; live Ollama `NOT_MEASURED_ENV` trên phiên test |
| **Export & Diagrams** | Jinja2, Playwright Chromium (Semaphore 2), `python-docx`, Moodle XML/GIFT, Mermaid.js | Playwright Chromium đã cài đặt | Đã xuất thành công 53 sơ đồ SVG/PNG bằng Chromium |
