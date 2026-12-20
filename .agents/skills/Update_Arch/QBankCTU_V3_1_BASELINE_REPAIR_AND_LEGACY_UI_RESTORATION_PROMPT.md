# QBANKCTU V3.1 — BASELINE REPAIR, AI RELIABILITY & ORIGINAL UI RESTORATION

**Chỉ thị thực thi cho Coding Agent (Antigravity/Codex).** Phiên bản bổ sung sau kiểm toán ngày 19/12/2026. Đây là nhiệm vụ sửa implementation hiện tại, khôi phục diện mạo ứng dụng trước cutover, kiểm thử và nghiệm thu; không phải thiết kế V4 hoặc viết lại toàn bộ dự án.

## 1. Quyền hạn và tài liệu có hiệu lực

Đọc AGENTS.md, README, Root_V3.md, `QBankCTU_V3_FINAL_DESIGN.md`, `QBankCTU_V3_1_FROZEN_STACK_QQAF_FINAL_ACCEPTANCE_PROMPT.md` (tìm theo tên thực tế trong repository, kể cả `.agents/skills/Update_Arch/`), 20 báo cáo hiện hành tại `docs/v3/review-package/`, PROJECT_FILE_MANIFEST.md, các ADR, source và test liên quan. Kiểm tra git diff, hash của tài liệu, cấu hình thực tế và dữ liệu trước sửa. Snapshot kiểm toán tham chiếu: 2026-12-19T05:52:47.022543+00:00, base c79d946702f215bc59c95b69a2ff0ae76d33d8bf, dirty=True; không giả định workspace hiện tại vẫn giống snapshot.

Thứ tự ưu tiên: yêu cầu chủ dự án mới nhất (đặc biệt bảo toàn giao diện cũ) > chỉ thị này > Final Acceptance V3.1 > Final Design > Root V3 đối với nội dung chưa được cập nhật > implementation. Mọi xung đột cần ghi rõ. Các yêu cầu kỹ thuật đã đạt phải giữ; không thay đổi nghiệp vụ hoặc UI chỉ để dễ code.

- Tự quyết định, sửa code, refactor cục bộ, viết migration bổ sung, bổ sung tests, sửa prompt/schema/thuật toán, build/restart Docker, chạy benchmark, dọn tài nguyên thử nghiệm thuộc dự án đã xác minh. Không cần xin phép mỗi quyết định kỹ thuật.
- Không thay kiến trúc tổng thể, không đổi database, không mở lại toàn bộ các quyết định công nghệ đã chốt, không thay đổi QQAF V1.1. Chỉ thay ứng viên model/OCR/kỹ thuật còn chưa đạt khi có đối chứng phù hợp, ADR và regression evidence. Không nâng cấp tràn lan dependency.
- Không overwrite thay đổi chưa commit của chủ dự án, không reset/checkout cưỡng bức working tree, không xóa dữ liệu demo/vận hành/legacy volume/backup có giá trị, không thao tác trên dự án khác. Không commit/push, không gửi tài liệu hoặc đề thi ra cloud, không mua tài nguyên khi chưa được cấp phép. Nếu cần quyền OS, thao tác phá hủy dữ liệu thật hoặc quyết định nghiệp vụ/chuyên môn chưa thống nhất, ghi blocker cụ thể và tiếp tục phần độc lập.
- Giữ nguyên 32 BR và 52 mã T trong Final Design, 15 mã EXP, 71 tiêu chí V1.1, 6 release gates. Không đổi định nghĩa hoặc điều kiện nghiệm thu để biến FAIL thành PASS. Chỉ cập nhật trạng thái bằng bằng chứng mới. Giữ historical evidence phân biệt rõ với current snapshot.
- Mục tiêu kỹ thuật: mọi capability bắt buộc đã được thực thi và kiểm chứng, 32 BR đạt, hoàn tất thực nghiệm còn thiếu, 7 dạng câu hỏi đi hết luồng. Mục tiêu nghiên cứu/production chỉ đạt khi có đầu vào ngoài hệ thống thực sự. Không tự gán nhãn giảng viên, không tạo số liệu giả.

## 2. Frozen stack — giữ lại phương án đã chốt

| Miền | Stack chính thức |
|---|---|
| Kiến trúc | Modular Monolith, persistent AI worker riêng, Clean/Hexagonal boundaries, Repository/Unit of Work |
| Frontend | React + TypeScript strict + Vite, Tailwind CSS, shadcn/ui có styling theo UI cũ; TanStack Query, React Hook Form, Zod |
| Backend | FastAPI, Pydantic, SQLAlchemy 2, psycopg 3, Alembic |
| DB/vector | PostgreSQL 17, pgvector, HNSW hoặc exact search khi có lợi trên corpus nhỏ |
| Jobs/storage | PostgreSQL durable queue, fencing/lease/heartbeat/outbox/idempotency, SHA-256 CAS persistent |
| Document/knowledge | Native format-specific parser + Docling, canonical spans, Tesseract vie+eng CPU; Atomic Knowledge + Global Knowledge Map + official CLO |
| RAG | Structure-aware parent-child, BGE-M3, Okapi BM25, RRF, BGE-Reranker-v2-M3 Always-on, Hierarchical Hybrid Corrective RAG |
| Blueprint | OR-Tools CP-SAT |
| LLM | Ollama Docker, Qwen3.5-4B Q4_K_M Generator; Gemma 3 4B IT Q4_K_M Evaluator tạm giữ đến khi EXP-11 đạt; hai checkpoint khác họ, độc lập; inference tuần tự |
| AI validation | Evidence-first, JSON Schema structured output, independent evidence-grounded blind solve, Two-Phase Key-Blind Atomic Per-Claim NLI, SymPy, QQAF V1.1, bounded immutable refinement |
| Dedup | SHA-256, RapidFuzz, BGE-M3; xác minh ngữ nghĩa cặp ứng viên, không chỉ cosine |
| IAM | Local OIDC localhost demo, institutional mature IdP production; RBAC, ownership, subject membership, org scope |
| API/export | REST/OpenAPI/SSE `/api/v3/*`, ReportLab, python-docx, Moodle XML/GIFT tương thích |
| Ops | Structlog, OpenTelemetry, Docker Compose qbankctu, exact dependency locks và image/model digests, Pytest/Vitest/Playwright/Locust |
| Production | vLLM + S3-compatible + institutional IdP (chưa nghiệm thu, không khởi động model lớn trên laptop) |

Giữ adaptive reranker bị loại khỏi default, không bắt cài lại Redis/Celery/Qdrant/MongoDB/ChromaDB/MinHash/Langfuse chỉ để đủ danh sách. Các thành phần optional không cần chạy nếu không có lợi ích. Công nghệ là phương tiện; diện mạo UI không phụ thuộc ngôn ngữ/framework. Không chuyển TypeScript về JavaScript hoặc khôi phục backend V2 để lấy giao diện.

## 3. Bắt buộc khôi phục giao diện gốc — ORIGINAL UI IS A RELEASE REQUIREMENT

