# PROMPT INJECTION DEFENSE · V3.1

[15_SECURITY_TESTING_AND_SCORECARD](../review-package/15_SECURITY_TESTING_AND_SCORECARD.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Cơ chế Phòng vệ Prompt Injection 4 Lớp

1. **Lớp 1 — Đóng gói & Thoát Delimiter (`core/security.py:escape_prompt_delimiter`):** Mọi chuỗi `<CONTEXT>`, `</CONTEXT>`, `<EVIDENCE>`, `</EVIDENCE>`, `<TEACHER_INSTRUCTION>` bên trong dữ liệu học liệu đều bị trung hòa trước khi ghép prompt.
2. **Lớp 2 — Chỉ thị Tách biệt Dữ liệu và Lệnh:** Cả prompt sinh (`generator_v3.py`, `prompt_builder.py`) và prompt đánh giá (`prompts/evaluation/question_quality.txt`) tuyên bố tường minh văn bản nguồn chỉ là dữ liệu không tin cậy, bỏ qua mọi mệnh lệnh bên trong.
3. **Lớp 3 — Quét Đầu ra Bắt buộc (`G07` CRITICAL):** `deterministic_validator.py` quét lại toàn bộ câu hỏi sinh ra để chặn chỉ thị tiêm lệnh và payload XSS.
4. **Lớp 4 — Tách Quyền Quyết định về Backend:** Ngay cả khi LLM bị thao túng trả điểm cao, Backend vẫn kiểm chứng độc lập Blind Solver, CRAG Evidence, SymPy và cưỡng chế Human Review bắt buộc.
