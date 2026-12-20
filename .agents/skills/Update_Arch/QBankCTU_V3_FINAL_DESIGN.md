# QBankCTU V3 — Final Architecture & Technology Baseline

**Phiên bản:** V3 Final Baseline 1.0 — 17/12/2026  
**Loại tài liệu:** Thiết kế mục tiêu và tiêu chí lựa chọn, không phải chứng nhận hệ thống đã triển khai.  
**Nguồn yêu cầu:** Root_V3.md, các đặc tả V3, các lần kiểm toán và yêu cầu mới nhất của chủ dự án.  
**Tài liệu thực thi đi kèm:** `QBankCTU_V3_MASTER_AGENT_PROMPT.md`.

## 1. Quyết định thiết kế

Chọn kiến trúc V3 mới kết hợp các ưu điểm của Root V3. Mục tiêu là ngân hàng câu hỏi phục vụ giảng dạy và thi cử, không mở rộng thành hệ thống thi trực tuyến. Ưu tiên theo thứ tự: đúng nghiệp vụ, chất lượng và an toàn câu hỏi, toàn vẹn dữ liệu, độ tin cậy, phù hợp tài nguyên, hiệu năng, khả năng bảo trì và mở rộng.

- **FIXED:** yêu cầu kết quả không được vi phạm; có thể đổi phương pháp thực hiện nếu vẫn đáp ứng đầy đủ.
- **SELECTED:** phương án ưu tiên được chọn dựa trên thiết kế; không khẳng định tốt nhất tuyệt đối. Có thể thay bằng ADR và bằng chứng thuyết phục.
- **BENCHMARK:** ứng viên khởi đầu; phải thực nghiệm trước khi công bố phương án thắng. Nếu chưa đủ bằng chứng, giữ baseline có điều kiện, ghi rõ chưa xác nhận.
- **OPTIONAL:** chỉ sử dụng khi có nhu cầu và lợi ích đo được. Không ép cài tất cả công nghệ hoặc duy trì nhiều giải pháp song song trong runtime chính thức.

Phân quyền thay đổi: Agent được quyết định tất cả thay đổi kỹ thuật, kiến trúc, stack, schema, model và cấu hình trong phạm vi yêu cầu, không cần chủ dự án duyệt từng ADR. Không được tự thay đổi mục tiêu giáo dục, quyền phê duyệt, quy chế tổ chức, chính sách sử dụng đề thi, hoặc làm mất dữ liệu. Các việc cần quyền hệ điều hành, chi phí, dữ liệu mật, thao tác phá hủy hay phê duyệt chuyên gia vẫn cần chủ dự án hỗ trợ.

## 2. Bảng tổng kết công nghệ và phương pháp

