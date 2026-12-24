# API CONTRACT · V3.1

[07_API_CONTRACT](../review-package/07_API_CONTRACT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| HTTP | Đường dẫn | Fonction | Ligne | Contrôles |
| --- | --- | --- | --- | --- |
| GET | /health/live | health_live | 101 | Xem dependency và service |
| GET | /health/ready | health_ready | 106 | Xem dependency và service |
| GET | /api/v3/auth/me | get_me | 94 | Bearer |
| GET | /api/v3/users | list_users | 110 | Bearer require_admin |
| GET | /api/v3/organizations | list_organizations | 134 | Bearer |
| POST | /api/v3/organizations | create_organization | 158 | Bearer require_admin |
| GET | /api/v3/programs | list_programs | 182 | Bearer |
| POST | /api/v3/programs | create_program | 200 | Bearer require_admin |
| GET | /api/v3/programs/{program_id}/plos | list_program_plos | 217 | Bearer |
| POST | /api/v3/programs/{program_id}/plos | create_program_plo | 236 | Bearer require_admin |
| GET | /api/v3/subjects | list_subjects | 254 | Bearer |
| POST | /api/v3/subjects | create_subject | 286 | Bearer require_admin |
| GET | /api/v3/subjects/{subject_id}/clos | list_subject_clos | 308 | Bearer require_subject_access |
| POST | /api/v3/subjects/{subject_id}/clos | create_subject_clo | 369 | Bearer require_subject_access |
| PATCH | /api/v3/subjects/{subject_id} | update_subject | 337 | Bearer require_admin |
| GET | /api/v3/subjects/{subject_id}/members | list_subject_members | 399 | Bearer require_subject_access |
| POST | /api/v3/subjects/{subject_id}/members | upsert_subject_member | 447 | Bearer require_admin |
| DELETE | /api/v3/subjects/{subject_id}/members/{user_id} | remove_subject_member | 482 | Bearer require_admin |
| POST | /api/v3/documents | upload_document | 513 | Bearer |
| GET | /api/v3/documents | list_documents | 537 | Bearer require_subject_access |
| GET | /api/v3/documents/{document_version_id}/download | download_document | 577 | Bearer require_subject_access |
| GET | /api/v3/documents/{document_version_id}/transcript | preview_transcript | 600 | Bearer |
| POST | /api/v3/documents/{document_version_id}/transcript | verify_transcript | 617 | Bearer |
| POST | /api/v3/documents/{document_version_id}/revoke | revoke_document | 630 | Bearer |
| GET | /api/v3/knowledge/{document_version_id} | get_knowledge_map | 642 | Bearer require_subject_access |
| POST | /api/v3/rag/retrieve | retrieve_evidence | 686 | Bearer require_subject_access |
| POST | /api/v3/generation-plans | create_plan | 734 | Bearer |
| POST | /api/v3/generation-jobs | enqueue_generation | 752 | Bearer require_subject_access, require_teacher |
| GET | /api/v3/rubrics/active | active_rubric | 798 | Bearer |
| GET | /api/v3/questions | list_questions | 803 | Bearer require_subject_access |
| GET | /api/v3/questions/{question_id} | get_question_detail | 863 | Bearer require_subject_access |
| POST | /api/v3/questions/{question_id}/evaluations | enqueue_evaluation | 972 | Bearer require_subject_access, require_teacher |
| POST | /api/v3/questions/{question_id}/versions | create_human_revision_endpoint | 1019 | Bearer require_subject_access, require_teacher |
| PATCH | /api/v3/questions/{question_id}/share-scope | update_question_share_scope | 1057 | Bearer require_subject_access, require_teacher |
| POST | /api/v3/questions/{question_id}/archive | archive_question | 1081 | Bearer require_subject_access, require_teacher |
| POST | /api/v3/reviews/{question_id}/claim | claim_review_endpoint | 1112 | Bearer |
| POST | /api/v3/reviews/{question_id}/decision | submit_review_endpoint | 1138 | Bearer |
| GET | /api/v3/question-bank | get_official_bank | 1165 | Bearer |
| POST | /api/v3/exams | create_exam | 1180 | Bearer |
| GET | /api/v3/exams | list_exams | 1191 | Bearer require_subject_access |
| GET | /api/v3/exams/{exam_id} | get_exam_detail | 1231 | Bearer require_exam_content |
| POST | /api/v3/exams/{exam_id}/exports | export_exam_endpoint | 1270 | Bearer |
| GET | /api/v3/exams/{exam_id}/exports | list_exam_exports | 1304 | Bearer require_exam_content |
| GET | /api/v3/exams/{exam_id}/exports/{export_id}/download | download_exam_export | 1339 | Bearer require_exam_content |
| GET | /api/v3/jobs | list_jobs | 1384 | Bearer |
| GET | /api/v3/jobs/{job_id} | get_job_status | 1416 | Bearer |
| POST | /api/v3/jobs/{job_id}/cancel | cancel_job_endpoint | 1449 | Bearer |
| GET | /api/v3/jobs/{job_id}/events | stream_job_events | 1466 | Bearer |
| GET | /api/v3/audit-logs | list_audit_logs | 1550 | Bearer require_admin |
| GET | /api/v3/admin/system | get_system_capabilities | 1577 | Bearer |
