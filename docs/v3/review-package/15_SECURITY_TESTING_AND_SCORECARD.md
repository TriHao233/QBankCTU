# 15 SECURITY TESTING AND SCORECARD

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng.

| Suite | Số ca |
| --- | --- |
| tests.test_p0a_semantic_entailment | 11 |
| tests.test_p0b_worker_fencing_faults | 12 |
| tests.test_p0c_real_exam_exports | 5 |
| tests.test_phase2_data_and_jobs | 4 |
| tests.test_phase3_document_intelligence | 7 |
| tests.test_phase4_knowledge | 3 |
| tests.test_phase5_hybrid_rag | 6 |
| tests.test_phase6_blueprint_and_generator | 6 |
| tests.test_phase7_evaluator_qqaf_refinement | 33 |
| tests.test_phase8_9_review_bank_and_exam | 3 |
| tests.test_phase_a_qqaf_and_bypass_fixes | 8 |
| tests.test_v3_security_guards | 6 |


| ID | Rủi ro và sửa đổi | Bằng chứng | Còn thiếu |
| --- | --- | --- | --- |
| P1 | Khóa học phần trước gỡ hoặc hạ vai trò phụ trách, kiểm tra active TEACHER. Form chương trình, PLO, CLO, phân công. | AdminAuditPage, CurriculumPanel, pytest competing_admin | Phạm vi thử ở một đơn vị, chưa có liên thông danh tính trường. |
| P0-A | Sai severity, thiếu Minor, sai thang, UNKNOWN. Catalog 1.1, kiểm tra tính đủ trước khi chấm. | phase_a, 20 | Chưa xác nhận giá trị sư phạm. |
| P0-A | Lộ key và dẫn sai nguồn. Tách DTO, lưu blind trước đối chiếu, bắt buộc câu trích có span. | P0A, live-db | Có ca mô hình thiếu hoặc sai trích dẫn. |
| P0-B | Worker hết lease. Đồng hồ DB, khóa bản ghi, fencing trước commit, hủy khi mất heartbeat. | QF01–08, expiry | Chưa thử HA đa máy. |
| P0-C | Mất điểm khi đổi dạng. Chặn tương tác không tương đương, kiểm tra tập đáp án, tách mã đề. | P0C, browser | Chưa import LMS thật. |
| P1 | Cách ly trang quét, tải bản gốc, xác minh và lưu bản mới. | mixed, ocr-log | Đã so sánh PaddleOCR trên mẫu nhân tạo. Cần tập thực nhiều môn. |
| P1 | Tái sử dụng token, quyền, replay sự kiện, lịch sử sau revision. | protocol, revision, recheck | Chưa có IdP trường và pentest. |
| P1 | Sai ngôn ngữ và trùng câu. Chặn sai ngôn ngữ rõ ràng, tách chuỗi trong ngoặc kép. | phase6, dedup | Heuristic không bảo đảm văn phong, FP và FN vẫn cao. |
| P1 | Sinh, chấm và sửa bảy dạng. | cohort, gemma3, llama, live-db | Chưa có chuỗi hoàn chỉnh đến ngân hàng cho từng dạng. |


| Ca | Kỳ vọng |
| --- | --- |
| 99 điểm và có CRITICAL hoặc MAJOR | Chặn AI_VERIFIED, không lấy trung bình bù. |
| Thiếu một MINOR áp dụng, UNKNOWN, trống bằng chứng, sai cặp verdict–score | Không phát hành điểm hợp lệ. Báo thiếu hoặc lỗi theo giai đoạn. |
| NOT_APPLICABLE do backend xác định | Loại khỏi mẫu số. Không tin N/A do LLM tự tuyên bố. |
| Phiên bản cũ, nguồn bị thu hồi, khác rubric_hash | Chặn dùng kết quả cũ, cần kiểm định lại. |
| Hồ sơ đủ và đạt hard gate, điểm ≥90 | Chỉ AI_VERIFIED, tiếp theo là claim và duyệt thủ công. |


## Điểm kiểm thử

Tỷ lệ đạt pytest = số ca đạt / toàn bộ ca báo cáo. Tỷ lệ lỗi tải là số yêu cầu lỗi / tổng yêu cầu. Chưa chấm điểm an toàn toàn hệ thống. Sáu điều kiện nghiệm thu được đếm độc lập, không cộng thành điểm chất lượng.

| Kết luận | Số gate |
| --- | --- |
| FAIL | 3 |
| PASS | 1 |
| BLOCKED | 2 |


