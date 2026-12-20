# 13 AI EVALUATION AND HUMAN REVIEW

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Tách câu hỏi và dữ kiện được phép khỏi đáp án, giải thích, định danh nội bộ. Truy hồi độc lập, lưu v3_blind_attempts trước khi so key. Đối chiếu theo tương tác, tách mệnh đề đúng, lựa chọn nhiễu, từng cặp hoặc thứ tự. NLI đánh giá từng mệnh đề mà không tiết lộ vai trò đáp án. Tham chiếu phải trỏ về đoạn được cấp và nội dung trùng nguyên văn. Trích dẫn đúng là điều kiện cần. Chỉ số lexical overlap là chẩn đoán.

Bản sửa sau đối chứng giới hạn source_quote vào câu nhìn thấy hoặc NONE. Nhãn vận chuyển không thay được một span. Với cùng bản v2, lần sau trả SUPPORTED, tổng 87,74, D01 Critical và C06, E10, F04 Major. Worker tạo bản REFINED v3, lần đánh giá lại chưa đầy đủ. Không có cải thiện được công nhận. Mỗi lần sửa giữ cha, không ghi đè, tối đa hai vòng. HUMAN_EDITED trong dữ liệu thử là thao tác trình duyệt tự động. Chỉ giảng viên có quyền mới được claim, duyệt đúng version với khóa lạc quan và checklist.

| Ca | Kỳ vọng |
| --- | --- |
| 99 điểm và có CRITICAL hoặc MAJOR | Chặn AI_VERIFIED, không lấy trung bình bù. |
| Thiếu một MINOR áp dụng, UNKNOWN, trống bằng chứng, sai cặp verdict–score | Không phát hành điểm hợp lệ. Báo thiếu hoặc lỗi theo giai đoạn. |
| NOT_APPLICABLE do backend xác định | Loại khỏi mẫu số. Không tin N/A do LLM tự tuyên bố. |
| Phiên bản cũ, nguồn bị thu hồi, khác rubric_hash | Chặn dùng kết quả cũ, cần kiểm định lại. |
| Hồ sơ đủ và đạt hard gate, điểm ≥90 | Chỉ AI_VERIFIED, tiếp theo là claim và duyệt thủ công. |


| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_22138803f95e | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['A10']", "MAJOR_FAILURES: ['E09']", "EVALUATION_INCOMPLETE: ['B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-04 | vi | qv_e5c2b83c8bee | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved 'Kiểm chứng suy diễn ngữ nghĩa' != generator key ['Bước 2', 'Kiểm định độc lập']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C02', 'E10']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-05 | vi | qv_8c7e99c5258f | AI_GENERATED | EVALUATION_ERROR | None | UNKNOWN | ['EVALUATION_ERROR: Semantic Evidence Verifier technical error (HTTPStatusError)', "BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved {'L1': 'R1', 'L2': 'R2', 'L3': 'R3'} != generator key {'L1': 'R2', 'L2': 'R3', 'L3': 'R1'}. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02', 'D03', 'G03']", "EVALUATION_INCOMPLETE: ['A01', 'A02', 'A03', 'A04', 'A05', 'A06', 'A08', 'A10', 'B01', 'B02', 'B03', 'B05', 'B06', 'B07', 'B08', 'C01', 'C03', 'C04', 'C06', 'C07', 'C09', 'C10', 'D04', 'D05', 'D06', 'D10', 'D14', 'E01', 'E02', 'E03', 'E04', 'E05', 'E06', 'E07', 'E08', 'E09', 'E10', 'F01', 'F02', 'F03', 'F04', 'F05', 'F06', 'F07', 'F08', 'F10', 'SEMANTIC_PROOF']"] |
| TYPE-07 | vi | qv_e9690d44b10a | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['D07']", "MAJOR_FAILURES: ['D06']", "EVALUATION_INCOMPLETE: ['A03', 'B01', 'B02', 'D15', 'SEMANTIC_PROOF']"] |
| TYPE-06 | vi | qv_ffbd7de7715d | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['E01', 'E02']", "MAJOR_FAILURES: ['E09', 'F04']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-01 | vi | qv_8a1de7351e9c | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["MAJOR_FAILURES: ['D06', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B01', 'B02', 'D15', 'SEMANTIC_PROOF']"] |
| TYPE-02 | en | qv_e21c610da2a1 | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['D07']", "MAJOR_FAILURES: ['C06', 'E09']", "EVALUATION_INCOMPLETE: ['A03', 'B01', 'B02', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-03 | vi | qv_9d0edc5a13e3 | HUMAN_EDITED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["CRITICAL_FAILURES: ['D01']", "MAJOR_FAILURES: ['E09']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'SEMANTIC_PROOF']"] |
| TYPE-03 | vi | qv_9d0edc5a13e3 | HUMAN_EDITED | NEEDS_REVISION | 87.74 | SUPPORTED | ["CRITICAL_FAILURES: ['D01']", "MAJOR_FAILURES: ['C06', 'E10', 'F04']"] |
| TYPE-03 | vi | qv_5622bc9f85f1 | REFINED | EVALUATION_INCOMPLETE | None | UNKNOWN | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06', 'E04', 'E05', 'E09']", "EVALUATION_INCOMPLETE: ['B01', 'B02', 'SEMANTIC_PROOF']"] |


~~~~json
{
  "$defs": {
    "BlindComparisonOutcome": {
      "properties": {
        "agrees_with_key": {
          "title": "Agrees With Key",
          "type": "boolean"
        },
        "solvability_status": {
          "enum": [
            "SOLVED",
            "AMBIGUOUS_MULTIPLE_ANSWERS",
            "INSUFFICIENT_DATA",
            "UNSOLVABLE"
          ],
          "title": "Solvability Status",
          "type": "string"
        },
        "mismatch_detail": {
          "default": "",
          "title": "Mismatch Detail",
          "type": "string"
        },
        "blocks_hard_gate": {
          "default": false,
          "title": "Blocks Hard Gate",
          "type": "boolean"
        }
      },
      "required": [
        "agrees_with_key",
        "solvability_status"
      ],
      "title": "BlindComparisonOutcome",
      "type": "object"
    },
    "BlindSolverResult": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "title": "Version Number",
          "type": "integer"
        },
        "evaluator_model": {
          "title": "Evaluator Model",
          "type": "string"
        },
        "evaluator_family": {
          "title": "Evaluator Family",
          "type": "string"
        },
        "solvability_status": {
          "enum": [
            "SOLVED",
            "AMBIGUOUS_MULTIPLE_ANSWERS",
            "INSUFFICIENT_DATA",
            "UNSOLVABLE"
          ],
          "title": "Solvability Status",
          "type": "string"
        },
        "solved_response": {
          "title": "Solved Response"
        },
        "reasoning": {
          "default": "",
          "title": "Reasoning",
          "type": "string"
        },
        "solved_at": {
          "title": "Solved At",
          "type": "string"
        },
        "persisted_before_comparison": {
          "default": true,
          "title": "Persisted Before Comparison",
          "type": "boolean"
        }
      },
      "required": [
        "question_id",
        "version_number",
        "evaluator_model",
        "evaluator_family",
        "solvability_status",
        "solved_response"
      ],
      "title": "BlindSolverResult",
      "type": "object"
    },
    "ClaimVerificationDetail": {
      "properties": {
        "claim_id": {
          "title": "Claim Id",
          "type": "string"
        },
        "role": {
          "enum": [
            "KEYED_ANSWER",
            "DISTRACTOR",
            "CONDITION_ASSUMPTION",
            "FALSE_BASIS"
          ],
          "title": "Role",
          "type": "string"
        },
        "option_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Option Id"
        },
        "verdict": {
          "enum": [
            "SUPPORTED",
            "CONTRADICTED",
            "INSUFFICIENT_EVIDENCE",
            "UNKNOWN"
          ],
          "title": "Verdict",
          "type": "string"
        },
        "evidence_indices": {
          "items": {
            "type": "integer"
          },
          "title": "Evidence Indices",
          "type": "array"
        },
        "evidence_span_ids": {
          "items": {
            "type": "string"
          },
          "title": "Evidence Span Ids",
          "type": "array"
        },
        "source_quote": {
          "default": "",
          "title": "Source Quote",
          "type": "string"
        },
        "rationale": {
          "default": "",
          "title": "Rationale",
          "type": "string"
        },
        "unintended_valid_answer": {
          "default": false,
          "title": "Unintended Valid Answer",
          "type": "boolean"
        }
      },
      "required": [
        "claim_id",
        "role",
        "verdict"
      ],
      "title": "ClaimVerificationDetail",
      "type": "object"
    },
    "CriterionResult": {
      "properties": {
        "criterion_id": {
          "title": "Criterion Id",
          "type": "string"
        },
        "group_id": {
          "title": "Group Id",
          "type": "string"
        },
        "verdict": {
          "enum": [
            "PASS",
            "FAIL",
            "UNKNOWN",
            "NOT_APPLICABLE"
          ],
          "title": "Verdict",
          "type": "string"
        },
        "ordinal_score": {
          "anyOf": [
            {
              "maximum": 5.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Ordinal Score"
        },
        "evidence_refs": {
          "items": {
            "type": "string"
          },
          "title": "Evidence Refs",
          "type": "array"
        },
        "validator": {
          "anyOf": [
            {
              "additionalProperties": {
                "type": "string"
              },
              "type": "object"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Validator"
        },
        "issue_code": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Issue Code"
        },
        "remediation": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Remediation"
        },
        "applicable": {
          "default": true,
          "title": "Applicable",
          "type": "boolean"
        },
        "severity_if_failed": {
          "default": "MAJOR",
          "enum": [
            "CRITICAL",
            "MAJOR",
            "MINOR"
          ],
          "title": "Severity If Failed",
          "type": "string"
        },
        "dedup_cluster": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Dedup Cluster"
        },
        "reason": {
          "default": "",
          "title": "Reason",
          "type": "string"
        },
        "stage": {
          "default": "stage1_deterministic",
          "title": "Stage",
          "type": "string"
        },
        "blocks_hard_gate": {
          "default": false,
          "title": "Blocks Hard Gate",
          "type": "boolean"
        }
      },
      "required": [
        "criterion_id",
        "group_id",
        "verdict"
      ],
      "title": "CriterionResult",
      "type": "object"
    },
    "EvaluationIssue": {
      "properties": {
        "issue_id": {
          "title": "Issue Id",
          "type": "string"
        },
        "criterion_id": {
          "title": "Criterion Id",
          "type": "string"
        },
        "severity": {
          "enum": [
            "CRITICAL",
            "MAJOR",
            "MINOR"
          ],
          "title": "Severity",
          "type": "string"
        },
        "dedup_cluster": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Dedup Cluster"
        },
        "summary": {
          "title": "Summary",
          "type": "string"
        },
        "recommended_remediation": {
          "title": "Recommended Remediation",
          "type": "string"
        },
        "affected_component": {
          "default": "question",
          "title": "Affected Component",
          "type": "string"
        }
      },
      "required": [
        "issue_id",
        "criterion_id",
        "severity",
        "summary",
        "recommended_remediation"
      ],
      "title": "EvaluationIssue",
      "type": "object"
    },
    "EvidenceVerificationReport": {
      "properties": {
        "verdict": {
          "enum": [
            "SUPPORTED",
            "CONTRADICTED",
            "INSUFFICIENT_EVIDENCE",
            "UNKNOWN",
            "NOT_APPLICABLE"
          ],
          "title": "Verdict",
          "type": "string"
        },
        "source_integrity": {
          "default": "VALID",
          "enum": [
            "VALID",
            "MISSING",
            "REVOKED",
            "HASH_MISMATCH"
          ],
          "title": "Source Integrity",
          "type": "string"
        },
        "citation_validity": {
          "default": "VALID",
          "enum": [
            "VALID",
            "PARTIAL",
            "INVALID",
            "MISSING"
          ],
          "title": "Citation Validity",
          "type": "string"
        },
        "relevance": {
          "default": "NONE",
          "enum": [
            "HIGH",
            "PARTIAL",
            "LOW",
            "NONE"
          ],
          "title": "Relevance",
          "type": "string"
        },
        "entailment": {
          "default": "UNKNOWN",
          "enum": [
            "SUPPORTED",
            "CONTRADICTED",
            "INSUFFICIENT_EVIDENCE",
            "UNKNOWN"
          ],
          "title": "Entailment",
          "type": "string"
        },
        "contradiction": {
          "default": "UNCHECKED",
          "enum": [
            "NONE_DETECTED",
            "CONTRADICTION_DETECTED",
            "CONFLICTING_SOURCES",
            "UNCHECKED"
          ],
          "title": "Contradiction",
          "type": "string"
        },
        "sufficiency": {
          "default": "UNCHECKED",
          "enum": [
            "SUFFICIENT",
            "INSUFFICIENT",
            "UNRESOLVED",
            "UNCHECKED"
          ],
          "title": "Sufficiency",
          "type": "string"
        },
        "coverage_ratio": {
          "default": 0.0,
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Coverage Ratio",
          "type": "number"
        },
        "diagnostic_lexical_overlap": {
          "default": 0.0,
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Diagnostic Lexical Overlap",
          "type": "number"
        },
        "answer_support_ratio": {
          "default": 0.0,
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Answer Support Ratio",
          "type": "number"
        },
        "loops_executed": {
          "default": 0,
          "title": "Loops Executed",
          "type": "integer"
        },
        "verifier_method": {
          "default": "unverified_missing_semantic_verifier",
          "title": "Verifier Method",
          "type": "string"
        },
        "verifier_model": {
          "default": "",
          "title": "Verifier Model",
          "type": "string"
        },
        "independent_chunk_ids": {
          "items": {
            "type": "string"
          },
          "title": "Independent Chunk Ids",
          "type": "array"
        },
        "official_clo": {
          "anyOf": [
            {
              "additionalProperties": true,
              "type": "object"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Official Clo"
        },
        "passage_spans": {
          "items": {
            "items": {
              "type": "string"
            },
            "type": "array"
          },
          "title": "Passage Spans",
          "type": "array"
        },
        "independent_span_ids": {
          "items": {
            "type": "string"
          },
          "title": "Independent Span Ids",
          "type": "array"
        },
        "independent_evidences": {
          "items": {
            "type": "string"
          },
          "title": "Independent Evidences",
          "type": "array"
        },
        "claim_verdicts": {
          "items": {
            "$ref": "#/$defs/ClaimVerificationDetail"
          },
          "title": "Claim Verdicts",
          "type": "array"
        },
        "unintended_correct_option_ids": {
          "items": {
            "type": "string"
          },
          "title": "Unintended Correct Option Ids",
          "type": "array"
        },
        "notes": {
          "items": {
            "type": "string"
          },
          "title": "Notes",
          "type": "array"
        }
      },
      "required": [
        "verdict"
      ],
      "title": "EvidenceVerificationReport",
      "type": "object"
    },
    "GroupScoreBreakdown": {
      "properties": {
        "group_id": {
          "title": "Group Id",
          "type": "string"
        },
        "base_weight": {
          "title": "Base Weight",
          "type": "number"
        },
        "effective_weight": {
          "title": "Effective Weight",
          "type": "number"
        },
        "applicable_count": {
          "title": "Applicable Count",
          "type": "integer"
        },
        "not_applicable_count": {
          "title": "Not Applicable Count",
          "type": "integer"
        },
        "pass_count": {
          "title": "Pass Count",
          "type": "integer"
        },
        "fail_count": {
          "title": "Fail Count",
          "type": "integer"
        },
        "unknown_count": {
          "title": "Unknown Count",
          "type": "integer"
        },
        "deduplicated_penalty_clusters": {
          "title": "Deduplicated Penalty Clusters",
          "type": "integer"
        },
        "group_score": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Group Score"
        }
      },
      "required": [
        "group_id",
        "base_weight",
        "effective_weight",
        "applicable_count",
        "not_applicable_count",
        "pass_count",
        "fail_count",
        "unknown_count",
        "deduplicated_penalty_clusters"
      ],
      "title": "GroupScoreBreakdown",
      "type": "object"
    }
  },
  "properties": {
    "evaluation_id": {
      "title": "Evaluation Id",
      "type": "string"
    },
    "question_id": {
      "title": "Question Id",
      "type": "string"
    },
    "version_number": {
      "title": "Version Number",
      "type": "integer"
    },
    "rubric_version": {
      "default": "1.1.0",
      "title": "Rubric Version",
      "type": "string"
    },
    "rubric_hash": {
      "default": "86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9",
      "title": "Rubric Hash",
      "type": "string"
    },
    "policy_version": {
      "default": "qqaf_v1.1_uncalibrated",
      "title": "Policy Version",
      "type": "string"
    },
    "generator_model": {
      "title": "Generator Model",
      "type": "string"
    },
    "generator_family": {
      "title": "Generator Family",
      "type": "string"
    },
    "evaluator_model": {
      "title": "Evaluator Model",
      "type": "string"
    },
    "evaluator_family": {
      "title": "Evaluator Family",
      "type": "string"
    },
    "evaluated_at": {
      "title": "Evaluated At",
      "type": "string"
    },
    "blind_solver_result": {
      "$ref": "#/$defs/BlindSolverResult"
    },
    "blind_comparison": {
      "$ref": "#/$defs/BlindComparisonOutcome"
    },
    "evidence_report": {
      "$ref": "#/$defs/EvidenceVerificationReport"
    },
    "criterion_results": {
      "items": {
        "$ref": "#/$defs/CriterionResult"
      },
      "title": "Criterion Results",
      "type": "array"
    },
    "issues": {
      "items": {
        "$ref": "#/$defs/EvaluationIssue"
      },
      "title": "Issues",
      "type": "array"
    },
    "group_scores": {
      "additionalProperties": {
        "$ref": "#/$defs/GroupScoreBreakdown"
      },
      "title": "Group Scores",
      "type": "object"
    },
    "weighted_score": {
      "anyOf": [
        {
          "maximum": 100.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "title": "Weighted Score"
    },
    "hard_gate_passed": {
      "title": "Hard Gate Passed",
      "type": "boolean"
    },
    "hard_gate_blockers": {
      "items": {
        "type": "string"
      },
      "title": "Hard Gate Blockers",
      "type": "array"
    },
    "decision": {
      "enum": [
        "AI_VERIFIED",
        "NEEDS_REVISION",
        "AI_FAILED",
        "EVALUATION_INCOMPLETE",
        "EVALUATION_ERROR"
      ],
      "title": "Decision",
      "type": "string"
    },
    "evaluated_bloom_level": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Evaluated Bloom Level"
    },
    "bloom_evaluation_reason": {
      "default": "",
      "title": "Bloom Evaluation Reason",
      "type": "string"
    },
    "retry_eligible": {
      "default": false,
      "title": "Retry Eligible",
      "type": "boolean"
    }
  },
  "required": [
    "evaluation_id",
    "question_id",
    "version_number",
    "generator_model",
    "generator_family",
    "evaluator_model",
    "evaluator_family",
    "blind_solver_result",
    "blind_comparison",
    "evidence_report",
    "criterion_results",
    "issues",
    "group_scores",
    "weighted_score",
    "hard_gate_passed",
    "decision"
  ],
  "title": "EvaluationReport",
  "type": "object"
}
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
