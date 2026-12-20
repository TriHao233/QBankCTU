# HARDWARE RECOMMENDATION · V3.1

[16_BENCHMARK_AND_EXPERIMENTAL_RESULTS](../review-package/16_BENCHMARK_AND_EXPERIMENTAL_RESULTS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Cohort mới có 4 vòng × 2 ngôn ngữ × 7 dạng. Lấy nháp hợp lệ đầu tiên của từng ô theo thứ tự sinh, không chọn theo điểm. Cả hai model dùng cùng 14 nháp. Tất cả 44 nháp được Gemma kiểm định. 10 LLM_ERROR gồm các lần gián đoạn hoặc timeout. Không gán nguyên nhân OOM khi thiếu log. Những lượt không có đầu ra vẫn nằm trong mẫu số. Bộ cũ thiếu dữ liệu không được suy diễn thành mẫu mới.

CI tỷ lệ tạo nháp là 44/56 (78.6%, Wilson 95% 66.2%–87.3%). Hồ sơ Gemma đầy đủ 0/44 (0.0%, Wilson 95% 0.0%–8.0%). p95 thời gian sinh ghi nhận 37644.58 ms. TTFT là ước lượng theo load và prompt. Các lần dùng lại cùng tài liệu có tương quan, CI chỉ mang tính mô tả. Số câu AI_VERIFIED trên giờ quan sát bằng 0. Chưa thể đo FAR, FRR, độ chính xác và hiệu quả cải thiện với chuyên gia.

Bộ nhớ lấy mẫu trên host từ 2026-12-18T03:22:03.2543824Z tới 2026-12-18T09:18:16.3051747Z, có khoảng gián đoạn. Đỉnh ghi nhận 15.41 GiB host và 7.54 GiB WSL, VRAM 5116 MiB. Không có bộ đo liên tục cho mọi lượt. Không ép hai model cùng cư trú khi tổng nhu cầu vượt mức an toàn. Chưa đủ dữ liệu để chứng nhận SLO dài hạn.

Dedup calibration 36 cặp, hybrid đạt recall 12/18 và gộp nhầm 2/18 với cấu hình benchmark. Thử thách tách biệt 12 cặp dùng runtime 0,88 cho cosine và RapidFuzz 90. TP=3, FP=3, FN=3, TN=3. Precision và recall đều 50%. Lỗi với phủ định, thay thao tác và thay mục tiêu. Chưa có cơ sở thay ngưỡng trên chính tập kiểm tra.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Khuyến nghị Phần cứng (Demo vs. Pilot Khoa vs. Production Toàn trường)

| Quy mô | CPU | RAM | GPU / VRAM | Lưu trữ | Mô hình khuyến nghị |
|---|---|---|---|---|---|
| **Demo Cá nhân / Bảo vệ (Đã xác minh)** | i7-12700H (14C/20T) | 16 GB | 1× RTX 3060 6GB | SSD 100 GB trống | `Qwen3.5-4B` <-> `Gemma-3-4B-IT` tuần tự + `BGE-M3` CPU |
| **Pilot Cấp Khoa (50–100 GV)** | 16–24 cores | 64 GB | 1× RTX 4090 / L4 24GB | NVMe 1 TB RAID | Generator 14B <-> Evaluator 12B–14B chéo họ + Docling GPU |
| **Production Toàn Trường ĐHCT** | 32–64 cores (tách node) | 128 GB+ | 2× L40S / A100 (48–80 GB/card) | NVMe + S3 Backup | vLLM song song Generator 32B + Evaluator 27B–32B chéo họ |