| Gate | Trạng thái | Căn cứ |
| --- | --- | --- |
| IMPLEMENTATION_COMPLETE | FAIL | EXP-03/09/11/12/13/14 và kiểm định nội dung chưa đạt. Xem 02, 16. |
| INTEGRATION_COMPLETE | FAIL | live-db có 7 dạng, 0 AI_VERIFIED. Thiếu đường đi từ chính các câu mới tới phê duyệt và đề. |
| DOCKER_READY | PASS | inventory, active-code, db-after, cas-after, pytest, live-db, smoke, ddl-check. Phạm vi demo cục bộ tại thời điểm tạo lại. |
| DEMO_READY | FAIL | Hai gate đầu chưa đạt. Chưa đủ căn cứ dùng cho thi thật. |
| RESEARCH_VALIDATED | BLOCKED | Thiếu hai giảng viên độc lập, đối soát nhãn và kiểm định giữ lại theo tài liệu. |
| PRODUCTION_READY | BLOCKED | Thiếu hạ tầng được duyệt, IdP, TLS, S3, vLLM, HA, SLO, kiểm thử tải và bảo mật production. |


~~~~json
[
  "docker compose config -q",
  "docker compose build backend auth frontend",
  "docker compose up -d --force-recreate",
  "python -m v3_platform.bootstrap",
  "python -m pytest tests -p no:cacheprovider -q --tb=short --junitxml=/out/tests.xml",
  "npm run lint",
  "npm run test",
  "npm run build",
  "npm audit",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --live",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --type02",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --revision",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --recheck",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --security --load --ocr",
  "docker compose restart postgres backend worker",
  "python scripts/benchmarks/snapshot_v31.py after qbankctu",
  "python scripts/benchmarks/inventory_v31.py after",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --final --security --load --ocr",
  "python scripts/benchmarks/paddle_v31.py",
  "python /bench/ablation_v31.py --answer",
  "python scripts/benchmarks/live_db_v31.py --final",
  "python scripts/benchmarks/smoke_v31.py",
  "python scripts/benchmarks/report_v31.py",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --release --security --load --ocr",
  "python scripts/benchmarks/live_db_v31.py --release",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --recheck --postfix",
  "python scripts/benchmarks/admin_v31.py",
  "python scripts/benchmarks/live_db_v31.py --postfix",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --recheck --order",
  "python scripts/benchmarks/run_playwright_mutation_e2e.py --final --accept --security --load --ocr",
  "python scripts/benchmarks/live_db_v31.py --accept",
  "python scripts/benchmarks/live_db_v31.py --order",
  "python scripts/benchmarks/render_v31.py"
]
~~~~



~~~~json
{
  "rotation": 200,
  "revoke": 200,
  "negative": {
    "redirect_uri": 400,
    "state": 400,
    "nonce": 400,
    "code_challenge_method": 400,
    "code_challenge": 400,
    "no_bearer": 401,
    "id_token": 401,
    "malformed": 401,
    "ropc": 400,
    "foreign_origin": 403,
    "wrong_scope": 403,
    "bad_pdf": 422,
    "refresh_reuse": 401,
    "reused_family": 401,
    "revoked_access": 401
  }
}
~~~~



