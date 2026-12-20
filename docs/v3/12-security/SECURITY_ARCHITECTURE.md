# SECURITY ARCHITECTURE · V3.1

[15_SECURITY_TESTING_AND_SCORECARD](../review-package/15_SECURITY_TESTING_AND_SCORECARD.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Kiến trúc Bảo mật & Phòng vệ Theo Chiều Sâu (Section 26)

Xem sơ đồ `D08` (`docs/v3/18-diagrams/svg/D08.svg`). Toàn bộ 12 lỗ hổng từ báo cáo AS-IS (`docs/system-audit/10_SECURITY_AND_PRIVACY_AUDIT.md`, điểm AS-IS 2.8/10) đã được vá ở Phase 0 và kiểm thử tự động trong `backend/tests/test_phase0_security_and_workflow.py` (13/13 test PASS):
1. **Biên mạng & Hạ tầng:** Khóa Mongo (`127.0.0.1:27018`) và Chroma (`127.0.0.1:8001`, `ALLOW_RESET=FALSE`); mount `.env:ro`; Nginx chuyển tiếp `X-Forwarded-For/Proto` và tắt buffering SSE.
2. **Xác thực & Phiên:** Firebase Admin `check_revoked=True`, thu hồi refresh token khi logout, xóa secret mặc định dự đoán được ở demo auth (bắt buộc >=16 ký tự ở prod hoặc bí mật ngẫu nhiên tạm thời ở dev), dùng `hmac.compare_digest`, rate-limit `/register` `5/minute`.
3. **Phân quyền & Chống IDOR (`SEC-04`):** Kiểm tra `subject_members` cho mọi tài nguyên `shared_scope="SUBJECT"`; chặn Admin tham gia quy trình duyệt; cưỡng chế SoD.
4. **Kiểm tra Đầu vào & Tệp (`SEC-01, 02, 10, 11`):** Chống SSRF IP nội bộ/metadata `169.254.169.254`, whitelist `MOODLE_TOKEN_*`, thoát regex Mongo bằng `re.escape()`, xác thực magic-bytes & chống ZIP-bomb (tỷ lệ nén & kích thước giải nén).
5. **An toàn AI & Đầu ra (`SEC-06, 09, 12`):** Thoát delimiter `<CONTEXT>`/`<EVIDENCE>`/`<TEACHER_INSTRUCTION>`, quét prompt injection & XSS (`G07`), lọc HTML Moodle XML qua `sanitize_moodle_html()`, chặn rò rỉ `str(exc)` ở HTTP 500.
