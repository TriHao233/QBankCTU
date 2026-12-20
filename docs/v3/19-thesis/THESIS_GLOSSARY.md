# THESIS GLOSSARY · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# BẢNG THUẬT NGỮ CHUYÊN MÔN (THESIS GLOSSARY)

- **Canonical Document (`CanonicalDocument`):** Biểu diễn tài liệu thống nhất độc lập định dạng đầu vào, bảo toàn cây đề mục (`heading_path`), các khối định kiểu (`ContentBlock`), đoạn nguồn có SHA-256 (`SourceSpan`) và danh sách lỗi trích xuất (`ExtractionIssue`), tuyệt đối không bịa số trang cho DOCX/MD/TXT.
- **Global Knowledge Map:** Bản đồ tri thức toàn tài liệu được xây dựng bằng cách duyệt 100% block hợp lệ nhằm xóa bỏ điểm mù Top-K truy xuất cục bộ.
- **Evidence-First Generation:** Phương pháp sinh câu hỏi buộc neo trước vào các nhãn bằng chứng ngắn `E1..En` do máy chủ ánh xạ sang span thực; từ chối mọi trích dẫn giả thay vì âm thầm thay thế.
- **Blind Solver:** Giai đoạn kiểm định độc lập trong đó Model B chỉ nhận `BlindSolverInput` đã cắt sạch đáp án và giải thích, tự giải và lưu kết quả *trước khi* so khớp với đáp án của Generator.
- **Hard Quality Gate:** Tập điều kiện chặn cứng thực thi ở Backend (Blind Solver đồng thuận, Bằng chứng `SUPPORTED`, 0 lỗi `CRITICAL` `FAIL`/`UNKNOWN`, 0 lỗi `MAJOR` chưa xử lý).
- **Dedup Cluster (`dedup_cluster`):** Nhóm định danh lỗi gốc dùng trong QQAF V1.0 để ngăn trừ điểm hai lần khi một khiếm khuyết duy nhất ảnh hưởng tới nhiều tiêu chí liên quan.
- **Predicted vs. Empirical Difficulty:** Độ khó dự kiến (ước lượng trước khi thi theo 8 yếu tố sư phạm) tách bạch hoàn toàn với độ khó thực nghiệm (`empirical_difficulty`, luôn `NULL` khi chưa có bài làm sinh viên).
- **Fencing Token:** Số nguyên tăng đơn điệu cấp mỗi lần lease job trên `v3_jobs`, giúp từ chối mọi thao tác ghi muộn (split-brain) từ worker đã hết hạn lease.
- **Frozen Exam Snapshot (`ExamSnapshotItem`):** Bản sao sâu bất biến của `approved_version_id` đóng băng tại thời điểm lập đề thi, bảo vệ lịch sử đề trước mọi sửa đổi/đình chỉ câu hỏi về sau.