**Yêu cầu chủ dự án:** Toàn bộ ứng dụng phải giống giao diện cũ trước khi Agent thay đổi lớn. Có thể thêm/bớt thành phần thật sự cần thiết cho nghiệp vụ mới nhưng không thay đổi quá nhiều giao diện, cách bố trí hoặc cách thao tác. Không tự thiết kế lại thương hiệu, dashboard, layout hoặc navigation. Đây là yêu cầu bắt buộc, không phải đề xuất tùy chọn.

### 3.1. Xác định giao diện tham chiếu thực sự

1. Trước khi sửa frontend hiện tại, tìm bản UI tốt gần nhất trước đợt cutover/reengineering: Git branches/tags/history, reflog, snapshots, `.phase0-backups/`, archive trước V3, ảnh chụp màn hình, frontend cũ còn lưu. Không dùng frontend V3.1 đang bị phản ánh làm chuẩn hình ảnh.
2. Kiểm tra base commit `c79d946702f215bc59c95b69a2ff0ae76d33d8bf` là **ứng viên** tham chiếu, không tự mặc định đó là đúng bản chủ dự án muốn. Đợt audit V2 ghi nhận 23 route-level JSX screens, 27 stylesheets và 16 reusable components; đối chiếu actual App.jsx, routes, CSS/assets, các snapshot gần cutover hơn. Ưu tiên bản giao diện cũ đã thực sự tồn tại, đầy đủ và gần nhất trước lần đổi lớn. Ghi commit/tree hash, path, date, source của ảnh và lý do chọn.
3. Đọc source lịch sử bằng `git show`, `git archive`, hoặc worktree tách biệt ở đường dẫn an toàn; không checkout/reset vào workspace đang sửa. Có thể dựng **frontend tham chiếu** ở cổng loopback riêng bằng mock/fixture chỉ phục vụ chụp UI (ghi nhãn VISUAL_REFERENCE_FIXTURE). Không chạy lại backend V2, demo auth bypass hay database cũ trên dữ liệu thật. Không lộ credentials, không chạy script lịch sử chưa kiểm tra.
4. Chụp ảnh reference từng màn hình ở dữ liệu mẫu cố định, role và viewport cố định; hoặc dùng ảnh gốc đáng tin cậy. Nếu không tìm được reference một màn hình, ghi `REFERENCE_MISSING`, dùng các assets/CSS/layout cũ xác minh được cho phần liên quan, tiếp tục phần khác. Không tự tạo mẫu thiết kế mới rồi gọi là UI gốc. Chỉ hỏi chủ dự án ảnh/bản gốc đối với phần không thể phục hồi bằng tài liệu hiện có. Không tuyên bố visual parity cho phần thiếu reference.

### 3.2. Lập inventory và feature/visual mapping cho toàn bộ ứng dụng

Đối chiếu từng route/screen từ frontend lịch sử đến frontend hiện tại, không giới hạn ở homepage hoặc dashboard. Tạo bảng Old route | Old source/assets | Old role | Old visual/layout | Old capability | V3 route/API | Retained/Restored/New/Removed | Reason | Reference screenshot | After screenshot | Test | Status. Phải bao phủ toàn bộ screen thực tế đã tìm, không xem 23 là giới hạn cứng.

Kiểm tra ít nhất các nhóm màn hình tồn tại trong thiết kế cũ hoặc nghiệp vụ V3 bắt buộc: đăng nhập, trang chủ/dashboard, sidebar/header/navigation, hồ sơ, danh mục tổ chức/chương trình/PLO/CLO/học phần/thành viên, tài liệu/upload/OCR, tạo câu hỏi/blueprint/job progress, kho câu hỏi/chi tiết/chia sẻ, AI evaluation/review/phiên bản, thống kê, đề thi/mã đề/export, quản trị/audit và các modal, empty/loading/error/forbidden states. Không tự bỏ chức năng trước đây còn nằm trong phạm vi. Tính năng cũ xung đột BR mới (ví dụ duyệt bỏ qua AI, Firebase demo bypass) phải thay backend/điều kiện thực hiện, vẫn giữ diện mạo và luồng thao tác hợp lệ gần nhất. Nếu bỏ tính năng thật vì ngoài scope, ghi quyết định cụ thể; không âm thầm xóa.

### 3.3. Những thuộc tính phải giữ

- Logo, nhận diện, màu sắc, nền, typography, font size/weight, icon style, spacing, radius, shadow, kích thước header/sidebar, content width, grid, cấu trúc thẻ và bảng, vị trí và thứ tự các khối, menu labels và group, breadcrumbs, tabs, button hierarchy, forms, filter/search/pagination, modal/dialog/drawer, responsive behavior, light/dark mode nếu giao diện gốc có, cách chuyển màn hình và cách hiển thị trạng thái.
- Tái sử dụng đúng CSS/assets/tokens/components gốc khi phù hợp license, kiểm tra lại asset paths và accessibility. Chuyển JSX -> TSX nếu cần, dùng CSS modules/plain CSS/Tailwind hoặc shadcn/ui có custom tokens để **tái tạo UI cũ**, không dùng giao diện mặc định của thư viện làm lý do đổi style. Không ép thay mọi component bằng shadcn; dùng primitives/components phù hợp thực sự, chứng minh accessibility và mapping visual.
- Giữ lại workflow/interaction quen thuộc: vị trí nút chính, form nhiều bước, chọn học phần, thao tác hàng loạt hợp lệ, trạng thái chờ, menu ngữ cảnh, shortcut và filter nếu có. Không thay các màn hình nghiệp vụ hoàn chỉnh bằng generic CRUD cards, trang demo `/v3-pipeline`, một trang chat hoặc menu mới đơn giản hóa chức năng.
- Không thay đổi mạnh palette/font, không đổi từ sidebar sang top-nav hoặc ngược lại, không đổi layout table thành card grid nếu không có lý do nghiệp vụ/accessibility có chứng minh. Không thêm gradient/animation/branding mới tùy ý. Không tự thêm chế độ dark nếu cũ không có.

### 3.4. Quy tắc thêm/bớt thành phần V3.1

- Bổ sung QQAF 71 tiêu chí, evidence viewer, blind solver status, technical error/incomplete, version history, job SSE, OCR verification, CLO/Bloom và trạng thái duyệt trong **vị trí hợp lý của màn hình cũ** (tab/panel/dialog/section nhỏ), sử dụng cùng hệ thống thiết kế. Ưu tiên progressive disclosure; không làm trang quá tải.
- Thay login integration bằng OIDC nhưng giữ layout và visual login gốc. Gắn API client `/api/v3`; xác thực/authorization do server quyết định. Không giữ client role bypass cũ. Giữ pending/loading/error/timeout rõ ràng; không fake progress hoặc câu hỏi.
- Chỉ bỏ control không còn nghiệp vụ, bị trùng hoặc không an toàn; thay bằng control hợp lệ ở vị trí tương đương. Thêm/bớt ít nhất có thể. Mỗi khác biệt ghi nguyên nhân, ảnh hưởng và lý do không thể giữ nguyên; không dùng "modernize" hoặc "đẹp hơn" làm lý do.
- Accessibility: labels, focus visible, tab order, keyboard interaction, contrast, screen-reader semantics, aria, responsive không overflow, modal focus trap/return focus. Chỉnh visual tối thiểu đủ để sửa accessibility; ghi rõ ngoại lệ. Không che nội dung bằng CSS để vượt visual diff.

