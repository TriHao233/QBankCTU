# SECURITY RISK REGISTER · V3.1

[15_SECURITY_TESTING_AND_SCORECARD](../review-package/15_SECURITY_TESTING_AND_SCORECARD.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Sổ đăng ký Rủi ro Bảo mật (Security Risk Register)

| Risk ID | Mô tả rủi ro | Mức độ AS-IS | Biện pháp đã triển khai V3 | Mức độ tồn dư V3 | Hành động tiếp theo (Production) |
|---|---|---|---|---|---|
| `RSK-01` | SSRF & đọc biến môi trường trái phép (`SEC-01/02`) | Critical | Whitelist `MOODLE_TOKEN_*` + DNS/IP private blocklist | Low | Bổ sung egress firewall ở mức mạng Docker/VLAN |
| `RSK-02` | Horizontal IDOR tài liệu & câu hỏi (`SEC-04`) | High | Kiểm tra `subject_members` + `RetrievalScope` backend | Low | Thêm integration test trên PostgreSQL RLS khi chạy live PG |
| `RSK-03` | Prompt Injection thao túng điểm đánh giá (`SEC-06`) | High | Delimiter escape + `G07` scan + Backend-only Hard Gate | Low–Medium | Bổ sung red-team corpus tiếng Việt khi có live Ollama |
| `RSK-04` | Stored XSS qua xuất Moodle XML (`SEC-09`) | High | `sanitize_moodle_html()` + kiểm thử hồi quy | Low | Rà soát định kỳ danh sách allowlist HTML theo chuẩn Moodle mới |
| `RSK-05` | Chưa kiểm thử DAST & quản lý bí mật KMS trên Production | Medium | Đã tách `.env` khỏi repo, mount `:ro` | Medium | Triển khai TLS 1.3, Secrets Manager/Vault & kiểm thử DAST trước khi vận hành thật |
