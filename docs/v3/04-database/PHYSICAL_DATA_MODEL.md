# PHYSICAL DATA MODEL · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0. Migration 0004_evaluation_batches thêm bảng các nhóm đã xác minh, khóa ngoại tới blind_attempts và trigger bảo vệ UPDATE/DELETE. Lưu request hash ràng buộc job, version, dữ liệu, model, prompt và rubric. Kiểm tra lại hash và nội dung khi khôi phục. Không tái sử dụng kết quả khác phiên bản, không sửa báo cáo cũ.

Sao lưu pg_dump dạng custom rồi khôi phục DB tách riêng. Kiểm tra 34 bảng v3 trước nâng cấp và 35 bảng khi restart, sắp theo biểu diễn JSONB của cả hàng, giữ ID, FK và nội dung. Không bao gồm schema phiên đăng nhập auth_oidc. So khớp 10 đối tượng CAS demo và 15 đối tượng bản thử theo khóa tham chiếu tài liệu và tệp xuất. Xem trạng thái chi tiết ở bảng hash và tệp 17.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Mô hình Dữ liệu Vật lý (Physical Data Model)

Xem sơ đồ `D34` và DDL SQL đầy đủ tại `docs/v3/04-database/DATABASE_SCHEMA.sql` (tổng hợp trực tiếp từ `backend/db/migrations/0026..0029`):
- **Migration `0026_v3_pgvector_and_document_intelligence.sql`:** Kích hoạt `CREATE EXTENSION IF NOT EXISTS vector`, tạo bảng `v3_document_versions`, `v3_document_sections`, `v3_document_blocks`, `v3_source_spans`, `v3_extraction_issues`, `v3_document_chunks`, `v3_chunk_embeddings` (`vector(1024)`), `v3_jobs` (`fencing_token BIGINT`), `v3_processed_events`, `v3_status_history`.
- **Migration `0027_v3_knowledge_and_blueprint.sql`:** Tạo `v3_knowledge_units`, `v3_concepts`, `v3_concept_relationships`, `v3_knowledge_evidence`, `v3_knowledge_clo_mappings`, `v3_generation_plans`, `v3_blueprint_items`, `v3_generation_attempts`.
- **Migration `0028_v3_qqaf_evaluation_and_review.sql`:** Tạo bảng rubric QQAF, `v3_model_profiles`, `v3_inference_runs`, `v3_evaluation_runs`, `v3_blind_solver_runs`, `v3_criterion_results`, `v3_evaluation_issues`, `v3_review_policies`, `v3_question_bank_entries`, `v3_question_suspensions`.
- **Migration `0029_v3_exam_blueprints_and_exports.sql`:** Tạo `v3_exam_blueprints`, `v3_exam_versions`, `v3_exam_items`, `v3_exam_exports`, các chỉ mục lưu trữ retention và mở rộng trạng thái `DEAD_LETTER` cho `outbox_events`.
