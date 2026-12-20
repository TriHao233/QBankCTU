# QBankCTU V3.1 — FROZEN STACK, QQAF V1.1 & FINAL ACCEPTANCE

**Chỉ thị triển khai chính thức dành cho Coding Agent (Antigravity hoặc Codex).** 18/12/2026.
Đây là bản sửa chữa V3 hiện hành, không phải V4, không phải yêu cầu viết lại hệ thống. Tên V3.1 chỉ biểu thị lần sửa lỗi/rubric, API vẫn `/api/v3/*`.

## 01 — Mission, authority và nguyên tắc không được vi phạm

Bạn là Principal Engineer, AI Evaluation Engineer, QA/Security Lead và Research Engineer của QBankCTU. Hãy trực tiếp sửa code, migrations, tests, cấu hình, chạy Docker, thực nghiệm, chọn cấu hình phù hợp, dọn tài nguyên và xuất báo cáo. Không kết thúc ở kế hoạch. Tự quyết định kỹ thuật trong phạm vi đã chốt; không hỏi từng bước. Không phá hủy dữ liệu thật, không tự commit/push, không triển khai production hoặc chi tiền khi chưa được phép. Bảo toàn thay đổi chưa commit của chủ dự án. Không gửi tài liệu/đáp án/đề thi ra cloud khi chưa được phép.

Đọc AGENTS.md, README.md, Root_V3.md, `docs/v3/00-project/QBankCTU_V3_FINAL_DESIGN.md`, prompt cleanup trước, 20 file `docs/v3/review-package/`, PROJECT_FILE_MANIFEST.md và code hiện tại. Quyết định mới trong file này (QQAF V1.1, stack freeze, nghiệm thu) thay thế phần mâu thuẫn tương ứng, không thay đổi 32 BR, 7 dạng câu hỏi, mục tiêu nghiên cứu. Giữ snapshot cũ có kiểm soát để đối chiếu, không nhân bản báo cáo. Xác minh lại hiện trạng vì audit dựa trên snapshot 17/12/2026; không mặc định lỗi vẫn tồn tại hoặc đã sửa.

Mục tiêu: tất cả hàng công nghệ và năng lực bắt buộc phải có bằng chứng đạt, không chỉ gắn nhãn xanh. IMPLEMENTATION_COMPLETE, INTEGRATION_COMPLETE, DOCKER_READY, DEMO_READY là các gate kỹ thuật phải hoàn thiện trong khả năng hiện có. RESEARCH_VALIDATED và PRODUCTION_READY chỉ PASS khi thật sự đủ bằng chứng giảng viên/hạ tầng/kiểm thử/phê duyệt; nếu chưa có thì BLOCKED kèm đúng yêu cầu chủ dự án. Không đổi tiêu chí, denominator, ID thực nghiệm hoặc định nghĩa PASS để đạt xanh. Không bịa nhãn giảng viên, điểm, logs, benchmark, references hoặc dữ liệu.

Model coding đề xuất: GPT-6.3 Astra, Extra High (xhigh) nếu có trong Codex/model picker; GPT-6.2 Sol High/xhigh nếu thiếu. Đây là model lập trình, KHÔNG phải thay Qwen/Gemma trong runtime; không tự tích hợp API GPT trả phí. Tham khảo https://developers.openai.com/api/docs/models và https://developers.openai.com/api/docs/guides/model-selection (xác minh 18/12/2026).

## 02 — Frozen stack và bảng nghiệm thu đầy đủ

| Thành phần | Phương án chính thức | Bằng chứng bắt buộc |
|---|---|---|
| Architecture | Modular Monolith + dedicated persistent workers; Clean/Hexagonal boundaries | Active runtime graph, không V2 hoặc parallel pipeline |
| Frontend | React + TypeScript strict + Vite | Build/lint + browser E2E trên các màn hình nghiệp vụ |
| UI | Tailwind + shadcn/ui | Components thực sự dùng, accessibility keyboard/focus/labels; không chỉ cài dependency |
| Frontend data | TanStack Query + React Hook Form + Zod | Actual consumers + validation tests |
| Backend | FastAPI + Pydantic | Actual routers/schema/validation |
| ORM | SQLAlchemy 2 + psycopg 3 | Transactional repositories, real PG |
| Migration | Alembic | Clean install + upgrade trên DB thử nghiệm, không sửa migration đã apply |
| Database | PostgreSQL 17 | Data integrity, restart/restore, DB source of truth |
| Vector | pgvector + HNSW (exact cho corpus nhỏ nếu phù hợp) | EXP-01 + scoped queries, actual plans |
| Queue | PostgreSQL persistent queue | EXP-02, fault injection, expiry + fencing same-TX |
| Storage | SHA-256 CAS, persistent volume | Hash, authorization, restart, artifact integrity |
| Document | Docling + canonical format-specific parser | EXP-04, source spans, tables/formulas/code |
| OCR | Docling CPU/Tesseract baseline; PaddleOCR đối chứng | EXP-03 VI/EN transcript, CER/WER, quarantine unreliable evidence |
| Knowledge | Atomic knowledge + global knowledge map + CLO | Coverage toàn tài liệu, exact provenance, không chỉ headings |
| Embedding | BGE-M3 CPU, 1024d baseline | EXP-05, real model, pinned profile |
| Lexical | Okapi BM25 baseline | EXP-06 so BGE-M3 sparse thật |
| Fusion | RRF | Rank trace + tests |
| Reranker | BGE-Reranker-v2-M3 always-on | EXP-07 winner + active calls |
| Adaptive reranking | REJECTED khỏi runtime mặc định theo kết quả hiện tại | Ghi ADR, giữ script/metrics nếu cần tái lập; không ép cài lại chỉ để xanh |
| RAG | Hierarchical Hybrid Corrective RAG | EXP-08/09, evidence quality, abstention, scope |
| Blueprint | OR-Tools CP-SAT | Hard constraints, infeasibility, official CLO, exam planning |
| Generator | Qwen3.5-4B Q4_K_M | EXP-10, actual model digest, seven types |
| Evaluator | Gemma 3 4B IT Q4_K_M | EXP-11 đối chứng model độc lập thật, không đổi ID |
| Dedup | SHA-256 + RapidFuzz + BGE-M3; MinHash đã loại có điều kiện | EXP-12, false merges, precision/recall |
| Blind Solver | Independent evidence-grounded, answer-free | Persist trước so key, anti-leak tests |
| Semantic verification | Two-Phase Key-Blind Atomic Per-Claim NLI | True entailment, per-response, adversarial tests |
| QQAF | V1.1 canonical 71 | So sánh trực tiếp baseline mới, coverage & correctness |
| Quality gate | Completeness + Hard gate + weighted scoring | Fail closed, regression 99-score cases |
| Refinement | Bounded targeted immutable | <=2 lần, real improvement and history |
| Human review | Mandatory lecturer, correct version | No bypass, checklist, authorization, concurrency |
| Auth | Local OIDC localhost DEMO only; mature institutional IdP production | PKCE S256, no ROPC, security tests, EXP-15 |
| Authorization | RBAC + ownership + subject membership + org scope | Server-side permissions; cross-subject regression |
| API | `/api/v3/*` REST/OpenAPI + SSE | No legacy prefixes, 202 jobs, SSE replay |
| Export | ReportLab + python-docx + compatible Moodle XML/GIFT | Binary/roundtrip/scoring parity, variants |
| Monitoring | Structlog + OpenTelemetry | Actual structured logs/traces, no secrets |
| Tests | Pytest + Vitest + Playwright + Locust | Real executed reports, no mock as live |
| Deployment | Existing Docker Compose, qbankctu names, GPU Ollama | Winner-only images/models; real health/restart |
| Production | vLLM + S3-compatible + institutional IdP | Only live provisioned environment counts; production benchmarks separate |

