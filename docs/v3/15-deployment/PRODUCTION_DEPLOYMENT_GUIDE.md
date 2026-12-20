# PRODUCTION DEPLOYMENT GUIDE · V3.1

[19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION](../review-package/19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Hoạt động | Lệnh hoặc bằng chứng |
| --- | --- |
| Kiểm tra cấu hình | docker compose config -q |
| Sao lưu | pg_dump -Fc trước migration, kiểm tra SHA-256, phục hồi DB riêng bằng pg_restore --exit-on-error. |
| Dựng demo | docker compose build backend auth frontend và docker compose up -d --force-recreate. Chỉ chạy sau khi định danh đúng DB demo và backup. |
| Kiểm tra | docker compose ps -a, GET /health/ready tại backend, inventory_v31.py after, snapshot_v31.py after qbankctu. |
| Khôi phục | Giữ bản dump và bản sao CAS. So sánh hash trên bản phục hồi. Không chạy downgrade ghi đè hay xóa volume. |
| Production | Chưa triển khai. Phải có hạ tầng, IdP trường, TLS, backup, kiểm soát tải và phê duyệt. |
