# 03 BUSINESS SPECIFICATION

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

| Chủ thể | Trách nhiệm |
| --- | --- |
| Administration | Org, chương trình, học phần và giám sát. Quyền quản trị không thay vai trò giảng viên. |
| Giảng viên | Truy cập trong phạm vi học phần. Sửa và kiểm định lại yêu cầu tác giả hoặc phụ trách. Phê duyệt cần claim và checklist. |
| Worker | Chạy với job có chủ thể và phạm vi, kiểm tra fencing_token và hạn thuê khi ghi. |
| AI | Sinh đề xuất, tìm bằng chứng và chấm. Không được chuyển sang COMPLETE. |


| BR | Quy tắc | Mã | Kiểm tra | Kết luận trong phạm vi kiểm thử |
| --- | --- | --- | --- | --- |
| BR-001 | Generator chỉ được tạo câu hỏi ở trạng thái DRAFT. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-002 | Generator không được tự phê duyệt câu hỏi. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-003 | Evaluator phải sử dụng model khác Generator. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-004 | Evaluator không được sửa trực tiếp nội dung câu hỏi. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-005 | Evaluator phải đánh giá theo rubric có version. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-006 | Mỗi lần đánh giá phải lưu báo cáo riêng. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-007 | Có lỗi Critical thì không được chuyển AI_VERIFIED. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-008 | Còn lỗi Major thì phải xử lý trước khi thông qua. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-009 | AI không được chuyển câu hỏi sang COMPLETE. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-010 | Chỉ giảng viên có quyền mới được phê duyệt. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-011 | Chỉ câu hỏi AI_VERIFIED còn hiệu lực kiểm định mới được phê duyệt. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-012 | Chỉnh sửa nội dung làm mất hiệu lực kiểm định trước đó. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-013 | Câu hỏi sau khi sửa phải được kiểm định lại. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-014 | Không được ghi đè lịch sử phiên bản. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-015 | Không được ghi đè báo cáo kiểm định cũ. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-016 | Mỗi câu hỏi phải có nguồn tài liệu xác minh được. | ai_pipeline.py, generator_v3.py | phase6, live-db | FAIL |
| BR-017 | Không được tạo câu hỏi ngoài phạm vi kiến thức cho phép. | ai_pipeline.py, generator_v3.py | phase6, live-db | FAIL |
| BR-018 | Không được sinh câu hỏi mẫu thay thế khi AI lỗi. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-019 | Không được tạo câu hỏi trùng lặp chỉ để đủ số lượng. | ai_pipeline.py, generator_v3.py | phase6, live-db | FAIL |
| BR-020 | Số lần tự sửa phải có giới hạn. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-021 | Giảng viên từ chối phải ghi rõ lý do. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-022 | Phê duyệt phải lưu người thực hiện và thời điểm. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-023 | Chỉ câu hỏi COMPLETE còn hiệu lực mới được sử dụng tạo đề thi. | services.py, models.py | test_db_gate_claim_concurrency_review_and_revocation, fk_v3_exam_item_qv_composite | PASS |
| BR-024 | Câu hỏi đã sử dụng trong đề thi phải giữ nguyên snapshot. | services.py, blueprint_v3.py | phase8_9, P0C | PASS |
| BR-025 | Không xóa vật lý phiên bản câu hỏi đang được đề thi tham chiếu. | services.py, models.py | test_db_gate_claim_concurrency_review_and_revocation, fk_v3_exam_item_qv_composite | PASS |
| BR-026 | Độ khó dự kiến và độ khó thực nghiệm phải lưu riêng. | services.py, blueprint_v3.py | phase8_9, P0C | PASS |
| BR-027 | Không tự động thay đổi đáp án đúng sau khi phê duyệt. | services.py, blueprint_v3.py | phase8_9, P0C | PASS |
| BR-028 | Mọi chuyển trạng thái phải được backend xác thực. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-029 | Không sử dụng điểm chất lượng giả lập. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-030 | Tài liệu và câu hỏi phải được kiểm soát quyền truy cập. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | FAIL |
| BR-031 | Phê duyệt phải kiểm tra đúng phiên bản đã được AI đánh giá. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-032 | Không được phê duyệt phiên bản đã bị thay đổi đồng thời. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |




~~~~mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> AI_EVALUATING
  AI_EVALUATING --> AI_FAILED
  AI_EVALUATING --> AI_VERIFIED
  AI_EVALUATING --> DRAFT
  AI_EVALUATING --> NEEDS_REVISION
  NEEDS_REVISION --> DRAFT
  AI_FAILED --> DRAFT
  AI_VERIFIED --> HUMAN_REVIEWING
  HUMAN_REVIEWING --> AI_VERIFIED
  HUMAN_REVIEWING --> COMPLETE
  HUMAN_REVIEWING --> NEEDS_REVISION
  HUMAN_REVIEWING --> REJECTED
  COMPLETE --> ARCHIVED
  REJECTED --> ARCHIVED
~~~~

Tách câu hỏi và dữ kiện được phép khỏi đáp án, giải thích, định danh nội bộ. Truy hồi độc lập, lưu v3_blind_attempts trước khi so key. Đối chiếu theo tương tác, tách mệnh đề đúng, lựa chọn nhiễu, từng cặp hoặc thứ tự. NLI đánh giá từng mệnh đề mà không tiết lộ vai trò đáp án. Tham chiếu phải trỏ về đoạn được cấp và nội dung trùng nguyên văn. Trích dẫn đúng là điều kiện cần. Chỉ số lexical overlap là chẩn đoán.

Bản sửa sau đối chứng giới hạn source_quote vào câu nhìn thấy hoặc NONE. Nhãn vận chuyển không thay được một span. Với cùng bản v2, lần sau trả SUPPORTED, tổng 87,74, D01 Critical và C06, E10, F04 Major. Worker tạo bản REFINED v3, lần đánh giá lại chưa đầy đủ. Không có cải thiện được công nhận. Mỗi lần sửa giữ cha, không ghi đè, tối đa hai vòng. HUMAN_EDITED trong dữ liệu thử là thao tác trình duyệt tự động. Chỉ giảng viên có quyền mới được claim, duyệt đúng version với khóa lạc quan và checklist.