Giữ architecture, PG17, pgvector, PG queue, Docker, API, frontend/backend. Không tái cấu trúc hay đổi stack hàng loạt. Được sửa code, schema bổ sung, dependencies tương thích và tối ưu runtime. Chỉ những ứng viên còn cần đối chứng (OCR/parser/embedding/sparse/LLM/evaluation/resource/dedup) được thay nếu vượt baseline qua công bằng, giữ chất lượng và tài nguyên; ADR + thực nghiệm + regression trước cutover. Không phải hạ tầng mới. Luôn giữ hai model khác checkpoint, khác family trong chính thức. Dependency pin stable tương thích và image digest; không ép nâng major gây regression. Verify model checkpoint/digest thực tế lúc model-init, không chỉ grep tên tag.

## 03 — QQAF V1.1: quyết định chính thức (71 IDs, không tự đổi)

Dùng QQAF V1.1 (engineering baseline, chưa expert-calibrated). Khôi phục 19 severity bị hạ so với Final Baseline 1.0: A06,B04,B06,C01,C07,E01,E02,G08 về CRITICAL; C06,C09,D08,D09,D14,E04,E05,E07,E10,F05,F08 về MAJOR. F10 giữ CRITICAL (Agent nâng từ Major) khi nội dung đề sai ngôn ngữ yêu cầu. 51 tiêu chí còn lại đúng nguyên baseline. Không tự ý đổi trọng số, ngưỡng, định nghĩa hoặc severity. Mọi thay đổi học thuật tiếp theo là đề xuất v1.2 cần chuyên gia/owner xác nhận. QQAF không phải chuẩn quốc tế; severity/weights là policy nội bộ cần kiểm chứng. Nguồn tham chiếu: https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/designing-multiple-choice-questions ; https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/exam-questions-types-characteristics-and-suggestions ; https://www.testingstandards.net/about.html . Đọc lại nguồn, ghi claim-to-source locator, không gán severity cho tác giả khi nguồn không quy định.

### Canonical catalog (toàn bộ 71)

| ID | Ý nghĩa chính thức | Severity V1.1 |
|---|---|---|
| A01 | Nội dung câu hỏi chính xác về kiến thức | CRITICAL |
| A02 | Đáp án được đánh dấu đúng thực sự đúng | CRITICAL |
| A03 | Không có đáp án đúng ngoài dự kiến | CRITICAL |
| A04 | Không có kiến thức sai lệch | CRITICAL |
| A05 | Không mâu thuẫn với tài liệu nguồn | CRITICAL |
| A06 | Giải thích phù hợp với đáp án | CRITICAL |
| A07 | Công thức và phép tính chính xác | CRITICAL |
| A08 | Thuật ngữ chuyên ngành chính xác | MAJOR |
| A09 | Đơn vị đo lường chính xác | MAJOR |
| A10 | Các giả định và điều kiện được xác định đầy đủ | CRITICAL |
| B01 | Có bằng chứng từ tài liệu gốc | CRITICAL |
| B02 | Bằng chứng hỗ trợ đáp án đúng | CRITICAL |
| B03 | Không tự bổ sung kiến thức ngoài phạm vi cho phép | CRITICAL |
| B04 | Trích dẫn đúng vị trí tài liệu | CRITICAL |
| B05 | Không xuyên tạc ý nghĩa tài liệu | CRITICAL |
| B06 | Không bỏ qua điều kiện quan trọng trong nguồn | CRITICAL |
| B07 | Câu hỏi thuộc chủ đề được yêu cầu | MAJOR |
| B08 | Nội dung kiểm tra có ý nghĩa học tập | MAJOR |
| C01 | Câu hỏi rõ ràng, không mơ hồ | CRITICAL |
| C02 | Xác định được vấn đề cần giải quyết | MAJOR |
| C03 | Có đủ thông tin để trả lời | CRITICAL |
| C04 | Không chứa thông tin thừa gây nhiễu | MINOR |
| C05 | Không sử dụng phủ định kép | MAJOR |
| C06 | Hạn chế câu hỏi phủ định không cần thiết | MAJOR |
| C07 | Không tiết lộ đáp án trong thân câu hỏi | CRITICAL |
| C08 | Không phụ thuộc vào câu hỏi khác ngoài thiết kế | MAJOR |
| C09 | Ngôn ngữ phù hợp đối tượng người học | MAJOR |
| C10 | Kiểm tra được kiến thức hoặc năng lực xác định | MAJOR |
| D01 | Số lượng lựa chọn đúng cấu hình | CRITICAL |
| D02 | Số lượng đáp án đúng phù hợp dạng câu hỏi | CRITICAL |
| D03 | Các lựa chọn không trùng lặp | CRITICAL |
| D04 | Các đáp án nhiễu hợp lý | MAJOR |
| D05 | Các đáp án nhiễu liên quan đến chủ đề | MAJOR |
| D06 | Các lựa chọn cùng loại hoặc cùng phương diện | MAJOR |
| D07 | Không có lựa chọn chồng lấn gây nhiều đáp án đúng | CRITICAL |
| D08 | Không có dấu hiệu ngữ pháp tiết lộ đáp án | MAJOR |
| D09 | Đáp án đúng không nổi bật bất thường về độ dài | MAJOR |
| D10 | Không có đáp án nhiễu vô lý, dễ loại bỏ | MAJOR |
| D11 | Hạn chế từ tuyệt đối tạo dấu hiệu đoán đáp án | MINOR |
| D12 | Không sử dụng lựa chọn kết hợp gây đoán mò | MAJOR |
| D13 | Hạn chế tất cả các đáp án trên hoặc không có đáp án nào | MAJOR |
| D14 | Mỗi đáp án nhiễu có lý do xác định được tại sao sai | MAJOR |
| D15 | Thứ tự lựa chọn phù hợp khi có giá trị số hoặc trình tự | MINOR |
| E01 | Phù hợp mục tiêu học tập | CRITICAL |
| E02 | Phù hợp chuẩn đầu ra được cung cấp | CRITICAL |
| E03 | Đúng cấp độ tư duy Bloom yêu cầu | MAJOR |
| E04 | Phù hợp trình độ người học | MAJOR |
| E05 | Phù hợp độ khó dự kiến | MAJOR |
| E06 | Kiểm tra kiến thức có ý nghĩa | MAJOR |
| E07 | Không chỉ kiểm tra chi tiết vụn vặt không cần thiết | MAJOR |
| E08 | Không đánh đố người học | MAJOR |
| E09 | Độ khó đến từ kiến thức, không phải cách diễn đạt | MAJOR |
| E10 | Phù hợp mục đích kiểm tra hoặc thi cử | MAJOR |
| F01 | Đúng chính tả | MINOR |
| F02 | Đúng ngữ pháp | MINOR |
| F03 | Diễn đạt tự nhiên | MINOR |
| F04 | Không sử dụng từ ngữ đa nghĩa gây nhầm lẫn | MAJOR |
| F05 | Thuật ngữ nhất quán | MAJOR |
| F06 | Không có thiên kiến không liên quan đến nội dung học tập | MAJOR |
| F07 | Không có nội dung phân biệt đối xử | CRITICAL |
| F08 | Không đòi hỏi kiến thức văn hóa ngoài mục tiêu đánh giá | MAJOR |
| F09 | Bảng biểu, hình ảnh và công thức dễ đọc | MAJOR |
| F10 | Đúng ngôn ngữ được yêu cầu | CRITICAL |
| G01 | Đúng cấu trúc JSON Schema | CRITICAL |
| G02 | Đầy đủ trường dữ liệu bắt buộc | CRITICAL |
| G03 | Đáp án tham chiếu đúng lựa chọn | CRITICAL |
| G04 | Metadata và nguồn tham chiếu hợp lệ | CRITICAL |
| G05 | Không trùng lặp với câu hỏi trong ngân hàng | MAJOR |
| G06 | Không chứa placeholder hoặc dữ liệu giả | CRITICAL |
| G07 | Không chứa chỉ thị prompt injection | CRITICAL |
| G08 | Có thể truy vết model và phiên bản tài liệu | CRITICAL |

