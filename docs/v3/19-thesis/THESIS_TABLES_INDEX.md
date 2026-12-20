# THESIS TABLES INDEX · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# DANH MỤC BẢNG BIỂU (THESIS TABLES INDEX)

| Số hiệu | Tên bảng biểu | Vị trí tài liệu gốc |
|---|---|---|
| Bảng 1.1 | So sánh tổng quan QBankCTU AS-IS vs. TO-BE vs. Actual Implemented V3 | `20-releases/V3_EXECUTIVE_SUMMARY.md` |
| Bảng 2.1 | Tổng hợp 35 nguồn học thuật và tài liệu kỹ thuật đã xác minh (`S01–S35`) | `02-research/ACADEMIC_SOURCE_REGISTER.csv` |
| Bảng 2.2 | So sánh các công trình nghiên cứu liên quan (AQG, RAG, CRAG, LLM-as-a-Judge) | `02-research/RELATED_WORKS_COMPARISON.md` |
| Bảng 3.1 | Ma trận tác nhân và phân quyền (Actor Permission Matrix) | `01-business/ACTOR_PERMISSION_MATRIX.md` |
| Bảng 3.2 | Danh mục 46 quy tắc nghiệp vụ cốt lõi (`BR-001..BR-046`) | `01-business/BUSINESS_RULE_CATALOG.md` |
| Bảng 3.3 | Ma trận hỗ trợ 5 định dạng tài liệu học liệu và lỗi parser đã sửa | `06-document-ai/DOCUMENT_FORMAT_SUPPORT_MATRIX.md` |
| Bảng 3.4 | Phân loại chuẩn hóa 7 dạng câu hỏi (`TYPE-01..TYPE-07`) & dải Bloom | `08-generation/QUESTION_TYPE_TAXONOMY.md` |
| Bảng 3.5 | Toàn văn 71 tiêu chí đánh giá chất lượng câu hỏi QQAF V1.0 (`A01–G08`) | `09-evaluation/QQAF_COMPLETE_71_CRITERIA.md` |
| Bảng 3.6 | Ma trận áp dụng 71 tiêu chí QQAF theo 7 dạng câu hỏi | `09-evaluation/QQAF_QUESTION_TYPE_APPLICABILITY.csv` |
| Bảng 3.7 | Ma trận tương thích định dạng xuất đề (`EXPORT_COMPATIBILITY_MATRIX`) | `11-exam/EXAM_FORMAT_COMPATIBILITY.md` |
| Bảng 3.8 | Ma trận đối chiếu 12 lỗ hổng bảo mật (`SEC-01..SEC-12`) & kiểm soát OWASP | `20-releases/V3_SECURITY_AUDIT.md` |
| Bảng 4.1 | Danh mục 25 quyết định kiến trúc (`ADR-001..ADR-025`) | `17-adr/ADR_INDEX.md` |
| Bảng 4.2 | Tính toán ngân sách VRAM/RAM cho cấu hình Demo RTX 3060 6GB | `15-deployment/MODEL_RESOURCE_CALCULATION.md` |
| Bảng 5.1 | Kết quả Ablation 6 chế độ RAG chạy thật `BAAI/bge-m3` CPU (16 truy vấn) | `14-benchmark/RAG_ABLATION_RESULTS.csv` |
| Bảng 5.2 | Ma trận nhầm lẫn kiểm thử chèn lỗi tổng hợp 24 mẫu QQAF V1.0 | `14-benchmark/CONFUSION_MATRIX.csv` |
| Bảng 5.3 | Bảng đo tài nguyên & độ trễ các chặng thực thi (`RESOURCE_UTILIZATION`) | `14-benchmark/RESOURCE_UTILIZATION.csv` |
| Bảng 5.4 | Bảng điểm trưởng thành hệ thống V3 trung thực so với AS-IS (`4.44 -> 7.85/10`) | `20-releases/V3_SYSTEM_SCORECARD.md` |
