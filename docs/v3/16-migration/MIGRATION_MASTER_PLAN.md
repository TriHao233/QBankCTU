# MIGRATION MASTER PLAN · V3.1

[06_DATABASE_DESIGN](../review-package/06_DATABASE_DESIGN.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Migration 0003_qqaf_v11 giữ lịch sử 1.0, thêm hash và unique index cho rubric đang hoạt động. Trigger cấm UPDATE/DELETE trên bốn bảng lịch sử. Bản sao lưu trước nâng cấp đã phục hồi trong DB riêng. SHA tổng được tính trên từng hàng JSONB sắp theo ID ở 17 bảng, bao gồm khóa ngoại, báo cáo và snapshot. Không bao hàm mọi bảng xác thực. Restart PG, API và worker trên bộ thử giữ 19/19 blob. Recreate toàn stack giữ 10/10 blob demo. Không rollback bằng sửa lịch sử. Khi cần phục hồi, dừng ghi, khôi phục bản dump đã xác nhận cùng CAS vào môi trường tách biệt, đối chiếu hash rồi mới chuyển traffic.

DDL đã nạp trên DB tách biệt qbankctu_v31_ddl. PostgreSQL trả về 34 bảng v3_*, 64 FK và 6 trigger ứng dụng. Bộ đếm không bao gồm schema OIDC.