~~~~json
{
  "users": 12,
  "duration_s": 30,
  "exit": 0,
  "stats": [
    {
      "Type": "GET",
      "Name": "GET /api/v3/auth/me",
      "Request Count": "140",
      "Failure Count": "0",
      "Median Response Time": "26",
      "Average Response Time": "94.29790214635432",
      "Min Response Time": "17.039400059729815",
      "Max Response Time": "2081.396999768913",
      "Average Content Size": "174.0",
      "Requests/s": "4.80390758873213",
      "Failures/s": "0.0",
      "50%": "26",
      "66%": "31",
      "75%": "39",
      "80%": "43",
      "90%": "93",
      "95%": "140",
      "98%": "2100",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/documents",
      "Request Count": "145",
      "Failure Count": "0",
      "Median Response Time": "31",
      "Average Response Time": "67.27928757539084",
      "Min Response Time": "22.595399990677834",
      "Max Response Time": "2086.842200253159",
      "Average Content Size": "3681.0",
      "Requests/s": "4.975475716901135",
      "Failures/s": "0.0",
      "50%": "31",
      "66%": "37",
      "75%": "45",
      "80%": "54",
      "90%": "72",
      "95%": "87",
      "98%": "110",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/exams",
      "Request Count": "110",
      "Failure Count": "0",
      "Median Response Time": "31",
      "Average Response Time": "74.08077548766",
      "Min Response Time": "19.082600250840187",
      "Max Response Time": "2055.156399961561",
      "Average Content Size": "511.0",
      "Requests/s": "3.7744988197181026",
      "Failures/s": "0.0",
      "50%": "31",
      "66%": "36",
      "75%": "42",
      "80%": "46",
      "90%": "63",
      "95%": "90",
      "98%": "210",
      "99%": "2000",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/jobs",
      "Request Count": "109",
      "Failure Count": "0",
      "Median Response Time": "28",
      "Average Response Time": "36.374089914724365",
      "Min Response Time": "17.63959974050522",
      "Max Response Time": "207.69609976559877",
      "Average Content Size": "4153.183486238532",
      "Requests/s": "3.7401851940843014",
      "Failures/s": "0.0",
      "50%": "28",
      "66%": "33",
      "75%": "39",
      "80%": "41",
      "90%": "58",
      "95%": "72",
      "98%": "120",
      "99%": "120",
      "99.9%": "210",
      "99.99%": "210",
      "100%": "210"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/question-bank",
      "Request Count": "92",
      "Failure Count": "0",
      "Median Response Time": "40",
      "Average Response Time": "52.0689554117701",
      "Min Response Time": "27.819199953228235",
      "Max Response Time": "287.22359985113144",
      "Average Content Size": "22.0",
      "Requests/s": "3.156853558309686",
      "Failures/s": "0.0",
      "50%": "40",
      "66%": "44",
      "75%": "52",
      "80%": "59",
      "90%": "84",
      "95%": "110",
      "98%": "260",
      "99%": "290",
      "99.9%": "290",
      "99.99%": "290",
      "100%": "290"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/questions",
      "Request Count": "142",
      "Failure Count": "0",
      "Median Response Time": "53",
      "Average Response Time": "93.76241547108012",
      "Min Response Time": "33.78499997779727",
      "Max Response Time": "2077.1158998832107",
      "Average Content Size": "12967.0",
      "Requests/s": "4.872534839999732",
      "Failures/s": "0.0",
      "50%": "53",
      "66%": "65",
      "75%": "73",
      "80%": "75",
      "90%": "110",
      "95%": "140",
      "98%": "300",
      "99%": "2100",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "GET",
      "Name": "GET /api/v3/subjects",
      "Request Count": "140",
      "Failure Count": "0",
      "Median Response Time": "27",
      "Average Response Time": "38.1943414320371",
      "Min Response Time": "17.330999951809645",
      "Max Response Time": "221.5219996869564",
      "Average Content Size": "143.0",
      "Requests/s": "4.80390758873213",
      "Failures/s": "0.0",
      "50%": "27",
      "66%": "34",
      "75%": "39",
      "80%": "46",
      "90%": "70",
      "95%": "110",
      "98%": "160",
      "99%": "180",
      "99.9%": "220",
      "99.99%": "220",
      "100%": "220"
    },
    {
      "Type": "GET",
      "Name": "GET /health/ready",
      "Request Count": "182",
      "Failure Count": "0",
      "Median Response Time": "7",
      "Average Response Time": "32.093098880927805",
      "Min Response Time": "3.596300259232521",
      "Max Response Time": "2056.696199811995",
      "Average Content Size": "64.0",
      "Requests/s": "6.245079865351769",
      "Failures/s": "0.0",
      "50%": "7",
      "66%": "9",
      "75%": "11",
      "80%": "12",
      "90%": "18",
      "95%": "23",
      "98%": "41",
      "99%": "2000",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    },
    {
      "Type": "",
      "Name": "Aggregated",
      "Request Count": "1060",
      "Failure Count": "0",
      "Median Response Time": "30",
      "Average Response Time": "60.720398863074635",
      "Min Response Time": "3.596300259232521",
      "Max Response Time": "2086.842200253159",
      "Average Content Size": "2775.488679245283",
      "Requests/s": "36.37244317182899",
      "Failures/s": "0.0",
      "50%": "30",
      "66%": "39",
      "75%": "45",
      "80%": "52",
      "90%": "72",
      "95%": "110",
      "98%": "180",
      "99%": "2000",
      "99.9%": "2100",
      "99.99%": "2100",
      "100%": "2100"
    }
  ]
}
~~~~



