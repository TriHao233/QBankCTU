# 19 LIVE RUNTIME AND INTEGRATION VERIFICATION

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Ba manifest image nền tảng và ba cấu hình image của hai lần build khớp theo digest trong build-accept và build. Docker ghi ID danh sách manifest khác nhau sau khi build lại. Đối chiếu mã Python được nạp trong backend, worker và auth bằng active-code. Kiểm tra suy luận sau lần tạo lại cuối dùng câu thử FIFO. Worker trả vector 1024 chiều. Reranker thật xếp đoạn về queue trước stack. Mỗi LLM trả Queue và được xác nhận đã nhả VRAM qua /api/ps. Đây là kiểm tra đường gọi model. Đánh giá về chất lượng câu thi vẫn căn cứ cohort cùng các lần kiểm định thực tế.

~~~~json
{
  "utc": "2026-12-19T05:51:16.333927+00:00",
  "scope": "synthetic inference only",
  "bge": {
    "dim": 1024,
    "provider": "sentence_transformers:BAAI/bge-m3:cpu",
    "sha256": "0837aa655903af9d03076e5e18ea4430d70b7d3b09797decf9021eaac2716c47",
    "elapsed": 7.009354114000075
  },
  "reranker": {
    "ranking": [
      [
        0,
        0.17882966995239258
      ],
      [
        1,
        0.021714702248573303
      ]
    ],
    "provider": "cross_encoder:BAAI/bge-reranker-v2-m3:cpu",
    "elapsed": 5.640619532999949
  },
  "qwen3.5:4b": {
    "output": "Queue",
    "tokens": 2,
    "resident": [
      {
        "name": "qwen3.5:4b",
        "model": "qwen3.5:4b",
        "size": 3140495604,
        "digest": "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04",
        "details": {
          "parent_model": "",
          "format": "gguf",
          "family": "qwen35",
          "families": [
            "qwen35"
          ],
          "parameter_size": "4.2B",
          "quantization_level": "Q4_K_M"
        },
        "expires_at": "2026-12-19T05:53:26.935548334Z",
        "size_vram": 3140495604,
        "context_length": 4096,
        "runner": "llamacpp"
      }
    ],
    "verified_unload": true,
    "elapsed": 56.140089027000045
  },
  "gemma3:4b": {
    "output": "Queue\n",
    "tokens": 3,
    "resident": [
      {
        "name": "gemma3:4b",
        "model": "gemma3:4b",
        "size": 2882482994,
        "digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
        "details": {
          "parent_model": "",
          "format": "gguf",
          "family": "gemma3",
          "families": [
            "gemma3",
            "clip"
          ],
          "parameter_size": "3.9B",
          "quantization_level": "Q4_K_M"
        },
        "expires_at": "2026-12-19T05:53:42.977163885Z",
        "size_vram": 2882482994,
        "context_length": 4096,
        "runner": "llamacpp"
      }
    ],
    "verified_unload": true,
    "elapsed": 15.672413669000093
  }
}
~~~~

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

[PROJECT_FILE_MANIFEST.md](../../../PROJECT_FILE_MANIFEST.md) · 712 đường dẫn duy nhất · SHA-256 f8d1f0fb2bd807c9b368465a1acd0e3052d43a89c59f575828978eb4c9d39dd4. File 18 nhúng toàn bộ danh mục. Không có commit mới.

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


| Model | Digest | Byte | Định lượng |
| --- | --- | --- | --- |
| gemma3:4b | 68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7 | 3350272403 | Q4_K_M |
| qwen3.5:4b | d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04 | 3324173934 | Q4_K_M |


Migration 0003_qqaf_v11 giữ lịch sử 1.0, thêm hash và unique index cho rubric đang hoạt động. Trigger cấm UPDATE/DELETE trên bốn bảng lịch sử. Bản sao lưu trước nâng cấp đã phục hồi trong DB riêng. SHA tổng được tính trên từng hàng JSONB sắp theo ID ở 17 bảng, bao gồm khóa ngoại, báo cáo và snapshot. Không bao hàm mọi bảng xác thực. Restart PG, API và worker trên bộ thử giữ 19/19 blob. Recreate toàn stack giữ 10/10 blob demo. Không rollback bằng sửa lịch sử. Khi cần phục hồi, dừng ghi, khôi phục bản dump đã xác nhận cùng CAS vào môi trường tách biệt, đối chiếu hash rồi mới chuyển traffic.

DDL đã nạp trên DB tách biệt qbankctu_v31_ddl. PostgreSQL trả về 34 bảng v3_*, 64 FK và 6 trigger ứng dụng. Bộ đếm không bao gồm schema OIDC.

| Mốc | Alembic | Hàm băm dữ liệu 17 bảng theo ID |
| --- | --- | --- |
| db-accept-after | 0003_qqaf_v11 | c53b3a6a70f83aca9aa7f1f7d21dfd3465dec993808dd8e42a5a1541bb1d18bf |
| db-accept-before | 0003_qqaf_v11 | c53b3a6a70f83aca9aa7f1f7d21dfd3465dec993808dd8e42a5a1541bb1d18bf |
| db-accept-restore | 0002_v3_fencing_exports | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |
| db-after | 0003_qqaf_v11 | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |
| db-before | 0002_v3_fencing_exports | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |
| db-isolated-after | 0003_qqaf_v11 | ad2f4ce3605f80daa0883f1a79dc918d35a64a767fb2962a705c4ad98c2a20b0 |
| db-isolated-before | 0003_qqaf_v11 | ad2f4ce3605f80daa0883f1a79dc918d35a64a767fb2962a705c4ad98c2a20b0 |
| db-release-after | 0003_qqaf_v11 | c050477b6aac36a401913c8b9d8a8870955908914d16ae95dbf69b402f8a3828 |
| db-release-before | 0003_qqaf_v11 | c050477b6aac36a401913c8b9d8a8870955908914d16ae95dbf69b402f8a3828 |
| db-release-recovered | 0003_qqaf_v11 | c050477b6aac36a401913c8b9d8a8870955908914d16ae95dbf69b402f8a3828 |
| db-restore | 0003_qqaf_v11 | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |


Worker nhận job qua FOR UPDATE SKIP LOCKED. Hạn thuê theo đồng hồ PostgreSQL, mỗi lần nhận tăng fencing_token. Khi renewal thất bại, hủy hoặc mất quyền ghi, giao dịch hiệu ứng phải dừng. Không giữ giao dịch nghiệp vụ khi chờ suy luận. Các ca QF kiểm tra reclaim, hủy, thu hồi tài liệu, crash sau commit, tranh chấp, heartbeat và phát lại sự kiện. Kiểm tra trước commit không thay cho HA hay mô phỏng mất điện toàn máy.

| Công việc | Loại | Trạng thái | Lượt | Mã hàng rào |
| --- | --- | --- | --- | --- |
| job_c286310e4c30 | DOCUMENT_PROCESS | COMPLETED | 1 | 1 |
| job_1a6d394a3e4c | QUESTION_GENERATE | COMPLETED | 1 | 1 |
| job_948b1f11b7f9 | QUESTION_GENERATE | COMPLETED | 1 | 1 |
| job_e92d4b99af69 | QUESTION_REFINEMENT | COMPLETED | 1 | 1 |
| job_e61fa7c33622 | DOCUMENT_PROCESS | COMPLETED | 1 | 1 |
| job_5df0f02795d8 | DOCUMENT_PROCESS | COMPLETED | 1 | 1 |
| job_1048838a83b3 | DOCUMENT_PROCESS | COMPLETED | 1 | 1 |
| job_c31a8c7481db | DOCUMENT_PROCESS | COMPLETED | 1 | 1 |
| job_c03d8139ac40 | QUESTION_REFINEMENT | COMPLETED | 1 | 1 |