### 3.5. Nghiệm thu giao diện (UI_PARITY_GATE)

Dùng Playwright chụp trước/sau với cùng browser, OS/font, viewport, locale, theme, role và dữ liệu cố định. Tối thiểu desktop 1440×900, laptop 1366×768, mobile 390×844 khi màn hình có hỗ trợ; thêm viewport cũ phù hợp. Chờ fonts, disable animation khi chụp, giữ fixture cố định. Mask chỉ vùng động đã giải thích (ID, thời gian, progress động); không mask cả màn hình, layout hay thành phần bị thay đổi. Lưu screenshot reference/current/diff, DOM/layout metrics và lý do khác biệt. Kiểm tra layout, spacing, component structure và task flow bằng cả visual regression và rà soát thủ công/độc lập nếu có. Ngưỡng visual diff đặt trước khi đo, chỉ làm chỉ báo kỹ thuật, không dùng một % tổng để che màn hình sai; mọi khác biệt visual đáng kể phải có lý do hợp lệ hoặc sửa lại. Không đổi golden screenshot để làm test xanh.

- Mỗi route cũ trong scope có route V3 tương ứng, không orphan hoặc 404; các chức năng mới liên kết vào navigation hiện có. Chạy browser test với role thật/test identities hợp lệ và API Docker thật cho luồng nghiệp vụ, không dùng mock cho live E2E. Visual fixtures tách riêng khỏi integration evidence.
- Kiểm tra đầy đủ màn hình cũ và màn hình mới, keyboard/focus, accessibility audit (axe-core hoặc tương đương), responsive, state transitions, validation, quyền truy cập, SSE, API 401/403/409/422/500; không hồi quy chức năng đã đạt. Kiểm tra không lộ key/dữ liệu học phần không có quyền.
- UI_PARITY_GATE = PASS chỉ khi tất cả màn hình bắt buộc có reference, đúng nhận diện/bố cục/thao tác cũ, các khác biệt được giải thích và không có accessibility/functional regressions nghiêm trọng. Nếu reference thiếu hoặc cần owner xác nhận visual khác biệt đáng kể, ghi BLOCKED/PARTIAL theo từng route; không tự công nhận tất cả giống cũ. Không tạo release gate thứ bảy chính thức: đây là acceptance condition trong T03/T04/T05, IMPLEMENTATION_COMPLETE và DEMO_READY.
- Lưu `docs/v3/03-architecture/UI_RESTORATION_AND_FEATURE_PARITY.md` và `docs/v3/13-testing/ui-parity/` (ảnh có ích, không lưu hàng nghìn ảnh lặp); đưa bảng tóm tắt và một số ảnh trước/sau vào file 01/02/04/15/18/19 của review package, kèm paths/hashes. Gửi owner các ảnh representative để xác nhận nếu cần. Không giữ frontend cũ chạy song song sau khi phục hồi hoàn tất.

## 4. Hiện trạng cần sửa — đối chiếu lại với snapshot mới trước khi thực thi

| Hạng mục | Evidence lần kiểm toán gần nhất | Hành động |
|---|---|---|
| Evaluator | 44/56 DRAFT hợp lệ; 41/44 EVALUATION_ERROR, 3/44 INCOMPLETE; 38/44 lỗi verdict/score theo thống kê kiểm toán, cần tái đếm raw; 0/44 complete | Sửa giao thức đầu ra + EXP-11/13 |
| Live 7 types | 7/7 draft, 0/7 AI_VERIFIED; 11 version/reports ở một lượt release, nhiều disagreement/UNKNOWN; đừng gộp cohorts | Sửa cả 7 dạng, chạy E2E thật |
| RAG/evidence | 80/80 retrieval dense; corrective 70/80 đủ, 23/25 abstain; 0/18 answerable probe có nội dung + citation đạt | BR-016/017 + EXP-09 |
| Dedup | Held-out 12 cặp TP=FP=FN=TN=3, P/R=50% | BR-019 + EXP-12 |
| Authorization | 15/15 test trong phạm vi cũ; thiếu ma trận tổ chức, catalog scope chưa rõ | BR-030 |
| OCR | Tesseract 300 DPI tiếng Việt CER 2,79%, EN 2,42%; cả Tesseract/PaddleOCR chưa bảo toàn công thức | EXP-03, quarantine, nguồn thật |
| Resource | Peak host 15,41/15,8 GiB, VRAM 5116/6144 MiB, sampling có khoảng trống, từng có gián đoạn Docker chưa rõ nguyên nhân | EXP-14 |
| Export | PDF/DOCX thật; Moodle chưa import/grade thật, câu mới chưa đi đến exam | Full round-trip/scoring |
| Monitoring | Có structured logs, chưa đủ collector/trace evidence | T46 |
| UI | User báo toàn bộ ứng dụng đổi giao diện | Mục 3, ưu tiên bắt buộc |
| Release | 3 FAIL, 1 PASS, 2 BLOCKED; 28/32 BR; 9/15 EXP (bao gồm DECISION_VERIFIED) | Nghiệm thu theo bằng chứng, không fake green |

Không coi mọi số trên là kết quả của cùng một cohort, không cộng gộp các đợt chạy. Không dùng dữ liệu cũ thay kết quả sau sửa.

## 5. P0 — Sửa Evaluator structured output và QQAF implementation

### 5.1. Khoanh vùng lỗi trước khi đổi model

Kiểm tra `backend/modules/evaluation/ollama_v3_clients.py`, `scoring_engine.py`, `qqaf_catalog.py`, `deterministic_validator.py`, `evidence_verifier.py`, `blind_solver.py`, adapter `ai_pipeline.py`, DB repositories, evaluation schema, prompts và tests. Trace từng lỗi raw qua HTTP, token/context truncation, schema validation, verdict/score mismatch, evidence mapping, missing ID, model unloading, worker retries. Không quy tất cả lỗi cho model yếu hoặc OOM. Dùng cùng 44 DRAFT và 14 cặp đối chứng đã lưu nếu có đủ input/evidence; bảo toàn immutable input hashes. Nếu mất dữ liệu sau cleanup, ghi hạn chế và tái lập tập mới theo protocol, không giả cùng cohort.

### 5.2. Chỉ một giá trị đánh giá do LLM quyết định

Không buộc model trả đồng thời verdict và ordinal_score độc lập. Dùng JSON Schema constrained decoding với một enum `assessment` hoặc một ordinal/null duy nhất. Ví dụ contract ưu tiên:

```json
{"criterion_id":"D09","assessment":"MEETS_REQUIREMENT","evidence_refs":["E1"],"reason":"...","issue_code":null,"remediation":null}
```

| assessment | Verdict server | Score server |
|---|---|---:|
| EXCELLENT | PASS | 5 |
| MEETS_REQUIREMENT | PASS | 4 |
| BELOW_REQUIREMENT | FAIL | 3 |
| SUBSTANTIAL_DEFECT | FAIL | 2 |
| SEVERE_DEFECT | FAIL | 1 |
| INVALID | FAIL | 0 |
| UNKNOWN | UNKNOWN | null |

