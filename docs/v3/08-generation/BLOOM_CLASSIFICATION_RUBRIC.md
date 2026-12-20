# BLOOM CLASSIFICATION RUBRIC · V3.1

[12_QQAF_COMPLETE_SPECIFICATION](../review-package/12_QQAF_COMPLETE_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Ca | Kỳ vọng |
| --- | --- |
| 99 điểm và có CRITICAL hoặc MAJOR | Chặn AI_VERIFIED, không lấy trung bình bù. |
| Thiếu một MINOR áp dụng, UNKNOWN, trống bằng chứng, sai cặp verdict–score | Không phát hành điểm hợp lệ. Báo thiếu hoặc lỗi theo giai đoạn. |
| NOT_APPLICABLE do backend xác định | Loại khỏi mẫu số. Không tin N/A do LLM tự tuyên bố. |
| Phiên bản cũ, nguồn bị thu hồi, khác rubric_hash | Chặn dùng kết quả cũ, cần kiểm định lại. |
| Hồ sơ đủ và đạt hard gate, điểm ≥90 | Chỉ AI_VERIFIED, tiếp theo là claim và duyệt thủ công. |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Rubric Phân loại 6 Mức Bloom Cải tiến

| Mức | Tên (EN / VI) | Quá trình nhận thức thực sự đòi hỏi | Dạng câu hỏi phù hợp trong QBankCTU | Ví dụ sai phổ biến cần tránh |
|---:|---|---|---|---|
| 1 | Remember / Nhớ | Nhận diện hoặc tái hiện định nghĩa, thuật ngữ, công thức nguyên văn từ tài liệu | `TYPE-01..05` | Gán mức 3–4 chỉ vì dùng từ "hãy phân tích" trên câu hỏi thuộc lòng |
| 2 | Understand / Hiểu | Diễn giải lại, phân loại, so sánh khái niệm, nhận ra ví dụ minh họa mới | `TYPE-01..06` | Câu ghép cột chỉ nối tên–khái niệm nhưng bị gán nhầm mức 4 (`ghep_cot.txt` AS-IS) |
| 3 | Apply / Vận dụng | Áp dụng công thức, quy trình, quy tắc vào dữ kiện hoặc tình huống mới | `TYPE-01..07` | Đưa lại nguyên văn ví dụ đã giải sẵn trong giáo trình (chỉ là Remember) |
| 4 | Analyze / Phân tích | Tách thành phần, xác định quan hệ nhân quả, tìm lỗi sai hoặc phân biệt ngoại lệ từ tình huống | `TYPE-01, 02, 06, 07` | Tăng độ khó bằng câu chữ dài dòng mơ hồ thay vì yêu cầu phân tích |
| 5 | Evaluate / Đánh giá | So sánh, phán xét phương án tối ưu theo tập tiêu chí & ràng buộc tường minh | `TYPE-01, 02, 07` | Thiếu tiêu chí đánh giá dẫn đến câu hỏi mang tính chủ quan |
| 6 | Create / Sáng tạo | Tự đề xuất thiết kế/giải pháp/kế hoạch mới | **Không ép trên 7 dạng trắc nghiệm tự động hiện hành** | Ép MCQ chọn 1 thiết kế có sẵn rồi gắn nhãn Create |