~~~~json
[
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_fail_closed_without_semantic_verifier_despite_100pct_lexical_overlap",
    "time": "0.002"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_adversarial_negation_flip_high_lexical_overlap_caught_as_contradicted",
    "time": "0.002"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_low_lexical_overlap_valid_paraphrase_is_supported",
    "time": "0.002"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_unintended_second_correct_distractor_triggers_critical_a03",
    "time": "0.001"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_conflicting_sources_and_unreferenced_verdict_downgraded_fail_closed",
    "time": "0.003"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_valid_citation_does_not_entail_unsupported_answer_and_revoked_source_blocked",
    "time": "0.001"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_99_score_wrong_answer_always_blocked_by_hard_gate",
    "time": "0.001"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_semantic_verifier_same_family_rejected_and_error_maps_to_evaluation_error",
    "time": "0.003"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_p0a_claim_decomposition_covers_all_7_question_types",
    "time": "0.001"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_atomic_transport_label_never_supplies_or_repairs_an_invalid_citation",
    "time": "0.011"
  },
  {
    "classname": "tests.test_p0a_semantic_entailment",
    "name": "test_source_quote_candidates_preserve_units_accents_and_visibility",
    "time": "0.001"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf01_split_brain_lease_reclaim_blocks_stale_worker_generation_writes",
    "time": "0.122"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf02_split_brain_lease_reclaim_blocks_stale_evaluation_writes",
    "time": "0.040"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf03_cancel_while_running_blocks_late_commits_and_heartbeat",
    "time": "0.018"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf04_source_document_revoked_mid_flight_aborts_atomically",
    "time": "0.015"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf05_worker_crash_reclaim_and_dead_letter_after_max_attempts",
    "time": "0.018"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf06_crash_after_business_commit_replays_idempotently_zero_duplicates",
    "time": "0.106"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf07_multi_worker_skip_locked_contention_zero_double_claims",
    "time": "0.242"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_qf08_heartbeat_thread_detects_stolen_fence_and_sse_replay_order",
    "time": "0.284"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_expired_without_reclaim_denies_all_effects",
    "time": "0.019"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_expiry_after_flush_rolls_back_uncommitted_event",
    "time": "0.012"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_db_gate_claim_concurrency_review_and_revocation",
    "time": "0.306"
  },
  {
    "classname": "tests.test_p0b_worker_fencing_faults",
    "name": "test_competing_admin_demotion_and_removal_cannot_orphan_subject",
    "time": "0.097"
  },
  {
    "classname": "tests.test_p0c_real_exam_exports",
    "name": "test_p0c_real_pdf_and_docx_binary_all_7_types_vietnamese_and_zero_answer_leakage",
    "time": "0.187"
  },
  {
    "classname": "tests.test_p0c_real_exam_exports",
    "name": "test_p0c_moodle_xml_and_gift_spec_compliant_for_all_6_compatible_types_and_xss_safe",
    "time": "0.003"
  },
  {
    "classname": "tests.test_p0c_real_exam_exports",
    "name": "test_p0c_historical_exam_snapshot_immutable_after_source_question_edit",
    "time": "0.042"
  },
  {
    "classname": "tests.test_p0c_real_exam_exports",
    "name": "test_block_moodle_scoring_loss",
    "time": "0.001"
  },
  {
    "classname": "tests.test_p0c_real_exam_exports",
    "name": "test_all_response_subsets_match_moodle_fraction_policy",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase2_data_and_jobs",
    "name": "test_v3_alembic_migrations_exist_and_contain_required_ddl",
    "time": "0.006"
  },
  {
    "classname": "tests.test_phase2_data_and_jobs",
    "name": "test_hexagonal_adapter_protocols_declared",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase2_data_and_jobs",
    "name": "test_fenced_job_queue_idempotency_takeover_and_dead_letter",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase2_data_and_jobs",
    "name": "test_pgvector_store_version_and_subject_isolation",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase3_document_intelligence",
    "name": "test_docx_omml_formula_and_multilevel_headings",
    "time": "0.030"
  },
  {
    "classname": "tests.test_phase3_document_intelligence",
    "name": "test_markdown_single_line_math_table_separator_and_path_traversal",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase3_document_intelligence",
    "name": "test_txt_non_utf8_cp1252_and_utf16_decoding",
    "time": "0.096"
  },
  {
    "classname": "tests.test_phase3_document_intelligence",
    "name": "test_pdf_heading_heuristic_and_pypdf_table_formula_retention",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase3_document_intelligence",
    "name": "test_vietnamese_fold_handles_d_stroke",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase3_document_intelligence",
    "name": "test_unreadable_block_flagged_and_lecturer_ocr_edit_creates_new_version",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase3_document_intelligence",
    "name": "test_canonical_ocr_edit_syncs_immutable_span_and_provenance",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase4_knowledge",
    "name": "test_global_knowledge_map_traverses_all_sections_non_it_domain",
    "time": "0.005"
  },
  {
    "classname": "tests.test_phase4_knowledge",
    "name": "test_knowledge_unit_rejects_missing_source_spans",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase4_knowledge",
    "name": "test_unreadable_blocks_are_skipped_not_fabricated",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase5_hybrid_rag",
    "name": "test_parent_child_chunking_preserves_formula_conditions_and_cross_page_prose",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase5_hybrid_rag",
    "name": "test_okapi_bm25_vietnamese_diacritics_and_folded_fallback",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase5_hybrid_rag",
    "name": "test_exact_rrf_formula",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase5_hybrid_rag",
    "name": "test_hybrid_retriever_scope_isolation_and_server_side_evidence_handles",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase5_hybrid_rag",
    "name": "test_corrective_retrieval_distinguishes_sufficient_insufficient_contradictory",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase5_hybrid_rag",
    "name": "test_six_mode_retrieval_ablation_metrics",
    "time": "0.005"
  },
  {
    "classname": "tests.test_phase6_blueprint_and_generator",
    "name": "test_all_seven_standardized_question_type_schemas",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase6_blueprint_and_generator",
    "name": "test_blueprint_solver_feasible_infeasible_and_partial",
    "time": "0.612"
  },
  {
    "classname": "tests.test_phase6_blueprint_and_generator",
    "name": "test_evidence_first_generator_rejects_fabricated_citation_and_duplicates",
    "time": "0.007"
  },
  {
    "classname": "tests.test_phase6_blueprint_and_generator",
    "name": "test_answer_position_balancer_eliminates_b_bias_and_respects_shuffle_lock",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase6_blueprint_and_generator",
    "name": "test_v3_prompt_builder_domain_neutral_and_evidence_grounded",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase6_blueprint_and_generator",
    "name": "test_language_contract_rejects_clear_mismatch_but_keeps_quoted_examples",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_cross_family_dual_llm_independence_enforced",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_blind_solver_input_strips_answer_key_and_explanation",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_full_six_stage_pipeline_ai_verified_and_blind_disagreement",
    "time": "0.008"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_deterministic_validator_catches_sympy_aota_xss_context_leak_and_empirical_difficulty",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_unknown_not_pass_and_not_applicable_renormalization",
    "time": "0.003"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_corrective_refinement_targeted_repair_and_max_rounds_cap",
    "time": "0.007"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_sequential_gpu_scheduler_never_co_loads_models",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[minor]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[major]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[B02]",
    "time": "0.003"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[major_unknown]",
    "time": "0.003"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[forged_na]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[all_na]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[unknown_id]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[duplicate]",
    "time": "0.003"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[enum]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[nan]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[inf]",
    "time": "0.003"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[wrong_source]",
    "time": "0.003"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[tamper_validator]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[forged_quote]",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_incomplete_or_malformed_never_gets_official_score[score_conflict]",
    "time": "0.003"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_exact_qqaf_thresholds",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_targeted_repair_preserves_server_metadata_and_forgets_previous_verdict",
    "time": "0.004"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_recovery_does_not_reset_repair_budget",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_type_code_and_canonical_applicability_are_identical_for_all_seven_types",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_boolean_option_count_does_not_require_an_llm_or_a_synthetic_answer_list[True]",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_boolean_option_count_does_not_require_an_llm_or_a_synthetic_answer_list[False]",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_d15_requires_order_and_shuffle_lock_for_numeric_options[choices0-True-PASS]",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_d15_requires_order_and_shuffle_lock_for_numeric_options[choices1-True-PASS]",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_d15_requires_order_and_shuffle_lock_for_numeric_options[choices2-True-FAIL]",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_d15_requires_order_and_shuffle_lock_for_numeric_options[choices3-False-FAIL]",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase7_evaluator_qqaf_refinement",
    "name": "test_d15_requires_order_and_shuffle_lock_for_numeric_options[choices4-True-None]",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase8_9_review_bank_and_exam",
    "name": "test_review_lifecycle_blocks_ai_and_human_bypasses_sod_admin_concurrency_and_unchecked_checklist",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase8_9_review_bank_and_exam",
    "name": "test_approved_revision_immutability_and_source_revocation_suspension",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase8_9_review_bank_and_exam",
    "name": "test_exam_assembly_blocks_draft_preserves_snapshots_shuffles_safely_and_enforces_export_matrix",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_qqaf_catalog_has_71_unique_canonical_ids_and_validators_match",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_compute_qqaf_score_rejects_unknown_id_and_enforces_worst_verdict_wins",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_missing_evaluator_criteria_returns_evaluation_incomplete_not_ai_failed",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_evidence_verifier_never_returns_supported_without_retriever_or_scope",
    "time": "0.000"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_blind_solver_error_produces_evaluation_error_and_receives_independent_evidence",
    "time": "0.001"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_v3_workflow_blocks_admin_draft_bypass_and_unchecked_checklist",
    "time": "0.002"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_frozen_prompt_criteria_including_severity_and_weight",
    "time": "0.006"
  },
  {
    "classname": "tests.test_phase_a_qqaf_and_bypass_fixes",
    "name": "test_g05_pool_fingerprint_and_duplicates",
    "time": "0.001"
  },
  {
    "classname": "tests.test_v3_security_guards",
    "name": "test_ssrf_and_env_var_whitelist_block_private_ips_metadata_and_secrets",
    "time": "0.000"
  },
  {
    "classname": "tests.test_v3_security_guards",
    "name": "test_upload_magic_bytes_blocks_spoofed_executables_and_accepts_valid_pdf_docx",
    "time": "0.000"
  },
  {
    "classname": "tests.test_v3_security_guards",
    "name": "test_prompt_delimiter_escaping_and_moodle_html_xss_sanitization",
    "time": "0.000"
  },
  {
    "classname": "tests.test_v3_security_guards",
    "name": "test_cas_storage_blocks_path_traversal_and_detects_tampering",
    "time": "0.003"
  },
  {
    "classname": "tests.test_v3_security_guards",
    "name": "test_v3_actor_rbac_forbids_admin_review_and_cross_subject_idor",
    "time": "0.000"
  },
  {
    "classname": "tests.test_v3_security_guards",
    "name": "test_bad_signatures_and_unsafe_archives_are_rejected",
    "time": "0.001"
  }
]
~~~~


