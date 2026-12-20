# 09 RAG TECHNICAL SPECIFICATION

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Kho truy vấn được giới hạn theo subject và document_version. Tách parent và child, embedding BGE-M3 1024 chiều. Xếp hạng BM25 và dense được hợp nhất theo tổng nghịch đảo thứ hạng rồi rerank bằng BGE-Reranker-v2-M3. Tìm kiếm hiệu chỉnh không được dùng độ trùng từ làm phán quyết đúng. Khi thiếu nguồn, abstain hoặc chặn đánh giá. Xem mã hybrid_v3, pgvector_store và corrective trong 18. Kế hoạch EXPLAIN dưới đây là truy vấn chẩn đoán cùng phạm vi trên tập nhỏ, không chứng minh mỗi lượt runtime dùng HNSW.

| Lượt | Cách xếp hạng | Có đáp án | Đúng @1 | MRR |
| --- | --- | --- | --- | --- |
| bge | bge | 80 | 77 | 0.9812 |
| bge | sparse | 80 | 76 | 0.9604 |
| bge | bm25 | 80 | 72 | 0.9347 |
| bge | rrf | 80 | 77 | 0.9792 |
| e5 | e5 | 80 | 74 | 0.9573 |
| e5 | bm25 | 80 | 72 | 0.9347 |


| Cách | Đủ nguồn /80 | Từ chối /25 | Tổng |
| --- | --- | --- | --- |
| bge | 80 | 0 | 105 |
| bm25 | 77 | 1 | 105 |
| corrective_proxy | 70 | 23 | 105 |
| direct | 0 | 25 | 105 |
| fixed | 11 | 1 | 105 |
| flat | 20 | 1 | 105 |
| naive | 8 | 0 | 105 |
| parent_child | 76 | 1 | 105 |
| rrf | 79 | 0 | 105 |


### Qwen và câu trả lời có dẫn chứng

| Chiến lược | Chỉ số | Từ chối | Từ khóa tham chiếu | Có nguồn | Đạt quy tắc kỹ thuật | ms |
| --- | --- | --- | --- | --- | --- | --- |
| direct | 0 | True | False | False | False | 5435.61 |
| naive | 0 | True | True | False | False | 659.85 |
| fixed | 0 | True | False | False | False | 593.34 |
| flat | 0 | True | False | False | False | 562.6 |
| parent_child | 0 | True | False | False | False | 563.78 |
| bge | 0 | True | False | False | False | 593.81 |
| bm25 | 0 | True | False | False | False | 546.66 |
| rrf | 0 | True | False | False | False | 518.59 |
| corrective_proxy | 0 | True | False | False | False | 501.04 |
| direct | 6 | True | True | False | False | 751.11 |
| naive | 6 | True | False | False | False | 489.78 |
| fixed | 6 | True | False | False | False | 530.35 |
| flat | 6 | True | False | False | False | 578.76 |
| parent_child | 6 | True | False | False | False | 462.01 |
| bge | 6 | True | False | False | False | 498.35 |
| bm25 | 6 | True | False | False | False | 486.96 |
| rrf | 6 | True | False | False | False | 517.65 |
| corrective_proxy | 6 | True | True | False | False | 722.32 |
| direct | 80 | True | True | False | True | 538.75 |
| naive | 80 | True | True | False | True | 516.06 |
| fixed | 80 | True | True | False | True | 660.83 |
| flat | 80 | True | True | False | True | 696.4 |
| parent_child | 80 | True | True | False | True | 584.68 |
| bge | 80 | True | True | False | True | 586.55 |
| bm25 | 80 | True | True | False | True | 641.2 |
| rrf | 80 | True | True | False | True | 599.22 |
| corrective_proxy | 80 | True | True | False | True | 616.56 |

Cả 27 phản hồi có cờ abstain. Ba phản hồi vừa từ chối vừa trả lời, không có trích dẫn đạt quy tắc cho 18 trường hợp có đáp án. 9/9 ca âm có cờ từ chối. Đây là thí nghiệm chẩn đoán 3 truy vấn × 9 cách, không suy ra accuracy chung. Xem ACT-09 và raw.answer-probe.

