# DOCUMENT SECURITY · V3.1

[15_SECURITY_TESTING_AND_SCORECARD](../review-package/15_SECURITY_TESTING_AND_SCORECARD.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Bảo mật Xử lý Tài liệu Học liệu

- **Xác thực chữ ký tệp (`validate_upload_magic_bytes`):** Kiểm tra header `%PDF-`, chữ ký ZIP + `[Content_Types].xml` cho DOCX, OLE2 `D0 CF 11 E0` cho DOC, từ chối tệp nhị phân giả mạo `.txt`/`.md`.
- **Chống ZIP-Bomb cho DOCX:** Kiểm tra tổng kích thước sau giải nén và tỷ lệ nén trên từng entry trước khi cho `python-docx` phân tích.
- **Chống Path Traversal Markdown (`_safe_local_asset_sha256`):** Chỉ cho phép đọc ảnh cục bộ nằm chặt bên trong thư mục tài liệu (`resolved_target.is_relative_to(resolved_base)`), chặn `../secret.txt`.
- **Cách ly quyền truy cập RAG:** `RetrievalScope` khóa chặt `allowed_document_version_ids` và `subject_id` ở tầng lọc trước khi tính Dense/BM25.
- **Bảo vệ bí mật triển khai:** Tuyệt đối không đọc, log hay đóng gói `.env`, `firebase-service-account.json` hoặc học liệu mật của trường vào bộ xuất tài liệu.
