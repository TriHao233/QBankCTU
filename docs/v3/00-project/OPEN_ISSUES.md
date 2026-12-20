# OPEN ISSUES · V3.1

[02_IMPLEMENTATION_STATUS](../review-package/02_IMPLEMENTATION_STATUS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| ID | Rủi ro và sửa đổi | Bằng chứng | Còn thiếu |
| --- | --- | --- | --- |
| P1 | Khóa học phần trước gỡ hoặc hạ vai trò phụ trách, kiểm tra active TEACHER. Form chương trình, PLO, CLO, phân công. | AdminAuditPage, CurriculumPanel, pytest competing_admin | Phạm vi thử ở một đơn vị, chưa có liên thông danh tính trường. |
| P0-A | Sai severity, thiếu Minor, sai thang, UNKNOWN. Catalog 1.1, kiểm tra tính đủ trước khi chấm. | phase_a, 20 | Chưa xác nhận giá trị sư phạm. |
| P0-A | Lộ key và dẫn sai nguồn. Tách DTO, lưu blind trước đối chiếu, bắt buộc câu trích có span. | P0A, live-db | Có ca mô hình thiếu hoặc sai trích dẫn. |
| P0-B | Worker hết lease. Đồng hồ DB, khóa bản ghi, fencing trước commit, hủy khi mất heartbeat. | QF01–08, expiry | Chưa thử HA đa máy. |
| P0-C | Mất điểm khi đổi dạng. Chặn tương tác không tương đương, kiểm tra tập đáp án, tách mã đề. | P0C, browser | Chưa import LMS thật. |
| P1 | Cách ly trang quét, tải bản gốc, xác minh và lưu bản mới. | mixed, ocr-log | Đã so sánh PaddleOCR trên mẫu nhân tạo. Cần tập thực nhiều môn. |
| P1 | Tái sử dụng token, quyền, replay sự kiện, lịch sử sau revision. | protocol, revision, recheck | Chưa có IdP trường và pentest. |
| P1 | Sai ngôn ngữ và trùng câu. Chặn sai ngôn ngữ rõ ràng, tách chuỗi trong ngoặc kép. | phase6, dedup | Heuristic không bảo đảm văn phong, FP và FN vẫn cao. |
| P1 | Sinh, chấm và sửa bảy dạng. | cohort, gemma3, llama, live-db | Chưa có chuỗi hoàn chỉnh đến ngân hàng cho từng dạng. |