Các nhãn là wire protocol minh họa; dùng anchors chính xác của catalog V1.1, không sửa ý nghĩa gốc. Server định nghĩa severity, applicability, weights và mapping verdict/score. `NOT_APPLICABLE` chỉ backend xác định với lý do theo type/context, không để LLM tự dùng để bỏ tiêu chí. Dữ liệu lưu/hiển thị vẫn tương thích 71 `CriterionResult` theo V1.1; lưu raw assessment/response + protocol_version + normalized result + hash. Không coi "pass" chuỗi/boolean sai kiểu là hợp lệ. Không tự nâng PASS/3 lịch sử lên PASS/4, không sửa report cũ. Migrate additive nếu cần và re-eval chính thức.

- Model nhận criterion ID, định nghĩa, anchors, rubric evidence policy và source handles phù hợp, không nhồi toàn bộ 71 tiêu chí khi vượt context. Chia nhóm theo nhiệm vụ, không phải cắt mất tiêu chí. Mỗi nhóm có expected IDs, context budget theo tokenizer/server metadata, schema chặt, output budget đủ. Tách technical deterministic results khỏi LLM. Group size/retry policy được đo. Không silently truncate source/response.
- Validate ID, missing/duplicate/unknown, enum, type, evidence handle, quote/span/version, applicability và verdict-score nhất quán sau map. Lỗi format repair chỉ sửa format, không đổi assessment hoặc bịa evidence; nếu thiếu/không chứng minh được thì retry có giới hạn đúng nhóm hoặc UNKNOWN; retry hết => EVALUATION_ERROR/INCOMPLETE. Lưu checkpoint nhóm theo evaluation run; khi resume không tái sử dụng kết quả của version/rubric/model/prompt khác. Không tự điền PASS/4 cho result thiếu, không biến missing evidence thành N/A.
- Phân biệt lỗi transport/timeout/OOM/parse với lỗi nội dung. Ghi loại lỗi chính xác và cả lỗi phụ. Lỗi kỹ thuật không dùng làm bằng chứng câu hỏi sai, không tự động đưa vào refinement nội dung. Worker tiếp tục job an toàn, không restart loop.

### 5.3. Bảo toàn QQAF V1.1

Giữ 71 ID, 32 Critical/33 Major/6 Minor, 7 nhóm A25 B20 C15 D15 E15 F5 G5, threshold 75/90, severity và anchors hiện hành. Catalog hash tham chiếu snapshot `86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9`; nếu serialization thay đổi, chứng minh semantic equality, không sửa baseline. So sánh **trực tiếp với Master Prompt V3.1**, không chỉ runtime so docs tự sinh. Giữ F10 Critical nhưng cho phép thuật ngữ/code hợp lệ; C06 không cấm phủ định cần thiết; D09 không dựa length ratio đơn độc; D01 áp dụng đúng response interaction (True/False không bị ép 4 lựa chọn); D15 không đánh đồng permutation của Ordering với thứ tự trình bày choices; B08/E01/E02 không đánh giá bằng keyword đơn độc. Không hạ severity hoặc mở N/A để tăng yield. Không đổi rule ID.

Gate: validate identity/schema/version/model/rubric/scope → completeness toàn bộ applicable required (kể cả Minor, evidence, UNKNOWN, N/A) → hard gate no critical/major fail, semantic proof, blind disagreement đã giải quyết → backend score theo policy → AI_VERIFIED chỉ nếu ≥90 và mọi điều kiện đạt. Thiếu thì không score chính thức; có lỗi nội dung và thiếu kết quả thì lưu cả hai, không hợp thức hóa. Giữ 75/90 và chính sách bounded refinement. Không cho UI/API/import/admin/bulk bypass. Bank giữ current_version_id=approved_version_id và nguồn/eval/review hợp lệ, COMPLETE, active; không làm thay đổi exam snapshots lịch sử. Bảo vệ rubric/history migration đã apply.

Tests bắt buộc: all valid, FAIL/3 mapping, PASS/4 và PASS/5 mapping, UNKNOWN/null, invalid enum/duplicate/missing IDs, N/A trái policy, wrong evidence, thiếu Major/Minor, 99 điểm nhưng Critical, 99 điểm nhưng UNKNOWN, score boundaries 74.99/75/89.99/90, NaN/inf, stale version/rubric, revoke source, concurrent evaluation, partial retry và persist. Test cả service/API/DB thực tế. Không sửa assertions để hợp thức hóa lỗi.

## 6. P0 — Evidence, scope, knowledge và RAG (BR-016, BR-017; EXP-09)

- Rà soát canonical parser, source spans, CAS hash, chunk/token offsets, knowledge extractor và scope filters. Evidence phải resolve đến exact document_version/authorized subject, page/section/offset/hash và nội dung trích thật. Không tự sinh span IDs, không reattach bằng chứng tương tự để đủ điều kiện. Phân biệt source existence, exact quote, relevance, entailment, contradiction, sufficiency. Không biến "retrieval sufficient" thành semantic proof.
- Tách `verified knowledge unit + source span` khỏi heading-only và câu suy luận không có căn cứ. Lập coverage matrix theo document sections và atomic facts/definitions/relations/conditions/formulas/procedures/examples/exceptions; đối chiếu toàn văn với sample ground truth, ghi missed/extra/ambiguous units. Coverage section không phải coverage kiến thức. CLO chính thức lấy từ DB, không tự bịa.
- Giữ Hybrid/Parent-child/RRF/Always-on reranking đã chốt. Query theo slot/concept và theo claim độc lập; recall/relevance được đo, chọn evidence nhỏ và đủ điều kiện, mở rộng parent khi thiếu ngữ cảnh. Corrective retrieval tối đa theo baseline, nếu còn thiếu/mâu thuẫn thì abstain. Có separate positive/negative controls; không làm abstain tất cả để tăng safety. Dùng evidence handles E1... server phát hành, mapping span, chọn quote nguyên văn; không chấp nhận quote chỉ giống từ hoặc do Generator tự viết.
- Trước sinh, kiểm tra slot feasibility và source quality; không dùng OCR chưa xác minh. Generator tạo evidence-first facts, chọn loại câu hỏi, response/rationale rồi validator; invalid drafts ghi attempt/rejected hoặc trạng thái phù hợp theo nghiệp vụ, không đưa vào bank. Không dùng câu mẫu hardcode hoặc tri thức ngoài source. Không fill quota bằng câu trùng. Báo shortfall rõ.
- Independent Evaluator: tạo answer-free DTO, remove key/rationale/metadata tiết lộ, retrieval độc lập từ stem/options hợp lệ không chứa key, persist blind solve trước reveal, validate response theo dạng. Two-phase key-blind atomic NLI phải đánh giá từng claim của đáp án đúng và distractor; chỉ gán vai trò correct/distractor sau khi có verdict. Per-claim citations exact và có entailment/contradiction thật. Unsupported không đồng nghĩa false. NEUTRAL/UNKNOWN chưa chứng minh được thì block. Không dùng model khác làm fallback không khai báo, không dùng generator tự kiểm làm official gate. Blind disagreement có thể là lỗi solver hoặc key; xác minh bằng evidence và typed comparison, không tự đổi đáp án cho khớp solver.
- EXP-09 dùng tập 105 queries cũ có thể tái lập + tài liệu/queries đủ khó, có answerable/unanswerable/negation/multi-section/conditions/numerical, held-out theo doc. So retrieval và downstream thật trên cùng inputs/budget; direct/naive/dense/BM25/hybrid/hierarchical/corrective. Đo exact citations, answer quality, appropriate abstention, semantic support, generation valid yield, latency; giải thích 0/18 probe có nguồn, test output schema/ref resolution. Không chỉ dùng corrective_proxy hoặc keyword hit để kết luận end-to-end. Giữ số liệu thất bại.

