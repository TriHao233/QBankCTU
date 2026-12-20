# 11 QUESTION TYPES AND PEDAGOGY

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

| ID | Loại | Response và quy tắc chính |
|---|---|---|
| TYPE-01 | Single Best Answer | Chính xác một đáp án đúng/tốt nhất theo điều kiện, distractor hợp lý, mặc định 4 lựa chọn có cấu hình. |
| TYPE-02 | Multiple Response | Tập đáp án đúng xác định, mặc định ít nhất 2 đúng và 1 sai theo policy nội bộ; nêu rõ scoring. |
| TYPE-03 | True/False | Một mệnh đề có chân trị; False cần bằng chứng phản bác, không chỉ thiếu bằng chứng. |
| TYPE-04 | Fill-in-the-blank | Có vị trí điền và accepted responses, normalization/units rõ ràng; text-entry khác gap-match. |
| TYPE-05 | Matching | Mapping hợp lệ, chính sách reuse lựa chọn rõ, không ambiguity ngoài dự kiến. |
| TYPE-06 | Ordering | IDs duy nhất, permutation/precedence constraints, hỗ trợ thứ tự tương đương nếu hợp lệ. |
| TYPE-07 | Scenario-based | Stimulus đầy đủ + single/multiple response; không phải response interaction độc lập. |

Mỗi dạng phải có discriminated-union schema, validator, blind solver, scoring, applicability, UI, valid/invalid examples và export compatibility. Không ép mọi dạng đạt mọi Bloom. B1 Remember, B2 Understand, B3 Apply, B4 Analyze, B5 Evaluate, B6 Create; phân loại theo quá trình nhận thức thật, cả knowledge dimension (factual/conceptual/procedural/metacognitive). Lưu requested/generated/evaluated/approved riêng cho Bloom, CLO và difficulty. Predicted difficulty không phải empirical difficulty; empirical metrics NULL cho đến khi có dữ liệu người học. Không tự nhận dự án tuân thủ quy chế CTU nếu chưa có văn bản xác nhận.

## Tương thích thực tế

Điều kiện theo payload được kiểm tra sau ma trận cơ sở. Không cho phép mất quy tắc chấm một cách im lặng. Kiểm thử P0C xét mọi tập con của đáp án mẫu. Chưa xác nhận trên Moodle thật.

