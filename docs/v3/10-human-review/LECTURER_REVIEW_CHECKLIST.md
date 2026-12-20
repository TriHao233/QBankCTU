# LECTURER REVIEW CHECKLIST · V3.1

[13_AI_EVALUATION_AND_HUMAN_REVIEW](../review-package/13_AI_EVALUATION_AND_HUMAN_REVIEW.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Tách câu hỏi và dữ kiện được phép khỏi đáp án, giải thích, định danh nội bộ. Truy hồi độc lập, lưu v3_blind_attempts trước khi so key. Đối chiếu theo tương tác, tách mệnh đề đúng, lựa chọn nhiễu, từng cặp hoặc thứ tự. NLI đánh giá từng mệnh đề mà không tiết lộ vai trò đáp án. Tham chiếu phải trỏ về đoạn được cấp và nội dung trùng nguyên văn. Trích dẫn đúng là điều kiện cần. Chỉ số lexical overlap là chẩn đoán.

Bản sửa sau đối chứng giới hạn source_quote vào câu nhìn thấy hoặc NONE. Nhãn vận chuyển không thay được một span. Với cùng bản v2, lần sau trả SUPPORTED, tổng 87,74, D01 Critical và C06, E10, F04 Major. Worker tạo bản REFINED v3, lần đánh giá lại chưa đầy đủ. Không có cải thiện được công nhận. Mỗi lần sửa giữ cha, không ghi đè, tối đa hai vòng. HUMAN_EDITED trong dữ liệu thử là thao tác trình duyệt tự động. Chỉ giảng viên có quyền mới được claim, duyệt đúng version với khóa lạc quan và checklist.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Bộ 7 Checklist Chuyên môn Bắt buộc (Section 21)

Triển khai bằng `HumanReviewChecklist` (`backend/modules/questions/state_machine_v3.py`). **Mặc định toàn bộ 7 trường bằng `False` (tuyệt đối không tick sẵn trên UI hay backend):**
1. `verified_correct_answer` — Đã kiểm tra đáp án đúng.
2. `verified_source_evidence` — Đã kiểm tra tài liệu nguồn và trích dẫn.
3. `verified_unambiguous_stem` — Đã kiểm tra thân câu hỏi không mơ hồ, đủ dữ kiện.
4. `verified_options_and_distractors` — Đã kiểm tra tính hợp lý của các lựa chọn và phương án nhiễu.
5. `verified_clo_alignment` — Đã kiểm tra sự phù hợp với CLO chính thức của học phần.
6. `verified_bloom_and_predicted_difficulty` — Đã kiểm tra mức Bloom thực chất và độ khó dự kiến.
7. `approved_for_designated_scope` — Đồng ý sử dụng câu hỏi trong phạm vi học phần đã xác định.

Thiếu bất kỳ mục nào (hoặc báo cáo AI còn lỗi `CRITICAL`) sẽ bị máy chủ chặn phê duyệt bằng `StateTransitionError` (`400`/`409`).
