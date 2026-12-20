# 07 API CONTRACT

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

REST /api/v3 qua http://localhost:8080. OIDC http://localhost:8085. Các endpoint health ở gốc phục vụ probe nội bộ. Mã 202 trả URL trạng thái và sự kiện. SSE dùng Authorization và Last-Event-ID, không đặt token trong URL. 401 sai danh tính, 403 sai quyền, 404 thiếu tài nguyên, 409 xung đột, 422 sai dữ liệu hoặc không tương thích. Bảng ghi kiểm tra trực tiếp trong handler. Quyền tài nguyên còn được kiểm tra trong dịch vụ.

| HTTP | Đường dẫn | Hàm | Dòng | Kiểm tra |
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


~~~~json
{
  "openapi": "3.1.0",
  "info": {
    "title": "QBankCTU V3 Final API",
    "description": "Dual-LLM Human-in-the-loop Question Bank & Assessment Platform (Single Authoritative /api/v3 Namespace)",
    "version": "3.0.0"
  },
  "paths": {
    "/health/live": {
      "get": {
        "tags": [
          "Health"
        ],
        "summary": "Health Live",
        "operationId": "health_live_health_live_get",
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "additionalProperties": {
                    "type": "string"
                  },
                  "type": "object",
                  "title": "Response Health Live Health Live Get"
                }
              }
            }
          }
        }
      }
    },
    "/health/ready": {
      "get": {
        "tags": [
          "Health"
        ],
        "summary": "Health Ready",
        "operationId": "health_ready_health_ready_get",
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {}
              }
            }
          }
        }
      }
    },
    "/api/v3/auth/me": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Get Me",
        "operationId": "get_me_api_v3_auth_me_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Get Me Api V3 Auth Me Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/users": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Users",
        "operationId": "list_users_api_v3_users_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Users Api V3 Users Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/organizations": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Organizations",
        "operationId": "list_organizations_api_v3_organizations_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Organizations Api V3 Organizations Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Organization",
        "operationId": "create_organization_api_v3_organizations_post",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/CreateOrgUnitPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Organization Api V3 Organizations Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/programs": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Programs",
        "operationId": "list_programs_api_v3_programs_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Programs Api V3 Programs Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Program",
        "operationId": "create_program_api_v3_programs_post",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/CreateProgramPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Program Api V3 Programs Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/programs/{program_id}/plos": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Program Plos",
        "operationId": "list_program_plos_api_v3_programs__program_id__plos_get",
        "parameters": [
          {
            "name": "program_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Program Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Program Plos Api V3 Programs  Program Id  Plos Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Program Plo",
        "operationId": "create_program_plo_api_v3_programs__program_id__plos_post",
        "parameters": [
          {
            "name": "program_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Program Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/CreatePLOPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Program Plo Api V3 Programs  Program Id  Plos Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/subjects": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Subjects",
        "operationId": "list_subjects_api_v3_subjects_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Subjects Api V3 Subjects Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Subject",
        "operationId": "create_subject_api_v3_subjects_post",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/CreateSubjectPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Subject Api V3 Subjects Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/subjects/{subject_id}/clos": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Subject Clos",
        "operationId": "list_subject_clos_api_v3_subjects__subject_id__clos_get",
        "parameters": [
          {
            "name": "subject_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Subject Clos Api V3 Subjects  Subject Id  Clos Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Subject Clo",
        "operationId": "create_subject_clo_api_v3_subjects__subject_id__clos_post",
        "parameters": [
          {
            "name": "subject_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/CreateCLOPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Subject Clo Api V3 Subjects  Subject Id  Clos Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/subjects/{subject_id}": {
      "patch": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Update Subject",
        "operationId": "update_subject_api_v3_subjects__subject_id__patch",
        "parameters": [
          {
            "name": "subject_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/UpdateSubjectPayload"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Update Subject Api V3 Subjects  Subject Id  Patch"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/subjects/{subject_id}/members": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Subject Members",
        "operationId": "list_subject_members_api_v3_subjects__subject_id__members_get",
        "parameters": [
          {
            "name": "subject_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Subject Members Api V3 Subjects  Subject Id  Members Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Upsert Subject Member",
        "operationId": "upsert_subject_member_api_v3_subjects__subject_id__members_post",
        "parameters": [
          {
            "name": "subject_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/UpsertSubjectMemberPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Upsert Subject Member Api V3 Subjects  Subject Id  Members Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/subjects/{subject_id}/members/{user_id}": {
      "delete": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Remove Subject Member",
        "operationId": "remove_subject_member_api_v3_subjects__subject_id__members__user_id__delete",
        "parameters": [
          {
            "name": "subject_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Subject Id"
            }
          },
          {
            "name": "user_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "User Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Remove Subject Member Api V3 Subjects  Subject Id  Members  User Id  Delete"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/documents": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Upload Document",
        "operationId": "upload_document_api_v3_documents_post",
        "parameters": [
          {
            "name": "Idempotency-Key",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Idempotency-Key"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "multipart/form-data": {
              "schema": {
                "$ref": "#/components/schemas/Body_upload_document_api_v3_documents_post"
              }
            }
          }
        },
        "responses": {
          "202": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Upload Document Api V3 Documents Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Documents",
        "operationId": "list_documents_api_v3_documents_get",
        "parameters": [
          {
            "name": "subject_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Documents Api V3 Documents Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/documents/{document_version_id}/download": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Download Document",
        "operationId": "download_document_api_v3_documents__document_version_id__download_get",
        "parameters": [
          {
            "name": "document_version_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Document Version Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {}
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/documents/{document_version_id}/transcript": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Preview Transcript",
        "operationId": "preview_transcript_api_v3_documents__document_version_id__transcript_get",
        "parameters": [
          {
            "name": "document_version_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Document Version Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Preview Transcript Api V3 Documents  Document Version Id  Transcript Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Verify Transcript",
        "operationId": "verify_transcript_api_v3_documents__document_version_id__transcript_post",
        "parameters": [
          {
            "name": "document_version_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Document Version Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/TranscriptConfirmation"
              }
            }
          }
        },
        "responses": {
          "202": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": {
                    "type": "string"
                  },
                  "title": "Response Verify Transcript Api V3 Documents  Document Version Id  Transcript Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/documents/{document_version_id}/revoke": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Revoke Document",
        "operationId": "revoke_document_api_v3_documents__document_version_id__revoke_post",
        "parameters": [
          {
            "name": "document_version_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Document Version Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/RevokePayload"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Revoke Document Api V3 Documents  Document Version Id  Revoke Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/knowledge/{document_version_id}": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Get Knowledge Map",
        "operationId": "get_knowledge_map_api_v3_knowledge__document_version_id__get",
        "parameters": [
          {
            "name": "document_version_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Document Version Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Get Knowledge Map Api V3 Knowledge  Document Version Id  Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/rag/retrieve": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Retrieve Evidence",
        "operationId": "retrieve_evidence_api_v3_rag_retrieve_post",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/RetrievePayload"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Retrieve Evidence Api V3 Rag Retrieve Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/generation-plans": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Plan",
        "operationId": "create_plan_api_v3_generation_plans_post",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/BlueprintRequest"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Plan Api V3 Generation Plans Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/generation-jobs": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Enqueue Generation",
        "operationId": "enqueue_generation_api_v3_generation_jobs_post",
        "parameters": [
          {
            "name": "Idempotency-Key",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Idempotency-Key"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/EnqueueGenerationPayload"
              }
            }
          }
        },
        "responses": {
          "202": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Enqueue Generation Api V3 Generation Jobs Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/rubrics/active": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Active Rubric",
        "operationId": "active_rubric_api_v3_rubrics_active_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Active Rubric Api V3 Rubrics Active Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/questions": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Questions",
        "operationId": "list_questions_api_v3_questions_get",
        "parameters": [
          {
            "name": "subject_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Subject Id"
            }
          },
          {
            "name": "lifecycle_status",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Lifecycle Status"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Questions Api V3 Questions Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/questions/{question_id}": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Get Question Detail",
        "operationId": "get_question_detail_api_v3_questions__question_id__get",
        "parameters": [
          {
            "name": "question_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Question Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Get Question Detail Api V3 Questions  Question Id  Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/questions/{question_id}/evaluations": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Enqueue Evaluation",
        "operationId": "enqueue_evaluation_api_v3_questions__question_id__evaluations_post",
        "parameters": [
          {
            "name": "question_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Question Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/EvaluateTriggerPayload"
              }
            }
          }
        },
        "responses": {
          "202": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Enqueue Evaluation Api V3 Questions  Question Id  Evaluations Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/questions/{question_id}/versions": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Human Revision Endpoint",
        "operationId": "create_human_revision_endpoint_api_v3_questions__question_id__versions_post",
        "parameters": [
          {
            "name": "question_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Question Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ReviseQuestionPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Human Revision Endpoint Api V3 Questions  Question Id  Versions Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/questions/{question_id}/share-scope": {
      "patch": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Update Question Share Scope",
        "operationId": "update_question_share_scope_api_v3_questions__question_id__share_scope_patch",
        "parameters": [
          {
            "name": "question_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Question Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ShareScopePayload"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Update Question Share Scope Api V3 Questions  Question Id  Share Scope Patch"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/questions/{question_id}/archive": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Archive Question",
        "operationId": "archive_question_api_v3_questions__question_id__archive_post",
        "parameters": [
          {
            "name": "question_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Question Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Archive Question Api V3 Questions  Question Id  Archive Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/reviews/{question_id}/claim": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Claim Review Endpoint",
        "operationId": "claim_review_endpoint_api_v3_reviews__question_id__claim_post",
        "parameters": [
          {
            "name": "question_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Question Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ClaimReviewPayload"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Claim Review Endpoint Api V3 Reviews  Question Id  Claim Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/reviews/{question_id}/decision": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Submit Review Endpoint",
        "operationId": "submit_review_endpoint_api_v3_reviews__question_id__decision_post",
        "parameters": [
          {
            "name": "question_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Question Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/SubmitReviewPayload"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Submit Review Endpoint Api V3 Reviews  Question Id  Decision Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/question-bank": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Get Official Bank",
        "operationId": "get_official_bank_api_v3_question_bank_get",
        "parameters": [
          {
            "name": "subject_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Get Official Bank Api V3 Question Bank Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/exams": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Create Exam",
        "operationId": "create_exam_api_v3_exams_post",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/AssembleExamPayload"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Create Exam Api V3 Exams Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Exams",
        "operationId": "list_exams_api_v3_exams_get",
        "parameters": [
          {
            "name": "subject_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Subject Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Exams Api V3 Exams Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/exams/{exam_id}": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Get Exam Detail",
        "operationId": "get_exam_detail_api_v3_exams__exam_id__get",
        "parameters": [
          {
            "name": "exam_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Exam Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Get Exam Detail Api V3 Exams  Exam Id  Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/exams/{exam_id}/exports": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Export Exam Endpoint",
        "operationId": "export_exam_endpoint_api_v3_exams__exam_id__exports_post",
        "parameters": [
          {
            "name": "exam_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Exam Id"
            }
          },
          {
            "name": "Idempotency-Key",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Idempotency-Key"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ExportExamPayload"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Export Exam Endpoint Api V3 Exams  Exam Id  Exports Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Exam Exports",
        "operationId": "list_exam_exports_api_v3_exams__exam_id__exports_get",
        "parameters": [
          {
            "name": "exam_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Exam Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Exam Exports Api V3 Exams  Exam Id  Exports Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/exams/{exam_id}/exports/{export_id}/download": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Download Exam Export",
        "operationId": "download_exam_export_api_v3_exams__exam_id__exports__export_id__download_get",
        "parameters": [
          {
            "name": "exam_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Exam Id"
            }
          },
          {
            "name": "export_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Export Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {}
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/jobs": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Jobs",
        "operationId": "list_jobs_api_v3_jobs_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Jobs Api V3 Jobs Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/jobs/{job_id}": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Get Job Status",
        "operationId": "get_job_status_api_v3_jobs__job_id__get",
        "parameters": [
          {
            "name": "job_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Job Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Get Job Status Api V3 Jobs  Job Id  Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/jobs/{job_id}/cancel": {
      "post": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Cancel Job Endpoint",
        "operationId": "cancel_job_endpoint_api_v3_jobs__job_id__cancel_post",
        "parameters": [
          {
            "name": "job_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Job Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Cancel Job Endpoint Api V3 Jobs  Job Id  Cancel Post"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/jobs/{job_id}/events": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Stream Job Events",
        "description": "Real Persistent SSE endpoint streaming PostgreSQL `v3_job_events` with Last-Event-ID replay & heartbeats (FIX-12).",
        "operationId": "stream_job_events_api_v3_jobs__job_id__events_get",
        "parameters": [
          {
            "name": "job_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Job Id"
            }
          },
          {
            "name": "after_id",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "minimum": 0,
              "default": 0,
              "title": "After Id"
            }
          },
          {
            "name": "Last-Event-ID",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Last-Event-Id"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {}
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/audit-logs": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "List Audit Logs",
        "operationId": "list_audit_logs_api_v3_audit_logs_get",
        "parameters": [
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 500,
              "minimum": 1,
              "default": 100,
              "title": "Limit"
            }
          },
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Audit Logs Api V3 Audit Logs Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v3/admin/system": {
      "get": {
        "tags": [
          "QBankCTU V3 Final"
        ],
        "summary": "Get System Capabilities",
        "operationId": "get_system_capabilities_api_v3_admin_system_get",
        "parameters": [
          {
            "name": "authorization",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Authorization"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response Get System Capabilities Api V3 Admin System Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    }
  },
  "components": {
    "schemas": {
      "AssembleExamPayload": {
        "properties": {
          "request": {
            "$ref": "#/components/schemas/ExamBlueprintRequest"
          },
          "variant_codes": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Variant Codes"
          }
        },
        "type": "object",
        "required": [
          "request"
        ],
        "title": "AssembleExamPayload"
      },
      "BlueprintRequest": {
        "properties": {
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "total_questions": {
            "type": "integer",
            "maximum": 200.0,
            "minimum": 1.0,
            "title": "Total Questions"
          },
          "allowed_question_types": {
            "items": {
              "type": "string",
              "enum": [
                "TYPE-01",
                "TYPE-02",
                "TYPE-03",
                "TYPE-04",
                "TYPE-05",
                "TYPE-06",
                "TYPE-07"
              ]
            },
            "type": "array",
            "title": "Allowed Question Types"
          },
          "allowed_section_ids": {
            "anyOf": [
              {
                "items": {
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "title": "Allowed Section Ids"
          },
          "type_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "propertyNames": {
              "enum": [
                "TYPE-01",
                "TYPE-02",
                "TYPE-03",
                "TYPE-04",
                "TYPE-05",
                "TYPE-06",
                "TYPE-07"
              ]
            },
            "type": "object",
            "title": "Type Quotas"
          },
          "bloom_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "type": "object",
            "title": "Bloom Quotas"
          },
          "difficulty_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "propertyNames": {
              "enum": [
                "EASY",
                "MEDIUM",
                "HARD"
              ]
            },
            "type": "object",
            "title": "Difficulty Quotas"
          },
          "clo_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "type": "object",
            "title": "Clo Quotas"
          },
          "default_score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Default Score Weight",
            "default": 1.0
          },
          "max_questions_per_ku": {
            "anyOf": [
              {
                "type": "integer",
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Max Questions Per Ku"
          },
          "allow_partial": {
            "type": "boolean",
            "title": "Allow Partial",
            "default": false
          }
        },
        "type": "object",
        "required": [
          "subject_id",
          "document_version_id",
          "total_questions"
        ],
        "title": "BlueprintRequest"
      },
      "Body_upload_document_api_v3_documents_post": {
        "properties": {
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "title": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Title"
          },
          "file": {
            "type": "string",
            "format": "binary",
            "title": "File"
          }
        },
        "type": "object",
        "required": [
          "subject_id",
          "file"
        ],
        "title": "Body_upload_document_api_v3_documents_post"
      },
      "ChoiceOption": {
        "properties": {
          "option_id": {
            "type": "string",
            "title": "Option Id"
          },
          "text": {
            "type": "string",
            "minLength": 1,
            "title": "Text"
          },
          "rationale": {
            "type": "string",
            "title": "Rationale",
            "default": ""
          },
          "distractor_strategy": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Distractor Strategy"
          }
        },
        "type": "object",
        "required": [
          "option_id",
          "text"
        ],
        "title": "ChoiceOption"
      },
      "ClaimReviewPayload": {
        "properties": {
          "expected_lock_version": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Expected Lock Version"
          }
        },
        "type": "object",
        "required": [
          "expected_lock_version"
        ],
        "title": "ClaimReviewPayload"
      },
      "CreateCLOPayload": {
        "properties": {
          "code": {
            "type": "string",
            "maxLength": 32,
            "minLength": 2,
            "title": "Code"
          },
          "description": {
            "type": "string",
            "minLength": 5,
            "title": "Description"
          },
          "bloom_target_min": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Bloom Target Min",
            "default": 1
          },
          "bloom_target_max": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Bloom Target Max",
            "default": 4
          },
          "keywords": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Keywords"
          }
        },
        "type": "object",
        "required": [
          "code",
          "description"
        ],
        "title": "CreateCLOPayload"
      },
      "CreateOrgUnitPayload": {
        "properties": {
          "code": {
            "type": "string",
            "maxLength": 64,
            "minLength": 2,
            "title": "Code"
          },
          "name": {
            "type": "string",
            "maxLength": 255,
            "minLength": 2,
            "title": "Name"
          },
          "unit_type": {
            "type": "string",
            "title": "Unit Type",
            "default": "DEPARTMENT"
          },
          "parent_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Parent Id"
          }
        },
        "type": "object",
        "required": [
          "code",
          "name"
        ],
        "title": "CreateOrgUnitPayload"
      },
      "CreatePLOPayload": {
        "properties": {
          "code": {
            "type": "string",
            "maxLength": 32,
            "minLength": 2,
            "title": "Code"
          },
          "description": {
            "type": "string",
            "minLength": 5,
            "title": "Description"
          }
        },
        "type": "object",
        "required": [
          "code",
          "description"
        ],
        "title": "CreatePLOPayload"
      },
      "CreateProgramPayload": {
        "properties": {
          "code": {
            "type": "string",
            "maxLength": 64,
            "minLength": 2,
            "title": "Code"
          },
          "name": {
            "type": "string",
            "maxLength": 255,
            "minLength": 2,
            "title": "Name"
          },
          "org_unit_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Org Unit Id"
          }
        },
        "type": "object",
        "required": [
          "code",
          "name"
        ],
        "title": "CreateProgramPayload"
      },
      "CreateSubjectPayload": {
        "properties": {
          "code": {
            "type": "string",
            "maxLength": 64,
            "minLength": 2,
            "title": "Code"
          },
          "name": {
            "type": "string",
            "maxLength": 255,
            "minLength": 2,
            "title": "Name"
          },
          "program_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Program Id"
          },
          "org_unit_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Org Unit Id"
          }
        },
        "type": "object",
        "required": [
          "code",
          "name"
        ],
        "title": "CreateSubjectPayload"
      },
      "EnqueueGenerationPayload": {
        "properties": {
          "plan_id": {
            "type": "string",
            "title": "Plan Id"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "auto_evaluate": {
            "type": "boolean",
            "title": "Auto Evaluate",
            "default": true
          },
          "enable_refinement": {
            "type": "boolean",
            "title": "Enable Refinement",
            "default": true
          }
        },
        "type": "object",
        "required": [
          "plan_id"
        ],
        "title": "EnqueueGenerationPayload"
      },
      "EvaluateTriggerPayload": {
        "properties": {
          "enable_refinement": {
            "type": "boolean",
            "title": "Enable Refinement",
            "default": true
          }
        },
        "type": "object",
        "title": "EvaluateTriggerPayload"
      },
      "ExamBlueprintRequest": {
        "properties": {
          "exam_id": {
            "type": "string",
            "title": "Exam Id"
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "title": {
            "type": "string",
            "title": "Title"
          },
          "total_questions": {
            "type": "integer",
            "maximum": 200.0,
            "minimum": 1.0,
            "title": "Total Questions"
          },
          "target_total_score": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Target Total Score",
            "default": 10.0
          },
          "type_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "propertyNames": {
              "enum": [
                "TYPE-01",
                "TYPE-02",
                "TYPE-03",
                "TYPE-04",
                "TYPE-05",
                "TYPE-06",
                "TYPE-07"
              ]
            },
            "type": "object",
            "title": "Type Quotas"
          },
          "bloom_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "type": "object",
            "title": "Bloom Quotas"
          },
          "difficulty_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "propertyNames": {
              "enum": [
                "EASY",
                "MEDIUM",
                "HARD"
              ]
            },
            "type": "object",
            "title": "Difficulty Quotas"
          },
          "clo_quotas": {
            "additionalProperties": {
              "type": "integer"
            },
            "type": "object",
            "title": "Clo Quotas"
          },
          "exclude_question_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "uniqueItems": true,
            "title": "Exclude Question Ids"
          }
        },
        "type": "object",
        "required": [
          "exam_id",
          "subject_id",
          "title",
          "total_questions"
        ],
        "title": "ExamBlueprintRequest"
      },
      "ExportExamPayload": {
        "properties": {
          "export_format": {
            "type": "string",
            "title": "Export Format",
            "default": "PDF"
          },
          "variant_code": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Variant Code"
          },
          "variant_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Variant Id"
          }
        },
        "type": "object",
        "title": "ExportExamPayload"
      },
      "FillInTheBlankQuestion": {
        "properties": {
          "question_id": {
            "type": "string",
            "title": "Question Id"
          },
          "version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Version Number",
            "default": 1
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "blueprint_item_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Blueprint Item Id"
          },
          "knowledge_unit_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Knowledge Unit Ids"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "stem": {
            "type": "string",
            "minLength": 5,
            "title": "Stem"
          },
          "explanation": {
            "type": "string",
            "minLength": 5,
            "title": "Explanation"
          },
          "source_evidence_handles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Evidence Handles"
          },
          "resolved_evidences": {
            "items": {
              "$ref": "#/components/schemas/ResolvedEvidenceRef"
            },
            "type": "array",
            "title": "Resolved Evidences"
          },
          "requested_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Requested Bloom Level"
          },
          "generated_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Generated Bloom Level"
          },
          "evaluated_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Bloom Level"
          },
          "approved_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Bloom Level"
          },
          "bloom_evaluation_reason": {
            "type": "string",
            "title": "Bloom Evaluation Reason",
            "default": ""
          },
          "knowledge_dimension": {
            "type": "string",
            "enum": [
              "FACTUAL",
              "CONCEPTUAL",
              "PROCEDURAL",
              "METACOGNITIVE"
            ],
            "title": "Knowledge Dimension",
            "default": "CONCEPTUAL"
          },
          "requested_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Requested Clo Id"
          },
          "proposed_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Proposed Clo Id"
          },
          "evaluated_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Clo Id"
          },
          "approved_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Clo Id"
          },
          "predicted_difficulty": {
            "type": "string",
            "enum": [
              "EASY",
              "MEDIUM",
              "HARD"
            ],
            "title": "Predicted Difficulty",
            "default": "MEDIUM"
          },
          "empirical_difficulty": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Empirical Difficulty"
          },
          "score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Score Weight",
            "default": 1.0
          },
          "shuffle_locked": {
            "type": "boolean",
            "title": "Shuffle Locked",
            "default": false
          },
          "generation_metadata": {
            "additionalProperties": true,
            "type": "object",
            "title": "Generation Metadata"
          },
          "question_type": {
            "type": "string",
            "const": "TYPE-04",
            "title": "Question Type",
            "default": "TYPE-04"
          },
          "interaction_mode": {
            "type": "string",
            "enum": [
              "constructed_response",
              "gap_match"
            ],
            "title": "Interaction Mode",
            "default": "constructed_response"
          },
          "accepted_answers": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Accepted Answers"
          },
          "normalization_policy": {
            "$ref": "#/components/schemas/NormalizationPolicy"
          },
          "word_bank": {
            "anyOf": [
              {
                "items": {
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "title": "Word Bank"
          }
        },
        "type": "object",
        "required": [
          "question_id",
          "subject_id",
          "document_version_id",
          "knowledge_unit_ids",
          "stem",
          "explanation",
          "source_evidence_handles",
          "requested_bloom_level",
          "generated_bloom_level",
          "accepted_answers"
        ],
        "title": "FillInTheBlankQuestion"
      },
      "HTTPValidationError": {
        "properties": {
          "detail": {
            "items": {
              "$ref": "#/components/schemas/ValidationError"
            },
            "type": "array",
            "title": "Detail"
          }
        },
        "type": "object",
        "title": "HTTPValidationError"
      },
      "MatchingItem": {
        "properties": {
          "item_id": {
            "type": "string",
            "title": "Item Id"
          },
          "text": {
            "type": "string",
            "minLength": 1,
            "title": "Text"
          }
        },
        "type": "object",
        "required": [
          "item_id",
          "text"
        ],
        "title": "MatchingItem"
      },
      "MatchingQuestion": {
        "properties": {
          "question_id": {
            "type": "string",
            "title": "Question Id"
          },
          "version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Version Number",
            "default": 1
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "blueprint_item_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Blueprint Item Id"
          },
          "knowledge_unit_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Knowledge Unit Ids"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "stem": {
            "type": "string",
            "minLength": 5,
            "title": "Stem"
          },
          "explanation": {
            "type": "string",
            "minLength": 5,
            "title": "Explanation"
          },
          "source_evidence_handles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Evidence Handles"
          },
          "resolved_evidences": {
            "items": {
              "$ref": "#/components/schemas/ResolvedEvidenceRef"
            },
            "type": "array",
            "title": "Resolved Evidences"
          },
          "requested_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Requested Bloom Level"
          },
          "generated_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Generated Bloom Level"
          },
          "evaluated_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Bloom Level"
          },
          "approved_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Bloom Level"
          },
          "bloom_evaluation_reason": {
            "type": "string",
            "title": "Bloom Evaluation Reason",
            "default": ""
          },
          "knowledge_dimension": {
            "type": "string",
            "enum": [
              "FACTUAL",
              "CONCEPTUAL",
              "PROCEDURAL",
              "METACOGNITIVE"
            ],
            "title": "Knowledge Dimension",
            "default": "CONCEPTUAL"
          },
          "requested_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Requested Clo Id"
          },
          "proposed_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Proposed Clo Id"
          },
          "evaluated_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Clo Id"
          },
          "approved_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Clo Id"
          },
          "predicted_difficulty": {
            "type": "string",
            "enum": [
              "EASY",
              "MEDIUM",
              "HARD"
            ],
            "title": "Predicted Difficulty",
            "default": "MEDIUM"
          },
          "empirical_difficulty": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Empirical Difficulty"
          },
          "score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Score Weight",
            "default": 1.0
          },
          "shuffle_locked": {
            "type": "boolean",
            "title": "Shuffle Locked",
            "default": false
          },
          "generation_metadata": {
            "additionalProperties": true,
            "type": "object",
            "title": "Generation Metadata"
          },
          "question_type": {
            "type": "string",
            "const": "TYPE-05",
            "title": "Question Type",
            "default": "TYPE-05"
          },
          "left_items": {
            "items": {
              "$ref": "#/components/schemas/MatchingItem"
            },
            "type": "array",
            "minItems": 2,
            "title": "Left Items"
          },
          "right_items": {
            "items": {
              "$ref": "#/components/schemas/MatchingItem"
            },
            "type": "array",
            "minItems": 2,
            "title": "Right Items"
          },
          "correct_pairs": {
            "additionalProperties": {
              "type": "string"
            },
            "type": "object",
            "minProperties": 2,
            "title": "Correct Pairs"
          },
          "allow_reuse": {
            "type": "boolean",
            "title": "Allow Reuse",
            "default": false
          }
        },
        "type": "object",
        "required": [
          "question_id",
          "subject_id",
          "document_version_id",
          "knowledge_unit_ids",
          "stem",
          "explanation",
          "source_evidence_handles",
          "requested_bloom_level",
          "generated_bloom_level",
          "left_items",
          "right_items",
          "correct_pairs"
        ],
        "title": "MatchingQuestion"
      },
      "MultipleResponseQuestion": {
        "properties": {
          "question_id": {
            "type": "string",
            "title": "Question Id"
          },
          "version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Version Number",
            "default": 1
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "blueprint_item_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Blueprint Item Id"
          },
          "knowledge_unit_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Knowledge Unit Ids"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "stem": {
            "type": "string",
            "minLength": 5,
            "title": "Stem"
          },
          "explanation": {
            "type": "string",
            "minLength": 5,
            "title": "Explanation"
          },
          "source_evidence_handles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Evidence Handles"
          },
          "resolved_evidences": {
            "items": {
              "$ref": "#/components/schemas/ResolvedEvidenceRef"
            },
            "type": "array",
            "title": "Resolved Evidences"
          },
          "requested_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Requested Bloom Level"
          },
          "generated_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Generated Bloom Level"
          },
          "evaluated_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Bloom Level"
          },
          "approved_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Bloom Level"
          },
          "bloom_evaluation_reason": {
            "type": "string",
            "title": "Bloom Evaluation Reason",
            "default": ""
          },
          "knowledge_dimension": {
            "type": "string",
            "enum": [
              "FACTUAL",
              "CONCEPTUAL",
              "PROCEDURAL",
              "METACOGNITIVE"
            ],
            "title": "Knowledge Dimension",
            "default": "CONCEPTUAL"
          },
          "requested_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Requested Clo Id"
          },
          "proposed_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Proposed Clo Id"
          },
          "evaluated_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Clo Id"
          },
          "approved_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Clo Id"
          },
          "predicted_difficulty": {
            "type": "string",
            "enum": [
              "EASY",
              "MEDIUM",
              "HARD"
            ],
            "title": "Predicted Difficulty",
            "default": "MEDIUM"
          },
          "empirical_difficulty": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Empirical Difficulty"
          },
          "score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Score Weight",
            "default": 1.0
          },
          "shuffle_locked": {
            "type": "boolean",
            "title": "Shuffle Locked",
            "default": false
          },
          "generation_metadata": {
            "additionalProperties": true,
            "type": "object",
            "title": "Generation Metadata"
          },
          "question_type": {
            "type": "string",
            "const": "TYPE-02",
            "title": "Question Type",
            "default": "TYPE-02"
          },
          "options": {
            "items": {
              "$ref": "#/components/schemas/ChoiceOption"
            },
            "type": "array",
            "maxItems": 8,
            "minItems": 3,
            "title": "Options"
          },
          "correct_option_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 2,
            "title": "Correct Option Ids"
          },
          "scoring_policy": {
            "type": "string",
            "enum": [
              "ALL_OR_NOTHING",
              "PARTIAL_CREDIT_NO_PENALTY",
              "PARTIAL_CREDIT_WITH_PENALTY"
            ],
            "title": "Scoring Policy",
            "default": "PARTIAL_CREDIT_WITH_PENALTY"
          },
          "min_correct_policy": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Min Correct Policy",
            "default": 2
          }
        },
        "type": "object",
        "required": [
          "question_id",
          "subject_id",
          "document_version_id",
          "knowledge_unit_ids",
          "stem",
          "explanation",
          "source_evidence_handles",
          "requested_bloom_level",
          "generated_bloom_level",
          "options",
          "correct_option_ids"
        ],
        "title": "MultipleResponseQuestion"
      },
      "NormalizationPolicy": {
        "properties": {
          "case_sensitive": {
            "type": "boolean",
            "title": "Case Sensitive",
            "default": false
          },
          "strip_whitespace": {
            "type": "boolean",
            "title": "Strip Whitespace",
            "default": true
          },
          "ignore_punctuation": {
            "type": "boolean",
            "title": "Ignore Punctuation",
            "default": true
          },
          "normalize_unicode_nfc": {
            "type": "boolean",
            "title": "Normalize Unicode Nfc",
            "default": true
          },
          "numeric_tolerance": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Numeric Tolerance"
          },
          "unit_equivalents": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Unit Equivalents"
          }
        },
        "type": "object",
        "title": "NormalizationPolicy"
      },
      "OrderingQuestion": {
        "properties": {
          "question_id": {
            "type": "string",
            "title": "Question Id"
          },
          "version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Version Number",
            "default": 1
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "blueprint_item_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Blueprint Item Id"
          },
          "knowledge_unit_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Knowledge Unit Ids"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "stem": {
            "type": "string",
            "minLength": 5,
            "title": "Stem"
          },
          "explanation": {
            "type": "string",
            "minLength": 5,
            "title": "Explanation"
          },
          "source_evidence_handles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Evidence Handles"
          },
          "resolved_evidences": {
            "items": {
              "$ref": "#/components/schemas/ResolvedEvidenceRef"
            },
            "type": "array",
            "title": "Resolved Evidences"
          },
          "requested_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Requested Bloom Level"
          },
          "generated_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Generated Bloom Level"
          },
          "evaluated_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Bloom Level"
          },
          "approved_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Bloom Level"
          },
          "bloom_evaluation_reason": {
            "type": "string",
            "title": "Bloom Evaluation Reason",
            "default": ""
          },
          "knowledge_dimension": {
            "type": "string",
            "enum": [
              "FACTUAL",
              "CONCEPTUAL",
              "PROCEDURAL",
              "METACOGNITIVE"
            ],
            "title": "Knowledge Dimension",
            "default": "CONCEPTUAL"
          },
          "requested_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Requested Clo Id"
          },
          "proposed_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Proposed Clo Id"
          },
          "evaluated_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Clo Id"
          },
          "approved_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Clo Id"
          },
          "predicted_difficulty": {
            "type": "string",
            "enum": [
              "EASY",
              "MEDIUM",
              "HARD"
            ],
            "title": "Predicted Difficulty",
            "default": "MEDIUM"
          },
          "empirical_difficulty": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Empirical Difficulty"
          },
          "score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Score Weight",
            "default": 1.0
          },
          "shuffle_locked": {
            "type": "boolean",
            "title": "Shuffle Locked",
            "default": false
          },
          "generation_metadata": {
            "additionalProperties": true,
            "type": "object",
            "title": "Generation Metadata"
          },
          "question_type": {
            "type": "string",
            "const": "TYPE-06",
            "title": "Question Type",
            "default": "TYPE-06"
          },
          "items": {
            "items": {
              "$ref": "#/components/schemas/MatchingItem"
            },
            "type": "array",
            "minItems": 3,
            "title": "Items"
          },
          "correct_order": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 3,
            "title": "Correct Order"
          },
          "accepted_permutations": {
            "items": {
              "items": {
                "type": "string"
              },
              "type": "array"
            },
            "type": "array",
            "title": "Accepted Permutations"
          },
          "precedence_constraints": {
            "items": {
              "prefixItems": [
                {
                  "type": "string"
                },
                {
                  "type": "string"
                }
              ],
              "type": "array",
              "maxItems": 2,
              "minItems": 2
            },
            "type": "array",
            "title": "Precedence Constraints"
          }
        },
        "type": "object",
        "required": [
          "question_id",
          "subject_id",
          "document_version_id",
          "knowledge_unit_ids",
          "stem",
          "explanation",
          "source_evidence_handles",
          "requested_bloom_level",
          "generated_bloom_level",
          "items",
          "correct_order"
        ],
        "title": "OrderingQuestion"
      },
      "ResolvedEvidenceRef": {
        "properties": {
          "handle": {
            "type": "string",
            "title": "Handle"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "block_id": {
            "type": "string",
            "title": "Block Id"
          },
          "chunk_id": {
            "type": "string",
            "title": "Chunk Id"
          },
          "source_span_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Span Ids"
          },
          "exact_source_text": {
            "type": "string",
            "title": "Exact Source Text"
          },
          "content_hash": {
            "type": "string",
            "title": "Content Hash"
          },
          "page_numbers": {
            "items": {
              "type": "integer"
            },
            "type": "array",
            "title": "Page Numbers"
          }
        },
        "type": "object",
        "required": [
          "handle",
          "document_version_id",
          "block_id",
          "chunk_id",
          "source_span_ids",
          "exact_source_text",
          "content_hash"
        ],
        "title": "ResolvedEvidenceRef"
      },
      "RetrievePayload": {
        "properties": {
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Document Version Ids"
          },
          "query": {
            "type": "string",
            "minLength": 2,
            "title": "Query"
          },
          "top_k": {
            "type": "integer",
            "maximum": 20.0,
            "minimum": 1.0,
            "title": "Top K",
            "default": 5
          },
          "mode": {
            "type": "string",
            "title": "Mode",
            "default": "hierarchical_hybrid"
          }
        },
        "type": "object",
        "required": [
          "subject_id",
          "document_version_ids",
          "query"
        ],
        "title": "RetrievePayload"
      },
      "ReviseQuestionPayload": {
        "properties": {
          "expected_lock_version": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Expected Lock Version"
          },
          "updated_question": {
            "oneOf": [
              {
                "$ref": "#/components/schemas/SingleBestAnswerQuestion"
              },
              {
                "$ref": "#/components/schemas/MultipleResponseQuestion"
              },
              {
                "$ref": "#/components/schemas/TrueFalseQuestion"
              },
              {
                "$ref": "#/components/schemas/FillInTheBlankQuestion"
              },
              {
                "$ref": "#/components/schemas/MatchingQuestion"
              },
              {
                "$ref": "#/components/schemas/OrderingQuestion"
              },
              {
                "$ref": "#/components/schemas/ScenarioBasedQuestion"
              }
            ],
            "title": "Updated Question",
            "discriminator": {
              "propertyName": "question_type",
              "mapping": {
                "TYPE-01": "#/components/schemas/SingleBestAnswerQuestion",
                "TYPE-02": "#/components/schemas/MultipleResponseQuestion",
                "TYPE-03": "#/components/schemas/TrueFalseQuestion",
                "TYPE-04": "#/components/schemas/FillInTheBlankQuestion",
                "TYPE-05": "#/components/schemas/MatchingQuestion",
                "TYPE-06": "#/components/schemas/OrderingQuestion",
                "TYPE-07": "#/components/schemas/ScenarioBasedQuestion"
              }
            }
          }
        },
        "type": "object",
        "required": [
          "expected_lock_version",
          "updated_question"
        ],
        "title": "ReviseQuestionPayload"
      },
      "RevokePayload": {
        "properties": {
          "reason": {
            "type": "string",
            "minLength": 5,
            "title": "Reason"
          }
        },
        "type": "object",
        "required": [
          "reason"
        ],
        "title": "RevokePayload"
      },
      "ScenarioBasedQuestion": {
        "properties": {
          "question_id": {
            "type": "string",
            "title": "Question Id"
          },
          "version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Version Number",
            "default": 1
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "blueprint_item_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Blueprint Item Id"
          },
          "knowledge_unit_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Knowledge Unit Ids"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "stem": {
            "type": "string",
            "minLength": 5,
            "title": "Stem"
          },
          "explanation": {
            "type": "string",
            "minLength": 5,
            "title": "Explanation"
          },
          "source_evidence_handles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Evidence Handles"
          },
          "resolved_evidences": {
            "items": {
              "$ref": "#/components/schemas/ResolvedEvidenceRef"
            },
            "type": "array",
            "title": "Resolved Evidences"
          },
          "requested_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Requested Bloom Level"
          },
          "generated_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Generated Bloom Level"
          },
          "evaluated_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Bloom Level"
          },
          "approved_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Bloom Level"
          },
          "bloom_evaluation_reason": {
            "type": "string",
            "title": "Bloom Evaluation Reason",
            "default": ""
          },
          "knowledge_dimension": {
            "type": "string",
            "enum": [
              "FACTUAL",
              "CONCEPTUAL",
              "PROCEDURAL",
              "METACOGNITIVE"
            ],
            "title": "Knowledge Dimension",
            "default": "CONCEPTUAL"
          },
          "requested_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Requested Clo Id"
          },
          "proposed_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Proposed Clo Id"
          },
          "evaluated_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Clo Id"
          },
          "approved_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Clo Id"
          },
          "predicted_difficulty": {
            "type": "string",
            "enum": [
              "EASY",
              "MEDIUM",
              "HARD"
            ],
            "title": "Predicted Difficulty",
            "default": "MEDIUM"
          },
          "empirical_difficulty": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Empirical Difficulty"
          },
          "score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Score Weight",
            "default": 1.0
          },
          "shuffle_locked": {
            "type": "boolean",
            "title": "Shuffle Locked",
            "default": false
          },
          "generation_metadata": {
            "additionalProperties": true,
            "type": "object",
            "title": "Generation Metadata"
          },
          "question_type": {
            "type": "string",
            "const": "TYPE-07",
            "title": "Question Type",
            "default": "TYPE-07"
          },
          "stimulus": {
            "type": "string",
            "minLength": 20,
            "title": "Stimulus"
          },
          "response_interaction": {
            "type": "string",
            "enum": [
              "single_choice",
              "multiple_response"
            ],
            "title": "Response Interaction",
            "default": "single_choice"
          },
          "options": {
            "items": {
              "$ref": "#/components/schemas/ChoiceOption"
            },
            "type": "array",
            "maxItems": 8,
            "minItems": 3,
            "title": "Options"
          },
          "correct_option_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Correct Option Ids"
          }
        },
        "type": "object",
        "required": [
          "question_id",
          "subject_id",
          "document_version_id",
          "knowledge_unit_ids",
          "stem",
          "explanation",
          "source_evidence_handles",
          "requested_bloom_level",
          "generated_bloom_level",
          "stimulus",
          "options",
          "correct_option_ids"
        ],
        "title": "ScenarioBasedQuestion"
      },
      "ShareScopePayload": {
        "properties": {
          "share_scope": {
            "type": "string",
            "title": "Share Scope"
          }
        },
        "type": "object",
        "required": [
          "share_scope"
        ],
        "title": "ShareScopePayload"
      },
      "SingleBestAnswerQuestion": {
        "properties": {
          "question_id": {
            "type": "string",
            "title": "Question Id"
          },
          "version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Version Number",
            "default": 1
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "blueprint_item_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Blueprint Item Id"
          },
          "knowledge_unit_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Knowledge Unit Ids"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "stem": {
            "type": "string",
            "minLength": 5,
            "title": "Stem"
          },
          "explanation": {
            "type": "string",
            "minLength": 5,
            "title": "Explanation"
          },
          "source_evidence_handles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Evidence Handles"
          },
          "resolved_evidences": {
            "items": {
              "$ref": "#/components/schemas/ResolvedEvidenceRef"
            },
            "type": "array",
            "title": "Resolved Evidences"
          },
          "requested_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Requested Bloom Level"
          },
          "generated_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Generated Bloom Level"
          },
          "evaluated_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Bloom Level"
          },
          "approved_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Bloom Level"
          },
          "bloom_evaluation_reason": {
            "type": "string",
            "title": "Bloom Evaluation Reason",
            "default": ""
          },
          "knowledge_dimension": {
            "type": "string",
            "enum": [
              "FACTUAL",
              "CONCEPTUAL",
              "PROCEDURAL",
              "METACOGNITIVE"
            ],
            "title": "Knowledge Dimension",
            "default": "CONCEPTUAL"
          },
          "requested_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Requested Clo Id"
          },
          "proposed_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Proposed Clo Id"
          },
          "evaluated_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Clo Id"
          },
          "approved_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Clo Id"
          },
          "predicted_difficulty": {
            "type": "string",
            "enum": [
              "EASY",
              "MEDIUM",
              "HARD"
            ],
            "title": "Predicted Difficulty",
            "default": "MEDIUM"
          },
          "empirical_difficulty": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Empirical Difficulty"
          },
          "score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Score Weight",
            "default": 1.0
          },
          "shuffle_locked": {
            "type": "boolean",
            "title": "Shuffle Locked",
            "default": false
          },
          "generation_metadata": {
            "additionalProperties": true,
            "type": "object",
            "title": "Generation Metadata"
          },
          "question_type": {
            "type": "string",
            "const": "TYPE-01",
            "title": "Question Type",
            "default": "TYPE-01"
          },
          "options": {
            "items": {
              "$ref": "#/components/schemas/ChoiceOption"
            },
            "type": "array",
            "maxItems": 6,
            "minItems": 3,
            "title": "Options"
          },
          "correct_option_id": {
            "type": "string",
            "title": "Correct Option Id"
          }
        },
        "type": "object",
        "required": [
          "question_id",
          "subject_id",
          "document_version_id",
          "knowledge_unit_ids",
          "stem",
          "explanation",
          "source_evidence_handles",
          "requested_bloom_level",
          "generated_bloom_level",
          "options",
          "correct_option_id"
        ],
        "title": "SingleBestAnswerQuestion"
      },
      "SubmitReviewPayload": {
        "properties": {
          "expected_lock_version": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Expected Lock Version"
          },
          "expected_version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Expected Version Number"
          },
          "decision": {
            "type": "string",
            "title": "Decision"
          },
          "checklist": {
            "additionalProperties": {
              "type": "boolean"
            },
            "type": "object",
            "title": "Checklist"
          },
          "comment": {
            "type": "string",
            "title": "Comment",
            "default": ""
          },
          "rejection_reason": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Rejection Reason"
          }
        },
        "type": "object",
        "required": [
          "expected_lock_version",
          "expected_version_number",
          "decision"
        ],
        "title": "SubmitReviewPayload"
      },
      "TranscriptConfirmation": {
        "properties": {
          "expected_sha256": {
            "type": "string",
            "pattern": "^[a-f0-9]{64}$",
            "title": "Expected Sha256"
          },
          "transcript": {
            "type": "string",
            "maxLength": 2000000,
            "minLength": 1,
            "title": "Transcript"
          },
          "reason": {
            "type": "string",
            "maxLength": 500,
            "minLength": 5,
            "title": "Reason"
          },
          "confirmed": {
            "type": "boolean",
            "const": true,
            "title": "Confirmed"
          }
        },
        "type": "object",
        "required": [
          "expected_sha256",
          "transcript",
          "reason",
          "confirmed"
        ],
        "title": "TranscriptConfirmation"
      },
      "TrueFalseQuestion": {
        "properties": {
          "question_id": {
            "type": "string",
            "title": "Question Id"
          },
          "version_number": {
            "type": "integer",
            "minimum": 1.0,
            "title": "Version Number",
            "default": 1
          },
          "subject_id": {
            "type": "string",
            "title": "Subject Id"
          },
          "document_version_id": {
            "type": "string",
            "title": "Document Version Id"
          },
          "blueprint_item_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Blueprint Item Id"
          },
          "knowledge_unit_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Knowledge Unit Ids"
          },
          "language": {
            "type": "string",
            "enum": [
              "vi",
              "en"
            ],
            "title": "Language",
            "default": "vi"
          },
          "stem": {
            "type": "string",
            "minLength": 5,
            "title": "Stem"
          },
          "explanation": {
            "type": "string",
            "minLength": 5,
            "title": "Explanation"
          },
          "source_evidence_handles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Source Evidence Handles"
          },
          "resolved_evidences": {
            "items": {
              "$ref": "#/components/schemas/ResolvedEvidenceRef"
            },
            "type": "array",
            "title": "Resolved Evidences"
          },
          "requested_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Requested Bloom Level"
          },
          "generated_bloom_level": {
            "type": "integer",
            "maximum": 6.0,
            "minimum": 1.0,
            "title": "Generated Bloom Level"
          },
          "evaluated_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Bloom Level"
          },
          "approved_bloom_level": {
            "anyOf": [
              {
                "type": "integer",
                "maximum": 6.0,
                "minimum": 1.0
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Bloom Level"
          },
          "bloom_evaluation_reason": {
            "type": "string",
            "title": "Bloom Evaluation Reason",
            "default": ""
          },
          "knowledge_dimension": {
            "type": "string",
            "enum": [
              "FACTUAL",
              "CONCEPTUAL",
              "PROCEDURAL",
              "METACOGNITIVE"
            ],
            "title": "Knowledge Dimension",
            "default": "CONCEPTUAL"
          },
          "requested_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Requested Clo Id"
          },
          "proposed_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Proposed Clo Id"
          },
          "evaluated_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Evaluated Clo Id"
          },
          "approved_clo_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Approved Clo Id"
          },
          "predicted_difficulty": {
            "type": "string",
            "enum": [
              "EASY",
              "MEDIUM",
              "HARD"
            ],
            "title": "Predicted Difficulty",
            "default": "MEDIUM"
          },
          "empirical_difficulty": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "title": "Empirical Difficulty"
          },
          "score_weight": {
            "type": "number",
            "exclusiveMinimum": 0.0,
            "title": "Score Weight",
            "default": 1.0
          },
          "shuffle_locked": {
            "type": "boolean",
            "title": "Shuffle Locked",
            "default": true
          },
          "generation_metadata": {
            "additionalProperties": true,
            "type": "object",
            "title": "Generation Metadata"
          },
          "question_type": {
            "type": "string",
            "const": "TYPE-03",
            "title": "Question Type",
            "default": "TYPE-03"
          },
          "correct_boolean": {
            "type": "boolean",
            "title": "Correct Boolean"
          },
          "false_basis_explanation": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "False Basis Explanation"
          }
        },
        "type": "object",
        "required": [
          "question_id",
          "subject_id",
          "document_version_id",
          "knowledge_unit_ids",
          "stem",
          "explanation",
          "source_evidence_handles",
          "requested_bloom_level",
          "generated_bloom_level",
          "correct_boolean"
        ],
        "title": "TrueFalseQuestion"
      },
      "UpdateSubjectPayload": {
        "properties": {
          "name": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Name"
          },
          "status": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Status"
          }
        },
        "type": "object",
        "title": "UpdateSubjectPayload"
      },
      "UpsertSubjectMemberPayload": {
        "properties": {
          "user_id": {
            "type": "string",
            "title": "User Id"
          },
          "member_role": {
            "type": "string",
            "title": "Member Role",
            "default": "THAM_GIA"
          }
        },
        "type": "object",
        "required": [
          "user_id"
        ],
        "title": "UpsertSubjectMemberPayload"
      },
      "ValidationError": {
        "properties": {
          "loc": {
            "items": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "integer"
                }
              ]
            },
            "type": "array",
            "title": "Location"
          },
          "msg": {
            "type": "string",
            "title": "Message"
          },
          "type": {
            "type": "string",
            "title": "Error Type"
          }
        },
        "type": "object",
        "required": [
          "loc",
          "msg",
          "type"
        ],
        "title": "ValidationError"
      }
    }
  }
}
~~~~
