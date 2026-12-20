# V3 DATABASE SCHEMA · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0, thêm hash và unique index cho rubric đang hoạt động. Trigger cấm UPDATE/DELETE trên bốn bảng lịch sử. Bản sao lưu trước nâng cấp đã phục hồi trong DB riêng. SHA tổng được tính trên từng hàng JSONB sắp theo ID ở 17 bảng, bao gồm khóa ngoại, báo cáo và snapshot. Không bao hàm mọi bảng xác thực. Restart PG, API và worker trên bộ thử giữ 19/19 blob. Recreate toàn stack giữ 10/10 blob demo. Không rollback bằng sửa lịch sử. Khi cần phục hồi, dừng ghi, khôi phục bản dump đã xác nhận cùng CAS vào môi trường tách biệt, đối chiếu hash rồi mới chuyển traffic.

DDL đã nạp trên DB tách biệt qbankctu_v31_ddl. PostgreSQL trả về 34 bảng v3_*, 64 FK và 6 trigger ứng dụng. Bộ đếm không bao gồm schema OIDC.


~~~~mermaid
erDiagram
  v3_users |o--o{ v3_audit_logs : actor_user_id
  v3_question_versions ||--o{ v3_bank_entries : approved_version_id
  v3_evaluation_runs ||--o{ v3_bank_entries : evaluation_run_id
  v3_human_reviews ||--o{ v3_bank_entries : human_review_id
  v3_questions ||--o| v3_bank_entries : question_id
  v3_subjects ||--o{ v3_bank_entries : subject_id
  v3_jobs ||--o{ v3_blind_attempts : job_id
  v3_question_versions ||--o{ v3_blind_attempts : version_id
  v3_subjects ||--o{ v3_chapters : subject_id
  v3_document_versions ||--o{ v3_chunks : document_version_id
  v3_chunks |o--o{ v3_chunks : parent_chunk_id
  v3_subjects ||--o{ v3_chunks : subject_id
  v3_subjects ||--o{ v3_clos : subject_id
  v3_evaluation_runs ||--o{ v3_criterion_results : evaluation_run_id
  v3_documents ||--o{ v3_document_versions : document_id
  v3_subjects ||--o{ v3_document_versions : subject_id
  v3_users ||--o{ v3_documents : owner_user_id
  v3_subjects ||--o{ v3_documents : subject_id
  v3_question_versions ||--o{ v3_evaluation_runs : question_version_id
  v3_rubric_versions ||--o{ v3_evaluation_runs : rubric_version_id
  v3_users ||--o{ v3_exam_exports : created_by_user_id
  v3_exams ||--o{ v3_exam_exports : exam_id
  v3_exam_variants |o--o{ v3_exam_exports : variant_id
  v3_exams ||--o{ v3_exam_items : exam_id
  v3_question_versions ||--o{ v3_exam_items : question_version_id
  v3_exams ||--o{ v3_exam_variants : exam_id
  v3_users ||--o{ v3_exams : created_by_user_id
  v3_subjects ||--o{ v3_exams : subject_id
  v3_users ||--o{ v3_external_identities : user_id
  v3_document_versions ||--o{ v3_extraction_issues : document_version_id
  v3_users ||--o{ v3_generation_plans : created_by_user_id
  v3_document_versions ||--o{ v3_generation_plans : document_version_id
  v3_subjects ||--o{ v3_generation_plans : subject_id
  v3_evaluation_runs ||--o{ v3_human_reviews : evaluation_run_id
  v3_question_versions ||--o{ v3_human_reviews : question_version_id
  v3_users ||--o{ v3_human_reviews : reviewer_user_id
  v3_jobs ||--o{ v3_job_events : job_id
  v3_users ||--o{ v3_jobs : requested_by_user_id
  v3_subjects |o--o{ v3_jobs : subject_id
  v3_document_versions ||--o{ v3_knowledge_units : document_version_id
  v3_subjects ||--o{ v3_knowledge_units : subject_id
  v3_org_units |o--o{ v3_org_units : parent_id
  v3_programs ||--o{ v3_plos : program_id
  v3_org_units |o--o{ v3_programs : org_unit_id
  v3_question_versions ||--o{ v3_question_evidence : question_version_id
  v3_source_spans ||--o{ v3_question_evidence : source_span_id
  v3_clos |o--o{ v3_question_versions : approved_clo_id
  v3_users |o--o{ v3_question_versions : claimed_by_user_id
  v3_users ||--o{ v3_question_versions : created_by_user_id
  v3_clos |o--o{ v3_question_versions : evaluated_clo_id
  v3_question_versions |o--o{ v3_question_versions : parent_version_id
  v3_clos |o--o{ v3_question_versions : proposed_clo_id
  v3_questions ||--o{ v3_question_versions : question_id
  v3_clos |o--o{ v3_question_versions : requested_clo_id
  v3_users ||--o{ v3_questions : author_user_id
  v3_document_versions ||--o{ v3_questions : document_version_id
  v3_subjects ||--o{ v3_questions : subject_id
  v3_document_versions ||--o{ v3_source_spans : document_version_id
  v3_subjects ||--o{ v3_source_spans : subject_id
  v3_subjects ||--o{ v3_subject_memberships : subject_id
  v3_users ||--o{ v3_subject_memberships : user_id
  v3_org_units |o--o{ v3_subjects : org_unit_id
  v3_programs |o--o{ v3_subjects : program_id
  v3_org_units |o--o{ v3_users : org_unit_id
~~~~
