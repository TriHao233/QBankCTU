# 04 TECHNOLOGY STACK AND ADR

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

| Thành phần | Chốt V3.1 | Bằng chứng yêu cầu | Kết luận | ID |
| --- | --- | --- | --- | --- |
| Architecture | Modular Monolith + dedicated persistent workers; Clean/Hexagonal boundaries | Active runtime graph, không V2 hoặc parallel pipeline | PASS | active-code |
| Frontend | React + TypeScript strict + Vite | Build/lint + browser E2E trên các màn hình nghiệp vụ | PASS | browser, frontend-build |
| UI | Tailwind + shadcn/ui | Components thực sự dùng, accessibility keyboard/focus/labels; không chỉ cài dependency | FAIL | browser, thiếu audit accessibility |
| Frontend data | TanStack Query + React Hook Form + Zod | Actual consumers + validation tests | PASS | frontend-test, frontend-lint |
| Backend | FastAPI + Pydantic | Actual routers/schema/validation | PASS | inventory, 07 |
| ORM | SQLAlchemy 2 + psycopg 3 | Transactional repositories, real PG | PASS | pytest, live-db |
| Migration | Alembic | Clean install + upgrade trên DB thử nghiệm, không sửa migration đã apply | PASS | db-restore, tests |
| Database | PostgreSQL 17 | Data integrity, restart/restore, DB source of truth | PASS | db-after, cas-after |
| Vector | pgvector + HNSW (exact cho corpus nhỏ nếu phù hợp) | EXP-01 + scoped queries, actual plans | DECISION_VERIFIED | EXP-01 |
| Queue | PostgreSQL persistent queue | EXP-02, fault injection, expiry + fencing same-TX | PASS | EXP-02, pytest QF01–08 |
| Storage | SHA-256 CAS, persistent volume | Hash, authorization, restart, artifact integrity | PASS | cas-after, mixed |
| Document | Docling + canonical format-specific parser | EXP-04, source spans, tables/formulas/code | PASS | EXP-04 |
| OCR | Docling CPU/Tesseract baseline; PaddleOCR đối chứng | EXP-03 VI/EN transcript, CER/WER, quarantine unreliable evidence | FAIL | EXP-03 |
| Knowledge | Atomic knowledge + global knowledge map + CLO | Coverage toàn tài liệu, exact provenance, không chỉ headings | FAIL | live-db, thiếu đối soát độ phủ toàn văn |
| Embedding | BGE-M3 CPU, 1024d baseline | EXP-05, real model, pinned profile | PASS | EXP-05 |
| Lexical | Okapi BM25 baseline | EXP-06 so BGE-M3 sparse thật | DECISION_VERIFIED | EXP-06 |
| Fusion | RRF | Rank trace + tests | PASS | bge, pytest phase5 |
| Reranker | BGE-Reranker-v2-M3 always-on | EXP-07 winner + active calls | DECISION_VERIFIED | EXP-07 |
| Adaptive reranking | REJECTED khỏi runtime mặc định theo kết quả hiện tại | Ghi ADR, giữ script/metrics nếu cần tái lập; không ép cài lại chỉ để xanh | DECISION_VERIFIED | EXP-07 |
| RAG | Hierarchical Hybrid Corrective RAG | EXP-08/09, evidence quality, abstention, scope | FAIL | EXP-08/09 |
| Blueprint | OR-Tools CP-SAT | Hard constraints, infeasibility, official CLO, exam planning | PASS | live-db, pytest phase6 |
| Generator | Qwen3.5-4B Q4_K_M | EXP-10, actual model digest, seven types | DECISION_VERIFIED | EXP-10 |
| Evaluator | Gemma 3 4B IT Q4_K_M | EXP-11 đối chứng model độc lập thật, không đổi ID | FAIL | EXP-11 |
| Dedup | SHA-256 + RapidFuzz + BGE-M3; MinHash đã loại có điều kiện | EXP-12, false merges, precision/recall | FAIL | EXP-12 |
| Blind Solver | Independent evidence-grounded, answer-free | Persist trước so key, anti-leak tests | PASS | live-db.blind_attempts |
| Semantic verification | Two-Phase Key-Blind Atomic Per-Claim NLI | True entailment, per-response, adversarial tests | FAIL | live-db.claim_verdicts, pytest P0A |
| QQAF | V1.1 canonical 71 | So sánh trực tiếp baseline mới, coverage & correctness | PASS | 20, catalog |
| Quality gate | Completeness + Hard gate + weighted scoring | Fail closed, regression 99-score cases | PASS | pytest phase_a, 20 |
| Refinement | Bounded targeted immutable | <=2 lần, real improvement and history | FAIL | recheck, live-db v3 chưa qua |
| Human review | Mandatory lecturer, correct version | No bypass, checklist, authorization, concurrency | FAIL | pytest QF, thiếu phê duyệt mới |
| Auth | Local OIDC localhost DEMO only; mature institutional IdP production | PKCE S256, no ROPC, security tests, EXP-15 | DECISION_VERIFIED | protocol, EXP-15 |
| Authorization | RBAC + ownership + subject membership + org scope | Server-side permissions; cross-subject regression | FAIL | protocol, admin, pytest security, thiếu ma trận org đầy đủ |
| API | `/api/v3/*` REST/OpenAPI + SSE | No legacy prefixes, 202 jobs, SSE replay | PASS | live, browser, 07 |
| Export | ReportLab + python-docx + compatible Moodle XML/GIFT | Binary/roundtrip/scoring parity, variants | FAIL | browser, pytest P0C, thiếu roundtrip LMS thật |
| Monitoring | Structlog + OpenTelemetry | Actual structured logs/traces, no secrets | FAIL | live-db.worker_trace, thiếu backend thu thập |
| Tests | Pytest + Vitest + Playwright + Locust | Real executed reports, no mock as live | PASS | pytest, browser, locust |
| Deployment | Existing Docker Compose, qbankctu names, GPU Ollama | Winner-only images/models; real health/restart | PASS | inventory |
| Production | vLLM + S3-compatible + institutional IdP | Only live provisioned environment counts; production benchmarks separate | BLOCKED | gate production |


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