~~~~
Limit  (cost=2.94..2.94 rows=2 width=29) (actual time=0.086..0.088 rows=4 loops=1)
  Buffers: shared hit=54
  InitPlan 1
    ->  Limit  (cost=0.00..0.35 rows=1 width=18) (actual time=0.001..0.001 rows=1 loops=1)
          Buffers: shared hit=2
          ->  Seq Scan on v3_chunks v3_chunks_1  (cost=0.00..2.12 rows=6 width=18) (actual time=0.001..0.001 rows=1 loops=1)
                Filter: (embedding IS NOT NULL)
                Rows Removed by Filter: 4
                Buffers: shared hit=2
  InitPlan 2
    ->  Limit  (cost=0.00..0.36 rows=1 width=16) (actual time=0.002..0.002 rows=1 loops=1)
          Buffers: shared hit=2
          ->  Seq Scan on v3_chunks v3_chunks_2  (cost=0.00..2.15 rows=6 width=16) (actual time=0.002..0.002 rows=1 loops=1)
                Filter: ((embedding IS NOT NULL) AND ((subject_id)::text = 'subj-ct177'::text))
                Rows Removed by Filter: 4
                Buffers: shared hit=2
  ->  Sort  (cost=2.22..2.23 rows=2 width=29) (actual time=0.085..0.086 rows=4 loops=1)
        Sort Key: ((v3_chunks.embedding <=> (InitPlan 1).col1))
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=54
        ->  Seq Scan on v3_chunks  (cost=0.00..2.21 rows=2 width=29) (actual time=0.055..0.068 rows=4 loops=1)
              Filter: (((subject_id)::text = 'subj-ct177'::text) AND ((document_version_id)::text = ((InitPlan 2).col1)::text) AND ((chunk_level)::text = 'CHILD'::text))
              Rows Removed by Filter: 12
              Buffers: shared hit=51
Planning:
  Buffers: shared hit=169
Planning Time: 0.744 ms
Execution Time: 0.120 ms
~~~~