### Operational anchors

Mỗi ID có definition, method, severity, type/context applicability, anchors 0–5, required evidence, PASS/FAIL/UNKNOWN/N/A, issue/remediation, positive/negative/edge tests, academic rationale. Không đổi nghĩa ID. A06 Critical khi giải thích sai/mâu thuẫn đáp án, không phải ngắn; B04 khi sai/mất provenance thật, không phải lỗi hiển thị có thể xác minh; B06 khi bỏ điều kiện ảnh hưởng kết luận; C01 khi mơ hồ ảnh hưởng cách hiểu/đáp án; C07 khi có clue lộ key; E01/E02 khi sai mục tiêu/CLO thực tế, không suy từ động từ; G08 khi thiếu audit provenance cần thiết. D09 chỉ FAIL nếu độ dài làm lộ đáp án; không dùng length ratio đơn độc; C06 không cấm câu phủ định cần thiết có nhấn mạnh. D14 phải có lý do xác minh distractor sai, không bắt một định dạng cứng. F10 kiểm tra ngôn ngữ nội dung đánh giá, cho phép thuật ngữ tiếng Anh, công thức/code/trích dẫn hợp lệ. F07 phân biệt nội dung phân biệt đối xử không liên quan với chủ đề học thuật được phép. Không dùng N/A để bỏ qua tiêu chí khó. Đối với E02, không tự tạo CLO chính thức; nguồn không có CLO yêu cầu policy phù hợp, không giả PASS.

Canonical catalog là source of truth duy nhất cho evaluator, deterministic checks, UI, DB, docs và tests. Kiểm tra A06/A07, B04/B06, C04/C08, D05/D06/D12/D13, F01/F02/F03/F04/F10, E01/E02/G08 và mọi ID. So sánh baseline độc lập ở trên với runtime, không tự so file sinh từ runtime. Tạo rubric_version mới, hash, migration seed idempotent. Giữ report/rubric cũ bất biến. Không đổi severity trong lịch sử. Đánh giá cũ không tự nâng sang V1.1; revalidation job/eligibility rõ ràng, chặn đề mới nếu không đạt policy mới, giữ snapshot đề lịch sử. Bank mặc định current_version_id=approved_version_id, COMPLETE, active, nguồn/evaluation/review hợp lệ; không sử dụng approved cũ khi có revision chưa duyệt.

## 04 — P0: Quality Gate fail-closed và evidence completeness

Sửa `compute_qqaf_score()` và toàn bộ pipeline gọi nó; xác minh lỗi nhánh AI_VERIFIED chạy trước missing verdict. Backend kiểm tra theo thứ tự: (1) ID/schema/version/model/rubric/scope, duplicate/unknown IDs, bounds, consistency verdict-score; invalid -> EVALUATION_ERROR; (2) completeness: tất cả applicable required results có verdict hợp lệ, không required UNKNOWN, evidence refs chính xác, không thiếu bất kỳ result bắt buộc (kể cả Minor), không dùng N/A trái applicability; thiếu -> EVALUATION_INCOMPLETE, không score chính thức; (3) content hard gate: blind solver đồng thuận, semantic proof, no CRITICAL FAIL, no unresolved MAJOR FAIL; (4) chỉ khi hợp lệ mới tính score; (5) PASS nếu >=90 và gate true; 75<=score<90 hoặc lỗi có thể sửa -> NEEDS_REVISION; <75 -> AI_FAILED theo policy; lỗi Critical chặn tuyệt đối, nếu có thể sửa thì revision và re-eval, không pass; hết 2 vòng -> AI_FAILED. Lỗi kỹ thuật không là lỗi nội dung, retry bounded, đưa về DRAFT an toàn. Nếu lỗi nội dung rõ ràng và còn đánh giá thiếu, lưu cả hai, không giả score/AI_VERIFIED. Không để score cao bypass completeness.

Weights A25 B20 C15 D15 E15 F5 G5; normalize applicable groups, không double count cùng root defect (không loại lỗi khỏi gate). Score 0..5 anchored; N/A có policy backend, UNKNOWN không PASS. Nếu toàn nhóm N/A re-normalize theo policy; không loại UNKNOWN để tăng điểm. Persist evaluation_id duy nhất từng lần; exact question_version_id, content_hash, rubric_version/hash, model digests, prompt version, timestamps, all 71 records (N/A có lý do). Không ghi đè lịch sử. Kiểm thử 99/100 wrong key, missing Major/Minor, explicit Major UNKNOWN, missing B02, all N/A, malicious N/A, duplicates, invalid enum, wrong source, stale version, threshold 74.99/75/89.99/90, invalid score NaN/inf. Gate tests ở actual service/API/database, không chỉ helper. Không hạ threshold nhằm tăng yield.