| ID | Thành phần | Baseline cuối cùng | Trạng thái | Lý do / điều kiện quyết định |
|---|---|---|---|---|
| T01 | Kiến trúc | Modular Monolith + dedicated persistent workers + model serving adapters | SELECTED | Một authority nghiệp vụ, tránh phân tán transaction và nhiều service không cần thiết. |
| T02 | Phân lớp | Clean/Hexagonal boundaries, domain modules, Repository, Unit of Work | SELECTED | Tách business rules khỏi DB, HTTP, AI; không áp dụng pattern máy móc. |
| T03 | Frontend | React + TypeScript strict + Vite | SELECTED | SPA quản trị; không có yêu cầu SSR/SEO đủ mạnh để giữ Next.js. |
| T04 | UI | Tailwind CSS + shadcn/ui | SELECTED | UI thống nhất, dễ bảo trì và kiểm soát accessibility. |
| T05 | Frontend data | TanStack Query + React Hook Form + Zod | SELECTED | Server state, form và validation rõ ràng; backend vẫn là authority. |
| T06 | Backend | Python + FastAPI + Pydantic | SELECTED | API có schema và phù hợp hệ sinh thái AI. |
| T07 | Data access | SQLAlchemy 2.x stable + psycopg 3; SQL trực tiếp có tham số cho truy vấn đặc biệt | SELECTED | ORM và driver bổ trợ nhau; transaction rõ; kiểm soát vector/queue SQL. |
| T08 | Migration | Alembic + SQL migration khi cần | SELECTED | Version hóa, upgrade và clean install tái lập; không sửa migration đã áp dụng. |
| T09 | Business database | PostgreSQL, schema thiết kế lại theo invariants | SELECTED | Quan hệ, FK, transaction, concurrency, audit và versioning. |
| T10 | Vector database | pgvector; exact search khi corpus nhỏ, HNSW khi có lợi | BENCHMARK EXP-01 | So sánh Qdrant; pgvector giảm operational complexity. Đo filtered recall và latency. |
| T11 | Job queue | PostgreSQL persistent queue; Celery + Redis là đối chứng | BENCHMARK EXP-02 | Chọn giải pháp vượt fault-injection và phù hợp RAM; không cố giữ queue tự viết nếu không an toàn. |
| T12 | Job reliability | Durable job state, lease/heartbeat/fencing hoặc cơ chế tương đương, idempotency, retry, cancellation, outbox | FIXED | At-least-once execution có side effects idempotent; không tuyên bố exactly-once khi chưa chứng minh. |
| T13 | Workflow | Explicit pipeline + finite state machine | SELECTED | Quy trình xác định trước, dễ test. LangGraph chỉ dùng nếu lợi ích rõ. |
| T14 | Object storage | Content-addressed filesystem + persistent Docker volume (Demo); S3-compatible (Production) | SELECTED | Dữ liệu file lớn độc lập với container; checksum và access control. MinIO chỉ là ứng viên S3-compatible. |
| T15 | Cache | Không Redis mặc định; cache có giới hạn | OPTIONAL | Giảm dịch vụ và RAM; nếu Celery dùng Redis thì Redis trở thành dependency có chủ đích. |
| T16 | Document representation | Canonical Document Schema + versioned source spans | FIXED | Giữ cấu trúc, truy vết và không mất ngữ cảnh. |
| T17 | Parsing | Docling + format-specific parser (PDFium/PyMuPDF, python-docx/OMML, markdown-it-py, charset-normalizer) | BENCHMARK EXP-04 | Đo preservation của text, heading, bảng, công thức, code và reading order. Kiểm tra license. |
| T18 | OCR | Docling OCR backend / PaddleOCR / Tesseract, CPU mặc định Demo | BENCHMARK EXP-03 | Chọn theo CER/WER VI/EN, layout/table và RAM; không OCR lại text layer tốt. |
| T19 | Knowledge intelligence | Atomic Knowledge Extraction + Global Knowledge Map + CLO mapping | FIXED capability | Bao phủ toàn bộ nội dung đủ điều kiện, mỗi đơn vị có chứng cứ. |
| T20 | Chunking | Structure-aware parent-child, token-aware | BENCHMARK EXP-08 | So với fixed-size và structure-aware không phân cấp. |
| T21 | Embedding | BAAI/bge-m3, CPU Demo, profile vector/version | BENCHMARK EXP-05 | Đa ngôn ngữ; so model nhỏ hơn nếu RAM/tốc độ tốt hơn mà giữ chất lượng. |
| T22 | Lexical/sparse | Okapi BM25 vs BGE-M3 sparse; thử tokenizer VI/EN | BENCHMARK EXP-06 | Không đồng nhất BM25, sparse model và ts_rank; so trên tập evidence labels. |
| T23 | Fusion | RRF | SELECTED | Kết hợp thứ hạng không phụ thuộc thang raw score; kiểm chứng k. |
| T24 | Reranker | BAAI/bge-reranker-v2-m3; always-on vs adaptive vs none | BENCHMARK EXP-07 | Chỉ bỏ/bật có điều kiện nếu evidence quality không suy giảm; không bypass verification. |
| T25 | RAG | Hierarchical Hybrid Corrective; adaptive reranking/retrieval là ứng viên cải tiến | BENCHMARK EXP-09 | Retrieval có quyền, evidence-first, xử lý thiếu/mâu thuẫn; đo lợi ích từng thành phần. |
| T26 | Generation/exam planning | OR-Tools CP-SAT | SELECTED | Ràng buộc số lượng, CLO, Bloom, coverage, score; so exact solver nếu cần. |
| T27 | Generator Demo | Qwen3.5-4B GGUF Q4_K_M | BENCHMARK EXP-10 | Ứng viên đã có inference trong báo cáo trước, chưa chứng minh chất lượng tối ưu. |
| T28 | Evaluator Demo | Gemma 3 4B IT GGUF Q4_K_M | BENCHMARK EXP-11 | Model độc lập khác họ; chọn theo false acceptance/critical recall và VI/EN. |
| T29 | Dual-LLM | Hai checkpoint độc lập, ưu tiên khác model family | FIXED | Hạn chế tự chấm; không đảm bảo lỗi độc lập tuyệt đối. |
| T30 | Local serving | Ollama trong Docker (llama.cpp là đối chứng nếu có lợi) | SELECTED | Quản lý model và lifecycle; constrained output khi runtime hỗ trợ. |
| T31 | Production serving | vLLM + GPU phù hợp, BF16 hoặc quantization đã kiểm chứng | BENCHMARK | Qwen3.6-27B và Gemma 3 27B IT là ứng viên Root V3, kiểm tra model card/tồn tại/license trước khi chọn; không bắt tải trên Demo. |
| T32 | Generation | Evidence-first multi-stage, structured JSON Schema, type-specific validators | FIXED | Sinh từ kiến thức/bằng chứng; không canned fallback. Có thể gộp inference calls. |
| T33 | Distractors | Misconception-based, concept confusion, condition/step errors | FIXED capability | Có rationale vì sao sai; phân biệt misconception quan sát được và giả thuyết AI. |
| T34 | Answer verification | Answer-free independent retrieval + evidence-grounded blind solver | FIXED | Lưu lời giải trước khi reveal key; verify từng response component. |
| T35 | Math | SymPy + deterministic checks trong phạm vi hỗ trợ | SELECTED | Kiểm tra chính xác khi có thể; không coi lỗi parse là sai toán; không eval code tùy ý. |
| T36 | Deduplication | SHA-256 + MinHash/LSH (khi có lợi) + RapidFuzz + BGE-M3 | BENCHMARK EXP-12 | Exact hash, candidate retrieval, lexical và semantic khác vai trò; không ép mọi bước trên mọi câu. |
| T37 | Pedagogy | Revised Bloom, official CLO alignment, predicted difficulty | FIXED | Không gán Bloom theo động từ; không bịa độ khó thực nghiệm. |
| T38 | QQAF | 71 tiêu chí baseline + type-specific extension, weighted score + Hard Gate | FIXED | Rubric có version và evidence; backend quyết định; expert validation cần thiết. |
| T39 | Evaluation strategy | Deterministic + blind solver + semantic verification + grouped QQAF | BENCHMARK EXP-13 | So cách nhóm tiêu chí, không được bỏ blind independence hay gate. |
| T40 | Refinement | Bounded targeted correction, immutable version mới | FIXED | Lưu lịch sử; mặc định tối đa 2 vòng tự sửa. |
| T41 | Human review | Authorized lecturer, checklist, immutable reviewed version | FIXED | Không AI approval, manual override hoặc bulk bypass. |
| T42 | Resource scheduling | Stage-based model load/unload, CPU retrieval/OCR, một LLM GPU | BENCHMARK EXP-14 | Giảm áp lực RAM/VRAM; thử bounded residency và batching. |
| T43 | Authentication | OIDC, Keycloak tuned là baseline thử nghiệm; provider local nhẹ hơn nếu đáp ứng đầy đủ IAM | BENCHMARK EXP-15 | OIDC chuẩn, offline sau bootstrap; không tự chế token protocol, không tin client claims về membership. |
| T44 | Authorization | RBAC + resource ownership + subject membership + organization scope | FIXED | Server-side policy từ database, kiểm tra mọi resource. |
| T45 | API | REST + OpenAPI + SSE, `/api/v3/*` | FIXED | Không `/api/v1/v3/*`; 202 + persistent jobs cho tác vụ dài. |
| T46 | Logging/Tracing | Structlog + OpenTelemetry | SELECTED | Structured logs, correlation, trace và metrics. |
| T47 | AI monitoring | Langfuse research/production profile nếu có ích | OPTIONAL | Prompt/inference/evaluation tracing; không bắt chạy trên Demo. |
| T48 | AI benchmarks | Custom evaluation + DeepEval nếu phù hợp + expert gold labels | SELECTED | Custom QQAF/metrics là chính, framework không thay chuyên gia. |
| T49 | Tests | Pytest + Vitest + Playwright + Locust | SELECTED | Unit, integration, browser, load, fault injection và reproducibility. |
| T50 | Deployment | Docker Compose, Nginx static/reverse proxy, Demo/Research/Production/Test profiles | FIXED | Toàn bộ runtime trong container; dependency health, volume, GPU và version pinning. |
| T51 | Release management | Latest stable tương thích, exact lockfiles, image digests/model revisions | FIXED | Không floating latest; security/compatibility/reproducibility trước version mới. |
| T52 | Data safety | Backup/restore, immutable version và exam snapshot, audit | FIXED | Không mất dữ liệu; không auto migrate legacy APPROVED thành COMPLETE. |

