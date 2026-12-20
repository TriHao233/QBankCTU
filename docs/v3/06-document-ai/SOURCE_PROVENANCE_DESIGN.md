# SOURCE PROVENANCE DESIGN · V3.1

[08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE](../review-package/08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Nhận tệp có kiểm tra định dạng, kích thước và gói nén. CAS lưu bytes theo SHA-256. Parser cục bộ tạo block, span, vị trí và đơn vị tri thức. PDF hỗn hợp giữ nguyên lớp chữ tốt, chỉ gửi trang yếu qua Docling. Bản gốc NEEDS_REVIEW không được dùng để sinh câu. Việc gửi transcript yêu cầu quyền, SHA-256 hiện tại, lý do và xác nhận. Bản đã kiểm tra là một document_version riêng. Việc điền form bằng kịch bản chỉ kiểm tra workflow.

Tệp kỹ thuật tải từ UI có 8 đơn vị, 16 span và 16 chunk. Tỷ lệ section_coverage_ratio chỉ đo section có đại diện. Cần chuyên gia xác nhận không bỏ sót kiến thức, bảng và công thức.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thiết kế Chuỗi Truy vết Nguồn (Source Provenance Design)

Xem sơ đồ `D36` (`docs/v3/18-diagrams/svg/D36.svg`). Chuỗi bất biến 6 mắt xích:
`DocumentVersion (file_sha256) -> CanonicalBlock (block_id, heading_path, page_number|None, bbox) -> CanonicalSourceSpan (span_id, char_start..char_end, exact_text, content_hash SHA-256) -> Parent/Child Chunk (chunk_id, source_span_ids) -> Prompt Short Handle (E1, E2, E3) -> QuestionVersion.resolved_evidences`.
- LLM **không bao giờ** phải sinh UUID/ObjectId cơ sở dữ liệu; chỉ xuất danh sách nhãn ngắn `["E1", "E2"]`.
- Backend đối chiếu chặt `E1..En` với bảng ánh xạ cấp cho phiên sinh đó; nếu LLM bịa nhãn lạ (VD: `E99`), câu hỏi bị loại ngay (`REJECTED_FABRICATED_CITATION`) và **cấm** tự thay bằng trích dẫn khác.
