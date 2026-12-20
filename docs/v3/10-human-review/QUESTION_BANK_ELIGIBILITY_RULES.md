# QUESTION BANK ELIGIBILITY RULES · V3.1

[13_AI_EVALUATION_AND_HUMAN_REVIEW](../review-package/13_AI_EVALUATION_AND_HUMAN_REVIEW.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Tách câu hỏi và dữ kiện được phép khỏi đáp án, giải thích, định danh nội bộ. Truy hồi độc lập, lưu v3_blind_attempts trước khi so key. Đối chiếu theo tương tác, tách mệnh đề đúng, lựa chọn nhiễu, từng cặp hoặc thứ tự. NLI đánh giá từng mệnh đề mà không tiết lộ vai trò đáp án. Tham chiếu phải trỏ về đoạn được cấp và nội dung trùng nguyên văn. Trích dẫn đúng là điều kiện cần. Chỉ số lexical overlap là chẩn đoán.

Bản sửa sau đối chứng giới hạn source_quote vào câu nhìn thấy hoặc NONE. Nhãn vận chuyển không thay được một span. Với cùng bản v2, lần sau trả SUPPORTED, tổng 87,74, D01 Critical và C06, E10, F04 Major. Worker tạo bản REFINED v3, lần đánh giá lại chưa đầy đủ. Không có cải thiện được công nhận. Mỗi lần sửa giữ cha, không ghi đè, tối đa hai vòng. HUMAN_EDITED trong dữ liệu thử là thao tác trình duyệt tự động. Chỉ giảng viên có quyền mới được claim, duyệt đúng version với khóa lạc quan và checklist.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Điều kiện Hợp lệ của Ngân hàng Câu hỏi Chính thức (Section 22)

Hàm `QuestionBankAggregate.is_official_bank_usable()` và `query_official_bank()` cưỡng chế đồng thời 7 điều kiện ở Backend trên một cơ sở dữ liệu duy nhất:
1. Tồn tại `approved_version_id` hợp lệ.
2. Phiên bản được duyệt ở trạng thái `COMPLETE`.
3. Trạng thái khả dụng ngân hàng `bank_availability == "ACTIVE"` (không `SUSPENDED`, không `ARCHIVED`, không `UNLISTED`).
4. Có `EvaluationReport` hợp lệ với `hard_gate_passed == True` và `decision == "AI_VERIFIED"`.
5. Có `HumanReviewRecord` với `decision == "APPROVE"`.
6. Thuộc `authorized_subject_ids` của người dùng truy vấn.
7. Không đến từ `document_version_id` đã bị thu hồi.
