# LOGICAL DATA MODEL · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0, thêm hash và unique index cho rubric đang hoạt động. Trigger cấm UPDATE/DELETE trên bốn bảng lịch sử. Bản sao lưu trước nâng cấp đã phục hồi trong DB riêng. SHA tổng được tính trên từng hàng JSONB sắp theo ID ở 17 bảng, bao gồm khóa ngoại, báo cáo và snapshot. Không bao hàm mọi bảng xác thực. Restart PG, API và worker trên bộ thử giữ 19/19 blob. Recreate toàn stack giữ 10/10 blob demo. Không rollback bằng sửa lịch sử. Khi cần phục hồi, dừng ghi, khôi phục bản dump đã xác nhận cùng CAS vào môi trường tách biệt, đối chiếu hash rồi mới chuyển traffic.

DDL đã nạp trên DB tách biệt qbankctu_v31_ddl. PostgreSQL trả về 34 bảng v3_*, 64 FK và 6 trigger ứng dụng. Bộ đếm không bao gồm schema OIDC.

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
