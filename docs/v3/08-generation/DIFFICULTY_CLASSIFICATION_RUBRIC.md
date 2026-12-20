# DIFFICULTY CLASSIFICATION RUBRIC · V3.1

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
# QBankCTU V3 — Rubric Phân loại Độ khó Dự kiến & Tách bạch Độ khó Thực nghiệm (Section 14)

## 1. Tách bạch Bắt buộc
- **Predicted Difficulty (`EASY`, `MEDIUM`, `HARD`):** Ước lượng chuyên môn trước khi thi dựa trên 8 yếu tố: độ phức tạp tri thức, số bước suy luận, số khái niệm kết hợp, kiến thức tiên quyết, mức độ trừu tượng, độ phức tạp tính toán, độ gần gũi/hấp dẫn của phương án nhiễu và mức độ quen thuộc với đối tượng sinh viên mục tiêu.
- **Empirical Difficulty (`empirical_difficulty`):** Chỉ số thực tế ($p$-value cổ điển hoặc tham số $b$ trong IRT) tính từ dữ liệu bài làm sinh viên. Khi chưa có dữ liệu bài làm, **`empirical_difficulty = NULL` bắt buộc** (cưỡng chế cứng tại `G04` và `generator_v3.py`).

## 2. Nguyên tắc Không Đồng nhất & Không Tạo Độ khó Giả tạo
- Không đồng nhất Bloom với độ khó (một câu Remember về chi tiết ít gặp có thể `HARD`; một câu Apply quy trình quen thuộc có thể `EASY`).
- **Cấm** tạo độ khó bằng câu chữ mơ hồ, phủ định kép, thiếu dữ kiện, bẫy ngôn từ hoặc kiến thức ngoài tài liệu nguồn (được kiểm soát qua `quy_dinh_do_kho.txt` đã nối trực tiếp vào `PromptBuilder.build_chat()`).