| Dạng | Đầu ra | Mức cơ sở | Ghi chú định dạng | Điều kiện ưu tiên |
| --- | --- | --- | --- | --- |
| TYPE-01 | PDF | FULL | Full print layout with option labels. |  |
| TYPE-01 | DOCX | FULL | Full Word table/paragraph layout. |  |
| TYPE-01 | ANSWER_KEY | FULL | Exact single option letter key. |  |
| TYPE-01 | MOODLE_XML | FULL | Native Moodle <question type='multichoice'> (<single>true</single>). |  |
| TYPE-01 | MOODLE_GIFT | FULL | Native GIFT {=correct ~distractor} syntax. |  |
| TYPE-02 | PDF | FULL | Full print layout with multi-select instruction. |  |
| TYPE-02 | DOCX | FULL | Full Word layout. |  |
| TYPE-02 | ANSWER_KEY | FULL | Sorted multi-letter key + scoring policy. |  |
| TYPE-02 | MOODLE_XML | FULL | Native Moodle multichoice (<single>false</single>) with fractional weights. | ALL_OR_NOTHING bị chặn |
| TYPE-02 | MOODLE_GIFT | PARTIAL_WITH_WARNING | GIFT supports %weight% syntax but partial-penalty policies must be verified on import. | ALL_OR_NOTHING bị chặn |
| TYPE-03 | PDF | FULL | Full print layout. |  |
| TYPE-03 | DOCX | FULL | Full Word layout. |  |
| TYPE-03 | ANSWER_KEY | FULL | Exact True/False key. |  |
| TYPE-03 | MOODLE_XML | FULL | Native Moodle <question type='truefalse'>. |  |
| TYPE-03 | MOODLE_GIFT | FULL | Native GIFT {T} / {F} syntax. |  |
| TYPE-04 | PDF | FULL | Full print layout with blank underline (and word bank if gap_match). |  |
| TYPE-04 | DOCX | FULL | Full Word layout. |  |
| TYPE-04 | ANSWER_KEY | FULL | Lists all accepted_answers and normalization policy. |  |
| TYPE-04 | MOODLE_XML | PARTIAL_WITH_WARNING | Maps to shortanswer (constructed_response) or gapselect (gap_match); custom unit/tolerance rules require Moodle verification. | Chặn gap_match, tolerance, đổi đơn vị, wildcard và chuẩn hóa không hỗ trợ. |
| TYPE-04 | MOODLE_GIFT | PARTIAL_WITH_WARNING | Constructed-response maps to shortanswer; gap_match word_bank is NOT natively preserved in GIFT. | Chặn gap_match, tolerance, đổi đơn vị, wildcard và chuẩn hóa không hỗ trợ. |
| TYPE-05 | PDF | FULL | Two-column matching table. |  |
| TYPE-05 | DOCX | FULL | Two-column Word table. |  |
| TYPE-05 | ANSWER_KEY | FULL | Exact pair map (1-a, 2-b, ...). |  |
| TYPE-05 | MOODLE_XML | FULL | Native Moodle <question type='matching'>. | Không tái dùng, ít nhất ba cặp và hai phía cân bằng. |
| TYPE-05 | MOODLE_GIFT | PARTIAL_WITH_WARNING | GIFT matching supports 1-to-1 pairs; extra unmatched distractors or allow_reuse policies may be constrained. | Không tái dùng, ít nhất ba cặp và hai phía cân bằng. |
| TYPE-06 | PDF | FULL | Numbered ordering sequence block. |  |
| TYPE-06 | DOCX | FULL | Numbered Word sequence block. |  |
| TYPE-06 | ANSWER_KEY | FULL | Primary order + accepted_permutations / precedence constraints. |  |
| TYPE-06 | MOODLE_XML | INCOMPATIBLE | Core Moodle XML has no built-in ordering question type without third-party qtype_ordering plugin; blocked from silent lossy conversion. | Không chuyển đổi thứ tự. |
| TYPE-06 | MOODLE_GIFT | INCOMPATIBLE | Moodle GIFT format does NOT support Ordering interactions; blocked from silent lossy conversion. | Không chuyển đổi thứ tự. |
| TYPE-07 | PDF | FULL | Stimulus box followed by question stem and choices. |  |
| TYPE-07 | DOCX | FULL | Stimulus block followed by stem and choices. |  |
| TYPE-07 | ANSWER_KEY | FULL | Exact single/multiple key. |  |
| TYPE-07 | MOODLE_XML | FULL | Embeds sanitized stimulus + stem in Moodle multichoice questiontext. | Chỉ lựa chọn đơn. |
| TYPE-07 | MOODLE_GIFT | PARTIAL_WITH_WARNING | Multi-paragraph stimulus requires escaping in GIFT; single-choice supported, complex tables not preserved. | Chỉ lựa chọn đơn. |


