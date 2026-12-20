# EXCEPTION FLOW CATALOG · V3.1

[03_BUSINESS_SPECIFICATION](../review-package/03_BUSINESS_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Chủ thể | Trách nhiệm |
| --- | --- |
| Administration | Org, chương trình, học phần và giám sát. Quyền quản trị không thay vai trò giảng viên. |
| Giảng viên | Truy cập trong phạm vi học phần. Sửa và kiểm định lại yêu cầu tác giả hoặc phụ trách. Phê duyệt cần claim và checklist. |
| Worker | Chạy với job có chủ thể và phạm vi, kiểm tra fencing_token và hạn thuê khi ghi. |
| AI | Sinh đề xuất, tìm bằng chứng và chấm. Không được chuyển sang COMPLETE. |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Danh mục Luồng Ngoại lệ (Exception Flow Catalog)

| Mã ngoại lệ | Tình huống kích hoạt | Hành vi Fail-Closed của Hệ thống | HTTP / Trạng thái | Kiểm thử xác minh |
|---|---|---|---|---|
| `EX-01` | Tệp tải lên giả mạo đuôi / ZIP-bomb | Từ chối ngay tại upload boundary (`validate_upload_magic_bytes`) | `400 Bad Request` | `test_sec11_upload_magic_bytes_and_zip_bomb_validation` |
| `EX-02` | Tài liệu rỗng hoặc trang scan không đọc được | Ghi `ExtractionIssue`, đánh dấu `evidence_eligible=False`, không tự suy diễn | `REQUIRES_REVIEW` / `FAILED` | `test_unreadable_block_flagged_and_lecturer_ocr_edit_creates_new_version` |
| `EX-03` | Ràng buộc Blueprint xung đột (VD: đòi Bloom 6 cho MCQ hoặc vượt sức chứa KU) | Trả `INFEASIBLE` hoặc `PARTIALLY_FEASIBLE` kèm danh sách xung đột & đề xuất | `422` / `INFEASIBLE` | `test_blueprint_solver_feasible_infeasible_and_partial` |
| `EX-04` | Generator bịa mã bằng chứng (`E99`) | Từ chối `REJECTED_FABRICATED_CITATION`; cấm tự động đổi mã trích dẫn | `REJECTED_FABRICATED_CITATION` | `test_evidence_first_generator_rejects_fabricated_citation_and_duplicates` |
| `EX-05` | Evaluator cấu hình trùng model hoặc trùng họ với Generator | Ném `EvaluatorIndependenceError` trước khi gọi inference | `400` / Exception | `test_cross_family_dual_llm_independence_enforced` |
| `EX-06` | Blind Solver giải ra đáp án khác Generator key hoặc báo `AMBIGUOUS` | Chặn Hard Quality Gate (`A02 FAIL`), **không** tự sửa đáp án Generator | `NEEDS_REVISION` / `AI_FAILED` | `test_full_six_stage_pipeline_ai_verified_and_blind_disagreement` |
| `EX-07` | CRAG không tìm thấy bằng chứng trong phạm vi học phần | Đánh dấu `INSUFFICIENT_EVIDENCE` (`B01 UNKNOWN`, chặn Gate), **không** gán `CONTRADICTED` | `UNKNOWN` (Gate FAIL) | `test_corrective_retrieval_distinguishes_sufficient_insufficient_contradictory` |
| `EX-08` | Model timeout / OOM / JSON lỗi khi đánh giá | Job chuyển `RETRYING` -> `DEAD_LETTER`; không gán nhãn câu hỏi sai chuyên môn | Job `RETRYING`/`DEAD_LETTER` | `test_fenced_job_queue_idempotency_takeover_and_dead_letter` |
| `EX-09` | Hai giảng viên cùng claim hoặc duyệt phiên bản cũ | Optimistic lock từ chối với `ConcurrencyConflictError` | `409 Conflict` | `test_review_lifecycle_blocks_ai_and_human_bypasses_sod_admin_concurrency_and_unchecked_checklist` |
| `EX-10` | Định dạng xuất đề không hỗ trợ loại câu (VD: `TYPE-06` -> `MOODLE_GIFT`) | Trả `BLOCKED_INCOMPATIBLE` liệt kê câu vi phạm; cấm chuyển đổi mất ngữ nghĩa chấm | `BLOCKED_INCOMPATIBLE` | `test_exam_assembly_blocks_draft_preserves_snapshots_shuffles_safely_and_enforces_export_matrix` |
