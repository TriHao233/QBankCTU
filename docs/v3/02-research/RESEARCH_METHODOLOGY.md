# RESEARCH METHODOLOGY · V3.1

[14_ACADEMIC_FOUNDATION_AND_REFERENCES](../review-package/14_ACADEMIC_FOUNDATION_AND_REFERENCES.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Hai giảng viên độc lập chấm ẩn danh trên tài liệu nguồn, không xem dự đoán của AI. Lưu nhãn riêng kèm lý do và ID, chuyển bất đồng cho người phân xử. Đóng băng theo cụm tài liệu, tách 200 hiệu chuẩn và 300 giữ lại trước khi đánh giá. Cần 250 hợp lệ và 250 lỗi theo phân tầng đã đăng ký. Tệp BLIND_CANDIDATES.csv chỉ có 44 nháp kỹ thuật từ một corpus, không đủ cho cách chia này.

Dương tính là câu lỗi. FAR = FN/(TP+FN), FRR = FP/(FP+TN), lỗi trong tập nhận = FN/(TN+FN). Báo tử số, mẫu số và Wilson 95% cho từng tỷ lệ. Tách lỗi kỹ thuật khỏi ma trận. Báo κ người–người và AI–người riêng, mục tiêu ≥0,80. Chưa có nhãn, các tỷ lệ trên và độ khó thực nghiệm đều NOT_MEASURED. E01–E08 gồm sinh trực tiếp, RAG, RAG nâng cao, tự chấm đối chứng, kiểm định độc lập, QQAF, sửa và duyệt giảng viên.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Phương pháp luận Nghiên cứu (Research Methodology)

## 1. Tiếp cận Thiết kế Khoa học (Design Science Research)
Dự án vận dụng quy trình Design Science Research (DSR) gồm 5 chu trình lặp:
1. **Nhận diện vấn đề từ Audit thực chứng:** Khởi điểm từ 22 tệp kiểm toán hệ thống AS-IS (`docs/system-audit/`, điểm tổng 4.44/10).
2. **Xây dựng nền tảng lý thuyết xác minh nguồn gốc:** Kiểm chứng 35 nguồn học thuật và tài liệu kỹ thuật gốc (`S01–S35`) thông qua truy xuất trực tuyến; không bịa DOI/số trang.
3. **Thiết kế và Hiện thực hóa tạo tác kỹ thuật (Artifacts):** Thực thi từng phase độc lập (Phases 0–9) với kiến trúc Modular Monolith, PostgreSQL+pgvector, Canonical Document, Global Knowledge Map, Hybrid RAG, CP-SAT Blueprint, Dual-LLM Evaluator + QQAF 71, Human Review State Machine và Exam Assembly.
4. **Đánh giá định lượng & Vòng lặp Chất lượng (Quality Review Loop):** Thực thi 69 bài kiểm thử tự động backend, 113 bài kiểm thử frontend, benchmark thực địa bằng `BAAI/bge-m3` CPU và benchmark chèn lỗi tổng hợp 24 mẫu (qua đó phát hiện và khắc phục ngay lỗi lệch mã tiêu chí `G04`/`G07`/`E03`).
5. **Báo cáo trung thực về phạm vi kiểm chứng:** Phân tách minh bạch kết quả đã đo thực tế (`MEASURED`), kết quả kiểm thử tổng hợp (`SYNTHETIC`), thành phần chờ chuyên gia giảng viên (`PENDING_EXPERT_ANNOTATION`) và thành phần bị chặn môi trường (`NOT_MEASURED_ENV`).

## 2. Kiểm soát Thực nghiệm & Chống Rò rỉ Dữ liệu
- Chia tách tập **Calibration Set (40% = 200 mẫu)** và **Held-out Test Set (60% = 300 mẫu)** theo nhóm tài liệu gốc trong `GOLD_DATASET_ANNOTATION_TEMPLATE.csv` để chống data leakage.
- Sử dụng khoảng tin cậy Wilson 95% (Wilson, 1927 [S25]) cho các tỷ lệ chính xác và hệ số Cohen's Kappa (Cohen, 1960 [S24]) cho độ đồng thuận giữa hai giảng viên độc lập và giữa AI với giảng viên.
