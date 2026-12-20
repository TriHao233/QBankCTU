# EXAM ASSEMBLY ALGORITHM · V3.1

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
# QBankCTU V3 — Thuật toán Lắp Đề & Trộn Mã Đề An toàn

1. **Lọc ứng viên & Chống trùng/Chống lộ đáp án (`assemble_exam_from_bank`):**
   - Lọc nghiêm ngặt pool `agg.is_official_bank_usable()`.
   - Sắp xếp ứng viên theo độ ưu tiên đáp ứng quota còn thiếu (`type`, `bloom`, `clo`, `difficulty`).
   - Kiểm tra chống trùng nội dung câu hỏi và kiểm tra **anti-clueing** (`_items_clue_each_other`: tránh chọn cặp câu mà đáp án của câu này xuất hiện nguyên văn trong thân câu kia).
   - Chuẩn hóa tổng `score_weight` khớp chính xác `target_total_score`.
2. **Trộn mã đề an toàn (`generate_multi_code_variants`):**
   - Phân biệt rõ `MULTI_CODE_SAME_SET` (nhiều mã đề từ cùng tập câu hỏi) với `PARALLEL_BLUEPRINT_EXAM` (nhiều đề khác nhau chung ma trận), luôn đánh dấu `empirical_equivalence_verified = False` khi chưa có dữ liệu hiệu chỉnh thí sinh.
   - Bảo vệ các câu có `shuffle_locked = True` (như `TYPE-03` hoặc dãy số thứ tự tự nhiên) và câu chứa tham chiếu vị trí (`"phương án A"`), đồng thời tính ánh xạ song ánh chính xác `option_permutation` và `remapped_answer_key`.