## Lượt bổ sung sau khắc phục

Đợt recovery-db ngày 18/12 theo UTC bị ngắt sau khi đã lưu v1 và tạo bản sửa. Khi Docker hoạt động lại, job_c9fd8bbcf702 được lấy lại với fencing_token 2. Một câu, hai phiên bản, ba lần giải mù, hai báo cáo. Bản sửa có nội dung tiếng Anh nhưng metadata vi. Đã khóa ngôn ngữ, phạm vi nguồn, trọng số và các trường phê duyệt tại adapter, tính số vòng sửa theo chuỗi cha. Chưa xác định nguyên nhân dừng Docker.

Đợt final-db khởi tạo lại từ bản sao lưu, cùng tài liệu thử và TYPE-02 tiếng Anh. Có 1 câu, 1 phiên bản, 1 báo cáo. Trình duyệt chạy lại qua luồng xác thực, tải tệp, sinh và chấm, SSE, xem 71 ID, tải đề có sẵn, OCR hỗn hợp, kiểm tra bảo mật và Locust. Lượt tải riêng của TYPE-02 có 1036 yêu cầu, 0 lỗi, p95 48 ms, p99 2000 ms. Không gộp với đợt 1.060 yêu cầu hay cohort 56. Tên file final chỉ lần xác nhận sau sửa, không thay kết quả trước sửa.
| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-02 | en | qv_a45034d207e3 | AI_GENERATED | AI_FAILED | 78.11 | CONTRADICTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['A', 'C'] != generator key ['A', 'C', 'D']. Generator key preserved; flagged for verification/revision.", 'EVIDENCE_CONTRADICTED', "CRITICAL_FAILURES: ['A02', 'A05', 'B02', 'D07', 'E02']", "MAJOR_FAILURES: ['C06', 'E03', 'E04', 'E05', 'E06', 'E07', 'E09']"] |


