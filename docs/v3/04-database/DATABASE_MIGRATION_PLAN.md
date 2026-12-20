# DATABASE MIGRATION PLAN · V3.1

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
# QBankCTU V3 — Kế hoạch Di chuyển Cơ sở Dữ liệu An toàn (Migration Plan)

Xem chi tiết tại `docs/v3/16-migration/MIGRATION_MASTER_PLAN.md` và `ROLLBACK_PLAN.md`. Tóm tắt 5 cổng an toàn bắt buộc trước khi tắt MongoDB/ChromaDB legacy:
1. Sao lưu đầy đủ (`pg_dump`, `mongodump`, snapshot volume ChromaDB) và xác minh khôi phục thử trên môi trường staging.
2. Áp dụng 4 file SQL additive `0026..0029` trên PostgreSQL 17 (`pgvector/pgvector:pg17`).
3. Đối soát 100% số lượng bản ghi, checksum SHA-256, lịch sử phiên bản câu hỏi, chuỗi nguồn `source_spans` và phân quyền `subject_members`.
4. Re-embed vector `BAAI/bge-m3` (1024 chiều) trực tiếp vào `v3_chunk_embeddings` (HNSW) để đảm bảo chuẩn hóa nhất quán.
5. Chuyển đổi feature flags `*_store=postgres` và chỉ decommission legacy sau khi có xác nhận chính thức của chủ dự án.