## 7. P0 — Deduplication (BR-019, EXP-12)

Giữ SHA-256, RapidFuzz và BGE-M3. Exact canonical content hash là kiểm tra trùng hoàn toàn (không bỏ negation, số, đơn vị, điều kiện, scoring, response mapping). RapidFuzz/cosine chỉ retrieval ứng viên. Bổ sung Semantic Pair Verification, đối chiếu knowledge target, điều kiện, mục tiêu/CLO thực chất, Bloom, response semantics, answer key và phạm vi học phần; phân biệt paraphrase duplicate với cùng chủ đề nhưng câu hỏi khác năng lực hoặc đảo phủ định/đổi thao tác/đổi mục tiêu. Không coi khác CLO ID tự động chứng minh khác nội dung. Không loại chỉ vì cosine ≥0.88. Xác minh cặp bằng rule chắc chắn hoặc model/semantic verifier đã benchmark; trường hợp không rõ đánh dấu REVIEW/UNKNOWN, không chấp nhận hoặc loại chắc chắn khi thiếu căn cứ. Không lộ dữ liệu cross-subject trong search.

Mở rộng hard positive/negative pairs, giữ 36-pair calibration và 12 held-out cũ riêng; không điều chỉnh threshold trên held-out. Tạo holdout mới nếu 12 cặp đã được dùng sửa lỗi, tách theo source. Đo TP/FP/FN/TN, precision/recall/F1, false merge, duplicate escape, latency, resource. Tách duplicate-pair recall khỏi semantic duplicate rate mục tiêu ≤2% của bank được kiểm duyệt. Nhãn synthetic/engineering/expert phân biệt. Xác minh trong actual generation/job/refinement/review transactions với concurrency/idempotency, no-op revision detection. Không giảm ngưỡng tùy tiện, không sinh trùng để đủ slot.

## 8. P0 — Authorization (BR-030)

Hoàn thiện server-side RBAC + resource ownership + subject membership + organization scope. Rà soát `router.py`, `services.py`, core security, auth service, repositories, workers, SSE, CAS downloads, export và frontend role guards. Không tin client subject_role, org_id, authorized_subject_ids, owner_id hoặc role claim tự gán. Xác định authenticated principal từ token verified; quyền từ server/DB, resource scope từ bản ghi thật. Load/modify resource theo scoped query. Kiểm tra cả list/search/count/detail/create/update/delete/share/claim/review/job/cancel/events/download/retrieval/export.

- Xác định chính sách catalog org/program/PLO: nếu thực sự là public institutional catalog theo yêu cầu đã xác nhận, chỉ công khai trường dữ liệu được phép; nếu chưa rõ, default least privilege, không public tùy ý. Không lộ dữ liệu tổ chức khác. Admin global/organization-scoped phân biệt rõ, quyền admin không thay lecturer approval. Teacher/lead quyền học phần được kiểm tra từ DB. Không tự tạo quy chế trường.
- Kiểm tra cả người bị disable, removed membership, role downgrade, revoked source, permission đổi trong khi job đang RUNNING hoặc SSE đã mở, worker lease còn/hết hiệu lực. Xác minh lại quyền và scope khi persist side effects/approve, fencing+lease trong cùng transaction, tránh TOCTOU. SSE phải ngừng cung cấp nội dung trái quyền sau revoke theo policy. Không lộ secret, job payload hoặc tài liệu trong logs.
- Test matrix tối thiểu 2 orgs, 2 subjects mỗi org khi khả thi, teachers khác scope, lead, admin đúng/sai scope, inactive/revoked user, anonymous; actual HTTP + PostgreSQL, positive và negative từng action. Cross-scope denied, no side effects/no metadata leak; role tampering, IDOR, cross-org lists, direct URL, job replay/revoke, unauthorized approve/export. Phải kiểm tra nội dung response, không chỉ HTTP code. Giữ OIDC localhost demo, PKCE S256, no password grant, token lifecycle và current security regressions. Không đổi IdP chỉ vì muốn PASS production.

## 9. P1 — Bảy dạng câu hỏi, math, pedagogy và refinement

| Dạng | Kiểm tra trọng tâm |
|---|---|
| TYPE-01 Single Best Answer | Chính xác một đáp án tốt nhất, distractors hợp lý, source supports key và refutes distractors trong điều kiện |
| TYPE-02 Multiple Response | Tập đáp án đúng, order-insensitive; số lượng đúng/sai cấu hình, scoring policy, xác minh từng option |
| TYPE-03 True/False | Một mệnh đề xác định, false có phản chứng, không ép D01 4 lựa chọn; bool nghiêm ngặt, không ép sửa False thành True |
| TYPE-04 Fill-in-the-blank | Phân biệt text entry/gap match, accepted answers, normalization, units/tolerance; blind result đúng cấu trúc theo số blank, không so scalar với list vô nghĩa |
| TYPE-05 Matching | Typed mapping đúng ID, reuse policy, không để model đoán dựa thứ tự; evidence từng cặp |
| TYPE-06 Ordering | IDs/permutations/precedence hợp lệ, equivalent valid orders, không coi order khác chắc chắn sai; evidence từng quan hệ |
| TYPE-07 Scenario | Stimulus đầy đủ, single/multiple response theo schema, điều kiện không bị cắt, proof từng claim |

Giữ type-specific validator, UI, scoring, applicability, evidence requirements, export compatibility. SymPy dùng với expression parser an toàn và assumptions/units; lỗi parse/unsupported = UNKNOWN hoặc review chứ không gán sai toán. Test công thức, phép tính, đơn vị, điều kiện, VI/EN, code/tables. Không tự tạo difficulty empirical; lưu requested/proposed/evaluated/approved Bloom/CLO/difficulty riêng, rationale đúng cognitive process. Distractor tạo từ plausible misconception/condition errors, giải thích có evidence; không coi AI giả thuyết là quan sát người học.

Refinement tối đa 2 vòng theo chuỗi version lineage, chỉ với actionable content defects đã xác định; không dùng technical/incomplete làm lỗi chuyên môn. Giữ locked metadata scope/language/type/scoring/blueprint/approval fields. Tạo version immutable mới chỉ khi thay đổi nội dung hợp lệ, chống no-op hash/aliasing, giữ source links và evaluation run riêng, re-eval độc lập. Không sửa key chỉ vì blind solver không đồng ý; yêu cầu evidence. So before/after defects và version hashes, đo success/failure/no-op/technical rates trên tất cả eligible cases, không chọn riêng mẫu thành công. Nếu không cải thiện sau 2 vòng, dừng theo policy, giảng viên chỉ được sửa thành version mới rồi đánh giá lại; không manual bypass. Hoàn thiện human review end-to-end bằng test reviewer hợp lệ, không giả chuyên gia.