| Yêu cầu | Endpoint |
| --- | --- |
| GET | /api/v3/auth/me |
| GET | /api/v3/admin/system |
| GET | /api/v3/subjects |
| GET | /api/v3/jobs |
| GET | /api/v3/auth/me |
| GET | /api/v3/subjects |
| GET | /api/v3/documents |
| POST | /api/v3/documents |
| GET | /api/v3/documents |
| GET | /api/v3/jobs/job_37763a04c3f2/events |
| GET | /api/v3/documents |
| GET | /api/v3/knowledge/dver_e002677b94 |
| GET | /api/v3/auth/me |
| GET | /api/v3/subjects |
| GET | /api/v3/documents |
| POST | /api/v3/generation-plans |
| POST | /api/v3/generation-jobs |
| GET | /api/v3/jobs/job_af69c04a1cf3/events |
| GET | /api/v3/auth/me |
| GET | /api/v3/questions |
| GET | /api/v3/questions/q_62bb02197e |
| GET | /api/v3/auth/me |
| GET | /api/v3/subjects |
| GET | /api/v3/question-bank |
| GET | /api/v3/exams |
| POST | /api/v3/exams/exam_live_dba9fe/exports |
| GET | /api/v3/exams/exam_live_dba9fe/exports/exp_8ce17ac9a2/download |
| POST | /api/v3/exams/exam_live_dba9fe/exports |
| GET | /api/v3/exams/exam_live_dba9fe/exports/exp_e375dd618a/download |
| GET | /api/v3/auth/me |
| GET | /api/v3/subjects |
| GET | /api/v3/documents |
| POST | /api/v3/documents |
| GET | /api/v3/documents |
| GET | /api/v3/jobs/job_8508a14877ce/events |
| GET | /api/v3/documents |
| GET | /api/v3/auth/me |
| GET | /api/v3/subjects |
| GET | /api/v3/documents |
| GET | /api/v3/documents/dver_6f5fc38970/transcript |
| GET | /api/v3/documents/dver_6f5fc38970/download |
| POST | /api/v3/documents/dver_6f5fc38970/transcript |
| GET | /api/v3/documents |
| GET | /api/v3/jobs/job_a5be8ec0d488/events |
| GET | /api/v3/documents |


| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_22138803f95e | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['A10']", "MAJOR_FAILURES: ['E09']", "EVALUATION_INCOMPLETE: ['B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-04 | vi | qv_e5c2b83c8bee | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved 'Kiểm chứng suy diễn ngữ nghĩa' != generator key ['Bước 2', 'Kiểm định độc lập']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C02', 'E10']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-05 | vi | qv_8c7e99c5258f | AI_GENERATED | EVALUATION_ERROR | None | UNKNOWN | ['EVALUATION_ERROR: Semantic Evidence Verifier technical error (HTTPStatusError)', "BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved {'L1': 'R1', 'L2': 'R2', 'L3': 'R3'} != generator key {'L1': 'R2', 'L2': 'R3', 'L3': 'R1'}. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02', 'D03', 'G03']", "EVALUATION_INCOMPLETE: ['A01', 'A02', 'A03', 'A04', 'A05', 'A06', 'A08', 'A10', 'B01', 'B02', 'B03', 'B05', 'B06', 'B07', 'B08', 'C01', 'C03', 'C04', 'C06', 'C07', 'C09', 'C10', 'D04', 'D05', 'D06', 'D10', 'D14', 'E01', 'E02', 'E03', 'E04', 'E05', 'E06', 'E07', 'E08', 'E09', 'E10', 'F01', 'F02', 'F03', 'F04', 'F05', 'F06', 'F07', 'F08', 'F10', 'SEMANTIC_PROOF']"] |
| TYPE-07 | vi | qv_e9690d44b10a | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['D07']", "MAJOR_FAILURES: ['D06']", "EVALUATION_INCOMPLETE: ['A03', 'B01', 'B02', 'D15', 'SEMANTIC_PROOF']"] |
| TYPE-06 | vi | qv_ffbd7de7715d | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['E01', 'E02']", "MAJOR_FAILURES: ['E09', 'F04']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-01 | vi | qv_8a1de7351e9c | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["MAJOR_FAILURES: ['D06', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B01', 'B02', 'D15', 'SEMANTIC_PROOF']"] |
| TYPE-02 | en | qv_e21c610da2a1 | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['D07']", "MAJOR_FAILURES: ['C06', 'E09']", "EVALUATION_INCOMPLETE: ['A03', 'B01', 'B02', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-03 | vi | qv_9d0edc5a13e3 | HUMAN_EDITED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['D01']", "MAJOR_FAILURES: ['E09']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-03 | vi | qv_9d0edc5a13e3 | HUMAN_EDITED | NEEDS_REVISION | 87.74 | SUPPORTED | ["CRITICAL_FAILURES: ['D01']", "MAJOR_FAILURES: ['C06', 'E10', 'F04']"] |
| TYPE-03 | vi | qv_5622bc9f85f1 | REFINED | EVALUATION_INCOMPLETE | None | UNKNOWN | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06', 'E04', 'E05', 'E09']", "EVALUATION_INCOMPLETE: ['B01', 'B02', 'SEMANTIC_PROOF']"] |


| Hoạt động | Lệnh hoặc bằng chứng |
| --- | --- |
| Kiểm tra cấu hình | docker compose config -q |
| Sao lưu | pg_dump -Fc trước migration, kiểm tra SHA-256, phục hồi DB riêng bằng pg_restore --exit-on-error. |
| Dựng demo | docker compose build backend auth frontend và docker compose up -d --force-recreate. Chỉ chạy sau khi định danh đúng DB demo và backup. |
| Kiểm tra | docker compose ps -a, GET /health/ready tại backend, inventory_v31.py after, snapshot_v31.py after qbankctu. |
| Khôi phục | Giữ bản dump và bản sao CAS. So sánh hash trên bản phục hồi. Không chạy downgrade ghi đè hay xóa volume. |
| Production | Chưa triển khai. Phải có hạ tầng, IdP trường, TLS, backup, kiểm soát tải và phê duyệt. |


Các database qbankctu_v31_restore, qbankctu_v31_e2e, qbankctu_v31_test, qbankctu_v31_queue chỉ phục vụ thí nghiệm. DB e2e và test được dựng lại theo từng vòng. Kích thước trong cleanup là kích thước quan sát trước khi dọn từng đợt, không cộng dồn để suy ra byte vật lý. Đã dọn container PaddleOCR và DB đối chứng. Đã bỏ đúng tag Llama đối chứng và cache tải riêng của E5, sparse. Giữ nguyên Redis image có trước, cache dùng chung, hai model chính, dữ liệu demo và bản sao lưu. Không có số đo dung lượng Windows thu hồi. Không prune, không xóa nckh_*.

Chỉ dùng paired_v31.patch và cohort_prompt_v31.patch trên bản sao tạm của source khi tái lập đợt cũ. Vòng đầu có cách ràng buộc verdict và quote khác bản sửa cuối. Số liệu trước sửa không được dùng làm chứng nhận bản cuối.

~~~~json
{
  "comparator_files_bytes_sha256": {
    "sparse_linear.pt": [
      3516,
      "45c93804d2142b8f6d7ec6914ae23a1eee9c6a1d27d83d908a20d2afb3595ad9"
    ],
    "e5/config.json": [
      655,
      "69137736cab8b8903a07fe8afaafdda25aac55415a12a55d1bffa9f581abf959"
    ],
    "e5/model.safetensors": [
      470641600,
      "1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477"
    ],
    "e5/special_tokens_map.json": [
      167,
      "d05497f1da52c5e09554c0cd874037a083e1dc1b9cfd48034d1c717f1afc07a7"
    ],
    "e5/tokenizer.json": [
      17082730,
      "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
    ],
    "e5/tokenizer_config.json": [
      443,
      "a1d6bc8734a6f635dc158508bef000f8e2e5a759c7d92f984b2c86e5ff53425b"
    ]
  },
  "before_utc": "2026-12-18T08:55:12.249757+00:00",
  "removed_scratch": [
    "QBankCTU-v31redis",
    "qbankctu_v31_queue",
    "qbankctu_v31_celery"
  ],
  "redis_image_retained": "redis:7-alpine existed before the trial",
  "scratch_volume_kib": 27160,
  "redis_data_kib": 152,
  "exact_tag_removed": "llama3.2:3b-instruct-q4_K_M",
  "logical_ollama_bytes": 2019393189,
  "weights_logical_bytes": 487729111,
  "physical_windows_reclaimed": null,
  "removed_database_sizes": {
    "qbankctu_v31_e2e": 13956787,
    "qbankctu_v31_restore": 12695219,
    "qbankctu_v31_test": 11400883
  },
  "removed_volume_kib": {
    "qbankctu_v31_test_artifacts": 952
  },
  "remaining_project_dbs": [
    "qbankctu"
  ],
  "verified_default_active_rubric": "rubric-qqaf-v1.1.0",
  "backup_sha256": "d76e0f8bbb399177930b27fc8857490af1c7acb9d0d355b62d7598cf05786987",
  "final_test_cleanup": {
    "qbankctu_v31_e2e": 13047475,
    "qbankctu_v31_test": 11400883,
    "qbankctu_v31_ddl": "removed after DDL replay",
    "qbankctu_v31_test_artifacts": "removed",
    "isolated.yaml": "removed"
  },
  "verified_ollama_tags": [
    "gemma3:4b",
    "qwen3.5:4b"
  ],
  "paddle": {
    "container": "QBankCTU-v31-paddle",
    "image": "qbankctu/backend:3.0.0",
    "size_rw_bytes": 1021997056,
    "verified_absent": true,
    "installed_kib": 981760,
    "weights": "paddle.files",
    "reason": "unselected, vi CER, experimental dependencies only",
    "disk_before_bytes": {
      "C": 35863830528,
      "D": 22735331328
    }
  },
  "release_cleanup": {
    "utc": "2026-12-19T05:42:07.857163+00:00",
    "before_db_bytes": {
      "qbankctu_v31_e2e": 13768371,
      "qbankctu_v31_test": 11256335
    },
    "before_volume_kib": {
      "qbankctu_v31_test_artifacts": 848
    },
    "remaining_project_dbs": [
      "qbankctu"
    ],
    "removed": [
      "qbankctu_v31_e2e",
      "qbankctu_v31_test",
      "qbankctu_v31_test_artifacts",
      "isolated.yaml",
      "qbankctu_v31_ddl"
    ],
    "physical_reclaimed_bytes": null,
    "verified_ollama_tags": [
      "gemma3:4b",
      "qwen3.5:4b"
    ]
  },
  "accept_cleanup": {
    "utc": "2026-12-19T05:50:31.762599+00:00",
    "test_db_bytes_before": 13039283,
    "volume_kib_before": 848,
    "removed": [
      "qbankctu_v31_e2e",
      "qbankctu_v31_test_artifacts",
      "isolated.yaml"
    ],
    "physical_reclaimed_bytes": null
  }
}
~~~~



~~~~json
{
  "suite": "PLAYWRIGHT_ISOLATED_DEMO",
  "utc": "2026-12-18T18:40:26.993933+00:00",
  "passed": true,
  "steps": [
    {
      "step": "oidc_pkce_login_zero_ropc",
      "ok": true,
      "detail": {
        "url": "http://localhost:8080/",
        "email": "lead.cs@ctu.edu.vn",
        "login_page_has_zero_ropc_password_input": true,
        "login_heading_present": true
      }
    },
    {
      "step": "document_upload_sse_and_knowledge_map",
      "ok": true,
      "detail": {
        "upload": {
          "document_id": "doc_2176bbb9f8",
          "document_version_id": "dver_e002677b94",
          "sha256_hash": "504474d4cec9bb4081a9bd60f103b93f36da42a2a4fd21ae450f49f4aeb1a499",
          "job_id": "job_37763a04c3f2",
          "status_url": "/api/v3/jobs/job_37763a04c3f2",
          "events_url": "/api/v3/jobs/job_37763a04c3f2/events"
        },
        "replay_ids": [
          333,
          334,
          335,
          336,
          337,
          338
        ],
        "trace_id": "4f6c1d2a2d0a46e41afd1d60483142c1",
        "source_sha256": "504474d4cec9bb4081a9bd60f103b93f36da42a2a4fd21ae450f49f4aeb1a499"
      }
    },
    {
      "step": "enqueue_generation",
      "ok": true,
      "detail": {
        "job": {
          "job_id": "job_af69c04a1cf3",
          "status": "QUEUED",
          "status_url": "/api/v3/jobs/job_af69c04a1cf3",
          "events_url": "/api/v3/jobs/job_af69c04a1cf3/events"
        },
        "trace_id": "1eed8cdb346e288210de52f820ae9825"
      }
    },
    {
      "step": "generation_terminal",
      "ok": true,
      "detail": {
        "job_id": "job_af69c04a1cf3",
        "job_type": "QUESTION_GENERATE",
        "subject_id": "subj-ct177",
        "status": "COMPLETED",
        "attempt_count": 1,
        "max_attempts": 3,
        "fencing_token": 1,
        "result": {
          "plan_id": "plan_8c0f68c8c9",
          "outcomes": [
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 1,
              "question_type": "TYPE-03"
            },
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 2,
              "question_type": "TYPE-04"
            },
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 3,
              "question_type": "TYPE-05"
            },
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 4,
              "question_type": "TYPE-07"
            },
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 5,
              "question_type": "TYPE-06"
            },
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 6,
              "question_type": "TYPE-01"
            },
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 7,
              "question_type": "TYPE-02"
            }
          ],
          "evaluations": [
            {
              "decision": "EVALUATION_INCOMPLETE",
              "question_id": "q_06b236a1af",
              "weighted_score": null,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 2,
              "evaluation_run_id": "eval_d7d34240d1eb4777aa3e05814b0c66dd",
              "hard_gate_blockers": [
                "BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.",
                "CRITICAL_FAILURES: ['A02', 'D01']",
                "MAJOR_FAILURES: ['C06']",
                "EVALUATION_INCOMPLETE: ['A10']"
              ],
              "refinement_history": [
                {
                  "round": 1,
                  "actions": [
                    "CORRECT_ANSWER",
                    "REWRITE_STEM",
                    "REGENERATE_DISTRACTOR"
                  ],
                  "new_version_id": "qv_ef055a183ea5",
                  "new_content_sha256": "12def986cc5a2ce33e0cfc09f0c7698c7d4a8492d99986a8b819891b759b671c",
                  "new_version_number": 2,
                  "previous_version_id": "qv_2fd531387c4f"
                },
                {
                  "round": 2,
                  "actions": [
                    "CORRECT_ANSWER",
                    "REWRITE_STEM",
                    "REGENERATE_DISTRACTOR"
                  ],
                  "new_version_id": "qv_20f53c6994e3",
                  "new_content_sha256": "12def986cc5a2ce33e0cfc09f0c7698c7d4a8492d99986a8b819891b759b671c",
                  "new_version_number": 3,
                  "previous_version_id": "qv_ef055a183ea5"
                }
              ],
              "question_version_id": "qv_20f53c6994e3",
              "model_b_unloaded_verified": true
            },
            {
              "decision": "EVALUATION_INCOMPLETE",
              "question_id": "q_adf00dec9c",
              "weighted_score": null,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 0,
              "evaluation_run_id": "eval_106aa76b455b469fbba01ee47cdda0b1",
              "hard_gate_blockers": [
                "BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved 'Kiểm chứng suy diễn ngữ nghĩa' != generator key ['Kiểm định độc lập', 'Bước 2']. Generator key preserved; flagged for verification/revision.",
                "CRITICAL_FAILURES: ['A02']",
                "MAJOR_FAILURES: ['C02', 'E10']",
                "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'E03', 'SEMANTIC_PROOF']"
              ],
              "refinement_history": [],
              "question_version_id": "qv_508ec712ecba",
              "model_b_unloaded_verified": true
            },
            {
              "decision": "EVALUATION_INCOMPLETE",
              "question_id": "q_f22c94b01e",
              "weighted_score": null,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 0,
              "evaluation_run_id": "eval_4e22a59fd5a44dcd9cbcb63838de3e9b",
              "hard_gate_blockers": [
                "BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved {'L1': 'R1', 'L2': 'R2', 'L3': 'R3'} != generator key {'L1': 'R3', 'L2': 'R4', 'L3': 'R1'}. Generator key preserved; flagged for verification/revision.",
                "CRITICAL_FAILURES: ['A02']",
                "MAJOR_FAILURES: ['C06', 'E06', 'E07', 'F04']",
                "EVALUATION_INCOMPLETE: ['E03']"
              ],
              "refinement_history": [],
              "question_version_id": "qv_588b50f07df1",
              "model_b_unloaded_verified": true
            },
            {
              "decision": "EVALUATION_INCOMPLETE",
              "question_id": "q_bc5554c2a7",
              "weighted_score": null,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 0,
              "evaluation_run_id": "eval_632d12a427da4a768e30292b6fbf6575",
              "hard_gate_blockers": [
                "UNINTENDED_CORRECT_DISTRACTORS",
                "CRITICAL_FAILURES: ['A03', 'D07']",
                "MAJOR_FAILURES: ['C06', 'E09']",
                "EVALUATION_INCOMPLETE: ['UNPROVEN_CLAIM:claim_scen_A', 'UNPROVEN_CLAIM:claim_scen_C', 'UNPROVEN_CLAIM:claim_scen_D']"
              ],
              "refinement_history": [],
              "question_version_id": "qv_5561caab3b05",
              "model_b_unloaded_verified": true
            },
            {
              "decision": "AI_FAILED",
              "question_id": "q_62bb02197e",
              "weighted_score": 91.25,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 2,
              "evaluation_run_id": "eval_2ab988e32db246b4b234c76b8afbbd72",
              "hard_gate_blockers": [
                "BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.",
                "CRITICAL_FAILURES: ['A02']",
                "MAJOR_FAILURES: ['C06', 'E10']"
              ],
              "refinement_history": [
                {
                  "round": 1,
                  "actions": [
                    "CORRECT_ANSWER",
                    "REWRITE_STEM"
                  ],
                  "new_version_id": "qv_5fd7ee6321a9",
                  "new_content_sha256": "2865843e6530f607e8abcf1b16311620a44e2b818af8d225ed774ac07235f2d5",
                  "new_version_number": 2,
                  "previous_version_id": "qv_9e16c00663ea"
                },
                {
                  "round": 2,
                  "actions": [
                    "CORRECT_ANSWER",
                    "REWRITE_STEM"
                  ],
                  "new_version_id": "qv_59571989a199",
                  "new_content_sha256": "c7f05dba86c566c3c6bc38deda079e3e91be5646de5ce63f0d0ec75b4d2b0881",
                  "new_version_number": 3,
                  "previous_version_id": "qv_5fd7ee6321a9"
                }
              ],
              "question_version_id": "qv_59571989a199",
              "model_b_unloaded_verified": true
            },
            {
              "decision": "EVALUATION_INCOMPLETE",
              "question_id": "q_d2eba05e8d",
              "weighted_score": null,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 0,
              "evaluation_run_id": "eval_989f12b907a246e59560c2cafb26557a",
              "hard_gate_blockers": [
                "MAJOR_FAILURES: ['D06', 'E08', 'F05']",
                "EVALUATION_INCOMPLETE: ['A03', 'B02', 'D15', 'E03', 'SEMANTIC_PROOF']"
              ],
              "refinement_history": [],
              "question_version_id": "qv_8125cbfaec6f",
              "model_b_unloaded_verified": true
            },
            {
              "decision": "EVALUATION_INCOMPLETE",
              "question_id": "q_d3920ce1aa",
              "weighted_score": null,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 0,
              "evaluation_run_id": "eval_e66e37d6333e45899d9ced7152720250",
              "hard_gate_blockers": [
                "BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['B'] != generator key ['B', 'D']. Generator key preserved; flagged for verification/revision.",
                "UNINTENDED_CORRECT_DISTRACTORS",
                "CRITICAL_FAILURES: ['A02', 'A03']",
                "MAJOR_FAILURES: ['D08', 'D09', 'E10']",
                "EVALUATION_INCOMPLETE: ['D15', 'UNPROVEN_CLAIM:claim_opt_A', 'UNPROVEN_CLAIM:claim_opt_C']"
              ],
              "refinement_history": [],
              "question_version_id": "qv_2621aeacaf82",
              "model_b_unloaded_verified": true
            }
          ],
          "question_ids": [
            "q_06b236a1af",
            "q_adf00dec9c",
            "q_f22c94b01e",
            "q_bc5554c2a7",
            "q_62bb02197e",
            "q_d2eba05e8d",
            "q_d3920ce1aa"
          ],
          "generated_count": 7,
          "generator_model": "qwen3.5:4b",
          "generator_digest": "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04",
          "model_a_unloaded_verified": true
        },
        "error_message": null,
        "created_at": "2026-12-18T18:25:27.358883+00:00",
        "updated_at": "2026-12-18T18:39:34.531741+00:00",
        "completed_at": "2026-12-18T18:39:34.531741+00:00"
      }
    },
    {
      "step": "review_page_qqaf_71_inspection",
      "ok": true,
      "detail": {
        "visible_questions": 14,
        "criterion_count": 71,
        "qqaf_71_breakdown_expanded": true
      }
    },
    {
      "step": "exam_per_variant_real_binary_pdf_and_docx_download",
      "ok": true,
      "detail": {
        "pdf_verified_magic_bytes": true,
        "pdf_bytes": 52381,
        "pdf_sha256": "601f00a2d7dadc4e44ef5ad66e1c0dfeaf3d0be8e852a0dc7c4f66288e4ce937",
        "docx_verified_magic_bytes": true,
        "docx_bytes": 38521,
        "docx_sha256": "df2dcad073fb95c211f0b48ed1d0f3f48ae6da9c04369a1e7ec123ee324c8b09"
      }
    },
    {
      "step": "zero_legacy_v1_calls_and_zero_console_errors",
      "ok": true,
      "detail": {
        "v3_api_requests_count": 29,
        "legacy_v1_calls": [],
        "console_errors": [],
        "page_errors": []
      }
    },
    {
      "step": "mixed_pdf_transcript",
      "ok": true,
      "detail": {}
    },
    {
      "step": "locust12",
      "ok": true,
      "detail": {}
    },
    {
      "step": "security",
      "ok": true,
      "detail": {}
    }
  ],
  "requests": [
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/admin/system"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "POST",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_37763a04c3f2/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/knowledge/dver_e002677b94"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "POST",
      "url": "/api/v3/generation-plans"
    },
    {
      "method": "POST",
      "url": "/api/v3/generation-jobs"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_af69c04a1cf3/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/questions"
    },
    {
      "method": "GET",
      "url": "/api/v3/questions/q_62bb02197e"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/question-bank"
    },
    {
      "method": "GET",
      "url": "/api/v3/exams"
    },
    {
      "method": "POST",
      "url": "/api/v3/exams/exam_live_dba9fe/exports"
    },
    {
      "method": "GET",
      "url": "/api/v3/exams/exam_live_dba9fe/exports/exp_8ce17ac9a2/download"
    },
    {
      "method": "POST",
      "url": "/api/v3/exams/exam_live_dba9fe/exports"
    },
    {
      "method": "GET",
      "url": "/api/v3/exams/exam_live_dba9fe/exports/exp_e375dd618a/download"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "POST",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_8508a14877ce/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents/dver_6f5fc38970/transcript"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents/dver_6f5fc38970/download"
    },
    {
      "method": "POST",
      "url": "/api/v3/documents/dver_6f5fc38970/transcript"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_a5be8ec0d488/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    }
  ],
  "console_errors": [],
  "page_errors": []
}
~~~~



