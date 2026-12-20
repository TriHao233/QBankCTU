# END TO END BENCHMARK · V3.1

[16_BENCHMARK_AND_EXPERIMENTAL_RESULTS](../review-package/16_BENCHMARK_AND_EXPERIMENTAL_RESULTS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

| Dạng | Lượt | Nháp | LLM_ERROR | Schema | Trùng | Gemma lỗi | Gemma thiếu |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-01 | 8 | 7 | 1 | 0 | 0 | 7 | 0 |
| TYPE-02 | 8 | 5 | 3 | 0 | 0 | 5 | 0 |
| TYPE-03 | 8 | 7 | 1 | 0 | 0 | 6 | 1 |
| TYPE-04 | 8 | 7 | 1 | 0 | 0 | 6 | 1 |
| TYPE-05 | 8 | 4 | 2 | 1 | 1 | 3 | 1 |
| TYPE-06 | 8 | 7 | 1 | 0 | 0 | 7 | 0 |
| TYPE-07 | 8 | 7 | 1 | 0 | 0 | 7 | 0 |
