# QUESTION BLUEPRINT ALGORITHM · V3.1

[10_QUESTION_GENERATION_SPECIFICATION](../review-package/10_QUESTION_GENERATION_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

CP-SAT phân bổ chỉ tiêu cho mục tiêu CLO, dạng, Bloom và độ khó theo yêu cầu. Kế hoạch khả thi không bảo đảm model tạo đủ câu. Job đầu mất TYPE-02 do cosine 0,891 vượt 0,88. Lượt bổ sung tạo ra câu gắn en nhưng stem tiếng Việt. Vì vậy số 7 dạng đo bản ghi, không đo bảy dạng đạt chuẩn. Bản sau thêm ràng buộc ngôn ngữ cuối prompt và bộ lọc lỗi rõ ràng. Xem final-db tách riêng. Không dùng lại mẫu thất bại để tăng tỷ lệ thành công. Không tự đổi key hay chèn câu mẫu khi model lỗi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thuật toán Tối ưu Question Blueprint (OR-Tools CP-SAT — Section 10)

Triển khai tại `backend/modules/generation/blueprint.py` (`solve_question_blueprint`):
- **Mô hình biến quyết định:** Với $S$ vị trí câu hỏi đã mở rộng theo quotas (`Type × Bloom × Difficulty × CLO`) và $K$ đơn vị kiến thức đủ điều kiện (`KnowledgeUnit`), đặt biến nhị phân $x_{s,k} \in \{0, 1\}$ (slot $s$ gán cho KU $k$), $y_k \in \{0, 1\}$ (KU $k$ được sử dụng), và $z_c \in \{0, 1\}$ (chương/mục $c$ được bao phủ).
- **Ràng buộc cứng (Hard Constraints):**
  1. $\sum_{k} x_{s,k} = 1 \; \forall s$ (mỗi slot gắn đúng 1 KU).
  2. $\sum_{s} x_{s,k} \le \text{capacity}_k \; \forall k$ (không vượt sức chứa kiến thức).
  3. Mọi slot thỏa $b_s \in \text{ALLOWED\_BLOOM}[t_s] \cap [\text{CLO.min}, \text{CLO.max}]$.
- **Hàm mục tiêu mềm (Soft Objective):** $\max \left(500 \sum_c z_c + 200 \sum_k y_k + \sum_{s,k} (100 \cdot \text{imp}_k + 150 \cdot \mathbb{I}_{\text{CLO}}) x_{s,k}\right)$.
- **Fallback tất định & Xử lý bất khả thi:** Sử dụng `ortools.sat.python.cp_model` khi có `ortools`, và bộ giải nguyên ràng buộc chính xác (`exact_integer_fallback`) khi chưa cài `ortools`. Khi xung đột ràng buộc, trả `INFEASIBLE` hoặc `PARTIALLY_FEASIBLE` kèm danh sách `conflicting_constraints` và `adjustment_suggestions` — không bao giờ âm thầm bỏ ràng buộc.