~~~~json
{
  "rotation": 200,
  "revoke": 200,
  "negative": {
    "redirect_uri": 400,
    "state": 400,
    "nonce": 400,
    "code_challenge_method": 400,
    "code_challenge": 400,
    "no_bearer": 401,
    "id_token": 401,
    "malformed": 401,
    "ropc": 400,
    "foreign_origin": 403,
    "wrong_scope": 403,
    "bad_pdf": 422,
    "refresh_reuse": 401,
    "reused_family": 401,
    "revoked_access": 401
  }
}
~~~~



~~~~json
{
  "users": 12,
  "duration_s": 30,
  "exit": 0,
  "stats": [
    {
      "Type": "GET",
      "Name": "GET /api/v3/auth/me",
      "Request Count": "144",
      "Failure Count": "0",
      "Median Response Time": "23",
      "Average Response Time": "86.73611109972828",
      "Min Response Time": "17.03359978273511",
      "Max Response Time": "1593.154499772936",
      "Average Content Size": "174.0",
      "Requests/s": "4.94114620481372",
      "Failures/s": "0.0",
      "50%": "23",
      "66%": "27",
      "75%": "30",
      "80%": "34",
      "90%": "44",
      "95%": "69",
      "98%": "1600",
      "99%": "1600",
      "99.9%": "1600",
      "99.99%": "1600",
      "100%": "1600"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/documents",
      "Request Count": "151",
      "Failure Count": "0",
      "Median Response Time": "26",
      "Average Response Time": "74.70832320102892",
      "Min Response Time": "20.190900191664696",
      "Max Response Time": "2096.758400090039",
      "Average Content Size": "2859.0",
      "Requests/s": "5.181340811992164",
      "Failures/s": "0.0",
      "50%": "26",
      "66%": "29",
      "75%": "32",
      "80%": "33",
      "90%": "40",
      "95%": "52",
      "98%": "1500",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/exams",
      "Request Count": "95",
      "Failure Count": "0",
      "Median Response Time": "25",
      "Average Response Time": "102.92678735169925",
      "Min Response Time": "18.440000247210264",
      "Max Response Time": "2070.6374999135733",
      "Average Content Size": "511.0",
      "Requests/s": "3.2597839545646066",
      "Failures/s": "0.0",
      "50%": "25",
      "66%": "29",
      "75%": "32",
      "80%": "34",
      "90%": "45",
      "95%": "71",
      "98%": "2100",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/jobs",
      "Request Count": "95",
      "Failure Count": "0",
      "Median Response Time": "24",
      "Average Response Time": "28.86125155675568",
      "Min Response Time": "17.83590018749237",
      "Max Response Time": "116.60810001194477",
      "Average Content Size": "2896.0",
      "Requests/s": "3.2597839545646066",
      "Failures/s": "0.0",
      "50%": "24",
      "66%": "26",
      "75%": "28",
      "80%": "32",
      "90%": "44",
      "95%": "58",
      "98%": "110",
      "99%": "120",
      "99.9%": "120",
      "99.99%": "120",
      "100%": "120"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/question-bank",
      "Request Count": "74",
      "Failure Count": "0",
      "Median Response Time": "34",
      "Average Response Time": "64.78769056549346",
      "Min Response Time": "25.88499989360571",
      "Max Response Time": "2067.6477001979947",
      "Average Content Size": "22.0",
      "Requests/s": "2.5392001330292726",
      "Failures/s": "0.0",
      "50%": "34",
      "66%": "38",
      "75%": "40",
      "80%": "41",
      "90%": "47",
      "95%": "69",
      "98%": "110",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/questions",
      "Request Count": "152",
      "Failure Count": "0",
      "Median Response Time": "44",
      "Average Response Time": "129.11859540709932",
      "Min Response Time": "32.79099985957146",
      "Max Response Time": "2142.489700112492",
      "Average Content Size": "13875.0",
      "Requests/s": "5.215654327303371",
      "Failures/s": "0.0",
      "50%": "44",
      "66%": "50",
      "75%": "55",
      "80%": "58",
      "90%": "89",
      "95%": "150",
      "98%": "2100",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/subjects",
      "Request Count": "143",
      "Failure Count": "0",
      "Median Response Time": "23",
      "Average Response Time": "27.305141247652628",
      "Min Response Time": "17.522300127893686",
      "Max Response Time": "115.38109974935651",
      "Average Content Size": "143.0",
      "Requests/s": "4.906832689502513",
      "Failures/s": "0.0",
      "50%": "23",
      "66%": "26",
      "75%": "29",
      "80%": "33",
      "90%": "39",
      "95%": "45",
      "98%": "87",
      "99%": "89",
      "99.9%": "120",
      "99.99%": "120",
      "100%": "120"
    },
    {
      "Type": "GET",
      "Name": "GET /health/ready",
      "Request Count": "176",
      "Failure Count": "0",
      "Median Response Time": "6",
      "Average Response Time": "39.01779374626296",
      "Min Response Time": "2.9215002432465553",
      "Max Response Time": "2051.709100138396",
      "Average Content Size": "64.0",
      "Requests/s": "6.039178694772324",
      "Failures/s": "0.0",
      "50%": "6",
      "66%": "7",
      "75%": "8",
      "80%": "9",
      "90%": "12",
      "95%": "25",
      "98%": "46",
      "99%": "2000",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "",
      "Name": "Aggregated",
      "Request Count": "1030",
      "Failure Count": "0",
      "Median Response Time": "25",
      "Average Response Time": "69.40087669854532",
      "Min Response Time": "2.9215002432465553",
      "Max Response Time": "2142.489700112492",
      "Average Content Size": "2837.6417475728153",
      "Requests/s": "35.34292077054258",
      "Failures/s": "0.0",
      "50%": "25",
      "66%": "31",
      "75%": "36",
      "80%": "39",
      "90%": "49",
      "95%": "73",
      "98%": "1500",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    }
  ]
}
~~~~