| ID | Phạm vi bắt buộc | Trạng thái | Chọn | Dữ liệu và giới hạn |
| --- | --- | --- | --- | --- |
| EXP-01 | pgvector exact/HNSW vs Qdrant: giữ kết quả 2000 vectors/60 queries nếu reproducible; thêm scoped filtered recall/scale nếu cần, chọn pgvector hiện tại. | DECISION_VERIFIED | pgvector | EXP01_EXP02_INFRA_RESULTS + inventory.plan. 2.000 vector và 60 truy vấn cũ. Truy vấn nhỏ có lọc dùng quét tuần tự. Chưa suy rộng HNSW. |
| EXP-02 | PG fenced queue vs Celery+Redis hoặc mature equivalent với cùng handler, persistence, retries và fault workload. RPUSH/LPOP không phải Celery; không so ops/s với jobs/s. Giữ PG nếu correctness/recovery đạt, không đổi chỉ vì throughput. | PASS | PostgreSQL | queue. Mỗi hệ chạy 2 × 24 tác vụ, lỗi tạm ở 0, 8, 16. Cùng SHA, PG 5,262 và 5,263 s, Celery 5,176 và 5,118 s. Giữ PG để tránh hai nơi quản lý trạng thái. |
| EXP-03 | OCR thật Docling-supported/Tesseract/PaddleOCR VI/EN transcript. Tách khỏi parsing. | FAIL | Tesseract vie+eng qua Docling | ocr, mixed, paddle, ocr-log. PaddleOCR tốt hơn ở tiếng Anh, CER tiếng Việt trên 20%. Không bên nào giữ nguyên công thức trên mẫu thử. |
| EXP-04 | Docling vs native format-specific vs hybrid trên cùng PDF/DOCX/MD/TXT; preserve layout/tables/formulas/code/source locators. | PASS | Native + OCR có chọn lọc | parser. 4 định dạng × 5 chi tiết, mỗi nhánh 20/20, Docling HTTP 200. Mẫu đơn giản chưa chứng minh tái tạo bố cục phức tạp. |
| EXP-05 | BGE-M3 vs ít nhất một multilingual dense model nhỏ khả thi; HashDense chỉ sanity baseline, không đủ đối chứng. | PASS | BGE-M3 | bge, e5. 77 và 74 lượt đúng đầu tiên trên 80. Hai vòng, 25 truy vấn âm riêng. |
| EXP-06 | Okapi BM25 vs BGE-M3 sparse thật (lexical_weights), cùng labels; không thay sparse bằng dense. | DECISION_VERIFIED | BM25 + RRF | bge. Sparse 76/80 hơn BM25 72/80, chưa có lợi ích downstream hoặc bộ nhớ đủ thuyết phục để thay hệ đã chốt. |
| EXP-07 | None vs always-on vs adaptive; reuse 105-query results. Always-on được chọn; adaptive kích hoạt 92.5%, MRR tương đương và chậm hơn. Không cần tối ưu adaptive vô hạn. | DECISION_VERIFIED | Rerank luôn bật | EXP05_TO_09_RAG_105Q_BENCHMARK. Adaptive kích hoạt 92,5%, không có lợi về tốc độ. Loại khỏi mặc định. |
| EXP-08 | Fixed vs structure-aware không phân cấp vs parent-child, token budgets ngang nhau. | DECISION_VERIFIED | Parent–child | ablation. Cùng ngân sách 64 từ tách khoảng trắng. Phép đo tìm lại mệnh đề, chưa đo chất lượng trả lời. |
| EXP-09 | Naive/direct/dense/BM25/hybrid/hierarchical/corrective ablation; đo retrieval AND downstream evidence/answer/valid yield, negative cases. | FAIL | Hybrid corrective | ablation. Có mẫu âm và 27 phản hồi Qwen ở answer-probe. 0/18 câu có đáp án đạt cả điều kiện nội dung và trích dẫn. Chưa có yield câu thi đủ QQAF từng nhánh. |
| EXP-10 | Qwen3.5 4B vs Qwen3 8B trên cùng slots; reuse 14+14 và 56 attempts, bổ sung paired quality labels nếu có. Speed/yield chỉ engineering evidence, không xác nhận expert accuracy. | DECISION_VERIFIED | Qwen3.5 4B | EXP10_GENERATOR và cohort. Đối chứng cũ 14+14, mẫu mới 56. Chưa có nhãn chuyên gia. |
| EXP-11 | BẮT BUỘC: Gemma 3 4B vs ít nhất một feasible evaluator khác họ Generator (ví dụ Llama-family 3B/8B quantized hoặc Phi-family nhỏ nếu model card/license/VI/EN/6GB phù hợp; xác minh chính xác tên/digest trước tải). Cùng fixed drafts + evidence + rubric + blind DTO, không dùng Qwen Generator tự chấm làm official candidate. Đo critical recall, FAR/FRR, accepted-set error, evidence, completion/errors, latency/RAM/VRAM, VI/EN và 7 types. Blueprint/export chuyển mã test riêng P0-C, không EXP-11. | FAIL | Giữ Gemma 3 4B tạm thời | gemma3, llama, blind. Không bên nào cho hồ sơ toàn vẹn trên 14 cặp. Llama ít lỗi kỹ thuật hơn. Không kết luận Gemma tốt hơn. |
| EXP-12 | Giữ 36-pair comparison, bổ sung hard negatives/different CLO, cải thiện recall 66.7%, false merge 2/18; split calibration/test. | FAIL | SHA-256, RapidFuzz, BGE-M3 | dedup. Chưa đạt mục tiêu giảm gộp nhầm, chưa thay ngưỡng dựa trên tập kiểm tra. |
| EXP-13 | Single-pass vs independent multistage vs grouped QQAF; giữ per-claim NLI benchmark là subexperiment, không thay toàn bộ EXP-13. Official luôn blind independent. | FAIL | Kiểm định độc lập nhiều bước | modes. Hai ca TYPE-03. Dự đoán verdict đơn lẻ thiếu lý do, không đủ điều kiện thay báo cáo nhóm. |
| EXP-14 | Resident vs sequential/batched vs bounded residency khả thi, full Docker. Không load hai LLM vào GPU nếu known infeasible; ghi infeasible bằng memory budget/test an toàn. Đo host RAM/WSL/container RAM, peak VRAM, model residency, OOM/restarts, useful verified questions/hour. | FAIL | Nạp tuần tự và gỡ có kiểm tra | resources, bounded. Có gián đoạn, chưa đủ bằng chứng ổn định dài hạn. Không ép hai model cùng GPU. |
| EXP-15 | Giữ Keycloak vs local OIDC resource data, bổ sung protocol/security/account lifecycle tests. Local only demo; production IdP không phải winner đã nghiệm thu. | DECISION_VERIFIED | OIDC demo | EXP15_IDP_KEYCLOAK_VS_LOCAL_OIDC, protocol. IdP trường chưa được cấp, chưa nghiệm thu vòng đời tài khoản thật. |


