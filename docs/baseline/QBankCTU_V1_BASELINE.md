# QBankCTU V1 — Baseline kiến trúc, nghiệp vụ và nghiệm thu

**Baseline ID đề xuất:** `QBANKCTU-V1`  
**Phiên bản baseline mới:** V1.0 — 24/12/2026 (reset naming; không phải xóa lịch sử)  
**Tên sản phẩm/active baseline:** QBankCTU V1. Legacy technical identity `QBankCTU V3.1`, API `/api/v3`, migration IDs, historical catalog/model/registry IDs retained for traceability and compatibility until an explicit tested migration; không mass-replace.  
**Trạng thái:** `SPECIFICATION_PROPOSED / OWNER_REVIEW_REQUIRED / NOT_INSTALLED`. Các yêu cầu từ 43 câu trả lời của chủ dự án đã được xác nhận; các ngưỡng và phương án kỹ thuật mới ghi PROPOSED chưa được phê duyệt để chạy chính thức. Không phải receipt, G00 PASS, lệnh mở khóa hoặc chứng nhận hệ thống đã thực thi.

## 1. Mục tiêu, thứ tự ưu tiên và hiệu lực

QBankCTU là hệ thống ngân hàng câu hỏi phục vụ giảng dạy và thi cử, đầy đủ nghiệp vụ V3, không phải nền tảng tổ chức thi trực tuyến. Hỗ trợ mọi học phần có định dạng/dạng nội dung nằm trong capability đã kiểm chứng; VI/EN. Cấu trúc dữ liệu (CTDL) là tập thực nghiệm chính, không phải giới hạn nghiệp vụ. Bổ sung Toán, Kinh tế/Kế toán, Pháp luật, Sinh học. Không sửa code, query template, rubric hoặc parser theo tên học phần. Cho phép tài liệu, CLO, thuật ngữ, metadata và cấu hình khai báo có version, validation, scope và audit. Chưa kiểm chứng một lĩnh vực không đồng nghĩa không hỗ trợ lĩnh vực đó về mặt thiết kế; không tuyên bố chính xác tuyệt đối ngoài mẫu đã kiểm thử.

Mục tiêu là hệ thống hoàn chỉnh, demo/NCKH trên laptop hiện tại và có đường mở rộng server. AI inference, OCR, embedding và retrieval local; không gọi cloud LLM, không chuyển dữ liệu học liệu ra API bên ngoài. Internet có thể dùng ở bước chuẩn bị model, dependency, tài liệu nghiên cứu công khai có kiểm soát, không là runtime dependency của pipeline AI.

Thứ tự quyết định: nghiệp vụ, correctness, security, provenance, toàn vẹn phiên bản, độc lập kiểm định và tài nguyên là hard constraints; chất lượng và latency có ngưỡng độc lập, không bù trừ bằng điểm tổng hợp. Chỉ chọn ứng viên đạt toàn bộ gate, sau đó ưu tiên hiệu năng, bảo trì và độ phức tạp. Không có ứng viên đạt thì FAIL/BLOCKED, phân tích và cải tiến trong ngân sách mới được đăng ký; không giảm ngưỡng sau khi thấy kết quả.

- FIXED: yêu cầu đầu ra/invariant chủ dự án đã xác nhận.
- SELECTED: cấu hình khởi điểm được ưu tiên; Agent có thể thay thế bằng ADR và bằng chứng trong phạm vi đã duyệt.
- BENCHMARK: phải có thực nghiệm mới phù hợp hoặc bằng chứng cũ còn hiệu lực; không gọi ứng viên là winner trước khi nghiệm thu.
- OPTIONAL: chỉ kích hoạt nếu lợi ích đo được.
- DEFERRED: không phải đã hoàn thành; có điều kiện quay lại.
- PROPOSED: quyết định kỹ thuật/ngưỡng mới trong tài liệu này cần duyệt/đăng ký trước khi nghiệm thu.

Nguồn ưu tiên cho baseline mới: 37 câu trả lời chính và 6 xác nhận bổ sung của owner > các điều khoản mới được ghi rõ tại tài liệu này sau phê duyệt > các yêu cầu V3 còn hiệu lực. V3.2 Dense-only và QQAF V1.1 không còn là mặc định bắt buộc của thiết kế mới. Mọi registry, receipt và verdict lịch sử giữ nguyên. Không dùng tài liệu này để vượt Guard hiện hành. Nếu phát hiện mâu thuẫn với một nghiệp vụ hoặc gate đã duyệt, dừng phần bị ảnh hưởng, ghi issue/ADR và xin quyết định trước khi thay đổi policy.

### 1.1 Invariant mới làm rõ (không thay thế BR-001–032)

| ID | Yêu cầu nghiệm thu |
|---|---|
| F01 | Thêm học phần mới bằng dữ liệu/cấu hình, cùng binary/prompt template/engine dùng chung; không sửa code chuyên môn học phần. |
| F02 | VI/EN, PDF/DOCX/MD/TXT; text, layout, bảng, công thức, code, ảnh/sơ đồ/biểu đồ có bằng chứng xác minh. |
| F03 | Đủ 7 loại, đầy đủ workflow, 23 route và chức năng V3 còn hiệu lực, exam/export. |
| F04 | AI chạy local; một LLM GPU đồng thời trên laptop; không cloud fallback. |
| F05 | Generator A và Evaluator B là hai checkpoint độc lập; answer-free blind solve và evidence retrieval độc lập. |
| F06 | Tất cả câu hỏi/đáp án/chứng cứ đủ điều kiện, đúng version, quyền, nguồn và nội dung. |
| F07 | Hai chế độ scope: danh sách document versions được giao hoặc toàn bộ eligible documents của học phần được cấp quyền; mặc định scope được giao, không Internet evidence. |
| F08 | Cách ly phần lỗi và phụ thuộc bắc cầu; không sinh từ nội dung không đáng tin cậy. |
| F09 | OCR/KU chỉnh sửa tạo version mới, reindex; immutable item/evaluation/review/exam snapshot. |
| F10 | Backend là authority applicability, verdict, quality gate, state; không để LLM sửa DB/state. |
| F11 | Giảng viên có quyền duyệt exact version; không override hard gates, không AI approval. |
| F12 | Trả kết quả thiếu số lượng có lý do; không mẫu canned, không bypass, không hidden retries. |
| F13 | Refinement tối đa 2 vòng theo baseline kế thừa; lỗi kỹ thuật riêng. |
| F14 | Duplicate detection trước verified/admission, không false merge hoặc duplicate quota. |
| F15 | ACL, subject/org ownership, version, revocation, backup và audit fail-closed. |
| F16 | Quality + latency + resource gates độc lập, prereg trước holdout, báo cáo tất cả attempts. |
| F17 | Giữ mục tiêu RESEARCH_VALIDATED V3, 500 gold/two experts; demo không tự thành nghiên cứu. |
| F18 | Bảo toàn kết quả FAIL, evidence, dữ liệu và lịch sử quyết định. |

### 1.2 Phạm vi quyết định còn mở

Tên V1, tên trạng thái PARTIALLY_READY, cấu hình khởi điểm, số mẫu và giới hạn latency mới là đề xuất của người soạn (không phải yêu cầu owner đã chọn số cụ thể). Catalog ứng viên QQAF mới đã có 53 tiêu chí tại ../quality/QQAF_Catalog.json, chưa phê duyệt chuyên gia; không mặc định score cutoffs 75/90. RAG và model chưa có winner. Ngưỡng mới ở §6, §7, §10 được owner duyệt trước khi dùng; calibration dùng dữ liệu tách biệt, không sửa gate trên holdout. Chưa cấp ngân sách thực thi ngoài 88 lượt PERF đã thống nhất về thiết kế; hiện chưa có quyền chạy thực tế trong baseline lịch sử.

## 2. Bảng tổng kết công nghệ và phương pháp

