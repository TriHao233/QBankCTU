# INDEX DESIGN · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0, thêm hash và unique index cho rubric đang hoạt động. Trigger cấm UPDATE/DELETE trên bốn bảng lịch sử. Bản sao lưu trước nâng cấp đã phục hồi trong DB riêng. SHA tổng được tính trên từng hàng JSONB sắp theo ID ở 17 bảng, bao gồm khóa ngoại, báo cáo và snapshot. Không bao hàm mọi bảng xác thực. Restart PG, API và worker trên bộ thử giữ 19/19 blob. Recreate toàn stack giữ 10/10 blob demo. Không rollback bằng sửa lịch sử. Khi cần phục hồi, dừng ghi, khôi phục bản dump đã xác nhận cùng CAS vào môi trường tách biệt, đối chiếu hash rồi mới chuyển traffic.

DDL đã nạp trên DB tách biệt qbankctu_v31_ddl. PostgreSQL trả về 34 bảng v3_*, 64 FK và 6 trigger ứng dụng. Bộ đếm không bao gồm schema OIDC.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thiết kế Chỉ mục (Index Design)

| Bảng | Tên / Loại chỉ mục | Cột đánh chỉ mục | Mục đích tối ưu |
|---|---|---|---|
| `v3_chunk_embeddings` | HNSW Cosine (`vector_cosine_ops`) | `embedding` (`m=16, ef_construction=64`) | Truy xuất dense vector ANN dưới ~10ms trên quy mô học liệu đại học |
| `v3_document_chunks` | Composite B-Tree | `(document_version_id, chunk_tier, section_id)` | Lọc chặt phạm vi & mở rộng Parent-Child tức thời |
| `v3_jobs` | Partial Unique Index | `(idempotency_key) WHERE status IN ('QUEUED','RUNNING','RETRYING')` | Chống trùng job khi người dùng bấm gửi lặp hoặc mạng thử lại |
| `v3_jobs` | Composite Lease Index | `(status, lease_expires_at, priority DESC, created_at ASC)` | Tăng tốc `SELECT FOR UPDATE SKIP LOCKED` cho Worker Pool |
| `v3_evaluation_runs` | Composite B-Tree | `(question_version_id, created_at DESC)` | Truy xuất nhanh báo cáo đánh giá mới nhất của phiên bản hiện tại |
| `v3_question_bank_entries` | Composite B-Tree | `(subject_id, availability_status)` | Lọc kho câu hỏi `COMPLETE`+`ACTIVE` khi lập ma trận đề thi |
| `v3_exam_items` | Unique Composite | `(exam_version_id, position)` | Bảo toàn thứ tự duy nhất từng câu trong mỗi mã đề |
