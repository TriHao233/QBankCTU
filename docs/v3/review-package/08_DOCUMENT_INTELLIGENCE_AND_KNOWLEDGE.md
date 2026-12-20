# 08 DOCUMENT INTELLIGENCE AND KNOWLEDGE

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Nhận tệp có kiểm tra định dạng, kích thước và gói nén. CAS lưu bytes theo SHA-256. Parser cục bộ tạo block, span, vị trí và đơn vị tri thức. PDF hỗn hợp giữ nguyên lớp chữ tốt, chỉ gửi trang yếu qua Docling. Bản gốc NEEDS_REVIEW không được dùng để sinh câu. Việc gửi transcript yêu cầu quyền, SHA-256 hiện tại, lý do và xác nhận. Bản đã kiểm tra là một document_version riêng. Việc điền form bằng kịch bản chỉ kiểm tra workflow.

Tệp kỹ thuật tải từ UI có 8 đơn vị, 16 span và 16 chunk. Tỷ lệ section_coverage_ratio chỉ đo section có đại diện. Cần chuyên gia xác nhận không bỏ sót kiến thức, bảng và công thức.

| Ngôn ngữ | DPI | PSM | CER | WER | Đúng công thức | Đúng code |
| --- | --- | --- | --- | --- | --- | --- |
| vi | 120 | 3 | 0.15139442231075698 | 0.25 | False | False |
| vi | 120 | 6 | 0.0398406374501992 | 0.171875 | False | False |
| vi | 300 | 3 | 0.027888446215139442 | 0.125 | False | False |
| vi | 300 | 6 | 0.043824701195219126 | 0.171875 | False | False |
| en | 120 | 3 | 0.036290322580645164 | 0.2 | False | False |
| en | 120 | 6 | 0.036290322580645164 | 0.2 | False | False |
| en | 300 | 3 | 0.024193548387096774 | 0.14 | False | False |
| en | 300 | 6 | 0.028225806451612902 | 0.18 | False | False |


### PaddleOCR 2.9.1 trên cùng ảnh

| Ngôn ngữ | DPI | CER | WER | Đúng công thức | Đúng code |
| --- | --- | --- | --- | --- | --- |
| en | 120 | 0.012096774193548387 | 0.08 | False | False |
| en | 300 | 0.016129032258064516 | 0.08 | False | True |
| vi | 120 | 0.21115537848605578 | 0.609375 | False | True |
| vi | 300 | 0.20318725099601595 | 0.609375 | False | True |


~~~~json
{
  "kind": "AUTOMATED_WORKFLOW_TEST",
  "original": {
    "document_id": "doc_c2bc6a8c49",
    "document_version_id": "dver_15b08b1e98",
    "sha256_hash": "b2f68492230c245f4b7e86e2c26bf7bc530d1f3e5521bc7d0720f2d9294b14ed",
    "job_id": "job_1048838a83b3",
    "status_url": "/api/v3/jobs/job_1048838a83b3",
    "events_url": "/api/v3/jobs/job_1048838a83b3/events"
  },
  "first": {
    "job_id": "job_1048838a83b3",
    "job_type": "DOCUMENT_PROCESS",
    "subject_id": "subj-ct177",
    "status": "COMPLETED",
    "attempt_count": 1,
    "max_attempts": 3,
    "fencing_token": 1,
    "result": {
      "needs_review": true,
      "document_version_id": "dver_15b08b1e98"
    },
    "error_message": null,
    "created_at": "2026-12-18T09:11:49.951378+00:00",
    "updated_at": "2026-12-18T09:11:54.743347+00:00",
    "completed_at": "2026-12-18T09:11:54.743347+00:00"
  },
  "preview": {
    "sha256": "b2f68492230c245f4b7e86e2c26bf7bc530d1f3e5521bc7d0720f2d9294b14ed",
    "pages": [
      2
    ],
    "transcript": "Arrays store elements of the same type in contiguous memory.\nDirect access by index costs constant time for an array.\nA linear search inspects each element in the worst case.\nBounds checking prevents out of range access.\n\nHàng đợi hoạt động theo nguyên tắc vào trước ra trước."
  },
  "new": {
    "document_version_id": "dver_4e8a74283a",
    "job_id": "job_c31a8c7481db"
  },
  "terminal": {
    "job_id": "job_c31a8c7481db",
    "job_type": "DOCUMENT_PROCESS",
    "subject_id": "subj-ct177",
    "status": "COMPLETED",
    "attempt_count": 1,
    "max_attempts": 3,
    "fencing_token": 1,
    "result": {
      "parser_engine": "local_md_parser",
      "embedding_profile": "sentence_transformers:BAAI/bge-m3:cpu",
      "child_chunks_count": 1,
      "source_spans_count": 5,
      "document_version_id": "dver_4e8a74283a",
      "parent_chunks_count": 1,
      "knowledge_units_count": 5,
      "section_coverage_ratio": 1.0
    },
    "error_message": null,
    "created_at": "2026-12-18T09:11:56.990327+00:00",
    "updated_at": "2026-12-18T09:12:00.077791+00:00",
    "completed_at": "2026-12-18T09:12:00.077791+00:00"
  },
  "hash": "b2f68492230c245f4b7e86e2c26bf7bc530d1f3e5521bc7d0720f2d9294b14ed",
  "truth": "Hàng đợi hoạt động theo nguyên tắc vào trước ra trước.",
  "ocr_exact": true
}
~~~~