## 10. P1 — OCR, parser và source-quality quarantine (EXP-03)

Giữ Tesseract vie+eng qua Docling trên demo theo kết quả hiện có; có thể dùng preprocessing/DPI/PSM/language-specific OCR hoặc backend khác nếu paired benchmark cải thiện. Giữ native text layer đáng tin, chỉ OCR vùng cần. Dùng cùng ảnh/tệp và transcript ground truth VI/EN, nhiều độ phân giải, bảng, công thức, code, đa cột. Đo CER/WER riêng, exact equation/code accuracy, table/reading-order/provenance, latency/RAM và lỗi. Không dùng chỉ CER tổng để kết luận math chính xác. Không cần tải model OCR lớn nếu infeasible; ghi lý do.

Quarantine OCR low-confidence/không đọc được/table/formula/code không xác minh được ở cấp block/page và document version phù hợp. Không cho retrieval/generation dùng evidence chưa đạt. Cho giảng viên xem bản gốc + vị trí + transcript, sửa/xác nhận bằng quyền thật, SHA-256, lý do, version mới immutable, reindex; giữ lỗi cũ. Không mock manual verification thành validation khoa học. Chứng minh test negative không dùng vùng quarantined, positive dùng phần đã xác minh. Không âm thầm drop kiến thức rồi báo coverage 100%. EXP-03 còn FAIL/BLOCKED nếu chưa có chất lượng/expert evidence cần thiết, dù workflow an toàn.

## 11. Thực nghiệm bổ sung — giữ nguyên ID và protocol

Giữ 9 EXP đã PASS/DECISION_VERIFIED trong phạm vi chứng cứ trước, chỉ regression hoặc mở rộng khi thay code ảnh hưởng. Bắt buộc giải quyết 6 EXP còn FAIL, không đổi tên/phạm vi:

| EXP | Công việc |
|---|---|
| EXP-03 | OCR như mục 10, exact content + quarantine |
| EXP-09 | RAG ablation với downstream semantic evidence/answer/yield như mục 6 |
| EXP-11 | Sau sửa wire protocol, Gemma 3 4B vs Llama 3.2 3B hoặc model khác họ Generator khả thi; cùng fixed 14 drafts + evidence, rubric, prompt policy, blind input; mở rộng representative 7 dạng/VI/EN. Rerun 44 draft nếu có thể, so trước/sau protocol cùng model để tách lỗi implementation. Không ép tải model lớn vượt disk/RAM. |
| EXP-12 | Dedup như mục 7 |
| EXP-13 | Single-pass đối chứng, independent multistage, grouped QQAF (thử group size hợp lý); dùng cùng drafts/evidence/settings và cùng output contract mới; đo complete results, citations, accuracy nếu có labels, abstain/error/latency/resource; official luôn independent và fail-closed |
| EXP-14 | Stage-based sequential vs bounded residency/batching khả thi; full Docker, đo host/WSL/container/GPU RAM, load/unload, TTFT/TPS, end-to-end, verified/hour, retries, OOM/restarts, ổn định dài hơn. Không thử đồng cư trú hai LLM nếu memory budget cho thấy infeasible. |

Pre-register hypotheses, dataset, splits, metrics, candidate feasibility, repetitions, criteria cho lựa chọn. So cùng input/token budget, model digests, quantization, seed nếu hỗ trợ, context/temperature; record warm/cold, run times, raw outputs/errors, exact denominators, CIs phù hợp. Giữ held-out untouched; calibration và test tách theo source. Không chọn theo AI_VERIFIED rate đơn thuần. Ưu tiên correctness/evidence, critical recall, FAR, FRR và coverage; kỹ thuật completion, latency, tài nguyên là chỉ số riêng. Không có human gold thì chỉ kết luận kỹ thuật có điều kiện; không chọn model vì tự chấm điểm cao.

Nếu structured output vẫn lỗi hoặc kiểm định không đầy đủ, thử giảm nhóm, token budget, per-claim evidence, constrained decoding và bounded retry; so model ứng viên có card/license/digest verified. Giữ Generator Qwen nếu phù hợp, chỉ thay Evaluator khi đối chứng tốt hơn; official Model B khác họ/checkpoint với A. Không dùng cùng model cho hai vai trò chính thức. Ghi ADR, config, model-init, prompt adapter, active call graph, tests; chỉ giữ winner khi đã nghiệm thu. Nếu chưa có winner rõ ràng, giữ baseline tạm và ghi FAIL/PROVISIONAL, không nói đã tối ưu.

Sau smoke từng bước, chạy cohort ≥50 lượt sinh thật (7 dạng, VI/EN, đa tài liệu, có positive/negative, không chỉ một corpus nếu có nguồn phù hợp). Đánh giá **tất cả** DRAFT hợp lệ; nếu bị giới hạn tài nguyên thì dùng subset predeclared, báo số còn lại và blocker, không chọn mẫu theo điểm. Báo requested/valid/error/duplicate/evaluated/complete/AI_VERIFIED/refined/approved riêng, per-type/per-language. Mục tiêu engineering: mỗi dạng có ít nhất một đường đi thật từ sinh đến AI_VERIFIED và test lecturer COMPLETE → bank → exam → export, không giả model output hoặc manual bypass. Một câu mỗi dạng không đủ chứng minh chất lượng khoa học. Không hạ rubric nếu 0 PASS; điều tra typed inputs, evidence, solver, prompt, model và report nguyên nhân. Không retry vô hạn đến khi may mắn PASS.

## 12. P1 — Resource, telemetry, release pinning và stability

Cấu hình Demo i7-12700H, 15.8 GiB RAM, RTX3060 Laptop 6GiB VRAM, Windows/WSL2/Docker. Peak 15.41 GiB từng ghi nhận; không gọi đó là OOM khi thiếu log. Giữ một model LLM trên GPU, CPU retrieval/OCR; giới hạn concurrency, batch, context/KV, CPU threads, connection pool; lazy load/unload heavyweight CPU models nếu có lợi. Dùng persistent queue thay HTTP wait; bounded retries/timeouts, circuit breaker/backpressure thích hợp. Không kill process ngoài project hoặc reset Docker/WSL toàn máy. Trước benchmark kiểm tra disk space, host available RAM và GPU, lấy mẫu xuyên suốt từng stage. Ưu tiên host còn khoảng 2 GiB available khi workload điển hình nếu khả thi; không giả SLA nếu không đạt; không ép OOM. Không chạy model production trên laptop.

Hoàn thiện Structlog + OpenTelemetry trace correlation request/job/version/eval/model/worker, trace span durations/status, resource metrics, log redaction và retention. Collector nhẹ hoặc research/test profile có bằng chứng nhận trace thật; không thêm monitoring stack nặng vào demo mặc định. Không log raw private docs, exam keys, tokens, secrets. Pin base images/model digests và dependency locks thực tế; xác minh compatibility/security; không floating tag; actual runtime inventory, release hash và image labels version đúng, không đánh dấu T51 FAIL chỉ vì production chưa cấp nếu Demo pinning đạt, phân tách scope bằng evidence. Không sửa gate gốc để che thiếu.

