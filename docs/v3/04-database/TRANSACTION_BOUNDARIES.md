# TRANSACTION BOUNDARIES · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0, thêm hash và unique index cho rubric đang hoạt động. Trigger cấm UPDATE/DELETE trên bốn bảng lịch sử. Bản sao lưu trước nâng cấp đã phục hồi trong DB riêng. SHA tổng được tính trên từng hàng JSONB sắp theo ID ở 17 bảng, bao gồm khóa ngoại, báo cáo và snapshot. Không bao hàm mọi bảng xác thực. Restart PG, API và worker trên bộ thử giữ 19/19 blob. Recreate toàn stack giữ 10/10 blob demo. Không rollback bằng sửa lịch sử. Khi cần phục hồi, dừng ghi, khôi phục bản dump đã xác nhận cùng CAS vào môi trường tách biệt, đối chiếu hash rồi mới chuyển traffic.

DDL đã nạp trên DB tách biệt qbankctu_v31_ddl. PostgreSQL trả về 34 bảng v3_*, 64 FK và 6 trigger ứng dụng. Bộ đếm không bao gồm schema OIDC.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Ranh giới Giao dịch (Transaction Boundaries)

1. **Lease & Fencing Job (`v3_jobs`):** Một giao dịch PostgreSQL ngắn thực hiện `SELECT ... FOR UPDATE SKIP LOCKED` -> tăng `fencing_token = fencing_token + 1` -> `UPDATE status = 'RUNNING', lease_expires_at = now() + interval`. **Tuyệt đối không giữ transaction DB mở trong lúc gọi LLM/OCR!**
2. **Hoàn tất Job (`complete`):** Giao dịch ngắn xác minh `WHERE job_id = %s AND fencing_token = %s` trước khi ghi kết quả và chuyển `COMPLETED` (ngăn split-brain từ worker đã hết hạn lease).
3. **Phê duyệt Human Review:** Một giao dịch ACID duy nhất: kiểm tra optimistic lock (`expected_version_number`) -> chèn `HumanReviewRecord` -> cập nhật `question_versions.status = 'COMPLETE'` -> upsert `v3_question_bank_entries` (`ACTIVE`, `active_approved_version_id`) -> ghi `v3_status_history` & `outbox_events`.
4. **Thu hồi tài liệu nguồn (`revoke_source_document_version`):** Giao dịch nguyên tử cập nhật trạng thái tài liệu và chuyển toàn bộ `v3_question_bank_entries` liên quan sang `SUSPENDED` kèm bản ghi `v3_question_suspensions`.
5. **Đóng băng Đề thi (`assemble_exam_from_bank`):** Chụp sâu toàn bộ `ExamSnapshotItem` và chèn `v3_exam_versions` + `v3_exam_items` trong một giao dịch duy nhất.
