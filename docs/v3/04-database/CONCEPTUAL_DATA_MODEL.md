# CONCEPTUAL DATA MODEL · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0. Migration 0004_evaluation_batches thêm bảng các nhóm đã xác minh, khóa ngoại tới blind_attempts và trigger bảo vệ UPDATE/DELETE. Lưu request hash ràng buộc job, version, dữ liệu, model, prompt và rubric. Kiểm tra lại hash và nội dung khi khôi phục. Không tái sử dụng kết quả khác phiên bản, không sửa báo cáo cũ.

Sao lưu pg_dump dạng custom rồi khôi phục DB tách riêng. Kiểm tra 34 bảng v3 trước nâng cấp và 35 bảng khi restart, sắp theo biểu diễn JSONB của cả hàng, giữ ID, FK và nội dung. Không bao gồm schema phiên đăng nhập auth_oidc. So khớp 10 đối tượng CAS demo và 15 đối tượng bản thử theo khóa tham chiếu tài liệu và tệp xuất. Xem trạng thái chi tiết ở bảng hash và tệp 17.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Mô hình Dữ liệu Khái niệm (Conceptual Data Model)

Xem sơ đồ `D32` (`docs/v3/18-diagrams/svg/D32.svg`). Hệ thống gồm 8 miền thực thể chính:
1. **Identity & Access:** `users`, `roles`, `permissions`, `subject_members` (tách biệt Admin khỏi quy trình duyệt).
2. **Academic Catalog:** `org_units`, `programs`, `subjects`, `chapters`, `official_clos` (chuẩn đầu ra do đơn vị đào tạo định nghĩa).
3. **Document Intelligence:** `documents`, `v3_document_versions`, `v3_document_sections`, `v3_document_blocks`, `v3_source_spans`, `v3_extraction_issues`.
4. **Hybrid RAG Vector Store:** `v3_document_chunks` (PARENT & CHILD), `v3_chunk_embeddings` (`vector(1024)` HNSW).
5. **Knowledge & Blueprint:** `v3_knowledge_units`, `v3_concepts`, `v3_concept_relationships`, `v3_knowledge_evidence`, `v3_knowledge_clo_mappings`, `v3_generation_plans`, `v3_blueprint_items`, `v3_generation_attempts`.
6. **Dual-LLM Evaluation & QQAF:** `v3_qqaf_rubrics`, `v3_qqaf_rubric_versions`, `v3_qqaf_criteria`, `v3_qqaf_applicability`, `v3_model_profiles`, `v3_inference_runs`, `v3_evaluation_runs`, `v3_blind_solver_runs`, `v3_criterion_results`, `v3_evaluation_issues`.
7. **Human Review & Official Bank:** `v3_review_policies`, `question_versions`, `question_reviews`, `v3_question_bank_entries`, `v3_question_suspensions`.
8. **Exam & Operations:** `v3_exam_blueprints`, `v3_exam_versions`, `v3_exam_items`, `v3_exam_exports`, `v3_jobs`, `v3_processed_events`, `v3_status_history`, `outbox_events`.
