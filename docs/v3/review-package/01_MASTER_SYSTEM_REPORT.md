# 01 MASTER SYSTEM REPORT

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

## Lượt bổ sung sau khắc phục

Đợt recovery-db ngày 18/12 theo UTC bị ngắt sau khi đã lưu v1 và tạo bản sửa. Khi Docker hoạt động lại, job_c9fd8bbcf702 được lấy lại với fencing_token 2. Một câu, hai phiên bản, ba lần giải mù, hai báo cáo. Bản sửa có nội dung tiếng Anh nhưng metadata vi. Đã khóa ngôn ngữ, phạm vi nguồn, trọng số và các trường phê duyệt tại adapter, tính số vòng sửa theo chuỗi cha. Chưa xác định nguyên nhân dừng Docker.

Đợt final-db khởi tạo lại từ bản sao lưu, cùng tài liệu thử và TYPE-02 tiếng Anh. Có 1 câu, 1 phiên bản, 1 báo cáo. Trình duyệt chạy lại qua luồng xác thực, tải tệp, sinh và chấm, SSE, xem 71 ID, tải đề có sẵn, OCR hỗn hợp, kiểm tra bảo mật và Locust. Lượt tải riêng của TYPE-02 có 1036 yêu cầu, 0 lỗi, p95 48 ms, p99 2000 ms. Không gộp với đợt 1.060 yêu cầu hay cohort 56. Tên file final chỉ lần xác nhận sau sửa, không thay kết quả trước sửa.
| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-02 | en | qv_a45034d207e3 | AI_GENERATED | AI_FAILED | 78.11 | CONTRADICTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['A', 'C'] != generator key ['A', 'C', 'D']. Generator key preserved; flagged for verification/revision.", 'EVIDENCE_CONTRADICTED', "CRITICAL_FAILURES: ['A02', 'A05', 'B02', 'D07', 'E02']", "MAJOR_FAILURES: ['C06', 'E03', 'E04', 'E05', 'E06', 'E07', 'E09']"] |


Bản sát cuối nhận 87,88 nhưng còn lỗi. Bản chạy trên DB được khôi phục sau sửa có một phiên bản TYPE-02 bằng tiếng Anh, đạt 78,11 và bị chặn AI_FAILED. Blind Solver chọn A, C trong khi khóa có A, C, D. Không có sửa tự động cho lỗi này. Việc bảo toàn metadata khi có sửa được xác nhận bằng test hồi quy. Đợt release-db bên dưới kiểm tra thêm các vòng sửa thực tế.

## Lượt mới nhất với cả bảy dạng

Playwright chạy trên bản sao demo tách biệt với Ollama thật. Job job_af69c04a1cf3 tạo 7/7 bản nháp. Bộ release-db có 11 phiên bản, 11 lần giải mù, 11 báo cáo, 781 dòng tiêu chí. Mỗi báo cáo có đủ mã, kết quả UNKNOWN vẫn chặn kiểm định. Phân bố quyết định là 6 EVALUATION_INCOMPLETE, 4 NEEDS_REVISION, 1 AI_FAILED. Không câu nào qua AI_VERIFIED. Các file đề tải trong thử nghiệm thuộc đề demo đã có.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_2fd531387c4f | AI_GENERATED | NEEDS_REVISION | 86.37 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']"] |
| TYPE-03 | vi | qv_ef055a183ea5 | REFINED | NEEDS_REVISION | 86.07 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']"] |
| TYPE-03 | vi | qv_20f53c6994e3 | REFINED | EVALUATION_INCOMPLETE | None | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']", "EVALUATION_INCOMPLETE: ['A10']"] |
| TYPE-04 | vi | qv_508ec712ecba | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved 'Kiểm chứng suy diễn ngữ nghĩa' != generator key ['Kiểm định độc lập', 'Bước 2']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C02', 'E10']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-05 | vi | qv_588b50f07df1 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved {'L1': 'R1', 'L2': 'R2', 'L3': 'R3'} != generator key {'L1': 'R3', 'L2': 'R4', 'L3': 'R1'}. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E06', 'E07', 'F04']", "EVALUATION_INCOMPLETE: ['E03']"] |
| TYPE-07 | vi | qv_5561caab3b05 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ['UNINTENDED_CORRECT_DISTRACTORS', "CRITICAL_FAILURES: ['A03', 'D07']", "MAJOR_FAILURES: ['C06', 'E09']", "EVALUATION_INCOMPLETE: ['UNPROVEN_CLAIM:claim_scen_A', 'UNPROVEN_CLAIM:claim_scen_C', 'UNPROVEN_CLAIM:claim_scen_D']"] |
| TYPE-06 | vi | qv_9e16c00663ea | AI_GENERATED | NEEDS_REVISION | 90.61 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-06 | vi | qv_5fd7ee6321a9 | REFINED | NEEDS_REVISION | 90.61 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-06 | vi | qv_59571989a199 | REFINED | AI_FAILED | 91.25 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-01 | vi | qv_8125cbfaec6f | AI_GENERATED | EVALUATION_INCOMPLETE | None | INSUFFICIENT_EVIDENCE | ["MAJOR_FAILURES: ['D06', 'E08', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B02', 'D15', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-02 | vi | qv_2621aeacaf82 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['B'] != generator key ['B', 'D']. Generator key preserved; flagged for verification/revision.", 'UNINTENDED_CORRECT_DISTRACTORS', "CRITICAL_FAILURES: ['A02', 'A03']", "MAJOR_FAILURES: ['D08', 'D09', 'E10']", "EVALUATION_INCOMPLETE: ['D15', 'UNPROVEN_CLAIM:claim_opt_A', 'UNPROVEN_CLAIM:claim_opt_C']"] |