Bản sát cuối nhận 87,88 nhưng còn lỗi. Bản chạy trên DB được khôi phục sau sửa có một phiên bản TYPE-02 bằng tiếng Anh, đạt 78,11 và bị chặn AI_FAILED. Blind Solver chọn A, C trong khi khóa có A, C, D. Không có sửa tự động cho lỗi này. Việc bảo toàn metadata khi có sửa được xác nhận bằng test hồi quy. Đợt release-db bên dưới kiểm tra thêm các vòng sửa thực tế.

## Lượt mới nhất với cả bảy dạng

Playwright chạy trên bản sao demo tách biệt với Ollama thật. Job job_af69c04a1cf3 tạo 7/7 bản nháp. Bộ release-db có 11 phiên bản, 11 lần giải mù, 11 báo cáo, 781 dòng tiêu chí. Mỗi báo cáo có đủ mã, kết quả UNKNOWN vẫn chặn kiểm định. Phân bố quyết định là 6 EVALUATION_INCOMPLETE, 4 NEEDS_REVISION, 1 AI_FAILED. Không câu nào qua AI_VERIFIED. Các file đề tải trong thử nghiệm thuộc đề demo đã có.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_2fd531387c4f | AI_GENERATED | NEEDS_REVISION | 86.37 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']"] |
| TYPE-03 | vi | qv_ef055a183ea5 | REFINED | NEEDS_REVISION | 86.07 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']"] |
| TYPE-03 | vi | qv_20f53c6994e3 | REFINED | EVALUATION_INCOMPLETE | None | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']", "EVALUATION_INCOMPLETE: ['A10']"] |
| TYPE-04 | vi | qv_508ec712ecba | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved 'Kiểm chứng suy diễn ngữ nghĩa' != generator key ['Kiểm định độc lập', 'Bước 2']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C02', 'E10']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-05 | vi | qv_588b50f07df1 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved {'L1': 'R1', 'L2': 'R2', 'L3': 'R3'} != generator key {'L1': 'R3', 'L2': 'R4', 'L3': 'R1'}. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E06', 'E07', 'F04']", "EVALUATION_INCOMPLETE: ['E03']"] |
| TYPE-07 | vi | qv_5561caab3b05 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ['UNINTENDED_CORRECT_DISTRACTORS', "CRITICAL_FAILURES: ['A03', 'D07']", "MAJOR_FAILURES: ['C06', 'E09']", "EVALUATION_INCOMPLETE: ['UNPROVEN_CLAIM:claim_scen_A', 'UNPROVEN_CLAIM:claim_scen_C', 'UNPROVEN_CLAIM:claim_scen_D']"] |
| TYPE-06 | vi | qv_9e16c00663ea | AI_GENERATED | NEEDS_REVISION | 90.61 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-06 | vi | qv_5fd7ee6321a9 | REFINED | NEEDS_REVISION | 90.61 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-06 | vi | qv_59571989a199 | REFINED | AI_FAILED | 91.25 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-01 | vi | qv_8125cbfaec6f | AI_GENERATED | EVALUATION_INCOMPLETE | None | INSUFFICIENT_EVIDENCE | ["MAJOR_FAILURES: ['D06', 'E08', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B02', 'D15', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-02 | vi | qv_2621aeacaf82 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['B'] != generator key ['B', 'D']. Generator key preserved; flagged for verification/revision.", 'UNINTENDED_CORRECT_DISTRACTORS', "CRITICAL_FAILURES: ['A02', 'A03']", "MAJOR_FAILURES: ['D08', 'D09', 'E10']", "EVALUATION_INCOMPLETE: ['D15', 'UNPROVEN_CLAIM:claim_opt_A', 'UNPROVEN_CLAIM:claim_opt_C']"] |


