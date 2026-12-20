# QUESTION TYPE TAXONOMY · V3.1

[11_QUESTION_TYPES_AND_PEDAGOGY](../review-package/11_QUESTION_TYPES_AND_PEDAGOGY.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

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

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Phân loại Chuẩn hóa 7 Dạng Câu hỏi (Section 12)

| Mã V3 | Tên chuẩn (EN / VI) | Legacy Slug | Dải Bloom hợp lệ | Đặc tả Phản hồi & Chính sách Chấm điểm | Nguồn học thuật |
|---|---|---|---|---|---|
| `TYPE-01` | Single Best Answer / Trắc nghiệm 1 đáp án đúng | `trac_nghiem` | `1..5` (Không ép Bloom 6) | 3–6 phương án (mặc định 4), đúng 1 `correct_option_id`, giải thích từng phương án, cấm AOTA/NOTA/Type-K | Haladyna (2002) [S01], NBME (2020) [S02], QTI 3.0 [S12] |
| `TYPE-02` | Multiple Response / Trắc nghiệm nhiều đáp án đúng | `nhieu_dap_an` | `1..5` | 3–8 phương án, chính sách QBankCTU mặc định >=2 đúng & >=1 nhiễu; cấu hình rõ `ALL_OR_NOTHING` / `PARTIAL_CREDIT_*` | 1EdTech QTI 3.0 [S12], Waterloo [S04] |
| `TYPE-03` | True/False / Câu hỏi Đúng–Sai | `dung_sai` | `1..3` | 1 mệnh đề đơn trị, `shuffle_locked=True`, cấm phủ định kép & từ tuyệt đối; đáp án Sai **bắt buộc** có `false_basis_explanation` | Waterloo [S04], Yale [S05] |
| `TYPE-04` | Fill-in-the-blank / Điền khuyết | `dien_khuyet` | `1..3` | **Phân biệt tường minh** `constructed_response` (tự nhập + `accepted_answers` + `NormalizationPolicy`) với `gap_match` (chọn từ `word_bank`) | 1EdTech QTI textEntry vs gapMatch [S12], Yale [S05] |
| `TYPE-05` | Matching / Ghép cột | `ghep_cot` | `1..3` | Tập `left_items`, `right_items`, `correct_pairs` và chính sách `allow_reuse` rõ ràng; ánh xạ xác minh được | Waterloo [S04], QTI matchInteraction [S12] |
| `TYPE-06` | Ordering / Sắp xếp | `sap_xep` | `2..4` | Tập `items`, `correct_order`, hỗ trợ `accepted_permutations` & `precedence_constraints` khi nhiều thứ tự hợp lệ | 1EdTech QTI orderInteraction [S12] |
| `TYPE-07` | Scenario-based Question / Câu hỏi tình huống | `tinh_huong` | `3..5` | Dạng trình bày có `stimulus` (>=20 ký tự đủ dữ kiện) kết hợp interaction `single_choice` hoặc `multiple_response` | NBME Clinical Vignette [S02], Revised Bloom [S07], ECD [S10] |

> **Phân biệt chuẩn quốc tế và quy tắc dự án:** Dải Bloom cho phép từng dạng và yêu cầu `>=2 đáp án đúng, >=1 nhiễu` ở `TYPE-02` là quy tắc nghiệp vụ có cơ sở sư phạm của QBankCTU, không phải ràng buộc kỹ thuật bắt buộc của chuẩn 1EdTech QTI.
