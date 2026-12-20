# ACTOR PERMISSION MATRIX · V3.1

[03_BUSINESS_SPECIFICATION](../review-package/03_BUSINESS_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Chủ thể | Trách nhiệm |
| --- | --- |
| Administration | Org, chương trình, học phần và giám sát. Quyền quản trị không thay vai trò giảng viên. |
| Giảng viên | Truy cập trong phạm vi học phần. Sửa và kiểm định lại yêu cầu tác giả hoặc phụ trách. Phê duyệt cần claim và checklist. |
| Worker | Chạy với job có chủ thể và phạm vi, kiểm tra fencing_token và hạn thuê khi ghi. |
| AI | Sinh đề xuất, tìm bằng chứng và chấm. Không được chuyển sang COMPLETE. |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Ma trận Tác nhân và Phân quyền (Actor Permission Matrix)

> **Nguyên tắc cốt lõi:** Mọi quy tắc phân quyền được cưỡng chế tại Backend (`backend/core/dependencies.py`, `backend/modules/questions/state_machine_v3.py`, `backend/modules/documents/service.py`); frontend (`frontend/src/auth/permissions.js`) chỉ đóng vai trò trải nghiệm người dùng.

| Nghiệp vụ / Tài nguyên | Teacher (`THAM_GIA`) | Teacher (`PHU_TRACH` — Trưởng học phần) | Admin | Ghi chú kiểm soát (Backend Guard) |
|---|---|---|---|---|
| Tải lên & xem học liệu của mình | Cho phép | Cho phép | Xem đọc toàn bộ (`require_document_reader`) | Chia sẻ `SUBJECT` kiểm tra `subject_members` (`SEC-04`) |
| Hiệu chỉnh OCR / Extraction Issue | Cho phép (tài liệu sở hữu) | Cho phép (tài liệu học phần) | Không | Sinh `document_version` mới bất biến |
| Lập Blueprint & Sinh câu hỏi AI | Cho phép (học phần `HOAT_DONG`) | Cho phép (học phần `HOAT_DONG`) | **CẤM** | Admin không sinh câu hỏi |
| Xem báo cáo QQAF 71 tiêu chí | Cho phép (câu thuộc học phần) | Cho phép (học phần phụ trách) | Xem đọc giám sát | Lưu rõ model, prompt, rubric version |
| Nhận duyệt & Phê duyệt Human Review | Chỉ khi thỏa SoD Policy (không phải tác giả, trừ ngoại lệ 1 giảng viên duy nhất) | Cho phép (không phải tác giả theo mặc định SoD) | **TUYỆT ĐỐI CẤM** | `ReviewAuthorizationError` + 7 checklist bắt buộc |
| Đình chỉ câu hỏi lỗi (`SUSPENDED`) | Đề xuất / báo lỗi | Cho phép (học phần phụ trách) | Thu hồi theo `document_version` | Tách `bank_availability` khỏi `lifecycle_status` |
| Lập ma trận đề, trộn mã đề & Xuất đề | Cho phép (kho `COMPLETE`+`ACTIVE` thuộc học phần) | Cho phép (kho `COMPLETE`+`ACTIVE` thuộc học phần) | Xem đọc giám sát (`require_exam_reader`) | Cấm chọn `DRAFT`/`SUSPENDED`/ngoài học phần |
| Quản lý User, Học phần, CLO, Cấu hình AI, Audit | Đề xuất học phần (`catalog.subjects.propose`) | Quản lý chương/CLO học phần phụ trách | **Toàn quyền quản trị** | Audit log bất biến cho mọi tác vụ nhạy cảm |