**So với Root V3:** giữ lõi Dual-LLM, QQAF, sư phạm, evidence-first, RAG và 32 business rules. Chọn Vite thay Next.js; khôi phục SQLAlchemy đi cùng psycopg; pgvector thay Qdrant ở baseline; explicit orchestration thay LangGraph; queue DB thay Celery có điều kiện; Ollama thay giao tiếp llama.cpp trực tiếp; MinHash và Langfuse trở thành lựa chọn có điều kiện. Không duy trì MongoDB/ChromaDB hay in-memory business fallback trong runtime chính thức.

## 3. Kiến trúc hệ thống

```mermaid
flowchart TD
    U[Giảng viên / Quản trị] --> F[Frontend React + Nginx]
    F -->|/api/v3| A[FastAPI Modular Monolith]
    F -->|OIDC| I[Identity Provider]
    A -->|Token verification| I
    A --> DB[(PostgreSQL + pgvector)]
    A --> S[(Object storage)]
    DB -->|Durable jobs| W[Persistent AI worker]
    W --> DB
    W --> S
    W --> D[Document parsing / OCR CPU]
    W --> R[Embedding / Reranking CPU]
    W --> L[Ollama GPU: Model A or Model B]
    A -->|SSE job events| F
```

Các block AI có thể cùng worker hoặc tách container theo ADR/resource benchmark. Không tạo hai authoritative storage. Auth có thể dùng database/schema riêng cùng PostgreSQL instance với credential riêng. Business DB là authority cho membership; object store là nơi giữ bytes với checksum/provenance. Model caches không phải business persistence.

## 4. Pipeline nghiệp vụ và AI

```mermaid
flowchart TD
    A[Upload / validate document] --> B[Canonical document + source spans]
    B --> C[Global knowledge map + index]
    C --> D[Generation blueprint]
    D --> E[Authorized evidence retrieval]
    E --> F[Generator A]
    F --> G[Persist DRAFT version]
    G --> H[Deterministic validation]
    H --> I[Answer-free independent retrieval]
    I --> J[Blind solver B / persist solution]
    J --> K[Compare key + semantic evidence + response verification]
    K --> L[Applicable QQAF evaluation]
    L --> M{Backend quality gate}
    M -->|PASS| N[AI_VERIFIED]
    M -->|Repairable| O[Bounded refinement]
    O -->|New immutable version| G
    M -->|Content fails / exhausted| P[AI_FAILED]
    M -->|Technical / incomplete| Q[Evaluation job error / retry]
    Q --> H
    N --> R[HUMAN_REVIEWING]
    R -->|Approve exact version| S[COMPLETE]
    R -->|Edit / revise| G
    R -->|Reject| T[REJECTED]
    S --> V[Active official bank]
    V --> X[Exam blueprint / assembly / immutable snapshot / export]
```

- Document: PDF, DOCX, MD, TXT; scan, bảng, công thức, code, nhiều cột, heading, tiếng Việt/Anh. Lưu source offsets/page/bbox khi thực sự tồn tại. Block không đọc được phải flagged, không suy diễn hoặc bỏ qua âm thầm. OCR sửa tay tạo version được index lại.
- Global knowledge map: bao phủ toàn bộ eligible blocks, atomic facts/definitions/procedures/conditions/examples/relations có evidence. Không dùng top-k toàn tài liệu làm toàn bộ knowledge map. CLO chính thức do người có thẩm quyền quản lý; AI đề xuất liên kết, không tự công nhận CLO.
- Retrieval: permission và source-version scope do server xác định trước truy xuất; child 300–500, parent 1000–1500 tokens, overlap ~10% nếu cần (tham số thử nghiệm). Dense top20, BM25/sparse top20, RRF k=60, rerank ~20, final ~3–5 evidence; tính token budget bằng tokenizer đúng model. RRF(d) = sum_i 1/(k + rank_i(d)). Corrective retrieval tối đa 2 lần baseline. Không có evidence đủ thì trả insufficiency, không làm giả trích dẫn.
- Generator A: blueprint -> knowledge -> evidence -> correct response -> stem/response/distractors -> rationale -> schema -> DRAFT. Backend cấp ID, map E1/E2 sang source spans thật. Structured decoding không thay semantic validation. Model không được trực tiếp ghi DB hoặc state.
- Evaluator B: independent retrieval trước blind solve; không truyền answer key, rationale, option correctness metadata, previous score hoặc query chứa key vào blind stage. Persist solution trước reveal. Verify từng response component, relevance, entailment, contradiction và sufficiency. Không lấy thiếu chứng cứ làm chứng minh sai, không lấy không mâu thuẫn làm chứng minh đúng. Dùng evidence truy xuất độc lập thực tế trong semantic và pedagogical checks, không chỉ dùng snippets Generator chọn.
- QQAF: deterministic checks trước, grouped model calls phù hợp context sau; backend xử lý N/A, UNKNOWN, severity, score. Refinement trả feedback có cấu trúc, tạo version mới rồi đánh giá lại toàn bộ điều kiện bắt buộc.

## 5. Loại câu hỏi và chuẩn sư phạm

| ID | Loại | Response và quy tắc chính |
|---|---|---|
| TYPE-01 | Single Best Answer | Chính xác một đáp án đúng/tốt nhất theo điều kiện, distractor hợp lý, mặc định 4 lựa chọn có cấu hình. |
| TYPE-02 | Multiple Response | Tập đáp án đúng xác định, mặc định ít nhất 2 đúng và 1 sai theo policy nội bộ; nêu rõ scoring. |
| TYPE-03 | True/False | Một mệnh đề có chân trị; False cần bằng chứng phản bác, không chỉ thiếu bằng chứng. |
| TYPE-04 | Fill-in-the-blank | Có vị trí điền và accepted responses, normalization/units rõ ràng; text-entry khác gap-match. |
| TYPE-05 | Matching | Mapping hợp lệ, chính sách reuse lựa chọn rõ, không ambiguity ngoài dự kiến. |
| TYPE-06 | Ordering | IDs duy nhất, permutation/precedence constraints, hỗ trợ thứ tự tương đương nếu hợp lệ. |
| TYPE-07 | Scenario-based | Stimulus đầy đủ + single/multiple response; không phải response interaction độc lập. |

Mỗi dạng phải có discriminated-union schema, validator, blind solver, scoring, applicability, UI, valid/invalid examples và export compatibility. Không ép mọi dạng đạt mọi Bloom. B1 Remember, B2 Understand, B3 Apply, B4 Analyze, B5 Evaluate, B6 Create; phân loại theo quá trình nhận thức thật, cả knowledge dimension (factual/conceptual/procedural/metacognitive). Lưu requested/generated/evaluated/approved riêng cho Bloom, CLO và difficulty. Predicted difficulty không phải empirical difficulty; empirical metrics NULL cho đến khi có dữ liệu người học. Không tự nhận dự án tuân thủ quy chế CTU nếu chưa có văn bản xác nhận.

## 6. QQAF và Quality Gate