### Hiệu quả tự sửa

| Dạng | Vòng | SHA đổi | Thời gian giữa báo cáo (giây) | Trước | Sau | Quyết định sau |
| --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | 1 | False | 63.46 | 86.37 | 86.07 | NEEDS_REVISION |
| TYPE-03 | 2 | False | 61.89 | 86.07 | None | EVALUATION_INCOMPLETE |
| TYPE-06 | 1 | True | 67.01 | 90.61 | 90.61 | NEEDS_REVISION |
| TYPE-06 | 2 | True | 68.94 | 90.61 | 91.25 | AI_FAILED |


Có 0/4 lần chuyển thành AI_VERIFIED. Thời gian tính cả sửa, đổi model và chấm lại. Chưa đo điện năng hay chi phí tiền tệ. TYPE-06 đạt 91,25 ở vòng cuối nhưng bất đồng đáp án vẫn chặn. Hai lượt TYPE-03 lặp nội dung cũ. Bản sửa sau lượt này dừng nếu hồi đáp chỉ đổi metadata, kèm trích đoạn nguồn vào yêu cầu sửa. Kiểm thử hồi quy xác nhận nhánh dừng. Lần kiểm tra lại dưới đây đã có đủ hai vòng sửa trước đó, chưa đo lại hiệu quả sửa trên một cohort mới.

### Kiểm tra lại TYPE-03 sau sửa

postfix-db chứa cả đợt trước. Chỉ tính báo cáo mới theo ID. D01 có kết quả PASS từ stage1_deterministic. Đây là kiểm tra cấu trúc có hai khả năng trả lời. Quyết định toàn câu vẫn phụ thuộc vào giải mù, bằng chứng và các tiêu chí còn lại.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_20f53c6994e3 | REFINED | AI_FAILED | 89.84 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E04', 'F05']"] |


### Kiểm tra quy tắc thứ tự và câu phủ định

Trong release-db, lý do của C06 đôi khi ghi nhận câu khẳng định nhưng lại kết luận FAIL. D15 có trường hợp UNKNOWN khi model không tìm thấy thứ tự tự nhiên. Lượt order-db trên TYPE-01 đưa điều kiện đạt và không đạt có sẵn trong catalog cho model. Với dãy số thuần, backend xác minh dãy tăng hoặc giảm và khóa trộn. Các thang đo không rõ vẫn phải kiểm tra ngữ nghĩa. Không đổi điều kiện, trọng số hay ngưỡng. Năm ca hồi quy tách riêng bao gồm hai chiều, sai thứ tự, thiếu khóa trộn và lựa chọn phi số.

| ID | Tiêu chí | Bước | Kết quả | Lý do |
| --- | --- | --- | --- | --- |
| eval_b9494c38881a45daaba7f5ecda8bfde8 | C06 | stage5_llm_batch_3 | PASS | The question clearly states the problem and requires identifying a solution, avoiding unnecessary negation. |
| eval_b9494c38881a45daaba7f5ecda8bfde8 | D15 | stage5_llm_batch_4 | UNKNOWN | The question does not involve numerical values or ordered sequences that would necessitate evaluation based on ordinal score. |


| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-01 | vi | qv_8125cbfaec6f | AI_GENERATED | EVALUATION_INCOMPLETE | None | INSUFFICIENT_EVIDENCE | ["MAJOR_FAILURES: ['D06', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B02', 'D15', 'E03', 'SEMANTIC_PROOF']"] |


### Trình duyệt, bảo mật, tải và khởi động lại

