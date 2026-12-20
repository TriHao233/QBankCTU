# V3 BUSINESS RULE CATALOG · V3.1

[03_BUSINESS_SPECIFICATION](../review-package/03_BUSINESS_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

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
