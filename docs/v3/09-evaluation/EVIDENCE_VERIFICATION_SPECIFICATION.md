# EVIDENCE VERIFICATION SPECIFICATION · V3.1

[12_QQAF_COMPLETE_SPECIFICATION](../review-package/12_QQAF_COMPLETE_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Ca | Kỳ vọng |
| --- | --- |
| 99 điểm và có CRITICAL hoặc MAJOR | Chặn AI_VERIFIED, không lấy trung bình bù. |
| Thiếu một MINOR áp dụng, UNKNOWN, trống bằng chứng, sai cặp verdict–score | Không phát hành điểm hợp lệ. Báo thiếu hoặc lỗi theo giai đoạn. |
| NOT_APPLICABLE do backend xác định | Loại khỏi mẫu số. Không tin N/A do LLM tự tuyên bố. |
| Phiên bản cũ, nguồn bị thu hồi, khác rubric_hash | Chặn dùng kết quả cũ, cần kiểm định lại. |
| Hồ sơ đủ và đạt hard gate, điểm ≥90 | Chỉ AI_VERIFIED, tiếp theo là claim và duyệt thủ công. |