| Model | Digest | Byte | Định lượng |
| --- | --- | --- | --- |
| gemma3:4b | 68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7 | 3350272403 | Q4_K_M |
| qwen3.5:4b | d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04 | 3324173934 | Q4_K_M |


| Thư viện | Phiên bản |
| --- | --- |
| RapidFuzz | 3.13.0 |
| SQLAlchemy | 2.0.40 |
| alembic | 1.15.2 |
| fastapi | 0.116.1 |
| numpy | 2.2.4 |
| ortools | 9.12.4544 |
| pgvector | 0.4.1 |
| psycopg | 3.2.9 |
| pydantic | 2.11.7 |
| python-docx | 1.1.2 |
| reportlab | 4.3.1 |
| sentence-transformers | 4.1.0 |
| torch | 2.6.0+cpu |
| transformers | 4.57.6 |


~~~~json
{
  "@hookform/resolvers": "5.9.2",
  "@radix-ui/react-slot": "1.2.4",
  "@tanstack/react-query": "5.108.7",
  "class-variance-authority": "0.7.1",
  "jose": "6.1.3",
  "react": "18.3.1",
  "react-dom": "18.3.1",
  "react-hook-form": "7.93.0",
  "react-router-dom": "7.18.8",
  "zod": "4.6.7",
  "@tailwindcss/vite": "4.3.5",
  "@testing-library/jest-dom": "6.9.1",
  "@testing-library/react": "16.3.3",
  "@types/react": "19.3.4",
  "@types/react-dom": "19.3.0",
  "@typescript-eslint/parser": "8.76.0",
  "@vitejs/plugin-react": "6.1.1",
  "eslint": "9.39.0",
  "eslint-plugin-react-hooks": "5.0.0",
  "globals": "15.0.0",
  "jsdom": "26.1.0",
  "tailwindcss": "4.3.5",
  "typescript": "5.9.3",
  "vite": "8.4.4",
  "vitest": "4.1.12"
}
~~~~

