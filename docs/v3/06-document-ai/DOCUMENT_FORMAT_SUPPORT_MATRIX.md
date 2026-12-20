# DOCUMENT FORMAT SUPPORT MATRIX · V3.1

[08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE](../review-package/08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Nhận tệp có kiểm tra định dạng, kích thước và gói nén. CAS lưu bytes theo SHA-256. Parser cục bộ tạo block, span, vị trí và đơn vị tri thức. PDF hỗn hợp giữ nguyên lớp chữ tốt, chỉ gửi trang yếu qua Docling. Bản gốc NEEDS_REVIEW không được dùng để sinh câu. Việc gửi transcript yêu cầu quyền, SHA-256 hiện tại, lý do và xác nhận. Bản đã kiểm tra là một document_version riêng. Việc điền form bằng kịch bản chỉ kiểm tra workflow.

Tệp kỹ thuật tải từ UI có 8 đơn vị, 16 span và 16 chunk. Tỷ lệ section_coverage_ratio chỉ đo section có đại diện. Cần chuyên gia xác nhận không bỏ sót kiến thức, bảng và công thức.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Ma trận Hỗ trợ Định dạng Học liệu

| Định dạng | Magic-Byte Guard | Parser V3 | `page_number` | Công thức & Bảng | Lỗi AS-IS đã khắc phục |
|---|---|---|---|---|---|
| **PDF (Text & Scan)** | `%PDF-` | `pypdf` fast-path + Docling OCR/Layout | Số trang thực (`1..N`) | Giữ nguyên công thức/bảng `pypdf` (không đánh `requires_review` để loại khỏi RAG); layout gửi Docling | Sửa lỗi loại bảng/công thức `pypdf`, tách hard OCR vs layout enrichment, sửa heuristic heading không nhận nhầm `a)` |
| **DOCX** | PK ZIP + `[Content_Types].xml` + chống ZIP-bomb | `python-docx` + OMML XPath `local-name()` | **`None` (không bịa số trang)** | Trích đầy đủ công thức OMML `<m:oMath>` kể cả khi `Paragraph.text == ""`; bảo toàn H1..H6 & Table | Vá lỗi mất công thức OMML và lỗi `lxml XPathEvalError` namespace prefix |
| **Legacy DOC** | OLE2 `D0 CF 11 E0` | LibreOffice headless cô lập profile + timeout -> DOCX | **`None`** | Chuyển đổi sang DOCX trước khi trích xuất | Fail-closed khi chuyển đổi thất bại; không tạo chỉ mục rỗng |
| **Markdown (`.md`)** | UTF-8 / charset-normalizer | `MarkdownParser` V3 | **`None`** | Xử lý chuẩn `$$ ... $$` 1 dòng & nhiều dòng; loại hàng `|---|` khỏi `rows`; chặn path traversal ảnh cục bộ | Vá lỗi nuốt văn bản sau `$$` 1 dòng, lỗi đếm nhầm hàng ngăn cách bảng, lỗi đọc tệp `../` |
| **TXT (`.txt`)** | Kiểm tra binary null-byte | `TextParser` V3 (`charset-normalizer` + NFC) | **`None`** | Hỗ trợ UTF-8/BOM, CP1252, UTF-16 tiếng Việt/Anh chuẩn hóa NFC | Vá lỗi `UnicodeDecodeError` với tệp non-UTF-8 |