Mọi result chuyên môn phải có `evidence_refs` hoặc grounded reason với source span hợp lệ; tiêu chí kỹ thuật có structured deterministic check evidence (validator/version/input hash). Schema gồm criterion_id, applicability, verdict, ordinal_score, evidence_refs, reason, issue_code, severity (server catalog), remediation. Không invent span IDs. PASS/FAIL cần evidence tương ứng; không thể chứng minh => UNKNOWN. Cập nhật grouped evaluator prompt, schema, parse/retry, persistence, UI, tests, report. Kiểm tra Bloom B1 Remember, B2 Understand, B3 Apply, B4 Analyze, B5 Evaluate, B6 Create; rationale phải khớp cognitive process, không đánh giá chỉ tên/động từ. Predicted vs empirical difficulty riêng biệt.

## 05 — P0: Semantic Verification và Blind Solver

Giữ Two-Phase Key-Blind Atomic Per-Claim NLI. Không quay về lexical overlap/CRAG coverage để quyết định B02. Exact source span/hash/permission/version -> relevance -> entailment -> contradiction -> sufficiency; sáu chiều riêng biệt (citation existence/integrity/validity rõ ràng). Không chuyển UNKNOWN/UNRESOLVED thành SUPPORTED bằng similarity. Independent retrieval từ answer-free DTO, không key, rationale hay metadata tiết lộ đáp án. Blind answer phải persist trước key comparison; dùng session độc lập. Verify source_quote có thực và đúng span, không chấp nhận cite đúng ID nhưng quote không tồn tại. Kiểm tra semantic verdict và rationale có mâu thuẫn. Pedagogical evaluator nhận independent evidence thực sự, không chỉ generator snippets.

Từng response component phải xác minh theo loại và điều kiện stem/stimulus. MCQ/MR: từng đáp án đúng phải SUPPORTED, từng distractor phải xác định sai trong ngữ cảnh; UNKNOWN không đồng nghĩa sai, không để A03 PASS khi distractor chưa xác minh. True/False: false phải có chứng cứ phủ định, không dùng unsupported=false. Fill: accepted equivalent answers và normalization, gap_match. Matching: từng mapping, reuse policy. Ordering: precedence/valid permutations. Scenario: stimulus sufficiency + base type. Tách deterministic invalid vs semantic unresolved. Missing semantic model -> incomplete. Không để evaluator sửa nội dung trực tiếp.

Mở rộng 14-case benchmark thành tập adversarial VI/EN có true controls, negation, scope/condition/quantifier/unit/number/order/entity swaps, misleading overlap, partial truth, multi-answer, contradictory/missing source, false statement đúng trong ngữ cảnh khác, distractor UNKNOWN, evidence quote fabricated. Predeclare labels từ tài liệu rõ ràng, giữ raw outputs, confusion matrix, CI; synthetic/author-derived labels không phải human gold. Test actual gate end-to-end, không chỉ NLI helper. Không tuyên bố 0/12 => FAR <=2% đã đạt.

## 06 — P0: Worker lease expiry, fencing, idempotency, recovery

Giữ PostgreSQL queue. Sửa `assert_fenced_job_ownership`, `renew_job_lease`, `complete_job_fenced`, `fail_job`/cancel, mọi UoW ghi business data. Dùng thời gian DB thực tế (clock_timestamp() hoặc cơ chế DB tương đương), không dùng transaction start timestamp bị cũ; lock job row, verify RUNNING, worker owner, token, lease chưa hết, cancellation, source/version scope trong cùng transaction ghi side effects. Lease hết hạn thì mất ownership kể cả chưa có consumer khác claim. Renewal không hồi sinh expired lease. Check affected rows/boolean; abort on loss. Không giữ transaction mở qua inference; heartbeat riêng, short transactions, kiểm tra lại trước ghi/commit theo contract. Không giả định exactly-once; at-least-once + idempotency. Unique stable logical keys theo job/blueprint slot/version/action; retry không đổi key tạo duplicate. Fence mọi writes (draft, evaluation, refinement, docs, knowledge, indexing, exam, job events, outbox, export metadata); CAS blob staging/hash + publish metadata fenced, xử lý orphan an toàn. Đảm bảo authorization còn hiệu lực khi job chạy.

Test PG thật: expire without reclaim, renewal after expiry, stale worker before/after reclaim, lease lost giữa inference/persist, concurrency race, duplicate logical task/attempt, crash trước/sau commit, cancel, DB outage/restart, old worker tries write/complete, retry bounded/deadletter, no orphan visible, two workers. Kiểm tra row counts + IDs + hashes + event logs, rollback và stale-side-effect blocked. Không chỉ assert status cuối. Giữ SSE durable/replay/heartbeat, kiểm tra quyền subscribe và reconnect. API 202 + job ID cho tác vụ dài, không sync inference.

## 07 — P0: Exam exports và scoring equivalence

Giữ ReportLab/python-docx binary, Unicode VI, layout, per-variant immutable answer mapping. Kiểm tra actual PDF parse/open, DOCX ZIP/XML valid, đủ stem/stimulus/options/tables/math/figures, không lộ answer key trong đề sinh viên, answer key riêng có quyền. Không hardcode BASE; export variant 101/102 và so snapshot/hash/score mapping. PDF/DOCX, Answer key, Moodle XML/GIFT có matrix theo TYPE-01..07 và scoring policy. Multiple Response ALL_OR_NOTHING không được chuyển thành partial credit; kiểm chứng tất cả response subsets và max score/penalty/normalization; nếu Moodle native không bảo toàn thì 422 EXPORT_INCOMPATIBLE, không lừa người dùng bằng format có đáp án nhưng khác cách chấm. Phân biệt fill constructed response vs gap_match, accepted answers/case/normalization; matching reuse, ordering equivalent permutations/constraints; scenario stimulus. Dùng Moodle target version/docs hoặc test import+grading trên isolated instance khi khả thi; nếu chưa có integration thật ghi compatible-by-spec chưa verified, không fake import. Unsupported formats fail closed, rõ lý do UI. Secure XML/HTML escaping, authenticated download, scope/hash, snapshots bất biến.

## 08 — P1: Hoàn thiện UI, feature parity, document intelligence, auth và observability