### Hiệu quả tự sửa

| Dạng | Vòng | SHA đổi | Thời gian giữa báo cáo (giây) | Trước | Sau | Quyết định sau |
| --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | 1 | False | 63.46 | 86.37 | 86.07 | NEEDS_REVISION |
| TYPE-03 | 2 | False | 61.89 | 86.07 | None | EVALUATION_INCOMPLETE |
| TYPE-06 | 1 | True | 67.01 | 90.61 | 90.61 | NEEDS_REVISION |
| TYPE-06 | 2 | True | 68.94 | 90.61 | 91.25 | AI_FAILED |


Có 0/4 lần chuyển thành AI_VERIFIED. Thời gian tính cả sửa, đổi model và chấm lại. Chưa đo điện năng hay chi phí tiền tệ. TYPE-06 đạt 91,25 ở vòng cuối nhưng bất đồng đáp án vẫn chặn. Hai lượt TYPE-03 lặp nội dung cũ. Bản sửa sau lượt này dừng nếu hồi đáp chỉ đổi metadata, kèm trích đoạn nguồn vào yêu cầu sửa. Kiểm thử hồi quy xác nhận nhánh dừng. Lần kiểm tra lại dưới đây đã có đủ hai vòng sửa trước đó, chưa đo lại hiệu quả sửa trên một cohort mới.

### Kiểm tra lại TYPE-03 sau sửa

postfix-db chứa cả đợt trước. Chỉ tính báo cáo mới theo ID. D01 có kết quả PASS từ stage1_deterministic. Đây là kiểm tra cấu trúc có hai khả năng trả lời. Quyết định toàn câu vẫn phụ thuộc vào giải mù, bằng chứng và các tiêu chí còn lại.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_20f53c6994e3 | REFINED | AI_FAILED | 89.84 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E04', 'F05']"] |


### Kiểm tra quy tắc thứ tự và câu phủ định

Trong release-db, lý do của C06 đôi khi ghi nhận câu khẳng định nhưng lại kết luận FAIL. D15 có trường hợp UNKNOWN khi model không tìm thấy thứ tự tự nhiên. Lượt order-db trên TYPE-01 đưa điều kiện đạt và không đạt có sẵn trong catalog cho model. Với dãy số thuần, backend xác minh dãy tăng hoặc giảm và khóa trộn. Các thang đo không rõ vẫn phải kiểm tra ngữ nghĩa. Không đổi điều kiện, trọng số hay ngưỡng. Năm ca hồi quy tách riêng bao gồm hai chiều, sai thứ tự, thiếu khóa trộn và lựa chọn phi số.