| Dịch vụ | Image | Nhãn | Trạng thái | Health | Exit | Restart | OOM |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QBankCTU-auth | qbankctu/auth:3.0.0 | QBankCTU:auth | running | healthy | 0 | 0 | False |
| QBankCTU-backend | qbankctu/backend:3.0.0 | QBankCTU:backend | running | healthy | 0 | 0 | False |
| QBankCTU-docling | nckh-docling-vie:dev-pinned | QBankCTU:docling | running | healthy | 0 | 0 | False |
| QBankCTU-frontend | qbankctu/frontend:3.0.0 | QBankCTU:frontend | running | healthy | 0 | 0 | False |
| QBankCTU-migrate | qbankctu/backend:3.0.0 | QBankCTU:migrate | exited | None | 0 | 0 | False |
| QBankCTU-model-init | qbankctu/backend:3.0.0 | QBankCTU:model-init | exited | None | 0 | 0 | False |
| QBankCTU-ollama | ollama/ollama@sha256:265409e1d931028a8f7d5a32bcbafddd7bffbc6cc629d77efe9560adf692a5e7 | QBankCTU:ollama | running | healthy | 0 | 0 | False |
| QBankCTU-postgres | pgvector/pgvector:pg17@sha256:5b07d56d9dff59b4dcfa6bb385f1870c9c4a2f30389bab4444e8d361e0739061 | QBankCTU:postgres | running | healthy | 0 | 0 | False |
| QBankCTU-worker | qbankctu/backend:3.0.0 | QBankCTU:worker | running | healthy | 0 | 0 | False |


~~~~json
{
  "pg": "PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit",
  "vector": "1.0.0",
  "ollama": "ollama version is 0.40.6",
  "docker": "29.9.2",
  "composer": "Docker Compose version v5.6.1"
}
~~~~