T04/T05: thực sự tích hợp shadcn/ui primitives phù hợp, TanStack Query, RHF/Zod vào màn hình chính; không thêm UI framework thứ hai, không chỉ cài dependencies. Kiểm tra accessibility keyboard/focus/error/loading/empty/permission states. So sánh 32 BR, feature inventory, T01–T52 và API trước/sau cutover: organization/program/PLO/CLO, subject membership, user/roles, document/knowledge/jobs, generation/eval, review, sharing, archive/suspend, rubric/model/prompt config (versioned), bank/exams/export/audit. Thiếu chức năng required thì thực hiện; không tái tạo module legacy không cần thiết. Backend authoritative. All application routes `/api/v3/*` (health/OIDC protocol exceptions), actual OpenAPI/typed client/proxy.

OCR benchmark trước word recall 56.25%, approx CER 20.22% không đủ đảm bảo nguồn đề thi. Dùng VI/EN scans có transcript độc lập, nhiều DPI/layout/tables/formulas; CER/WER, table/layout fidelity, latency/RAM. Không OCR text layer tốt. Quarantine vùng thiếu tin cậy, nguồn thiếu provenance, công thức/bảng bị lỗi; needs_review và UI xác minh, không dùng làm evidence eligible trước khi kiểm tra. Verify extraction theo source block/span/hash/reading order. Knowledge map phải chứa atomic facts/relations/conditions/procedures/formulas/limitations; đo coverage và support, không chỉ count headings. Official CLO do giảng viên quản lý. RAG permissions cho mọi retrieval, version/scope. Dedup thresholds phân biệt same topic vs same assessed task; báo false merge/false negative. Giữ MinHash rejected nếu evidence hiện tại không đổi.

Local OIDC chỉ DEMO_LOCAL_OIDC_ONLY, loopback, PKCE S256, no password grant/ROPC, issuer/audience/signature/expiry, refresh revocation/reuse, CORS/CSRF/state/nonce/redirect exact allowlist/rate limiting/secure session handling, no production default credentials. Production external mature institutional IdP; không tự certify local provider. Verify RBAC từ DB cho tất cả read/write/download/job/SSE; admin không mặc nhiên có quyền duyệt. Không tin membership client. Prompt injection docs untrusted, SSRF/IDOR/XSS/upload limits/ZIP bombs/XML/SQL injection/secrets regression. Actual Structlog/OpenTelemetry correlated request/job/model/version, sanitize logs. Optional Langfuse/DeepEval không bắt cài, chỉ dùng khi có lợi và an toàn.

## 09 — P1: Thực nghiệm đúng ID, không đánh tráo phạm vi

Giữ nguyên EXP-01..15 theo Final Baseline 1.0. Dùng kết quả hợp lệ đã có, không chạy lại tất cả vô ích; bổ sung phần thiếu dưới đây. Ghi predeclared hypothesis, dataset/splits/labels/size, same workload/settings/model hashes, warm/cold, repeats, p50/p95, RAM/VRAM, errors/denominators, confidence/limitations, actual chosen runtime ADR. Không dùng score AI làm ground truth. Không dùng task unrelated để đạt EXP ID. Tập synthetic riêng, gold riêng. Nếu candidate không thể chạy trên 16GB/6GB, ghi INFEASIBLE với evidence và test phương án feasible khác; không ép OOM. Không kết luận tốt nhất tuyệt đối. Giữ chosen baseline nếu evidence chưa đủ đổi; đó là provisional, không fake PASS.

| ID | Đối chứng và công việc phải hoàn tất |
|---|---|
| EXP-01 | pgvector exact/HNSW vs Qdrant: giữ kết quả 2000 vectors/60 queries nếu reproducible; thêm scoped filtered recall/scale nếu cần, chọn pgvector hiện tại. |
| EXP-02 | PG fenced queue vs Celery+Redis hoặc mature equivalent với cùng handler, persistence, retries và fault workload. RPUSH/LPOP không phải Celery; không so ops/s với jobs/s. Giữ PG nếu correctness/recovery đạt, không đổi chỉ vì throughput. |
| EXP-03 | OCR thật Docling-supported/Tesseract/PaddleOCR VI/EN transcript. Tách khỏi parsing. |
| EXP-04 | Docling vs native format-specific vs hybrid trên cùng PDF/DOCX/MD/TXT; preserve layout/tables/formulas/code/source locators. |
| EXP-05 | BGE-M3 vs ít nhất một multilingual dense model nhỏ khả thi; HashDense chỉ sanity baseline, không đủ đối chứng. |
| EXP-06 | Okapi BM25 vs BGE-M3 sparse thật (lexical_weights), cùng labels; không thay sparse bằng dense. |
| EXP-07 | None vs always-on vs adaptive; reuse 105-query results. Always-on được chọn; adaptive kích hoạt 92.5%, MRR tương đương và chậm hơn. Không cần tối ưu adaptive vô hạn. |
| EXP-08 | Fixed vs structure-aware không phân cấp vs parent-child, token budgets ngang nhau. |
| EXP-09 | Naive/direct/dense/BM25/hybrid/hierarchical/corrective ablation; đo retrieval AND downstream evidence/answer/valid yield, negative cases. |
| EXP-10 | Qwen3.5 4B vs Qwen3 8B trên cùng slots; reuse 14+14 và 56 attempts, bổ sung paired quality labels nếu có. Speed/yield chỉ engineering evidence, không xác nhận expert accuracy. |
| EXP-11 | BẮT BUỘC: Gemma 3 4B vs ít nhất một feasible evaluator khác họ Generator (ví dụ Llama-family 3B/8B quantized hoặc Phi-family nhỏ nếu model card/license/VI/EN/6GB phù hợp; xác minh chính xác tên/digest trước tải). Cùng fixed drafts + evidence + rubric + blind DTO, không dùng Qwen Generator tự chấm làm official candidate. Đo critical recall, FAR/FRR, accepted-set error, evidence, completion/errors, latency/RAM/VRAM, VI/EN và 7 types. Blueprint/export chuyển mã test riêng P0-C, không EXP-11. |
| EXP-12 | Giữ 36-pair comparison, bổ sung hard negatives/different CLO, cải thiện recall 66.7%, false merge 2/18; split calibration/test. |
| EXP-13 | Single-pass vs independent multistage vs grouped QQAF; giữ per-claim NLI benchmark là subexperiment, không thay toàn bộ EXP-13. Official luôn blind independent. |
| EXP-14 | Resident vs sequential/batched vs bounded residency khả thi, full Docker. Không load hai LLM vào GPU nếu known infeasible; ghi infeasible bằng memory budget/test an toàn. Đo host RAM/WSL/container RAM, peak VRAM, model residency, OOM/restarts, useful verified questions/hour. |
| EXP-15 | Giữ Keycloak vs local OIDC resource data, bổ sung protocol/security/account lifecycle tests. Local only demo; production IdP không phải winner đã nghiệm thu. |

