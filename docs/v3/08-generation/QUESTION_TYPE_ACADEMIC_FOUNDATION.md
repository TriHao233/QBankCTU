# QUESTION TYPE ACADEMIC FOUNDATION · V3.1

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
# QBankCTU V3 — Cơ sở Học thuật của 7 Dạng Câu hỏi (Section 12.8)

Mỗi dạng câu hỏi được xây dựng dựa trên sự giao thoa giữa **Item-Writing Guidelines** (Haladyna et al., 2002 [S01]; NBME, 2020 [S02]), **Standards for Educational and Psychological Testing** (AERA/APA/NCME, 2014 [S03]), **Revised Bloom's Taxonomy** (Anderson & Krathwohl, 2001 [S07]), **Evidence-Centered Design** (Mislevy et al., 2003 [S10]), và **1EdTech QTI 3.0** [S12]:
- **Không tuyên bố mọi dạng câu hỏi đo tốt cả 6 bậc Bloom:** Đặc biệt, dạng trắc nghiệm lựa chọn sẵn (`TYPE-01`, `TYPE-02`, `TYPE-07`) **không** thu thập được bằng chứng tự kiến tạo sản phẩm mới của mức 6 (*Create*); `TYPE-03/04/05` giới hạn ở mức `1..3` (sửa lỗi ví dụ AS-IS `ghep_cot.txt` gán sai `4_phan_tich` thành `2_hieu`).
- **Tách bạch loại trình bày và cơ chế phản hồi:** `TYPE-07` là dạng câu tình huống có `stimulus` triển khai trên cơ chế phản hồi `single_choice` hoặc `multiple_response`; `TYPE-04` phân biệt rõ `constructed_response` (text entry) và `gap_match` (chọn từ danh sách).