~~~~json
{
  "kind": "AUTOMATED_WORKFLOW_TEST",
  "subject": "3FAD7E9A",
  "passed": true,
  "utc": "2026-12-18T18:41:38.657364+00:00",
  "actions": [
    {
      "control": "Thêm bộ môn",
      "code": 201,
      "path": "/organizations"
    },
    {
      "control": "Thêm chương trình",
      "code": 201,
      "path": "/programs"
    },
    {
      "control": "Thêm PLO",
      "code": 201,
      "path": "/programs/prog_f76cf1ad/plos"
    },
    {
      "control": "Thêm học phần",
      "code": 201,
      "path": "/subjects"
    },
    {
      "control": "Thêm CLO",
      "code": 201,
      "path": "/subjects/subj_f80a5a99/clos"
    },
    {
      "control": "Lưu phân công",
      "code": 201,
      "path": "/subjects/subj_f80a5a99/members"
    },
    {
      "control": "Lưu phân công",
      "code": 409,
      "path": "/subjects/subj_f80a5a99/members"
    },
    {
      "control": "Xác nhận gỡ",
      "code": 409,
      "path": "/subjects/subj_f80a5a99/members/user-lead-001"
    }
  ],
  "admin_claim": 403,
  "invalid_range_blocked": true,
  "last_lead_retained": true
}
~~~~



