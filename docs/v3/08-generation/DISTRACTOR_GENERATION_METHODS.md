# DISTRACTOR GENERATION METHODS · V3.1

[03_BUSINESS_SPECIFICATION](../review-package/03_BUSINESS_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Chủ thể | Trách nhiệm |
| --- | --- |
| Administration | Org, chương trình, học phần và giám sát. Quyền quản trị không thay vai trò giảng viên. |
| Giảng viên | Truy cập trong phạm vi học phần. Sửa và kiểm định lại yêu cầu tác giả hoặc phụ trách. Phê duyệt cần claim và checklist. |
| Worker | Chạy với job có chủ thể và phạm vi, kiểm tra fencing_token và hạn thuê khi ghi. |
| AI | Sinh đề xuất, tìm bằng chứng và chấm. Không được chuyển sang COMPLETE. |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Phương pháp Sinh và Kiểm định Phương án Nhiễu (Distractors)

Theo Haladyna et al. (2002) [S01], NBME (2020) [S02] và Kurdi et al. (2020) [S15], phương án nhiễu phải mang tính chẩn đoán sư phạm thay vì gây nhiễu tùy tiện:
1. **Nguồn nhiễu hợp lệ:** Nhầm lẫn giữa hai khái niệm cùng phạm trù có trong tài liệu; đảo ngược điều kiện/chiều quan hệ nhân quả; lỗi sai một bước trong phép tính (kiểm chứng bằng SymPy); bỏ sót điều kiện biên/ngoại lệ.
2. **Yêu cầu bắt buộc:** Mọi lựa chọn có `option_rationale` giải thích cụ thể vì sao sai/đúng (`D08`); độ dài cân bằng (`D09`); cấm AOTA/NOTA (`D05`) và Type-K (`D06`); cấm lặp nội dung (`G03`).
3. **Sửa lỗi có mục tiêu:** Khi chỉ nhiễu bị lỗi (VD: vi phạm `D05`), Refinement Engine chỉ định đúng `REGENERATE_DISTRACTOR` thay vì xóa và sinh lại cả câu hỏi.
