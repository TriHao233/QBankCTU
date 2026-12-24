# NCKH.zip — kiểm tra cấu trúc hiện hành

Inventory chỉ đọc; không xóa/migrate dữ liệu; .env không đọc nội dung. 21,986 file, 775,951,470 bytes uncompressed; ZIP 524,500,070 bytes. Số lượng tính file entry, không tính thư mục.

| Path | Files | MiB uncompressed | Xử lý |
|---|---:|---:|---|
| `.git` | 3,800 | 263.43 | Bảo toàn lịch sử; không xóa. |
| `docs` | 1,794 | 192.80 | Phân active docs và historical evidence, giữ hashes. |
| `frontend` | 14,052 | 172.20 | Source giữ; node_modules/dist có thể regenerate nếu xác minh. |
| `.phase0-backups` | 20 | 67.51 | Bảo toàn backup, verify restore trước retention. |
| `backend` | 228 | 30.75 | Giữ source/tests/migrations/data; cache có thể regenerate. |
| `.tools` | 1,949 | 10.84 | Kiểm tra tool dependency/lock/license trước cleanup. |
| `scripts` | 88 | 2.01 | Phân active benchmark/maintenance và lịch sử; giữ proof scripts. |
| `.agents` | 15 | 0.23 | Cập nhật active skills; archive staged legacy. |
| `(root files)` | 9 | 0.19 | Update README/AGENTS/manifest, bảo vệ .env. |
| `auth_service` | 3 | 0.03 | Giữ OIDC service. |
| `.ruff_cache` | 22 | 0.01 | Regenerable nếu không chứa proof. |
| `.pytest_cache` | 5 | 0.01 | Regenerable nếu không chứa proof. |
| `.github` | 1 | 0.00 | Giữ và cập nhật CI theo V1. |

## Findings
- `frontend/node_modules`: 13,946 file entries; `frontend/dist`: 17 file entries. Không nên đóng gói cùng source. Rebuild với lockfile; chỉ xóa trong V1 workspace nếu không tracked/không bị runtime phụ thuộc.
- `backend/v3_platform` đang là runtime module, `frontend/src/v3` đang là code thực tế. Không được xóa/rename như tài liệu obsolete. `backend/v3_alembic/versions/0001...0004` là migration lineage, giữ IDs và schema compatibility. API hiện `/api/v3`, không tự replace.
- `AGENTS.md` còn mô tả Mongo/Firebase, `backend/api`, `backend/workers` và JS legacy; cần đối chiếu runtime hiện tại và viết lại.
- `docs/v3/staged-review` 932 file, `docs/v3/14-benchmark` 243 file; cần giữ nguyên historical closure/digests và reference relative paths. Không coi hồ sơ FAIL là rác. Các nhóm docs/v3 khác cần phân loại current/superseded/evidence.
- `backend/data/artifact_blobs`, `backend/data/uploads`, `backend/data/metadata`, `backend/data/inputs/golden-corpus`, `backend/data/chroma_data` tồn tại. Chroma legacy có thể không chạy runtime chính nhưng chưa xác minh không còn dữ liệu cần phục hồi; archive/backup, không delete.
- `.env` xuất hiện trong ZIP, có khả năng chứa secrets. Không đưa vào source delivery; tạo `.env.example` từ schema/config không copy giá trị thật, kiểm tra ignore, nếu đã chia sẻ secrets thật thì rotate. Không log secrets.
- `.phase0-backups` và `.git` có dung lượng lớn nhưng không phải cache rác. Giữ lịch sử/sao lưu; chỉ owner-approved retention sau restore.
- Không có Docker hoặc NVIDIA executable trong sandbox này; không thể xác nhận Windows live runtime, PostgreSQL volumes, owner trust, hiệu chuẩn model. Actual V1 attempts 0.
