# EXAM FORMAT COMPATIBILITY · V3.1

[11_QUESTION_TYPES_AND_PEDAGOGY](../review-package/11_QUESTION_TYPES_AND_PEDAGOGY.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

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


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Ma trận Tương thích Định dạng Xuất Đề (Export Compatibility Matrix)

Nguồn chân lý: `EXPORT_COMPATIBILITY_MATRIX` trong `backend/modules/exams/blueprint_v3.py` & `docs/v3/08-generation/QUESTION_TYPE_EXPORT_MATRIX.csv`.

| Dạng câu hỏi | PDF | DOCX | ANSWER_KEY | MOODLE_XML | MOODLE_GIFT |
|---|---|---|---|---|---|
| `TYPE-01` Single Best Answer | `FULL` | `FULL` | `FULL` | `FULL` | `FULL` |
| `TYPE-02` Multiple Response | `FULL` | `FULL` | `FULL` | `FULL` | `PARTIAL_WITH_WARNING` |
| `TYPE-03` True/False | `FULL` | `FULL` | `FULL` | `FULL` | `FULL` |
| `TYPE-04` Fill-in-the-blank | `FULL` | `FULL` | `FULL` | `PARTIAL_WITH_WARNING` | `PARTIAL_WITH_WARNING` |
| `TYPE-05` Matching | `FULL` | `FULL` | `FULL` | `FULL` | `PARTIAL_WITH_WARNING` |
| `TYPE-06` Ordering | `FULL` | `FULL` | `FULL` | **`INCOMPATIBLE` (Chặn)** | **`INCOMPATIBLE` (Chặn)** |
| `TYPE-07` Scenario-based | `FULL` | `FULL` | `FULL` | `FULL` | `PARTIAL_WITH_WARNING` |

> Mọi tổ hợp `INCOMPATIBLE` trả về `status="BLOCKED_INCOMPATIBLE"` kèm danh sách câu vi phạm — **tuyệt đối không âm thầm chuyển đổi sang dạng khác làm sai lệch cơ chế chấm điểm**.
