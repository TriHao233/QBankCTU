# FUNCTIONAL ACCEPTANCE CRITERIA · V3.1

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
# QBankCTU V3 — Tiêu chí Nghiệm thu Chức năng và Chất lượng (Section 35)

> **Lưu ý trung thực:** Các ngưỡng định lượng dưới đây là **mục tiêu nghiệm thu khởi điểm (Acceptance Targets)** theo Section 35, không phải kết quả đã đạt cho các thành phần chưa chạy Gold Dataset thực tế.

| Chỉ số | Công thức / Định nghĩa | Ngưỡng mục tiêu | Trạng thái hiện tại (2026-12-17) | Bằng chứng / Ghi chú |
|---|---|---:|---|---|
| Correct Answer Accuracy | Tỷ lệ câu `AI_VERIFIED` có đáp án đúng theo chuyên gia | >= 98% | `PENDING_EXPERT_ANNOTATION` | Chờ 500 câu Gold Dataset có 2 giảng viên chấm độc lập |
| Source Groundedness | Tỷ lệ câu có bằng chứng nguồn xác minh trực tiếp | >= 98% | `PENDING_EXPERT_ANNOTATION` (Synthetic: 100%) | 100% trên 12 câu synthetic + kiểm tra SHA-256 span |
| Critical Error Detection Recall | `TP / (TP + FN)` đối với lỗi Critical | >= 95% | `MEASURED_SYNTHETIC: 100.0% (12/12)` / Gold: `PENDING` | `docs/v3/14-benchmark/CONFUSION_MATRIX.csv` (24 mẫu synthetic) |
| False Acceptance Rate | `FP / (FP + TN)` trên mẫu lỗi | <= 2% | `MEASURED_SYNTHETIC: 0.0% (0/12)` / Gold: `PENDING` | Chưa có dữ liệu Gold Dataset từ giảng viên |
| AI-Human Cohen's Kappa | Hệ số đồng thuận `κ = (p_o - p_e)/(1 - p_e)` | >= 0.80 | `PENDING_EXPERT_ANNOTATION` | Không tự tạo nhãn giả (`GOLD_DATASET_ANNOTATION_TEMPLATE.csv`) |
| RAG Evidence Recall@3 | Tỷ lệ span bằng chứng đúng nằm trong Top-3 truy xuất | >= 95% | `MEASURED_LOCAL: 100.0%` (16 truy vấn song ngữ, `BAAI/bge-m3` CPU) | `docs/v3/14-benchmark/RAG_ABLATION_RESULTS.csv` |
| Schema Compliance | Tỷ lệ câu được chấp nhận tuân thủ Pydantic 7 dạng | 100% | `PASS (100% in automated tests)` | `test_phase6_blueprint_and_generator.py` |
| Approval Workflow Compliance | 0 đường tắt vượt AI hoặc Human Review | 100% | `PASS (100% in automated tests)` | `test_phase8_9_review_bank_and_exam.py` |
| Unauthorized Cross-Subject Access | Số vụ truy cập chéo học phần lọt qua kiểm soát | 0 | `PASS (0 in security tests)` | `test_phase0_security_and_workflow.py` |
| Critical Security Failure (`SEC-01..12`) | Số lỗ hổng nghiêm trọng chưa vá trong kiểm thử | 0 | `PASS (0 in 13 security tests)` | `backend/core/security.py` + regression suite |
| Versioning & Snapshot Integrity | Tính bất biến của version câu hỏi và snapshot đề thi | 100% | `PASS (100% in automated tests)` | `test_phase8_9_review_bank_and_exam.py` |
| OOM on RTX 3060 6GB Target Benchmark | Số lần tràn VRAM khi chạy theo lô | 0 | `PARTIAL (CPU BGE-M3: 0 MB VRAM; Live Ollama NOT_MEASURED_ENV)` | Sequential GPU Scheduler đã kiểm thử logic cô lập |