~~~~json
{
  "suite": "PLAYWRIGHT_ISOLATED_DEMO",
  "utc": "2026-12-18T18:40:44.909843+00:00",
  "passed": true,
  "steps": [
    {
      "step": "oidc_pkce_login_zero_ropc",
      "ok": true,
      "detail": {
        "url": "http://localhost:8080/",
        "email": "lead.cs@ctu.edu.vn",
        "login_page_has_zero_ropc_password_input": true,
        "login_heading_present": true
      }
    },
    {
      "step": "recheck_same_version",
      "ok": true,
      "detail": {
        "job_id": "job_38157ef1f405",
        "status": "QUEUED",
        "status_url": "/api/v3/jobs/job_38157ef1f405",
        "events_url": "/api/v3/jobs/job_38157ef1f405/events"
      }
    }
  ],
  "requests": [
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/admin/system"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/questions"
    },
    {
      "method": "GET",
      "url": "/api/v3/questions/q_06b236a1af"
    },
    {
      "method": "POST",
      "url": "/api/v3/questions/q_06b236a1af/evaluations"
    }
  ],
  "console_errors": [],
  "page_errors": []
}
~~~~



~~~~json
{
  "suite": "PLAYWRIGHT_ISOLATED_DEMO",
  "utc": "2026-12-19T05:49:50.319313+00:00",
  "passed": true,
  "steps": [
    {
      "step": "oidc_pkce_login_zero_ropc",
      "ok": true,
      "detail": {
        "url": "http://localhost:8080/",
        "email": "lead.cs@ctu.edu.vn",
        "login_page_has_zero_ropc_password_input": true,
        "login_heading_present": true
      }
    },
    {
      "step": "document_upload_sse_and_knowledge_map",
      "ok": true,
      "detail": {
        "upload": {
          "document_id": "doc_38f0e49c54",
          "document_version_id": "dver_2f1cc8b6af",
          "sha256_hash": "504474d4cec9bb4081a9bd60f103b93f36da42a2a4fd21ae450f49f4aeb1a499",
          "job_id": "job_381afbd63827",
          "status_url": "/api/v3/jobs/job_381afbd63827",
          "events_url": "/api/v3/jobs/job_381afbd63827/events"
        },
        "replay_ids": [
          333,
          334,
          335,
          336,
          337,
          338
        ],
        "trace_id": "359e18f8ec9292a3a3c1f3ab4bc25b05",
        "source_sha256": "504474d4cec9bb4081a9bd60f103b93f36da42a2a4fd21ae450f49f4aeb1a499"
      }
    },
    {
      "step": "enqueue_generation",
      "ok": true,
      "detail": {
        "job": {
          "job_id": "job_a6b1df5fa280",
          "status": "QUEUED",
          "status_url": "/api/v3/jobs/job_a6b1df5fa280",
          "events_url": "/api/v3/jobs/job_a6b1df5fa280/events"
        },
        "trace_id": "bcba65296bf654282e7320ca7f96bae6"
      }
    },
    {
      "step": "generation_terminal",
      "ok": true,
      "detail": {
        "job_id": "job_a6b1df5fa280",
        "job_type": "QUESTION_GENERATE",
        "subject_id": "subj-ct177",
        "status": "COMPLETED",
        "attempt_count": 1,
        "max_attempts": 3,
        "fencing_token": 1,
        "result": {
          "plan_id": "plan_90205cd0ff",
          "outcomes": [
            {
              "reason": null,
              "status": "GENERATED_DRAFT",
              "slot_index": 1,
              "question_type": "TYPE-02"
            }
          ],
          "evaluations": [
            {
              "decision": "EVALUATION_INCOMPLETE",
              "question_id": "q_19fd04ba95",
              "weighted_score": null,
              "evaluator_model": "gemma3:4b",
              "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
              "hard_gate_passed": false,
              "refinement_round": 0,
              "evaluation_run_id": "eval_8fa9205ae01141d6920bde3d791bdb5c",
              "hard_gate_blockers": [
                "CRITICAL_FAILURES: ['D07', 'E02']",
                "MAJOR_FAILURES: ['C06', 'D04', 'D14', 'E09']",
                "EVALUATION_INCOMPLETE: ['E03']"
              ],
              "refinement_history": [],
              "question_version_id": "qv_0990b258c6ad",
              "model_b_unloaded_verified": true
            }
          ],
          "question_ids": [
            "q_19fd04ba95"
          ],
          "generated_count": 1,
          "generator_model": "qwen3.5:4b",
          "generator_digest": "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04",
          "model_a_unloaded_verified": true
        },
        "error_message": null,
        "created_at": "2026-12-19T05:47:07.191583+00:00",
        "updated_at": "2026-12-19T05:48:57.585779+00:00",
        "completed_at": "2026-12-19T05:48:57.585779+00:00"
      }
    },
    {
      "step": "review_page_qqaf_71_inspection",
      "ok": true,
      "detail": {
        "visible_questions": 8,
        "criterion_count": 71,
        "qqaf_71_breakdown_expanded": true
      }
    },
    {
      "step": "exam_per_variant_real_binary_pdf_and_docx_download",
      "ok": true,
      "detail": {
        "pdf_verified_magic_bytes": true,
        "pdf_bytes": 52381,
        "pdf_sha256": "731a9bd622a7b7bcffa90cd10fa2570d9f9a9932abff0b2e6501998060c25aee",
        "docx_verified_magic_bytes": true,
        "docx_bytes": 38521,
        "docx_sha256": "4c69411c86a6d9c78fab06968cdd43e5bbfefc05ec25831eac1ddc3398e2cacc"
      }
    },
    {
      "step": "zero_legacy_v1_calls_and_zero_console_errors",
      "ok": true,
      "detail": {
        "v3_api_requests_count": 29,
        "legacy_v1_calls": [],
        "console_errors": [],
        "page_errors": []
      }
    },
    {
      "step": "mixed_pdf_transcript",
      "ok": true,
      "detail": {}
    },
    {
      "step": "locust12",
      "ok": true,
      "detail": {}
    },
    {
      "step": "security",
      "ok": true,
      "detail": {}
    }
  ],
  "requests": [
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/admin/system"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "POST",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_381afbd63827/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/knowledge/dver_2f1cc8b6af"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "POST",
      "url": "/api/v3/generation-plans"
    },
    {
      "method": "POST",
      "url": "/api/v3/generation-jobs"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_a6b1df5fa280/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/questions"
    },
    {
      "method": "GET",
      "url": "/api/v3/questions/q_19fd04ba95"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/question-bank"
    },
    {
      "method": "GET",
      "url": "/api/v3/exams"
    },
    {
      "method": "POST",
      "url": "/api/v3/exams/exam_live_dba9fe/exports"
    },
    {
      "method": "GET",
      "url": "/api/v3/exams/exam_live_dba9fe/exports/exp_4e050c0b69/download"
    },
    {
      "method": "POST",
      "url": "/api/v3/exams/exam_live_dba9fe/exports"
    },
    {
      "method": "GET",
      "url": "/api/v3/exams/exam_live_dba9fe/exports/exp_89fdcd0f2b/download"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "POST",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_ea8f6a4f87c8/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/auth/me"
    },
    {
      "method": "GET",
      "url": "/api/v3/subjects"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents/dver_be7ecb90e9/transcript"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents/dver_be7ecb90e9/download"
    },
    {
      "method": "POST",
      "url": "/api/v3/documents/dver_be7ecb90e9/transcript"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    },
    {
      "method": "GET",
      "url": "/api/v3/jobs/job_99fa3061fd1e/events"
    },
    {
      "method": "GET",
      "url": "/api/v3/documents"
    }
  ],
  "console_errors": [],
  "page_errors": []
}
~~~~



