# ROLLBACK PLAN · V3.1

[19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION](../review-package/19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Các database qbankctu_v31_restore, qbankctu_v31_e2e, qbankctu_v31_test, qbankctu_v31_queue chỉ phục vụ thí nghiệm. DB e2e và test được dựng lại theo từng vòng. Kích thước trong cleanup là kích thước quan sát trước khi dọn từng đợt, không cộng dồn để suy ra byte vật lý. Đã dọn container PaddleOCR và DB đối chứng. Đã bỏ đúng tag Llama đối chứng và cache tải riêng của E5, sparse. Giữ nguyên Redis image có trước, cache dùng chung, hai model chính, dữ liệu demo và bản sao lưu. Không có số đo dung lượng Windows thu hồi. Không prune, không xóa nckh_*.

Chỉ dùng paired_v31.patch và cohort_prompt_v31.patch trên bản sao tạm của source khi tái lập đợt cũ. Vòng đầu có cách ràng buộc verdict và quote khác bản sửa cuối. Số liệu trước sửa không được dùng làm chứng nhận bản cuối.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Kế hoạch Hoàn tác An toàn (Rollback Plan)

1. **Rollback tức thời cấp ứng dụng:** Nhờ kiến trúc giữ nguyên `0001..0025` và cờ `*_store`, trong giai đoạn chuyển tiếp có thể đặt lại cờ store hoặc phục hồi ảnh chụp PostgreSQL trước migration `0026` mà không mất dữ liệu V2.
2. **Rollback dữ liệu:** Khôi phục trực tiếp từ bản dump `pg_dump` và snapshot MongoDB/ChromaDB đã kiểm chứng restore trước giờ chuyển cắt.
3. **Điều kiện dừng migration (Abort Triggers):** Sai lệch bất kỳ 1 bản ghi `approved_version_id`, mất liên kết `source_span_id`, hoặc lỗi checksum SHA-256 trên artifact gốc -> dừng cutover và giữ nguyên hệ thống cũ.