Playwright đã chạy luồng giảng viên và 8 thao tác quản trị với dữ liệu tổng hợp. Admin tạo bộ môn, chương trình, PLO, học phần, CLO và phân công. Form chặn khoảng Bloom sai. API từ chối hạ vai trò và gỡ người phụ trách cuối với 409, từ chối Admin nhận duyệt với 403. Lần thử đầu dừng ở bộ chọn nhãn và lần tiếp theo vướng nút chưa sẵn sàng. Kịch bản đã sửa cách tìm hộp chọn theo vai trò và đợi nút khả dụng trước khi kiểm tra bàn phím. Có 15 ca âm OIDC và HTTP. So khớp OCR nguyên văn trên mẫu PDF có cả trang chữ và ảnh cho kết quả True.

Locust 12 người dùng mô phỏng chung tài khoản trong 30 giây. Có 1030 yêu cầu, 0 lỗi, p95 73 ms, p99 2100 ms. Trong 115 mẫu của lượt này, đỉnh RAM máy 16073240 KiB, WSL 8114163712 byte, GPU 4692 MiB. Các đỉnh riêng không cộng dồn. Khoảng lấy mẫu có thể bỏ qua đỉnh tức thời.

Sau khi khởi động lại PostgreSQL, backend và worker, dữ liệu định danh 17 bảng khớp với mốc trước. Tất cả 15 tham chiếu CAS có hash khớp. Lần đối soát tiếp theo sau khi Docker khởi động lại cũng giữ nguyên hash. Các mốc db-release và cas-isolated-release tách riêng khỏi demo gốc.


## Nghiệm thu sau sửa luồng tạo đề

Ca test_db_gate_claim_concurrency_review_and_revocation chạy trong PostgreSQL riêng với báo cáo và thao tác phê duyệt do test kiểm soát. Hai yêu cầu nhận duyệt cạnh tranh trả 200 và 409, checklist thiếu bị từ chối. Dữ liệu mất báo cáo nguồn, mất lời giải mù hoặc mất ma trận tiêu chí đều bị chặn. Bước tạo đề dùng bằng chứng và 71 kết quả đã lưu. Không suy ra SOLVED hay SUPPORTED từ trường trống.

BR-023 và BR-025 được kiểm tra bằng một snapshot và hai mã 101, 102. FK fk_v3_exam_item_qv_composite có tác vụ RESTRICT đã được PostgreSQL xác thực. Lệnh xóa phiên bản bị từ chối với SQLSTATE 23503. Sau thu hồi nguồn, bản ghi biến mất khỏi ngân hàng đủ điều kiện, tạo đề mới trả 409 và snapshot cũ không đổi. Phạm vi này là kiểm thử chức năng, không có giảng viên chấm dữ liệu thật.

Lượt accept-db chạy qua trình duyệt trên bản phục hồi riêng sau sửa chấm D15 và tạo đề. Có 1 câu, 1 lượt giải mù và 1 báo cáo thật. Hệ thống không cấp quyết định duyệt của con người cho các câu này. Ở TYPE-02, lời giải thích của E03 nói về độ khó trung bình nhưng chưa xác nhận đúng cấp Bloom. D07 và E02 có lỗi CRITICAL. Bản ghi giữ EVALUATION_INCOMPLETE và không có điểm công bố.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-02 | en | qv_0990b258c6ad | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["CRITICAL_FAILURES: ['D07', 'E02']", "MAJOR_FAILURES: ['C06', 'D04', 'D14', 'E09']", "EVALUATION_INCOMPLETE: ['E03']"] |


Có 15 ca âm kiểm soát truy cập và giao thức, OCR trùng nguyên văn mẫu kiểm tra là True. Locust 12 người dùng trong 30 giây ghi 1042 yêu cầu, 0 lỗi, p95 47 ms và p99 2000 ms. So khớp độc lập trước và sau restart trên 17 bảng và 15 tham chiếu lưu trữ. Xem db-accept-before, db-accept-after và cas-isolated-accept trong file 17.


| Kết luận | Số gate |
| --- | --- |
| FAIL | 3 |
| PASS | 1 |
| BLOCKED | 2 |


| Gate | Trạng thái | Căn cứ |
| --- | --- | --- |
| IMPLEMENTATION_COMPLETE | FAIL | EXP-03/09/11/12/13/14 và kiểm định nội dung chưa đạt. Xem 02, 16. |
| INTEGRATION_COMPLETE | FAIL | live-db có 7 dạng, 0 AI_VERIFIED. Thiếu đường đi từ chính các câu mới tới phê duyệt và đề. |
| DOCKER_READY | PASS | inventory, active-code, db-after, cas-after, pytest, live-db, smoke, ddl-check. Phạm vi demo cục bộ tại thời điểm tạo lại. |
| DEMO_READY | FAIL | Hai gate đầu chưa đạt. Chưa đủ căn cứ dùng cho thi thật. |
| RESEARCH_VALIDATED | BLOCKED | Thiếu hai giảng viên độc lập, đối soát nhãn và kiểm định giữ lại theo tài liệu. |
| PRODUCTION_READY | BLOCKED | Thiếu hạ tầng được duyệt, IdP, TLS, S3, vLLM, HA, SLO, kiểm thử tải và bảo mật production. |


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


