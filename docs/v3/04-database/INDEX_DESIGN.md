# INDEX DESIGN · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0. Migration 0004_evaluation_batches thêm bảng các nhóm đã xác minh, khóa ngoại tới blind_attempts và trigger bảo vệ UPDATE/DELETE. Lưu request hash ràng buộc job, version, dữ liệu, model, prompt và rubric. Kiểm tra lại hash và nội dung khi khôi phục. Không tái sử dụng kết quả khác phiên bản, không sửa báo cáo cũ.

Sao lưu pg_dump dạng custom rồi khôi phục DB tách riêng. Kiểm tra 34 bảng v3 trước nâng cấp và 35 bảng khi restart, sắp theo biểu diễn JSONB của cả hàng, giữ ID, FK và nội dung. Không bao gồm schema phiên đăng nhập auth_oidc. So khớp 10 đối tượng CAS demo và 15 đối tượng bản thử theo khóa tham chiếu tài liệu và tệp xuất. Xem trạng thái chi tiết ở bảng hash và tệp 17.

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
