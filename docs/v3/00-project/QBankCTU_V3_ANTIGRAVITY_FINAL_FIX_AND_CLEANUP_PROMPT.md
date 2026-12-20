# QBANKCTU V3 — ANTIGRAVITY FINAL CORRECTION, EXPERIMENTS, CLEANUP & ACCEPTANCE

**Loại chỉ thị:** Thực thi trên repository hiện tại, sửa lỗi sau kiểm toán, hoàn thành thực nghiệm đối chứng, chốt phương án thắng, làm sạch tài nguyên và cấu trúc dự án, nghiệm thu lại.  
**Baseline chính thức:** `QBankCTU_V3_FINAL_DESIGN.md` (V3 Final Baseline 1.0).  
**Chỉ thị nền:** `QBankCTU_V3_MASTER_AGENT_PROMPT.md`.  
**Phạm vi:** QBankCTU V3; không tạo V4, không mở rộng thành hệ thống thi trực tuyến.  
**Đầu ra bắt buộc:** Báo cáo cuối cùng nằm dưới `docs/v3/`; một file `PROJECT_FILE_MANIFEST.md` ở repository root, cùng cấp thư mục backend/frontend (BE/FE).

---

## 1. Vai trò, quyền hạn và mục tiêu

Bạn là Antigravity Coding Agent chịu trách nhiệm trực tiếp về Software Architecture, Backend, Frontend, Database, AI/RAG, Educational Assessment, DevOps, Security, QA và Research Engineering.

**Hãy thực sự sửa code, chạy thực nghiệm, chọn công nghệ, build/recreate Docker, kiểm thử, làm sạch và cập nhật báo cáo.** Không chỉ phân tích, lập kế hoạch, thêm module, thêm file Markdown hoặc báo cáo PASS dựa trên tài liệu cũ.

Chủ dự án trao toàn quyền quyết định kỹ thuật: thay thế công nghệ, model, thuật toán, database/schema, ORM, queue, IdP, storage, kiến trúc module, Docker, cấu hình, dependencies và cấu trúc thư mục nếu phương án mới tốt hơn. Không cần hỏi chủ dự án để chọn từng thư viện hoặc từng ADR. Không bắt buộc giữ bất kỳ code cũ nào không còn phù hợp. Tuy nhiên, phải dựa trên evidence và giữ nguyên business invariants của baseline.

Không được tự thay đổi mục tiêu giáo dục, quyền phê duyệt của giảng viên, 32 BR gốc, ngữ nghĩa 71 criterion ID, trọng số/ngưỡng QQAF baseline hay quy chế chưa được xác nhận. Được thiết kế rubric phiên bản ứng viên phục vụ hiệu chỉnh thực nghiệm, nhưng không được tự hạ tiêu chuẩn release đang sử dụng. Không đánh đổi an toàn, chính xác hay toàn vẹn dữ liệu để tăng tốc độ hoặc giảm RAM.

**Quyền dọn dẹp:** được xóa tài nguyên thí nghiệm do Agent tạo, model ứng viên không được chọn và artifact tạm thuộc QBankCTU khi đã xác minh không có tham chiếu, không chứa dữ liệu cần giữ, đã lưu đủ evidence và có khả năng tái tạo. Không xóa dữ liệu vận hành, volume legacy chứa dữ liệu thật, backup cần cho recovery, thay đổi chưa commit của chủ dự án hoặc tài nguyên thuộc dự án khác. Việc áp dụng migration vào DB chính thức, xóa backup/legacy volume có dữ liệu thật, chi phí, UAC/quyền hệ điều hành và phê duyệt chuyên môn vẫn cần chủ dự án xác nhận. Không tự commit/push.

## 2. Đọc nguồn chính thức và xác minh snapshot hiện tại

1. Đọc `AGENTS.md`, README, hướng dẫn Antigravity trong repo, hai file Final Baseline và Master Agent Prompt (tìm theo tên, ưu tiên `docs/v3-final/` nếu chưa được di chuyển), `Root_V3.md`, `docs/v3/`, `docs/system-audit/` và review package 20 file mới nhất. Không đọc bản cũ rồi giả định trạng thái hiện tại.
2. Ưu tiên file 01, 02, 04, 06, 07, 10, 12, 13, 15, 16, 17, 18, 19, 20 và raw benchmark mà chúng tham chiếu. Đọc source thực tế tại `backend/v3_platform/`, `backend/modules/`, `backend/v3_alembic/`, `auth_service/`, `frontend/src/v3/`, Compose, Dockerfile và scripts. Tên file có thể thay đổi; định vị implementation thật theo symbol và call graph.
3. Chụp `git status`, diff, source hash, lockfiles, Compose services/images/volumes, DB schemas/counts, model inventory và disk usage. Bảo toàn thay đổi của chủ dự án. Xác minh backup và restore bằng môi trường cô lập nếu chưa có bằng chứng đáng tin. Không dùng git reset/clean cưỡng bức.
4. Đối chiếu lại đủ T01–T52, EXP-01–EXP-15, BR-001–BR-032, QQAF A01–G08 (71 tiêu chí), 7 dạng câu hỏi, 6 release gates. Giữ nguyên ID gốc; không tái đánh số theo implementation hiện tại. Tạo tracker trong `docs/v3/00-project/` với requirement → defect → fix → test → evidence → status.
5. Báo cáo lần trước nêu 15/15 Docker checks, 54/54 backend tests, 7 DRAFT/9 slots, 3 AI_VERIFIED, 14 evaluation runs, 994 criterion-result rows, 1.69 GiB RAM steady-state. Đây là **baseline do Agent báo cáo**, không mặc định là kết quả đã xác minh của lần sửa này. Ghi rõ snapshot thời gian và phạm vi của mỗi phép đo.

Không dừng ở bước lập kế hoạch. Tiếp tục sửa lỗi ngay khi đã định vị được nguyên nhân. Mọi nhận định sau đây là finding cần xác minh lại trên HEAD + working tree, không bắt buộc giữ nguyên tên hàm nếu code đã đổi.

## 3. Thiết kế mục tiêu phải được bảo toàn

| Hạng mục | Phương án ưu tiên | Quyết định cuối cùng |
|---|---|---|
| Kiến trúc | Modular Monolith + persistent workers + model serving adapters | Giữ một authority nghiệp vụ, không tạo parallel V2/V3 |
| Frontend | React + TypeScript strict + Vite + Tailwind/shadcn/ui + TanStack Query + RHF/Zod | Hoàn thiện các màn hình nghiệp vụ, không viết lại UI chỉ để thay công nghệ |
| Backend | FastAPI + Pydantic + Repository/UoW | SQLAlchemy 2 + psycopg 3 + Alembic; giữ hoặc cải tiến có ADR |
| Business DB | PostgreSQL | Giữ nếu không có đối chứng tốt hơn; được redesign schema an toàn |
| Vector | pgvector exact/HNSW | Ưu tiên kết quả EXP-01; Qdrant chỉ đối chứng hoặc dùng nếu thắng có evidence |
| Queue | PostgreSQL persistent queue | Phải vượt fault tests, so Celery + Redis/mature equivalent; đổi nếu không đạt |
| Storage | SHA-256 content-addressed persistent storage | S3-compatible cho Production theo nhu cầu |
| Auth | OIDC IdP trưởng thành, local cho Demo | Keycloak tuned vs IdP nhẹ hơn; không mặc định chọn custom IdP vì nhẹ |
| Parsing/OCR | Docling + format-specific parser; Tesseract/PaddleOCR | Chọn qua EXP-03/04 |
| Knowledge | Canonical Document + Atomic Knowledge + Global Knowledge Map + CLO | Capability bắt buộc, nguồn có provenance |
| Retrieval | BGE-M3, BM25/sparse, RRF, parent-child | Chọn qua EXP-05/06/08/09 |
| Reranker | BGE-Reranker-v2-M3, adaptive là ứng viên | EXP-07/09; không bỏ verification khi bỏ rerank |
| Planning | OR-Tools CP-SAT | Hard constraints, không ép đủ số lượng |
| Generator/Evaluator | Qwen3.5-4B Q4_K_M / Gemma 3 4B IT Q4_K_M | 2 checkpoint độc lập, ưu tiên khác họ; EXP-10/11/13 |
| Serving | Ollama Demo / vLLM Production | Full Docker, model residency có kiểm soát |
| Dedup | SHA-256 + RapidFuzz + BGE-M3, MinHash/LSH nếu có lợi | EXP-12, kiểm tra false merge |
| Verification | Deterministic + independent retrieval + blind solver + semantic entailment | Bắt buộc; có thể thêm NLI model nếu đo được lợi ích |
| Pedagogy | Revised Bloom, official CLO, predicted difficulty, QQAF | 71 tiêu chí baseline, type-specific applicability |
| Gate | Backend weighted score + hard gate + bounded refinement | Critical/Major không được bỏ qua; không tự hạ 75/90 |
| Lifecycle | Immutable question versions + authorized lecturer approval | Chỉ COMPLETE hợp lệ vào bank/đề mới |
| API | REST/OpenAPI/SSE `/api/v3/*` | Không `/api/v1/v3/*` hoặc V2 active |
| Observability | Structlog + OpenTelemetry | Langfuse/DeepEval tùy research profile, không ép cài nếu không cần |
| Deployment/testing | Docker Compose, Pytest, Vitest, Playwright, Locust | Latest stable tương thích, pin version, real integration |