## Phần còn mở

Nhóm kỹ thuật cần khắc phục chất lượng của cả bảy dạng, trích dẫn và gộp nhầm, kiểm chứng đầy đủ OCR, phân quyền và tải. Đơn vị chuyên môn cần cung cấp giảng viên và dữ liệu nhãn độc lập. Đơn vị vận hành quyết định môi trường production và ký duyệt. Không cần chủ dự án xác nhận thay cho phép thử kỹ thuật.

[PROJECT_FILE_MANIFEST.md](../../../PROJECT_FILE_MANIFEST.md) · 712 đường dẫn duy nhất · SHA-256 f8d1f0fb2bd807c9b368465a1acd0e3052d43a89c59f575828978eb4c9d39dd4. File 18 nhúng toàn bộ danh mục. Không có commit mới.

Danh mục chuẩn trích trực tiếp phần 03 bằng regex độc lập. Khớp theo thứ tự ID, tên nguyên văn và severity. Kết quả 71 dòng, 0 sai khác ba trường, 19 thay đổi severity so với V1.0. Không diễn giải thành xác nhận tương đương ngữ nghĩa, điều kiện áp dụng hoặc tính chính xác của 71 phán quyết. Cột nguồn DIRECTLY_SUPPORTED được xếp nhóm DIRECT theo khai báo, còn ADAPTED, PROJECT_SPECIFIC và EXPERIMENTAL tách riêng. Mức xác minh thực tế do sổ nguồn quyết định. Nguồn ngoài không quy định trọng số dự án.

Hash JSON chuẩn dùng UTF-8, sắp khóa, bỏ khoảng trắng phân cách. So sánh độc lập với module và kiểm tra bản đang hoạt động trong PostgreSQL. Ma trận CSV dùng cờ mặc định, điều kiện có thể thay đổi theo công thức, đơn vị, nguồn, CLO và tập so sánh. Mỗi ca bị chặn giữ lý do ở file 17.

| ID | Rủi ro và sửa đổi | Bằng chứng | Còn thiếu |
| --- | --- | --- | --- |
| P1 | Khóa học phần trước gỡ hoặc hạ vai trò phụ trách, kiểm tra active TEACHER. Form chương trình, PLO, CLO, phân công. | AdminAuditPage, CurriculumPanel, pytest competing_admin | Phạm vi thử ở một đơn vị, chưa có liên thông danh tính trường. |
| P0-A | Sai severity, thiếu Minor, sai thang, UNKNOWN. Catalog 1.1, kiểm tra tính đủ trước khi chấm. | phase_a, 20 | Chưa xác nhận giá trị sư phạm. |
| P0-A | Lộ key và dẫn sai nguồn. Tách DTO, lưu blind trước đối chiếu, bắt buộc câu trích có span. | P0A, live-db | Có ca mô hình thiếu hoặc sai trích dẫn. |
| P0-B | Worker hết lease. Đồng hồ DB, khóa bản ghi, fencing trước commit, hủy khi mất heartbeat. | QF01–08, expiry | Chưa thử HA đa máy. |
| P0-C | Mất điểm khi đổi dạng. Chặn tương tác không tương đương, kiểm tra tập đáp án, tách mã đề. | P0C, browser | Chưa import LMS thật. |
| P1 | Cách ly trang quét, tải bản gốc, xác minh và lưu bản mới. | mixed, ocr-log | Đã so sánh PaddleOCR trên mẫu nhân tạo. Cần tập thực nhiều môn. |
| P1 | Tái sử dụng token, quyền, replay sự kiện, lịch sử sau revision. | protocol, revision, recheck | Chưa có IdP trường và pentest. |
| P1 | Sai ngôn ngữ và trùng câu. Chặn sai ngôn ngữ rõ ràng, tách chuỗi trong ngoặc kép. | phase6, dedup | Heuristic không bảo đảm văn phong, FP và FN vẫn cao. |
| P1 | Sinh, chấm và sửa bảy dạng. | cohort, gemma3, llama, live-db | Chưa có chuỗi hoàn chỉnh đến ngân hàng cho từng dạng. |