~~~~json
{
  "rotation": 200,
  "revoke": 200,
  "negative": {
    "redirect_uri": 400,
    "state": 400,
    "nonce": 400,
    "code_challenge_method": 400,
    "code_challenge": 400,
    "no_bearer": 401,
    "id_token": 401,
    "malformed": 401,
    "ropc": 400,
    "foreign_origin": 403,
    "wrong_scope": 403,
    "bad_pdf": 422,
    "refresh_reuse": 401,
    "reused_family": 401,
    "revoked_access": 401
  }
}
~~~~



~~~~json
{
  "users": 12,
  "duration_s": 30,
  "exit": 0,
  "stats": [
    {
      "Type": "GET",
      "Name": "GET /api/v3/auth/me",
      "Request Count": "133",
      "Failure Count": "0",
      "Median Response Time": "21",
      "Average Response Time": "53.632351135681",
      "Min Response Time": "16.338699962943792",
      "Max Response Time": "2084.791500121355",
      "Average Content Size": "174.0",
      "Requests/s": "4.739154348896392",
      "Failures/s": "0.0",
      "50%": "21",
      "66%": "22",
      "75%": "25",
      "80%": "26",
      "90%": "32",
      "95%": "41",
      "98%": "66",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/documents",
      "Request Count": "166",
      "Failure Count": "0",
      "Median Response Time": "25",
      "Average Response Time": "64.72898919572941",
      "Min Response Time": "19.51600005850196",
      "Max Response Time": "2096.1557999253273",
      "Average Content Size": "2859.0",
      "Requests/s": "5.915034751254143",
      "Failures/s": "0.0",
      "50%": "25",
      "66%": "28",
      "75%": "30",
      "80%": "32",
      "90%": "39",
      "95%": "46",
      "98%": "79",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/exams",
      "Request Count": "83",
      "Failure Count": "0",
      "Median Response Time": "24",
      "Average Response Time": "74.5973758881979",
      "Min Response Time": "18.19580001756549",
      "Max Response Time": "2104.1449001058936",
      "Average Content Size": "511.0",
      "Requests/s": "2.9575173756270714",
      "Failures/s": "0.0",
      "50%": "24",
      "66%": "27",
      "75%": "30",
      "80%": "31",
      "90%": "34",
      "95%": "39",
      "98%": "2100",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/jobs",
      "Request Count": "83",
      "Failure Count": "0",
      "Median Response Time": "21",
      "Average Response Time": "22.951466295060264",
      "Min Response Time": "17.241000197827816",
      "Max Response Time": "33.80480036139488",
      "Average Content Size": "2896.0",
      "Requests/s": "2.9575173756270714",
      "Failures/s": "0.0",
      "50%": "21",
      "66%": "24",
      "75%": "27",
      "80%": "27",
      "90%": "29",
      "95%": "32",
      "98%": "33",
      "99%": "34",
      "99.9%": "34",
      "99.99%": "34",
      "100%": "34"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/question-bank",
      "Request Count": "99",
      "Failure Count": "0",
      "Median Response Time": "31",
      "Average Response Time": "75.48383533521884",
      "Min Response Time": "24.49260000139475",
      "Max Response Time": "2080.389400012791",
      "Average Content Size": "22.0",
      "Requests/s": "3.5276412070732537",
      "Failures/s": "0.0",
      "50%": "31",
      "66%": "34",
      "75%": "36",
      "80%": "39",
      "90%": "51",
      "95%": "78",
      "98%": "2100",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/questions",
      "Request Count": "164",
      "Failure Count": "0",
      "Median Response Time": "33",
      "Average Response Time": "48.7793487888511",
      "Min Response Time": "25.133099872618914",
      "Max Response Time": "2056.018800009042",
      "Average Content Size": "7498.0",
      "Requests/s": "5.84376927232337",
      "Failures/s": "0.0",
      "50%": "33",
      "66%": "36",
      "75%": "38",
      "80%": "40",
      "90%": "49",
      "95%": "66",
      "98%": "110",
      "99%": "140",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/subjects",
      "Request Count": "133",
      "Failure Count": "0",
      "Median Response Time": "21",
      "Average Response Time": "22.60160299816302",
      "Min Response Time": "16.510399989783764",
      "Max Response Time": "61.887099873274565",
      "Average Content Size": "143.0",
      "Requests/s": "4.739154348896392",
      "Failures/s": "0.0",
      "50%": "21",
      "66%": "23",
      "75%": "24",
      "80%": "25",
      "90%": "29",
      "95%": "36",
      "98%": "39",
      "99%": "44",
      "99.9%": "62",
      "99.99%": "62",
      "100%": "62"
    },
    {
      "Type": "GET",
      "Name": "GET /health/ready",
      "Request Count": "181",
      "Failure Count": "0",
      "Median Response Time": "5",
      "Average Response Time": "29.938339770293037",
      "Min Response Time": "3.0514001846313477",
      "Max Response Time": "2031.2914000824094",
      "Average Content Size": "64.0",
      "Requests/s": "6.449525843234939",
      "Failures/s": "0.0",
      "50%": "5",
      "66%": "6",
      "75%": "7",
      "80%": "8",
      "90%": "12",
      "95%": "23",
      "98%": "60",
      "99%": "2000",
      "99.9%": "2000",
      "99.99%": "2000",
      "100%": "2000"
    },
    {
      "Type": "",
      "Name": "Aggregated",
      "Request Count": "1042",
      "Failure Count": "0",
      "Median Response Time": "24",
      "Average Response Time": "47.86202917992711",
      "Min Response Time": "3.0514001846313477",
      "Max Response Time": "2104.1449001058936",
      "Average Content Size": "1960.623800383877",
      "Requests/s": "37.12931452293263",
      "Failures/s": "0.0",
      "50%": "24",
      "66%": "28",
      "75%": "30",
      "80%": "32",
      "90%": "38",
      "95%": "47",
      "98%": "78",
      "99%": "2000",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    }
  ]
}
~~~~