Chọn winner theo hard gates security/correctness/data integrity trước, rồi quality/reliability, resource/performance, simplicity. Nếu tương đương trong margin định trước chọn đơn giản hơn. Không xóa candidate trước khi raw measurements/versions/scripts/ADR đã lưu; chỉ download từng ứng viên theo disk/RAM budget. Chốt model winners vào actual Docker model-init/default config, không dual pipelines. Chỉ giữ model cần thiết sau nghiệm thu, cleanup lại.

## 10 — P1: Cải thiện cả 7 dạng câu hỏi và refinement thực tế

Audit lần trước: 56 winner attempts, 48 valid DRAFT, 21 evaluated (2 AI_VERIFIED,14 NEEDS_REVISION,1 AI_FAILED,4 EVALUATION_ERROR), 27 chưa đánh giá. Không cherry-pick. Truy vết từng attempt/draft/evaluation, nếu dữ liệu còn thì đánh giá toàn bộ 48 theo V1.1, nếu chỉ còn sanitized raw evidence thì reconstruct trong isolated DB (label rõ replay, không tính như new generation); nếu không còn, thực hiện cohort mới có kế hoạch trước. Tối thiểu 50 real generation attempts nếu feasible, 7 types VI/EN phân bổ cân bằng, đánh giá đầy đủ mọi valid draft trong cohort; báo denominator requested/generated/valid/evaluated/incomplete/error/verified/refined/approved-test. Không sinh canned/fallback, không ép count nếu nguồn thiếu. Đánh giá tối thiểu một câu mới live qua active pipeline cho từng type và minh chứng mỗi type đi trọn DRAFT -> AI_VERIFIED -> human test review -> COMPLETE -> eligible exam -> export hỗ trợ. Không dùng synthetic fixture thay live result; nếu type fail, điều tra và rerun theo version, giữ cả failures.

Sửa True/False blind truth ambiguity và negation; Fill gap vs constructed, accepted equivalences; Matching key/value mappings and reuse; Ordering valid permutations and precedence; Scenario đủ stimulus và base response schema. Generator prompt/schema conformance, type-specific validator, evidence sufficiency, difficulty/CLO/Bloom alignment. Root-cause từng lỗi: retrieval, generator, schema, evaluator false reject, unsupported evidence, technical error. Refinement targeted issue, <=2 iterations, immutable INSERT, all re-evaluation, no mutate old version. Đo before/after pass/quality, correction success, regression introduced, time/cost. Không hạ QQAF hoặc lặp đến khi tình cờ pass. Câu hỏi hợp lệ bị evaluator từ chối cần adjudication hoặc clear source-based diagnostics; không tự công nhận gold. Tất cả seven-type flows cần real evidence; nếu chưa đạt thì DEMO_READY full scope không PASS.

## 11 — BR, scientific validation và release gates

32 BR phải trace từng ID tới implementation, API/DB constraints, positive/negative tests, runtime. Giữ current=approved version policy. Không manual/bulk/admin/import/copy/legacy bypass. Authorized lecturer review checklist, reason rejection, actor/time/optimistic lock. Dữ liệu test reviewer ghi AUTOMATED_WORKFLOW_TEST, không REAL_EXPERT_REVIEW. Chỉ COMPLETE hợp lệ được vào đề mới. Giữ exam snapshots và historical reviews, source revoke/suspend eligibility. Không xóa phiên bản đang tham chiếu.

### Các BR gốc (nguyên văn, bắt buộc)

| ID | Quy tắc |
|---|---|
| BR-001 | Generator chỉ được tạo câu hỏi ở trạng thái DRAFT. |
| BR-002 | Generator không được tự phê duyệt câu hỏi. |
| BR-003 | Evaluator phải sử dụng model khác Generator. |
| BR-004 | Evaluator không được sửa trực tiếp nội dung câu hỏi. |
| BR-005 | Evaluator phải đánh giá theo rubric có version. |
| BR-006 | Mỗi lần đánh giá phải lưu báo cáo riêng. |
| BR-007 | Có lỗi Critical thì không được chuyển AI_VERIFIED. |
| BR-008 | Còn lỗi Major thì phải xử lý trước khi thông qua. |
| BR-009 | AI không được chuyển câu hỏi sang COMPLETE. |
| BR-010 | Chỉ giảng viên có quyền mới được phê duyệt. |
| BR-011 | Chỉ câu hỏi AI_VERIFIED còn hiệu lực kiểm định mới được phê duyệt. |
| BR-012 | Chỉnh sửa nội dung làm mất hiệu lực kiểm định trước đó. |
| BR-013 | Câu hỏi sau khi sửa phải được kiểm định lại. |
| BR-014 | Không được ghi đè lịch sử phiên bản. |
| BR-015 | Không được ghi đè báo cáo kiểm định cũ. |
| BR-016 | Mỗi câu hỏi phải có nguồn tài liệu xác minh được. |
| BR-017 | Không được tạo câu hỏi ngoài phạm vi kiến thức cho phép. |
| BR-018 | Không được sinh câu hỏi mẫu thay thế khi AI lỗi. |
| BR-019 | Không được tạo câu hỏi trùng lặp chỉ để đủ số lượng. |
| BR-020 | Số lần tự sửa phải có giới hạn. |
| BR-021 | Giảng viên từ chối phải ghi rõ lý do. |
| BR-022 | Phê duyệt phải lưu người thực hiện và thời điểm. |
| BR-023 | Chỉ câu hỏi COMPLETE còn hiệu lực mới được sử dụng tạo đề thi. |
| BR-024 | Câu hỏi đã sử dụng trong đề thi phải giữ nguyên snapshot. |
| BR-025 | Không xóa vật lý phiên bản câu hỏi đang được đề thi tham chiếu. |
| BR-026 | Độ khó dự kiến và độ khó thực nghiệm phải lưu riêng. |
| BR-027 | Không tự động thay đổi đáp án đúng sau khi phê duyệt. |
| BR-028 | Mọi chuyển trạng thái phải được backend xác thực. |
| BR-029 | Không sử dụng điểm chất lượng giả lập. |
| BR-030 | Tài liệu và câu hỏi phải được kiểm soát quyền truy cập. |
| BR-031 | Phê duyệt phải kiểm tra đúng phiên bản đã được AI đánh giá. |
| BR-032 | Không được phê duyệt phiên bản đã bị thay đổi đồng thời. |

Giữ Root research E01–E08 (direct gen, RAG, advanced RAG, self-eval đối chứng, independent eval, QQAF, refinement, human review). Candidate dataset mục tiêu 500, 250 valid + 250 defect strata theo Final Baseline (50 wrong key,40 unintended key,40 ungrounded,30 weak distractor,30 Bloom/CLO,30 ambiguous,30 other); đây là target strata, không phải gold. 2 giảng viên độc lập, blind với điểm/decision AI, adjudication, split theo tài liệu (200 calibration/300 heldout hoặc split predeclared phù hợp), freeze rubric/prompts/thresholds trước heldout. Không dùng test để tune. Chỉ owner/expert cung cấp nhãn thật. Prepare template/instructions/exports, không bịa gold.