| ID | Tiêu chí | Bước | Kết quả | Lý do |
| --- | --- | --- | --- | --- |
| eval_b9494c38881a45daaba7f5ecda8bfde8 | C06 | stage5_llm_batch_3 | PASS | The question clearly states the problem and requires identifying a solution, avoiding unnecessary negation. |
| eval_b9494c38881a45daaba7f5ecda8bfde8 | D15 | stage5_llm_batch_4 | UNKNOWN | The question does not involve numerical values or ordered sequences that would necessitate evaluation based on ordinal score. |


| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-01 | vi | qv_8125cbfaec6f | AI_GENERATED | EVALUATION_INCOMPLETE | None | INSUFFICIENT_EVIDENCE | ["MAJOR_FAILURES: ['D06', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B02', 'D15', 'E03', 'SEMANTIC_PROOF']"] |


### Trình duyệt, bảo mật, tải và khởi động lại

Playwright đã chạy luồng giảng viên và 8 thao tác quản trị với dữ liệu tổng hợp. Admin tạo bộ môn, chương trình, PLO, học phần, CLO và phân công. Form chặn khoảng Bloom sai. API từ chối hạ vai trò và gỡ người phụ trách cuối với 409, từ chối Admin nhận duyệt với 403. Lần thử đầu dừng ở bộ chọn nhãn và lần tiếp theo vướng nút chưa sẵn sàng. Kịch bản đã sửa cách tìm hộp chọn theo vai trò và đợi nút khả dụng trước khi kiểm tra bàn phím. Có 15 ca âm OIDC và HTTP. So khớp OCR nguyên văn trên mẫu PDF có cả trang chữ và ảnh cho kết quả True.

Locust 12 người dùng mô phỏng chung tài khoản trong 30 giây. Có 1030 yêu cầu, 0 lỗi, p95 73 ms, p99 2100 ms. Trong 115 mẫu của lượt này, đỉnh RAM máy 16073240 KiB, WSL 8114163712 byte, GPU 4692 MiB. Các đỉnh riêng không cộng dồn. Khoảng lấy mẫu có thể bỏ qua đỉnh tức thời.

Sau khi khởi động lại PostgreSQL, backend và worker, dữ liệu định danh 17 bảng khớp với mốc trước. Tất cả 15 tham chiếu CAS có hash khớp. Lần đối soát tiếp theo sau khi Docker khởi động lại cũng giữ nguyên hash. Các mốc db-release và cas-isolated-release tách riêng khỏi demo gốc.


## Nghiệm thu sau sửa luồng tạo đề

Ca test_db_gate_claim_concurrency_review_and_revocation chạy trong PostgreSQL riêng với báo cáo và thao tác phê duyệt do test kiểm soát. Hai yêu cầu nhận duyệt cạnh tranh trả 200 và 409, checklist thiếu bị từ chối. Dữ liệu mất báo cáo nguồn, mất lời giải mù hoặc mất ma trận tiêu chí đều bị chặn. Bước tạo đề dùng bằng chứng và 71 kết quả đã lưu. Không suy ra SOLVED hay SUPPORTED từ trường trống.

BR-023 và BR-025 được kiểm tra bằng một snapshot và hai mã 101, 102. FK fk_v3_exam_item_qv_composite có tác vụ RESTRICT đã được PostgreSQL xác thực. Lệnh xóa phiên bản bị từ chối với SQLSTATE 23503. Sau thu hồi nguồn, bản ghi biến mất khỏi ngân hàng đủ điều kiện, tạo đề mới trả 409 và snapshot cũ không đổi. Phạm vi này là kiểm thử chức năng, không có giảng viên chấm dữ liệu thật.

Lượt accept-db chạy qua trình duyệt trên bản phục hồi riêng sau sửa chấm D15 và tạo đề. Có 1 câu, 1 lượt giải mù và 1 báo cáo thật. Hệ thống không cấp quyết định duyệt của con người cho các câu này. Ở TYPE-02, lời giải thích của E03 nói về độ khó trung bình nhưng chưa xác nhận đúng cấp Bloom. D07 và E02 có lỗi CRITICAL. Bản ghi giữ EVALUATION_INCOMPLETE và không có điểm công bố.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-02 | en | qv_0990b258c6ad | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["CRITICAL_FAILURES: ['D07', 'E02']", "MAJOR_FAILURES: ['C06', 'D04', 'D14', 'E09']", "EVALUATION_INCOMPLETE: ['E03']"] |


Có 15 ca âm kiểm soát truy cập và giao thức, OCR trùng nguyên văn mẫu kiểm tra là True. Locust 12 người dùng trong 30 giây ghi 1042 yêu cầu, 0 lỗi, p95 47 ms và p99 2000 ms. So khớp độc lập trước và sau restart trên 17 bảng và 15 tham chiếu lưu trữ. Xem db-accept-before, db-accept-after và cas-isolated-accept trong file 17.