71 tiêu chí trong Phụ lục A là baseline giữ nguyên ID, nội dung và severity từ Root V3. Mỗi criterion phải có definition, applicability, evidence requirement, deterministic/LLM/hybrid method, anchors 0–5, PASS/FAIL/UNKNOWN/N/A, source mapping, remediation, test. Type-specific extension dùng ID mới; không dùng lại ID cũ. Nguồn: DIRECTLY_SUPPORTED, ADAPTED, PROJECT_SPECIFIC, EXPERIMENTAL. Không tuyên bố rubric, trọng số hay ngưỡng là tiêu chuẩn quốc tế.

| Nhóm | Số tiêu chí | Trọng số |
|---|---:|---:|
| A — Chuyên môn | 10 | 25% |
| B — Grounding | 8 | 20% |
| C — Stem | 10 | 15% |
| D — Response/distractors | 15 | 15% |
| E — Sư phạm | 10 | 15% |
| F — Ngôn ngữ/công bằng | 10 | 5% |
| G — Kỹ thuật | 8 | 5% |
| Tổng | 71 | 100% |

Q = sum(w_g * S_g), S_g chuẩn hóa 0–100 từ ordinal anchors. Applicability do backend xác định; loại N/A đúng chính sách và chuẩn hóa lại group weights nếu cả nhóm N/A. UNKNOWN không được loại để tăng điểm; required missing/unknown làm evaluation incomplete (trừ khi có lỗi nội dung xác minh độc lập đủ kết luận fail). Không tạo final score giả khi đánh giá chưa hoàn tất. Anti-double-counting phải định nghĩa trước, không làm mất hard gate của bất kỳ tiêu chí nào. Schema criterion result yêu cầu ID, verdict, ordinal score khi áp dụng, evidence refs hoặc deterministic details, reason, issue code; severity lấy từ catalog/policy, không cho LLM tự hạ.

| Điều kiện (ưu tiên gate trước điểm) | Kết quả |
|---|---|
| Critical FAIL có bằng chứng | AI_FAILED cho version đó; có thể tạo version sửa mới trong retry budget |
| Critical UNKNOWN / required results thiếu / model lỗi | Không thông qua; evaluation incomplete/error hoặc retry, không gán sai chuyên môn chỉ vì lỗi kỹ thuật |
| Major unresolved | NEEDS_REVISION |
| Score <75, đánh giá hoàn chỉnh | AI_FAILED |
| 75 <= score <90 | NEEDS_REVISION |
| Score >=90 và tất cả hard gates đạt | AI_VERIFIED |
| Authorized lecturer review đúng version + checklist | COMPLETE |

Hard gates: correctness, answer uniqueness theo type, source validity, semantic entailment/sufficiency, scope, required response structure, no Critical/unknown Critical/unresolved Major, blind disagreement đã xử lý, exact version/rubric và authorization. Câu 99 điểm sai đáp án vẫn fail. Giữ rubric baseline v1; hiệu chỉnh trên calibration data, version mới, expert validation và chủ dự án xác nhận trước khi áp dụng policy sư phạm chính thức. Không hạ ngưỡng vì pass rate thấp.

## 7. Database design tổng kết

| Domain | Logical entities chính |
|---|---|
| identity | users, external_identities, roles, permissions, assignments |
| academic | organizations, programs, plos, subjects, subject_memberships, chapters, clos, clo_plo_mappings |
| document | documents, versions, blocks/sections, assets, source_spans, extraction_issues |
| knowledge/retrieval | knowledge_units, concepts, relations, evidence, CLO mappings, chunks, embeddings, embedding_profiles, index_versions |
| generation | plans, blueprint_items, generation_attempts |
| question | questions, question_versions, response_data/options, question_evidence, version knowledge mappings |
| evaluation | rubric_versions, criteria, applicability, evaluation_runs, criterion_results, issues |
| review/bank | review_assignments, human_reviews, revision_requests, bank_entries, sharing, suspensions |
| exam | exams, versions, blueprints, items, variants, exports |
| ai/operations | model_registry, model_profiles, prompt_versions, inference_runs, jobs, job_attempts, job_events, outbox, processed_events, status_history, audit_logs |

Logical model; Agent được gộp/tách bảng có lý do. Một business DB authoritative; raw file bytes ở object storage, metadata/hash ở DB. PostgreSQL JSONB phù hợp response type payload, không thay mọi quan hệ bằng JSON. FK/composite FK, unique/check, transactional service và database privileges bảo vệ invariants. RLS tùy ADR (không thay application auth). Không hardcode role do client cung cấp. Migrate Mongo/Chroma/GridFS sau backup và kiểm chứng restore/reconciliation, re-embed khi profile thay đổi. Có clean install và upgrade path, rollback, giữ snapshot đề thi lịch sử. Không dùng production in-memory degraded fallback.

```mermaid
erDiagram
    SUBJECT ||--o{ SUBJECT_MEMBERSHIP : has
    SUBJECT ||--o{ DOCUMENT : owns
    SUBJECT ||--o{ QUESTION : owns
    DOCUMENT ||--o{ DOCUMENT_VERSION : versions
    DOCUMENT_VERSION ||--o{ SOURCE_SPAN : contains
    DOCUMENT_VERSION ||--o{ KNOWLEDGE_UNIT : describes
    QUESTION ||--o{ QUESTION_VERSION : versions
    QUESTION_VERSION ||--o{ QUESTION_EVIDENCE : cites
    SOURCE_SPAN ||--o{ QUESTION_EVIDENCE : supports
    QUESTION_VERSION ||--o{ EVALUATION_RUN : evaluated
    RUBRIC_VERSION ||--o{ EVALUATION_RUN : uses
    EVALUATION_RUN ||--o{ CRITERION_RESULT : contains
    QUESTION_VERSION ||--o{ HUMAN_REVIEW : reviewed
    EVALUATION_RUN ||--o{ HUMAN_REVIEW : based_on
    QUESTION_VERSION ||--o{ BANK_ENTRY : approved
    EXAM_VERSION ||--o{ EXAM_ITEM : contains
    QUESTION_VERSION ||--o{ EXAM_ITEM : snapshots
```

ERD khái niệm, không phải DDL thực tế. Bắt buộc liên kết đúng cùng `question_version_id` giữa evaluation, review, approval, bank và exam. Content/version record bất biến; state/history cập nhật qua transition có audit. Chỉnh sửa tạo INSERT mới, không mutate object/version cũ. **Bank policy mặc định theo Root V3:** current_version_id = approved_version_id, COMPLETE, active, nguồn và evaluation/review hợp lệ, quyền hợp lệ. Nếu có revision chưa được duyệt thì chặn sử dụng vào đề thi mới; đề cũ giữ snapshot. Policy dùng approved version cũ trong khi sửa là thay đổi nghiệp vụ cần xác nhận riêng. Câu legacy APPROVED thiếu bằng chứng V3 giữ lịch sử nhưng không tự nâng COMPLETE.