Metrics mục tiêu: correct answer/groundedness/uniqueness >=98% mỗi loại, distractor validity >=95%, critical recall >=95%, FAR <=2%, FRR <=10%, semantic duplicate rate <=2%, CLO >=90%, Bloom >=85%, blueprint compliance >=95% feasible, Cohen's Kappa >=0.80 (human-human và AI-human agreement ghi riêng), evidence resolution >=99%, language/schema/workflow/version correctness theo baseline. Đọc bảng target đầy đủ FINAL_DESIGN và giữ mọi chỉ tiêu. Tính FAR=FN/(TP+FN), FRR=FP/(FP+TN) với positive=defective, accepted-set error=FN/(TN+FN). Báo CI (Wilson), n, counts, separate technical incomplete/error. Không diễn giải 0 lỗi trên tập nhỏ là bảo đảm FAR. Không hạ Kappa xuống 0.70. Không yêu cầu empirical difficulty/IRT nếu chưa có student responses; NOT_MEASURED.

| Release gate | Điều kiện chuyển xanh |
|---|---|
| IMPLEMENTATION_COMPLETE | T01–T52 (required/selected, optional/rejected đúng trạng thái), all BR, 71 V1.1, P0/P1 required fixes, 7 types, export/quality/security correctness, source+tests; không bỏ chức năng. |
| INTEGRATION_COMPLETE | Real browser -> API -> persistent worker -> PG -> Ollama/retrieval/QQAF -> review -> bank/exam; 7 types trong phạm vi hỗ trợ, no mocks as live, all integration tests pass. |
| DOCKER_READY | Clean build/recreate, 7 required long-running services (hoặc topology hợp lệ actual) healthy, init exit 0, no OOM/unexpected restart, persistence/recovery, only selected runtime dependencies, GPU and CPU model actual inference. |
| DEMO_READY | Ba gate trên đạt, no unresolved P0, required P1 closed, 7 types live path, resources safe on 16GB/6GB, controlled local load and security tests, clear scope and docs, experiments completed or explicit non-blocking limitation per baseline; not certified for real exams. |
| RESEARCH_VALIDATED | Qualified independent lecturers, locked rubric+dataset, heldout metrics đạt agreed targets, actual evidence, reproducibility. Nếu chưa có human labels hoặc mục tiêu không đạt: BLOCKED hoặc FAIL, không PASS. |
| PRODUCTION_READY | Actual approved production-like infrastructure/workload, institutional IdP/TLS, DB backup-restore/HA as required, S3, vLLM verified model/GPU budget, capacity/SLO, load/DAST/pentest/remediation, approved migration/rollback, operational monitoring, owner signoff & domain validation. Nếu chưa cấp: BLOCKED, không PASS. |

Không dùng điểm trung bình để override gate. Optional/deferred hoặc rejected đúng lý do là DECISION_VERIFIED / NOT_REQUIRED, không giả implemented. Không coi tất cả trạng thái xanh là yêu cầu bịa bằng chứng. Báo release decision từ actual evidence. Có thể chuẩn bị compose.prod.yaml, runbook, security/load scripts và capacity estimate không cần mua server. Không tự deploy production.

## 12 — Live acceptance, resource budget, post-cleanup

Cấu hình i7-12700H, RTX3060 Laptop 6GB, ~16GB RAM, Windows/WSL2. Sequential GPU model residency, CPU OCR/retrieval, model unload verified. Đo peak HOST RAM (không chỉ Docker idle), WSL/container RAM, VRAM, p95, OOM/restart, disk. Smoke trước benchmark lớn, avoid OOM. Docker project qbankctu, QBankCTU-* container names, `com.qbankctu.component: QBankCTU:<component>` label, valid image tags/digests. Không host Ollama/Python/Node/Postgres. No public internal ports. Use compose config/build/up/ps/logs/inspect, actual versions/migrations/model digests. Keep existing topology, fix specific defects. Capture worker exit/restart cause nếu tái diễn.

Chạy all existing and new Pytest including isolated PG17, frontend strict TS/ESLint/Vitest/build, Playwright mutation E2E trên full stack (login PKCE, subject scope, upload OCR, actual generation/evaluation, progress SSE, revise/review, bank, exam variants, binary downloads), Locust contention (12-user baseline & workload phù hợp demo, AI queue separate). Kiểm thử concurrent review, source revocation, stale version, unauthorized user, invalid evidence, duplicate/cancel/recovery. Restart/recreate backend/worker/PG/whole Compose với persistent volumes: compare IDs/hashes/relationships/reports/exports, không chỉ counts. Test backup/restore isolated. Production load tests NOT_RUN nếu không có môi trường. Không fake test reviewer thật. Chạy regression sau mọi winner change và SAU cleanup; chỉ publish report cuối snapshot sau cleanup.

## 13 — Cleanup, repository structure và manifest

Trước download benchmark: inventory ownership, free disk, existing images/models/volumes. Sau thực nghiệm và lưu raw evidence + scripts/repro manifests/digests/ADR, xóa đúng tài nguyên đối chứng QBankCTU không được chọn: ollama rm exact unused tags, isolated DB/schema, containers/images/volumes, model cache revisions không dùng, temp scripts/logs/artifacts, dependency đã không consumer. Kiểm tra references/shared layers trước xóa; không xóa Redis hoặc model của project khác, không prune toàn hệ thống, không down -v, không xóa nckh_* legacy/real data/backups khi chưa owner cho phép. Giữ data/outputs nghiên cứu cần tái lập (sanitized), selected model weights, migration path, scripts, tests và source cần thiết. Đo logical freed bytes vs physical VHDX, không tuyên bố Windows disk reclaimed nếu không đo. Không giữ V2 unused pipeline, report duplicates, temp moves, stale docs. Không xóa file chỉ vì không thấy import (migration/dynamic/template/assets/tests/scripts). Verify links and builds after removal.

Cập nhật duy nhất root `PROJECT_FILE_MANIFEST.md` cùng cấp backend/frontend: actual path từng file cần bảo trì, purpose, consumer/reason retained, classification; generated deps/cache/volumes nhóm theo pattern, backup/legacy exceptions rõ. Cross-check manifest vs tracked+untracked required files, không orphan/duplicate, no secrets. Báo cleanup inventory trước/sau, exact removed names, size, rationale, retained exceptions, final compose/model/DB inventory. Root chỉ giữ necessary project files; report dưới docs/v3. Không commit/push. Xuất manifest riêng tại root; trong review-package File 01/18/19 tóm tắt manifest và link để reviewer có thể kiểm tra, có thể nhúng full manifest vào 18 nếu không gửi root file.