~~~~json
[
  {
    "ext": "md",
    "sha256": "b3e752a6f5dcc0e09518313f678a1cf8e25ebd6947d9ae91abb0f0c63e4b26d4",
    "facts": [
      "Array indexing takes constant time.",
      "Linear search checks up to n elements.",
      "T(n) = 2 * n",
      "return 2 * n",
      "128 ms"
    ],
    "local": {
      "seconds": 0.0005413170001702383,
      "text": "# Algorithm cost\nArray indexing takes constant time.\nLinear search checks up to n elements.\nT(n) = 2 * n\n    return 2 * n\n| Count | Time |\n|---|---|\n|64|128 ms|",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "blocks": [
        {
          "kind": "heading",
          "source": {
            "line_start": 1,
            "line_end": 1,
            "unit_number": 1,
            "canonical_char_start": 0,
            "canonical_char_end": 16
          },
          "page": null,
          "span": "test:span:0:3e6d5b096adf"
        },
        {
          "kind": "prose",
          "source": {
            "line_start": 3,
            "line_end": 3,
            "unit_number": 1,
            "canonical_char_start": 18,
            "canonical_char_end": 53
          },
          "page": null,
          "span": "test:span:1:8c2c65a210f0"
        },
        {
          "kind": "prose",
          "source": {
            "line_start": 5,
            "line_end": 5,
            "unit_number": 1,
            "canonical_char_start": 55,
            "canonical_char_end": 93
          },
          "page": null,
          "span": "test:span:2:8d128c43c48b"
        },
        {
          "kind": "prose",
          "source": {
            "line_start": 7,
            "line_end": 7,
            "unit_number": 1,
            "canonical_char_start": 95,
            "canonical_char_end": 107
          },
          "page": null,
          "span": "test:span:3:c46c6057a408"
        },
        {
          "kind": "prose",
          "source": {
            "line_start": 9,
            "line_end": 9,
            "unit_number": 1,
            "canonical_char_start": 109,
            "canonical_char_end": 125
          },
          "page": null,
          "span": "test:span:4:5f081b85b4df"
        },
        {
          "kind": "table",
          "source": {
            "line_start": 11,
            "line_end": 13,
            "unit_number": 1,
            "canonical_char_start": 127,
            "canonical_char_end": 165
          },
          "page": null,
          "span": "test:span:5:3291b40db0ea"
        }
      ]
    },
    "hybrid_local_branch": true,
    "docling": {
      "code": 200,
      "text": "# Algorithm cost\n\nArray indexing takes constant time.\n\nLinear search checks up to n elements.\n\nT(n) = 2 * n\n\n```\nreturn 2 * n\n```\n\n|   Count | Time   |\n|---------|--------|\n|      64 | 128 ms |",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "seconds": 4.0832629760000145
    }
  },
  {
    "ext": "txt",
    "sha256": "7e228506c89f1b79231a72451e7da6b723e3256f780b6cff8388a8a00dbaa8ca",
    "facts": [
      "Array indexing takes constant time.",
      "Linear search checks up to n elements.",
      "T(n) = 2 * n",
      "return 2 * n",
      "128 ms"
    ],
    "local": {
      "seconds": 0.00022708200003762613,
      "text": "Algorithm cost\n\nArray indexing takes constant time.\n\nLinear search checks up to n elements.\n\nT(n) = 2 * n\n\nreturn 2 * n\n\nCount    Time\n\n64       128 ms",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "blocks": [
        {
          "kind": "prose",
          "source": {
            "character_start": 0,
            "character_end": 151,
            "unit_number": 1,
            "canonical_char_start": 0,
            "canonical_char_end": 151
          },
          "page": null,
          "span": "test:span:0:0c40ae8d0241"
        }
      ]
    },
    "hybrid_local_branch": true,
    "docling": {
      "code": 200,
      "text": "Algorithm cost\n\nArray indexing takes constant time.\n\nLinear search checks up to n elements.\n\nT(n) = 2 * n\n\nreturn 2 * n\n\nCount    Time\n\n64       128 ms",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "seconds": 2.0088191470001675
    }
  },
  {
    "ext": "docx",
    "sha256": "47ca31b466accdb186d1f5d718293b553998e144022c41563fa03b745dbc2069",
    "facts": [
      "Array indexing takes constant time.",
      "Linear search checks up to n elements.",
      "T(n) = 2 * n",
      "return 2 * n",
      "128 ms"
    ],
    "local": {
      "seconds": 0.010258053999905314,
      "text": "Algorithm cost\nArray indexing takes constant time.\nLinear search checks up to n elements.\nT(n) = 2 * n\nreturn 2 * n\n| Count | Time |\n| --- | --- |\n| 64 | 128 ms |",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "blocks": [
        {
          "kind": "heading",
          "source": {
            "paragraph_index": 1,
            "body_index": 0,
            "unit_number": 1,
            "canonical_char_start": 0,
            "canonical_char_end": 14
          },
          "page": null,
          "span": "test:span:0:7f2bbef540c2"
        },
        {
          "kind": "prose",
          "source": {
            "paragraph_index": 2,
            "body_index": 1,
            "unit_number": 1,
            "canonical_char_start": 16,
            "canonical_char_end": 51
          },
          "page": null,
          "span": "test:span:1:cd3a82d80e5b"
        },
        {
          "kind": "prose",
          "source": {
            "paragraph_index": 3,
            "body_index": 2,
            "unit_number": 1,
            "canonical_char_start": 53,
            "canonical_char_end": 91
          },
          "page": null,
          "span": "test:span:2:75f6386f4dd9"
        },
        {
          "kind": "prose",
          "source": {
            "paragraph_index": 4,
            "body_index": 3,
            "unit_number": 1,
            "canonical_char_start": 93,
            "canonical_char_end": 105
          },
          "page": null,
          "span": "test:span:3:d22993d9ba80"
        },
        {
          "kind": "prose",
          "source": {
            "paragraph_index": 5,
            "body_index": 4,
            "unit_number": 1,
            "canonical_char_start": 107,
            "canonical_char_end": 119
          },
          "page": null,
          "span": "test:span:4:fd696a003571"
        },
        {
          "kind": "table",
          "source": {
            "table_index": 1,
            "body_index": 5,
            "unit_number": 1,
            "canonical_char_start": 121,
            "canonical_char_end": 167
          },
          "page": null,
          "span": "test:span:5:1f2075e8ee71"
        }
      ]
    },
    "hybrid_local_branch": true,
    "docling": {
      "code": 200,
      "text": "## Algorithm cost\n\nArray indexing takes constant time.\n\nLinear search checks up to n elements.\n\nT(n) = 2 * n\n\nreturn 2 * n\n\n|   Count | Time   |\n|---------|--------|\n|      64 | 128 ms |",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "seconds": 2.0081772510000064
    }
  },
  {
    "ext": "pdf",
    "sha256": "ba16592ce8e42f44ab3f4ac875df255e1a7ade6ac54f746748a6c9e9d120ed97",
    "facts": [
      "Array indexing takes constant time.",
      "Linear search checks up to n elements.",
      "T(n) = 2 * n",
      "return 2 * n",
      "128 ms"
    ],
    "local": {
      "seconds": 0.00390099499986718,
      "text": "Algorithm cost\nArray indexing takes constant time.\nLinear search checks up to n elements.\nT(n) = 2 * n\nreturn 2 * n\nCount | Time\n64 | 128 ms",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "blocks": [
        {
          "kind": "prose",
          "source": {
            "page_number": 1,
            "line_start": 1,
            "line_end": 3,
            "unit_number": 1,
            "canonical_char_start": 0,
            "canonical_char_end": 89
          },
          "page": 1,
          "span": "test:span:0:ac81410f9eee"
        },
        {
          "kind": "formula",
          "source": {
            "page_number": 1,
            "line_start": 4,
            "line_end": 4,
            "unit_number": 1,
            "canonical_char_start": 91,
            "canonical_char_end": 103
          },
          "page": 1,
          "span": "test:span:1:081b6b398f85"
        },
        {
          "kind": "code",
          "source": {
            "page_number": 1,
            "line_start": 5,
            "line_end": 5,
            "unit_number": 1,
            "canonical_char_start": 105,
            "canonical_char_end": 117
          },
          "page": 1,
          "span": "test:span:2:0abd43e32e46"
        },
        {
          "kind": "table",
          "source": {
            "page_number": 1,
            "line_start": 6,
            "line_end": 7,
            "unit_number": 1,
            "canonical_char_start": 119,
            "canonical_char_end": 143
          },
          "page": 1,
          "span": "test:span:3:9c6f62b67121"
        }
      ]
    },
    "hybrid_local_branch": true,
    "docling": {
      "code": 200,
      "text": "Algorithm cost Array indexing takes constant time. Linear search checks up to n elements. T(n) = 2 * n return 2 * n Count    Time 64       128 ms",
      "hits": [
        true,
        true,
        true,
        true,
        true
      ],
      "seconds": 2.0102194119999695
    }
  }
]
~~~~