## 8. API và worker

REST prefix duy nhất `/api/v3`. Resource groups: auth, users, organizations, programs, subjects, clos, plos, documents, knowledge, generation-plans, generation-jobs, questions, question-versions, evaluations, reviews, question-bank, exams, exam-blueprints, exports, jobs, audit-logs, admin/system. Health endpoints nội bộ và OIDC protocol endpoints được ngoại lệ. Không proxy rewrite để che namespace cũ. OpenAPI sinh từ actual routes, typed API client. Request/response validation, error catalog, pagination, optimistic concurrency, idempotency, authorization.

Tác vụ dài trả HTTP 202 + job_id/status_url/events_url. Job record persist trong transaction với request. Worker claim transaction ngắn, xử lý ngoài DB transaction; commit kết quả + job state + outbox atomically khi phù hợp, fence/token kiểm tra lúc ghi. Nếu Celery/Redis thắng EXP-02, DB vẫn authority cho job status/side effects; broker ack/retry/outbox phải qua fault tests. No fake DISPATCHED completion. Per-job exception isolation, heartbeat/recovery, retries bounded, graceful shutdown, unknown handler fail. SSE event ID, replay Last-Event-ID, heartbeat, terminal event, cancellation, authorization; không single yield hoặc fake progress.

Question states: DRAFT, AI_EVALUATING, AI_FAILED, NEEDS_REVISION, AI_VERIFIED, HUMAN_REVIEWING, COMPLETE, REJECTED, ARCHIVED. Evaluation technical outcome tách riêng: EVALUATION_INCOMPLETE/EVALUATION_ERROR. Jobs: QUEUED/RUNNING/RETRYING/PARTIALLY_COMPLETED/COMPLETED/FAILED/CANCEL_REQUESTED/CANCELLED/DEAD_LETTER. Cần transition matrix actor/guard/side effects, no direct status setter. Human review checklist thực sự xác nhận; từ chối có lý do; separation of duties đề xuất cho đề chính thức, cần xác minh policy CTU. Exam assembly chỉ lấy eligible versions; shuffle an toàn, immutable snapshots; PDF, DOCX, answer key, Moodle XML/GIFT theo compatibility, không fake publish.

## 9. Docker và phần cứng

| Service key | Demo container name | Vai trò |
|---|---|---|
| frontend | QBankCTU-frontend | Vite static build + Nginx |
| backend | QBankCTU-backend | FastAPI business/API |
| worker | QBankCTU-worker | Persistent job execution |
| postgres | QBankCTU-postgres | DB + pgvector |
| ollama | QBankCTU-ollama | Model A/B GPU |
| retrieval | QBankCTU-retrieval | CPU embedding/reranker, có thể gộp worker nếu thắng resource test |
| docling | QBankCTU-docling | CPU parser/OCR, có thể gộp worker nếu phù hợp |
| auth | QBankCTU-auth | Local OIDC |
| migrate | QBankCTU-migrate | One-shot schema migration |
| model-init | QBankCTU-model-init | One-shot model bootstrap/verification |
| optional profiles | QBankCTU-redis / qdrant / langfuse / storage / telemetry ... | Chỉ khi selected hoặc benchmark/research/production |

Compose project `qbankctu`, service keys lowercase, image nội bộ `qbankctu/backend:<version>`, label `com.qbankctu.component: "QBankCTU:backend"` tương ứng từng service. Dấu `:` không hợp lệ trong tên container; là tag separator trong image reference. Production scaling tránh fixed container_name. All runtime nằm trong Compose, không phụ thuộc host Ollama/Python/Node/Postgres. Host vẫn cần Docker Desktop, WSL2, NVIDIA driver. Chỉ frontend/gateway và auth endpoint cần thiết được publish, internal DNS cho dependencies. Persistent named volumes cho DB, artifacts, auth, models/cache, backup; one-shot migrate/model-init exit 0 đúng nghĩa; startup readiness + reconnect sau startup; liveness không đồng nhất readiness; worker health qua heartbeat/loop/database chứ không HTTP endpoint không tồn tại.

Demo thực tế i7-12700H, RTX3060 laptop 6GB VRAM, RAM 15.8GiB, Windows 11. Đo dung lượng disk trước build/download. Report cũ cho thấy peak RAM 15.57GiB khi chưa chạy đủ stack; không giả định full Compose sẽ vừa RAM. Mặc định GPU chỉ Ollama, concurrency 1, context 4096, generation batch 1–2, evaluation batch 1, OCR/embedding/reranker CPU; tải theo stage, đo residency/unload thực tế. Ưu tiên còn khoảng 2GiB RAM host trong demo workload (target, không cam kết). Nếu không đạt: lazy loading/process isolation, model nhỏ hơn, gộp services có ADR, không bỏ quality gates. Research/production telemetry nặng không chạy mặc định. Production proposed 16–24 CPU cores, 64–128GB RAM, 1 GPU 48GB (quantized/sequential tùy đo) hoặc 32+ cores, 128–256GB RAM, 2 GPU 80–96GB, 2–4TB NVMe, Linux; sizing phải tính weights/KV/runtime/concurrency và benchmark, không công bố capacity chưa đo.

## 10. Ma trận thực nghiệm quyết định công nghệ

| ID | Thí nghiệm | Đối chứng và dữ liệu | Chọn theo |
|---|---|---|---|
| EXP-01 | Vector DB | pgvector exact/HNSW vs Qdrant; corpus thật + scale fixtures, same embeddings/filters, exact ground truth | Filtered recall@K, p95, RAM, index time, permission correctness, ops complexity |
| EXP-02 | Queue | PostgreSQL queue vs Celery+Redis (hoặc mature alternative) cùng job workloads | No lost/duplicate side effects, fencing, crash recovery, p95 queue delay, RAM |
| EXP-03 | OCR | Docling-supported OCR vs PaddleOCR vs Tesseract trên VI/EN scan có transcript | CER/WER, reading order/table preservation, time/RAM |
| EXP-04 | Parsing | Docling vs native format-specific vs hybrid trên cùng files | Block/text/table/formula/code preservation, provenance, unsupported detection |
| EXP-05 | Embedding | BGE-M3 vs 1–2 model đa ngôn ngữ nhỏ phù hợp | Recall/MRR/nDCG, RAM, latency, language slices |
| EXP-06 | Lexical | BM25 vs BGE-M3 sparse, cùng query/evidence labels | Recall, MRR, latency, lexical coverage VI/EN |
| EXP-07 | Reranking | None vs always-on BGE vs adaptive | Evidence sufficiency, groundedness, p95/latency, abstention errors |
| EXP-08 | Chunking | Fixed-size vs structure-aware vs parent-child | Evidence completeness, cross-block recall, context budget |
| EXP-09 | RAG | Direct/naive/dense/BM25/hybrid/hierarchical/corrective/adaptive | Grounded answer accuracy, retrieval quality, valid yield, cost |
| EXP-10 | Generator | Qwen3 8B vs Qwen3.5 4B vs feasible model khác | Expert correctness/grounding/distractors, schema, yield, time/RAM |
| EXP-11 | Evaluator | Gemma 3 4B vs independent model candidates; same gold items | Critical recall, false acceptance/rejection, agreement, latency |
| EXP-12 | Dedup | Hash, lexical, MinHash, embedding và combinations; labeled duplicate/nonduplicate pairs | Precision/recall, false merge, latency/memory |
| EXP-13 | Judge strategy | Single-pass baseline vs independent multistage vs grouped QQAF | Accuracy, evidence, consistency, context/time; official pipeline must preserve blind independence |
| EXP-14 | Resource | Resident vs sequential/batched vs bounded residency in full Docker | Peak host/container RAM, VRAM, OOM, p95, valid questions/hour |
| EXP-15 | Auth | Keycloak tuned vs feasible local OIDC alternative có đủ account lifecycle/claims/security | Protocol correctness, auth security tests, resource overhead, usability |