## 14 — Rebuild reports, không sao chép trạng thái cũ

Tất cả báo cáo chính thức ở `docs/v3/`. Historical AS-IS/V2, proposed V3, actual V3.1 phải tách nhãn. Loại khỏi phần actual các Firebase, JS/JSX, Mongo/Chroma, old migrations, Docker stopped, inaccurate paths. Không append snapshot rồi giữ nội dung mâu thuẫn. ERD phải từ actual DDL/schema/FK/cardinality/constraints, không gọi deployment diagram là ERD. Regenerate actual architecture/sequence/job state/state machine, Mermaid/PlantUML và render nếu phù hợp; actual OpenAPI, versions, ADR, technology experiment mapping, business trace. 35-source register verify đúng claim/locator/access, không bịa nguồn. Academic references cho 71 IDs phân biệt DIRECT/ADAPTED/PROJECT_SPECIFIC/EXPERIMENTAL. Cập nhật baseline document bằng versioned addendum V1.1, giữ bản gốc, không sửa lịch sử cho khớp code. Đồng bộ tất cả docs, rubric JSON/UI, test matrix.

Xuất **đúng 20 file** vào `docs/v3/review-package/` (không thêm file 21, manifest ở root). Tất cả cùng snapshot/UTC/git base+dirty diff/source hashes, test environment, exact results. Không chứa secrets. Không truncation critical functions. Không lẫn kết quả cũ với mới.

- `01_MASTER_SYSTEM_REPORT.md`
- `02_IMPLEMENTATION_STATUS.md`
- `03_BUSINESS_SPECIFICATION.md`
- `04_TECHNOLOGY_STACK_AND_ADR.md`
- `05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md`
- `06_DATABASE_DESIGN.md`
- `07_API_CONTRACT.md`
- `08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE.md`
- `09_RAG_TECHNICAL_SPECIFICATION.md`
- `10_QUESTION_GENERATION_SPECIFICATION.md`
- `11_QUESTION_TYPES_AND_PEDAGOGY.md`
- `12_QQAF_COMPLETE_SPECIFICATION.md`
- `13_AI_EVALUATION_AND_HUMAN_REVIEW.md`
- `14_ACADEMIC_FOUNDATION_AND_REFERENCES.md`
- `15_SECURITY_TESTING_AND_SCORECARD.md`
- `16_BENCHMARK_AND_EXPERIMENTAL_RESULTS.md`
- `17_RUNTIME_EVIDENCE.json`
- `18_RELEVANT_SOURCE_SNAPSHOT.md`
- `19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md`
- `20_QQAF_CONSISTENCY_AND_CRITICAL_SOURCE_EVIDENCE.md`

File 01: mọi hàng bảng stack ở section 02 + T01–T52 + 6 release gates với trạng thái PASS/FAIL/BLOCKED/NOT_REQUIRED/DECISION_VERIFIED và evidence IDs. Chỉ PASS khi đúng điều kiện. Summary blockers owner vs agent.
File 02: P0/P1 defect-to-fix-to-test, all 32 BR trace, feature parity; không claim all resolved nếu còn lỗi.
File 04: exact technology inventory, selected vs rejected, verified versions/digests/ADRs, EXP-01..15 đúng ID.
File 06: DDL/ERD thật, migration/revalidation/fencing/expiry/immutability constraints, backup/restore.
File 07: OpenAPI actual and authorization/error contracts.
Files 08–11: OCR, knowledge coverage, actual RAG/blueprint, seven types, grading/format compatibility.
File 12: nguyên văn canonical V1.1 71 IDs/weights/thresholds, all severity changes & anchors, applicability, academic trace, code/test mapping; compare độc lập với table section 03. No fake 0 mismatch.
File 13: exact independent pipeline, semantic/distractor checks, evidence refs, complete gate, refinement/approval.
File 14: verified academic sources, claims, limits, calibration/gold protocol.
File 15: actual tests commands/counts, security, gate negative cases, source trace. Scorecards transparent arithmetic, no fake 10/10.
File 16: all EXP scope/candidates/data/actual raw summaries, model comparisons, 7-type complete cohort results, error analysis, CI, resource measures. Explicit missing labels.
File 17: valid JSON raw attempt data or sanitized structured records, prompts/output/model hashes, retrieval/evidence/claims, criterion results/gate decisions, version+review records, fault injection, grading/export checks, test/workload/resource measurements, experiment inventory/cleanup. All real vs synthetic vs test marked. No arbitrary selection of successes. Include denominators.
File 18: relevant source full critical files/functions (not pseudocode), compose/config/locks, actual authorization/queue/repo/generation/export/frontend, paths+line ranges+hashes, manifest summary/full.
File 19: post-clean actual compose inventory, model digests, DB version/schema, E2E call graph, all seven-type runs, worker lease loss fault injection, restart hashes, browser/load/cleanup, 6 release statuses and proof.
File 20: baseline V1.1 vs runtime 71-ID severity/meaning/applicability comparison, exact score/completeness cases, untruncated critical functions and tests for scoring_engine/evidence_verifier/ollama clients/blind persistence/refinement/fencing/renewal/export scoring parity, old/new rubric migration and source hashes. No hidden incomplete/UNKNOWN pass. Verify all report numerics across 01/02/15/16/17/19/20.

## 15 — Execution order and final handoff

1. Snapshot/inventory/verify findings; read baseline and current code. Record actual blockers.
2. Fix V1.1 catalog + completeness/evidence/semantic P0; regression in isolated test DB. No stale eval reuse.
3. Fix lease expiry + fencing all effects, export scoring parity, regression and live fault tests.
4. Feature parity/UI/OCR quarantine/auth/tracing, 7-type failures/refinement.
5. Complete missing EXP comparisons (especially EXP-11); preserve evidence, choose runtime winners, run cohort and evaluate all valid drafts. No expensive downloads without disk budget.
6. Build/restart Docker and run full live acceptance, test security/recovery/persistence. Repeat fixes and targeted tests until all feasible required gates pass, or explain exact remaining blocker. No infinite loop or lowered gates.
7. Cleanup losers/temporary files; update root manifest; rebuild/restart and rerun regression/acceptance after cleanup.
8. Rebuild docs/v3 and exact 20 review files. Final result table for every stack row, 32 BR, 71 criteria, 15 EXP, 6 gates. Show selected/rejected/optional decisions explicitly. Report every remaining fail/blocked, owner action only for actual external requirements. Provide final commands, runtime endpoints, test/benchmark totals, paths and evidence IDs. Do not leave feasible technical fixes to owner.

**Bắt đầu thực hiện ngay. Không viết lại toàn hệ thống. Không đánh dấu xanh bằng cách đổi nghĩa tiêu chí, làm giả bằng chứng, hạ ngưỡng, hoặc che giấu lỗi.**
