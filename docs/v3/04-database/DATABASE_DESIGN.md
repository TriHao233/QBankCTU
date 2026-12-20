# DATABASE DESIGN · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Mốc | Alembic | Hàm băm dữ liệu 17 bảng theo ID |
| --- | --- | --- |
| db-accept-after | 0003_qqaf_v11 | c53b3a6a70f83aca9aa7f1f7d21dfd3465dec993808dd8e42a5a1541bb1d18bf |
| db-accept-before | 0003_qqaf_v11 | c53b3a6a70f83aca9aa7f1f7d21dfd3465dec993808dd8e42a5a1541bb1d18bf |
| db-accept-restore | 0002_v3_fencing_exports | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |
| db-after | 0003_qqaf_v11 | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |
| db-before | 0002_v3_fencing_exports | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |
| db-isolated-after | 0003_qqaf_v11 | ad2f4ce3605f80daa0883f1a79dc918d35a64a767fb2962a705c4ad98c2a20b0 |
| db-isolated-before | 0003_qqaf_v11 | ad2f4ce3605f80daa0883f1a79dc918d35a64a767fb2962a705c4ad98c2a20b0 |
| db-release-after | 0003_qqaf_v11 | c050477b6aac36a401913c8b9d8a8870955908914d16ae95dbf69b402f8a3828 |
| db-release-before | 0003_qqaf_v11 | c050477b6aac36a401913c8b9d8a8870955908914d16ae95dbf69b402f8a3828 |
| db-release-recovered | 0003_qqaf_v11 | c050477b6aac36a401913c8b9d8a8870955908914d16ae95dbf69b402f8a3828 |
| db-restore | 0003_qqaf_v11 | 2aa82e94920abbf458eb78d144ae898d4273ada6adf3e92baa3155b0da7321f4 |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thiết kế Cơ sở Dữ liệu Hợp nhất (PostgreSQL 17 + pgvector)

## 1. Chiến lược Hợp nhất Dữ liệu (ADR-002, ADR-003, ADR-004)
- **Nguồn sự thật duy nhất (Source of Truth):** PostgreSQL 17 kèm phần mở rộng `pgvector` (image `pgvector/pgvector:pg17` trong `docker-compose.yml`).
- **Tính kế thừa an toàn (Additive Migrations):** Giữ nguyên hoàn toàn các file migration V2 (`0001..0025`) và bổ sung 4 file migration V3 (`0026..0029`) nằm trong `backend/db/migrations/` và được hợp nhất trong `docs/v3/04-database/DATABASE_SCHEMA.sql`.
- **Tổng số cột V3 đã định nghĩa trong từ điển dữ liệu:** 419 cột (`docs/v3/04-database/DATA_DICTIONARY.csv`).
- **Bảo vệ dữ liệu legacy:** Không xóa dữ liệu MongoDB/ChromaDB hiện có trước khi thực hiện đầy đủ quy trình backup, kiểm tra checksum, đối soát số lượng bản ghi và xác nhận của chủ dự án (`MIGRATION_MASTER_PLAN.md`).
