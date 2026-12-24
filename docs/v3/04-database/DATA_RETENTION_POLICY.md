# DATA RETENTION POLICY · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0. Migration 0004_evaluation_batches thêm bảng các nhóm đã xác minh, khóa ngoại tới blind_attempts và trigger bảo vệ UPDATE/DELETE. Lưu request hash ràng buộc job, version, dữ liệu, model, prompt và rubric. Kiểm tra lại hash và nội dung khi khôi phục. Không tái sử dụng kết quả khác phiên bản, không sửa báo cáo cũ.

Sao lưu pg_dump dạng custom rồi khôi phục DB tách riêng. Kiểm tra 34 bảng v3 trước nâng cấp và 35 bảng khi restart, sắp theo biểu diễn JSONB của cả hàng, giữ ID, FK và nội dung. Không bao gồm schema phiên đăng nhập auth_oidc. So khớp 10 đối tượng CAS demo và 15 đối tượng bản thử theo khóa tham chiếu tài liệu và tệp xuất. Xem trạng thái chi tiết ở bảng hash và tệp 17.
