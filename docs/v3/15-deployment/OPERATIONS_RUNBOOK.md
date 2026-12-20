# OPERATIONS RUNBOOK · V3.1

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
# QBankCTU V3 — Sổ tay Vận hành Sự cố (Operations Runbook)

- **Sự cố 1 — Job bị kẹt `RUNNING` do Worker sập:** Cơ chế lease timeout trên `v3_jobs` tự động cho phép worker khỏe mạnh thu hồi job với `fencing_token + 1`; kiểm tra các job `DEAD_LETTER` qua Admin Jobs dashboard để xử lý nguyên nhân gốc.
- **Sự cố 2 — Ollama báo OOM trên RTX 3060 6GB:** Kiểm tra `EMBEDDING_DEVICE=cpu`, `V3_GPU_SEQUENTIAL_UNLOAD=true`, hạ `num_ctx` về `4096` và gọi `POST /api/generate {"model":"...","keep_alive":0}` để giải phóng VRAM.
- **Sự cố 3 — Lỗi thu hồi học liệu nguồn:** Quản trị viên hoặc Trưởng học phần gọi `revoke_source_document_version()` để đình chỉ ngay toàn bộ câu hỏi `ACTIVE` liên quan sang `SUSPENDED` và kiểm tra danh sách đề thi đang mở.
- **Sự cố 4 — Cảnh báo `OUTBOX_EVENTS DEAD_LETTER`:** Rà soát sự kiện thất bại >= 5 lần (`core/outbox.py`) và chạy replay sau khi khắc phục dịch vụ đích.
