# API CONTRACT · V3.1

[07_API_CONTRACT](../review-package/07_API_CONTRACT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| HTTP | Chemin | Fonction | Ligne | Contrôles |
| --- | --- | --- | --- | --- |
| GET | /health/live | health_live | 107 | Xem dependency và service |
| GET | /health/ready | health_ready | 112 | Xem dependency và service |
| GET | /api/v3/auth/me | get_me | 93 | Bearer  |
| GET | /api/v3/users | list_users | 104 | Bearer require_admin |
| GET | /api/v3/organizations | list_organizations | 119 | Bearer  |
| POST | /api/v3/organizations | create_organization | 135 | Bearer require_admin |
| GET | /api/v3/programs | list_programs | 157 | Bearer  |
| POST | /api/v3/programs | create_program | 172 | Bearer require_admin |
| GET | /api/v3/programs/{program_id}/plos | list_program_plos | 187 | Bearer  |
| POST | /api/v3/programs/{program_id}/plos | create_program_plo | 202 | Bearer require_admin |
| GET | /api/v3/subjects | list_subjects | 220 | Bearer  |
| POST | /api/v3/subjects | create_subject | 252 | Bearer require_admin |
| GET | /api/v3/subjects/{subject_id}/clos | list_subject_clos | 266 | Bearer require_subject_access |
| POST | /api/v3/subjects/{subject_id}/clos | create_subject_clo | 327 | Bearer require_subject_access |
| PATCH | /api/v3/subjects/{subject_id} | update_subject | 295 | Bearer require_admin |
| GET | /api/v3/subjects/{subject_id}/members | list_subject_members | 357 | Bearer require_subject_access |
| POST | /api/v3/subjects/{subject_id}/members | upsert_subject_member | 405 | Bearer require_admin |
| DELETE | /api/v3/subjects/{subject_id}/members/{user_id} | remove_subject_member | 440 | Bearer require_admin |
| POST | /api/v3/documents | upload_document | 471 | Bearer  |
| GET | /api/v3/documents | list_documents | 495 | Bearer require_subject_access |
| GET | /api/v3/documents/{document_version_id}/download | download_document | 535 | Bearer require_subject_access |
| GET | /api/v3/documents/{document_version_id}/transcript | preview_transcript | 558 | Bearer  |
| POST | /api/v3/documents/{document_version_id}/transcript | verify_transcript | 575 | Bearer  |
| POST | /api/v3/documents/{document_version_id}/revoke | revoke_document | 588 | Bearer  |
| GET | /api/v3/knowledge/{document_version_id} | get_knowledge_map | 600 | Bearer require_subject_access |
| POST | /api/v3/rag/retrieve | retrieve_evidence | 644 | Bearer require_subject_access |
| POST | /api/v3/generation-plans | create_plan | 692 | Bearer  |
| POST | /api/v3/generation-jobs | enqueue_generation | 710 | Bearer require_subject_access, require_teacher |
| GET | /api/v3/rubrics/active | active_rubric | 756 | Bearer  |
| GET | /api/v3/questions | list_questions | 761 | Bearer require_subject_access |
| GET | /api/v3/questions/{question_id} | get_question_detail | 811 | Bearer require_subject_access |
| POST | /api/v3/questions/{question_id}/evaluations | enqueue_evaluation | 918 | Bearer require_subject_access, require_teacher |
| POST | /api/v3/questions/{question_id}/versions | create_human_revision_endpoint | 965 | Bearer require_subject_access, require_teacher |
| PATCH | /api/v3/questions/{question_id}/share-scope | update_question_share_scope | 1003 | Bearer require_subject_access, require_teacher |
| POST | /api/v3/questions/{question_id}/archive | archive_question | 1027 | Bearer require_subject_access, require_teacher |
| POST | /api/v3/reviews/{question_id}/claim | claim_review_endpoint | 1058 | Bearer  |
| POST | /api/v3/reviews/{question_id}/decision | submit_review_endpoint | 1084 | Bearer  |
| GET | /api/v3/question-bank | get_official_bank | 1111 | Bearer  |
| POST | /api/v3/exams | create_exam | 1126 | Bearer  |
| GET | /api/v3/exams | list_exams | 1137 | Bearer require_subject_access |
| GET | /api/v3/exams/{exam_id} | get_exam_detail | 1174 | Bearer require_subject_access |
| POST | /api/v3/exams/{exam_id}/exports | export_exam_endpoint | 1213 | Bearer  |
| GET | /api/v3/exams/{exam_id}/exports | list_exam_exports | 1247 | Bearer require_subject_access |
| GET | /api/v3/exams/{exam_id}/exports/{export_id}/download | download_exam_export | 1282 | Bearer require_subject_access |
| GET | /api/v3/jobs | list_jobs | 1318 | Bearer  |
| GET | /api/v3/jobs/{job_id} | get_job_status | 1346 | Bearer  |
| POST | /api/v3/jobs/{job_id}/cancel | cancel_job_endpoint | 1374 | Bearer  |
| GET | /api/v3/jobs/{job_id}/events | stream_job_events | 1390 | Bearer  |
| GET | /api/v3/audit-logs | list_audit_logs | 1463 | Bearer require_admin |
| GET | /api/v3/admin/system | get_system_capabilities | 1490 | Bearer  |
