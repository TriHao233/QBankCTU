# QUESTION GENERATION SPECIFICATION · V3.1

[10_QUESTION_GENERATION_SPECIFICATION](../review-package/10_QUESTION_GENERATION_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

CP-SAT phân bổ chỉ tiêu cho mục tiêu CLO, dạng, Bloom và độ khó theo yêu cầu. Kế hoạch khả thi không bảo đảm model tạo đủ câu. Job đầu mất TYPE-02 do cosine 0,891 vượt 0,88. Lượt bổ sung tạo ra câu gắn en nhưng stem tiếng Việt. Vì vậy số 7 dạng đo bản ghi, không đo bảy dạng đạt chuẩn. Bản sau thêm ràng buộc ngôn ngữ cuối prompt và bộ lọc lỗi rõ ràng. Xem final-db tách riêng. Không dùng lại mẫu thất bại để tăng tỷ lệ thành công. Không tự đổi key hay chèn câu mẫu khi model lỗi.