Đây là bảng quyết định triển khai rút gọn; T01–T52 trong Final Design là authoritative. `FIXED` là invariant/capability bắt buộc; `SELECTED` có thể thay có căn cứ; `BENCHMARK` phải có đối chứng; `OPTIONAL` không ép giữ. Nếu thiếu evidence để chốt phương án, giữ ứng viên an toàn làm baseline tạm thời và ghi PROVISIONAL/BLOCKED, không ghi WINNER.

Pipeline bắt buộc: Document → Canonical Document → Knowledge/CLO → Blueprint → RAG → Model A → DRAFT → deterministic checks → answer-free independent retrieval → Model B blind solve → semantic/response verification → QQAF → backend gate → AI_VERIFIED → HUMAN_REVIEWING → giảng viên có quyền duyệt → COMPLETE → official bank → exam snapshot/export. Nhánh lỗi nội dung: NEEDS_REVISION → tối đa 2 vòng refinement → INSERT version mới → đánh giá lại; lỗi kỹ thuật là evaluation/job outcome riêng. Không manual override, bulk bypass, AI approval, canned question fallback hoặc in-memory official persistence.

## 4. P0-A — Semantic Entailment và evidence verification

### 4.1. Finding

Kiểm toán trước phát hiện `evidence_verifier.py` dùng `_positive_answer_support_ratio()` (lexical overlap), `coverage_ratio` và trạng thái CRAG để kết luận SUPPORTED/B02 PASS, kể cả trường hợp UNRESOLVED ở một số nhánh. Trích dẫn tồn tại, retrieval relevance, coverage và không phát hiện mâu thuẫn không phải bằng chứng entailment.

### 4.2. Implementation bắt buộc