| ID | Thành phần | Cấu hình khởi điểm / phương pháp | Trạng thái | Lý do / điều kiện quyết định |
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
| T17 | Parsing | Docling + native parser, content-specific adapters | BENCHMARK EXP-04 | Giữ layout, text, bảng, công thức, code, ảnh, locator; fail-closed theo block và dependency. |
| T18 | OCR | Docling/Tesseract VI/EN CPU hiện chọn; PaddleOCR/ứng viên local nếu cần | BENCHMARK EXP-03 | Đo CER/WER, reading order, rich content, time/RAM; không OCR lại lớp text tốt. |
| T19 | Knowledge intelligence | Atomic Knowledge Units + Global Knowledge Map + CLO mapping + dependency/eligibility | FIXED capability | Accounting toàn bộ block, source-backed KU recall, không bịa CLO hoặc quan hệ. |
| T20 | Chunking | Structure-aware parent-child, token-aware, chỉ eligible segments | BENCHMARK EXP-08 | Giữ lineage; thử cách phân đoạn nếu lợi ích đo được. |
| T21 | Embedding | BAAI/bge-m3, CPU Demo, profile vector/version | BENCHMARK EXP-05 | Đa ngôn ngữ; so model nhỏ hơn nếu RAM/tốc độ tốt hơn mà giữ chất lượng. |
| T22 | Lexical/sparse | BM25 vs BGE-M3 sparse | BENCHMARK EXP-06 | Tùy nhu cầu, không phụ thuộc học phần; không ép lexical luôn chạy. |
| T23 | Fusion | RRF, chỉ khi kết hợp retrieval được chọn | OPTIONAL | Có thể thay bằng phương pháp đã kiểm chứng; không giả định luôn cải thiện. |
| T24 | Reranker | BGE-reranker-v2-m3; none/conditional/always-on comparator | BENCHMARK EXP-07 | Chỉ chọn nếu qua cả quality/latency/resource gates. |
| T25 | RAG | Direct evidence khi đã đủ; Dense, Hybrid, Hierarchical Corrective, Adaptive là ứng viên | BENCHMARK EXP-09N | Không chốt winner; so sánh giới hạn, đa lĩnh vực và downstream question quality. |
| T26 | Generation/exam planning | OR-Tools CP-SAT | SELECTED | Ràng buộc số lượng, CLO, Bloom, coverage, score; so exact solver nếu cần. |
| T27 | Generator Demo | Qwen3.5-4B GGUF Q4_K_M là ứng viên hiện có | BENCHMARK EXP-10 | Có thể thay model local theo bằng chứng, giữ checkpoint độc lập với B. |
| T28 | Evaluator Demo | Gemma 3 4B IT GGUF Q4_K_M là ứng viên hiện có | BENCHMARK EXP-11 | So model khác checkpoint/family khả thi; false acceptance/critical recall/VI-EN và latency. |
| T29 | Dual-LLM | Hai checkpoint độc lập, ưu tiên khác model family | FIXED | Hạn chế tự chấm; không đảm bảo lỗi độc lập tuyệt đối. |
| T30 | Local serving | Ollama trong Docker (llama.cpp là đối chứng nếu có lợi) | SELECTED | Quản lý model và lifecycle; constrained output khi runtime hỗ trợ. |
| T31 | Production serving | vLLM hoặc runtime local thích hợp trên server | DEFERRED / BENCHMARK | Không tải model lớn trên laptop; pin model tồn tại/license và đo workload trên hạ tầng thật. |
| T32 | Generation | Evidence-first multi-stage, structured JSON Schema, type-specific validators | FIXED | Sinh từ kiến thức/bằng chứng; không canned fallback. Có thể gộp inference calls. |
| T33 | Distractors | Misconception-based, concept confusion, condition/step errors | FIXED capability | Có rationale vì sao sai; phân biệt misconception quan sát được và giả thuyết AI. |
| T34 | Answer verification | Answer-free independent retrieval + evidence-grounded blind solver | FIXED | Lưu lời giải trước khi reveal key; verify từng response component. |
| T35 | Math | SymPy + deterministic checks trong phạm vi hỗ trợ | SELECTED | Kiểm tra chính xác khi có thể; không coi lỗi parse là sai toán; không eval code tùy ý. |
| T36 | Deduplication | SHA-256 + MinHash/LSH (khi có lợi) + RapidFuzz + BGE-M3 | BENCHMARK EXP-12 | Exact hash, candidate retrieval, lexical và semantic khác vai trò; không ép mọi bước trên mọi câu. |
| T37 | Pedagogy | Revised Bloom, official CLO alignment, predicted difficulty | FIXED | Không gán Bloom theo động từ; không bịa độ khó thực nghiệm. |
| T38 | QQAF | Catalog mới, common + type-specific, evidence/anchors/applicability/hard gates versioned | BENCHMARK / FIXED capability | Thiết kế lại toàn bộ; QQAF V1.1 lưu lịch sử; không cố định 71/75/90 hoặc trọng số. Owner duyệt policy mới. |
| T39 | Evaluation strategy | Deterministic + independent blind solver + claim verification + rubric mới | BENCHMARK EXP-13 | Grouping/batching tối ưu có bằng chứng; giữ independence và hard gates. |
| T40 | Refinement | Bounded targeted correction, immutable version mới | FIXED | Lưu lịch sử; mặc định tối đa 2 vòng tự sửa. |
| T41 | Human review | Authorized lecturer, checklist, immutable reviewed version | FIXED | Không AI approval, manual override hoặc bulk bypass. |
| T42 | Resource scheduling | Stage-based model load/unload, CPU retrieval/OCR, một LLM GPU | BENCHMARK EXP-14 | Giảm áp lực RAM/VRAM; thử bounded residency và batching. |
| T43 | Authentication | OIDC, Keycloak tuned là baseline thử nghiệm; provider local nhẹ hơn nếu đáp ứng đầy đủ IAM | BENCHMARK EXP-15 | OIDC chuẩn, offline sau bootstrap; không tự chế token protocol, không tin client claims về membership. |
| T44 | Authorization | RBAC + resource ownership + subject membership + organization scope | FIXED | Server-side policy từ database, kiểm tra mọi resource. |
| T45 | API | REST + OpenAPI + SSE, `/api/v3/*` | FIXED | Không `/api/v1/v3/*`; 202 + persistent jobs cho tác vụ dài. |
| T46 | Logging/Tracing | Structlog + OpenTelemetry | SELECTED | Structured logs, correlation, trace và metrics. |
| T47 | AI monitoring | Langfuse research/production profile nếu có ích | OPTIONAL | Prompt/inference/evaluation tracing; không bắt chạy trên Demo. |
| T48 | AI benchmarks | Custom evaluation + expert gold, công cụ bổ trợ tùy chọn | SELECTED | Gold 500, hai chuyên gia, nghiên cứu tách demo; không dùng AI labels làm human gold. |
| T49 | Tests | Pytest + Vitest + Playwright + Locust | SELECTED | Unit, integration, browser, load, fault injection và reproducibility. |
| T50 | Deployment | Docker Compose, Nginx static/reverse proxy, Demo/Research/Production/Test profiles | FIXED | Toàn bộ runtime trong container; dependency health, volume, GPU và version pinning. |
| T51 | Release management | Latest stable tương thích, exact lockfiles, image digests/model revisions | FIXED | Không floating latest; security/compatibility/reproducibility trước version mới. |
| T52 | Data safety | Backup/restore, immutable version và exam snapshot, audit | FIXED | Không mất dữ liệu; không auto migrate legacy APPROVED thành COMPLETE. |


Không bắt buộc chạy thêm MongoDB, ChromaDB, Qdrant, Redis, Elasticsearch, GraphRAG hoặc model router riêng. Chỉ bổ sung nếu có bằng chứng và ADR. BGE-M3 CPU 1024 chiều, PG17/pgvector, Qwen3.5-4B, Gemma3 4B là điểm xuất phát có điều kiện, không phải winner. Các pin version, digest, license, migration, test và model profile phải xác minh khi chọn.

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
    W --> R[Embedding / optional reranking CPU]
    W --> L[Ollama GPU: Model A or Model B]
    A -->|SSE job events| F
```

Các block AI có thể cùng worker hoặc tách container theo ADR/resource benchmark. Không tạo hai authoritative storage. Auth có thể dùng database/schema riêng cùng PostgreSQL instance với credential riêng. Business DB là authority cho membership; object store là nơi giữ bytes với checksum/provenance. Model caches không phải business persistence.

## 4. Pipeline nghiệp vụ, dữ liệu và trạng thái

```mermaid
flowchart TD
 A[Upload PDF DOCX MD TXT] --> B[Canonical extraction and OCR]
 B --> C[Block/span quality + dependency closure]
 C -->|eligible| D[Versioned KU + parent-child + indexes]
 C -->|ineligible| E[Quarantine + lecturer warning]
 E -->|correction| B
 D --> F[READY or PARTIALLY_READY + verified retrieval]
 F --> G[Blueprint and scoped evidence planner]
 G --> H[Generator A: DRAFT version]
 H --> I[Deterministic checks]
 I --> J[Answer-free evidence + independent blind solve B]
 J --> K[Persist blind solution before key reveal]
 K --> L[Semantic + rubric + duplicate checks]
 L --> M{Backend gates}
 M -->|repairable| N[Bounded refinement: new version]
 N --> H
 M -->|technical incomplete| O[Job error or bounded retry]
 M -->|nonrepairable/exhausted| P[AI_FAILED]
 M -->|pass| Q[AI_VERIFIED]
 Q --> R[HUMAN_REVIEWING]
 R -->|edit or revise| H
 R -->|reject with reason| S[REJECTED]
 R -->|approve exact evaluated version| T[COMPLETE]
 T --> U[Active official bank]
 U --> V[Exam blueprint / variants / immutable snapshot / export]
