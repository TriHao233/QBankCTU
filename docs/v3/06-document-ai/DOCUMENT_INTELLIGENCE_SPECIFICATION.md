# DOCUMENT INTELLIGENCE SPECIFICATION · V3.1

[08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE](../review-package/08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Nhận tệp có kiểm tra định dạng, kích thước và gói nén. CAS lưu bytes theo SHA-256. Parser cục bộ tạo block, span, vị trí và đơn vị tri thức. PDF hỗn hợp giữ nguyên lớp chữ tốt, chỉ gửi trang yếu qua Docling. Bản gốc NEEDS_REVIEW không được dùng để sinh câu. Việc gửi transcript yêu cầu quyền, SHA-256 hiện tại, lý do và xác nhận. Bản đã kiểm tra là một document_version riêng. Việc điền form bằng kịch bản chỉ kiểm tra workflow.

Tệp kỹ thuật tải từ UI có 8 đơn vị, 16 span và 16 chunk. Tỷ lệ section_coverage_ratio chỉ đo section có đại diện. Cần chuyên gia xác nhận không bỏ sót kiến thức, bảng và công thức.