Giữ Docker Compose hiện tại, qbankctu project, container names QBankCTU-* và component labels QBankCTU:*. Core runtime tất cả trong Docker, no host Python/Ollama/Node dependency. Worker health + DB clock lease/fencing, atomic writes/idempotency, retry/dead-letter/cancellation/outbox. Chạy lại expiry/renewal/crash-before-after-commit/reclaim/concurrent-review/revoke, không stale side effects. Test restart/recreate giữ volume, compare DB hashes (bao phủ bảng liên quan và CAS, nói rõ phạm vi). Locust tách HTTP throughput/status polling vs AI jobs; nhiều test identities, queue contention, SSE; không coi p95 HTTP là inference latency. Ghi observation window, resource peaks và sampling coverage.

## 13. P1 — Exam export và hoàn thiện nghiệp vụ

Giữ ReportLab/python-docx và immutable per-variant snapshots. Tạo đề mới chỉ từ COMPLETE active, exact current/approved version và valid current QQAF/evidence/review. Kiểm tra export thực sự của câu vừa sinh/duyệt thay vì chỉ tải đề demo cũ. PDF/DOCX file mở được, Unicode VI, stimulus/options/tables/formulas/figures khi supported, không lộ key trong đề sinh viên; answer key riêng đúng role, scoring và shuffle mapping từng variant, download integrity/auth. Không mutate version đã dùng hoặc snapshot cũ.

Moodle XML/GIFT giữ fail-closed 422 khi scoring/interaction không tương đương (ALL_OR_NOTHING, gap_match, normalization, units, reuse, Ordering hoặc constraints không support). Kiểm thử import + grading round-trip trên Moodle isolated với version xác minh, nếu tài nguyên cho phép; có fixture mọi response subset/variant, expected score và actual score. Không cài plugin/đổi semantics để fake compatibility. Nếu chưa chạy được LMS thật, báo compatible-by-spec/roundtrip BLOCKED, không PASS toàn bộ. Sau khi lưu evidence, cleanup Moodle test instance nếu chỉ dành thử nghiệm và thuộc project. Không xóa Moodle đang dùng ngoài scope. Rà soát feature parity của toàn bộ nghiệp vụ cũ còn trong scope, không giảm chức năng vì UI restoration.

## 14. Scientific targets và release gates — không giả nghiệm thu

Giữ targets Final Baseline: answer accuracy/groundedness/uniqueness ≥98%, distractor validity ≥95%, critical recall ≥95%, FAR ≤2%, FRR ≤10%, semantic duplicate rate ≤2%, CLO ≥90%, Bloom ≥85%, blueprint ≥95% feasible, evidence resolution ≥99%, accepted language/schema 100%, workflow/version/access control mandatory suite 100%, 0 OOM/restart loop/unauthorized access/lost or duplicate committed effects trong workload đã định. Không sửa targets hoặc mẫu số để đẹp báo cáo. Với positive=defective, FAR=FN/(TP+FN), FRR=FP/(FP+TN); accepted-set defect rate riêng FN/(TN+FN), tách UNKNOWN/abstain/technical error và coverage; không loại khỏi denominator âm thầm. Báo CIs và giới hạn. Giữ 500 candidate dataset, 250 good/250 defective theo strata baseline, hai giảng viên độc lập blind AI scores, adjudication, calibration/held-out tách theo source, Cohen kappa ≥0.80. Không tạo human labels; chuẩn bị annotation tool/templates, không đánh dấu RESEARCH_VALIDATED nếu chưa có nhãn. Giữ E01–E08 nhóm nghiên cứu gốc, phân biệt EXP engineering và human validation.

| Gate | Điều kiện nghiệm thu |
|---|---|
| IMPLEMENTATION_COMPLETE | Tất cả capability bắt buộc, QQAF 71, BR32, 6 EXP còn thiếu được xử lý/đạt theo yêu cầu kỹ thuật, UI parity, không lỗi P0; status riêng nếu mục đích nghiên cứu chưa đủ chuyên gia |
| INTEGRATION_COMPLETE | Luồng thật đủ 7 dạng, source → DRAFT → AI_VERIFIED → test lecturer → COMPLETE → bank → exam/export, không bypass; permission, persistence, recovery và browser/API E2E |
| DOCKER_READY | Required services healthy, init exit 0, build/restart ổn định, real models, DB/volumes, tests sau cleanup, không OOM/restart loop trong workload |
| DEMO_READY | Ba gate kỹ thuật đạt, UI giống cũ, demo chức năng đầy đủ trên hardware hiện tại, không P0; ghi giới hạn, không dùng như chứng nhận thi thật |
| RESEARCH_VALIDATED | Có expert labels và thực nghiệm held-out đạt mục tiêu; chưa đủ thì BLOCKED |
| PRODUCTION_READY | Có hạ tầng được cấp phép, IdP thật, vLLM/S3/TLS, backup/restore/capacity/SLO/security/pentest và policy đã nghiệm thu; không cần mua server trong nhiệm vụ này |

Các trạng thái được ghi độc lập. Điều kiện từ Master V3.1 vẫn áp dụng nếu chặt hơn. Mục tiêu tất cả phần kỹ thuật xanh thật, không gộp điểm trung bình, không ép research/production xanh. Không đánh đồng DECISION_VERIFIED, unit/mock, synthetic, live component, live integrated, professional validation. Mỗi FAIL/BLOCKED nêu nguyên nhân, bằng chứng, phần Agent đã làm, bước thực hiện còn lại và owner dependency nếu có.

## 15. Execution order — sửa, test, đo, dọn và kiểm thử lại

