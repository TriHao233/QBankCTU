# PROJECT_FILE_MANIFEST · QBankCTU V3.1

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Có 712 đường dẫn duy nhất trên đĩa. Kiểm kê lấy git ls-files --cached --others --exclude-standard, bỏ tệp đã xóa, bổ sung docs/v3, ba đầu vào Update_Arch và quy định AGENTS cục bộ. docs/v3 được liệt kê riêng vì gitignore của workspace. Phần thuần thiết kế và kết quả có trước được giữ để đối chiếu, không phải bằng chứng PASS hiện tại.

Nhóm loại trừ gồm node_modules, dist, __pycache__, .pytest_cache, .ruff_cache, .tools, backend/data, tệp môi trường riêng và thông tin xác thực. Không xuất các giá trị này. .phase0-backups/v31-before giữ dump, ZIP lịch sử và mã gốc để tái lập so sánh. Moodle, docs ngoài v3, tài nguyên nckh_* và dữ liệu dùng chung nằm ngoài phạm vi dọn. Docker quản lý volume PostgreSQL, CAS, Ollama, Docling và HF. Chỉ giữ model demo Qwen và Gemma trong Ollama của dự án.

| Đường dẫn | Phân loại | Mục đích | Bên dùng hoặc lý do giữ |
| --- | --- | --- | --- |
| .agents/skills/Update_Arch/QBankCTU_V3_1_FROZEN_STACK_QQAF_FINAL_ACCEPTANCE_PROMPT.md | Policy | Đặc tả và giới hạn thay đổi | Triển khai và thẩm định |
| .agents/skills/Update_Arch/QBankCTU_V3_FINAL_DESIGN.md | Policy | Đặc tả và giới hạn thay đổi | Triển khai và thẩm định |
| .agents/skills/Update_Arch/V3_QBankCTU.md | Policy | Đặc tả và giới hạn thay đổi | Triển khai và thẩm định |
| .github/workflows/p0-tests.yml | CI | p0-tests | Kiểm tra thay đổi |
| .gitignore | Project | .gitignore | Cấu hình, build hoặc hướng dẫn dự án |
| AGENTS.md | Policy | Đặc tả và giới hạn thay đổi | Triển khai và thẩm định |
| PROJECT_FILE_MANIFEST.md | Inventory | Danh mục bảo trì theo đường dẫn | Kiểm toán đối chiếu 01, 18, 19 |
| README.md | Project | README.md | Cấu hình, build hoặc hướng dẫn dự án |
| auth_service/Dockerfile | Identity | Local OIDC Dockerfile | Auth container |
| auth_service/app.py | Identity | Local OIDC app.py | Auth container |
| auth_service/requirements.txt | Identity | Local OIDC requirements.txt | Auth container |
| backend/.dockerignore | Project | .dockerignore | Cấu hình, build hoặc hướng dẫn dự án |
| backend/.env.example | Project | .env.example | Cấu hình, build hoặc hướng dẫn dự án |
| backend/Dockerfile.v3 | Project | Dockerfile.v3 | Cấu hình, build hoặc hướng dẫn dự án |
| backend/Docling.Dockerfile | Project | Docling.Dockerfile | Cấu hình, build hoặc hướng dẫn dự án |
| backend/alembic.ini | Project | alembic.ini | Cấu hình, build hoặc hướng dẫn dự án |
| backend/core/config.py | Support | Hạ tầng config | Cấu hình và tiện ích tương thích |
| backend/core/interfaces.py | Support | Hạ tầng interfaces | Cấu hình và tiện ích tương thích |
| backend/core/pg_queue.py | Support | Hạ tầng pg_queue | Cấu hình và tiện ích tương thích |
| backend/core/postgres.py | Support | Hạ tầng postgres | Cấu hình và tiện ích tương thích |
| backend/core/security.py | Support | Hạ tầng security | Cấu hình và tiện ích tương thích |
| backend/main.py | Project | main.py | Cấu hình, build hoặc hướng dẫn dự án |
| backend/modules/documents/__init__.py | Domain | __init__ · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/__init__.py | Domain | __init__ · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/base.py | Domain | base · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/canonical.py | Domain | canonical · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/models.py | Domain | models · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/parsers/__init__.py | Domain | __init__ · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/parsers/common.py | Domain | common · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/parsers/docx.py | Domain | docx · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/parsers/markdown.py | Domain | markdown · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/parsers/pdf.py | Domain | pdf · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/parsers/text.py | Domain | text · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/quality.py | Domain | quality · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/documents/ingest/registry.py | Domain | registry · documents | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/__init__.py | Domain | __init__ · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/blind_solver.py | Domain | blind_solver · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/deterministic_validator.py | Domain | deterministic_validator · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/evidence_verifier.py | Domain | evidence_verifier · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/gpu_scheduler.py | Domain | gpu_scheduler · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/ollama_v3_clients.py | Domain | ollama_v3_clients · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/qqaf_catalog.py | Domain | qqaf_catalog · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/refinement.py | Domain | refinement · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/evaluation/scoring_engine.py | Domain | scoring_engine · evaluation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/exams/__init__.py | Domain | __init__ · exams | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/exams/blueprint_v3.py | Domain | blueprint_v3 · exams | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/generation/blueprint.py | Domain | blueprint · generation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/generation/generator_v3.py | Domain | generator_v3 · generation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/generation/question_types_v3.py | Domain | question_types_v3 · generation | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/knowledge/__init__.py | Domain | __init__ · knowledge | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/knowledge/extractor.py | Domain | extractor · knowledge | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/ocr/docling_engine.py | Domain | docling_engine · ocr | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/ocr/easyocr_engine.py | Domain | easyocr_engine · ocr | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/questions/__init__.py | Domain | __init__ · questions | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/questions/state_machine_v3.py | Domain | state_machine_v3 · questions | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/rag/bm25.py | Domain | bm25 · rag | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/rag/corrective.py | Domain | corrective · rag | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/rag/eval_metrics.py | Domain | eval_metrics · rag | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/rag/hybrid_v3.py | Domain | hybrid_v3 · rag | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/rag/parent_child.py | Domain | parent_child · rag | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/rag/pgvector_store.py | Domain | pgvector_store · rag | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/modules/rag/reranker.py | Domain | reranker · rag | Dịch vụ V3, parser động hoặc kiểm thử |
| backend/pyproject.toml | Project | pyproject.toml | Cấu hình, build hoặc hướng dẫn dự án |
| backend/requirements.v3.txt | Project | requirements.v3.txt | Cấu hình, build hoặc hướng dẫn dự án |
| backend/scripts/.gitkeep | Operations | Kịch bản .gitkeep | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/benchmark_v3_pipeline.py | Operations | Kịch bản benchmark_v3_pipeline | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/finalize_docker_acceptance_and_export.py | Operations | Kịch bản finalize_docker_acceptance_and_export | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/migrate_legacy_to_v3.py | Operations | Kịch bản migrate_legacy_to_v3 | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/run_exp01_exp02_infra_benchmarks.py | Operations | Kịch bản run_exp01_exp02_infra_benchmarks | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/run_playwright_browser_e2e.py | Operations | Kịch bản run_playwright_browser_e2e | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/run_v3_final_docker_acceptance.py | Operations | Kịch bản run_v3_final_docker_acceptance | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/run_v3_live_dual_llm_acceptance.py | Operations | Kịch bản run_v3_live_dual_llm_acceptance | Tái lập, đối chứng, migration hoặc QA |
| backend/scripts/run_v3_research_experiments.py | Operations | Kịch bản run_v3_research_experiments | Tái lập, đối chứng, migration hoặc QA |
| backend/tests/.gitkeep | Test | Kiểm tra .gitkeep | pytest hoặc Vitest |
| backend/tests/qqaf_v11_baseline.json | Test | Kiểm tra qqaf_v11_baseline | pytest hoặc Vitest |
| backend/tests/test_p0a_semantic_entailment.py | Test | Kiểm tra test_p0a_semantic_entailment | pytest hoặc Vitest |
| backend/tests/test_p0b_worker_fencing_faults.py | Test | Kiểm tra test_p0b_worker_fencing_faults | pytest hoặc Vitest |
| backend/tests/test_p0c_real_exam_exports.py | Test | Kiểm tra test_p0c_real_exam_exports | pytest hoặc Vitest |
| backend/tests/test_phase2_data_and_jobs.py | Test | Kiểm tra test_phase2_data_and_jobs | pytest hoặc Vitest |
| backend/tests/test_phase3_document_intelligence.py | Test | Kiểm tra test_phase3_document_intelligence | pytest hoặc Vitest |
| backend/tests/test_phase4_knowledge.py | Test | Kiểm tra test_phase4_knowledge | pytest hoặc Vitest |
| backend/tests/test_phase5_hybrid_rag.py | Test | Kiểm tra test_phase5_hybrid_rag | pytest hoặc Vitest |
| backend/tests/test_phase6_blueprint_and_generator.py | Test | Kiểm tra test_phase6_blueprint_and_generator | pytest hoặc Vitest |
| backend/tests/test_phase7_evaluator_qqaf_refinement.py | Test | Kiểm tra test_phase7_evaluator_qqaf_refinement | pytest hoặc Vitest |
| backend/tests/test_phase8_9_review_bank_and_exam.py | Test | Kiểm tra test_phase8_9_review_bank_and_exam | pytest hoặc Vitest |
| backend/tests/test_phase_a_qqaf_and_bypass_fixes.py | Test | Kiểm tra test_phase_a_qqaf_and_bypass_fixes | pytest hoặc Vitest |
| backend/tests/test_v3_security_guards.py | Test | Kiểm tra test_v3_security_guards | pytest hoặc Vitest |
| backend/v3_alembic/env.py | Migration | Alembic env | bootstrap, nâng cấp DB |
| backend/v3_alembic/versions/0001_v3_final_initial_schema.py | Migration | Alembic 0001_v3_final_initial_schema | bootstrap, nâng cấp DB |
| backend/v3_alembic/versions/0002_v3_fencing_and_exports.py | Migration | Alembic 0002_v3_fencing_and_exports | bootstrap, nâng cấp DB |
| backend/v3_alembic/versions/0003_qqaf_v11.py | Migration | Alembic 0003_qqaf_v11 | bootstrap, nâng cấp DB |
| backend/v3_platform/__init__.py | Runtime | Dịch vụ __init__ | API, worker, bootstrap |
| backend/v3_platform/ai_pipeline.py | Runtime | Dịch vụ ai_pipeline | API, worker, bootstrap |
| backend/v3_platform/auth.py | Runtime | Dịch vụ auth | API, worker, bootstrap |
| backend/v3_platform/bootstrap.py | Runtime | Dịch vụ bootstrap | API, worker, bootstrap |
| backend/v3_platform/config.py | Runtime | Dịch vụ config | API, worker, bootstrap |
| backend/v3_platform/db.py | Runtime | Dịch vụ db | API, worker, bootstrap |
| backend/v3_platform/model_init.py | Runtime | Dịch vụ model_init | API, worker, bootstrap |
| backend/v3_platform/models.py | Runtime | Dịch vụ models | API, worker, bootstrap |
| backend/v3_platform/queue_service.py | Runtime | Dịch vụ queue_service | API, worker, bootstrap |
| backend/v3_platform/router.py | Runtime | Dịch vụ router | API, worker, bootstrap |
| backend/v3_platform/services.py | Runtime | Dịch vụ services | API, worker, bootstrap |
| backend/v3_platform/storage.py | Runtime | Dịch vụ storage | API, worker, bootstrap |
| backend/v3_platform/worker.py | Runtime | Dịch vụ worker | API, worker, bootstrap |
| compose.prod.yaml | Deployment | Cấu hình dự kiến production | Docker Compose |
| compose.yaml | Deployment | Cấu hình demo | Docker Compose |
| docs/v3/00-project/ADDENDUM_V3_1_QQAF.md | Documentation | ADDENDUM V3 1 QQAF | Đối chiếu 00-project |
| docs/v3/00-project/AS_IS_TO_BE_COMPARISON.md | Documentation | AS IS TO BE COMPARISON | Đối chiếu 00-project |
| docs/v3/00-project/FINAL_CORRECTION_TRACKER.md | Documentation | FINAL CORRECTION TRACKER | Đối chiếu 00-project |
| docs/v3/00-project/IMPLEMENTATION_STATUS.md | Documentation | IMPLEMENTATION STATUS | Đối chiếu 00-project |
| docs/v3/00-project/OPEN_ISSUES.md | Documentation | OPEN ISSUES | Đối chiếu 00-project |
| docs/v3/00-project/PHASE0_RCA_AND_BACKUP.md | Documentation | PHASE0 RCA AND BACKUP | Đối chiếu 00-project |
| docs/v3/00-project/PROJECT_DECISIONS.md | Documentation | PROJECT DECISIONS | Đối chiếu 00-project |
| docs/v3/00-project/PROJECT_OBJECTIVES.md | Documentation | PROJECT OBJECTIVES | Đối chiếu 00-project |
| docs/v3/00-project/PROJECT_SCOPE.md | Documentation | PROJECT SCOPE | Đối chiếu 00-project |
| docs/v3/00-project/QBankCTU_V3_1_FROZEN_STACK_QQAF_FINAL_ACCEPTANCE_PROMPT.md | Documentation | QBankCTU V3 1 FROZEN STACK QQAF FINAL ACCEPTANCE PROMPT | Đối chiếu 00-project |
| docs/v3/00-project/QBankCTU_V3_ANTIGRAVITY_FINAL_FIX_AND_CLEANUP_PROMPT.md | Documentation | QBankCTU V3 ANTIGRAVITY FINAL FIX AND CLEANUP PROMPT | Đối chiếu 00-project |
| docs/v3/00-project/QBankCTU_V3_FINAL_DESIGN.md | Documentation | QBankCTU V3 FINAL DESIGN | Đối chiếu 00-project |
| docs/v3/00-project/QQAF_V1_BASELINE.json | Documentation | QQAF V1 BASELINE | Đối chiếu 00-project |
| docs/v3/00-project/REQUIREMENTS_TRACEABILITY_MATRIX.csv | Documentation | REQUIREMENTS TRACEABILITY MATRIX | Đối chiếu 00-project |
| docs/v3/01-business/ACTOR_PERMISSION_MATRIX.md | Documentation | ACTOR PERMISSION MATRIX | Đối chiếu 01-business |
| docs/v3/01-business/BUSINESS_REQUIREMENTS_SPECIFICATION.md | Documentation | BUSINESS REQUIREMENTS SPECIFICATION | Đối chiếu 01-business |
| docs/v3/01-business/BUSINESS_RULE_CATALOG.md | Documentation | BUSINESS RULE CATALOG | Đối chiếu 01-business |
| docs/v3/01-business/EXCEPTION_FLOW_CATALOG.md | Documentation | EXCEPTION FLOW CATALOG | Đối chiếu 01-business |
| docs/v3/01-business/FUNCTIONAL_ACCEPTANCE_CRITERIA.md | Documentation | FUNCTIONAL ACCEPTANCE CRITERIA | Đối chiếu 01-business |
| docs/v3/01-business/QUESTION_LIFECYCLE_SPECIFICATION.md | Documentation | QUESTION LIFECYCLE SPECIFICATION | Đối chiếu 01-business |
| docs/v3/01-business/SOFTWARE_REQUIREMENTS_SPECIFICATION.md | Documentation | SOFTWARE REQUIREMENTS SPECIFICATION | Đối chiếu 01-business |
| docs/v3/01-business/USE_CASE_CATALOG.md | Documentation | USE CASE CATALOG | Đối chiếu 01-business |
| docs/v3/02-research/ACADEMIC_EVIDENCE_TRACEABILITY.csv | Documentation | ACADEMIC EVIDENCE TRACEABILITY | Đối chiếu 02-research |
| docs/v3/02-research/ACADEMIC_SOURCE_REGISTER.csv | Documentation | ACADEMIC SOURCE REGISTER | Đối chiếu 02-research |
| docs/v3/02-research/LITERATURE_REVIEW.md | Documentation | LITERATURE REVIEW | Đối chiếu 02-research |
| docs/v3/02-research/REFERENCES.bib | Documentation | REFERENCES | Đối chiếu 02-research |
| docs/v3/02-research/REFERENCES_APA7.md | Documentation | REFERENCES APA7 | Đối chiếu 02-research |
| docs/v3/02-research/RELATED_WORKS_COMPARISON.md | Documentation | RELATED WORKS COMPARISON | Đối chiếu 02-research |
| docs/v3/02-research/RESEARCH_GAP.md | Documentation | RESEARCH GAP | Đối chiếu 02-research |
| docs/v3/02-research/RESEARCH_METHODOLOGY.md | Documentation | RESEARCH METHODOLOGY | Đối chiếu 02-research |
| docs/v3/02-research/RESEARCH_QUESTIONS.md | Documentation | RESEARCH QUESTIONS | Đối chiếu 02-research |
| docs/v3/02-research/SOURCE_VERIFICATION_REPORT.md | Documentation | SOURCE VERIFICATION REPORT | Đối chiếu 02-research |
| docs/v3/02-research/THEORETICAL_FOUNDATION.md | Documentation | THEORETICAL FOUNDATION | Đối chiếu 02-research |
| docs/v3/03-architecture/ADR_FINAL_BASELINE_DECISIONS.md | Documentation | ADR FINAL BASELINE DECISIONS | Đối chiếu 03-architecture |
| docs/v3/03-architecture/AI_ARCHITECTURE.md | Documentation | AI ARCHITECTURE | Đối chiếu 03-architecture |
| docs/v3/03-architecture/ALGORITHM_SELECTION_RATIONALE.md | Documentation | ALGORITHM SELECTION RATIONALE | Đối chiếu 03-architecture |
| docs/v3/03-architecture/COMPONENT_DESIGN.md | Documentation | COMPONENT DESIGN | Đối chiếu 03-architecture |
| docs/v3/03-architecture/DEPLOYMENT_ARCHITECTURE.md | Documentation | DEPLOYMENT ARCHITECTURE | Đối chiếu 03-architecture |
| docs/v3/03-architecture/DESIGN_PATTERN_RATIONALE.md | Documentation | DESIGN PATTERN RATIONALE | Đối chiếu 03-architecture |
| docs/v3/03-architecture/RESOURCE_MANAGEMENT_DESIGN.md | Documentation | RESOURCE MANAGEMENT DESIGN | Đối chiếu 03-architecture |
| docs/v3/03-architecture/SOFTWARE_ARCHITECTURE_DOCUMENT.md | Documentation | SOFTWARE ARCHITECTURE DOCUMENT | Đối chiếu 03-architecture |
| docs/v3/03-architecture/SYSTEM_DESIGN_DOCUMENT.md | Documentation | SYSTEM DESIGN DOCUMENT | Đối chiếu 03-architecture |
| docs/v3/03-architecture/TECHNOLOGY_SELECTION_RATIONALE.md | Documentation | TECHNOLOGY SELECTION RATIONALE | Đối chiếu 03-architecture |
| docs/v3/03-architecture/TECHNOLOGY_STACK.md | Documentation | TECHNOLOGY STACK | Đối chiếu 03-architecture |
| docs/v3/04-database/CONCEPTUAL_DATA_MODEL.md | Documentation | CONCEPTUAL DATA MODEL | Đối chiếu 04-database |
| docs/v3/04-database/DATABASE_DESIGN.md | Documentation | DATABASE DESIGN | Đối chiếu 04-database |
| docs/v3/04-database/DATABASE_MIGRATION_PLAN.md | Documentation | DATABASE MIGRATION PLAN | Đối chiếu 04-database |
| docs/v3/04-database/DATABASE_SCHEMA.sql | Documentation | DATABASE SCHEMA | Đối chiếu 04-database |
| docs/v3/04-database/DATA_DICTIONARY.csv | Documentation | DATA DICTIONARY | Đối chiếu 04-database |
| docs/v3/04-database/DATA_RETENTION_POLICY.md | Documentation | DATA RETENTION POLICY | Đối chiếu 04-database |
| docs/v3/04-database/INDEX_DESIGN.md | Documentation | INDEX DESIGN | Đối chiếu 04-database |
| docs/v3/04-database/LOGICAL_DATA_MODEL.md | Documentation | LOGICAL DATA MODEL | Đối chiếu 04-database |
| docs/v3/04-database/PHYSICAL_DATA_MODEL.md | Documentation | PHYSICAL DATA MODEL | Đối chiếu 04-database |
| docs/v3/04-database/TRANSACTION_BOUNDARIES.md | Documentation | TRANSACTION BOUNDARIES | Đối chiếu 04-database |
| docs/v3/05-api/API_CONTRACT.md | Documentation | API CONTRACT | Đối chiếu 05-api |
| docs/v3/05-api/API_ERROR_CATALOG.md | Documentation | API ERROR CATALOG | Đối chiếu 05-api |
| docs/v3/05-api/API_EXAMPLES.json | Documentation | API EXAMPLES | Đối chiếu 05-api |
| docs/v3/05-api/API_PERMISSION_MATRIX.csv | Documentation | API PERMISSION MATRIX | Đối chiếu 05-api |
| docs/v3/05-api/openapi.json | Documentation | openapi | Đối chiếu 05-api |
| docs/v3/05-api/openapi.yaml | Documentation | openapi | Đối chiếu 05-api |
| docs/v3/05-api/openapi_v3.json | Documentation | openapi v3 | Đối chiếu 05-api |
| docs/v3/06-document-ai/CANONICAL_DOCUMENT_SCHEMA.json | Documentation | CANONICAL DOCUMENT SCHEMA | Đối chiếu 06-document-ai |
| docs/v3/06-document-ai/DOCUMENT_FORMAT_SUPPORT_MATRIX.md | Documentation | DOCUMENT FORMAT SUPPORT MATRIX | Đối chiếu 06-document-ai |
| docs/v3/06-document-ai/DOCUMENT_INTELLIGENCE_SPECIFICATION.md | Documentation | DOCUMENT INTELLIGENCE SPECIFICATION | Đối chiếu 06-document-ai |
| docs/v3/06-document-ai/DOCUMENT_PROCESSING_LIMITATIONS.md | Documentation | DOCUMENT PROCESSING LIMITATIONS | Đối chiếu 06-document-ai |
| docs/v3/06-document-ai/OCR_ENGINE_SELECTION.md | Documentation | OCR ENGINE SELECTION | Đối chiếu 06-document-ai |
| docs/v3/06-document-ai/PARSER_COMPARISON.md | Documentation | PARSER COMPARISON | Đối chiếu 06-document-ai |
| docs/v3/06-document-ai/SOURCE_PROVENANCE_DESIGN.md | Documentation | SOURCE PROVENANCE DESIGN | Đối chiếu 06-document-ai |
| docs/v3/07-rag/BM25_IMPLEMENTATION.md | Documentation | BM25 IMPLEMENTATION | Đối chiếu 07-rag |
| docs/v3/07-rag/CHUNKING_STRATEGY.md | Documentation | CHUNKING STRATEGY | Đối chiếu 07-rag |
| docs/v3/07-rag/CORRECTIVE_RETRIEVAL.md | Documentation | CORRECTIVE RETRIEVAL | Đối chiếu 07-rag |
| docs/v3/07-rag/EMBEDDING_MODEL_SELECTION.md | Documentation | EMBEDDING MODEL SELECTION | Đối chiếu 07-rag |
| docs/v3/07-rag/KNOWLEDGE_EXTRACTION_SPECIFICATION.md | Documentation | KNOWLEDGE EXTRACTION SPECIFICATION | Đối chiếu 07-rag |
| docs/v3/07-rag/RAG_EVALUATION_REPORT.md | Documentation | RAG EVALUATION REPORT | Đối chiếu 07-rag |
| docs/v3/07-rag/RAG_TECHNICAL_SPECIFICATION.md | Documentation | RAG TECHNICAL SPECIFICATION | Đối chiếu 07-rag |
| docs/v3/07-rag/RERANKER_SELECTION.md | Documentation | RERANKER SELECTION | Đối chiếu 07-rag |
| docs/v3/07-rag/RRF_ALGORITHM.md | Documentation | RRF ALGORITHM | Đối chiếu 07-rag |
| docs/v3/08-generation/BLOOM_CLASSIFICATION_RUBRIC.md | Documentation | BLOOM CLASSIFICATION RUBRIC | Đối chiếu 08-generation |
| docs/v3/08-generation/BLOOM_TAXONOMY_SPECIFICATION.md | Documentation | BLOOM TAXONOMY SPECIFICATION | Đối chiếu 08-generation |
| docs/v3/08-generation/CLO_ALIGNMENT_SPECIFICATION.md | Documentation | CLO ALIGNMENT SPECIFICATION | Đối chiếu 08-generation |
| docs/v3/08-generation/DIFFICULTY_CLASSIFICATION_RUBRIC.md | Documentation | DIFFICULTY CLASSIFICATION RUBRIC | Đối chiếu 08-generation |
| docs/v3/08-generation/DISTRACTOR_GENERATION_METHODS.md | Documentation | DISTRACTOR GENERATION METHODS | Đối chiếu 08-generation |
| docs/v3/08-generation/GENERATOR_MODEL_SELECTION.md | Documentation | GENERATOR MODEL SELECTION | Đối chiếu 08-generation |
| docs/v3/08-generation/GENERATOR_PROMPT_SPECIFICATION.md | Documentation | GENERATOR PROMPT SPECIFICATION | Đối chiếu 08-generation |
| docs/v3/08-generation/QUESTION_BLUEPRINT_ALGORITHM.md | Documentation | QUESTION BLUEPRINT ALGORITHM | Đối chiếu 08-generation |
| docs/v3/08-generation/QUESTION_GENERATION_SPECIFICATION.md | Documentation | QUESTION GENERATION SPECIFICATION | Đối chiếu 08-generation |
| docs/v3/08-generation/QUESTION_TYPE_ACADEMIC_FOUNDATION.md | Documentation | QUESTION TYPE ACADEMIC FOUNDATION | Đối chiếu 08-generation |
| docs/v3/08-generation/QUESTION_TYPE_EXPORT_MATRIX.csv | Documentation | QUESTION TYPE EXPORT MATRIX | Đối chiếu 08-generation |
| docs/v3/08-generation/QUESTION_TYPE_RESPONSE_SCHEMAS.json | Documentation | QUESTION TYPE RESPONSE SCHEMAS | Đối chiếu 08-generation |
| docs/v3/08-generation/QUESTION_TYPE_TAXONOMY.md | Documentation | QUESTION TYPE TAXONOMY | Đối chiếu 08-generation |
| docs/v3/08-generation/QUESTION_TYPE_VALIDATION_RULES.md | Documentation | QUESTION TYPE VALIDATION RULES | Đối chiếu 08-generation |
| docs/v3/09-evaluation/AI_EVALUATION_REPORT_SCHEMA.json | Documentation | AI EVALUATION REPORT SCHEMA | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/BLIND_SOLVER_SPECIFICATION.md | Documentation | BLIND SOLVER SPECIFICATION | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/CORRECTIVE_REFINEMENT_SPECIFICATION.md | Documentation | CORRECTIVE REFINEMENT SPECIFICATION | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/EVALUATOR_LIMITATIONS.md | Documentation | EVALUATOR LIMITATIONS | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/EVALUATOR_MODEL_SELECTION.md | Documentation | EVALUATOR MODEL SELECTION | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/EVALUATOR_PROMPT_SPECIFICATION.md | Documentation | EVALUATOR PROMPT SPECIFICATION | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/EVIDENCE_VERIFICATION_SPECIFICATION.md | Documentation | EVIDENCE VERIFICATION SPECIFICATION | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_COMPLETE_71_CRITERIA.md | Documentation | QQAF COMPLETE 71 CRITERIA | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_CRITERIA_CATALOG.json | Documentation | QQAF CRITERIA CATALOG | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_CRITERIA_SOURCE_MAPPING.csv | Documentation | QQAF CRITERIA SOURCE MAPPING | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_EXPERT_VALIDATION_PROTOCOL.md | Documentation | QQAF EXPERT VALIDATION PROTOCOL | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_HARD_QUALITY_GATE.md | Documentation | QQAF HARD QUALITY GATE | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_QUESTION_TYPE_APPLICABILITY.csv | Documentation | QQAF QUESTION TYPE APPLICABILITY | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_SCORING_ANCHORS.md | Documentation | QQAF SCORING ANCHORS | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_SEVERITY_POLICY.md | Documentation | QQAF SEVERITY POLICY | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_THEORETICAL_FOUNDATION.md | Documentation | QQAF THEORETICAL FOUNDATION | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_THRESHOLD_CALIBRATION.md | Documentation | QQAF THRESHOLD CALIBRATION | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_TYPE_SPECIFIC_CRITERIA.md | Documentation | QQAF TYPE SPECIFIC CRITERIA | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_VALID_AND_INVALID_EXAMPLES.md | Documentation | QQAF VALID AND INVALID EXAMPLES | Đối chiếu 09-evaluation |
| docs/v3/09-evaluation/QQAF_WEIGHTED_SCORING_POLICY.md | Documentation | QQAF WEIGHTED SCORING POLICY | Đối chiếu 09-evaluation |
| docs/v3/10-human-review/HUMAN_REVIEW_SPECIFICATION.md | Documentation | HUMAN REVIEW SPECIFICATION | Đối chiếu 10-human-review |
| docs/v3/10-human-review/LECTURER_REVIEW_CHECKLIST.md | Documentation | LECTURER REVIEW CHECKLIST | Đối chiếu 10-human-review |
| docs/v3/10-human-review/QUESTION_BANK_ELIGIBILITY_RULES.md | Documentation | QUESTION BANK ELIGIBILITY RULES | Đối chiếu 10-human-review |
| docs/v3/10-human-review/QUESTION_REVISION_POLICY.md | Documentation | QUESTION REVISION POLICY | Đối chiếu 10-human-review |
| docs/v3/10-human-review/QUESTION_VERSIONING_SPECIFICATION.md | Documentation | QUESTION VERSIONING SPECIFICATION | Đối chiếu 10-human-review |
| docs/v3/10-human-review/REVIEW_CONCURRENCY_CONTROL.md | Documentation | REVIEW CONCURRENCY CONTROL | Đối chiếu 10-human-review |
| docs/v3/10-human-review/REVIEW_PERMISSION_POLICY.md | Documentation | REVIEW PERMISSION POLICY | Đối chiếu 10-human-review |
| docs/v3/11-exam/EXAM_ASSEMBLY_ALGORITHM.md | Documentation | EXAM ASSEMBLY ALGORITHM | Đối chiếu 11-exam |
| docs/v3/11-exam/EXAM_BLUEPRINT_SPECIFICATION.md | Documentation | EXAM BLUEPRINT SPECIFICATION | Đối chiếu 11-exam |
| docs/v3/11-exam/EXAM_EXPORT_SPECIFICATION.md | Documentation | EXAM EXPORT SPECIFICATION | Đối chiếu 11-exam |
| docs/v3/11-exam/EXAM_FORMAT_COMPATIBILITY.md | Documentation | EXAM FORMAT COMPATIBILITY | Đối chiếu 11-exam |
| docs/v3/11-exam/EXAM_VERSIONING_SPECIFICATION.md | Documentation | EXAM VERSIONING SPECIFICATION | Đối chiếu 11-exam |
| docs/v3/11-exam/MOODLE_INTEGRATION_SCOPE.md | Documentation | MOODLE INTEGRATION SCOPE | Đối chiếu 11-exam |
| docs/v3/12-security/DOCUMENT_SECURITY.md | Documentation | DOCUMENT SECURITY | Đối chiếu 12-security |
| docs/v3/12-security/OWASP_CONTROL_MAPPING.md | Documentation | OWASP CONTROL MAPPING | Đối chiếu 12-security |
| docs/v3/12-security/PROMPT_INJECTION_DEFENSE.md | Documentation | PROMPT INJECTION DEFENSE | Đối chiếu 12-security |
| docs/v3/12-security/SECURITY_ARCHITECTURE.md | Documentation | SECURITY ARCHITECTURE | Đối chiếu 12-security |
| docs/v3/12-security/SECURITY_RISK_REGISTER.md | Documentation | SECURITY RISK REGISTER | Đối chiếu 12-security |
| docs/v3/12-security/SECURITY_TEST_REPORT.md | Documentation | SECURITY TEST REPORT | Đối chiếu 12-security |
| docs/v3/12-security/THREAT_MODEL.md | Documentation | THREAT MODEL | Đối chiếu 12-security |
| docs/v3/13-testing/E2E_TEST_REPORT.md | Documentation | E2E TEST REPORT | Đối chiếu 13-testing |
| docs/v3/13-testing/REGRESSION_TEST_REPORT.md | Documentation | REGRESSION TEST REPORT | Đối chiếu 13-testing |
| docs/v3/13-testing/REQUIREMENT_TEST_MAPPING.csv | Documentation | REQUIREMENT TEST MAPPING | Đối chiếu 13-testing |
| docs/v3/13-testing/TEST_CASE_CATALOG.csv | Documentation | TEST CASE CATALOG | Đối chiếu 13-testing |
| docs/v3/13-testing/TEST_EXECUTION_REPORT.md | Documentation | TEST EXECUTION REPORT | Đối chiếu 13-testing |
| docs/v3/13-testing/TEST_STRATEGY.md | Documentation | TEST STRATEGY | Đối chiếu 13-testing |
| docs/v3/14-benchmark/BLIND_CANDIDATES.csv | Documentation | BLIND CANDIDATES | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/CONFUSION_MATRIX.csv | Documentation | CONFUSION MATRIX | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/END_TO_END_BENCHMARK.md | Documentation | END TO END BENCHMARK | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/EVALUATOR_BENCHMARK.md | Documentation | EVALUATOR BENCHMARK | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/EXP01_EXP02_INFRA_RESULTS.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP02_QUEUE_PG_VS_REDIS.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP03_04_DOC_INTELLIGENCE_OCR_BENCHMARK.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP05_TO_09_RAG_105Q_BENCHMARK.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP05_TO_EXP12_RESEARCH_RESULTS.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP10_GENERATOR_QWEN35_4B_VS_QWEN3_8B.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP12_DEDUP_36PAIRS_BENCHMARK.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP14_STAGE_PEAK_MEMORY_PROFILE.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXP15_IDP_KEYCLOAK_VS_LOCAL_OIDC.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/EXPERIMENTAL_DESIGN.md | Documentation | EXPERIMENTAL DESIGN | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/GENERATOR_BENCHMARK.md | Documentation | GENERATOR BENCHMARK | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/GOLD_DATASET_ANNOTATION_TEMPLATE.csv | Documentation | GOLD DATASET ANNOTATION TEMPLATE | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/GOLD_DATASET_SPECIFICATION.md | Documentation | GOLD DATASET SPECIFICATION | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/HARDWARE_BENCHMARK.md | Documentation | HARDWARE BENCHMARK | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/LEGACY_MIGRATION_VERIFICATION.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/LIVE_50PLUS_REAL_GENERATION_AND_EVAL.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/LIVE_DOCKER_V3_FINAL_ACCEPTANCE.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/LIVE_DUAL_LLM_V3_EVIDENCE.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/LIVE_PLAYWRIGHT_BROWSER_E2E.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/LIVE_PLAYWRIGHT_MUTATION_E2E.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/LOCUST_LOCAL_CONTENTION.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/METRIC_DEFINITIONS.md | Documentation | METRIC DEFINITIONS | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/MODEL_COMPARISON.md | Documentation | MODEL COMPARISON | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/P0A_SEMANTIC_ENTAILMENT_BENCHMARK.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/P0C_REAL_EXPORTS_VERIFICATION.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/POST_CLEAN_VERIFICATION.json | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/RAG_ABLATION_RESULTS.csv | Documentation | RAG ABLATION RESULTS | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/RAG_ABLATION_STUDY.md | Documentation | RAG ABLATION STUDY | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/RAW_EXPERIMENT_RESULTS.jsonl | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/RESOURCE_UTILIZATION.csv | Documentation | RESOURCE UTILIZATION | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/STATISTICAL_ANALYSIS.md | Documentation | STATISTICAL ANALYSIS | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/THREATS_TO_VALIDITY.md | Documentation | THREATS TO VALIDITY | Đối chiếu 14-benchmark |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_all7_ma_101.answer_key.txt | Documentation | qbankctu sample all7 ma 101.answer key | Đối chiếu exports_samples |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_all7_ma_101.docx | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_all7_ma_101.pdf | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_all7_ma_102.answer_key.txt | Documentation | qbankctu sample all7 ma 102.answer key | Đối chiếu exports_samples |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_all7_ma_102.docx | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_all7_ma_102.pdf | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_moodle6_ma_101.gift.txt | Documentation | qbankctu sample moodle6 ma 101.gift | Đối chiếu exports_samples |
| docs/v3/14-benchmark/exports_samples/qbankctu_sample_moodle6_ma_101.moodle.xml | Historical | Tư liệu thực nghiệm trước V3.1 | Đối chiếu hoặc tái lập |
| docs/v3/14-benchmark/v31/PROTOCOL.md | Evidence | PROTOCOL · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/ablation.json | Evidence | ablation · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/accept-browser.json | Evidence | accept-browser · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/accept-db.json | Evidence | accept-db · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/accept-locust.json | Evidence | accept-locust · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/accept-mixed.json | Evidence | accept-mixed · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/accept-protocol.json | Evidence | accept-protocol · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/accept-queued.json | Evidence | accept-queued · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/active-code.json | Evidence | active-code · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/admin-selector.json | Evidence | admin-selector · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/admin.json | Evidence | admin · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/answer-probe.json | Evidence | answer-probe · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/bge.json | Evidence | bge · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/blind.jsonl | Evidence | blind · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/bounded.jsonl | Evidence | bounded · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/browser-selector.json | Evidence | browser-selector · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/browser.json | Evidence | browser · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/build-accept.txt | Evidence | build-accept · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/build-patch.txt | Evidence | build-patch · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/build-patch2.txt | Evidence | build-patch2 · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/build.txt | Evidence | build · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-after.json | Evidence | cas-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-accept-after.json | Evidence | cas-isolated-accept-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-accept-before.json | Evidence | cas-isolated-accept-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-accept-restored.json | Evidence | cas-isolated-accept-restored · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-after.json | Evidence | cas-isolated-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-before.json | Evidence | cas-isolated-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-release-after.json | Evidence | cas-isolated-release-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-release-before.json | Evidence | cas-isolated-release-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cas-isolated-release-recovered.json | Evidence | cas-isolated-release-recovered · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cleanup.json | Evidence | cleanup · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/cohort.jsonl | Evidence | cohort · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-accept-after.json | Evidence | db-accept-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-accept-before.json | Evidence | db-accept-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-accept-restore.json | Evidence | db-accept-restore · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-after.json | Evidence | db-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-before.json | Evidence | db-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-isolated-after.json | Evidence | db-isolated-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-isolated-before.json | Evidence | db-isolated-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-release-after.json | Evidence | db-release-after · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-release-before.json | Evidence | db-release-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-release-recovered.json | Evidence | db-release-recovered · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/db-restore.json | Evidence | db-restore · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/ddl-check.txt | Evidence | ddl-check · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/dedup.json | Evidence | dedup · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/e5.json | Evidence | e5 · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/final-browser.json | Evidence | final-browser · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/final-db.json | Evidence | final-db · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/final-locust.json | Evidence | final-locust · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/final-mixed.json | Evidence | final-mixed · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/final-protocol.json | Evidence | final-protocol · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/final-queued.json | Evidence | final-queued · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/frontend-audit.json | Evidence | frontend-audit · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/frontend-build.json | Evidence | frontend-build · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/frontend-lint.json | Evidence | frontend-lint · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/frontend-test.json | Evidence | frontend-test · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/gemma3.jsonl | Evidence | gemma3 · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/inventory.json | Evidence | inventory · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/live-db.json | Evidence | live-db · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/live.json | Evidence | live · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/llama.jsonl | Evidence | llama · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/locust.json | Evidence | locust · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/mixed.json | Evidence | mixed · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/mode-blind.jsonl | Evidence | mode-blind · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/model-before.json | Evidence | model-before · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/modes.jsonl | Evidence | modes · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/ocr-log.txt | Evidence | ocr-log · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/ocr.json | Evidence | ocr · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/order-check.json | Evidence | order-check · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/order-db.json | Evidence | order-db · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/paddle.json | Evidence | paddle · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/parser.json | Evidence | parser · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/postfix-check.json | Evidence | postfix-check · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/postfix-db.json | Evidence | postfix-db · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/protocol.json | Evidence | protocol · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/queue.json | Evidence | queue · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/queued.json | Evidence | queued · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/recheck.json | Evidence | recheck · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/recovery-db.json | Evidence | recovery-db · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/recovery-queued.json | Evidence | recovery-queued · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/recreate.txt | Evidence | recreate · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/release-browser.json | Evidence | release-browser · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/release-db.json | Evidence | release-db · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/release-locust.json | Evidence | release-locust · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/release-mixed.json | Evidence | release-mixed · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/release-protocol.json | Evidence | release-protocol · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/release-queued.json | Evidence | release-queued · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/release-resources.csv | Evidence | release-resources · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/resources.csv | Evidence | resources · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/retry-live.json | Evidence | retry-live · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/retry-queued.json | Evidence | retry-queued · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/revision-save.json | Evidence | revision-save · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/revision.json | Evidence | revision · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/smoke.json | Evidence | smoke · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/14-benchmark/v31/tests.xml | Evidence | tests · dữ liệu và giao thức V3.1 | report_v31.py, 16–17 |
| docs/v3/15-deployment/BACKUP_RESTORE_GUIDE.md | Documentation | BACKUP RESTORE GUIDE | Đối chiếu 15-deployment |
| docs/v3/15-deployment/CONFIGURATION_REFERENCE.md | Documentation | CONFIGURATION REFERENCE | Đối chiếu 15-deployment |
| docs/v3/15-deployment/DEMO_DEPLOYMENT_GUIDE.md | Documentation | DEMO DEPLOYMENT GUIDE | Đối chiếu 15-deployment |
| docs/v3/15-deployment/HARDWARE_RECOMMENDATION.md | Documentation | HARDWARE RECOMMENDATION | Đối chiếu 15-deployment |
| docs/v3/15-deployment/MODEL_RESOURCE_CALCULATION.md | Documentation | MODEL RESOURCE CALCULATION | Đối chiếu 15-deployment |
| docs/v3/15-deployment/OPERATIONS_RUNBOOK.md | Documentation | OPERATIONS RUNBOOK | Đối chiếu 15-deployment |
| docs/v3/15-deployment/PRODUCTION_DEPLOYMENT_GUIDE.md | Documentation | PRODUCTION DEPLOYMENT GUIDE | Đối chiếu 15-deployment |
| docs/v3/16-migration/DATA_MIGRATION_MAPPING.csv | Documentation | DATA MIGRATION MAPPING | Đối chiếu 16-migration |
| docs/v3/16-migration/DEPRECATED_COMPONENTS.md | Documentation | DEPRECATED COMPONENTS | Đối chiếu 16-migration |
| docs/v3/16-migration/MIGRATION_MASTER_PLAN.md | Documentation | MIGRATION MASTER PLAN | Đối chiếu 16-migration |
| docs/v3/16-migration/MIGRATION_VALIDATION_REPORT.md | Documentation | MIGRATION VALIDATION REPORT | Đối chiếu 16-migration |
| docs/v3/16-migration/RESOURCE_CLEANUP_REPORT.md | Documentation | RESOURCE CLEANUP REPORT | Đối chiếu 16-migration |
| docs/v3/16-migration/ROLLBACK_PLAN.md | Documentation | ROLLBACK PLAN | Đối chiếu 16-migration |
| docs/v3/17-adr/ADR-001.md | Documentation | ADR-001 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-002.md | Documentation | ADR-002 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-003.md | Documentation | ADR-003 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-004.md | Documentation | ADR-004 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-005.md | Documentation | ADR-005 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-006.md | Documentation | ADR-006 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-007.md | Documentation | ADR-007 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-008.md | Documentation | ADR-008 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-009.md | Documentation | ADR-009 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-010.md | Documentation | ADR-010 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-011.md | Documentation | ADR-011 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-012.md | Documentation | ADR-012 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-013.md | Documentation | ADR-013 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-014.md | Documentation | ADR-014 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-015.md | Documentation | ADR-015 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-016.md | Documentation | ADR-016 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-017.md | Documentation | ADR-017 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-018.md | Documentation | ADR-018 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-019.md | Documentation | ADR-019 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-020.md | Documentation | ADR-020 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-021.md | Documentation | ADR-021 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-022.md | Documentation | ADR-022 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-023.md | Documentation | ADR-023 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-024.md | Documentation | ADR-024 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR-025.md | Documentation | ADR-025 | Đối chiếu 17-adr |
| docs/v3/17-adr/ADR_INDEX.md | Documentation | ADR INDEX | Đối chiếu 17-adr |
| docs/v3/17-adr/DECISION_COMPARISON_MATRICES.md | Documentation | DECISION COMPARISON MATRICES | Đối chiếu 17-adr |
| docs/v3/18-diagrams/DIAGRAM_INDEX.md | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D01.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D02.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D03.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D04.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D05.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D06.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D07.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D08.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D09.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D10.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D11.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D12.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D13.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D14.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D15.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D16.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D17.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D18.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D19.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D20.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D21.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D22.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D23.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D24.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D25.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D26.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D27.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D28.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D29.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D30.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D31.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D32.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D33.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D34.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D35.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D36.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D37.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D38.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D39.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D40.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D41.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D42.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D43.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D44.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D45.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D46.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D47.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D48.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D49.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D50.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D51.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D52.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/D53.mmd | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/mermaid/v31_architecture.mmd | Documentation | v31 architecture | Đối chiếu mermaid |
| docs/v3/18-diagrams/mermaid/v31_erd.mmd | Documentation | v31 erd | Đối chiếu mermaid |
| docs/v3/18-diagrams/mermaid/v31_evaluation.mmd | Documentation | v31 evaluation | Đối chiếu mermaid |
| docs/v3/18-diagrams/mermaid/v31_jobs.mmd | Documentation | v31 jobs | Đối chiếu mermaid |
| docs/v3/18-diagrams/mermaid/v31_lifecycle.mmd | Documentation | v31 lifecycle | Đối chiếu mermaid |
| docs/v3/18-diagrams/plantuml/README.md | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/plantuml/v31_erd.puml | Documentation | v31 erd | Đối chiếu plantuml |
| docs/v3/18-diagrams/plantuml/v31_runtime.puml | Documentation | v31 runtime | Đối chiếu plantuml |
| docs/v3/18-diagrams/png/D01.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D02.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D03.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D04.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D05.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D06.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D07.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D08.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D09.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D10.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D11.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D12.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D13.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D14.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D15.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D16.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D17.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D18.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D19.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D20.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D21.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D22.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D23.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D24.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D25.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D26.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D27.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D28.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D29.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D30.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D31.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D32.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D33.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D34.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D35.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D36.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D37.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D38.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D39.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D40.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D41.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D42.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D43.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D44.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D45.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D46.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D47.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D48.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D49.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D50.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D51.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D52.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/D53.png | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/png/v31_architecture.png | Documentation | v31 architecture | Đối chiếu png |
| docs/v3/18-diagrams/png/v31_erd.png | Documentation | v31 erd | Đối chiếu png |
| docs/v3/18-diagrams/png/v31_evaluation.png | Documentation | v31 evaluation | Đối chiếu png |
| docs/v3/18-diagrams/png/v31_jobs.png | Documentation | v31 jobs | Đối chiếu png |
| docs/v3/18-diagrams/png/v31_lifecycle.png | Documentation | v31 lifecycle | Đối chiếu png |
| docs/v3/18-diagrams/svg/D01.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D02.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D03.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D04.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D05.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D06.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D07.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D08.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D09.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D10.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D11.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D12.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D13.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D14.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D15.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D16.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D17.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D18.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D19.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D20.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D21.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D22.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D23.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D24.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D25.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D26.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D27.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D28.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D29.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D30.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D31.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D32.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D33.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D34.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D35.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D36.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D37.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D38.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D39.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D40.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D41.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D42.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D43.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D44.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D45.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D46.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D47.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D48.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D49.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D50.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D51.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D52.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/D53.svg | Historical | Tư liệu sơ đồ thiết kế trước khi chốt | Đối chiếu lịch sử |
| docs/v3/18-diagrams/svg/v31_architecture.svg | Documentation | v31 architecture | Đối chiếu svg |
| docs/v3/18-diagrams/svg/v31_erd.svg | Documentation | v31 erd | Đối chiếu svg |
| docs/v3/18-diagrams/svg/v31_evaluation.svg | Documentation | v31 evaluation | Đối chiếu svg |
| docs/v3/18-diagrams/svg/v31_jobs.svg | Documentation | v31 jobs | Đối chiếu svg |
| docs/v3/18-diagrams/svg/v31_lifecycle.svg | Documentation | v31 lifecycle | Đối chiếu svg |
| docs/v3/19-thesis/CHAPTER_01_INTRODUCTION.md | Documentation | CHAPTER 01 INTRODUCTION | Đối chiếu 19-thesis |
| docs/v3/19-thesis/CHAPTER_02_THEORETICAL_FOUNDATION.md | Documentation | CHAPTER 02 THEORETICAL FOUNDATION | Đối chiếu 19-thesis |
| docs/v3/19-thesis/CHAPTER_03_ANALYSIS_AND_DESIGN.md | Documentation | CHAPTER 03 ANALYSIS AND DESIGN | Đối chiếu 19-thesis |
| docs/v3/19-thesis/CHAPTER_04_IMPLEMENTATION.md | Documentation | CHAPTER 04 IMPLEMENTATION | Đối chiếu 19-thesis |
| docs/v3/19-thesis/CHAPTER_05_EXPERIMENTAL_EVALUATION.md | Documentation | CHAPTER 05 EXPERIMENTAL EVALUATION | Đối chiếu 19-thesis |
| docs/v3/19-thesis/CHAPTER_06_CONCLUSION.md | Documentation | CHAPTER 06 CONCLUSION | Đối chiếu 19-thesis |
| docs/v3/19-thesis/DEFENSE_QUESTIONS_AND_ANSWERS.md | Documentation | DEFENSE QUESTIONS AND ANSWERS | Đối chiếu 19-thesis |
| docs/v3/19-thesis/MASTER_TECHNICAL_REPORT.md | Documentation | MASTER TECHNICAL REPORT | Đối chiếu 19-thesis |
| docs/v3/19-thesis/RESEARCH_LIMITATIONS.md | Documentation | RESEARCH LIMITATIONS | Đối chiếu 19-thesis |
| docs/v3/19-thesis/TECHNICAL_CONTRIBUTIONS.md | Documentation | TECHNICAL CONTRIBUTIONS | Đối chiếu 19-thesis |
| docs/v3/19-thesis/THESIS_ABBREVIATIONS.md | Documentation | THESIS ABBREVIATIONS | Đối chiếu 19-thesis |
| docs/v3/19-thesis/THESIS_FIGURES_INDEX.md | Documentation | THESIS FIGURES INDEX | Đối chiếu 19-thesis |
| docs/v3/19-thesis/THESIS_GLOSSARY.md | Documentation | THESIS GLOSSARY | Đối chiếu 19-thesis |
| docs/v3/19-thesis/THESIS_TABLES_INDEX.md | Documentation | THESIS TABLES INDEX | Đối chiếu 19-thesis |
| docs/v3/20-releases/V3_AI_PIPELINE_TRACE.json | Documentation | V3 AI PIPELINE TRACE | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_BUSINESS_RULE_CATALOG.md | Documentation | V3 BUSINESS RULE CATALOG | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_DATABASE_SCHEMA.md | Documentation | V3 DATABASE SCHEMA | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_EXECUTIVE_SUMMARY.md | Documentation | V3 EXECUTIVE SUMMARY | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_MASTER_SYSTEM_REPORT.md | Documentation | V3 MASTER SYSTEM REPORT | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_PERFORMANCE_BENCHMARK.md | Documentation | V3 PERFORMANCE BENCHMARK | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_QUESTION_QUALITY_REPORT.md | Documentation | V3 QUESTION QUALITY REPORT | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_RESEARCH_SOURCE_AUDIT.md | Documentation | V3 RESEARCH SOURCE AUDIT | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_SECURITY_AUDIT.md | Documentation | V3 SECURITY AUDIT | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_SYSTEM_SCORECARD.md | Documentation | V3 SYSTEM SCORECARD | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_TECHNOLOGY_INVENTORY.json | Documentation | V3 TECHNOLOGY INVENTORY | Đối chiếu 20-releases |
| docs/v3/20-releases/V3_TEST_EXECUTION_REPORT.md | Documentation | V3 TEST EXECUTION REPORT | Đối chiếu 20-releases |
| docs/v3/DOCUMENTATION_INDEX.md | Documentation | DOCUMENTATION INDEX | Đối chiếu v3 |
| docs/v3/IMPLEMENTATION_TRACEABILITY.csv | Documentation | IMPLEMENTATION TRACEABILITY | Đối chiếu v3 |
| docs/v3/review-package/01_MASTER_SYSTEM_REPORT.md | Release | Hồ sơ nghiệm thu 01 | Hội đồng và QA |
| docs/v3/review-package/02_IMPLEMENTATION_STATUS.md | Release | Hồ sơ nghiệm thu 02 | Hội đồng và QA |
| docs/v3/review-package/03_BUSINESS_SPECIFICATION.md | Release | Hồ sơ nghiệm thu 03 | Hội đồng và QA |
| docs/v3/review-package/04_TECHNOLOGY_STACK_AND_ADR.md | Release | Hồ sơ nghiệm thu 04 | Hội đồng và QA |
| docs/v3/review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md | Release | Hồ sơ nghiệm thu 05 | Hội đồng và QA |
| docs/v3/review-package/06_DATABASE_DESIGN.md | Release | Hồ sơ nghiệm thu 06 | Hội đồng và QA |
| docs/v3/review-package/07_API_CONTRACT.md | Release | Hồ sơ nghiệm thu 07 | Hội đồng và QA |
| docs/v3/review-package/08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE.md | Release | Hồ sơ nghiệm thu 08 | Hội đồng và QA |
| docs/v3/review-package/09_RAG_TECHNICAL_SPECIFICATION.md | Release | Hồ sơ nghiệm thu 09 | Hội đồng và QA |
| docs/v3/review-package/10_QUESTION_GENERATION_SPECIFICATION.md | Release | Hồ sơ nghiệm thu 10 | Hội đồng và QA |
| docs/v3/review-package/11_QUESTION_TYPES_AND_PEDAGOGY.md | Release | Hồ sơ nghiệm thu 11 | Hội đồng và QA |
| docs/v3/review-package/12_QQAF_COMPLETE_SPECIFICATION.md | Release | Hồ sơ nghiệm thu 12 | Hội đồng và QA |
| docs/v3/review-package/13_AI_EVALUATION_AND_HUMAN_REVIEW.md | Release | Hồ sơ nghiệm thu 13 | Hội đồng và QA |
| docs/v3/review-package/14_ACADEMIC_FOUNDATION_AND_REFERENCES.md | Release | Hồ sơ nghiệm thu 14 | Hội đồng và QA |
| docs/v3/review-package/15_SECURITY_TESTING_AND_SCORECARD.md | Release | Hồ sơ nghiệm thu 15 | Hội đồng và QA |
| docs/v3/review-package/16_BENCHMARK_AND_EXPERIMENTAL_RESULTS.md | Release | Hồ sơ nghiệm thu 16 | Hội đồng và QA |
| docs/v3/review-package/17_RUNTIME_EVIDENCE.json | Release | Hồ sơ nghiệm thu 17 | Hội đồng và QA |
| docs/v3/review-package/18_RELEVANT_SOURCE_SNAPSHOT.md | Release | Hồ sơ nghiệm thu 18 | Hội đồng và QA |
| docs/v3/review-package/19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md | Release | Hồ sơ nghiệm thu 19 | Hội đồng và QA |
| docs/v3/review-package/20_QQAF_CONSISTENCY_AND_CRITICAL_SOURCE_EVIDENCE.md | Release | Hồ sơ nghiệm thu 20 | Hội đồng và QA |
| frontend/.dockerignore | Project | .dockerignore | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/.env.example | Project | .env.example | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/Dockerfile | Project | Dockerfile | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/eslint.config.js | Project | eslint.config.js | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/index.html | Project | index.html | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/nginx.conf | Project | nginx.conf | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/package-lock.json | Project | package-lock.json | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/package.json | Project | package.json | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/public/images/body-background.png | Project | body-background.png | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/public/images/cict-logo.png | Project | cict-logo.png | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/public/images/ctu-logo.png | Project | ctu-logo.png | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/public/images/footer-background.png | Project | footer-background.png | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/public/images/header-background.png | Project | header-background.png | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/public/images/qbankctu-header-logo.png | Project | qbankctu-header-logo.png | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/public/images/qbankctu-logo.png | Project | qbankctu-logo.png | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/src/App.tsx | Client | Màn hình hoặc hàm App | Vite, App.tsx |
| frontend/src/main.tsx | Client | Màn hình hoặc hàm main | Vite, App.tsx |
| frontend/src/v3/AuthContext.tsx | Client | Màn hình hoặc hàm AuthContext | Vite, App.tsx |
| frontend/src/v3/__tests__/v3App.test.ts | Test | Kiểm tra v3App.test | pytest hoặc Vitest |
| frontend/src/v3/api.ts | Client | Màn hình hoặc hàm api | Vite, App.tsx |
| frontend/src/v3/components/CurriculumPanel.tsx | Client | Màn hình hoặc hàm CurriculumPanel | Vite, App.tsx |
| frontend/src/v3/components/ui/button.tsx | Client | Màn hình hoặc hàm button | Vite, App.tsx |
| frontend/src/v3/oidc.ts | Client | Màn hình hoặc hàm oidc | Vite, App.tsx |
| frontend/src/v3/pages/AdminAuditPage.tsx | Client | Màn hình hoặc hàm AdminAuditPage | Vite, App.tsx |
| frontend/src/v3/pages/BankAndExamsPage.tsx | Client | Màn hình hoặc hàm BankAndExamsPage | Vite, App.tsx |
| frontend/src/v3/pages/DashboardPage.tsx | Client | Màn hình hoặc hàm DashboardPage | Vite, App.tsx |
| frontend/src/v3/pages/DocumentsPage.tsx | Client | Màn hình hoặc hàm DocumentsPage | Vite, App.tsx |
| frontend/src/v3/pages/GeneratePage.tsx | Client | Màn hình hoặc hàm GeneratePage | Vite, App.tsx |
| frontend/src/v3/pages/LoginPage.tsx | Client | Màn hình hoặc hàm LoginPage | Vite, App.tsx |
| frontend/src/v3/pages/ReviewPage.tsx | Client | Màn hình hoặc hàm ReviewPage | Vite, App.tsx |
| frontend/src/v3/schemas.ts | Client | Màn hình hoặc hàm schemas | Vite, App.tsx |
| frontend/src/v3/styles.css | Client | Màn hình hoặc hàm styles | Vite, App.tsx |
| frontend/src/vite-env.d.ts | Client | Màn hình hoặc hàm vite-env.d | Vite, App.tsx |
| frontend/tsconfig.json | Project | tsconfig.json | Cấu hình, build hoặc hướng dẫn dự án |
| frontend/vite.config.ts | Project | vite.config.ts | Cấu hình, build hoặc hướng dẫn dự án |
| pyrightconfig.json | Project | pyrightconfig.json | Cấu hình, build hoặc hướng dẫn dự án |
| scripts/benchmarks/ablation_v31.py | Operations | Kịch bản ablation_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/admin_v31.py | Operations | Kịch bản admin_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/browser_v31.py | Operations | Kịch bản browser_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/cohort_prompt_v31.patch | Operations | Kịch bản cohort_prompt_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/cohort_v31.py | Operations | Kịch bản cohort_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/dedup_v31.py | Operations | Kịch bản dedup_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/evaluate_v31.py | Operations | Kịch bản evaluate_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/fetch_v31_comparators.py | Operations | Kịch bản fetch_v31_comparators | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/inventory_v31.py | Operations | Kịch bản inventory_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/live_db_v31.py | Operations | Kịch bản live_db_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/locustfile_v3.py | Operations | Kịch bản locustfile_v3 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/modes_v31.py | Operations | Kịch bản modes_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/ocr_v31.py | Operations | Kịch bản ocr_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/paddle_v31.py | Operations | Kịch bản paddle_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/paired_v31.patch | Operations | Kịch bản paired_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/parsing_v31.py | Operations | Kịch bản parsing_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/queue_v31.py | Operations | Kịch bản queue_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/render_v31.py | Operations | Kịch bản render_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/report_v31.py | Operations | Kịch bản report_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/retrieval_v31.py | Operations | Kịch bản retrieval_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/run_cpu_rag_dedup_ocr_benchmarks.py | Operations | Kịch bản run_cpu_rag_dedup_ocr_benchmarks | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/run_exp02_queue_bench.py | Operations | Kịch bản run_exp02_queue_bench | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/run_exp10_and_50plus.py | Operations | Kịch bản run_exp10_and_50plus | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/run_p0a_live_benchmark.py | Operations | Kịch bản run_p0a_live_benchmark | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/run_playwright_mutation_e2e.py | Operations | Kịch bản run_playwright_mutation_e2e | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/smoke_v31.py | Operations | Kịch bản smoke_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/benchmarks/snapshot_v31.py | Operations | Kịch bản snapshot_v31 | Tái lập, đối chứng, migration hoặc QA |
| scripts/qbankctu-stack.ps1 | Operations | Kịch bản qbankctu-stack | Tái lập, đối chứng, migration hoặc QA |
