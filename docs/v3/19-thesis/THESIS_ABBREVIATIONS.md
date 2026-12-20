# THESIS ABBREVIATIONS · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# DANH MỤC TỪ VIẾT TẮT (THESIS ABBREVIATIONS)

| Viết tắt | Nguyên ngữ (Tiếng Anh / Tiếng Việt) | Ý nghĩa trong QBankCTU V3 |
|---|---|---|
| **ADR** | Architecture Decision Record | Hồ sơ quyết định kiến trúc (25 ADRs: `ADR-001..025`) |
| **AOTA / NOTA** | All of the Above / None of the Above | Phương án "Tất cả đều đúng / đều sai" bị cấm bởi Haladyna/NBME (`D05`) |
| **AQG** | Automatic Question Generation | Sinh câu hỏi tự động từ tài liệu học thuật |
| **BM25** | Best Matching 25 (Okapi BM25) | Thuật toán xếp hạng truy xuất từ vựng Robertson–Zaragoza (`k1=1.5, b=0.75`) |
| **CLO / PLO** | Course / Program Learning Outcome | Chuẩn đầu ra học phần / Chuẩn đầu ra chương trình đào tạo |
| **CP-SAT** | Constraint Programming — Boolean Satisfiability | Bộ giải tối ưu hóa ràng buộc nguyên của Google OR-Tools |
| **CRAG** | Corrective Retrieval-Augmented Generation | Truy xuất bổ sung sửa lỗi có giới hạn (tối đa 2 vòng nội bộ trong V3) |
| **CTT / IRT** | Classical Test Theory / Item Response Theory | Lý thuyết trắc nghiệm cổ điển / Lý thuyết ứng đáp câu hỏi (ngoài phạm vi khi chưa có dữ liệu thi) |
| **CTU / ĐHCT** | Can Tho University / Trường Đại học Cần Thơ | Đơn vị ngữ cảnh nghiên cứu của dự án |
| **ECD** | Evidence-Centered Design | Thiết kế kiểm tra đánh giá dựa trên bằng chứng (Mislevy et al., 2003) |
| **FAR / FRR** | False Acceptance Rate / False Rejection Rate | Tỷ lệ chấp nhận nhầm câu lỗi / Tỷ lệ từ chối nhầm câu đạt |
| **HITL** | Human-in-the-loop | Cơ chế con người (giảng viên) kiểm duyệt bắt buộc trong vòng lặp AI |
| **HNSW** | Hierarchical Navigable Small World | Chỉ mục tìm kiếm láng giềng gần vector trên `pgvector` |
| **IDOR** | Insecure Direct Object Reference | Lỗ hổng truy cập trái phép đối tượng chéo người dùng/học phần (`SEC-04`) |
| **KU** | Knowledge Unit | Đơn vị tri thức nguyên tử trích từ `CanonicalDocument` |
| **LLM** | Large Language Model | Mô hình ngôn ngữ lớn |
| **MRR / nDCG** | Mean Reciprocal Rank / Normalized Discounted Cumulative Gain | Chỉ số đánh giá chất lượng thứ hạng truy xuất |
| **NBME** | National Board of Medical Examiners | Tổ chức ban hành chuẩn viết câu hỏi trắc nghiệm uy tín [S02] |
| **OMML** | Office Math Markup Language | Định dạng XML lưu công thức toán trong tệp Microsoft Word `.docx` |
| **QQAF** | Question Quality Assessment Framework | Khung 71 tiêu chí đánh giá chất lượng câu hỏi do QBankCTU V3 đề xuất |
| **QTI** | Question and Test Interoperability (1EdTech) | Chuẩn quốc tế về cấu trúc câu hỏi và cơ chế phản hồi [S12] |
| **RRF** | Reciprocal Rank Fusion | Hợp nhất thứ hạng `Σ 1/(60 + rank)` (Cormack et al., 2009) |
| **SoD** | Separation of Duties | Nguyên tắc tách bạch trách nhiệm (tác giả không tự duyệt, Admin không duyệt) |
| **SSRF / XSS** | Server-Side Request Forgery / Cross-Site Scripting | Lỗ hổng giả mạo yêu cầu máy chủ (`SEC-01/02`) và chèn mã kịch bản (`SEC-09`) |
