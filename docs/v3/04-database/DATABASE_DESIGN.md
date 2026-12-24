# DATABASE DESIGN · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Mốc | Alembic | Số bảng | SHA-256 |
| --- | --- | --- | --- |
| db-after | 0004_evaluation_batches | 35 | 079828cbcd1c9ff6809a762bf06c78a8a88a82da34a0e9a076d2241773adaa23 |
| db-before | 0003_qqaf_v11 | 34 | f025e7c7515ea21f15e737d72972f17bb9fd4d46e92c98542cdfefcdc99bb106 |
| db-final-demo | 0004_evaluation_batches | 35 | 079828cbcd1c9ff6809a762bf06c78a8a88a82da34a0e9a076d2241773adaa23 |
| db-isolated-resumed | 0003_qqaf_v11 | 34 | f025e7c7515ea21f15e737d72972f17bb9fd4d46e92c98542cdfefcdc99bb106 |
| db-restart-after | 0004_evaluation_batches | 35 | 5dd926ec5b2e8b7cc2e636539435bc0656d97f7b0af281f7f07c5c53ba29e97e |
| db-restart-before | 0004_evaluation_batches | 35 | 5dd926ec5b2e8b7cc2e636539435bc0656d97f7b0af281f7f07c5c53ba29e97e |
| db-restore | 0003_qqaf_v11 | 34 | f025e7c7515ea21f15e737d72972f17bb9fd4d46e92c98542cdfefcdc99bb106 |
| db-resumed | 0003_qqaf_v11 | 34 | f025e7c7515ea21f15e737d72972f17bb9fd4d46e92c98542cdfefcdc99bb106 |
| db-ui-after | 0004_evaluation_batches | 35 | 05e9f8efe398964b45ec5cc6bb738fed2033a0bbc31937abbc80113c758686dc |
| db-ui-before | 0004_evaluation_batches | 35 | 05e9f8efe398964b45ec5cc6bb738fed2033a0bbc31937abbc80113c758686dc |
| db-ui-restore | 0003_qqaf_v11 | 34 | f025e7c7515ea21f15e737d72972f17bb9fd4d46e92c98542cdfefcdc99bb106 |


~~~~json
{
  "restored": true,
  "common": 34,
  "differences": [],
  "new": {
    "evaluation_batches": 0
  },
  "migrated": "0004_evaluation_batches",
  "preserved": true,
  "restart": true,
  "count": 35,
  "cas": true,
  "blobs": 10,
  "cas_restart": true,
  "test_blobs": 15,
  "ui_restart": true,
  "ui_count": 35,
  "ui_cas": true,
  "ui_blobs": 10
}
~~~~



---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thiết kế Cơ sở Dữ liệu Hợp nhất (PostgreSQL 17 + pgvector)

## 1. Chiến lược Hợp nhất Dữ liệu (ADR-002, ADR-003, ADR-004)
- **Nguồn sự thật duy nhất (Source of Truth):** PostgreSQL 17 kèm phần mở rộng `pgvector` (image `pgvector/pgvector:pg17` trong `docker-compose.yml`).
- **Tính kế thừa an toàn (Additive Migrations):** Giữ nguyên hoàn toàn các file migration V2 (`0001..0025`) và bổ sung 4 file migration V3 (`0026..0029`) nằm trong `backend/db/migrations/` và được hợp nhất trong `docs/v3/04-database/DATABASE_SCHEMA.sql`.
- **Tổng số cột V3 đã định nghĩa trong từ điển dữ liệu:** 419 cột (`docs/v3/04-database/DATA_DICTIONARY.csv`).
- **Bảo vệ dữ liệu legacy:** Không xóa dữ liệu MongoDB/ChromaDB hiện có trước khi thực hiện đầy đủ quy trình backup, kiểm tra checksum, đối soát số lượng bản ghi và xác nhận của chủ dự án (`MIGRATION_MASTER_PLAN.md`).
