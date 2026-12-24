# TRANSACTION BOUNDARIES · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0. Migration 0004_evaluation_batches thêm bảng các nhóm đã xác minh, khóa ngoại tới blind_attempts và trigger bảo vệ UPDATE/DELETE. Lưu request hash ràng buộc job, version, dữ liệu, model, prompt và rubric. Kiểm tra lại hash và nội dung khi khôi phục. Không tái sử dụng kết quả khác phiên bản, không sửa báo cáo cũ.

Sao lưu pg_dump dạng custom rồi khôi phục DB tách riêng. Kiểm tra 34 bảng v3 trước nâng cấp và 35 bảng khi restart, sắp theo biểu diễn JSONB của cả hàng, giữ ID, FK và nội dung. Không bao gồm schema phiên đăng nhập auth_oidc. So khớp 10 đối tượng CAS demo và 15 đối tượng bản thử theo khóa tham chiếu tài liệu và tệp xuất. Xem trạng thái chi tiết ở bảng hash và tệp 17.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Ranh giới Giao dịch (Transaction Boundaries)

1. **Lease & Fencing Job (`v3_jobs`):** Một giao dịch PostgreSQL ngắn thực hiện `SELECT ... FOR UPDATE SKIP LOCKED` -> tăng `fencing_token = fencing_token + 1` -> `UPDATE status = 'RUNNING', lease_expires_at = now() + interval`. **Tuyệt đối không giữ transaction DB mở trong lúc gọi LLM/OCR!**
2. **Hoàn tất Job (`complete`):** Giao dịch ngắn xác minh `WHERE job_id = %s AND fencing_token = %s` trước khi ghi kết quả và chuyển `COMPLETED` (ngăn split-brain từ worker đã hết hạn lease).
3. **Phê duyệt Human Review:** Một giao dịch ACID duy nhất: kiểm tra optimistic lock (`expected_version_number`) -> chèn `HumanReviewRecord` -> cập nhật `question_versions.status = 'COMPLETE'` -> upsert `v3_question_bank_entries` (`ACTIVE`, `active_approved_version_id`) -> ghi `v3_status_history` & `outbox_events`.
4. **Thu hồi tài liệu nguồn (`revoke_source_document_version`):** Giao dịch nguyên tử cập nhật trạng thái tài liệu và chuyển toàn bộ `v3_question_bank_entries` liên quan sang `SUSPENDED` kèm bản ghi `v3_question_suspensions`.
5. **Đóng băng Đề thi (`assemble_exam_from_bank`):** Chụp sâu toàn bộ `ExamSnapshotItem` và chèn `v3_exam_versions` + `v3_exam_items` trong một giao dịch duy nhất.