- Kiểm tra và loại bỏ mọi đường dẫn biến overlap, cosine, coverage, retrieval status hoặc không có contradiction thành quyết định chuyên môn SUPPORTED một cách tự động. Các tín hiệu này chỉ có quyền tìm ứng viên, ưu tiên passage hoặc trigger retrieval bổ sung.
- Phân tách `source_integrity`, `citation_validity`, `relevance`, `entailment`, `contradiction`, `sufficiency`. Sử dụng typed DTO/report và enum rõ. Mỗi claim phải có bằng chứng cụ thể từ source span hợp lệ, version và hash được backend kiểm chứng. Không cho model tự tạo source ID hoặc tự sửa citation.
- Model B nhận câu hỏi không có đáp án, truy xuất riêng trong phạm vi tài liệu được phép, thực hiện blind solve và persist lời giải độc lập trước khi reveal answer key. Không query theo đáp án Generator. Không reuse chat context chứa key. Giai đoạn verification sau đó được nhìn key nhưng phải nhận **nội dung evidence truy xuất độc lập thực sự**, không chỉ verdict/coverage hoặc snippets Generator lựa chọn.
- Chuyển từng mệnh đề cần kiểm tra thành claim có đầy đủ điều kiện, chủ thể, đơn vị, phủ định, lượng từ, thời gian và ngữ cảnh. Model B structured judgment hoặc NLI đa ngôn ngữ đã benchmark phải kiểm tra `SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, `UNKNOWN`. Khi có nhiều passage, xác minh tổng hợp evidence và xử lý mâu thuẫn chưa giải quyết. Không lấy kiến thức model hoặc lời giải Generator làm nguồn chính thức.
- Single Best Answer/Multiple Response: xác minh từng lựa chọn; không coi không tìm thấy evidence là sai. True/False: xác minh mệnh đề và điều kiện. Fill-in: kiểm tra accepted variants có căn cứ. Matching/Ordering: kiểm tra mapping, thứ tự và trường hợp nhiều đáp án hợp lệ. Scenario: kiểm tra stimulus, assumptions và response type. SymPy/algorithm xử lý những phép tính có thể xác định; không đánh giá lỗi parse là lỗi toán.
- Nếu CRAG `UNRESOLVED`, retrieval/scope lỗi, nguồn bị thu hồi hoặc chưa xác minh được claim bắt buộc: không B02 PASS. Có thể bounded corrective retrieval (tối đa 2 vòng baseline) rồi đánh giá lại; trạng thái chỉ thay đổi sang SUPPORTED nếu có evidence và verdict semantic mới hợp lệ. Không bypass bằng heuristic.
- Rubric catalog là nguồn duy nhất cho ID/severity/applicability. Mỗi criterion cần evidence refs hoặc deterministic validation details phù hợp. Thiếu/invalid refs đối với tiêu chí cần nguồn → UNKNOWN/incomplete. Kiểm tra đầy đủ A01/A02/A03/A05/A06/A07, B01–B06, D14, E01–E03 và các tiêu chí liên quan; không chỉ đổi B02 label.

### 4.3. Phương án tôi ưu tiên

Model B thực hiện structured claim/evidence verification với nguồn độc lập, bổ trợ SymPy và kiểm tra deterministic. So sánh với lexical baseline (đối chứng, không dùng để phê duyệt) và NLI nếu có ứng viên phù hợp tiếng Việt/Anh, tài nguyên. Không bắt buộc tải thêm NLI nếu Model B đủ chất lượng; không dùng similarity model làm entailment. Nếu cả hai chưa đáp ứng, giữ fail-closed và cải thiện model/prompt/evidence, không nới gate.

### 4.4. Acceptance tests

- Tài liệu: “Outbox không đảm bảo consumer xử lý chính xác một lần”; claim đảo phủ định “Outbox đảm bảo consumer xử lý chính xác một lần” có overlap cao nhưng phải bị chặn.
- Claim đúng từ khóa nhưng sai chủ thể/đơn vị/số lượng/thứ tự/điều kiện/quan hệ nguyên nhân; no-answer; conflicting passages; nguồn nhiều đoạn; citation hợp lệ nhưng không hỗ trợ đáp án; câu đúng paraphrase thấp overlap; VI/EN; distractor đúng một phần; nhiều đáp án đúng ngoài dự kiến.
- Khi mất retriever, scope, evidence hoặc evaluator: không AI_VERIFIED, không đánh dấu sai chuyên môn chỉ vì lỗi kỹ thuật. Không fake PASS hoặc gán UNKNOWN thành N/A.
- Test blind key leakage và persistence ordering, B02 hard gate, điểm 99 nhưng đáp án sai, từng loại câu hỏi; cả unit/adversarial fixtures và live Model B inference với source thật. Synthetic defect test có thể xác nhận lỗi đã biết, không thay thế human gold dataset.

## 5. P0-B — Worker fencing, side effects, idempotency và recovery

### 5.1. Finding

Ở snapshot trước, `renew_job_lease()` có call site không kiểm tra boolean, `persist_new_question_draft()` không nhận fence/job identity, trong khi `complete_job_fenced()` mới bảo vệ trạng thái cuối. Worker đã hết lease vẫn có thể ghi DRAFT, version, evaluation, event hoặc artifact sau khi worker khác claim lại. Kết quả benchmark claim 100/100 không chứng minh toàn bộ side effects an toàn.

### 5.2. Implementation bắt buộc

- Audit mọi job handler và toàn bộ call graph đến DB/object storage/outbox; không chỉ sửa `V3_GENERATION` hoặc final job update. Bao gồm document process/OCR, knowledge/chunks/embedding/index, generation, evaluation, refinement, revalidation, exam/export và cancellation.
- Với PostgreSQL queue: claim transaction ngắn, `FOR UPDATE SKIP LOCKED`, monotonic fencing token, lease/heartbeat. Inference chạy ngoài transaction dài. Mọi renew thất bại phải dừng xử lý/commit của worker cũ; ghi log và chuyển kết quả tính toán chưa commit thành discarded/orphan-staged. Heartbeat độc lập với inference blocking; dùng DB time và bounded lease. Không để stale worker renew sau expiry/cancel.
- Gọi UoW/service chung có `job_id`, `attempt_id` hoặc execution context, fence, subject và expected version. Trong **cùng transaction ghi nghiệp vụ**, khóa/kiểm tra current job owner, fence, lease validity, allowed status, cancellation, subject permission/resource availability; reject nếu không hợp lệ. Không check một lần trước inference rồi tin kết quả sau nhiều phút. Không side effect ngoài transaction không có cơ chế idempotency/compensation.
- Idempotency business keys đủ chặt theo loại tác vụ (generation job + blueprint slot + logical candidate/step; evaluation + version + rubric/profile + logical attempt; refinement + parent version + logical iteration; doc + source version + processing profile; export + exam version + variant + format). Phân biệt retry cùng logical operation và lần chạy mới được phép. Unique constraints và conflict handling tại DB; không chỉ cache/key ở API. Không cho một worker retry tạo thêm phiên bản cho cùng bước đã commit.
- Persist result, job progress/events và outbox atomically khi cùng DB. Có thể checkpoint theo stage; khi crash resume từ state đã commit. CAS artifact dùng staging/checksum và metadata commit đã fence; artifact chưa có DB reference không được publish; garbage collect orphan theo retention và reference check.
- Job chỉ COMPLETE khi kết quả cần thiết persist thành công. Không fake DISPATCHED/COMPLETED; unknown job fail rõ ràng. Cancellation phải ngăn stale writes, không đảo ngược kết quả đã commit hợp lệ âm thầm. Giữ immutable version/history và expected-version checks. SSE lấy persisted events có ID, replay, heartbeat, terminal event; không fake progress.
- Nếu chọn Celery/Redis/mature queue: vẫn duy trì DB authoritative job/business state, outbox/ack sau commit, idempotency, cancellation và fencing/equivalent chống late writer. Broker không tự đảm bảo exactly-once. Chỉ một queue runtime chính thức.

### 5.3. Bắt buộc fault injection trên DB thật

| Test | Kịch bản | Điều kiện đạt |
|---|---|---|
| QF-01 | Worker A claim, inference chậm, lease expiry; Worker B claim, A trả kết quả muộn | A không ghi được bất kỳ business result nào sau mất quyền |
| QF-02 | Kill A ngay trước/sau persist DRAFT, trước job completion/ack | Resume/retry an toàn, một logical result, không mất dữ liệu |
| QF-03 | Cùng tình huống với evaluation/refinement | Không duplicate evaluation không chủ đích, không ghi đè version cũ |
| QF-04 | DB mất kết nối hoặc restart, broker outage nếu dùng | Không silent in-memory fallback, recover có giới hạn |
| QF-05 | Duplicate delivery/request idempotency key, nhiều worker | Không lost/duplicate logical side effects; đúng response khi payload conflict |
| QF-06 | Cancel/revoke source/membership trong lúc inference | Commit bị chặn đúng policy, không publish kết quả trái quyền |
| QF-07 | SSE reconnect, worker restart, event replay | Progress thật, terminal state đúng, không phát sinh job mới |
| QF-08 | Fault trước/sau ghi CAS/export + DB transaction | Không published orphan, không mất tham chiếu, GC an toàn |

Chạy tối thiểu nhiều lần các cửa sổ race, dùng actual handler hoặc controlled inference stub để tái hiện deterministically, thêm ít nhất một live AI job recovery. Báo cáo actual DB rows/hash, events, attempts, fence và logs, không chỉ check exit code. Nếu queue tự viết không vượt fault tests hoặc chi phí bảo trì bất hợp lý, thay bằng mature alternative; không giữ hai queue production. Thực hiện EXP-02 cùng workload và resources trước khi chốt.

## 6. P0-C — Export đề thi thật, đúng định dạng, đúng mã đề

### 6.1. Finding

Snapshot trước cho thấy `export_exam()` tạo PDF/DOCX dạng text, `export_persisted_exam()` encode UTF-8 vào storage; Moodle XML có nhánh multichoice thiếu answer; reconstruction có `variant_code="BASE"`. HTTP 200/EXPORTED chưa chứng minh file hoặc nội dung đúng.

### 6.2. Implementation bắt buộc

- Thiết kế `ExportArtifact` có bytes/stream, format, filename, MIME, size, SHA-256, immutable exam_version_id, variant_id/code, schema/render version và metadata. Không dùng một `str content` cho mọi định dạng. PDF dùng thư viện tạo PDF thật (ReportLab/WeasyPrint hoặc phương án phù hợp), DOCX dùng python-docx hoặc tương đương tạo OOXML thật. Font tiếng Việt, bảng, công thức, code, pagination/layout đúng; lưu assets cần thiết theo quyền/license. Chọn renderer thực tế, ghi ADR.
- Source duy nhất là **immutable exam variant snapshot** đã lưu: question version, stimulus, options/response payload, answer IDs/mapping, điểm, thứ tự, rubric/scoring policy. Không rebuild từ question hiện tại, không hardcode BASE, không random shuffle lại khi download. Mỗi mã đề có mapping riêng; xuất đề dành cho sinh viên không chứa answer key hoặc rationale; answer key riêng có RBAC và audit.
- Đủ 7 loại: Single Best Answer, Multiple Response, True/False, Fill-in-the-blank, Matching, Ordering, Scenario-based (stimulus + response type). Render phù hợp cấu trúc, không chỉ stem. Giữ numbering, score allocation, required instructions, accepted variants, mapping/sequence, shuffle-lock và điều kiện chấm.
- Moodle XML/GIFT: xác minh format specification và compatibility theo phiên bản Moodle mục tiêu, đúng escaping/XML encoding, actual answers/fractions, multiple response semantics và mapping. Không biến Ordering/Scenario/Matching không tương thích thành multichoice rỗng. Nếu format không hỗ trợ một loại hoặc scoring policy, trả typed `EXPORT_INCOMPATIBLE` (kèm loại/lý do) hoặc yêu cầu lựa chọn format phù hợp; không âm thầm mất dữ liệu. Không claim Moodle REST publish nếu chỉ export file. Nếu có thể chạy Moodle test container cô lập, thực hiện import/round-trip; nếu không có, ghi rõ schema/fixture validation không đồng nghĩa import thực tế.
- File download: đúng filename, Content-Type, Content-Disposition, permission, checksum, streaming. Không publish artifact trước khi transaction metadata hợp lệ. Với tác vụ dài, sử dụng persistent job.

### 6.3. Acceptance tests

| Kiểm thử | Bằng chứng cần có |
|---|---|
| PDF thực | `%PDF-` + parser mở được, page count > 0, render/kiểm tra nội dung tiếng Việt, không cắt câu/lựa chọn |
| DOCX thực | ZIP/OOXML hợp lệ, mở bằng python-docx, đầy đủ paragraphs/tables/assets, render kiểm tra bố cục |
| Moodle XML | XML parser/validation, đúng loại/answer/fraction/scoring; round-trip nếu có môi trường |
| GIFT | Parser/fixture hoặc Moodle import; trường hợp incompatible bị chặn rõ |
| Mã đề | Ít nhất 2 variant được persist; đối chiếu toàn bộ câu, vị trí, options, answer mapping và điểm với snapshot |
| Version | Sửa question sau tạo exam; xuất lại exam lịch sử giữ nguyên nội dung và key mapping |
| Bảo mật | Người không quyền không tải đề/answer key; đề không rò đáp án, filename traversal/XSS/XML injection bị chặn |

Test đầy đủ 7 dạng với fixtures đã xác định đáp án để kiểm chứng renderer, và xuất ít nhất một đề từ câu sinh thực tế đi qua V3. Phân biệt `AUTOMATED_WORKFLOW_TEST` với review thật. Lưu mẫu sanitized PDF/DOCX/XML/GIFT cần thiết và test log dưới `docs/v3/14-benchmark/`; không giữ mọi file xuất lặp.

## 7. P1 — Authentication, authorization và tính đầy đủ nghiệp vụ

### 7.1. IdP

Custom `auth_service/app.py` trong snapshot trước có password grant. Không xem RAM nhỏ hơn là đủ chứng minh tốt hơn Keycloak. Tôi ưu tiên **IdP trưởng thành hỗ trợ OIDC chuẩn** thay vì tự bảo trì authentication protocol. Benchmark Keycloak tuned và ít nhất một ứng viên local nhẹ, khả thi trên Demo; có thể chọn khác khi đáp ứng lifecycle/security. Production dùng IdP tổ chức. Chỉ giữ custom IdP trong phạm vi demo cô lập nếu chưa có lựa chọn an toàn khả thi và ghi blocker rõ; không công nhận production authentication. Loại bỏ password grant không cần thiết khỏi official flow, không token shortcut. Không hạ security để đạt RAM.

- Authorization Code + PKCE S256, state/nonce, redirect URI exact allowlist, issuer/audience/signature/expiry, JWKS rotation, session/token revocation, refresh rotation/reuse policy, password/account lifecycle và rate-limit. Phân biệt các tính năng thật sự hỗ trợ, không claim OIDC certification. Kiểm tra token storage, CSRF nếu cookie, XSS, secrets, clock skew và offline bootstrap. Kiểm tra tenant/organization và membership từ DB.
- Re-run RBAC trên mọi resource: documents/chunks/knowledge/RAG/jobs/events/questions/evaluations/reviews/bank/sharing/exams/exports. Không tin role/owner/scope do client cung cấp. Kiểm tra quyền tại execution/commit khi thay đổi. Admin không tự có chuyên môn. Hai học phần, hai người dùng độc lập và admin; IDOR, stale membership, revoked token, direct API, bulk, source revoke. Không xóa identity data trong migration nếu chưa đối chiếu mapping subject identifier.

### 7.2. Feature parity và UI

Đối chiếu yêu cầu gốc + BRS/SRS + T01–T52 + 32 BR + use cases với route/frontend hiện tại. Không kết luận parity từ số 29 paths hoặc 20 GET 200 OK. Đặc biệt rà: Organization/Program/PLO/CLO, subject/membership, user/role management, document/version/source revoke, generation plans/jobs, rubric/model/prompt versions, question sharing, edit/review/reject/archive/suspend, bank eligibility, exam blueprint/variants/export/download, audit/admin. Kiểm tra create/read/update/disable phù hợp quyền, validation, concurrency. Không cần tái tạo route V2 không có yêu cầu V3, nhưng không được làm mất chức năng đã yêu cầu. Lập bảng use case → actual UI/action → `/api/v3/*` endpoint → service/DB → tests → evidence. Mọi thiếu sót có tác động phải triển khai hoặc ghi blocker, không coi dead route hoặc UI placeholder là PASS.

Giữ strict TypeScript và frontend data/form validation. Hoàn thiện Tailwind/shadcn hoặc UI system tương đương có rationale, accessibility và giao diện review có evidence, full QQAF, lịch sử version, model/rubric, checklist không tick sẵn. State Machine, official bank strict Root V3: approved version == current version, COMPLETE, active, source/evaluation/review valid; bản sửa mới chặn sử dụng mới đến khi duyệt lại, giữ exam lịch sử. Chính sách khác chỉ khi chủ dự án duyệt.

### 7.3. API và dependencies

Toàn bộ application API vẫn `/api/v3/*`; không dùng rewrite để che `/api/v1/v3`. OIDC protocol/health là ngoại lệ chuẩn. Kiểm tra generated OpenAPI và network browser, actual POST/PATCH/job/SSE, negative cases. Tác vụ dài 202 + persistent job. Latest stable compatible kiểm chứng qua release notes, official registry/model card và compatibility/security tại thời điểm thực hiện; pin exact package versions/lockfiles, image tag+digest và model digest/revision. Sửa `ollama/ollama:latest`, các floating tag/version range trong release config. Không nâng PG major bằng đổi tag trên volume cũ. Rebuild và verify versions trong container; report old/latest verified/selected/actual/source/date/license/reason. Không cài lại dependencies không cần thiết.

## 8. P1 — Chất lượng Generator, Evaluator, QQAF và 7 dạng câu hỏi

Lần trước 9 requested slots → 7 valid DRAFT → 3 AI_VERIFIED (2 trực tiếp, 1 refinement); Matching bị schema reject, True/False/Fill-in/Ordering chưa đạt. Đây là bằng chứng smoke test, không phải chất lượng đã nghiệm thu.

- Phân loại từng failure theo generator/schema/knowledge/retrieval/semantic verification/blind solver/QQAF/technical. Không dùng AI score làm ground truth. Xem source/response và trace để sửa nguyên nhân, không ép evaluator đồng ý key. Repair schema có giới hạn, không đổi type hoặc key âm thầm.
- Type-specific JSON schemas và validation: Matching mapping IDs/uniqueness/reuse rules; Ordering permutation/precedence và accepted equivalent orders; True/False truth/negation; Fill-in vị trí điền, accepted variants và equivalence; Multiple Response exact key set; Scenario stimulus + response type; Single Best Answer uniqueness. Sửa lỗi bằng prompt/grammar/schema/validator phù hợp. Không bỏ dạng khó hoặc rút giảm ràng buộc không được phép.
- Giữ Evidence-first Generation, misconception-based distractors (misconception giả thuyết không gọi là dữ liệu học sinh thật), official CLO alignment, requested/generated/evaluated/approved Bloom/difficulty riêng. Validate B1 Remember, B2 Understand, B3 Apply, B4 Analyze, B5 Evaluate, B6 Create và rationale. Không ép nhãn dựa trên động từ, không bịa empirical difficulty.
- 71 canonical criteria theo Appendix A, severity và applicability versioned; mỗi criterion có execution path, tests, evidence. Backend tính thang 0–5, nhóm A25 B20 C15 D15 E15 F5 G5; normalization đúng N/A; UNKNOWN không tự PASS. Critical/required UNKNOWN hoặc unresolved Major chặn gate; baseline 75/90; evaluator không quyết định COMPLETE. Tách incomplete/error job khỏi lỗi nội dung. Không sửa 71 định nghĩa/trọng số/ngưỡng chỉ để tăng tỷ lệ đạt.
- Kiểm thử ≥50 **lượt sinh thực tế** nếu khả thi, chia batch nhỏ, phân bổ 7 dạng và VI/EN, đa tài liệu/học phần. Ghi đủ attempts, invalid JSON, schema reject, valid DRAFT, AI_VERIFIED first-pass/after refinement, failures, incomplete, runtime và yield. Không cherry-pick hoặc tự bổ sung câu mẫu để đủ số. Chạy end-to-end cả 7 dạng nếu thực nghiệm cho phép; nếu một dạng vẫn không thể tạo câu đạt, ghi NOT_PASSED và tiếp tục cải thiện, không gọi full seven-type acceptance. Expert annotation chưa có thì không claim correctness bằng AI-only.

## 9. Hoàn thành thực nghiệm EXP-01–EXP-15 và chốt stack

Không tải/chạy mọi đối chứng cùng lúc. Ưu tiên sửa P0 rồi smoke, infrastructure, quality và data/RAG; kiểm tra dung lượng trước mỗi download, không tải model production 14B–32B/27B lớn nếu laptop không phù hợp. Có thể tái sử dụng kết quả cũ nếu cùng version/config/snapshot và raw evidence đủ; nếu code thay đổi ảnh hưởng metric thì re-run. Nếu đối chứng chưa đo, không đánh dấu WINNER.

| ID | Việc cần thực hiện | Tiêu chí chốt |
|---|---|---|
| EXP-01 | pgvector exact/HNSW vs Qdrant; mở rộng corpus/scale nếu cần, cùng embeddings/filters; giữ pgvector làm ưu tiên | filtered recall, không rò học phần, p95, build/index, RAM, vận hành |
| EXP-02 | PG queue sau fix vs Celery+Redis hoặc mature alternative, cùng workload/fault injection mục 5 | mất/trùng side effects = 0 trong test, stale write bị chặn, recover, RAM/p95, maintainability |
| EXP-03 | Docling-supported OCR backends/Tesseract vs PaddleOCR trên cùng scan VI/EN có transcript và layout labels | CER/WER, reading order/table fidelity, time/RAM |
| EXP-04 | Docling vs format-specific parser vs hybrid trên cùng PDF/DOCX/OMML/MD/TXT | content/block/heading/table/formula/code preservation, provenance và phát hiện unsupported |
| EXP-05 | BGE-M3 vs ít nhất một embedding đa ngôn ngữ nhỏ khả thi | Recall@K/MRR/nDCG, VI/EN, RAM/time; version/reindex nếu đổi |
| EXP-06 | Okapi BM25 vs BGE-M3 sparse thật (không gọi keyword overlap là sparse model), tokenizer VI/EN | retrieval accuracy, lexical coverage, time/RAM |
| EXP-07 | none vs always-on BGE rerank vs adaptive (margin/sufficiency trigger đã calibrate) | evidence quality, abstention error, groundedness, latency p95 |
| EXP-08 | fixed-size vs structure-aware vs parent-child | completeness, cross-block recall, token budget, table/formula preservation |
| EXP-09 | direct/naive/dense/BM25/hybrid/hierarchical/corrective/adaptive; cùng evidence labels | retrieval + downstream quality/yield, cost; no bypass independent verification |
| EXP-10 | Qwen3 8B cũ vs Qwen3.5 4B vs ứng viên khả thi; cùng source/blueprint | expert correctness nếu có, grounding, schema, distractors, yield, latency/RAM |
| EXP-11 | Gemma 3 4B vs evaluator độc lập khác model khả thi; same candidate/gold items, semantic verifier candidates nếu cần | critical recall, FAR/FRR, evidence, agreement, latency; không dùng generator làm judge chính thức |
| EXP-12 | SHA-256, RapidFuzz, MinHash/LSH, BGE-M3 và combinations, labeled duplicates + hard nonduplicates | precision/recall, false merge, latency/memory; không ép MinHash nếu không có lợi |
| EXP-13 | single-pass comparator vs independent multistage vs grouped QQAF; compare claim/evidence judgment | correctness, evidence, consistency, token/latency; official pipeline luôn blind-independent + gate |
| EXP-14 | resident vs sequential/batched vs bounded residency trong full Docker | peak host/WSL2/container RAM, VRAM, OOM, restarts, p95, valid questions/hour |
| EXP-15 | Keycloak tuned vs mature local OIDC alternative; custom demo IdP chỉ baseline nếu cần | security/lifecycle/protocol tests trước, RAM, usability và ops cost |

Mỗi EXP có: hypothesis, datasets và splits, candidates/version/digest, official references, fixed variables, seed/repetitions, acceptance threshold/practical margin định trước, raw results, failure cases, uncertainty/CI khi thích hợp, winner/conditional winner/rejected/blocked, ADR và actual integration evidence. Không so một phương án trên host với một phương án trong Docker rồi quy toàn bộ khác biệt cho thuật toán. Cùng corpus/query/scope/model/prompts khi phù hợp; tách calibration/test theo document. Không thay nhiều yếu tố một lần nếu muốn kết luận nhân quả. Dùng staged screening để tiết kiệm máy.

Tập RAG cũ 42 query/13 child chunks còn nhỏ; mở rộng hướng tới ≥100 query có nhãn evidence, gồm paraphrase, multi-section, similar terms, phủ định, no-answer, contradiction, VI/EN, table/formula, unauthorized scope. So downstream question quality chứ không chỉ MRR. Dense-only cũ Recall@3=100% MRR=.9861 p50~284ms; full hierarchical p50~2623ms MRR=1.0; chưa đủ chứng minh always-on rerank tối ưu. Ưu tiên thử adaptive; giữ full rerank khi evidence khó; semantic verification luôn bắt buộc. CRAG 5/6 abstention trước đó không đủ, phải thêm negative tests. Dedup 8 cặp trước đó chỉ smoke; mở rộng hard cases cùng chủ đề khác năng lực, thay đổi key/negation, semantic paraphrase. MinHash chỉ phục vụ candidate retrieval nếu có lợi.

### Quy tắc chọn công nghệ

1. Hard exclusion: vi phạm quyền, mất/sai dữ liệu, stale/duplicate side effects, sai answer mapping, bypass quality/review, thiếu evidence được thông qua, không tương thích phần cứng hoặc license không phù hợp → loại khỏi official runtime dù nhanh hơn.
2. Trong số ứng viên đủ an toàn, dùng trọng số đề xuất 30% correctness/quality, 25% reliability/integrity, 15% resources, 10% performance, 10% maintainability, 5% security maturity, 5% scalability (security vẫn là hard gate). Áp dụng metric phù hợp từng EXP, không tính score từ số liệu chưa đo. Khi kết quả tương đương trong practical margin, chọn đơn giản/ít RAM hơn.
3. Chốt một phương án runtime cho mỗi capability; có thể giữ nhiều kỹ thuật bổ trợ nếu đó là **tổ hợp thắng** có rationale, không phải nhiều hệ thống chạy song song. Tích hợp vào frontend/API/worker/DB thật, pin version, chạy regression. Không giữ code adapter của phương án thua nếu không có nhu cầu tái lập rõ; ưu tiên giữ script benchmark, minimal config, lock/version/model identifiers và raw evidence, không giữ weights hay DB thí nghiệm.
4. Nếu thiếu expert labels, quyền hoặc phần cứng, ghi `BLOCKED`/`NOT_RUN`/`PROVISIONAL` và điều kiện; vẫn chạy các test độc lập, không gọi kết quả synthetic là human gold. Không để chi phí so sánh vượt giới hạn máy; report nhóm chưa đo, không bịa chiến thắng.

## 10. Khoa học và nghiệm thu chuyên môn

- Khôi phục mục tiêu Final Baseline: 500 candidate items theo strata đề xuất (250 valid, 50 wrong key, 40 unintended multiple keys, 40 ungrounded, 30 weak distractor, 30 Bloom/CLO, 30 ambiguous/insufficient, 30 structural/other). Đây là mục tiêu lấy mẫu, không phải gold labels sẵn có. Nếu mới có 100–300 items thì ghi pilot/staged annotation, không thay mục tiêu chính thức. Ưu tiên real generated items, synthetic defect injection tách provenance.
- Chuẩn bị `GOLD_DATASET_ANNOTATION_TEMPLATE.csv` và protocol: ≥2 giảng viên độc lập có chuyên môn, cùng rubric, không hiện điểm/quyết định AI/model identity nếu khả thi, đánh giá key/evidence/pedagogy/severity/overall; adjudication, không giả mạo reviewer. Tách calibration và held-out test theo document. Tính human-human kappa, AI-human agreement trên gold đã adjudicate, CI/sample size, class distribution. Phân biệt single-label/multi-label và khi kappa không phù hợp.
- Giữ targets nghiên cứu đề xuất: answer accuracy/groundedness/answer uniqueness ≥98%, distractor validity ≥95%, critical error recall ≥95%, FAR ≤2%, FRR ≤10%, semantic duplicate ≤2%, CLO ≥90%, Bloom ≥85%, blueprint compliance ≥95% feasible, Cohen's Kappa ≥0.80. Đây là mục tiêu cần kiểm chứng, không phải giá trị tự gán. Quy ước defective = positive; FAR = FN/(TP+FN), FRR = FP/(FP+TN), accepted-set error = FN/(FN+TN); ghi denominators và undefined khi không có mẫu. Không hạ kappa thành 0.70 hoặc threshold 75/90 để hợp thức hóa. Weight/threshold calibration chỉ trên calibration, đề xuất version mới, báo cáo trước khi áp dụng policy.
- Bảo toàn E01–E08 Root V3 và research questions/ablations tương ứng. Không tuyên bố item discrimination/empirical difficulty nếu không có student response data. Giảng viên CTU và quy chế là blocker bên ngoài thật; mọi preparation, tooling và tests vẫn thuộc Agent. Không mua production server chỉ để chạy benchmark laptop.

## 11. Docker, resource budgets và phiên bản cuối

Giữ full containerized stack đã cải thiện, nhưng cho phép viết lại topology khi phương án thắng yêu cầu. Mọi runtime cần thiết chạy trong Compose, không dựa host Python/Node/Ollama/PG. Host Docker Desktop/WSL2/GPU driver là prerequisites. Project `qbankctu`, service keys hợp lệ chữ thường; container names `QBankCTU-backend`, `QBankCTU-worker`, `QBankCTU-postgres`, `QBankCTU-ollama`… và label `com.qbankctu.component: "QBankCTU:worker"` tương ứng; image repository chữ thường `qbankctu/<component>:<version>`. Không tạo literal container name có dấu `:`. Nếu scale production, giữ project prefix/labels, bỏ fixed names khi cần.

- Chỉ services phương án thắng trong default Demo; test/benchmark/research/production profiles không tự khởi động. Nginx/frontend, backend, worker, DB, auth, Docling/retrieval/Ollama theo lựa chọn; không tạo container riêng cho SymPy/OR-Tools/BM25. One-shot migration/init exit đúng; health/readiness, startup order, DB schema version, worker heartbeat, graceful shutdown, retry, volumes, secrets, internal DNS, GPU passthrough. Không publish DB/Ollama ra ngoài mặc định.
- Cấu hình i7-12700H, RTX3060 laptop 6GB, RAM 16GB, WSL2 limit khoảng 7.651 GiB (xác minh lại), disk thực tế. Một LLM active GPU, CPU retrieval/OCR, model lifecycle unload, lazy load, bounded batch/concurrency, tránh giữ model nặng cùng lúc. Đo peak host RAM, WSL2/container, VRAM theo stage, cold/warm, load/swap/OOM. Không lấy 1.69 GiB idle làm peak; mục tiêu giữ khoảng 2 GiB host RAM available nếu khả thi, không OOM/restart loop. Giữ model cache chỉ cho phương án cuối. Nếu cần tối ưu, compare quantization/model/serving, không hạ chất lượng gate.
- Latest stable compatible + exact pins/digests; healthcheck nhẹ, không tải model/inference liên tục. Rebuild images sau thay code/deps. Kiểm tra worker restart root cause nếu tái phát: logs, inspect exit/OOM/restarts, env (redact), dependency, module/import, entrypoint, CRLF, readiness, DB, signal. Không dùng restart always che lỗi. Không bypass UAC.
- Chạy `docker compose config --quiet`, build/pull các image đã chọn, migrate trên DB kiểm thử cô lập, bootstrap winners, `up -d`, `ps -a`, inspect health/restarts/OOM, logs, `docker stats`, live model tags/residency. Chạy đầy đủ acceptance mục 12 trên stack Docker thật; ghi service inventory và commands thực tế. Kiểm tra clean install bằng profile/project test riêng, không reset official volumes. Production profile chỉ PROPOSED_CONFIGURATION_ONLY đến khi có hạ tầng/thử nghiệm thật.

## 12. Acceptance bắt buộc trước cleanup

1. Regression T01–T52, BR-001–BR-032, 71 criterion IDs và applicable execution, 7 question types, versioning, no bypass. Actual routes và frontend workflows. Chạy đầy đủ tests hiện có, không xóa test fail hoặc giảm assertions để PASS; nếu thay code thì cập nhật test theo invariant và ghi lý do. Coverage theo yêu cầu, không chỉ số lượng test.
2. Live E2E qua browser/HTTP: login OIDC, choose subject, upload real PDF text/scan và DOCX/MD/TXT, persistent job OCR/knowledge/embedding/pgvector, CP-SAT, Model A/B thật, QQAF, refinement, authorized test reviewer, COMPLETE, bank, exam variants, actual exports. Browser E2E phải thực hiện mutation/workflow chứ không chỉ navigate GET. Không mock DB/LLM/retrieval/authorization trong live acceptance. Có thể dùng controlled fixtures/stubs trong fault/negative tests, ghi provenance riêng.
3. Security: IDOR, role tampering, invalid/expired/revoked tokens, CSRF/XSS/SSRF, upload resource limits, prompt injection, source revoke, approval/version bypass, export security. Chạy local authorized DAST nếu khả thi và scoped test env; không gửi dữ liệu thi thật ra cloud. Không claim pentest production từ unit tests.
4. Real DB migrations, constraints, exact version links, test backup/restore, concurrent approval/edit, immutable version and exam snapshots. Restart backend, worker, DB và recreate Compose giữ volumes; đối chiếu counts/hashes/history. QF-01..08 bắt buộc. Không áp dụng legacy `--apply` vào DB vận hành chính thức khi chưa được phép.
5. Resource/performance: 5/10/20 slots và ≥50 attempts/batches nếu khả thi; real Locust local queue/API/SSE contention theo máy, không ép nhiều GPU inference song song. Báo cáo p50/p95 với n, cold/warm, valid yield, timeouts, OOM/restarts, queue delay, inference/parse/retrieval/eval/refine latency. Không cần server production cho local tests nhỏ. Khi chưa đủ samples ghi giới hạn.
6. Chốt winner từng EXP và tích hợp default. Cập nhật dependency manifests, model-init, configuration registry, Compose and docs. Run clean winner-only smoke và full regression sau thay đổi. Nếu còn P0 thì không đánh dấu DEMO_READY và không xóa last-known-good artifacts cần rollback.

---

## 13. CLEANUP bắt buộc — chỉ giữ phương án được lựa chọn

Thực hiện sau khi raw results, experiment scripts, decisions và acceptance evidence đã được lưu dưới `docs/v3/`. Có thể dọn từng đối chứng sau khi chốt để tiết kiệm disk trước experiment tiếp theo. Không chờ tải hết 15 nhóm mới dọn. **Không xóa evidence hoặc công cụ tái lập cần thiết để tiết kiệm dung lượng.**

### 13.1. Resource inventory và deletion plan

Tạo `docs/v3/16-migration/RESOURCE_CLEANUP_REPORT.md` (hoặc path thống nhất dưới docs/v3; index phải trỏ đúng). Trước khi xóa, liệt kê item chính xác: type, name/path/digest/volume/DB/schema, owner/project, nguồn tạo (trước dự án/active/experiment), size, active references, required for rollback/reproduction, decision KEEP/DELETE/ARCHIVE_PENDING_APPROVAL, lý do, risk, evidence preserved, verification command. Dùng dry-run để kiểm tra allowlist và ownership. Chỉ tự động xóa đối tượng rõ ràng thuộc scope được phép. Không cần hỏi cho từng file thí nghiệm đã đủ điều kiện; nếu không chứng minh được ownership/không dùng thì giữ tạm và báo chính xác lý do.

### 13.2. LLM và model weights

- Inventory Ollama **trong đúng container/volume QBankCTU**, model registry, tags/digests và loaded state, HF/SentenceTransformers/Docling/OCR caches, model downloads của experiment. So với winner manifest gồm Generator, Evaluator, embedding, reranker, OCR/NLI nếu thực sự được chọn. Không mặc định giữ một model thứ ba chỉ vì đã tải.
- Dừng experiment jobs; unload losing models. Xóa model ứng viên không chọn bằng model manager/API chính thức trong đúng project store (ví dụ `ollama rm <exact-losing-tag>` sau khi xác minh), không xóa blob thủ công hoặc nguyên model volume active. Kiểm tra shared layers, digest references và các alias còn dùng; không xóa model của người dùng/project khác trên host. Dọn candidate checkpoints, snapshot caches, model-init configs của phương án thua theo ownership/reference. Đối với HF cache dùng công cụ quản lý cache phù hợp, giữ revision cần thiết và không phá shared blobs.
- Chỉ giữ weights/tokenizer/config/license cần cho stack thắng và các model tài liệu/OCR được dùng. Giữ metadata model thua (model ID/revision/quantization, source URL, checksum, experiment config/results, cách tải lại) để tái lập; không giữ weights thua. Không tải model production chưa dùng trên Demo. Verify `ollama list`, `/api/tags`, active config/digests, offline smoke và disk usage sau cleanup. Nếu model store dùng chung không thể xóa an toàn, ghi giữ ngoại lệ rõ ràng, không nói đã xóa.

### 13.3. Database, vector, Docker và dữ liệu thí nghiệm

- Tạo/đã dùng DB hoặc schema/volume riêng cho EXP, fixture, migration dry-run, Qdrant/Celery/Redis/IdP đối chứng. Lưu raw result, test datasets tối thiểu, seed/script, schema/config/digests cần tái lập; không giữ full DB dump thí nghiệm có thể tái tạo nếu không cần. Drop/delete **chính xác** các DB/schema/collections/containers/volumes/networks của experiment sau khi xác minh không còn consumer. Xóa generated test question/exam artifacts chỉ qua test namespace/IDs đã ghi nhận, không xóa dữ liệu thật vì trùng tên. Không trộn test fixtures với official bank; data test trên DB chính thức nếu đã lỡ tạo phải định danh, xác minh và xử lý theo migration/cleanup an toàn.
- Giữ business DB winner, embeddings/index active đúng profile, CAS artifacts được tham chiếu, identity data, lịch sử review/exam và backup phục hồi. Nếu embedding đổi, rebuild/validate index mới, atomic switch, chỉ dọn index/profile cũ không còn tham chiếu sau khi xác minh lịch sử và rollback policy. Không xóa source provenance hoặc immutable snapshots.
- Stop/remove các service thua khỏi default Compose, bỏ dependency và env/config thừa; giữ benchmark scripts/config tối thiểu ở nơi rõ ràng để chạy lại bằng explicit profile/project. Remove exact experiment-only images/container/network/volumes và build artifacts nếu an toàn; không remove shared base layers hoặc image rollback đang cần. Không dùng `docker system prune -a --volumes`, `docker volume prune`, `docker compose down -v` trên stack thật, wildcard `nckh_*`, reset Docker Desktop/WSL2 hoặc recursive xóa thư mục không inventory.
- `nckh_*` legacy volumes, backup trước cutover và DB thật: không tự xóa. Đối chiếu backup/restore và migration, nếu user chưa duyệt xóa thì keep/archived pending approval có size/path/lý do. Có thể chuyển backup lớn ra storage riêng an toàn có checksum và manifest (nếu được phép), không nhét file DB chứa thông tin nhạy cảm vào Git hoặc review package.
- Chốt inventory Docker images/models/deps/datastores trước-sau, dung lượng giải phóng đo theo cùng đơn vị/phạm vi (logical size và reclaimable disk phân biệt, shared layers không cộng hai lần). Không claim đã thu hồi physical disk WSL2 nếu chưa đo. Ghi deletion commands/exit result/redacted paths và exception.

### 13.4. Các tài nguyên khác

Dọn file tải dở, temporary venv/installer, test output lặp, log debug đã trích evidence, cache/binary/build artifacts của experiment, duplicate generated assets, unused dependencies và dead config. Không xóa `.git`, `.gitignore`, lockfiles, `.env.example`, secret runtime cần thiết, migrations đã áp dụng, test sources, golden fixture, model config hoặc code chỉ vì không thấy static import (dynamic entrypoints, migrations, plugins, tests phải kiểm tra). Không gửi secrets, dữ liệu giảng viên hoặc đề thi thật trong report. Không `git clean -fdx`, không blanket delete cache toàn hệ thống.

## 14. REPOSITORY CLEANUP — cấu trúc sạch, một nguồn tài liệu chính thức

Mục tiêu: mỗi file/directory còn lại có mục đích rõ ràng. Không giữ bản sao `*_old`, `*_new`, `*_backup`, `copy`, `tmp`, scratch, log test lặp, thư mục đã move, module V2 không còn consumer, prompt/report trung gian mâu thuẫn hoặc nhiều bộ output cùng nội dung trong working tree.

### 14.1. Cấu trúc mục tiêu (điều chỉnh theo actual repo)

```text
<repository-root>/
├── backend/                       # application, domain modules, migrations, backend tests
├── frontend/                      # actual TS application, assets, frontend tests
├── auth_service/                  # chỉ nếu IdP/custom adapter cuối thực sự cần source riêng
├── docker/                        # Dockerfiles/configs cần thiết, không duplicate
├── scripts/                       # bootstrap, test, benchmark, migration, backup/restore, cleanup cần tái lập
├── docs/
│   └── v3/                        # toàn bộ tài liệu/báo cáo V3 chính thức
│       ├── 00-project/            # baseline, master prompt, tracker, master report/index
│       ├── ...                    # các domain tài liệu cần thiết, giữ cấu trúc V3 đang dùng nếu hợp lý
│       ├── 14-benchmark/          # evidence/raw results, scripts refs, annotation template
│       ├── 16-migration/          # migration, cleanup, legacy retention
│       ├── 17-adr/                 # quyết định và nguồn
│       ├── 18-diagrams/            # Mermaid/PlantUML + rendered SVG/PNG
│       ├── 19-thesis/              # thesis-ready reports/references
│       └── review-package/         # duy nhất 20 file review cuối
├── compose.yaml
├── compose.prod.yaml              # nếu còn profile production có giá trị, ghi proposed
├── .env.example
├── .gitignore
├── .dockerignore
├── AGENTS.md                     # nếu đang dùng
├── README.md
└── PROJECT_FILE_MANIFEST.md      # file duy nhất giải thích vì sao giữ và path của mọi file cần thiết
```

Đây là cấu trúc tham chiếu, không bắt buộc đổi backend/frontend thành BE/FE hoặc di chuyển file runtime nếu không có lợi. Giữ tên thực tế nếu phù hợp. Không tạo thư mục rỗng hoặc thêm layer vô ích chỉ để giống cây. Nếu có `docs/v3-final/`, chuyển hai tài liệu authoritative vào vị trí canonical dưới `docs/v3/00-project/` (giữ baseline gốc và record mọi ADR); cập nhật mọi link/path. Nếu `docs/v3-review-package/` cũ, chuyển bộ review chính thức vào `docs/v3/review-package/`; không duy trì hai bộ hiện hành giống nhau. Historical `docs/system-audit/`, baseline cũ và audit snapshots chỉ giữ phần evidence thực sự cần để so sánh/reproducibility; lưu canonical archive có index hoặc bảo toàn qua Git/backup đã kiểm chứng. Không xóa lịch sử chưa được lưu; không coi untracked data đã nằm trong Git. Tất cả **báo cáo cập nhật lần này** phải nằm dưới `docs/v3/`, không rải root/backend/frontend.

### 14.2. Quy trình làm sạch file

- Inventory tracked/untracked, imports dynamic/static, entrypoints, compose mounts, package scripts, migrations, tests, CI, links docs, data paths, generated outputs. Hash để phát hiện duplicate nhưng không xóa file khác vai trò chỉ vì giống nội dung. Phân loại ACTIVE_SOURCE, REQUIRED_CONFIG, TEST/REPRO, CANONICAL_DOC, HISTORICAL_EVIDENCE, GENERATED_RUNTIME, TEMP, LEGACY_UNUSED, USER_OWNED, UNKNOWN.
- Chọn một canonical path cho mỗi module/config/doc; refactor imports/paths/scripts/Compose/CI/nginx/build/test references và relative links. Thực hiện move/remove đúng scope. Consolidate báo cáo: giữ số liệu lịch sử ở historical section, source snapshot và raw metrics một lần hoặc refs rõ; không chèn lại snapshot mới vào tài liệu cũ mâu thuẫn. Không giữ file đã move ở vị trí cũ chỉ để “phòng khi cần”.
- Xóa dead V2 routes/modules, unused adapter, duplicate test reports và temp scaffolding khi chứng minh không còn consumer và không có yêu cầu giữ lịch sử. Giữ migration path, compatibility import utilities, recovery, tests và evidence có giá trị. Nếu cần giữ một legacy file, ghi rõ path, use case và khi nào được bỏ.
- Update `.gitignore`/`.dockerignore` để temp/caches/data volumes/private exports không quay lại repository; không dùng ignore để che source cần thiết hoặc blocker. Không auto-stage/commit/push; không ghi đè user changes. Các generated artifacts cần thiết cho report/diagrams/raw experiments được giữ có chủ đích, tránh giữ hàng trăm bản sao.
- Sau clean: chạy kiểm tra broken imports, compile/type/lint, broken docs links, missing Compose mounts, schema/route regression, clean build/test từ tree mới và restart stack với winners. Tạo tree inventory before/after, số files/directory/size removed/moved, exceptions. Không tuyên bố clean nếu còn đống file unknown chưa phân loại; giải thích từng ngoại lệ đáng giữ.

### 14.3. FILE ROOT BẮT BUỘC — `PROJECT_FILE_MANIFEST.md`

Tạo đúng **một file chung** tại repository root (cùng cấp backend/frontend). Không tạo một manifest riêng cho từng folder. Đây là ngoại lệ duy nhất cho báo cáo cleanup ở root; báo cáo chi tiết còn lại ở `docs/v3/`.

File này phải được sinh từ inventory thực tế **sau khi clean**, có timestamp/snapshot, tree chuẩn cuối, quy tắc giữ file, hướng dẫn build/run/test/migrate/backup và đường dẫn đến docs/index. Với **mọi file source/config/test/report/script/asset cần bảo trì được giữ trong repository**, liệt kê path tương đối chính xác và lý do cụ thể, không chỉ liệt kê tên thư mục. Có thể nhóm theo domain và liệt kê file con trong cùng mục nếu rất nhiều, nhưng không bỏ qua các path được giữ. Các thư mục generated như `.git/`, `node_modules/`, cache, model weights, DB volumes, build output, private local config và secrets không liệt kê từng blob; mô tả theo folder pattern, nơi lưu ngoài repo, cách tái tạo/ignore và mục đích; không in secret contents. Liệt kê manifest tự thân, canonical baseline, docs/review-package và mọi ngoại lệ legacy/backup.

Mẫu bảng bắt buộc:

| Path tương đối hoặc generated pattern | Loại | Vì sao cần giữ (cụ thể) | Consumer/requirement/reproduction | Runtime/Dev/Research/History | Retention/ghi chú |
|---|---|---|---|---|---|
| `compose.yaml` | REQUIRED_CONFIG | Stack Docker Demo chính thức | `docker compose ...`; T52 | Runtime | Giữ, pin versions |
| `backend/...` | ACTIVE_SOURCE | Mô tả trách nhiệm thực sự | Route/service/BR/test cụ thể | Runtime | Giữ |
| `docs/v3/...` | CANONICAL_DOC | Evidence/ADR/test result nào | EXP/BR/T ID | Research | Giữ bản canonical |
| `...` | HISTORICAL_EVIDENCE | Lý do bắt buộc bảo toàn | Migration/rollback/audit | History | Điều kiện xóa/phê duyệt |

Thêm mục summary các path đã remove/move (link tới cleanup report), retained model/database/volume list (link tới inventory), các pending approval, nguồn duy nhất của design/report, và checklist “không còn unused duplicate nào đã xác định”. Kiểm tra path tồn tại sau cùng; mọi file retained thuộc phạm vi inventory đều có entry hoặc pattern hợp lệ; không có path đã xóa trong mục active. Không tạo manifest khổng lồ liệt kê thư viện vendor/cache nội bộ.

## 15. Báo cáo cuối cùng — tất cả tại `docs/v3/`

Không tạo lại docs rải rác ở root. Không tạo V4, không thêm một review package thứ hai. Giữ documentation theo actual stack đã chọn, source hashes và raw evidence cùng snapshot, không mâu thuẫn Proposed/Actual. Các nội dung tối thiểu:

- `docs/v3/00-project/`: Final Design baseline, Master prompt, chỉ thị sửa lần này, tracker T01–T52/BR/FIX, final stack decision table, implementation status, report/index và release gates. Giữ baseline gốc không sửa lịch sử; actual ADR/selection riêng. Thay đổi kỹ thuật có traceability, không sửa baseline để che thiếu chức năng.
- `docs/v3/`: Business/SRS, database ERD/DDL/data dictionary, actual OpenAPI, C4/deployment/AI/sequence/state diagrams, Document/RAG/Generation/Evaluation/Review/Bank/Exam specs, security, test inventory, full EXP results, ADRs, source references, thesis-ready summaries và limitations. Sơ đồ Mermaid/PlantUML và rendered SVG/PNG cần cho báo cáo. Giải thích vì sao chọn công nghệ thắng và loại phương án khác; nguồn chính thống/peer-reviewed/official docs/model cards, DOI/URL/date/locator/claim/limitations. QQAF 71 tiêu chí + 7 dạng câu hỏi có nguồn và origin DIRECTLY_SUPPORTED/ADAPTED/PROJECT_SPECIFIC/EXPERIMENTAL, không bịa nguồn hoặc quy chế.
- `docs/v3/14-benchmark/`: raw results JSON/JSONL/CSV, dataset manifest/labels/provenance, test commands/config/version/model IDs, experiment scripts paths, sanitized artifacts cần thiết, expert annotation template, E01–E08 và EXP-01–EXP-15. Không lưu model weights/duplicate DB dumps tại đây.
- `docs/v3/16-migration/RESOURCE_CLEANUP_REPORT.md`: pre/post inventory, cleanup ledger, size measurements, deletion/move decisions, backup/restore/pending approval, post-clean validation. Nếu dùng canonical path khác trong `docs/v3`, update index và root manifest. Báo cáo worker fencing/fault tests, semantic entailment adversarial tests, real export verification, IdP/feature parity, version pinning và regression trong nhóm docs phù hợp; không tạo duplicate reports.

### 15.1. Review package chính thức (đúng 20 file, không file thứ 21)

Đường dẫn mới duy nhất: `docs/v3/review-package/`. Tạo/cập nhật sau **post-clean acceptance**, không chỉ copy report trước cleanup. Giữ đúng các tên dưới đây:

```text
01_MASTER_SYSTEM_REPORT.md
02_IMPLEMENTATION_STATUS.md
03_BUSINESS_SPECIFICATION.md
04_TECHNOLOGY_STACK_AND_ADR.md
05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md
06_DATABASE_DESIGN.md
07_API_CONTRACT.md
08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE.md
09_RAG_TECHNICAL_SPECIFICATION.md
10_QUESTION_GENERATION_SPECIFICATION.md
11_QUESTION_TYPES_AND_PEDAGOGY.md
12_QQAF_COMPLETE_SPECIFICATION.md
13_AI_EVALUATION_AND_HUMAN_REVIEW.md
14_ACADEMIC_FOUNDATION_AND_REFERENCES.md
15_SECURITY_TESTING_AND_SCORECARD.md
16_BENCHMARK_AND_EXPERIMENTAL_RESULTS.md
17_RUNTIME_EVIDENCE.json
18_RELEVANT_SOURCE_SNAPSHOT.md
19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md
20_QQAF_CONSISTENCY_AND_CRITICAL_SOURCE_EVIDENCE.md
```

Bắt buộc cung cấp:

- 01/02: final stack, true status, baseline traceability, defects đã sửa/chưa sửa, feature parity, owner tasks, cleanup summary và canonical manifest path.
- 04/16: đầy đủ EXP-01–15 với candidates, controlled results, winner/provisional/blocked, official source, versions, p95/quality/resource metrics; không ghi 15/15 khi mới chạy smoke. Giải thích adaptive RAG, queue, IdP, OCR/parser, model, dedup; báo cáo experiment resources đã dọn.
- 06/07: actual schema/constraints, repository transactions và generated OpenAPI; `/api/v3/*`, migrations, real persistence, queue side effects, authorization.
- 10–13: actual prompts/schemas, full QQAF catalog và execution, independent evidence/semantic claim verdicts, full 7-type results, immutable versions, real vs synthetic distinction.
- 14: academic source verification status, exact locator, supported claims, limits; source metadata không đồng nghĩa đọc full text.
- 15: test ledger có executed command, sample counts, expected/actual, PASS/FAIL/BLOCKED/NOT_RUN, scope, security/negative/fault tests; không lấy điểm tổng hợp che P0.
- 17: raw runtime JSON hợp lệ, sanitized source examples, model digests, actual prompts/outputs, independent evidence, criterion refs, gate decisions, version/review/job/events/exam mappings, export validation logs, EXP data, peak resources, cleanup before/after. Test reviewer luôn ghi AUTOMATED_WORKFLOW_TEST.
- 18: actual full relevant source/line ranges/hashes, Compose/Dockerfile/entrypoint, auth, API, DB/repositories/queue/fence, frontend; không cắt giữa hàm, không thay code bằng pseudocode.
- 19: post-clean Docker/live call graph, real inference, worker restart/lease/fault tests, actual PDF/DOCX/XML/GIFT checks, E2E mutation, restart durability, actual service/model inventory winner-only, remaining blockers.
- 20: full critical source và tests cho semantic entailment, B02, blind key isolation, criterion mapping, applicability, scoring, immutable refinement, fenced writes/idempotency, export/variant logic, authorization/approval, consistency; 71 IDs không mismatch. Dẫn chính xác paths và hashes sau khi move file.

Có thể giữ raw evidence chi tiết trong `docs/v3/14-benchmark/` và trích đủ phần cần để 20 file tự giải thích được. Không chỉ liệt kê link tới file không gửi. Không chứa secrets, dữ liệu cá nhân, đề thi thật không được phép. `PROJECT_FILE_MANIFEST.md` nằm root, không tính vào 20 review files.

## 16. Thứ tự thực hiện và điều kiện hoàn thành

| Phase | Việc phải làm | Exit criteria |
|---|---|---|
| 0 | Snapshot, backup, baseline/defect audit, inventory | Có evidence hiện trạng, tracker, safe plan |
| 1 | P0-A semantic grounding, P0-B fencing/queue, P0-C export | Regression/fault/format tests trên actual code và test DB |
| 2 | IdP, feature parity, authorization, API, dependency pins | Không bỏ chức năng/yêu cầu; security/contract tests |
| 3 | Hoàn thiện 7 types/QQAF/refinement và EXP-01..15 theo dependency | Raw comparisons, decisions, unresolved blockers rõ |
| 4 | Integrate winners, migrations/config/Docker rebuild | Một stack chính thức, full runtime |
| 5 | Real E2E, live Dual-LLM, benchmarks, security, restart | Actual evidence, no unreported P0 |
| 6 | Dọn tài nguyên thí nghiệm và làm sạch cấu trúc | Winner-only resources trong phạm vi được phép, inventory/manifest |
| 7 | Rebuild/restart sau clean, final regression/smoke | Không dependency bị mất, docs paths đúng, dữ liệu bền vững |
| 8 | Consolidate docs/v3, xuất 20 files, final release decision | Cùng snapshot, raw evidence, root manifest, honest gates |

Các tác vụ độc lập được làm song song nếu không cạnh tranh RAM/VRAM. Dọn experiment theo từng nhóm sau khi đủ evidence, không xóa winner/rollback trước khi nghiệm thu. Nếu gặp blocker không thể xử lý trong quyền hạn, tiếp tục phần độc lập; ghi nguyên nhân và không giả PASS. Không dừng chỉ ở một bản kế hoạch hoặc yêu cầu chủ dự án thực hiện công việc kỹ thuật mà Agent có quyền làm.

### Release gates cuối cùng

- `IMPLEMENTATION_COMPLETE`: tất cả capability FIXED và requirement bắt buộc được thực thi thật trong code; không bỏ sót feature parity, semantic entailment, fenced writes, actual exports.
- `INTEGRATION_COMPLETE`: actual frontend/API/worker/DB/AI paths và jobs/review/exam được kiểm chứng; không parallel unused implementation.
- `DOCKER_READY`: full stack winner-only, healthy/one-shot exit 0, ổn định trong workload và restart tests, không host app dependencies, pin versions.
- `DEMO_READY`: tất cả điều kiện demo của Final Baseline, không P0, no bypass, đúng 7 types trong phạm vi acceptance, actual export mapping, persistence và resource safety. Demo giới hạn có thể báo `DEMO_LIMITED` nếu chưa đủ; không gọi full gate PASS.
- `RESEARCH_VALIDATED`: cần independent human gold, calibration/held-out validation và mục tiêu nghiên cứu được đánh giá thật. Chưa có giảng viên → BLOCKED/PENDING_EXPERT_ANNOTATION, không fake labels.
- `PRODUCTION_READY`: cần hạ tầng, workload, security, capacity, backup/restore và institutional approval phù hợp; proposed profile không đủ.

Nếu EXP chưa đủ đối chứng hoặc chỉ có synthetic labels, chỉ công bố kết luận ở phạm vi đã đo. Không coi điểm maturity 10/10 là acceptance. Không hạ baseline chỉ để đạt gate. Mỗi gate có evidence IDs, unresolved items và trách nhiệm Agent/owner rõ.

## 17. Final response của Antigravity sau khi làm xong

Trả lời ngắn gọn nhưng đủ các phần sau, trỏ đúng các file đã lưu:

1. Bảng P0/P1 defect → fix → test → kết quả; semantic entailment, fenced writes, export từng mã đề bắt buộc có kết luận riêng.
2. Final technology stack T01–T52 (link bảng chi tiết trong `docs/v3/`); các EXP đã chạy, winner/provisional, rationale và phương án bị loại. Không claim 15/15 đối chứng nếu chưa đủ.
3. Docker/services/versions/models hiện còn, peak RAM/VRAM, restarts/OOM, database/persistence, API namespace, results real 7 types và live E2E. Ghi raw evidence paths.
4. Cleanup summary: models/DBs/containers/images/files đã remove, size trước-sau, ngoại lệ còn giữ và lý do, backup chưa được phép xóa; xác nhận active stack hoạt động sau cleanup.
5. Đường dẫn `PROJECT_FILE_MANIFEST.md` ở root; báo cáo chính thức tại `docs/v3/`; bộ đúng 20 files tại `docs/v3/review-package/`. Liệt kê các path đã move và kiểm tra không còn bản current duplicate.
6. Release gate matrix (PASS/FAIL/BLOCKED) và công việc kỹ thuật Agent chưa hoàn thành, nếu có. Tách riêng những việc chủ dự án thực sự cần thực hiện: chuyên gia đánh giá, institutional decisions, quyền/chi phí/hạ tầng nếu cần, migration/xóa dữ liệu thật, Git review. Không đẩy lỗi kỹ thuật còn sửa được cho chủ dự án.

**Bắt đầu thực thi ngay trên repository.** Chỉ kết thúc khi đã thực hiện các bước khả thi, chạy lại hệ thống và cung cấp evidence thật. Mục tiêu cuối: QBankCTU V3 đúng Final Baseline, chọn công nghệ dựa trên thực nghiệm, chạy Docker ổn định, giữ dữ liệu và nghiệp vụ an toàn, repository sạch, chỉ còn tài nguyên cần thiết và tài liệu nghiên cứu nhất quán.
