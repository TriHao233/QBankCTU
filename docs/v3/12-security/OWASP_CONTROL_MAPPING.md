# OWASP CONTROL MAPPING · V3.1

[15_SECURITY_TESTING_AND_SCORECARD](../review-package/15_SECURITY_TESTING_AND_SCORECARD.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Ánh xạ Kiểm soát OWASP Top 10 / API Top 10 / LLM Top 10 [S27]

| Mã OWASP | Hạng mục rủi ro | Kiểm soát cụ thể trong QBankCTU V3 | Trạng thái |
|---|---|---|---|
| **API1:2023** | Broken Object Level Authorization (IDOR) | Kiểm tra ownership + `subject_members` trên Documents, Questions, Exams, RetrievalScope | `VERIFIED` |
| **API2:2023** | Broken Authentication | Firebase `check_revoked=True`, logout revoke, demo auth hardened, rate limit `/register` | `VERIFIED` |
| **API4:2023** | Unrestricted Resource Consumption | Magic-bytes + ZIP-bomb guard, 50MB proxy limit, `Semaphore(2)` PDF, CRAG max 2 loops, Refinement max 2 rounds | `VERIFIED` |
| **A03:2021** | Injection (NoSQL Regex / Path Traversal) | `escape_mongo_regex()`, `_safe_local_asset_sha256()` chặn `../`, SQL parameterized `psycopg` | `VERIFIED` |
| **A10:2021** | Server-Side Request Forgery (SSRF) | `validate_outbound_url()` trên Moodle Target & AI Health Check | `VERIFIED` |
| **LLM01:2025** | Prompt Injection | `escape_prompt_delimiter()` + tách System/Data + quét `G07` + Backend-only state transition | `VERIFIED` |
| **LLM05:2025** | Improper Output Handling | Pydantic discriminated-union validation + `sanitize_moodle_html()` chống XSS | `VERIFIED` |
| **LLM06:2025** | Excessive Agency | LLM không được gọi tool sửa DB, không tự duyệt `COMPLETE`, không tự ghi đè đáp án Generator | `VERIFIED` |
| **LLM09:2025** | Misinformation / Hallucination | Evidence-First handles `E1..En`, cấm silent citation swap, Dual-LLM Blind Solver + CRAG + SymPy | `VERIFIED` |
