# BUSINESS RULE CATALOG · V3.1

[03_BUSINESS_SPECIFICATION](../review-package/03_BUSINESS_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| BR | Quy tắc | Mã | Kiểm tra | Kết luận trong phạm vi kiểm thử |
| --- | --- | --- | --- | --- |
| BR-001 | Generator chỉ được tạo câu hỏi ở trạng thái DRAFT. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-002 | Generator không được tự phê duyệt câu hỏi. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-003 | Evaluator phải sử dụng model khác Generator. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-004 | Evaluator không được sửa trực tiếp nội dung câu hỏi. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-005 | Evaluator phải đánh giá theo rubric có version. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-006 | Mỗi lần đánh giá phải lưu báo cáo riêng. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-007 | Có lỗi Critical thì không được chuyển AI_VERIFIED. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-008 | Còn lỗi Major thì phải xử lý trước khi thông qua. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-009 | AI không được chuyển câu hỏi sang COMPLETE. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-010 | Chỉ giảng viên có quyền mới được phê duyệt. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-011 | Chỉ câu hỏi AI_VERIFIED còn hiệu lực kiểm định mới được phê duyệt. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-012 | Chỉnh sửa nội dung làm mất hiệu lực kiểm định trước đó. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-013 | Câu hỏi sau khi sửa phải được kiểm định lại. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-014 | Không được ghi đè lịch sử phiên bản. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-015 | Không được ghi đè báo cáo kiểm định cũ. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-016 | Mỗi câu hỏi phải có nguồn tài liệu xác minh được. | ai_pipeline.py, generator_v3.py | phase6, live-db | FAIL |
| BR-017 | Không được tạo câu hỏi ngoài phạm vi kiến thức cho phép. | ai_pipeline.py, generator_v3.py | phase6, live-db | FAIL |
| BR-018 | Không được sinh câu hỏi mẫu thay thế khi AI lỗi. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-019 | Không được tạo câu hỏi trùng lặp chỉ để đủ số lượng. | ai_pipeline.py, generator_v3.py | phase6, live-db | FAIL |
| BR-020 | Số lần tự sửa phải có giới hạn. | ai_pipeline.py, generator_v3.py | phase6, live-db | PASS |
| BR-021 | Giảng viên từ chối phải ghi rõ lý do. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-022 | Phê duyệt phải lưu người thực hiện và thời điểm. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-023 | Chỉ câu hỏi COMPLETE còn hiệu lực mới được sử dụng tạo đề thi. | services.py, models.py | test_db_gate_claim_concurrency_review_and_revocation, fk_v3_exam_item_qv_composite | PASS |
| BR-024 | Câu hỏi đã sử dụng trong đề thi phải giữ nguyên snapshot. | services.py, blueprint_v3.py | phase8_9, P0C | PASS |
| BR-025 | Không xóa vật lý phiên bản câu hỏi đang được đề thi tham chiếu. | services.py, models.py | test_db_gate_claim_concurrency_review_and_revocation, fk_v3_exam_item_qv_composite | PASS |
| BR-026 | Độ khó dự kiến và độ khó thực nghiệm phải lưu riêng. | services.py, blueprint_v3.py | phase8_9, P0C | PASS |
| BR-027 | Không tự động thay đổi đáp án đúng sau khi phê duyệt. | services.py, blueprint_v3.py | phase8_9, P0C | PASS |
| BR-028 | Mọi chuyển trạng thái phải được backend xác thực. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-029 | Không sử dụng điểm chất lượng giả lập. | scoring_engine.py, 0003_qqaf_v11.py | phase7, phase_a, live-db | PASS |
| BR-030 | Tài liệu và câu hỏi phải được kiểm soát quyền truy cập. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | FAIL |
| BR-031 | Phê duyệt phải kiểm tra đúng phiên bản đã được AI đánh giá. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |
| BR-032 | Không được phê duyệt phiên bản đã bị thay đổi đồng thời. | router.py, services.py, state_machine_v3.py | phase8_9, QF, security_guards | PASS |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Business Rule Catalog (`BR-001` – `BR-046`)

> Extends verified V2 rules `BR-001`–`BR-025` (from `docs/system-audit/03_BUSINESS_REQUIREMENTS_AS_IS.md`) with V3 governance, Dual-LLM, QQAF, RAG, Blueprint, Security, and Exam rules (`BR-026`–`BR-046`).

| Rule ID | Domain | Rule Definition | Enforcement Layer |
|---|---|---|---|
| **BR-001–BR-007** | IAM & Catalog | Retained V2 rules: public register = `Teacher` (`PENDING`), locked staff profile post-activation, ≥1 active `Admin`, subject `DE_XUAT→HOAT_DONG` requires valid CLOs (`sum(weight)=1.0±0.01`, `bloom_target`) + ≥1 `PHU_TRACH`, only `HOAT_DONG` subjects accept work, PLO delete blocked if mapped. | `users/service.py`, `catalog/service.py`, `catalog/membership.py` |
| **BR-008–BR-009** | Taxonomy | Bloom × Question Type validity matrix enforced + capped by `primary_clo.bloom_target`; only active `KIEN_THUC`/`KY_NANG` CLOs may be `primary_clo_id`. | `questions/classification_rules.py`, `generation/plan_constraints.py` |
| **BR-010–BR-011** | Quotas & Overnight | Active job caps, `NOW <= 10`, `OVERNIGHT <= 50`, window `22:00–06:00` (`Asia/Ho_Chi_Minh`), capacity caps. | `generation/schemas.py`, `generation/scheduling.py` |
| **BR-012–BR-014** | Versioning | Immutable `question_versions`; `expected_version` optimistic lock (409); editing approved question starts revision without mutating `approved_version_id`. | `questions/service.py`, `questions/repository.py`, `questions/state_machine_v3.py` |
| **BR-015–BR-016** | AI Evaluation | Every generated/edited draft passes AI Evaluation before Human Review; Policy A/B floors (`faithfulness >= 0.50`, `answer_correctness >= 0.50`) and QQAF V1.0 Hard Quality Gate enforced deterministically. | `evaluation/scoring_engine.py`, `questions/workflow_service.py` |
| **BR-017–BR-021** | Human Review | Admin NEVER reviews/publishes; mandatory unchecked checklist enforced on server; rejection requires `rejection_type` + ≥10-char reason; CRITICAL issues cannot be overridden; claim lock 24h; secondary reviewer != primary reviewer. | `questions/workflow_service.py`, `questions/review_rules.py`, `questions/state_machine_v3.py` |
| **BR-022** | Evaluator Governance | Activating a new `EvaluatorVersion` requires passing all gold-dataset statistical gates (`κ ≥ 0.60`, `recall_fail ≥ 0.80`, Wilson LB `≥ 0.75`, error `≤ 2%`, repeatability `≥ 95%`, Spearman `≥ 0.50`, non-inferiority `≥ -0.03`). | `catalog/evaluator_benchmark.py`, `catalog/evaluator_versions.py` |
| **BR-023–BR-024** | Exam & Moodle | Exams only select valid, non-suspended `COMPLETE` (`approved_version_id`) snapshots; Moodle courses validated against `course_mappings`; Mock Publish never masquerades as real LMS sync. | `exams/service.py`, `exams/blueprint_v3.py`, `questions/workflow_service.py` |
| **BR-025** | Sharing / IDOR | `shared_scope = "SUBJECT"` grants read access **only** to active members in `subject_members` for that subject. | `documents/service.py`, `questions/service.py`, `questions/workflow_service.py` |
| **BR-026** | Upload Security | All uploads undergo extension + size (≤50MB) + magic-byte + OOXML ZIP-bomb validation before storage. | `core/security.py`, `modules/ocr/ocr.py` |
| **BR-027** | Document Integrity | Non-paged formats (DOCX/MD/TXT) store `page_number = NULL` with exact `unit_number`/`source_offsets`; OCR page edits synchronize into `content_blocks`; PDF tables/formulas are never silently dropped from RAG. | `documents/ingest/*`, `rag/chunking.py` |
| **BR-028** | Knowledge Grounding | Every `KnowledgeUnit` must reference ≥1 valid `source_span_id`; LLM inferences are never stored as verified facts. | `modules/knowledge/extractor.py` |
| **BR-029** | CLO Authority | Official CLOs belong exclusively to institutional/lecturer catalog; AI only outputs `ai_suggested_lo` / `proposed_clo` with evidence and rationale. | `modules/knowledge/extractor.py`, `modules/generation/question_types_v3.py` |
| **BR-030** | Exact BM25 & RRF | Sparse retrieval uses exact Robertson-Zaragoza Okapi BM25 (`k1=1.5, b=0.75`), fused with Dense BGE-M3 via `RRF(d) = Σ 1/(k + rank_i(d))` (`k=60`); never conflated with `ts_rank` or raw overlap. | `modules/rag/bm25.py`, `modules/rag/hybrid_v3.py` |
| **BR-031** | Corrective Retrieval & Handles | Corrective re-retrieval capped at 2 rounds returning `SUFFICIENT`/`INSUFFICIENT`/`CONTRADICTORY`/`UNRESOLVED`; prompts use `E1..En` handles mapped server-side to verified DB spans. | `modules/rag/corrective.py` |
| **BR-032** | Blueprint Feasibility | Blueprint CP-SAT solver returns `INFEASIBLE` or `PARTIALLY_FEASIBLE` with conflict diagnostics when knowledge capacity is insufficient; never silently drops constraints. | `modules/generation/blueprint.py` |
| **BR-033** | Generation Integrity | Zero silent citation replacement (`reattach` disabled for passing validation); zero `keep_duplicates=True` dedup bypass; balanced answer position shuffling; strict `vi`/`en` language compliance; domain-agnostic prompts. | `modules/generation/generator_v3.py`, `modules/generation/postprocessing.py` |
| **BR-034** | Dual-LLM Independence | Official configuration requires `evaluator_model != generator_model`; Blind Solver receives NO `correct_response`, `explanation`, or `option_rationales`; blind answer persisted prior to comparison. | `modules/evaluation/blind_solver.py`, `modules/evaluation/scoring_engine.py` |
| **BR-035** | QQAF Scoring Math | `NOT_APPLICABLE` excluded with transparent group weight renormalization; `UNKNOWN` never counted as `PASS` and never excluded to inflate score; anti-double-counting across `dedup_cluster`. | `modules/evaluation/scoring_engine.py` |
| **BR-036** | Hard Quality Gate | Any `CRITICAL` failure, `CRITICAL UNKNOWN`, unresolved `MAJOR`, Blind Solver unresolved disagreement, invalid schema, or missing evidence blocks `AI_VERIFIED` regardless of numeric score. | `modules/evaluation/scoring_engine.py` |
| **BR-037** | Refinement Cap | Automated Corrective Refinement capped at 2 rounds; every modification creates a new immutable `question_version` in `DRAFT` requiring full re-evaluation; exhaustion transitions to `AI_FAILED`. | `modules/evaluation/refinement.py` |
| **BR-038** | Separation of Duties & Suspension | Official exam questions default to `reviewer_id != author_id` (versioned SoD policy; optional versioned self-review policy never bypasses AI Evaluation); approved versions with severe defects can be immediately `SUSPENDED` from Question Bank without altering history. | `modules/questions/state_machine_v3.py` |
| **BR-039** | Safe Exam Shuffling & Export | Never shuffle options flagged `shuffle_locked=True` (natural numerical/logical order) or positional references; persist permutation + answer key mapping; report explicit export incompatibility rather than silently changing grading. | `modules/exams/blueprint_v3.py`, `modules/questions/moodle_xml_export.py` |
| **BR-040** | Transactional Persistence | `AI-evaluated version == Human-reviewed version == Approved version == Bank-referenced version`; exam items snapshot approved version immutably; outbox dead-letters after 5 failed attempts. | `backend/db/migrations/0026..0029`, `core/outbox.py` |
| **BR-041–BR-043** | Security Controls | `MOODLE_TOKEN_*` env whitelist; SSRF private/metadata IP block; HTML/XSS escaping on Moodle XML; prompt delimiter escaping (`</CONTEXT>`); Mongo `re.escape`; Demo Auth explicit secret; non-prod only. | `core/security.py`, `core/demo_auth.py` |
| **BR-044** | Demo GPU Scheduling | On RTX 3060 6GB: at most 1 LLM in VRAM (`keep_alive=0` stage transition), batch-generate then batch-evaluate; embedding, BM25, reranking, and OCR run on CPU; no silent fallback to paid cloud APIs. | `modules/evaluation/gpu_scheduler.py`, `core/gpu_coordination.py` |
| **BR-045–BR-046** | Reliability & Honesty | Technical job errors (`RETRYING`/`DEAD_LETTER`) never masquerade as domain `AI_FAILED`; `empirical_difficulty = NULL` without student response data; zero fabricated citations/metrics. | `core/job_recovery.py`, `modules/evaluation/scoring_engine.py` |