Prioritize EXP-02/14/01/15 for integration; EXP-10/11/13 for quality; EXP-03–09/12 for data/RAG. Smoke tests before expensive runs. Use staged experiments, not Cartesian product. Same source/labels/model/checkpoint/prompt/seed/config where applicable; compare one factor at a time; repeat runs and record cold/warm. For retrieval include paraphrase, multi-hop/sections, similar terms, negation, missing/contradictory evidence, restricted scope, VI/EN, tables/formulas. Old 16-query test had equal recall and cannot prove advanced RAG advantage. Expand e.g. 100+ labeled queries and negative samples if available. For dedup include same topic but different cognitive task. For model accuracy, AI scores are not independent labels.

Decision procedure: (1) exclude any candidate violating fixed invariants, data security or critical quality; (2) compare correctness and reliability first, then resource/latency; (3) if equivalent within predeclared practical margins, pick simpler and cheaper to operate. Record confidence intervals/sample sizes and uncertainty; no arbitrary weighted aggregate can override a hard gate. Optional tie-break score weights: correctness 30%, reliability 25%, resource 15%, performance 10%, maintainability 10%, security 5%, scalability 5%; security also hard gate. Normalize anchored criteria before test; do not fabricate score. Missing gold labels => provisional selection only. Winner must become actual default runtime with ADR, not unused benchmark module.

## 11. Research validation and acceptance

Preserve Root E01–E08 research groups: direct generator; generator+RAG; advanced RAG; self-evaluation baseline; independent evaluator; +QQAF; +refinement; +human review. Separate same-model experimental baseline from official dual-LLM policy. Compare on paired samples, split by document/source into calibration and held-out; freeze rubric/prompts/thresholds before held-out. Record model digests, prompt/rubric IDs, raw outputs, retrieval traces, scripts, environment, errors and denominators.

Gold dataset goal 500 candidates: 250 valid, 50 wrong answer, 40 unintended correct answers, 40 ungrounded, 30 weak distractors, 30 wrong Bloom/CLO, 30 ambiguous/insufficient, 30 structural/other. These are proposed sampling strata, not actual gold labels. Two qualified reviewers independently label where feasible, adjudicate disagreement; synthetic fixtures/AI labels not human gold. No fake lecturer review or kappa. Live AI smoke then >=50 real generation attempts if feasible across 7 types/VI/EN; record valid yield and all failures, not only best examples.

| Metric | Proposed acceptance target (not achieved claim) |
|---|---:|
| Correct answer accuracy / Groundedness / Answer uniqueness | >=98% each |
| Distractor validity | >=95% |
| Critical error detection recall | >=95% |
| False acceptance (FN/(TP+FN), positive=defective) | <=2% |
| False rejection (FP/(FP+TN)) | <=10% |
| Semantic duplicate rate | <=2% |
| CLO / Bloom alignment | >=90% / >=85% |
| Blueprint compliance (feasible) | >=95% |
| AI-human Cohen's kappa (labeled data) | >=0.80 |
| Evidence reference resolution | >=99% |
| Language/schema on accepted set | 100% |
| Workflow/version integrity / access-control regression | 100% passed in mandatory suite |
| OOM/restart loop / unauthorized access / lost or duplicate committed side effects | 0 in defined acceptance workloads |

Report accepted-set error rate separately (FN/(FN+TN) for binary accepted set; explicitly handle abstentions), coverage and incomplete/error rates; do not drop UNKNOWN/abstention from denominators silently. CI with appropriate method (e.g. Wilson for independent proportions, clustered resampling by document when suitable); small samples cannot support strong claims even with 100% point estimate. Report p50/p95, TTFT, TPS, stage/end-to-end latency, RAM/VRAM, valid yield, completed per hour, human approval/modification/review time; do not equate TPS with end-to-end speed. No empirical difficulty/CTT claims without learner data.

Hard release gates: actual /api/v3 namespace, real containerized end-to-end, real DB and persistence after restart, worker stability and recovery, no P0, no auth/approval bypass, immutable versions, real independent models, all applicable criteria evaluated, seven types supported/tested, correct export mapping. Status levels separately: IMPLEMENTATION_COMPLETE, INTEGRATION_COMPLETE, DOCKER_READY, DEMO_READY, RESEARCH_VALIDATED, PRODUCTION_READY. A demo test reviewer is not expert validation; formal exam use requires institutional policy and professional validation.

## 12. Reference starting register

Use primary/official sources first; record verified metadata, version, exact section/page, access level and supported claim. The following are starting sources, not proof of every criterion or the effectiveness of this system. Agent must independently verify full texts and complete criterion/type mapping. No invented citations.