~~~~json
{
  "$defs": {
    "ChoiceOption": {
      "properties": {
        "option_id": {
          "title": "Option Id",
          "type": "string"
        },
        "text": {
          "minLength": 1,
          "title": "Text",
          "type": "string"
        },
        "rationale": {
          "default": "",
          "title": "Rationale",
          "type": "string"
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
          "default": null,
          "title": "Distractor Strategy"
        }
      },
      "required": [
        "option_id",
        "text"
      ],
      "title": "ChoiceOption",
      "type": "object"
    },
    "FillInTheBlankQuestion": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "default": 1,
          "minimum": 1,
          "title": "Version Number",
          "type": "integer"
        },
        "subject_id": {
          "title": "Subject Id",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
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
          "default": null,
          "title": "Blueprint Item Id"
        },
        "knowledge_unit_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Knowledge Unit Ids",
          "type": "array"
        },
        "language": {
          "default": "vi",
          "enum": [
            "vi",
            "en"
          ],
          "title": "Language",
          "type": "string"
        },
        "stem": {
          "minLength": 5,
          "title": "Stem",
          "type": "string"
        },
        "explanation": {
          "minLength": 5,
          "title": "Explanation",
          "type": "string"
        },
        "source_evidence_handles": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Evidence Handles",
          "type": "array"
        },
        "resolved_evidences": {
          "items": {
            "$ref": "#/$defs/ResolvedEvidenceRef"
          },
          "title": "Resolved Evidences",
          "type": "array"
        },
        "requested_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Requested Bloom Level",
          "type": "integer"
        },
        "generated_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Generated Bloom Level",
          "type": "integer"
        },
        "evaluated_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Evaluated Bloom Level"
        },
        "approved_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Approved Bloom Level"
        },
        "bloom_evaluation_reason": {
          "default": "",
          "title": "Bloom Evaluation Reason",
          "type": "string"
        },
        "knowledge_dimension": {
          "default": "CONCEPTUAL",
          "enum": [
            "FACTUAL",
            "CONCEPTUAL",
            "PROCEDURAL",
            "METACOGNITIVE"
          ],
          "title": "Knowledge Dimension",
          "type": "string"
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
          "default": null,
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
          "default": null,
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
          "default": null,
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
          "default": null,
          "title": "Approved Clo Id"
        },
        "predicted_difficulty": {
          "default": "MEDIUM",
          "enum": [
            "EASY",
            "MEDIUM",
            "HARD"
          ],
          "title": "Predicted Difficulty",
          "type": "string"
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
          "default": null,
          "title": "Empirical Difficulty"
        },
        "score_weight": {
          "default": 1.0,
          "exclusiveMinimum": 0.0,
          "title": "Score Weight",
          "type": "number"
        },
        "shuffle_locked": {
          "default": false,
          "title": "Shuffle Locked",
          "type": "boolean"
        },
        "generation_metadata": {
          "additionalProperties": true,
          "title": "Generation Metadata",
          "type": "object"
        },
        "question_type": {
          "const": "TYPE-04",
          "default": "TYPE-04",
          "title": "Question Type",
          "type": "string"
        },
        "interaction_mode": {
          "default": "constructed_response",
          "enum": [
            "constructed_response",
            "gap_match"
          ],
          "title": "Interaction Mode",
          "type": "string"
        },
        "accepted_answers": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Accepted Answers",
          "type": "array"
        },
        "normalization_policy": {
          "$ref": "#/$defs/NormalizationPolicy"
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
          "default": null,
          "title": "Word Bank"
        }
      },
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
      "title": "FillInTheBlankQuestion",
      "type": "object"
    },
    "MatchingItem": {
      "properties": {
        "item_id": {
          "title": "Item Id",
          "type": "string"
        },
        "text": {
          "minLength": 1,
          "title": "Text",
          "type": "string"
        }
      },
      "required": [
        "item_id",
        "text"
      ],
      "title": "MatchingItem",
      "type": "object"
    },
    "MatchingQuestion": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "default": 1,
          "minimum": 1,
          "title": "Version Number",
          "type": "integer"
        },
        "subject_id": {
          "title": "Subject Id",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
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
          "default": null,
          "title": "Blueprint Item Id"
        },
        "knowledge_unit_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Knowledge Unit Ids",
          "type": "array"
        },
        "language": {
          "default": "vi",
          "enum": [
            "vi",
            "en"
          ],
          "title": "Language",
          "type": "string"
        },
        "stem": {
          "minLength": 5,
          "title": "Stem",
          "type": "string"
        },
        "explanation": {
          "minLength": 5,
          "title": "Explanation",
          "type": "string"
        },
        "source_evidence_handles": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Evidence Handles",
          "type": "array"
        },
        "resolved_evidences": {
          "items": {
            "$ref": "#/$defs/ResolvedEvidenceRef"
          },
          "title": "Resolved Evidences",
          "type": "array"
        },
        "requested_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Requested Bloom Level",
          "type": "integer"
        },
        "generated_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Generated Bloom Level",
          "type": "integer"
        },
        "evaluated_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Evaluated Bloom Level"
        },
        "approved_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Approved Bloom Level"
        },
        "bloom_evaluation_reason": {
          "default": "",
          "title": "Bloom Evaluation Reason",
          "type": "string"
        },
        "knowledge_dimension": {
          "default": "CONCEPTUAL",
          "enum": [
            "FACTUAL",
            "CONCEPTUAL",
            "PROCEDURAL",
            "METACOGNITIVE"
          ],
          "title": "Knowledge Dimension",
          "type": "string"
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
          "default": null,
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
          "default": null,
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
          "default": null,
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
          "default": null,
          "title": "Approved Clo Id"
        },
        "predicted_difficulty": {
          "default": "MEDIUM",
          "enum": [
            "EASY",
            "MEDIUM",
            "HARD"
          ],
          "title": "Predicted Difficulty",
          "type": "string"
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
          "default": null,
          "title": "Empirical Difficulty"
        },
        "score_weight": {
          "default": 1.0,
          "exclusiveMinimum": 0.0,
          "title": "Score Weight",
          "type": "number"
        },
        "shuffle_locked": {
          "default": false,
          "title": "Shuffle Locked",
          "type": "boolean"
        },
        "generation_metadata": {
          "additionalProperties": true,
          "title": "Generation Metadata",
          "type": "object"
        },
        "question_type": {
          "const": "TYPE-05",
          "default": "TYPE-05",
          "title": "Question Type",
          "type": "string"
        },
        "left_items": {
          "items": {
            "$ref": "#/$defs/MatchingItem"
          },
          "minItems": 2,
          "title": "Left Items",
          "type": "array"
        },
        "right_items": {
          "items": {
            "$ref": "#/$defs/MatchingItem"
          },
          "minItems": 2,
          "title": "Right Items",
          "type": "array"
        },
        "correct_pairs": {
          "additionalProperties": {
            "type": "string"
          },
          "minProperties": 2,
          "title": "Correct Pairs",
          "type": "object"
        },
        "allow_reuse": {
          "default": false,
          "title": "Allow Reuse",
          "type": "boolean"
        }
      },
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
      "title": "MatchingQuestion",
      "type": "object"
    },
    "MultipleResponseQuestion": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "default": 1,
          "minimum": 1,
          "title": "Version Number",
          "type": "integer"
        },
        "subject_id": {
          "title": "Subject Id",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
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
          "default": null,
          "title": "Blueprint Item Id"
        },
        "knowledge_unit_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Knowledge Unit Ids",
          "type": "array"
        },
        "language": {
          "default": "vi",
          "enum": [
            "vi",
            "en"
          ],
          "title": "Language",
          "type": "string"
        },
        "stem": {
          "minLength": 5,
          "title": "Stem",
          "type": "string"
        },
        "explanation": {
          "minLength": 5,
          "title": "Explanation",
          "type": "string"
        },
        "source_evidence_handles": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Evidence Handles",
          "type": "array"
        },
        "resolved_evidences": {
          "items": {
            "$ref": "#/$defs/ResolvedEvidenceRef"
          },
          "title": "Resolved Evidences",
          "type": "array"
        },
        "requested_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Requested Bloom Level",
          "type": "integer"
        },
        "generated_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Generated Bloom Level",
          "type": "integer"
        },
        "evaluated_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Evaluated Bloom Level"
        },
        "approved_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Approved Bloom Level"
        },
        "bloom_evaluation_reason": {
          "default": "",
          "title": "Bloom Evaluation Reason",
          "type": "string"
        },
        "knowledge_dimension": {
          "default": "CONCEPTUAL",
          "enum": [
            "FACTUAL",
            "CONCEPTUAL",
            "PROCEDURAL",
            "METACOGNITIVE"
          ],
          "title": "Knowledge Dimension",
          "type": "string"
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
          "default": null,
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
          "default": null,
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
          "default": null,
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
          "default": null,
          "title": "Approved Clo Id"
        },
        "predicted_difficulty": {
          "default": "MEDIUM",
          "enum": [
            "EASY",
            "MEDIUM",
            "HARD"
          ],
          "title": "Predicted Difficulty",
          "type": "string"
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
          "default": null,
          "title": "Empirical Difficulty"
        },
        "score_weight": {
          "default": 1.0,
          "exclusiveMinimum": 0.0,
          "title": "Score Weight",
          "type": "number"
        },
        "shuffle_locked": {
          "default": false,
          "title": "Shuffle Locked",
          "type": "boolean"
        },
        "generation_metadata": {
          "additionalProperties": true,
          "title": "Generation Metadata",
          "type": "object"
        },
        "question_type": {
          "const": "TYPE-02",
          "default": "TYPE-02",
          "title": "Question Type",
          "type": "string"
        },
        "options": {
          "items": {
            "$ref": "#/$defs/ChoiceOption"
          },
          "maxItems": 8,
          "minItems": 3,
          "title": "Options",
          "type": "array"
        },
        "correct_option_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 2,
          "title": "Correct Option Ids",
          "type": "array"
        },
        "scoring_policy": {
          "default": "PARTIAL_CREDIT_WITH_PENALTY",
          "enum": [
            "ALL_OR_NOTHING",
            "PARTIAL_CREDIT_NO_PENALTY",
            "PARTIAL_CREDIT_WITH_PENALTY"
          ],
          "title": "Scoring Policy",
          "type": "string"
        },
        "min_correct_policy": {
          "default": 2,
          "minimum": 1,
          "title": "Min Correct Policy",
          "type": "integer"
        }
      },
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
      "title": "MultipleResponseQuestion",
      "type": "object"
    },
    "NormalizationPolicy": {
      "properties": {
        "case_sensitive": {
          "default": false,
          "title": "Case Sensitive",
          "type": "boolean"
        },
        "strip_whitespace": {
          "default": true,
          "title": "Strip Whitespace",
          "type": "boolean"
        },
        "ignore_punctuation": {
          "default": true,
          "title": "Ignore Punctuation",
          "type": "boolean"
        },
        "normalize_unicode_nfc": {
          "default": true,
          "title": "Normalize Unicode Nfc",
          "type": "boolean"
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
          "default": null,
          "title": "Numeric Tolerance"
        },
        "unit_equivalents": {
          "items": {
            "type": "string"
          },
          "title": "Unit Equivalents",
          "type": "array"
        }
      },
      "title": "NormalizationPolicy",
      "type": "object"
    },
    "OrderingQuestion": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "default": 1,
          "minimum": 1,
          "title": "Version Number",
          "type": "integer"
        },
        "subject_id": {
          "title": "Subject Id",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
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
          "default": null,
          "title": "Blueprint Item Id"
        },
        "knowledge_unit_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Knowledge Unit Ids",
          "type": "array"
        },
        "language": {
          "default": "vi",
          "enum": [
            "vi",
            "en"
          ],
          "title": "Language",
          "type": "string"
        },
        "stem": {
          "minLength": 5,
          "title": "Stem",
          "type": "string"
        },
        "explanation": {
          "minLength": 5,
          "title": "Explanation",
          "type": "string"
        },
        "source_evidence_handles": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Evidence Handles",
          "type": "array"
        },
        "resolved_evidences": {
          "items": {
            "$ref": "#/$defs/ResolvedEvidenceRef"
          },
          "title": "Resolved Evidences",
          "type": "array"
        },
        "requested_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Requested Bloom Level",
          "type": "integer"
        },
        "generated_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Generated Bloom Level",
          "type": "integer"
        },
        "evaluated_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Evaluated Bloom Level"
        },
        "approved_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Approved Bloom Level"
        },
        "bloom_evaluation_reason": {
          "default": "",
          "title": "Bloom Evaluation Reason",
          "type": "string"
        },
        "knowledge_dimension": {
          "default": "CONCEPTUAL",
          "enum": [
            "FACTUAL",
            "CONCEPTUAL",
            "PROCEDURAL",
            "METACOGNITIVE"
          ],
          "title": "Knowledge Dimension",
          "type": "string"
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
          "default": null,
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
          "default": null,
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
          "default": null,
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
          "default": null,
          "title": "Approved Clo Id"
        },
        "predicted_difficulty": {
          "default": "MEDIUM",
          "enum": [
            "EASY",
            "MEDIUM",
            "HARD"
          ],
          "title": "Predicted Difficulty",
          "type": "string"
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
          "default": null,
          "title": "Empirical Difficulty"
        },
        "score_weight": {
          "default": 1.0,
          "exclusiveMinimum": 0.0,
          "title": "Score Weight",
          "type": "number"
        },
        "shuffle_locked": {
          "default": false,
          "title": "Shuffle Locked",
          "type": "boolean"
        },
        "generation_metadata": {
          "additionalProperties": true,
          "title": "Generation Metadata",
          "type": "object"
        },
        "question_type": {
          "const": "TYPE-06",
          "default": "TYPE-06",
          "title": "Question Type",
          "type": "string"
        },
        "items": {
          "items": {
            "$ref": "#/$defs/MatchingItem"
          },
          "minItems": 3,
          "title": "Items",
          "type": "array"
        },
        "correct_order": {
          "items": {
            "type": "string"
          },
          "minItems": 3,
          "title": "Correct Order",
          "type": "array"
        },
        "accepted_permutations": {
          "items": {
            "items": {
              "type": "string"
            },
            "type": "array"
          },
          "title": "Accepted Permutations",
          "type": "array"
        },
        "precedence_constraints": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "string"
              },
              {
                "type": "string"
              }
            ],
            "type": "array"
          },
          "title": "Precedence Constraints",
          "type": "array"
        }
      },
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
      "title": "OrderingQuestion",
      "type": "object"
    },
    "ResolvedEvidenceRef": {
      "properties": {
        "handle": {
          "title": "Handle",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
        },
        "block_id": {
          "title": "Block Id",
          "type": "string"
        },
        "chunk_id": {
          "title": "Chunk Id",
          "type": "string"
        },
        "source_span_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Span Ids",
          "type": "array"
        },
        "exact_source_text": {
          "title": "Exact Source Text",
          "type": "string"
        },
        "content_hash": {
          "title": "Content Hash",
          "type": "string"
        },
        "page_numbers": {
          "items": {
            "type": "integer"
          },
          "title": "Page Numbers",
          "type": "array"
        }
      },
      "required": [
        "handle",
        "document_version_id",
        "block_id",
        "chunk_id",
        "source_span_ids",
        "exact_source_text",
        "content_hash"
      ],
      "title": "ResolvedEvidenceRef",
      "type": "object"
    },
    "ScenarioBasedQuestion": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "default": 1,
          "minimum": 1,
          "title": "Version Number",
          "type": "integer"
        },
        "subject_id": {
          "title": "Subject Id",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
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
          "default": null,
          "title": "Blueprint Item Id"
        },
        "knowledge_unit_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Knowledge Unit Ids",
          "type": "array"
        },
        "language": {
          "default": "vi",
          "enum": [
            "vi",
            "en"
          ],
          "title": "Language",
          "type": "string"
        },
        "stem": {
          "minLength": 5,
          "title": "Stem",
          "type": "string"
        },
        "explanation": {
          "minLength": 5,
          "title": "Explanation",
          "type": "string"
        },
        "source_evidence_handles": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Evidence Handles",
          "type": "array"
        },
        "resolved_evidences": {
          "items": {
            "$ref": "#/$defs/ResolvedEvidenceRef"
          },
          "title": "Resolved Evidences",
          "type": "array"
        },
        "requested_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Requested Bloom Level",
          "type": "integer"
        },
        "generated_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Generated Bloom Level",
          "type": "integer"
        },
        "evaluated_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Evaluated Bloom Level"
        },
        "approved_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Approved Bloom Level"
        },
        "bloom_evaluation_reason": {
          "default": "",
          "title": "Bloom Evaluation Reason",
          "type": "string"
        },
        "knowledge_dimension": {
          "default": "CONCEPTUAL",
          "enum": [
            "FACTUAL",
            "CONCEPTUAL",
            "PROCEDURAL",
            "METACOGNITIVE"
          ],
          "title": "Knowledge Dimension",
          "type": "string"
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
          "default": null,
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
          "default": null,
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
          "default": null,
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
          "default": null,
          "title": "Approved Clo Id"
        },
        "predicted_difficulty": {
          "default": "MEDIUM",
          "enum": [
            "EASY",
            "MEDIUM",
            "HARD"
          ],
          "title": "Predicted Difficulty",
          "type": "string"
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
          "default": null,
          "title": "Empirical Difficulty"
        },
        "score_weight": {
          "default": 1.0,
          "exclusiveMinimum": 0.0,
          "title": "Score Weight",
          "type": "number"
        },
        "shuffle_locked": {
          "default": false,
          "title": "Shuffle Locked",
          "type": "boolean"
        },
        "generation_metadata": {
          "additionalProperties": true,
          "title": "Generation Metadata",
          "type": "object"
        },
        "question_type": {
          "const": "TYPE-07",
          "default": "TYPE-07",
          "title": "Question Type",
          "type": "string"
        },
        "stimulus": {
          "minLength": 20,
          "title": "Stimulus",
          "type": "string"
        },
        "response_interaction": {
          "default": "single_choice",
          "enum": [
            "single_choice",
            "multiple_response"
          ],
          "title": "Response Interaction",
          "type": "string"
        },
        "options": {
          "items": {
            "$ref": "#/$defs/ChoiceOption"
          },
          "maxItems": 8,
          "minItems": 3,
          "title": "Options",
          "type": "array"
        },
        "correct_option_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Correct Option Ids",
          "type": "array"
        }
      },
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
      "title": "ScenarioBasedQuestion",
      "type": "object"
    },
    "SingleBestAnswerQuestion": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "default": 1,
          "minimum": 1,
          "title": "Version Number",
          "type": "integer"
        },
        "subject_id": {
          "title": "Subject Id",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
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
          "default": null,
          "title": "Blueprint Item Id"
        },
        "knowledge_unit_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Knowledge Unit Ids",
          "type": "array"
        },
        "language": {
          "default": "vi",
          "enum": [
            "vi",
            "en"
          ],
          "title": "Language",
          "type": "string"
        },
        "stem": {
          "minLength": 5,
          "title": "Stem",
          "type": "string"
        },
        "explanation": {
          "minLength": 5,
          "title": "Explanation",
          "type": "string"
        },
        "source_evidence_handles": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Evidence Handles",
          "type": "array"
        },
        "resolved_evidences": {
          "items": {
            "$ref": "#/$defs/ResolvedEvidenceRef"
          },
          "title": "Resolved Evidences",
          "type": "array"
        },
        "requested_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Requested Bloom Level",
          "type": "integer"
        },
        "generated_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Generated Bloom Level",
          "type": "integer"
        },
        "evaluated_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Evaluated Bloom Level"
        },
        "approved_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Approved Bloom Level"
        },
        "bloom_evaluation_reason": {
          "default": "",
          "title": "Bloom Evaluation Reason",
          "type": "string"
        },
        "knowledge_dimension": {
          "default": "CONCEPTUAL",
          "enum": [
            "FACTUAL",
            "CONCEPTUAL",
            "PROCEDURAL",
            "METACOGNITIVE"
          ],
          "title": "Knowledge Dimension",
          "type": "string"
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
          "default": null,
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
          "default": null,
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
          "default": null,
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
          "default": null,
          "title": "Approved Clo Id"
        },
        "predicted_difficulty": {
          "default": "MEDIUM",
          "enum": [
            "EASY",
            "MEDIUM",
            "HARD"
          ],
          "title": "Predicted Difficulty",
          "type": "string"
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
          "default": null,
          "title": "Empirical Difficulty"
        },
        "score_weight": {
          "default": 1.0,
          "exclusiveMinimum": 0.0,
          "title": "Score Weight",
          "type": "number"
        },
        "shuffle_locked": {
          "default": false,
          "title": "Shuffle Locked",
          "type": "boolean"
        },
        "generation_metadata": {
          "additionalProperties": true,
          "title": "Generation Metadata",
          "type": "object"
        },
        "question_type": {
          "const": "TYPE-01",
          "default": "TYPE-01",
          "title": "Question Type",
          "type": "string"
        },
        "options": {
          "items": {
            "$ref": "#/$defs/ChoiceOption"
          },
          "maxItems": 6,
          "minItems": 3,
          "title": "Options",
          "type": "array"
        },
        "correct_option_id": {
          "title": "Correct Option Id",
          "type": "string"
        }
      },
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
      "title": "SingleBestAnswerQuestion",
      "type": "object"
    },
    "TrueFalseQuestion": {
      "properties": {
        "question_id": {
          "title": "Question Id",
          "type": "string"
        },
        "version_number": {
          "default": 1,
          "minimum": 1,
          "title": "Version Number",
          "type": "integer"
        },
        "subject_id": {
          "title": "Subject Id",
          "type": "string"
        },
        "document_version_id": {
          "title": "Document Version Id",
          "type": "string"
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
          "default": null,
          "title": "Blueprint Item Id"
        },
        "knowledge_unit_ids": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Knowledge Unit Ids",
          "type": "array"
        },
        "language": {
          "default": "vi",
          "enum": [
            "vi",
            "en"
          ],
          "title": "Language",
          "type": "string"
        },
        "stem": {
          "minLength": 5,
          "title": "Stem",
          "type": "string"
        },
        "explanation": {
          "minLength": 5,
          "title": "Explanation",
          "type": "string"
        },
        "source_evidence_handles": {
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "title": "Source Evidence Handles",
          "type": "array"
        },
        "resolved_evidences": {
          "items": {
            "$ref": "#/$defs/ResolvedEvidenceRef"
          },
          "title": "Resolved Evidences",
          "type": "array"
        },
        "requested_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Requested Bloom Level",
          "type": "integer"
        },
        "generated_bloom_level": {
          "maximum": 6,
          "minimum": 1,
          "title": "Generated Bloom Level",
          "type": "integer"
        },
        "evaluated_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Evaluated Bloom Level"
        },
        "approved_bloom_level": {
          "anyOf": [
            {
              "maximum": 6,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Approved Bloom Level"
        },
        "bloom_evaluation_reason": {
          "default": "",
          "title": "Bloom Evaluation Reason",
          "type": "string"
        },
        "knowledge_dimension": {
          "default": "CONCEPTUAL",
          "enum": [
            "FACTUAL",
            "CONCEPTUAL",
            "PROCEDURAL",
            "METACOGNITIVE"
          ],
          "title": "Knowledge Dimension",
          "type": "string"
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
          "default": null,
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
          "default": null,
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
          "default": null,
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
          "default": null,
          "title": "Approved Clo Id"
        },
        "predicted_difficulty": {
          "default": "MEDIUM",
          "enum": [
            "EASY",
            "MEDIUM",
            "HARD"
          ],
          "title": "Predicted Difficulty",
          "type": "string"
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
          "default": null,
          "title": "Empirical Difficulty"
        },
        "score_weight": {
          "default": 1.0,
          "exclusiveMinimum": 0.0,
          "title": "Score Weight",
          "type": "number"
        },
        "shuffle_locked": {
          "default": true,
          "title": "Shuffle Locked",
          "type": "boolean"
        },
        "generation_metadata": {
          "additionalProperties": true,
          "title": "Generation Metadata",
          "type": "object"
        },
        "question_type": {
          "const": "TYPE-03",
          "default": "TYPE-03",
          "title": "Question Type",
          "type": "string"
        },
        "correct_boolean": {
          "title": "Correct Boolean",
          "type": "boolean"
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
          "default": null,
          "title": "False Basis Explanation"
        }
      },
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
      "title": "TrueFalseQuestion",
      "type": "object"
    }
  },
  "discriminator": {
    "mapping": {
      "TYPE-01": "#/$defs/SingleBestAnswerQuestion",
      "TYPE-02": "#/$defs/MultipleResponseQuestion",
      "TYPE-03": "#/$defs/TrueFalseQuestion",
      "TYPE-04": "#/$defs/FillInTheBlankQuestion",
      "TYPE-05": "#/$defs/MatchingQuestion",
      "TYPE-06": "#/$defs/OrderingQuestion",
      "TYPE-07": "#/$defs/ScenarioBasedQuestion"
    },
    "propertyName": "question_type"
  },
  "oneOf": [
    {
      "$ref": "#/$defs/SingleBestAnswerQuestion"
    },
    {
      "$ref": "#/$defs/MultipleResponseQuestion"
    },
    {
      "$ref": "#/$defs/TrueFalseQuestion"
    },
    {
      "$ref": "#/$defs/FillInTheBlankQuestion"
    },
    {
      "$ref": "#/$defs/MatchingQuestion"
    },
    {
      "$ref": "#/$defs/OrderingQuestion"
    },
    {
      "$ref": "#/$defs/ScenarioBasedQuestion"
    }
  ]
}
~~~~
