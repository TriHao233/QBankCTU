# DATABASE MIGRATION PLAN · V3.1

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
# QBankCTU V3 — Kế hoạch Di chuyển Cơ sở Dữ liệu An toàn (Migration Plan)

Xem chi tiết tại `docs/v3/16-migration/MIGRATION_MASTER_PLAN.md` và `ROLLBACK_PLAN.md`. Tóm tắt 5 cổng an toàn bắt buộc trước khi tắt MongoDB/ChromaDB legacy:
1. Sao lưu đầy đủ (`pg_dump`, `mongodump`, snapshot volume ChromaDB) và xác minh khôi phục thử trên môi trường staging.
2. Áp dụng 4 file SQL additive `0026..0029` trên PostgreSQL 17 (`pgvector/pgvector:pg17`).
3. Đối soát 100% số lượng bản ghi, checksum SHA-256, lịch sử phiên bản câu hỏi, chuỗi nguồn `source_spans` và phân quyền `subject_members`.
4. Re-embed vector `BAAI/bge-m3` (1024 chiều) trực tiếp vào `v3_chunk_embeddings` (HNSW) để đảm bảo chuẩn hóa nhất quán.
5. Chuyển đổi feature flags `*_store=postgres` và chỉ decommission legacy sau khi có xác nhận chính thức của chủ dự án.