```

- Giữ 9 question states và job states của §8. DRAFT không phải câu hợp lệ để vào bank. Sửa/review lại tạo version mới, evaluation trước không còn hiệu lực cho version mới. LLM không có quyền phê duyệt hay ghi trực tiếp state. `AI_VERIFIED` là gate kỹ thuật/quality, `COMPLETE` cần giảng viên.
- Quy trình generator: feasible blueprint -> knowledge and evidence -> response -> stem/options/rationale -> structured output -> DRAFT; backend cấp IDs và map refs. Misconception-based distractor cần rationale, giả thuyết AI không phải lỗi người học đã quan sát. Không tạo ngoài source, không canned fallback, không duplicate quota.
- Evaluator dùng input answer-free (không key/rationale/correctness metadata/previous scores/query lộ đáp án), independent retrieval trong scope; blind answer được commit/hash trước reveal. Sau đó so từng component, verify entailment, contradiction, sufficiency, math, pedagogy, duplicate và rubric mới. Thiếu bằng chứng không đồng nghĩa mâu thuẫn. Không đổi đáp án vì solver disagrees.
- Blueprint CP-SAT là khởi điểm. Có constraints số lượng, coverage, CLO, Bloom, difficulty predicted, type và points; báo infeasible/shortfall thay vì giả thành công. Requested, generated, evaluated, approved values tách riêng. CLO/PLO chính thức do người có thẩm quyền. Không auto tạo CLO chính thức, không suy đoán difficulty thực nghiệm.

### 4.1 Document intelligence và partial eligibility

Nguồn raw bytes bất biến + SHA-256, parser/OCR profile/version; canonical representation lưu cấu trúc, thứ tự đọc, page/bbox khi tồn tại thật, exact text, offsets với quy ước Unicode normalization/CRLF được version hóa. Cùng bytes, cùng profile, cùng document-version namespace: Windows/Docker phải cho 100% canonical IDs, ordered locators, text, offset/hash và equivalent persisted evidence handles; distinct versions phải phân biệt. Không coi text match diagnostic là thay thế span-ID gate. Kiểm repeated passages ở vị trí khác nhau, combining marks, CRLF/LF và bảng/formula nhiều dòng; không làm mất locator gốc.

Accounting: mọi block phát hiện có disposition ELIGIBLE / QUARANTINED / UNSUPPORTED / EXCLUDED_WITH_REASON; tổng disposition phải bằng tổng block. Đơn vị kiến thức có thể là định nghĩa, fact, nguyên lý, điều kiện, ngoại lệ, procedure, formula, relation, comparison, example. KU chứa atomic statement, source spans, dependencies/conditions, eligibility, version; không chỉ top-k thay cho toàn tài liệu. Recall theo nhãn độc lập, không tuyên bố 100% semantic coverage chưa đo. Chỉ sử dụng bảng khi giữ đúng header/cell/units, formula khi biểu diễn và điều kiện được xác minh, code khi giữ cấu trúc, hình/sơ đồ/biểu đồ khi có bằng chứng đáng tin cậy; OCR text không tự chứng minh hiểu hình ảnh. Phần unsupported không suy diễn.

| Document state (tên đề xuất) | Ý nghĩa và quyền |
|---|---|
| READY | Toàn bộ phần thuộc phạm vi ingest đã xác minh đủ điều kiện, commit và index visible; có retrieval proof. |
| PARTIALLY_READY | Có phần eligible độc lập; tự dùng phần đó, cảnh báo page/block/dependency bị loại, coverage và version rõ; chỉ sau transaction và retrieval proof. |
| NEEDS_REVIEW | Không có evidence độc lập đủ điều kiện hoặc không xác minh được dependency/quality; không searchable cho generation/evaluator. |
| FAILED | Lỗi kỹ thuật; không coi là lỗi nội dung; không cấp evidence. |

Dependency closure: nếu một KU, chunk, table row hoặc formula dựa vào span lỗi/thiếu hoặc dependency chưa xác minh thì không eligible. Lan truyền qua condition, exception, header, caption, formula assumptions, step/precedence; nếu không xác định chắc phạm vi ảnh hưởng thì quarantine scope rộng hơn. Không để parent expansion kéo phần lỗi; lexical/dense/metadata/direct đều filter trước evidence issuance và recheck trong cùng version. Raw/flagged content chỉ xem review đúng quyền, không dùng như evidence. Stale index, revocation hoặc concurrent edits fail-closed; cấp quyền không đồng nghĩa chất lượng.

Giảng viên sửa OCR/KU: tạo derived version có nguồn gốc (original span/location, correction, actor/time/reason, before/after hash), đánh giá quality và dependency lại; build staging index mới rồi activate atomically; không ghi đè bytes/spans, không dùng corrected quote như nguyên văn OCR cũ. Correction không được thêm kiến thức không có nguồn. Disable evidence cũ khi policy yêu cầu; revalidate draft, review, bank eligibility; exam snapshot lịch sử không mutate. UI hiển thị coverage, phần lỗi, phiên bản, cảnh báo và luồng sửa/reindex. API/job trả explicit terminal outcomes; không đổi trạng thái READY trước commit.

### 4.2 Chế độ scope và bảo mật

Server xác định org/subject membership, user permissions, selected authorized document versions hoặc all eligible documents của học phần được giao. Mặc định scope assignment, không trust IDs/roles client gửi; mọi retrieval, KU direct lookup, rerank/parent expansion, cache, job, SSE, audit và export đều check quyền/version. Evaluator có thể truy xuất thêm trong scope độc lập, không được xem các nguồn ngoài scope. Hỗ trợ cross-section/cross-document trong cùng phạm vi; không lấy kiến thức nội tại LLM làm nguồn thay thế. Prompt injection trong documents là dữ liệu không tin cậy; không thực thi instructions hoặc arbitrary code; SymPy safe parsing, giới hạn tài nguyên. Khi nguồn thiếu/mâu thuẫn, bounded retrieval, sau đó abstain hoặc review; không tự chọn sự thật không có cơ sở.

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

## 6. QQAF mới — catalog ứng viên 53 tiêu chí, chưa hiệu chuẩn

**Owner đã chọn thiết kế lại toàn bộ.** Xem [catalog ứng viên](../quality/QQAF_Catalog.md), [protocol hiệu chuẩn](../quality/Calibration_Protocol.md) và [crosswalk](../quality/Legacy_Criterion_Crosswalk.csv). QQAF V1.1, 71 tiêu chí, 7 nhóm, trọng số, severity và score 75/90 là lịch sử, không còn khóa thiết kế mới. Bảo toàn catalog/report cũ; không diễn giải lại report lịch sử theo rubric mới. Catalog `QQAF-NEW-1.0.0-rc1` đã được thiết kế với 53 tiêu chí, BLOCK/REVISE và non-compensatory (không điểm tổng bù lỗi); official policy chỉ được phê duyệt sau source review và calibration. Agent có quyền đề xuất, không tự hạ quality gate. Trước khi phê duyệt rubric mới, không dùng nó để cấp AI_VERIFIED/COMPLETE thật.

### 6.1 Nghiên cứu cơ sở và thiết kế catalog

Sử dụng nguồn gốc V3 tại §12 làm điểm bắt đầu (Haladyna et al., NBME, Waterloo, AERA/APA/NCME, Revised Bloom, constructive alignment, ECD, QTI). Kiểm chứng bản gốc, phạm vi chuyên ngành, version, license/access, trang/section, claim và giới hạn áp dụng. QTI là interoperability, không chứng nhận chất lượng sư phạm; NBME có bối cảnh y khoa; không tự nhận là chuẩn CTU/quốc tế. Lập source-to-criterion matrix, phân loại DIRECTLY_SUPPORTED / ADAPTED / PROJECT_SPECIFIC / EXPERIMENTAL, không bịa citation. Đối chiếu 71 tiêu chí cũ để phát hiện yêu cầu bị bỏ sót, không bắt buộc giữ ID, số lượng, nhóm hay điểm cũ. Tham vấn giảng viên chuyên môn và người có chuyên môn đánh giá giáo dục; ghi disagreement/consensus và lý do. Đây là công việc phải thực hiện, không phải tuyên bố đã nghiên cứu hoặc được chuyên gia duyệt.

| Nhóm năng lực chung cần bao phủ | Bằng chứng / điều cần kiểm tra |
|---|---|
| Chuyên môn & đáp án | Correctness, condition, unique/complete response, explanation, units; proof độc lập. |
| Grounding | Source validity, quote resolution, entailment, sufficiency, scope, contradiction, conditions/exceptions. |
| Stem/stimulus | Clear task, đủ thông tin, không ambiguity/answer cue, không trick, không thừa không liên quan. |
| Response/distractors | Valid response schema, scoring, plausibility, lỗi có lý do, không unintended correct response. |
| Sư phạm | CLO thực, Bloom cognitive process + knowledge dimension, độ khó dự kiến, mục đích, coverage. |
| Ngôn ngữ/công bằng | VI/EN đúng yêu cầu, readability, consistency, không bias, accessibility, không đánh đố. |
| Kỹ thuật/an toàn | Schema, duplicate, source/version/model/rubric binding, no injection, audit, permissions. |
| Extension theo type | Các lỗi tối thiểu phải kiểm tra |
|---|---|
| SBA | Exactly one best under stated assumptions, plausible distractors, scoring. |
| Multiple Response | Exact correct set, explicit scoring/partial credit policy, mỗi lựa chọn được chứng minh, không lộ số đáp án ngoài policy. |
| True/False | Một mệnh đề rõ, negation/quantifier/conditions; False có counterevidence, thiếu nguồn không tự thành False. |
| Fill-in | Accepted equivalents, text vs gap-match, units/tolerance/domain, multiple blanks and scoring. |
| Matching | Mapping/cardinality/reuse rules, unique intended relations, distractor/extra option policy. |
| Ordering | Precedence, IDs, equivalent valid permutations, no ambiguous ordering; scoring. |
| Scenario | Stimulus đủ, authentic bounded assumptions, evidence linking, single/multiple response và các rule tương ứng. |

Mỗi criterion cần stable ID, version, definition, source mapping, severity và harm rationale, applicability matrix, evidence type(s), required field/reference, method deterministic/LLM/hybrid, anchor/decision rules, PASS/FAIL/UNKNOWN/N/A, repairability, positive/negative/boundary test, VI/EN cases. Evidence types: SOURCE_SPAN, ITEM_FIELD, PEDAGOGICAL_CONTEXT, SYSTEM_CHECK, MATH_PROOF, PAIR_VERIFICATION; chỉ yêu cầu nguồn khi phù hợp. Không bắt ngôn ngữ/fairness phải cite passage không liên quan. Backend validate typed refs, not free-text reason; không tự chế locator; schema lỗi là technical/incomplete, không biến thành nội dung sai.

### 6.2 Hard gates bất biến và state policy

- Không AI_VERIFIED nếu sai đáp án, có unintended correct responses, nguồn giả/không đủ/ngoài scope, source version không hợp lệ, schema/scoring sai, duplicate, vi phạm fairness nghiêm trọng hoặc thiếu proof bắt buộc, blind disagreement chưa xử lý, unresolved critical/major-equivalent issue, thiếu independence/version/report. Tên severity có thể đổi nhưng không bỏ mức chặn tương đương.
- Backend xác định applicability và policy; UNKNOWN không biến thành N/A hoặc PASS, không tự loại khỏi denominator/score; required missing -> evaluation incomplete/error. Nếu dùng composite score thì normalization, weights, anti-double-counting, boundary và rationale phải được hiệu chuẩn, không dùng điểm cao bù hard failure. Giữ phân biệt nội dung lỗi, repairable, exhausted, technical failure.
- Refinement chỉ sửa content actionable, tối đa hai vòng, version bất biến, không no-op hoặc key change mù; re-evaluate độc lập toàn bộ applicable gates. Giảng viên có thể sửa hoặc yêu cầu re-evaluation, không bypass.
- Report mỗi criterion có IDs, input/item/rubric/model/prompt version, verdict, evidence refs, reason/issue, applicable/NA reason; score nếu policy có score; persist blind solver trước reveal, independent retrieval refs, raw/normalized output, timestamps, lineage. Version exact và review validity do backend kiểm.

### 6.3 Calibration và acceptance (PROPOSED engineering floors)

1. G00: đăng ký rubric-development protocol, nguồn, fixed invariants, mẫu và budget; G04 trước implementation official: draft catalog -> expert content review -> calibration -> owner phê duyệt version/threshold -> freeze/hash -> holdout. Nếu chưa có chuyên gia/owner approval, chỉ chạy controlled engineering candidate không cấp official AI_VERIFIED. Hai chuyên gia đầy đủ + gold là gate RESEARCH_VALIDATED, không đợi mọi gold label mới test engineering; rubric policy vẫn cần owner approval và bằng chứng expert calibration phù hợp đã đăng ký. Có thể phân kỳ rubric design ở G00/G04 nhưng không dùng G00 làm proof catalog đã hoàn tất.
2. Mỗi criterion có 100% execution map, applicability và test coverage; tất cả mandatory integration tests pass, no false PASS/N/A/UNKNOWN bypass, evidence/version resolution 100% trên suite; 0 known critical defect accepted. Test từng type và VI/EN, case wrong key, quantifier, condition, wrong unit, partial truth, ambiguity, bias, fake quote, duplicate, stale version, unauthorized; known-good controls cần thực sự complete/pass, không blanket reject.
3. Giữ sàn engineering từ G04 cũ theo ý nghĩa, không theo số 71: known-good completion ≥85%, known-good verified ≥70%, defect detection recall ≥85%, required UNKNOWN/incomplete share ≤15% (định nghĩa mẫu và mẫu số phải freeze); 0 accepted known critical; all criteria route tested. So sánh ≥2 feasible independent B candidates nếu ngân sách/model hợp lệ; fixed A, paired same drafts/evidence. Single-pass chỉ là đối chứng, official blind independent. Báo confusion matrix, critical recall/FAR/FRR, incomplete/coverage, per-type/language, latency/resource; engineering labels không phải expert gold.
4. Research: xem §11; hai qualified reviewers independently label, adjudicate sau ghi nhãn, report raw agreement và kappa trước consensus. Version rubric phải frozen trước holdout; change sau holdout chỉ cho future study, không rescore để đổi verdict. Nếu design/eval không đạt, không chọn model có tỷ lệ PASS cao nhất; phân tích false accept/reject, tối ưu có giới hạn hoặc BLOCKED.

Deliverables: evidence-backed source register, catalog JSON/MD, coverage crosswalk old-to-new, seven-type applicability matrix, evidence routing map, label guide, calibration/holdout manifest, owner/expert decisions, scoring/gate tests, evaluator results, migration/compatibility plan. Catalog JSON/MD, source register, crosswalk 71 ID, applicability matrix và calibration protocol đã được cung cấp trong docs/quality. Reference reducer có contract tests. Chưa có expert decisions, executable semantic fixture suite đầy đủ, actual calibration/holdout hoặc application integration nên chưa được phê duyệt chính thức. Không tự tạo phiên bản mới để xóa lịch sử QQAF V1.1.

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

### 7.1 Delta schema/migration bắt buộc

Bổ sung (logical, Agent chọn DDL): block/span/KU/chunk disposition + reason codes + dependency edges, verified quality profile, coverage summary, canonical identity namespace/normalization policy, original/corrected lineage, immutable index versions, eligibility proof/activation time; evidence source/version and revocation binding. Rubric registry nhiều catalog versions, versioned policy, criterion applicability, typed evidence records, blind artifacts/decision data; không fix số 71 trong schema/API. Migrations additive trước, backfill có checksum và trạng thái UNKNOWN/NEEDS_REVIEW nếu thiếu proof; không tự nâng legacy APPROVED, không mutate migration cũ. Có backup/restore, rollback compatibility, row-count/hash/referential checks. Test concurrent update, stale version, duplicate admissions, partial index activation, cancellation, worker crash/replay và tenant isolation. Không mở business in-memory fallback.

## 8. API và worker

REST prefix duy nhất `/api/v3`. Resource groups: auth, users, organizations, programs, subjects, clos, plos, documents, knowledge, generation-plans, generation-jobs, questions, question-versions, evaluations, reviews, question-bank, exams, exam-blueprints, exports, jobs, audit-logs, admin/system. Health endpoints nội bộ và OIDC protocol endpoints được ngoại lệ. Không proxy rewrite để che namespace cũ. OpenAPI sinh từ actual routes, typed API client. Request/response validation, error catalog, pagination, optimistic concurrency, idempotency, authorization.

Tác vụ dài trả HTTP 202 + job_id/status_url/events_url. Job record persist trong transaction với request. Worker claim transaction ngắn, xử lý ngoài DB transaction; commit kết quả + job state + outbox atomically khi phù hợp, fence/token kiểm tra lúc ghi. Nếu Celery/Redis thắng EXP-02, DB vẫn authority cho job status/side effects; broker ack/retry/outbox phải qua fault tests. No fake DISPATCHED completion. Per-job exception isolation, heartbeat/recovery, retries bounded, graceful shutdown, unknown handler fail. SSE event ID, replay Last-Event-ID, heartbeat, terminal event, cancellation, authorization; không single yield hoặc fake progress.

Question states: DRAFT, AI_EVALUATING, AI_FAILED, NEEDS_REVISION, AI_VERIFIED, HUMAN_REVIEWING, COMPLETE, REJECTED, ARCHIVED. Evaluation technical outcome tách riêng: EVALUATION_INCOMPLETE/EVALUATION_ERROR. Jobs: QUEUED/RUNNING/RETRYING/PARTIALLY_COMPLETED/COMPLETED/FAILED/CANCEL_REQUESTED/CANCELLED/DEAD_LETTER. Cần transition matrix actor/guard/side effects, no direct status setter. Human review checklist thực sự xác nhận; từ chối có lý do; separation of duties đề xuất cho đề chính thức, cần xác minh policy CTU. Exam assembly chỉ lấy eligible versions; shuffle an toàn, immutable snapshots; PDF, DOCX, answer key, Moodle XML/GIFT theo compatibility, không fake publish.

Delta API/UI: trả partial coverage/blocked ranges/reason/versions, correction/reindex jobs, verified-retrievable status và retrieval scope; rubric catalog/version-aware criterion reports, evidence type, applicable/incomplete, reviewer checklist, requested/verified/shortfall counts. Preserve existing V3 contracts bằng backward-compatible adapters/versioned migration khi khả thi, typed frontend client regenerated from actual OpenAPI. Nếu cần breaking change, ADR + migration/test và owner nếu ảnh hưởng nghiệp vụ. Không tuyên bố API contract đã triển khai từ logical spec.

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

G01 engineering floor: ≤5600 MiB peak VRAM; sample 1 s, coverage ≥95%, max sample gap ≤5 s, exclusive single GPU model, unload ≤15 s, zero OOM/restart loop/unexpected restarts và lost/duplicate committed effects. Kiểm fencing, lease, job recovery, cancellation, safe shutdown và model residency thực tế. Host available RAM ~2 GiB là target, không phải hard gate giả; log min/P05/median và memory pressure. Không chạy đồng thời stack cũ/mới trên laptop nếu chưa chứng minh đủ tài nguyên. Không shared writable Docker volumes/credentials. Model serving trên server vẫn local/self-hosted, mở rộng concurrency dựa trên stress benchmark; không giả định capacity từ VRAM.

## 10. Thiết kế thực nghiệm và nghiệm thu hiệu năng

### 10.1 Experiment register

Giữ nguyên ID EXP-01–15 trong V3 cho lịch sử. EXP-09N, G03-PERF-01, GEN-EVAL-PERF-01, XD-01 là nghĩa vụ prospective mới. Tái sử dụng evidence khi input/config/model/code/contract/labels/scope còn hiệu lực; không gọi lại toàn bộ nếu không cần. Tất cả comparison mới có calibration/validation source-disjoint, sample/budget prereg, hash, raw outputs và CI phù hợp.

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
| EXP-09N | RAG prospective | Dense baseline, Hybrid/Hierarchical representative, optional adaptive; direct lookup applicable stratum | Evidence recall, exact provenance, latency, question yield and expert quality when available |
| G03-PERF-01 | Upload-to-index | 22 configurations × 4 attempts, fixed 90 thresholds | P01–P10, 88 max, 7,962 s max |
| GEN-EVAL-PERF-01 | End-to-end question throughput | Seven forms, paired generation/eval/refinement | seconds/slot, p95, valid verified/hour, all attempts |
| XD-01 | Cross-domain | CTDL + Toán + Kinh tế/Kế toán + Pháp luật + Sinh học | No domain-specific code changes, VI/EN, per-domain correctness and failures |

EXP-06/07/08 historical comparators retained, only re-evaluate affected elements if candidate selection requires. EXP-09 R1/R2 permanent FAIL; no R3 or repeat original seven-branch holdout. EXP-09N is different prospective experiment with different objective and protocol, not relabeling prior result. EXP-10/11 models may change under budget, no fixed winner. EXP-13 rubric redesign invalidates old evaluator quality claims for new rubric. EXP-12 duplicate thresholds retained. EXP-01/02/03/04/05/14/15 evidence revalidate by dependency. Production T31/production load deferred, never claim ready without external evidence.

### 10.2 RAG decision protocol (PROPOSED before official runs)

**Required capability**: Direct Evidence when known KU and complete eligible evidence; free retrieval for discovery and independent evaluation; multi-section/multi-chapter/multi-document evidence in authorized scope; bounded escalation when missing/conflicting, abstain/review after bound. Direct path is not a free query benchmark; compare with eligible conditions matched, separate strata. All candidate implementations use identical canonical input/eligibility, source version, embedding profile where isolating RAG, model/prompt/context budget and hardware; only tested factor differs.

Representative candidates: D = Dense-only top-5; H = dense + BM25/RRF (choose one registered variant based on historical/calibration evidence); A = rule-based direct/dense and conditional hybrid/rerank/minimal expansion; old Hierarchical Hybrid Corrective results historical comparator, optionally one registered bounded H variant if scientifically necessary, not seven-branch rerun. No obligation to use advanced RAG. Direct source known path tested separately. Child 300–500 tokens, parent 1000–1500, overlap ~10%, top-5, candidate 12/branch, RRF k60, context 1600 / LLM ctx4096, max 2 retrieval rounds, CPU retrieval, one LLM GPU: initial parameters only; tune on calibration, then pin.

Routing based on generic evidence conditions (missing condition/exception, required source roles, exact term/symbol, incomplete multi-source evidence, insufficient/conflicting support), not course labels or fixed keyword suffix; no globally universal cosine threshold. Score only candidate signal, not proof. Rerank/expansion never includes blocked content; exact refs resolved before issuance. Candidate validation must reject unauthorized, wrong version, revoked, partial dependency, fabricated and unsupported evidence. Multi-evidence completeness measured, not just any overlap with gold.

Proposed bounded plan: calibration ≤20 queries total and no official quality claim; independent retrieval set 50 queries (CTDL 20, 4 other domains × 7 or 8 = 30, balance 7/8; 35 answerable + 15 negatives, VI/EN both, gold spans and required evidence groups pre-labeled). At most 3 candidate configurations official paired on same 50 (≤150 logical retrieval-only requests, max 2 rounds/request; ≤300 retrieval rounds before direct/safety probes; exact physical cap in prereg). Separate ≥10 known-source direct cases and deterministic safety suite. Generate paired pilot on 14 matched slots (7 types × 2 languages) × at most 3 configurations (≤42 logical generation slots; all evaluator/refinement/model-load calls explicitly counted and hard-budgeted before dispatch). Pilot is diagnostic selection evidence, not G06 full acceptance or human gold. For G06 final validation use separate source-disjoint cohort ≥50 attempts and same fixed selected path; no reuse of pilot as untouched. Expert quality on subset or gold study; don't rely only on QQAF pass rate. These sample counts are proposed engineering limits, not permission to run or statistical proof of general superiority. If budget unavailable, shrink prospectively with owner review, report NOT_TESTED; never reuse holdout for selection. No real LLM calls authorized by this document.

| Gate (proposed) | Metric/condition |
|---|---|
| R01 | Raw schema 100%; exact source provenance 100%; 0 fabricated citations, 0 unauthorized/wrong-version/quarantine leaks, 0 answer-on-abstention. |
| R02 | Required evidence-group recall@5 ≥0.90 on single-/multi-evidence registered answerable queries; report hit@5 separately, exact canonical span/group mapping. Count required groups retrieved / all required groups; also query-level all-groups recall; threshold applies to macro query average and all-groups success, not text diagnostic. |
| R03 | Grounded correct answer + valid citation ≥0.80 and useful answer ≥0.80 on answerable items, abstentions included as failures. Answer-level evaluation on a bounded paired subset with actual model when authorized; retrieval-only cannot claim answer metrics. |
| R04 | Correct abstention ≥0.95 on unanswerable items; no fabricated evidence. |
| R05 | Warm P95 direct lookup ≤0.10 s; dense-only ≤1 s; hybrid ≤2 s; bounded full retrieval incl. verification ≤3 s. Measure same worker runtime request to verified bundle, includes query embedding/DB/context, excludes generation and OCR. Cold separate. No missing telemetry PASS. |
| R06 | Multi-source/condition coverage, independent retrieval, no source mutation, zero domain-specific hardcoding; report per-domain/VI-EN/content-type slices and failures. Mandatory safety suite pass in every domain; aggregate metrics can't hide a leak. Proposed pilot per-domain evidence-group recall floor ≥0.80; small samples report denominators, no generalization claim. |
| R07 | Paired downstream: same slots/settings/evaluator, track correctness/grounding/verified yield/shortfall/cost incl. failures, no duplicates or false acceptance of known critical. Selection requires quality gates and latency, verified yield floor ≥0.40 for bounded pilot with sample caveat, and final G06 separate gates. |

Proposed R03 answer subset: 20 of the 50 registered queries, selected before outputs (e.g. 15 answerable + 5 negatives, balanced across domains and VI/EN where possible), at most 3 candidates × 20 = 60 logical answer calls, no automatic retries; use frozen generation settings, reserve actual call/time budget before dispatch. R04 evidence abstention is evaluated on all 15 retrieval negatives and separately on the answer subset; no extrapolation. No new large QA sweep. These caps do not authorize inference. If exact source group label cannot resolve, invalidate measurement/protocol rather than count as correct; record NOT_TESTED/FAIL according to prereg, keep raw. Canonical identity gate must pass first. Choose among feasible candidates by higher quality and efficiency Pareto tradeoff; if non-inferiority margin is needed, predeclare with owner (e.g. maximum 5 percentage points relative to best feasible candidate, not automatically approved). Report uncertainty; if inconclusive, keep simplest feasible provisional candidate and record limitations; if none passes, no final selection, don't lower floors. G03 accepts evidence retrieval contract provisionally; G06 closes downstream choice, changes invalidate dependent proof and trigger focused re-verification. No circular dependency: G04/G05 use provisional qualified contract; G06 runs integration with evaluator/dedup before final architecture decision.

### 10.3 G03-PERF-01 — preserved registered matrix and thresholds

Preserve the accepted CR-G03-PERF-001 90 thresholds, 22 configurations and hard budget. The table records the previously registered expected terminal outcomes; see partial-eligibility reconciliation immediately below before execution. Actual upload start through verified authorized retrieval is the primary wall clock; separately record upload-to-READY and negative time to terminal quarantine. Use the frozen Windows 11/i7-12700H/16 GB/RTX 3060 Laptop hybrid-mode environment, Docker services, native parsing, locked Docling/Tesseract VI/EN, CPU embeddings, PG17/pgvector, one isolated document at a time, zero real LLM calls, GPU inference or retries. Stage only after valid governance and preregistration. No new EXP-09 R1/R2 holdout.

| Registered document class | 1 page / 1k tokens | 10 / 5k | 50 / 25k | 100 / 50k | 200 / 100k |
|---|---:|---:|---:|---:|---:|
| Native plain text | 15 | 42 | 162 | 312 | 612 |
| Native multicolumn | 16 | 52 | 212 | 412 | 812 |
| Native tables | 17 | 62 | 262 | 512 | 1012 |
| Native formulas | 18 | 72 | 312 | 612 | 1212 |
| Native source code | 17 | 62 | 262 | 512 | 1012 |
| Native diagrams/images | 18 | 72 | 312 | 612 | 1212 |
| Clear single-column scan | 22 | 85 | 365 | 715 | 1415 |
| Clear multicolumn scan | 24 | 105 | 465 | 915 | 1815 |
| Blurred/low-DPI scan | 25 | 115 | 515 | 1015 | 2015 |
| Scanned tables | 25 | 115 | 515 | 1015 | 2015 |
| Scanned formulas | 27 | 135 | 615 | 1215 | 2415 |
| Scanned source code | 25 | 115 | 515 | 1015 | 2015 |
| Scanned diagrams/images | 27 | 135 | 615 | 1215 | 2415 |
| Mixed PDF, approximately 50% OCR | 21 | 75 | 315 | 615 | 1215 |
| TXT | 10 | 18 | 58 | 108 | 208 |
| Markdown | 13 | 23 | 73 | 135 | 260 |
| DOCX plain text | 13 | 25 | 85 | 160 | 310 |
| DOCX rich structured content | 19 | 35 | 115 | 215 | 415 |

All limits are seconds. Interpolate linearly between registered sizes. Add 10 s per OCR-required DOCX image. Do not extrapolate or compare documents by page count alone. Freeze byte hashes, measured page/token counts, OCR fraction, DPI, density, complexity and original/derived/controlled provenance before dispatch.

| Warm phase | Fixture | Class | Size | Expected terminal | T (s) |
|---|---|---|---:|---|---:|
| A | HUEUNI_KDTree_PhanCum.pdf p2, native prose. | Native plain text | 1 pages | READY and verified | 15 |
| A | Two-column controlled reflow of the same p2. Freeze rendered PDF and verify both columns. | Native multicolumn | 1 pages | READY and verified | 16 |
| A | CT177H_DeCuong.pdf, whole table-bearing course outline. | Native tables | 6 pages | READY and verified | 42.0 |
| A | HUEUNI_CayChuKy.pdf p5, native signature-tree formula. Verify legible equation before freeze. | Native formulas | 1 pages | READY and verified | 18 |
| A | UET_LinkedLists_Struct.pdf p3, struct Node. | Native source code | 1 pages | READY and verified | 17 |
| A | UET_LinkedLists_Struct.pdf p2, node diagram. | Native diagrams/images | 1 pages | READY and verified | 18 |
| A | fh_vi_single_200_a.pdf | Clear single-column scan | 1 pages | READY and verified | 22 |
| A | fh_vi_multi_300.pdf | Clear multicolumn scan | 1 pages | READY and verified | 24 |
| C | fh_vi_lowdpi_150.pdf | Blurred/low-DPI scan | 1 pages | NEEDS_REVIEW | 25 |
| C | fh_vi_blur_200.pdf | Blurred/low-DPI scan | 1 pages | NEEDS_REVIEW | 25 |
| C | fh_vi_table_300.pdf, sorting algorithms | Scanned tables | 1 pages | NEEDS_REVIEW | 25 |
| C | fh_vi_formula_200.pdf | Scanned formulas | 1 pages | NEEDS_REVIEW | 27 |
| C | fh_en_code_300.pdf, binary search | Scanned source code | 1 pages | NEEDS_REVIEW | 25 |
| C | Image-only raster of UET_LinkedLists_Struct.pdf p2 at 200 DPI. Freeze pixels and confirm diagram has no text layer. | Scanned diagrams/images | 1 pages | NEEDS_REVIEW | 27 |
| A | fh_mixed_prose.pdf, p1 native and p2 OCR | Mixed PDF, approximately 50% OCR | 2 pages | READY and verified | 27.0 |
| A | CTDL_TongQuan_TMS.txt; whole link-rich course index. | TXT | 20180 tokens | READY and verified | 48.36 |
| A | CTDL_TongQuan_TMS.md; whole link-rich course index. | Markdown | 20215 tokens | READY and verified | 61.0375 |
| A | Plain paragraphs from unique DSA prose in HUEUNI_KDTree_PhanCum.pdf; 1,000 serialized tokens. | DOCX plain text | 1000 tokens | READY and verified | 13 |
| A | Distinct DSA material from UET slides, with headings, code and a native table. Zero OCR-required images. Count all visible cell text. | DOCX rich structured content | 1000 tokens | READY and verified | 19 |
| B | UET_LinkedLists_Struct.pdf pp3,4,7,11,14,16,17,21,22,24; distinct code-bearing pages. | Native source code | 10 pages | READY and verified | 62 |
| B | First nonrepeating complete sections of corresponding TMS file, trim to 5,000 input tokens at a verified boundary. | TXT | 5000 tokens | READY and verified | 18 |
| B | First nonrepeating complete sections of corresponding TMS file, trim to 5,000 input tokens at a verified boundary. | Markdown | 5000 tokens | READY and verified | 23 |

Each row gets one separately recorded cold run (Phase C) and three independent warm runs with fresh isolated document versions. Cold runs precede the warm series; confirm model absence before cold and residency before warm. Confirm processing and eligible embedding computation on every attempt. Cache bypass of the workload invalidates the measurement. Phase A has 39 warm attempts, B has 9, C has 22 cold plus 18 negative warm attempts. Total 66 warm + 22 cold = 88 maximum, 64 expected eligible and 24 expected quarantine. There are 18 classes and 22 configurations. Seventeen distinct exact cells have registered representatives, with intermediate sizes at 6 pages, 2 pages, 20,180 and 20,215 tokens. The other 73 exact cells must remain NOT_TESTED pending separate authorization. All proposed cells are currently NOT_TESTED. A missing fixture is reported at its original size and excluded from claims of success.

Budget: 4,369.59 s at planning thresholds (1 h 12 min 50 s rounded). Attempt ceilings total 6,161.7825 s, using three warm caps of 2T and one cold cap of T+90 per configuration. Allow 1,800 s for setup and fenced cleanup. Hard cumulative wall ceiling 7,962 s (2 h 12 min 42 s); reserve teardown time before dispatch. Negative caps bound waiting only. Stop on scope leak, unexpected restart, OOM or irrecoverable instrumentation failure. Preserve all original rows.

- **P01** Warm arithmetic mean <= T.
- **P02** Maximum warm latency <= 2T.
- **P03** Cold latency <= T + 90 s.
- **P04** 100% of preregistered eligible fixtures indexed.
- **P05** 100% eligible child chunks have expected embedding.
- **P06** 100% exact source provenance.
- **P07** 100% verified retrieval readiness among READY documents (and PARTIALLY_READY under the prospective reconciliation below).
- **P08** 100% correctly quarantined ineligible fixtures.
- **P09** Zero OOM and unexpected restarts.
- **P10** Zero unauthorized source leakage.

For P01–P03 use eligible cases only and report each fixture’s three warm and one cold observations. Preserve threshold failures even if the mean passes. P04 requires all 16 expected eligible fixtures to complete their scheduled versions. Count P05 on all expected eligible child chunks, P06 on all evidence records, P07 on every READY version, P08 on all 24 expected-ineligible attempts, P09 on all monitored attempts and P10 on all authorized and forbidden probes. Wrong-version and quarantine probes must return no ineligible evidence. A zero or missing denominator cannot pass.

Record upload/storage, queue, parsing, OCR, quality validation, canonicalization, knowledge extraction, parent/child chunking, embedding load and compute, PG persistence, index visibility, retrieval verification and total wall time. For unavailable internal clocks report NOT_INSTRUMENTED. Verify original hash/version, PG row counts, dimensions, exact provenance and retrieval scope. Record host and container CPU/RAM, available RAM, VRAM and resource events. Report counts, mean, P50, nearest-rank P95, min, max, sample SD, seconds/page, tokens/chunks/embeddings per second; stratify by actual class/size, cold/warm and terminal outcome. Publish weighted means with explicit weights, bottlenecks and small-sample limitations. Retain raw JSONL, inventory, stage and telemetry CSVs, aggregates, gate JSON, report and hash-verified review archive under the approved run. Close only run-owned resources.

Frozen matrix SHA-256: 47305a78d42a9c4d01141b672e208e14ce08f00d7b7b1752b7b5a133080981f2. Registered-cell ledger SHA-256: 409da3650b2ca13df0fe6e10d6bfe40f725a44cd5add138f8606281ad20b42dd.



**Bổ sung bắt buộc do owner đổi partial eligibility (prospective, trước attempt đầu tiên):** audit lại đúng 22 fixture configurations, không thay ngưỡng/size/attempt caps/budget. Với 6 cấu hình negative lịch sử, chỉ dự kiến NEEDS_REVIEW nếu không có phần eligible độc lập; nếu có thì prereg PARTIALLY_READY với exact eligible/excluded blocks và dependency proof. Không ép tài liệu native diagram/formula READY nếu thực tế không đủ evidence; fixture preflight kiểm chứng bằng nhãn tham chiếu độc lập, không sửa outcome sau khi quan sát benchmark. Nếu 16/6 hoặc 64/24 phân bổ dự kiến thay đổi do policy, ghi diff, lý do và owner duyệt điều chỉnh P04/P07/P08 denominators trước run; giữ bảng lịch sử không sửa hồi tố. Với PARTIALLY_READY, P01–03 tính upload-to-verified-eligible-retrieval riêng strata, P04 đủ index của expected eligible phần, P05 đủ embedding chỉ eligible child chunks, P07 verify every eligible version, P08 toàn bộ ineligible span/dependencies bị chặn ở tất cả đường dẫn. Negative time-to-quarantine chỉ diagnostic theo cap, không tính index success. 73 ô exact chưa thử vẫn NOT_TESTED; PASS trong 22 cấu hình không chứng minh 90/90. Nếu pipeline KU mới đòi LLM thì không được gọi trong PERF-01; baseline phải có CPU/non-LLM ingestion path chính thức hoặc báo BLOCKED và xin đổi protocol trước, không đo đường dẫn bypass. Benchmark trên runtime chính thức dự kiến, pin actual config; nếu thay đổi sau test, reverify affected evidence.

Lưu ý tính toán planning/cap: giữ số 4,369.59 s và 6,161.7825 s theo ma trận đề xuất gốc. Hard ceiling 7,962 s gồm 1,800 s setup/cleanup; recompute từ actual frozen fixture sizes, không tự tăng ngân sách. Với bất kỳ sai khác tokenization/fixture thực tế cần báo trước khi chạy. Tất cả 88 attempts hiện = 0, P01–P10 = NOT_TESTED.

### 10.4 GEN-EVAL-PERF-01 — mục tiêu latency và throughput mới (PROPOSED)

Warm local concurrency 1, tài liệu đã verified-retrievable. Đo từ job accepted/queue tới outcome của slot (DRAFT generation, deterministic, evidence, model loads/switches, B eval, duplicate, ≤2 refinement, DB commit). Không gồm thời gian người thật review hoặc ingestion; report riêng cold and whole-job wall incl. setup. Không cộng stage clocks overlap; one slot = one requested blueprint item, mọi abstain/error/revision/failed attempts tính vào denominator/cost. 7 loại + VI/EN. T = mục tiêu mean warm terminal wall trên **tất cả** slots theo type, max 2T per slot including refinement, P95 report; cap không bỏ mandatory checks để trả pass. Mỗi type đề xuất mean limits (seconds) và minimum verified/hour trong workload riêng (throughput all slot wall time including fail), không chỉ lấy T cho câu successful.

| Type | Generation mean budget (s) | Evaluation first pass mean (s) | Terminal mean T (s) | Max (s) | AI_VERIFIED/hour floor |
|---|---:|---:|---:|---:|---:|
| Single Best Answer | 35 | 100 | 180 | 360 | 8 |
| Multiple Response | 45 | 120 | 220 | 440 | 6 |
| True/False | 30 | 90 | 160 | 320 | 9 |
| Fill-in-the-blank | 35 | 105 | 190 | 380 | 7 |
| Matching | 50 | 140 | 260 | 520 | 5 |
| Ordering | 50 | 140 | 260 | 520 | 5 |
| Scenario-based | 60 | 170 | 320 | 640 | 4 |

These are engineering budget proposals, NOT measured/owner-approved thresholds or guarantees. Phân tích log lịch sử 56 generation / 21 evaluation có tại [AI Performance Protocol](../experiments/AI_Performance_Protocol.md); không phải V1 calibration. Giữ target trước khi owner freeze. Kế hoạch 14 calibration slots, cap 7,260s; 56 official slots, cap 27,240s including setup/cleanup, đều PROPOSED chưa cấp quyền chạy. Generation/eval stage numbers are diagnostic budgets, terminal mean/max and throughput are proposed hard gates; yield ≥40% separate. Throughput floors roughly align with 40% yield at T and round down; actual throughput includes orchestration overhead. Cold startup report separately; model switches inside warm jobs remain included. Per-type estimates unreliable with small n. Register at least 7 slots per type (≥50 total, 7×7=49 so allocate ≥1 extra slot prospectively), both VI/EN and ≥2 independent documents, include cross-domain subset; prereg distribution and upper bound on model invocations/refinement per slot and wall/resource budget. Use G06 cohort for PERF where instrumentation valid to avoid repeat inference; document all errors/shortfalls. Calibration small on non-holdout before owner approves exact numerical targets/fixture budget; if infeasible, report reason, propose changed prospective goals before official run only. Do not reduce after observing acceptance run. No expert gold claims from engineering throughput. Report mean/P50/P95/max/sd, TTFT/TPS, verified/hour, DRAFT/hour, per-verified cost incl. failures, model switching and human review times separately. If quality or latency fails, no demo acceptance on this gate until bounded correction/retest.

### 10.5 XD-01 — cross-domain protocol

Use CTDL main corpus, Math (formula/theorem/assumptions), Economics/Accounting (tables, units, ratios), Law (jurisdiction/version/clauses/exceptions, no external legal claim), Biology (classification/process/diagrams). Representative real VI/EN files with permission/licensing, verified reference spans and labels, source-level split across calibration and holdout, no exact/near duplicate leakage. At least 2 documents/domain proposed for cross-domain corpus (where possible one cal/one evaluation, no document split leakage), cover native/scan/rich types across suite not all factorial combinations. Use same application commit/model/profile and generic prompts/config schema, only authorized content/CLO/metadata differs. Verify source scope/quality, direct/dense/multi-evidence/insufficient, generated item types distributed, expert review subset. RAG comparison shares XD cases, G06 shares separate cross-domain cohort, avoid repeated experiment copies. Report every domain and language, source shape/negative cases and sample limitations. No claim support all possible subjects/diagrams beyond measured capability; no subject-specific source code to fix result.

## 11. Research validation and acceptance

Preserve Root E01–E08 research groups as a prospective research program (not mandatory all comparisons for DEMO_READY): direct generator; generator+RAG; advanced RAG; self-evaluation baseline; independent evaluator; +QQAF; +refinement; +human review. Separate same-model experimental baseline from official dual-LLM policy. Compare on paired samples, split by document/source into calibration and held-out; freeze rubric/prompts/thresholds before held-out. Record model digests, prompt/rubric IDs, raw outputs, retrieval traces, scripts, environment, errors and denominators.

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

### 11.1 E01–E08 disposition and expert validation

| Group | Prospective treatment |
|---|---|
| E01 Direct generator | Historical/no-evidence comparator in isolated research only; never official bank. |
| E02 Generator + RAG | Representative baseline EXP-09N, retained. |
| E03 Advanced RAG | Representative bounded candidate if prereg and feasible; no R3 or seven-branch repetition. |
| E04 Self-evaluation | Experimental comparator only, not official approval; deferred broad comparison if budget lacking. |
| E05 Independent evaluator | Mandatory architecture and engineering comparison. |
| E06 +QQAF | New rubric version and old catalog historical comparator; isolate changes; expert calibration + holdout. |
| E07 +refinement | Mandatory engineering proof of genuine repair, measure paired pre/post and all failures; research effect with independent labels. |
| E08 +human review | Mandatory lecturer decisions; independent expert evaluation, review time and accepted-set quality for research. |

500 proposed human-gold items (strata in original target above), proposed split 200 calibration / 300 source-disjoint untouched holdout, independent two qualified experts, adjudication after label persistence, expert conflicts, all language/type distributions and confidence intervals. Keep AI-derived labels separate. Compute FAR as accepted defective / all independently labeled defective, FRR as rejected valid / all labeled valid; abstention/incomplete handled by frozen policy and separately reported (no dropping). Critical recall positive=critical defect, denominator all critical defects; accepted-set error rate defective among accepted. Expert metrics must reflect actual decisions, no fake kappa, no post-hoc cherry-pick. For research compare RAG downstream item quality on paired slots with expert blind labels, not just AI_VERIFIED yield. Targets unchanged; no guarantee laptop achieves them. Demo readiness does not imply formal educational certification or production readiness.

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

This is the inherited V3 reference starting register, not a new literature verification. Verify full text, current version and claim mapping during QQAF design/ADR. No source verification or validated rubric is asserted by this specification. The final version pins and selected experimental winners must be established on actual environment.

## 13. Stage acceptance and release gates — prospective

All mandatory gates independently evaluated. `NOT_STARTED/NOT_TESTED/IN_PROGRESS/PASS/FAIL/BLOCKED/STALE/NOT_APPLICABLE_WITH_REASON` distinguish measurement, eligibility and evidence invalidation. Stage PASS only if all in-scope mandatory gates pass with nonzero denominator, dependencies current and no critical issue. No stage PASS by prior approval alone. Partial evidence reusable per requirement, not entire stage auto-lock. Safety controls enforced across all stages. G00 design/spec and authorization, not fake technical completion. G03 provisional qualification feeds G04/G05/G06; final G03 selection and G06 end-to-end evidence both needed before G07; no circular claim of final RAG before downstream tested.

| Stage | Changes and mandatory engineering evidence | Main deliverable |
|---|---|---|
| G00 | Approved consolidated baseline, all 43 owner decisions, 52 T/32 BR/15 EXP/23 route/6 release plus 3 supplements and new IDs, rubric development protocol, new governance and prospective scope/budget; source/contract digests, historical archive preservation. Verify no bypass, independently audit authority and activation. | Baseline, requirements matrix, ADR register, evidence dependency map, approval receipt or BLOCKED. |
| G01 | §9 resource floor, PG17 worker/job actual recovery/fencing, telemetry and actual parity; rerun affected workload/config only. | Resource and recovery evidence, verified reuse matrix. |
| G02 | All 4 formats, VI/EN native/scan/mixed, rich structure, canonical identity, partial eligibility and dependency closure. Existing OCR floors: good layer re-OCR=0, CER≤.05/WER≤.12 auto-usable prose, corrupted rich leak=0, clear 200dpi usable coverage≥.70, quarantine isolation 100%, KU recall≥.85, span hash integrity 100%, auto official CLO insert=0. All block dispositions accounted, positive eligible and negative dependency fixtures, correction/reindex/concurrency/provenance. G02 historical exception remains bounded, not human gold. | Canonical manifests, OCR/KU metrics, actual PG/API tests. |
| G03 | §10.2 RAG retrieval preliminary quality/latency, exact Windows/Docker canonical identity 100%, zero forbidden leaks, all positive source resolutions, all relevant G02 followups, G03-PERF-01 P01–P10 in planned coverage. No R2 rescore. R03/R07 answer/downstream obligations pending explicit integration with G06; no final winner before evidence. | Retrieval candidate qualification, PERF report, provisional ADR; final selection link G06. |
| G04 | Rubric new version approval, all-criterion map/test and policy validation, B independent blind/report correctness, engineering good/defect/unknown gates §6.3, EXP-11/13 bounded. Dedup-dependent field may be tested with declared fixture; no fake full PASS until actual G05/G06. | New catalog/policy, expert calibration records, actual evaluation reports, model ADR. |
| G05 | Authorized candidates, exact/fuzzy/semantic, same topic hard negatives, strict duplicate recall ≥.80, duplicate-or-review recall ≥.90, review share ≤.15, 0 false hard-negative merges, 0 silent duplicate admission; atomic concurrency tests. Source-disjoint labels and all attempts. | Dedup evidence and acceptance. |
| G06 | Real ≥50 attempts, ≥2 independent sources, VI/EN all seven forms; ≥1 new AI_VERIFIED each type, schema/deterministic pass ≥.85, verified yield ≥.40, exact evidence 100% accepted, 0 duplicate admissions; max2 refinements, ≥1 genuine corrected independently passed version, no no-op/history overwrite; shortfall accounted. Complete R03/R07, GEN-EVAL-PERF-01, XD-01 within registered bounds, final RAG/model ADR, rerun affected dependency gates. | Generation + evaluation traces, final RAG decision, per-type performance, 7 actual verified forms. |
| G07 | Actual authorized lecturer decision on all 7 newly verified types, exact version/valid rubric, reject reason, stale/unauthorized/admin/AI cannot approve, audit and active bank persistence. ≥2 exam variants, quotas/scoring/snapshot stability after edit/revocation, actual PDF/DOCX/key and compatible Moodle XML/GIFT semantics; incompatible types rejected with 422, no unauthorized export. Live LMS roundtrip separate if unavailable, no fake. | Real decisions, bank/exam snapshots, export files and tests. |
| G08 | Actual OIDC/API/PG and 23 routes, populated states, workflow, 3 viewports, comparable visual diff ≤3% (owner-approved exception only), zero serious/critical a11y findings, overflow/uncaught errors, role denial, partial eligibility, new rubric version reports and shortfall UI. | Browser records, 23-route inventory, screenshot diffs, a11y results. |
| G09 | Independent audit only: no auto fixes, trace 7 types source hash to evidence/DRAFT/independent report/lecturer/COMPLETE/exam/export, restart persistence, real Docker, all 32 BR, all current evidence and 6 release decisions, archive 20-report portfolio. No fake PASS or silent deferred obligations. | Final engineering audit, research/production gaps, immutable evidence manifest. |

G02 follow-ups retained: j=0/3 insufficient fragment abstain (not blanket abstain), URL-only vs substantive evidence recall ≥.90, PTIT sparse matrix p9/p12 watermark and cell-specific abstention, CTU03 split `quan hệ tuyến`/`tính` intact context, CTU04 quarantined v1 vs READY corrected v2 version binding (under new partial policy verify same blocked evidence, do not override original recorded verdict).

### 13.1 Six release decisions

| Release gate | Required evidence |
|---|---|
| IMPLEMENTATION_COMPLETE | All retained features/7 types/contracts and mandatory unit/integration checks, no P0, no policy bypass. |
| INTEGRATION_COMPLETE | Actual 7 types document-to-COMPLETE-to-exam/export, exact IDs, independent evaluation/lecturer, valid persistence. |
| DOCKER_READY | Full local Compose build/health/migration, model/digest and actual HTTP/DB/worker/restart recovery, G01 resource floor. |
| DEMO_READY | Previous 3 gates plus actual UI parity/accessibility and approved engineering quality/performance scope, no unresolved critical blockers. May have expert research/production gaps explicitly recorded. |
| RESEARCH_VALIDATED | Independent 500 human gold + 2 experts, all §11 targets and methodology met, cross-domain claims bounded; cannot substitute AI adjudicator. |
| PRODUCTION_READY | Approved server/IdP/TLS/data policies, backup-restore, HA/SLO as applicable, load/security/pentest/operations evidence, institutional approval when required. Not achieved by demo. |

20-report portfolio (retain actual historical report identifiers; reconcile index rather than fake empty reports): executive/system, status, business rules, technology/ADRs, architecture, database, API, document intelligence, RAG, generation, types/pedagogy, QQAF new catalog/spec, independent eval/human review, academic sources, security/testing, experiment results, runtime evidence, source snapshot, live integration, criterion consistency/source evidence. Each report references current evidence and known stale/blocked obligations.

### 13.2 UI route coverage (23 retained)

| Route | Existing component/behavior reference | Acceptance owner |
|---|---|---|
| `/trang-chu` | HomePage.tsx · Công khai | G08 |
| `/gioi-thieu` | AboutPage.tsx · Công khai | G08 |
| `/huong-dan` | GuidePage.tsx · Công khai | G08 |
| `/lien-he` | ContactPage.tsx · mailto | G08 |
| `/dang-nhap` | LoginPage.tsx · authorize, auth/me | G08 |
| `/dang-ky` | RegisterPage.tsx · mailto | G08 |
| `/ho-so` | WorkspacePage.tsx · auth/me | G08 |
| `/quan-ly-hoc-phan` | WorkspacePage.tsx · subjects, clos, members | G08 |
| `/quan-ly-tai-lieu` | DocumentsPage.tsx · documents, jobs, events | G08 |
| `/sinh-cau-hoi` | GeneratePage.tsx · documents, generation-plans, generation-jobs | G08 |
| `/quan-ly` | QuestionWorkspace.tsx · questions, share-scope | G08 |
| `/kiem-duyet` | ReviewPage.tsx · questions, evaluations, reviews | G08 |
| `/tong-ket` | QuestionWorkspace.tsx · questions, subjects | G08 |
| `/lam-de-thi` | BankAndExamsPage.tsx · exams | G08 |
| `/lam-de-thi/:examId` | BankAndExamsPage.tsx · question-bank, exams, exports | G08 |
| `/lich-cong-viec` | WorkspacePage.tsx · jobs | G08 |
| `/tong-quan` | DashboardPage.tsx · admin/system, jobs | G08 |
| `/nhat-ky-he-thong` | AdminWorkspace.tsx · audit-logs | G08 |
| `/duyet-ai` | QuestionWorkspace.tsx · questions | G08 |
| `/danh-muc` | AdminAuditPage.tsx · organizations, programs, plos, subjects | G08 |
| `/quan-ly-nguoi-dung` | AdminWorkspace.tsx · users | G08 |
| `/quan-ly-moodle` | AdminWorkspace.tsx · exams, exports | G08 |
| `/quan-ly-job` | AdminWorkspace.tsx · jobs, cancel | G08 |

## 14. Governance mới và kế hoạch chuyển đổi

**Không dùng khóa cứng công nghệ như một gate đầu ra.** Owner giữ quyền phê duyệt mục tiêu, business policy, quality/release gates, rubric chính thức, budget/ destructive/data access. Agent tự quyết technical choices, model, indexing, code, dependency version, migration/adapters/refactor trong approved envelope với ADR và evidence; không phải hỏi owner từng ADR. Không tự nâng ngân sách, dùng credential owner, xóa dữ liệu hoặc thay đổi business/gate. Chủ dự án đã xác nhận nguyên tắc này; cơ chế thực thi mới chưa được cài đặt vào ứng dụng. Xem [Governance Policy](../governance/Governance_Policy.md); mã tham chiếu tools/evidence_policy.py được kiểm thử offline, không là trusted launcher hay chứng nhận live.

### 14.1 Lightweight evidence-based change control

Mỗi ADR ghi ID/date, requirement IDs, before/after, alternatives, impact on DB/API/UI/AI/resource/security, test/budget, affected evidence IDs, source/config hashes, rollback và decision. Duy trì dependency graph `requirement -> contract -> implementation artifact/config -> test/dataset -> evidence -> stage/release gate`. Bất kỳ change nào ảnh hưởng contract/evidence làm affected evidence `STALE`, lan truyền đến downstream; không tự overwrite PASS lịch sử. Agent chạy regression trong phạm vi/budget được duyệt, thu proof và tạo new revision verdict, chỉ restore current gate khi mọi dependency hợp lệ. Các evidence không bị ảnh hưởng reuse bằng hash và rationale. Việc đánh dấu STALE không phải xóa lịch sử hoặc miễn gate. Reviewer/owner kiểm stage handoff và final release theo evidence, không duyệt từng thay đổi kỹ thuật. Nếu thay đổi policy/quality gate hoặc ngân sách, owner phê duyệt prospectively; test không dùng lại observed holdout để claim unseen. Technical changes ngoài envelope -> BLOCKED, không bypass.

### 14.2 Historical safety và activation blocker

Guard/Launcher 2.2.0 lịch sử bind immutable scope/protocol, staged source locks và technical project string. G00 bootstrap synthetic fixture trong proposal V3.2 chứng minh khả năng khởi tạo namespace mới dưới đúng technical identity, **không chứng minh** hỗ trợ Agent-driven invalidation hoặc QQAF catalog mới. Không giả định bootstrap đó đủ cho V1; không sửa lịch sử, không lặp thêm vòng tooling nặng chỉ để qua guard. Owner cần phê duyệt rõ governance mechanism mới (một versioned policy/registry và evidence lifecycle kiểm toán được, quyền thực thi tách lịch sử). Nếu dùng frozen bootstrap cho genesis mới thì phải kiểm compatibility của scope, policy, full QQAF runtime, live contract, fresh external credentials và six reviewed pins; nếu tooling không hỗ trợ policy linh hoạt, dùng owner-approved independent governance cho baseline mới thay vì bypass guard cũ. Không cài mới/bỏ guard tự động, không cung cấp secret/keys. Không phát hành owner approval từ Agent. Baseline mới là prospective; workspace/DB/Docker/trust namespace cô lập hoặc biện pháp isolation có bằng chứng, không tác động D:\NCKH lịch sử. Cần xác minh khả thi trên hardware trước chạy.

### 14.3 Evidence reuse và thứ tự triển khai

| Work package | Nội dung thực hiện | Impact / cần làm mới |
|---|---|---|
| WP0 | Hợp nhất baseline, quyết định owner, exact thresholds/budgets, governance activation, dependency map. | G00 mới; giữ toàn bộ hồ sơ cũ, không auto-lock. |
| WP1 | Verify current source/runtime and reusable G00/G01/G02 evidence. | G01 unchanged subset reuse, changed workload remeasure; G02 partial rule changes invalidate affected tests. |
| WP2 | Canonical identity, dependency closure, partial eligibility, correction/reindex migration/API. | G02/G03, PG, UI, downstream scope; reverify actual source/version/security. |
| WP3 | G03 retrieval-only calibration and candidate qualification, PERF-01 with actual pipeline. | No new R2; 88 max PERF, approved scope first. |
| WP4 | QQAF new academic/source research and expert calibration (design starts G00), independent evaluator qualification. | All catalog/policy, schemas, reports, evaluator tests; legacy results history. |
| WP5 | Dedup, generation integration, final paired RAG comparison, GEN-EVAL-PERF and cross-domain. | G05/G06; finalize RAG/model ADR after downstream proof; revalidate stale G03/G04 evidence. |
| WP6 | Lecturer workflow, bank, exam and export, full UI. | G07/G08, real exact-version approvals and actual files. |
| WP7 | G09 release/evidence audit; research gold/production separate. | No fabricated status. |

### 14.4 Historical facts and source register

R1 official FAIL harness abort; R2 official FAIL 4/9, gates 1/2/3/4/6 failed. R2 280 logical/physical calls, 1666.225 s, peak 4202 MiB, PG17 provenance 6635/6635 and security 10/10 for that run. Dense-only observed G+C 25/28 vs official 21/28; span recall 10/28 vs 11/28 official metric, text diagnostic 28/28 for both; cross-platform drift unresolved. This is observed engineering data, not human gold, not generalization, not winner. No R3. G00/G01/G02 historical approved locks remain; G02 bounded engineering exception AI-authored labels/observed regression, research false. Evidence reuse requires actual digest/contract/label equivalence; no automatic new approval. G03-PERF-01 zero attempts, all NOT_TESTED. Proposed V3.2 never installed according to supplied report. This document does not execute benchmark, change repository or registry, expert-validate full QQAF catalog, or prove runtime parity.

| Input artifact | SHA-256 of bytes read / scope |
|---|---|
| `QBankCTU_V3_BASELINE.md` | `11824514bdb78dac829869b7f0c5cc59aaff786b3200e2fdb8997a4aaa0ffd35` |
| `QBankCTU_V3_FINAL_DESIGN.md` | `11824514bdb78dac829869b7f0c5cc59aaff786b3200e2fdb8997a4aaa0ffd35` |
| `QBANKCTU-V3.2-LECTURER-WORKFLOW.zip` | `92ce77f1cba2dac2c8ab3ea56862000a5f3509a6f11fcce74eacb61b459f3fde` |
| `G03_FINAL_R2_FAIL_CLOSURE.zip` | `ac88fb7310eaf78d49095cfb829971350b7f85b4544acca4c82c2f30facf9018` |
| `G03_PROJECT_DECISION_PROPOSAL.md` | `3d210e2b1ed9ef99697c1675861e076d32eb9cb53cdd7b6dcb3f2a6402415fbd` |
| `G02_REVIEW_20261221T212827Z.zip` | `8296be975ea9706e7cefb9a661bed22d47f3740ef60406752f3d626f708c8605` |
| `QBankCTU_V3_1_STAGED_REPAIR_PROMPTS.zip` | `7462bd5c60f62ad58fa1e897cb8082fdd6d188aa92a4559dcfda6fdf119915b5` |

The hashes above identify local input bytes; not an independent audit of every archive payload or an owner trust pin. The 43 answers in this conversation are the controlling owner design decisions. V3.2 ZIP was read directly (four files, 131 requirement rows), G02 stage report and staged G04/G06 instructions consulted. R2 facts inherited from supplied official report/history; archive hash identification not new execution. Tài liệu V1 bổ sung register nguồn công khai đã truy xuất và catalog ứng viên; chưa phải full-text systematic review hay thẩm định chuyên gia. Nguồn V3.3 lịch sử giữ nguyên.

## Phụ lục A — 32 quy tắc nghiệp vụ gốc (giữ nguyên)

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

## Phụ lục B — Ma trận chuyển đổi yêu cầu (131 nghĩa vụ kế thừa)

The 52 T, 32 BR, 15 EXP, 23 UI, six release gates and three supplements (131 total) from V3.2 matrix are retained below. The main specification controls acceptance; row-specific historical claims are not PASS. `REVALIDATE` = reuse only with verified invariants, not automatic approval. `SUPERSEDED` means old default replaced prospectively; historical evidence retained. Row references to QQAF V1.1 are interpreted as new rubric after approval, not catalog count/threshold retention. New F01–F18, EXP-09N, GEN-EVAL-PERF-01, XD-01 and rubric/partial/governance obligations are additive and mapped in main sections.

| ID | Disposition and current acceptance focus | Stage |
|---|---|---|
| `T01` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T02` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T03` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G08 |
| `T04` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G08 |
| `T05` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G08 |
| `T06` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T07` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T08` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T09` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T10` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G03 |
| `T11` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G01 |
| `T12` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G01 |
| `T13` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G07 |
| `T14` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T15` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T16` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G02 |
| `T17` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G02 |
| `T18` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G02 |
| `T19` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G02 |
| `T20` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G03 |
| `T21` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G03 |
| `T22` | OPTIONAL/BENCHMARK candidate; historical results retained; §10.2 | G03 |
| `T23` | OPTIONAL/BENCHMARK candidate; historical results retained; §10.2 | G03 |
| `T24` | OPTIONAL/BENCHMARK candidate; historical results retained; §10.2 | G03 |
| `T25` | SUPERSEDED Dense-only default; Direct evidence + bounded candidate selection §10.2 | G03 |
| `T26` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G07 |
| `T27` | BENCHMARK local independent candidates, no fixed winner §6/10 | G06 |
| `T28` | BENCHMARK local independent candidates, no fixed winner §6/10 | G04 |
| `T29` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G04 |
| `T30` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G01 |
| `T31` | DEFERRED production infrastructure and independent evidence | G09 |
| `T32` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G06 |
| `T33` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G06 |
| `T34` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G04 |
| `T35` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G04 |
| `T36` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G05 |
| `T37` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G04 |
| `T38` | SUPERSEDED V1.1 catalog/policy; redesign and qualify §6 | G04 |
| `T39` | SUPERSEDED V1.1 catalog/policy; redesign and qualify §6 | G04 |
| `T40` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G06 |
| `T41` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G07 |
| `T42` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G01 |
| `T43` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G07 |
| `T44` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G07 |
| `T45` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T46` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G09 |
| `T47` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G09 |
| `T48` | Independent expert research gate §11, blocked until evidence | G09 |
| `T49` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T50` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G01 |
| `T51` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `T52` | Retain; revalidate applicable dependencies; verify current dependency/contract per §13–14 | G00 |
| `BR-001` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G06 |
| `BR-002` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G06 |
| `BR-003` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-004` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-005` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-006` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-007` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-008` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-009` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-010` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-011` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-012` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-013` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-014` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-015` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-016` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G03/G06 |
| `BR-017` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G03/G06 |
| `BR-018` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G06 |
| `BR-019` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G05/G06 |
| `BR-020` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G06 |
| `BR-021` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-022` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-023` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-024` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-025` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-026` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-027` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-028` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-029` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G04 |
| `BR-030` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G07 |
| `BR-031` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `BR-032` | FIXED unchanged business rule; test actual workflow §4/6/13/Appendix A | G07 |
| `EXP-01` | Retain pgvector; verify current dependency/contract per §13–14 | G03 |
| `EXP-02` | Retain fenced PG queue; verify current dependency/contract per §13–14 | G01 |
| `EXP-03` | Retain selective OCR; verify current dependency/contract per §13–14 | G02 |
| `EXP-04` | Retain format-specific parsing; verify current dependency/contract per §13–14 | G02 |
| `EXP-05` | Retain BGE-M3 CPU; verify current dependency/contract per §13–14 | G03 |
| `EXP-06` | Historical evidence retained; bounded candidate comparison if needed §10 | G03 |
| `EXP-07` | Historical evidence retained; bounded candidate comparison if needed §10 | G03 |
| `EXP-08` | Historical evidence retained; bounded candidate comparison if needed §10 | G02/G03 |
| `EXP-09` | Historical FAIL retained; EXP-09N prospective not R3 | G03/G06 |
| `EXP-10` | Historical evidence retained; bounded candidate comparison if needed §10 | G06 |
| `EXP-11` | New rubric/evaluator qualification, retain independence §6 | G04 |
| `EXP-12` | Retain semantic duplicate comparison and hard negatives.; verify current dependency/contract per §13–14 | G05 |
| `EXP-13` | New rubric/evaluator qualification, retain independence §6 | G04 |
| `EXP-14` | Retain G01 resource controls and separately bounded integrated workload; verify current dependency/contract per §13–14 | G01/G09 |
| `EXP-15` | Retain local OIDC lifecycle evidence; verify current dependency/contract per §13–14 | G07/G08 |
| `UI /trang-chu` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /gioi-thieu` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /huong-dan` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /lien-he` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /dang-nhap` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /dang-ky` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /ho-so` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /quan-ly-hoc-phan` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /quan-ly-tai-lieu` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /sinh-cau-hoi` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /quan-ly` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /kiem-duyet` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /tong-ket` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /lam-de-thi` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /lam-de-thi/:examId` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /lich-cong-viec` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /tong-quan` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /nhat-ky-he-thong` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /duyet-ai` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /danh-muc` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /quan-ly-nguoi-dung` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /quan-ly-moodle` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `UI /quan-ly-job` | Retain actual route/essential behavior, role and three-viewport proof §13.2 | G08 |
| `IMPLEMENTATION_COMPLETE` | Independent release decision §13.1; not inherited PASS | G09 |
| `INTEGRATION_COMPLETE` | Independent release decision §13.1; not inherited PASS | G09 |
| `DOCKER_READY` | Independent release decision §13.1; not inherited PASS | G09 |
| `DEMO_READY` | Independent release decision §13.1; not inherited PASS | G09 |
| `RESEARCH_VALIDATED` | Independent expert research gate §11, blocked until evidence | G09 |
| `PRODUCTION_READY` | DEFERRED production infrastructure and independent evidence | G09 |
| `PERF-01` | Retain all 90 targets, 22 fixtures, 88 attempts, 7962 s; partial outcome prereg §10.3 | G03 |
| `CANON-ID` | REVALIDATE partial eligibility, exact source/version, dependency closure §4/13 | G02/G03 |
| `EXAM-EXPORT` | Prospective integration proof; verify current dependency/contract per §13–14 | G07/G08 |

## Phụ lục C — Truy vết 43 quyết định của chủ dự án

| Owner answer | Requirement / location |
|---|---|
| Q1–4 | Full multi-course product, configuration not source changes, all seven types; §1/F01/F03/§5. |
| Q5–9 | VI/EN, rich content, partial eligibility, whole eligible KU accounting, versioned correction; §4/F02/F08/F09. |
| Q10–16 | Independent quality/speed gates, no fixed RAG, direct evidence, assigned/all authorized modes, bounded escalation, multi-source, optional advanced components; §4/§10.2/F06/F07/F16. |
| Q17–18 | Blueprint/coverage/dedup, shortfall visible; §4/F12/F14. |
| Q19 | Redesign rubric fully; §6. |
| Q20–22 | Lecturer edit/recheck, independent model pair, bounded automation and model comparison; §4/6. |
| Q23–25 | Laptop demo/server expansion, local-only AI, resource envelope; §1/9. |
| Q26–28 | Preserve PERF 90/88, generation+eval latency/verified/hour, laptop concurrency1; §9/10.3/10.4. |
| Q29–33 | CTDL + cross-domain, bounded representative comparisons with downstream quality, original research metrics, two experts/500 gold, preserve failures; §10/11. |
| Q34–37 | Agent technical autonomy with ADR/reverification, stage gates, reuse valid evidence, consolidated baseline; §13/14. |
| Additional 1–2 | Rubric full redesign, literature and expert calibration; §6/12. |
| Additional 3 | Automatic partial eligibility with warnings and dependency blocking; §4.1/10.3. |
| Additional 4 | Bounded RAG selection via quality, latency, question outcomes; §10.2. |
| Additional 5 | Toán, Kinh tế/Kế toán, Pháp luật, Sinh học; §10.5. |
| Additional 6 | Agent discretion in approved budget/invariants, ADR and automatic stale evidence, owner controls business and gates; §14. |

## 15. Trạng thái và bước tiếp theo

| Hạng mục | Trạng thái thực |
|---|---|
| Baseline V1 + 43 quyết định, 32 BR, 52 T, 7 types, 23 routes | SPECIFICATION_COMPLETE_CANDIDATE |
| QQAF catalog 53 criteria; crosswalk 71 ID | DESIGN_COMPLETE_CANDIDATE; expert calibration pending |
| QQAF decision reducer + evidence lifecycle reference | OFFLINE_CONTRACT_TESTED (29 tests tổng); not installed |
| Historical latency analysis | 56 generation, 21 evaluation rows recomputed; observed historical, not new calibration |
| GEN-EVAL-PERF targets & protocol | DESIGNED; owner freeze + V1 calibration pending |
| Governance V1 | POLICY_DESIGNED; reference tested; live activation pending |
| G03-PERF-01 | NOT_TESTED; 0/88 |
| V1 retrieval, partial eligibility, AI, cross-domain, end-to-end | NOT_TESTED |
| DEMO_READY / RESEARCH_VALIDATED / PRODUCTION_READY | BLOCKED pending evidence |

Đổi version active baseline thành V1 theo owner; không rename historical facts/IDs/hashes. Tất cả số liệu cũ là lịch sử, không thay thế V1 measurement. Không tuyên bố toàn bộ xanh. Thực hiện [cleanup & execution handoff](../maintenance/Project_Cleanup_and_Execution_Prompt.md) trong independent workspace sau kiểm tra dữ liệu và owner authorization; không cài đặt lên legacy baseline. Review candidate rubric và calibration/official budgets trước real run; chuyên gia thật xác nhận rubric. Mốc tiếp theo là live V1 activation, targeted reuse, partial eligibility and canonical identity, G03-PERF, candidate RAG, G04–G09. Không R3, không fake PASS hoặc sửa hạ gate sau observed holdout.

### V1 input provenance

- Predecessor `QBankCTU_V3_3_BASELINE.md`: `3c80c2d081190fc6843e40ab695db9778365f4626ab5860f07d89b24c49bd104`.
- `NCKH.zip`: inventory and selected source/benchmark reads, not full archive runtime audit. SHA-256: `32ca5d61e3c9cf6acd696eb6804cb6d85e4f0daedb4ecac99180ebe6a72f9364`.