1. Inventory, snapshot/backup, đọc baseline; xác định old UI reference và dựng visual evidence trước khi chỉnh. Giữ dữ liệu/repo của chủ dự án. Tạo traceability 52 T, 32 BR, 71 QQAF, 15 EXP và UI routes, nêu những phần đã đạt cần regression.
2. Sửa evaluator wire protocol, chạy unit + integration regression; thử fixed-draft smoke Gemma, chứng minh không còn verdict/score mismatch do protocol. Không chạy hàng chục lượt inference trước smoke.
3. Sửa BR-016/017/019/030, typed blind solver, evidence, refinement, versioning, OCR, math, pedagogy và source scope. Chạy P0/security/fault tests trước mở rộng benchmark. Giữ worker/export fixes trước đây.
4. Khôi phục UI gốc toàn bộ app theo mục 3, gắn V3 API/role/feature. Có thể làm song song phần độc lập nếu an toàn; không phát sinh hai app runtime. Chụp visual regression, test accessibility/route parity.
5. Thực hiện 6 EXP còn FAIL với control/held-out, chọn winner có chứng cứ, integrate active runtime. Chạy 7-type E2E, live cohort, human-review test, exam/export, resource/telemetry/Locust, security/restart. Giữ raw evidence, không mock official flow. Sửa các lỗi phát sinh, chạy lại đúng tests bị ảnh hưởng; vòng lặp hữu hạn, không tiêu tốn vô hạn hoặc lặp model để chọn kết quả may mắn. Nếu blocker thật, báo rõ.
6. Lưu reproducibility trước cleanup: input datasets đủ quyền, configs/digests, scripts, raw outputs đã sanitize, metrics, logs cần thiết, visual evidence, ADR, exact commands, backup/restore evidence. Giữ lịch sử failure để audit. Xác minh model/image/data không còn reference trước xóa.
7. Cleanup winner-only: xóa model Ollama đối chứng không chọn thuộc project, cache checkpoint đối chứng, DB/schema/dataset tạm, benchmark containers/images/volumes/networks chỉ của thí nghiệm, source/files tạm hoặc duplicate, dependencies không consumer. Giữ Qwen + Evaluator winner, BGE/reranker/OCR active, CAS/PG/auth/model volumes official, backup/legacy data chưa được phép xóa. Không `docker system prune -a --volumes`, không `down -v` stack chính, không xóa shared HF cache/model digest đang dùng dự án khác. Không xóa reference UI/ảnh trước khi đủ evidence; giữ bản tham chiếu tối thiểu có giá trị nghiên cứu hoặc Git hash có thể truy xuất. Không giữ frontend legacy song song trong active tree. Log resource/path/owner/size/reason/reference check/action/before-after. Chỉ xóa thứ xác minh thuộc thử nghiệm và tái lập được. Không giả clean nếu còn tài nguyên chưa xác định.
8. Chuẩn hóa repository. Cập nhật `PROJECT_FILE_MANIFEST.md` ở root cùng cấp backend/frontend (đường dẫn thực, mục đích, consumer/lý do giữ, historical/reference/runtime distinction). Liệt kê file bảo trì từng đường dẫn; generated directories/models/volumes nhóm riêng. Không tạo folder rỗng hoặc giữ bản code copy thừa. Nếu docs/v3 đang bị .gitignore, kiểm tra và đề xuất/điều chỉnh rule tối thiểu để docs chính thức có thể version-control, không unignore secrets/raw private data/backup lớn, không tự commit.
9. Sau cleanup: build/pull theo pin, compose config, up/recreate, health, worker recovery, test suites, visual regression, live inference smoke + ít nhất luồng representative end-to-end (không claim 7/7 sau cleanup nếu chưa chạy đủ); hash dữ liệu/CAS, check active code/image/model matches final snapshot. Trả stack về demo mặc định localhost:8080 hoặc port hiện tại đã xác minh. Không để comparator services chạy. Chốt release gates dựa trên kết quả cuối, báo blocker thật.

## 16. Báo cáo cuối cùng — đúng 20 file tại docs/v3/review-package/

Toàn bộ tài liệu cập nhật tại `docs/v3/`. Duy nhất một bộ review package hiện hành gồm đúng 20 file tên sau (19 Markdown + 1 JSON); không thêm file 21, không giữ review package song song ở root. Các ảnh/tệp evidence, ADR, script/docs chi tiết nằm thư mục con thích hợp ngoài review-package, link tương đối đúng. Root manifest vẫn ở root; nhúng nội dung và SHA trong file 18 để kiểm toán từ 20 file. Không xuất credentials/secret/private exam data hoặc dữ liệu trái quyền.

```text
docs/v3/review-package/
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

- 01/02/03/04: current vs baseline, bảng đủ T01–52 và BR-001–032, 15 EXP, six gates, từng hạng mục thiếu, UI parity mapping summary và decisions. Ghi code path/test/raw ID, status và reason; không chỉ trích chính báo cáo. 
- 05/06/07: actual diagrams/ERD từ DDL/FK, migration, OpenAPI thật `/api/v3/*`, authorization, active call graph, lifecycle. Không copy V2 làm ACTUAL. 
- 08/09/10/11: source/OCR/knowledge coverage, RAG/evidence, 7 type schemas, prompt, generator/dedup, typed response/scoring, UI feature mapping, actual examples cả đạt và lỗi.
- 12/13/20: 71 ID/names/severity/applicability đúng V1.1, group weights/gate formula, old vs new wire protocol, exact mapping and regression tests, source evidence requirements, raw/normalized results, failure breakdown, immutable refinement/review, full critical functions không cắt đoạn che logic. So baseline độc lập, không fake 0 mismatch. 
- 14: academic mapping, phân biệt verified source/abstract/adapted/internal policy, không bịa expert labels hoặc citations; research limits.
- 15/16/17: tests thật, UI accessibility/visual evidence (ảnh reference/after/diff chọn lọc, lưu file ngoài package, hash/path và metrics trong JSON), org-scope matrix, EXP protocol/splits/denominators, raw inference/semantic/QQAF, 44 draft replay và cohort mới tách riêng, resource sampling, export roundtrip. JSON có snapshot, exact configs/hashes, actual commands/results, no secrets. Không dump log khổng lồ trùng lặp; giữ raw cần thiết để kiểm chứng, không làm mất mẫu thất bại. 
- 18: manifest đầy đủ, paths + hashes của active source, untruncated critical code/configs/tests (evaluator/grounding/dedup/auth/worker/exports/UI), old UI reference commit/assets/CSS source locators, current screenshots/visual tests và cleanup evidence. Không đưa secret.
- 19: live Docker status/restart counts, build pinning, actual model digests, post-cleanup full pipeline, HTTP/browser/worker/DB/CAS evidence, 7 types outcomes, separate test lecturer and expert, UI parity matrix status, resource and blockers.

Đồng nhất snapshot UTC, git base/diff/source hashes, rubric hash, model digests, report metrics, evidence IDs và links. Ghi scope và thời điểm cho số liệu trước/sau. Không sửa lịch sử để có kết quả tốt. Kiểm tra đúng 20 file, JSON parse, links tồn tại trong repo, source hashes, no stale claims. Nếu ảnh không thể nhúng trong MD, giữ ảnh thật tại docs/v3/13-testing/ui-parity/ và link/hash; có thể bổ sung contact sheet/screenshot representative bên ngoài 20 file để owner kiểm tra, không bắt user gửi file 21 của package.

## 17. Final handoff

Báo kết quả theo bảng: Frozen stack có bị đổi không, lý do/ADR nếu component được thay; QQAF V1.1 match 71/71; BR32 và 6 EXP còn thiếu; trước/sau 38/44 verdict-score failure và complete evaluation/yield; 7 types thực sự qua gate; source correctness, dedup, org authorization, OCR, export, resource peak; **số màn hình UI gốc tìm thấy/đã phục hồi/chưa có reference/còn khác biệt**, link ảnh trước-sau, accessibility và functional test; Docker status, worker restart, data integrity; winner-only cleanup và manifest; 6 gate cuối cùng và blocker thật sự cần owner. Chỉ ghi PASS khi có bằng chứng. Không dùng điểm tổng để che lỗi nghiêm trọng. Không yêu cầu chủ dự án làm các việc Agent có thể tự thực hiện an toàn.

**Bắt đầu triển khai ngay.** Không chỉ tạo kế hoạch hoặc tài liệu. Không thay diện mạo ứng dụng vì thay code/framework. Khôi phục giao diện gốc, giữ kiến trúc V3.1, sửa những lỗi thực thi còn lại, thực nghiệm đúng phạm vi, dọn tài nguyên thừa, nghiệm thu lại sau cleanup và xuất 20 báo cáo chính thức.