~~~~json
[
  {
    "id": "dver_8f38c40b88",
    "parse_status": "READY",
    "parser_engine": "local_md_parser",
    "section_coverage_ratio": 1,
    "sha256_hash": "504474d4cec9bb4081a9bd60f103b93f36da42a2a4fd21ae450f49f4aeb1a499"
  },
  {
    "id": "dver_2faaee6c8e",
    "parse_status": "READY",
    "parser_engine": "local_md_parser",
    "section_coverage_ratio": 1,
    "sha256_hash": "504474d4cec9bb4081a9bd60f103b93f36da42a2a4fd21ae450f49f4aeb1a499"
  },
  {
    "id": "dver_cd68cd532f",
    "parse_status": "READY",
    "parser_engine": "local_md_parser",
    "section_coverage_ratio": 1,
    "sha256_hash": "504474d4cec9bb4081a9bd60f103b93f36da42a2a4fd21ae450f49f4aeb1a499"
  },
  {
    "id": "dver_15b08b1e98",
    "parse_status": "NEEDS_REVIEW",
    "parser_engine": "docling_selective_ocr",
    "section_coverage_ratio": 0,
    "sha256_hash": "b2f68492230c245f4b7e86e2c26bf7bc530d1f3e5521bc7d0720f2d9294b14ed"
  },
  {
    "id": "dver_4e8a74283a",
    "parse_status": "READY",
    "parser_engine": "local_md_parser",
    "section_coverage_ratio": 1,
    "sha256_hash": "584623a11d44b89140912433e1c73292cd0100192569a6a995c22962c7ae9271"
  }
]
~~~~



