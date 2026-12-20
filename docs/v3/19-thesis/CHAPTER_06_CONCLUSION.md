# CHAPTER 06 CONCLUSION · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# CHƯƠNG 6. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 6.1. Kết quả Thực tế Đạt được
Quá trình nâng cấp QBankCTU từ V2 AS-IS sang V3 đã đạt được các kết quả cụ thể, kiểm chứng bằng mã nguồn và thực nghiệm tái lập:
1. Nâng điểm trưởng thành hệ thống kiểm toán từ **4.44/10 (AS-IS)** lên **7.85/10 tổng thể có trọng số (8.25/10 về mã nguồn & kiểm thử cục bộ)** mà không đánh đồng thiết kế với phần chưa chạy thực địa.
2. Khắc phục triệt để **12/12 lỗ hổng bảo mật (`SEC-01..12`)**, 5 route workflow hỏng và toàn bộ lỗi parser tài liệu đa định dạng; 182 bài kiểm thử tự động (69 backend + 113 frontend), Ruff, ESLint và Vite build đều vượt qua 100% không cảnh báo.
3. Hiện thực hóa đầy đủ các trụ cột V3: Canonical Document Schema, Global Knowledge Map đa ngành 100% chương, Hybrid RAG (`BAAI/bge-m3` CPU 0 MB VRAM + Okapi BM25 + RRF + CRAG), CP-SAT Blueprint, 7 schema câu hỏi chuẩn hóa, Dual-LLM Cross-Family Evaluator + Blind Solver cô lập DTO + SymPy + **QQAF 71 tiêu chí** + Refinement <= 2 vòng, Human Review State Machine (7 checklist + SoD + bất biến phiên bản) và Exam Assembly + Export Compatibility Matrix.
4. Hoàn thiện bộ tài liệu kỹ thuật và học thuật chuẩn bảo vệ luận văn gồm 35 nguồn học thuật xác minh (`S01–S35`), 25 ADRs (`ADR-001..025`), 53 sơ đồ kiến trúc/nghiệp vụ/AI/dữ liệu/trạng thái đã render SVG & PNG sắc nét, và báo cáo tổng hợp độc lập `MASTER_TECHNICAL_REPORT.md`.

## 6.2. Hạn chế Thực tế, Phần Chưa Triển khai & Phần Chưa Xác minh
- **Chưa xác minh bằng giảng viên (`PENDING_EXPERT_ANNOTATION`):** Chưa có nhãn của 2 giảng viên ĐHCT trên Gold Dataset 500 câu, nên chưa tính Cohen's Kappa thật và chưa hiệu chỉnh ngưỡng 90/75 của QQAF V1.0.
- **Chưa đo live runtime ngoài (`ENV_BLOCKED` / `NOT_MEASURED_ENV`):** Chưa chạy live Docker PostgreSQL+pgvector, live Docling Serve và live Ollama Dual-LLM (`Qwen3.5-4B` <-> `Gemma-3-4B-IT`) trên GPU RTX 3060 6GB.
- **Ngoài phạm vi V3:** Chưa triển khai thi trực tuyến, IRT/CTT, tích hợp live Moodle Web Services API và nâng cấp toàn bộ 23 màn hình React sang TypeScript/Tailwind (đã ghi lộ trình nâng cấp tăng tiến `ADR-025`).

## 6.3. Hướng Phát triển (Future Work)
1. Tổ chức đợt thẩm định chuyên gia với giảng viên ĐHCT trên Gold Dataset 500 câu để tính $\kappa_{\text{human-human}}$, $\kappa_{\text{AI-human}}$ và hiệu chỉnh ngưỡng `QQAF calibrated_v1.1`.
2. Thực thi benchmark live so sánh `E08` (Same-model) vs `E09–E11` (`Qwen3.5-4B` vs `Gemma-3-4B-IT` và `qwen3:8b`) trên RTX 3060 6GB và máy chủ GPU Production (vLLM 14B–32B) kèm tải trọng số `BAAI/bge-reranker-v2-m3`.
3. Chuyển đổi dữ liệu PostgreSQL + pgvector trên hạ tầng thực sau khi diễn tập sao lưu/khôi phục và kiểm thử DAST.
4. Mở rộng phân tích công thức OMML 2D sang LaTeX chuẩn và tích hợp dữ liệu bài làm sinh viên thực tế (nếu được Trường cấp phép) để bổ sung phân tích CTT/IRT cho trường `empirical_difficulty`.