~~~~json
[
  {
    "id": "plan_8842962a91",
    "subject_id": "subj-ct177",
    "document_version_id": "dver_8f38c40b88",
    "created_by_user_id": "user-lead-001",
    "solver_backend": "ortools_cpsat",
    "status": "FEASIBLE",
    "request_json": {
      "clo_quotas": {},
      "subject_id": "subj-ct177",
      "type_quotas": {
        "TYPE-02": 1
      },
      "bloom_quotas": {},
      "allow_partial": false,
      "total_questions": 1,
      "difficulty_quotas": {},
      "allowed_section_ids": null,
      "document_version_id": "dver_8f38c40b88",
      "default_score_weight": 1.0,
      "max_questions_per_ku": null,
      "allowed_question_types": [
        "TYPE-02"
      ]
    },
    "solution_json": {
      "items": [
        {
          "clo_id": "clo-ct177-1",
          "concept": "Cây nhị phân tìm kiếm (BST) và Cây cân bằng AVL",
          "section_id": "dver_8f38c40b88:sec:2",
          "subject_id": "subj-ct177",
          "bloom_level": 1,
          "heading_path": [
            "Cây nhị phân tìm kiếm (BST) và Cây cân bằng AVL"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-02",
          "blueprint_item_id": "bp_dver_8f38c_001",
          "knowledge_unit_id": "ku_f30fbea7dcea490b",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "MEDIUM"
        }
      ],
      "status": "FEASIBLE",
      "solver_backend": "ortools_cpsat",
      "allocated_total": 1,
      "requested_total": 1,
      "coverage_summary": {
        "unique_sections": 1,
        "unique_bloom_levels": 1,
        "unique_question_types": 1,
        "unique_knowledge_units": 1
      },
      "adjustment_suggestions": [],
      "conflicting_constraints": []
    },
    "created_at": "2026-12-18T09:00:08.350232+00:00"
  },
  {
    "id": "plan_9750f757d9",
    "subject_id": "subj-ct177",
    "document_version_id": "dver_8f38c40b88",
    "created_by_user_id": "user-lead-001",
    "solver_backend": "ortools_cpsat",
    "status": "FEASIBLE",
    "request_json": {
      "clo_quotas": {},
      "subject_id": "subj-ct177",
      "type_quotas": {
        "TYPE-01": 1,
        "TYPE-02": 1,
        "TYPE-03": 1,
        "TYPE-04": 1,
        "TYPE-05": 1,
        "TYPE-06": 1,
        "TYPE-07": 1
      },
      "bloom_quotas": {},
      "allow_partial": false,
      "total_questions": 7,
      "difficulty_quotas": {},
      "allowed_section_ids": null,
      "document_version_id": "dver_8f38c40b88",
      "default_score_weight": 1.0,
      "max_questions_per_ku": null,
      "allowed_question_types": [
        "TYPE-01",
        "TYPE-03",
        "TYPE-04",
        "TYPE-02",
        "TYPE-05",
        "TYPE-06",
        "TYPE-07"
      ]
    },
    "solution_json": {
      "items": [
        {
          "clo_id": "clo-ct177-2",
          "concept": "PostgreSQL FOR UPDATE SKIP LOCKED, Fencing Token và Transactional Outbox",
          "section_id": "dver_8f38c40b88:sec:4",
          "subject_id": "subj-ct177",
          "bloom_level": 2,
          "heading_path": [
            "PostgreSQL FOR UPDATE SKIP LOCKED, Fencing Token và Transactional Outbox"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-03",
          "blueprint_item_id": "bp_dver_8f38c_001",
          "knowledge_unit_id": "ku_784614ab325b2585",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "MEDIUM"
        },
        {
          "clo_id": "clo-ct177-2",
          "concept": "Hybrid RAG (pgvector + Okapi BM25 + RRF + Cross-Encoder) và Kiểm định Độc lập",
          "section_id": "dver_8f38c40b88:sec:5",
          "subject_id": "subj-ct177",
          "bloom_level": 3,
          "heading_path": [
            "Hybrid RAG (pgvector + Okapi BM25 + RRF + Cross-Encoder) và Kiểm định Độc lập"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-04",
          "blueprint_item_id": "bp_dver_8f38c_002",
          "knowledge_unit_id": "ku_7ffba01f63b1977a",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "EASY"
        },
        {
          "clo_id": "clo-ct177-2",
          "concept": "Ngăn xếp (Stack)",
          "section_id": "dver_8f38c40b88:sec:1",
          "subject_id": "subj-ct177",
          "bloom_level": 2,
          "heading_path": [
            "Ngăn xếp (Stack) và Hàng đợi (Queue)"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-05",
          "blueprint_item_id": "bp_dver_8f38c_003",
          "knowledge_unit_id": "ku_021bb85b2145984a",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "HARD"
        },
        {
          "clo_id": "clo-ct177-1",
          "concept": "Distributed Idempotency, Monotonic Fencing Tokens, and OAuth 2.1 PKCE",
          "section_id": "dver_8f38c40b88:sec:7",
          "subject_id": "subj-ct177",
          "bloom_level": 4,
          "heading_path": [
            "Distributed Idempotency, Monotonic Fencing Tokens, and OAuth 2.1 PKCE"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-07",
          "blueprint_item_id": "bp_dver_8f38c_004",
          "knowledge_unit_id": "ku_c1cf68a1b81588ad",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "MEDIUM"
        },
        {
          "clo_id": "clo-ct177-1",
          "concept": "Cây nhị phân tìm kiếm (BST) và Cây cân bằng AVL",
          "section_id": "dver_8f38c40b88:sec:2",
          "subject_id": "subj-ct177",
          "bloom_level": 3,
          "heading_path": [
            "Cây nhị phân tìm kiếm (BST) và Cây cân bằng AVL"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-06",
          "blueprint_item_id": "bp_dver_8f38c_005",
          "knowledge_unit_id": "ku_f30fbea7dcea490b",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "EASY"
        },
        {
          "clo_id": "clo-ct177-1",
          "concept": "Quy luật Cầu, Quy luật Cung và Độ co giãn của Cầu theo Giá",
          "section_id": "dver_8f38c40b88:sec:8",
          "subject_id": "subj-ct177",
          "bloom_level": 2,
          "heading_path": [
            "Quy luật Cầu, Quy luật Cung và Độ co giãn của Cầu theo Giá"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-01",
          "blueprint_item_id": "bp_dver_8f38c_006",
          "knowledge_unit_id": "ku_e0ab584312fe6297",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "HARD"
        },
        {
          "clo_id": "clo-ct177-1",
          "concept": "Bảng băm và Thuật toán tìm đường đi ngắn nhất Dijkstra",
          "section_id": "dver_8f38c40b88:sec:3",
          "subject_id": "subj-ct177",
          "bloom_level": 3,
          "heading_path": [
            "Bảng băm và Thuật toán tìm đường đi ngắn nhất Dijkstra"
          ],
          "score_weight": 1.0,
          "question_type": "TYPE-02",
          "blueprint_item_id": "bp_dver_8f38c_007",
          "knowledge_unit_id": "ku_e31ea6ccf38337d9",
          "document_version_id": "dver_8f38c40b88",
          "predicted_difficulty": "MEDIUM"
        }
      ],
      "status": "FEASIBLE",
      "solver_backend": "ortools_cpsat",
      "allocated_total": 7,
      "requested_total": 7,
      "coverage_summary": {
        "unique_sections": 7,
        "unique_bloom_levels": 3,
        "unique_question_types": 7,
        "unique_knowledge_units": 7
      },
      "adjustment_suggestions": [],
      "conflicting_constraints": []
    },
    "created_at": "2026-12-18T08:56:48.578807+00:00"
  }
]
~~~~