~~~~json
[
  {
    "id": "ku_021bb85b2145984a",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:1",
    "heading_path": [
      "Ngăn xếp (Stack) và Hàng đợi (Queue)"
    ],
    "unit_type": "PRINCIPLE",
    "concept": "Ngăn xếp (Stack)",
    "statement": "Ngăn xếp (Stack) là cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước (LIFO — Last In, First Out).",
    "conditions_json": [
      "Ngăn xếp (Stack) là cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước (LIFO — Last In, First Out).",
      "Mọi thao tác thêm phần tử (push) và lấy phần tử (pop) đều thực hiện tại cùng một đầu gọi là đỉnh ngăn xếp (top) với độ phức tạp thời gian O(1).",
      "Ngược lại, hàng đợi (Queue) hoạt động theo nguyên tắc vào trước ra trước (FIFO — First In, First Out): phần tử được thêm vào ở cuối hàng (rear/enqueue) và lấy ra ở đầu hàng (front/dequeue) với độ phức tạp O(1).",
      "Ngăn xếp được ứng dụng trong quản lý lời gọi hàm đệ quy và kiểm tra cân bằng dấu ngoặc, trong khi hàng đợi được ứng dụng trong lập lịch tiến trình CPU và duyệt đồ thị theo chiều rộng (BFS)."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:1:c78755d5a5b5"
    ],
    "advisory_clo_proposals": [
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO1 based on overlapping grounded terms: cau, doi, du, dung, fifo, hang.",
        "confidence": 0.374,
        "official_clo_id": "clo-ct177-1",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:1:c78755d5a5b5"
        ],
        "official_clo_code": "CLO1",
        "approved_by_lecturer": false
      },
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO2 based on overlapping grounded terms: dong, du, lieu, phan, thoi, va.",
        "confidence": 0.157,
        "official_clo_id": "clo-ct177-2",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:1:c78755d5a5b5"
        ],
        "official_clo_code": "CLO2",
        "approved_by_lecturer": false
      }
    ],
    "estimated_question_capacity": 2,
    "importance": 0.86
  },
  {
    "id": "ku_f30fbea7dcea490b",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:2",
    "heading_path": [
      "Cây nhị phân tìm kiếm (BST) và Cây cân bằng AVL"
    ],
    "unit_type": "RULE",
    "concept": "Cây nhị phân tìm kiếm (BST) và Cây cân bằng AVL",
    "statement": "Trong cây nhị phân tìm kiếm (Binary Search Tree — BST), khóa của mọi nút ở cây con trái luôn nhỏ hơn khóa nút gốc và khóa của mọi nút ở cây con phải luôn lớn hơn khóa nút gốc.",
    "conditions_json": [
      "Trong cây nhị phân tìm kiếm (Binary Search Tree — BST), khóa của mọi nút ở cây con trái luôn nhỏ hơn khóa nút gốc và khóa của mọi nút ở cây con phải luôn lớn hơn khóa nút gốc.",
      "Duyệt trung thứ tự (In-order: Trái -> Gốc -> Phải) trên BST luôn cho dãy khóa tăng dần.",
      "Tuy nhiên, trong trường hợp xấu nhất khi dữ liệu chèn theo thứ tự tăng dần, cây BST bị suy biến thành danh sách liên kết với chiều cao O(n), làm thao tác tìm kiếm tốn O(n).",
      "Cây AVL khắc phục bằng quy tắc tự cân bằng: tại mọi nút, hệ số cân bằng (chiều cao cây con trái trừ chiều cao cây con phải) chỉ thuộc tập {-1, 0, 1}.",
      "Nhờ các phép xoay đơn (LL, RR) và xoay kép (LR, RL), cây AVL đảm bảo độ phức tạp tìm kiếm, thêm và xóa trong trường hợp xấu nhất luôn là O(log n)."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:3:905792259fe0"
    ],
    "advisory_clo_proposals": [
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO1 based on overlapping grounded terms: bst, cay, du, kiem, lieu, tim.",
        "confidence": 0.167,
        "official_clo_id": "clo-ct177-1",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:3:905792259fe0"
        ],
        "official_clo_code": "CLO1",
        "approved_by_lecturer": false
      },
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO2 based on overlapping grounded terms: du, lieu, phan, so, va.",
        "confidence": 0.122,
        "official_clo_id": "clo-ct177-2",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:3:905792259fe0"
        ],
        "official_clo_code": "CLO2",
        "approved_by_lecturer": false
      }
    ],
    "estimated_question_capacity": 2,
    "importance": 0.9
  },
  {
    "id": "ku_e31ea6ccf38337d9",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:3",
    "heading_path": [
      "Bảng băm và Thuật toán tìm đường đi ngắn nhất Dijkstra"
    ],
    "unit_type": "PROCESS",
    "concept": "Bảng băm và Thuật toán tìm đường đi ngắn nhất Dijkstra",
    "statement": "",
    "conditions_json": [
      "Bảng băm (Hash Table) ánh xạ khóa sang chỉ số mảng qua hàm băm h(k), đạt thời gian truy xuất trung bình O(1).",
      "Hai kỹ thuật xử lý đụng độ phổ biến là phương pháp kết nối trực tiếp (Separate Chaining dùng danh sách liên kết tại mỗi bucket) và định địa chỉ mở (Open Addressing gồm dò tuyến tính, dò bậc hai và băm kép).",
      "Đối với đồ thị có trọng số không âm, thuật toán Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn theo đúng trình tự 3 bước: Bước 1 khởi tạo khoảng cách đỉnh nguồn bằng 0 và các đỉnh khác bằng vô cực; Bước 2 chọn đỉnh chưa thăm có khoảng cách tạm thời nhỏ nhất từ hàng đợi ưu tiên (Min-Heap); Bước 3 thực hiện phép giãn cạnh (relaxation) cho mọi đỉnh kề và lặp lại đến khi thăm hết đồ thị.",
      "Lưu ý quan trọng: thuật toán Dijkstra KHÔNG đảm bảo kết quả đúng nếu đồ thị chứa cạnh có trọng số âm."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:5:4cb7c90875a9"
    ],
    "advisory_clo_proposals": [
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO1 based on overlapping grounded terms: doi, dung, hang, ngan, tim, tinh.",
        "confidence": 0.175,
        "official_clo_id": "clo-ct177-1",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:5:4cb7c90875a9"
        ],
        "official_clo_code": "CLO1",
        "approved_by_lecturer": false
      },
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO2 based on overlapping grounded terms: co, so, thoi, thuat, toan, truy.",
        "confidence": 0.159,
        "official_clo_id": "clo-ct177-2",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:5:4cb7c90875a9"
        ],
        "official_clo_code": "CLO2",
        "approved_by_lecturer": false
      }
    ],
    "estimated_question_capacity": 3,
    "importance": 0.86
  },
  {
    "id": "ku_784614ab325b2585",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:4",
    "heading_path": [
      "PostgreSQL FOR UPDATE SKIP LOCKED, Fencing Token và Transactional Outbox"
    ],
    "unit_type": "APPLICATION",
    "concept": "PostgreSQL FOR UPDATE SKIP LOCKED, Fencing Token và Transactional Outbox",
    "statement": "",
    "conditions_json": [
      "Trong kiến trúc Modular Monolith của QBankCTU V3, hàng đợi công việc bền vững được triển khai trực tiếp trên PostgreSQL bằng mệnh đề FOR UPDATE SKIP LOCKED.",
      "Cơ chế này cho phép nhiều worker đồng thời lấy các job đang rảnh mà không chặn khóa lẫn nhau.",
      "Mỗi lần nhận việc, hệ thống tăng đơn điệu mã rào (fencing_token) và cấp thời hạn thuê (lease) kèm luồng nhịp tim (heartbeat).",
      "Mọi thao tác ghi dữ liệu nghiệp vụ của worker đều phải kiểm tra fencing_token trong cùng một giao dịch cơ sở dữ liệu; nếu lease đã bị worker khác thu hồi, worker cũ bị từ chối ghi (ngăn chặn split-brain).",
      "Mẫu Transactional Outbox ghi sự kiện vào bảng outbox trong cùng giao dịch ACID với thay đổi trạng thái chính, đảm bảo tính nguyên tử giữa cập nhật dữ liệu và phát sự kiện."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:7:dc8972e2d219"
    ],
    "advisory_clo_proposals": [
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO2 based on overlapping grounded terms: co, dong, du, fencing, lieu, locked.",
        "confidence": 0.232,
        "official_clo_id": "clo-ct177-2",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:7:dc8972e2d219"
        ],
        "official_clo_code": "CLO2",
        "approved_by_lecturer": false
      },
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO1 based on overlapping grounded terms: doi, du, hang, kiem, lieu, ngan.",
        "confidence": 0.186,
        "official_clo_id": "clo-ct177-1",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:7:dc8972e2d219"
        ],
        "official_clo_code": "CLO1",
        "approved_by_lecturer": false
      }
    ],
    "estimated_question_capacity": 2,
    "importance": 0.7
  },
  {
    "id": "ku_7ffba01f63b1977a",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:5",
    "heading_path": [
      "Hybrid RAG (pgvector + Okapi BM25 + RRF + Cross-Encoder) và Kiểm định Độc lập"
    ],
    "unit_type": "FORMULA",
    "concept": "Hybrid RAG (pgvector + Okapi BM25 + RRF + Cross-Encoder) và Kiểm định Độc lập",
    "statement": "",
    "conditions_json": [
      "Kiến trúc Hierarchical Hybrid Corrective RAG kết hợp truy xuất vector dày đặc bằng mô hình BAAI/bge-m3 (1024 chiều, chỉ mục HNSW trên pgvector) với truy xuất từ vựng Okapi BM25, sau đó hợp nhất thứ hạng bằng công thức Reciprocal Rank Fusion RRF(d) = sum(1 / (k + rank_i(d))) với hằng số chuẩn k = 60.",
      "Tập ứng viên được xếp hạng lại bằng mô hình cross-encoder BAAI/bge-reranker-v2-m3 để chọn bằng chứng chính xác nhất.",
      "Quy trình kiểm định chất lượng câu hỏi QBankCTU V3 tuân thủ 3 bước bắt buộc: Bước 1 Sinh nháp DRAFT bằng Model A (Qwen3.5-4B); Bước 2 Kiểm định độc lập bằng Model B khác họ (Gemma 3 4B IT) gồm Blind Solver không lộ đáp án và kiểm chứng suy diễn ngữ nghĩa (semantic entailment) theo 71 tiêu chí QQAF; Bước 3 Giảng viên học phần xác nhận đủ 7 mục kiểm tra để phê duyệt thành COMPLETE.",
      "Tài khoản Admin tuyệt đối không được phép phê duyệt câu hỏi."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:9:bf9017a4af97"
    ],
    "advisory_clo_proposals": [
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO2 based on overlapping grounded terms: bm25, du, phan, rrf, so, truy.",
        "confidence": 0.171,
        "official_clo_id": "clo-ct177-2",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:9:bf9017a4af97"
        ],
        "official_clo_code": "CLO2",
        "approved_by_lecturer": false
      },
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO1 based on overlapping grounded terms: cau, doi, du, hang, kiem, truc.",
        "confidence": 0.148,
        "official_clo_id": "clo-ct177-1",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:9:bf9017a4af97"
        ],
        "official_clo_code": "CLO1",
        "approved_by_lecturer": false
      }
    ],
    "estimated_question_capacity": 4,
    "importance": 0.86
  },
  {
    "id": "ku_31b85059c00f9e1d",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:6",
    "heading_path": [
      "ACID Transactions and SQL Isolation Anomalies"
    ],
    "unit_type": "CONCEPT",
    "concept": "Relational database transactions guarantee four ACID properties",
    "statement": "Relational database transactions guarantee four ACID properties: Atomicity ensures all operations in a transaction succeed or roll back together; Consistency preserves all schema constraints and invariants; Isolation prevents concurrent transactions from corrupting intermediate state; and Durability guarantees committed data survives system crashes via write-ahead logging (WAL).",
    "conditions_json": [
      "Relational database transactions guarantee four ACID properties: Atomicity ensures all operations in a transaction succeed or roll back together; Consistency preserves all schema constraints and invariants; Isolation prevents concurrent transactions from corrupting intermediate state; and Durability guarantees committed data survives system crashes via write-ahead logging (WAL).",
      "SQL defines isolation anomalies including dirty reads (reading uncommitted writes), non-repeatable reads (a row changes between two reads in the same transaction), and phantom reads (new rows matching a range predicate appear during a transaction).",
      "In PostgreSQL, MVCC (Multi-Version Concurrency Control) prevents dirty reads even under Read Committed isolation, while Serializable Snapshot Isolation (SSI) eliminates write skew anomalies without heavy two-phase locking."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:11:8b07a3e1849d"
    ],
    "advisory_clo_proposals": [],
    "estimated_question_capacity": 2,
    "importance": 0.62
  },
  {
    "id": "ku_c1cf68a1b81588ad",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:7",
    "heading_path": [
      "Distributed Idempotency, Monotonic Fencing Tokens, and OAuth 2.1 PKCE"
    ],
    "unit_type": "PROCESS",
    "concept": "Distributed Idempotency, Monotonic Fencing Tokens, and OAuth 2.1 PKCE",
    "statement": "",
    "conditions_json": [
      "In distributed job processing, network partitions or garbage-collection pauses can cause a worker's lease to expire while it still believes it owns the task.",
      "Monotonic fencing tokens solve this split-brain problem: every lease grant increments a strictly increasing token, and the storage engine rejects any write carrying a token lower than the active token.",
      "Business-level idempotency keys enforced by database UNIQUE constraints guarantee that retrying a job after a crash never creates duplicate domain records.",
      "For browser authentication, OAuth 2.1 deprecates the Resource Owner Password Credentials (ROPC) grant and mandates Authorization Code flow with PKCE S256 in three sequential steps: Step 1 the client generates a high-entropy code_verifier and sends its SHA-256 code_challenge to /authorize; Step 2 the identity provider authenticates the user and returns a short-lived authorization code; Step 3 the client exchanges the code and original code_verifier at /token to receive RS256-signed JWTs."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:13:db3a4a6c38cf"
    ],
    "advisory_clo_proposals": [],
    "estimated_question_capacity": 3,
    "importance": 0.86
  },
  {
    "id": "ku_e0ab584312fe6297",
    "document_version_id": "dver_8f38c40b88",
    "subject_id": "subj-ct177",
    "section_id": "dver_8f38c40b88:sec:8",
    "heading_path": [
      "Quy luật Cầu, Quy luật Cung và Độ co giãn của Cầu theo Giá"
    ],
    "unit_type": "CONSTRAINT",
    "concept": "Quy luật Cầu, Quy luật Cung và Độ co giãn của Cầu theo Giá",
    "statement": "",
    "conditions_json": [
      "Quy luật cầu phát biểu rằng trong điều kiện các yếu tố khác không đổi (ceteris paribus), khi giá của một hàng hóa tăng lên thì lượng cầu đối với hàng hóa đó giảm xuống, và ngược lại.",
      "Ngược lại, quy luật cung chỉ ra rằng khi giá hàng hóa tăng lên thì lượng cung tăng lên do động cơ lợi nhuận của nhà sản xuất.",
      "Giá cân bằng thị trường được xác lập tại giao điểm của đường cung và đường cầu, nơi lượng cung bằng lượng cầu (không có dư cung hay thiếu hụt).",
      "Độ co giãn của cầu theo giá (Ed) đo lường phần trăm thay đổi của lượng cầu chia cho phần trăm thay đổi của giá: nếu |Ed| > 1 cầu co giãn nhiều (giảm giá làm tăng tổng doanh thu), còn nếu |Ed| < 1 cầu ít co giãn (tăng giá làm tăng tổng doanh thu)."
    ],
    "source_span_ids": [
      "dver_8f38c40b88:span:15:0996b1504681"
    ],
    "advisory_clo_proposals": [
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO2 based on overlapping grounded terms: co, dong, du, phan, va, xuat.",
        "confidence": 0.144,
        "official_clo_id": "clo-ct177-2",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:15:0996b1504681"
        ],
        "official_clo_code": "CLO2",
        "approved_by_lecturer": false
      },
      {
        "role": "PROPOSED_CLO",
        "rationale": "Advisory alignment to official CLO1 based on overlapping grounded terms: cau, doi, du, hang, va.",
        "confidence": 0.118,
        "official_clo_id": "clo-ct177-1",
        "evidence_span_ids": [
          "dver_8f38c40b88:span:15:0996b1504681"
        ],
        "official_clo_code": "CLO1",
        "approved_by_lecturer": false
      }
    ],
    "estimated_question_capacity": 2,
    "importance": 0.66
  }
]
~~~~
