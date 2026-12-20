# DEPRECATED COMPONENTS · V3.1

[19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION](../review-package/19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Các database qbankctu_v31_restore, qbankctu_v31_e2e, qbankctu_v31_test, qbankctu_v31_queue chỉ phục vụ thí nghiệm. DB e2e và test được dựng lại theo từng vòng. Kích thước trong cleanup là kích thước quan sát trước khi dọn từng đợt, không cộng dồn để suy ra byte vật lý. Đã dọn container PaddleOCR và DB đối chứng. Đã bỏ đúng tag Llama đối chứng và cache tải riêng của E5, sparse. Giữ nguyên Redis image có trước, cache dùng chung, hai model chính, dữ liệu demo và bản sao lưu. Không có số đo dung lượng Windows thu hồi. Không prune, không xóa nckh_*.

Chỉ dùng paired_v31.patch và cohort_prompt_v31.patch trên bản sao tạm của source khi tái lập đợt cũ. Vòng đầu có cách ràng buộc verdict và quote khác bản sửa cuối. Số liệu trước sửa không được dùng làm chứng nhận bản cuối.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Danh mục Thành phần Ngừng sử dụng / Đánh dấu Loại bỏ Dần

| Thành phần AS-IS | Trạng thái V3 | Thay thế V3 | Lý do loại bỏ |
|---|---|---|---|
| Nhánh Fake-AI heuristic evaluation trong `auto_evaluate()` | **ĐÃ VÔ HIỆU HÓA (Phase 0)** | `IndependentEvaluatorPipeline` (Model B + QQAF 71) | Gây ngộ nhận chấm AI thật trong bản demo AS-IS |
| Quyền chết `"reviews.manage"` trong `workflow_service.py` | **ĐÃ THAY THẾ (Phase 0)** | `"questions.review_subject"` + SoD Policy | Làm hỏng toàn bộ luồng duyệt của giảng viên |
| `keep_duplicates=True` fallback trong `question.py:571` | **ĐÃ TẮT (Phase 6)** | `SemanticQuestionDeduplicator` + `COUNT_SHORTFALL` | Gây lỗi lặp câu hỏi nguyên văn (`vn_09` lặp `vn_03`) |
| Hậu tố truy vấn CNTT hardcode trong `question.py:180` & `system.txt` | **ĐÃ XÓA (Phase 6)** | Global Knowledge Map đa ngành | Không thể áp dụng ngoài khoa CNTT |
| `ChromaDB` & `MongoDB` business fallback | **ĐÁNH DẤU DEPRECATED (Giữ rollback)** | `PostgreSQL 17 + pgvector HNSW` (`0026..0029`) | Giảm phân mảnh 4 DB; chỉ xóa sau khi đối soát và chủ dự án duyệt |
| Moodle Publication Mock | **GIỚI HẠN RÕ (Không tính năng thật)** | `Moodle XML` (XSS-safe) & `Moodle GIFT` (Compatibility Matrix) | Chống tuyên bố sai năng lực tích hợp LMS thực tế |