| Topic | Source / starting URL | Use / limitation |
|---|---|---|
| MCQ item writing | Haladyna, Downing & Rodriguez (2002), https://doi.org/10.1207/S15324818AME1503_5 | Classroom MCQ guidelines, not all 71 QQAF criteria |
| Item writing | https://www.nbme.org/institutions/nbme-item-writing-guide/ | Health sciences; adaptation to other subjects must be justified |
| MCQ | https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/designing-multiple-choice-questions | Practical higher-ed stem/distractor guidance |
| Question types | https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/exam-questions-types-characteristics-and-suggestions | Type characteristics, not fixed mandatory taxonomy |
| Validity/fairness | https://www.testingstandards.net/ | AERA/APA/NCME standards; no claim of certification |
| Bloom | Anderson & Krathwohl (2001), *A Taxonomy for Learning, Teaching, and Assessing*; Krathwohl (2002), *A Revision of Bloom's Taxonomy: An Overview* | Verify bibliographic details and relevant text |
| CLO alignment | Biggs (1996), https://doi.org/10.1007/BF00138871 | Constructive alignment |
| ECD | Mislevy et al., original ECD publications | Locate primary source; partial adaptation is not full ECD |
| Interoperability | https://www.1edtech.org/standards/qti/index | Response interactions/scoring exchange, not pedagogical certification |
| RAG | Lewis et al. (2020), https://proceedings.neurips.cc/ | Original RAG, not proof this implementation wins |
| RRF | Cormack et al. (2009), https://doi.org/10.1145/1571941.1572114 | Rank fusion |
| BM25 | Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond* | Verify exact publication details |
| BGE-M3 | https://arxiv.org/abs/2402.03216 ; https://huggingface.co/BAAI/bge-m3 | Model method/card, verify revisions |
| Reranker | https://huggingface.co/BAAI/bge-reranker-v2-m3 | Model card, not independent local quality benchmark |
| Docling | https://docling-project.github.io/docling/ ; https://arxiv.org/abs/2408.09869 | Parsing, supported backends |
| LLM judge | Zheng et al. (2023), *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* | Bias/reasoning limits; benchmark not transferable automatically |
| PostgreSQL queue | https://www.postgresql.org/docs/current/sql-select.html | SKIP LOCKED queue use; not full reliability solution |
| pgvector | https://github.com/pgvector/pgvector | ANN indexes and filtered query trade-offs |
| SQLAlchemy | https://docs.sqlalchemy.org/en/20/dialects/postgresql.html | PostgreSQL/psycopg dialect |
| Celery | https://docs.celeryq.dev/en/stable/userguide/tasks.html | Ack/idempotency caveats |
| Docker | https://docs.docker.com/compose/how-tos/project-name/ ; https://docs.docker.com/compose/how-tos/startup-order/ ; https://docs.docker.com/compose/how-tos/gpu-support/ | Naming, dependencies, GPU |
| OR-Tools | https://developers.google.com/optimization/cp/cp_solver | CP-SAT |
| Ollama | https://docs.ollama.com/ | Runtime API/model lifecycle; verify current docs |
| Security | https://owasp.org/ ; https://openid.net/developers/specs/ | ASVS/API/LLM risks and OIDC |
| CTU policy | Official CTU/MOET documents applicable to actual program | Needs institutional confirmation if nonpublic |

The technical source checks support capabilities, not a claim that any technology has already won on QBankCTU. The final version pins and selected experimental winners must be established on actual environment.

## Phụ lục A — Canonical QQAF Root V3 (71 tiêu chí)

## **2.1. Nhóm A — Tính chính xác chuyên môn**

| ID  | Tiêu chí đánh giá                                           | Mức độ |
| --- | ---------------------------------------------------------------- | --------- |
| A01 | Nội dung câu hỏi chính xác về kiến thức                  | Critical  |
| A02 | Đáp án được đánh dấu đúng thực sự đúng            | Critical  |
| A03 | Không có đáp án đúng ngoài dự kiến                     | Critical  |
| A04 | Không có kiến thức sai lệch                                 | Critical  |
| A05 | Không mâu thuẫn với tài liệu nguồn                        | Critical  |
| A06 | Giải thích phù hợp với đáp án                            | Critical  |
| A07 | Công thức và phép tính chính xác                          | Critical  |
| A08 | Thuật ngữ chuyên ngành chính xác                           | Major     |
| A09 | Đơn vị đo lường chính xác                                | Major     |
| A10 | Các giả định và điều kiện được xác định đầy đủ | Critical  |

## **2.2. Nhóm B — Tính bám sát tài liệu**

| ID  | Tiêu chí đánh giá                                    | Mức độ |
| --- | --------------------------------------------------------- | --------- |
| B01 | Có bằng chứng từ tài liệu gốc                      | Critical  |
| B02 | Bằng chứng hỗ trợ đáp án đúng                    | Critical  |
| B03 | Không tự bổ sung kiến thức ngoài phạm vi cho phép | Critical  |
| B04 | Trích dẫn đúng vị trí tài liệu                    | Critical  |
| B05 | Không xuyên tạc ý nghĩa tài liệu                   | Critical  |
| B06 | Không bỏ qua điều kiện quan trọng trong nguồn      | Critical  |
| B07 | Câu hỏi thuộc chủ đề được yêu cầu              | Major     |
| B08 | Nội dung kiểm tra có ý nghĩa học tập               | Major     |

## **2.3. Nhóm C — Chất lượng thân câu hỏi (Stem)**

| ID  | Tiêu chí đánh giá                                     | Mức độ |
| --- | ---------------------------------------------------------- | --------- |
| C01 | Câu hỏi rõ ràng, không mơ hồ                        | Critical  |
| C02 | Xác định được vấn đề cần giải quyết            | Major     |
| C03 | Có đủ thông tin để trả lời                         | Critical  |
| C04 | Không chứa thông tin thừa gây nhiễu                  | Minor     |
| C05 | Không sử dụng phủ định kép                          | Major     |
| C06 | Hạn chế câu hỏi phủ định không cần thiết         | Major     |
| C07 | Không tiết lộ đáp án trong thân câu hỏi           | Critical  |
| C08 | Không phụ thuộc vào câu hỏi khác ngoài thiết kế  | Major     |
| C09 | Ngôn ngữ phù hợp đối tượng người học            | Major     |
| C10 | Kiểm tra được kiến thức hoặc năng lực xác định | Major     |

Áp dụng thêm kỹ thuật **Cover-the-options Test**: che các lựa chọn đi và kiểm tra xem người có kiến thức có thể xác định được vấn đề cần trả lời hay không.

## **2.4. Nhóm D — Chất lượng các lựa chọn và đáp án nhiễu**

| ID | Tiêu chí đánh giá | Mức độ |
| --- | ----------------------------------------------------------------------- | --------- |
| D01 | Số lượng lựa chọn đúng cấu hình | Critical |
| D02 | Số lượng đáp án đúng phù hợp dạng câu hỏi | Critical |
| D03 | Các lựa chọn không trùng lặp | Critical |
| D04 | Các đáp án nhiễu hợp lý | Major |
| D05 | Các đáp án nhiễu liên quan đến chủ đề | Major |
| D06 | Các lựa chọn cùng loại hoặc cùng phương diện | Major |
| D07 | Không có lựa chọn chồng lấn gây nhiều đáp án đúng | Critical |
| D08 | Không có dấu hiệu ngữ pháp tiết lộ đáp án | Major |
| D09 | Đáp án đúng không nổi bật bất thường về độ dài | Major |
| D10 | Không có đáp án nhiễu vô lý, dễ loại bỏ | Major |
| D11 | Hạn chế từ tuyệt đối tạo dấu hiệu đoán đáp án | Minor |
| D12 | Không sử dụng lựa chọn kết hợp gây đoán mò | Major |
| D13 | Hạn chế tất cả các đáp án trên hoặc không có đáp án nào | Major |
| D14 | Mỗi đáp án nhiễu có lý do xác định được tại sao sai | Major |
| D15 | Thứ tự lựa chọn phù hợp khi có giá trị số hoặc trình tự | Minor |

