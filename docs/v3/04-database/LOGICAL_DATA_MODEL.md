# LOGICAL DATA MODEL · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0. Migration 0004_evaluation_batches thêm bảng các nhóm đã xác minh, khóa ngoại tới blind_attempts và trigger bảo vệ UPDATE/DELETE. Lưu request hash ràng buộc job, version, dữ liệu, model, prompt và rubric. Kiểm tra lại hash và nội dung khi khôi phục. Không tái sử dụng kết quả khác phiên bản, không sửa báo cáo cũ.

Sao lưu pg_dump dạng custom rồi khôi phục DB tách riêng. Kiểm tra 34 bảng v3 trước nâng cấp và 35 bảng khi restart, sắp theo biểu diễn JSONB của cả hàng, giữ ID, FK và nội dung. Không bao gồm schema phiên đăng nhập auth_oidc. So khớp 10 đối tượng CAS demo và 15 đối tượng bản thử theo khóa tham chiếu tài liệu và tệp xuất. Xem trạng thái chi tiết ở bảng hash và tệp 17.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Mô hình Dữ liệu Logic (Logical Data Model)

Xem sơ đồ `D33`, `D35`, `D36`, `D37`, `D38` và từ điển đầy đủ 419 cột tại `docs/v3/04-database/DATA_DICTIONARY.csv`.
Các ràng buộc toàn vẹn logic trọng yếu:
- **Ràng buộc 1 — Bất biến phiên bản:** `v3_document_versions`, `question_versions`, `v3_evaluation_runs`, `v3_blind_solver_runs` và `v3_exam_items` là bản ghi chỉ-thêm (append-only); mọi sửa đổi tạo bản ghi mới.
- **Ràng buộc 2 — Tách bạch Availability:** `v3_question_bank_entries.availability_status` (`ACTIVE`/`SUSPENDED`/`ARCHIVED`) độc lập với trạng thái phiên bản đang biên tập.
- **Ràng buộc 3 — Truy vết bằng chứng:** Mọi `v3_knowledge_evidence` và trích dẫn câu hỏi phải tham chiếu hợp lệ đến `v3_source_spans.span_id` kèm `content_hash` SHA-256.
- **Ràng buộc 4 — Độ khó thực nghiệm:** `empirical_difficulty` luôn cho phép `NULL` và bị ràng buộc giữ `NULL` khi chưa có dữ liệu bài làm người học.
