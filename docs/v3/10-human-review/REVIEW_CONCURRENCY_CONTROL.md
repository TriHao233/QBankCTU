# REVIEW CONCURRENCY CONTROL · V3.1

[13_AI_EVALUATION_AND_HUMAN_REVIEW](../review-package/13_AI_EVALUATION_AND_HUMAN_REVIEW.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Tách câu hỏi và dữ kiện được phép khỏi đáp án, giải thích, định danh nội bộ. Truy hồi độc lập, lưu v3_blind_attempts trước khi so key. Đối chiếu theo tương tác, tách mệnh đề đúng, lựa chọn nhiễu, từng cặp hoặc thứ tự. NLI đánh giá từng mệnh đề mà không tiết lộ vai trò đáp án. Tham chiếu phải trỏ về đoạn được cấp và nội dung trùng nguyên văn. Trích dẫn đúng là điều kiện cần. Chỉ số lexical overlap là chẩn đoán.

Bản sửa sau đối chứng giới hạn source_quote vào câu nhìn thấy hoặc NONE. Nhãn vận chuyển không thay được một span. Với cùng bản v2, lần sau trả SUPPORTED, tổng 87,74, D01 Critical và C06, E10, F04 Major. Worker tạo bản REFINED v3, lần đánh giá lại chưa đầy đủ. Không có cải thiện được công nhận. Mỗi lần sửa giữ cha, không ghi đè, tối đa hai vòng. HUMAN_EDITED trong dữ liệu thử là thao tác trình duyệt tự động. Chỉ giảng viên có quyền mới được claim, duyệt đúng version với khóa lạc quan và checklist.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Kiểm soát Đồng thời trong Kiểm duyệt (Optimistic Locking & Claim)

- **Claim độc quyền:** Khi giảng viên A gọi `claim_for_human_review(qid, expected_version=v)`, câu hỏi chuyển `AI_VERIFIED -> HUMAN_REVIEWING` và gắn `claimed_by_reviewer_id = A`. Giảng viên B cố claim đồng thời nhận ngay `ConcurrencyConflictError` (`409 Conflict`).
- **Release Claim:** Giảng viên A có thể gọi `release_review_claim()` trả câu hỏi sạch về `AI_VERIFIED` cho đồng nghiệp khác nhận.
- **Chống duyệt phiên bản cũ:** Mọi thao tác nộp quyết định phải truyền `expected_version`; nếu phiên bản hiện tại đã thay đổi, máy chủ từ chối ngay (`ConcurrencyConflictError`).
