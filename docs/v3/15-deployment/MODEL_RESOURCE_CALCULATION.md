# MODEL RESOURCE CALCULATION · V3.1

[19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION](../review-package/19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Hoạt động | Lệnh hoặc bằng chứng |
| --- | --- |
| Kiểm tra cấu hình | docker compose config -q |
| Sao lưu | pg_dump -Fc trước migration, kiểm tra SHA-256, phục hồi DB riêng bằng pg_restore --exit-on-error. |
| Dựng demo | docker compose build backend auth frontend và docker compose up -d --force-recreate. Chỉ chạy sau khi định danh đúng DB demo và backup. |
| Kiểm tra | docker compose ps -a, GET /health/ready tại backend, inventory_v31.py after, snapshot_v31.py after qbankctu. |
| Khôi phục | Giữ bản dump và bản sao CAS. So sánh hash trên bản phục hồi. Không chạy downgrade ghi đè hay xóa volume. |
| Production | Chưa triển khai. Phải có hạ tầng, IdP trường, TLS, backup, kiểm soát tải và phê duyệt. |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Tính toán Ngân sách Bộ nhớ Mô hình (VRAM / RAM Budget)

- **Công thức ước lượng VRAM LLM (Q4_K_M @ `num_ctx=4096`):**
  - Trọng số lượng tử 4-bit (~0.62 GB / 1B tham số): mô hình 4B chiếm ~2.5–2.8 GB.
  - KV-Cache ở `num_ctx=4096` (FP16/Q8): ~0.35–0.55 GB.
  - CUDA runtime & activation overhead: ~0.4–0.5 GB.
  - **Tổng 1 mô hình 4B đang nạp:** ~3.3–3.8 GB VRAM <= 6,144 MiB (biên an toàn ~2.3 GB).
  - **Nếu nạp đồng thời cả Model A + Model B:** ~7.0+ GB -> **TRÀN VRAM / OOM** -> Chứng minh bắt buộc phải dùng `SequentialStageGPUScheduler` (`keep_alive=0`).
- **Ngân sách CPU RAM cho Embedding (`BAAI/bge-m3`):** Đã đo trực tiếp đỉnh Python heap `304.04 MB` (kèm trọng số PyTorch map bộ nhớ ~2.3 GB system RAM trên tổng 15.8 GB khả dụng, **0 MB VRAM**).