~~~~json
[
  {
    "name": "QBankCTU-auth",
    "image": "qbankctu/auth:3.0.0",
    "image_id": "sha256:3828f0c9c18557345ffa03b6d70a370b89a7044015141e3b69ef79109dd55cea",
    "component": "QBankCTU:auth",
    "status": "running",
    "health": "healthy",
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {
      "8080/tcp": [
        {
          "HostIp": "127.0.0.1",
          "HostPort": "8085"
        }
      ]
    },
    "mounts": []
  },
  {
    "name": "QBankCTU-backend",
    "image": "qbankctu/backend:3.0.0",
    "image_id": "sha256:ba8c42fc9e5560f3dff27c6db1358cc8fc14541f7c30e619c75d9d65adb57c7c",
    "component": "QBankCTU:backend",
    "status": "running",
    "health": "healthy",
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {
      "8000/tcp": null
    },
    "mounts": [
      "qbankctu_qbankctu_artifacts",
      "qbankctu_qbankctu_hf_cache"
    ]
  },
  {
    "name": "QBankCTU-docling",
    "image": "nckh-docling-vie:dev-pinned",
    "image_id": "sha256:0d5e9b1745191906bb78251a8591b853cdc61aa65b57835788232c83480beb64",
    "component": "QBankCTU:docling",
    "status": "running",
    "health": "healthy",
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {
      "5001/tcp": null,
      "8080/tcp": null
    },
    "mounts": [
      "qbankctu_qbankctu_docling_cache"
    ]
  },
  {
    "name": "QBankCTU-frontend",
    "image": "qbankctu/frontend:3.0.0",
    "image_id": "sha256:f1f2c7e9cc92fd19d3156e4bb84024b03025b178558d5ff80a32aa9767a3bfdc",
    "component": "QBankCTU:frontend",
    "status": "running",
    "health": "healthy",
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {
      "80/tcp": [
        {
          "HostIp": "127.0.0.1",
          "HostPort": "8080"
        }
      ]
    },
    "mounts": []
  },
  {
    "name": "QBankCTU-migrate",
    "image": "qbankctu/backend:3.0.0",
    "image_id": "sha256:ba8c42fc9e5560f3dff27c6db1358cc8fc14541f7c30e619c75d9d65adb57c7c",
    "component": "QBankCTU:migrate",
    "status": "exited",
    "health": null,
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {},
    "mounts": []
  },
  {
    "name": "QBankCTU-model-init",
    "image": "qbankctu/backend:3.0.0",
    "image_id": "sha256:ba8c42fc9e5560f3dff27c6db1358cc8fc14541f7c30e619c75d9d65adb57c7c",
    "component": "QBankCTU:model-init",
    "status": "exited",
    "health": null,
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {},
    "mounts": []
  },
  {
    "name": "QBankCTU-ollama",
    "image": "ollama/ollama@sha256:265409e1d931028a8f7d5a32bcbafddd7bffbc6cc629d77efe9560adf692a5e7",
    "image_id": "sha256:265409e1d931028a8f7d5a32bcbafddd7bffbc6cc629d77efe9560adf692a5e7",
    "component": "QBankCTU:ollama",
    "status": "running",
    "health": "healthy",
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {
      "11434/tcp": null
    },
    "mounts": [
      "qbankctu_qbankctu_ollama_models"
    ]
  },
  {
    "name": "QBankCTU-postgres",
    "image": "pgvector/pgvector:pg17@sha256:5b07d56d9dff59b4dcfa6bb385f1870c9c4a2f30389bab4444e8d361e0739061",
    "image_id": "sha256:5b07d56d9dff59b4dcfa6bb385f1870c9c4a2f30389bab4444e8d361e0739061",
    "component": "QBankCTU:postgres",
    "status": "running",
    "health": "healthy",
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {
      "5432/tcp": null
    },
    "mounts": [
      "qbankctu_qbankctu_postgres_data"
    ]
  },
  {
    "name": "QBankCTU-worker",
    "image": "qbankctu/backend:3.0.0",
    "image_id": "sha256:ba8c42fc9e5560f3dff27c6db1358cc8fc14541f7c30e619c75d9d65adb57c7c",
    "component": "QBankCTU:worker",
    "status": "running",
    "health": "healthy",
    "exit": 0,
    "oom": false,
    "restarts": 0,
    "ports": {
      "8000/tcp": null
    },
    "mounts": [
      "qbankctu_qbankctu_artifacts",
      "qbankctu_qbankctu_hf_cache"
    ]
  }
]
~~~~



~~~~json
[
  "2026-12-18 09:22:56 [info     ] worker_job_claimed             fencing_token=1 job_id=job_ecf5ec3da55e job_type=DOCUMENT_PROCESS trace_id=af1e160d95d8a7cb8d245864186bf080 worker_id=worker-0ab043e380d7-1",
  "2026-12-18 09:23:05 [info     ] worker_job_finished            fencing_token=1 job_id=job_ecf5ec3da55e status=COMPLETED trace_id=af1e160d95d8a7cb8d245864186bf080",
  "2026-12-18 09:23:08 [info     ] worker_job_claimed             fencing_token=1 job_id=job_c9fd8bbcf702 job_type=QUESTION_GENERATE trace_id=6134a0ae148e4e97291cccfeae11144f worker_id=worker-0ab043e380d7-1",
  "2026-12-18 09:23:17 [info     ] ollama_model_unloaded_verified model=gemma3:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 09:24:26 [info     ] ollama_model_unloaded_verified model=qwen3.5:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 09:24:27 [info     ] ollama_model_unloaded_verified model=qwen3.5:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 09:25:56 [info     ] evaluation_finished            decision=NEEDS_REVISION digest=68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7 evaluation_id=eval_037dd18828274a19951be9c4dc36807c job_id=job_c9fd8bbcf702 model=gemma3:4b rubric_hash=86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9 trace_id=6134a0ae148e4e97291cccfeae11144f version_id=qv_2a39af1ae246",
  "2026-12-18 09:25:56 [info     ] ollama_model_unloaded_verified model=gemma3:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 09:26:12 [info     ] ollama_model_unloaded_verified model=qwen3.5:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 09:26:12 [info     ] ollama_model_unloaded_verified model=qwen3.5:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 18:10:32 [info     ] worker_job_claimed             fencing_token=2 job_id=job_c9fd8bbcf702 job_type=QUESTION_GENERATE trace_id=6134a0ae148e4e97291cccfeae11144f worker_id=worker-0ab043e380d7-1",
  "2026-12-18 18:10:54 [info     ] ollama_model_unloaded_verified model=gemma3:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 18:10:56 [info     ] ollama_model_unloaded_verified model=qwen3.5:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 18:10:56 [info     ] ollama_model_unloaded_verified model=qwen3.5:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 18:12:08 [info     ] evaluation_finished            decision=EVALUATION_INCOMPLETE digest=68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7 evaluation_id=eval_6cce8ee61ff44c7bbfd747ca08a02857 job_id=job_c9fd8bbcf702 model=gemma3:4b rubric_hash=86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9 trace_id=6134a0ae148e4e97291cccfeae11144f version_id=qv_4152fb9d8ef7",
  "2026-12-18 18:12:08 [info     ] ollama_model_unloaded_verified model=gemma3:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 18:12:08 [info     ] ollama_model_unloaded_verified model=gemma3:4b trace_id=6134a0ae148e4e97291cccfeae11144f",
  "2026-12-18 18:12:08 [info     ] worker_job_finished            fencing_token=2 job_id=job_c9fd8bbcf702 status=COMPLETED trace_id=6134a0ae148e4e97291cccfeae11144f"
]
~~~~