## **2.5. Nhóm E — Giá trị sư phạm**

| ID  | Tiêu chí đánh giá                                          | Mức độ |
| --- | --------------------------------------------------------------- | --------- |
| E01 | Phù hợp mục tiêu học tập                                  | Critical  |
| E02 | Phù hợp chuẩn đầu ra được cung cấp                     | Critical  |
| E03 | Đúng cấp độ tư duy Bloom yêu cầu                        | Major     |
| E04 | Phù hợp trình độ người học                              | Major     |
| E05 | Phù hợp độ khó dự kiến                                   | Major     |
| E06 | Kiểm tra kiến thức có ý nghĩa                             | Major     |
| E07 | Không chỉ kiểm tra chi tiết vụn vặt không cần thiết    | Major     |
| E08 | Không đánh đố người học                                 | Major     |
| E09 | Độ khó đến từ kiến thức, không phải cách diễn đạt | Major     |
| E10 | Phù hợp mục đích kiểm tra hoặc thi cử                   | Major     |

## **2.6. Nhóm F — Ngôn ngữ, công bằng và khả năng tiếp cận**

| ID  | Tiêu chí đánh giá                                                | Mức độ |
| --- | --------------------------------------------------------------------- | --------- |
| F01 | Đúng chính tả                                                     | Minor     |
| F02 | Đúng ngữ pháp                                                     | Minor     |
| F03 | Diễn đạt tự nhiên                                                | Minor     |
| F04 | Không sử dụng từ ngữ đa nghĩa gây nhầm lẫn                  | Major     |
| F05 | Thuật ngữ nhất quán                                               | Major     |
| F06 | Không có thiên kiến không liên quan đến nội dung học tập   | Major     |
| F07 | Không có nội dung phân biệt đối xử                            | Critical  |
| F08 | Không đòi hỏi kiến thức văn hóa ngoài mục tiêu đánh giá | Major     |
| F09 | Bảng biểu, hình ảnh và công thức dễ đọc                     | Major     |
| F10 | Đúng ngôn ngữ được yêu cầu                                   | Major     |

## **2.7. Nhóm G — Tính toàn vẹn kỹ thuật**

| ID  | Tiêu chí đánh giá                              | Mức độ |
| --- | --------------------------------------------------- | --------- |
| G01 | Đúng cấu trúc JSON Schema                       | Critical  |
| G02 | Đầy đủ trường dữ liệu bắt buộc            | Critical  |
| G03 | Đáp án tham chiếu đúng lựa chọn             | Critical  |
| G04 | Metadata và nguồn tham chiếu hợp lệ            | Critical  |
| G05 | Không trùng lặp với câu hỏi trong ngân hàng | Major     |
| G06 | Không chứa placeholder hoặc dữ liệu giả       | Critical  |
| G07 | Không chứa chỉ thị prompt injection             | Critical  |
| G08 | Có thể truy vết model và phiên bản tài liệu | Critical  |

## Phụ lục B — Canonical Business Rules Root V3 (32 quy tắc)

| ID     | Quy tắc nghiệp vụ                                                              |
| ------ | --------------------------------------------------------------------------------- |
| BR-001 | Generator chỉ được tạo câu hỏi ở trạng thái DRAFT.                      |
| BR-002 | Generator không được tự phê duyệt câu hỏi.                               |
| BR-003 | Evaluator phải sử dụng model khác Generator.                                  |
| BR-004 | Evaluator không được sửa trực tiếp nội dung câu hỏi.                    |
| BR-005 | Evaluator phải đánh giá theo rubric có version.                              |
| BR-006 | Mỗi lần đánh giá phải lưu báo cáo riêng.                                |
| BR-007 | Có lỗi Critical thì không được chuyển AI_VERIFIED.                        |
| BR-008 | Còn lỗi Major thì phải xử lý trước khi thông qua.                        |
| BR-009 | AI không được chuyển câu hỏi sang COMPLETE.                                |
| BR-010 | Chỉ giảng viên có quyền mới được phê duyệt.                            |
| BR-011 | Chỉ câu hỏi AI_VERIFIED còn hiệu lực kiểm định mới được phê duyệt. |
| BR-012 | Chỉnh sửa nội dung làm mất hiệu lực kiểm định trước đó.             |
| BR-013 | Câu hỏi sau khi sửa phải được kiểm định lại.                           |
| BR-014 | Không được ghi đè lịch sử phiên bản.                                    |
| BR-015 | Không được ghi đè báo cáo kiểm định cũ.                               |
| BR-016 | Mỗi câu hỏi phải có nguồn tài liệu xác minh được.                     |
| BR-017 | Không được tạo câu hỏi ngoài phạm vi kiến thức cho phép.              |
| BR-018 | Không được sinh câu hỏi mẫu thay thế khi AI lỗi.                         |
| BR-019 | Không được tạo câu hỏi trùng lặp chỉ để đủ số lượng.             |
| BR-020 | Số lần tự sửa phải có giới hạn.                                           |
| BR-021 | Giảng viên từ chối phải ghi rõ lý do.                                      |
| BR-022 | Phê duyệt phải lưu người thực hiện và thời điểm.                      |
| BR-023 | Chỉ câu hỏi COMPLETE còn hiệu lực mới được sử dụng tạo đề thi.     |
| BR-024 | Câu hỏi đã sử dụng trong đề thi phải giữ nguyên snapshot.              |
| BR-025 | Không xóa vật lý phiên bản câu hỏi đang được đề thi tham chiếu.    |
| BR-026 | Độ khó dự kiến và độ khó thực nghiệm phải lưu riêng.                |
| BR-027 | Không tự động thay đổi đáp án đúng sau khi phê duyệt.                |
| BR-028 | Mọi chuyển trạng thái phải được backend xác thực.                       |
| BR-029 | Không sử dụng điểm chất lượng giả lập.                                  |
| BR-030 | Tài liệu và câu hỏi phải được kiểm soát quyền truy cập.              |
| BR-031 | Phê duyệt phải kiểm tra đúng phiên bản đã được AI đánh giá.       |
| BR-032 | Không được phê duyệt phiên bản đã bị thay đổi đồng thời.          |

Các quy tắc bổ sung về job, Docker, API, authorization, evidence, versioning và acceptance trong tài liệu này làm rõ cách thực hiện; không thay thế 32 quy tắc gốc.
