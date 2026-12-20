# RESEARCH GAP · V3.1

[14_ACADEMIC_FOUNDATION_AND_REFERENCES](../review-package/14_ACADEMIC_FOUNDATION_AND_REFERENCES.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Hai giảng viên độc lập chấm ẩn danh trên tài liệu nguồn, không xem dự đoán của AI. Lưu nhãn riêng kèm lý do và ID, chuyển bất đồng cho người phân xử. Đóng băng theo cụm tài liệu, tách 200 hiệu chuẩn và 300 giữ lại trước khi đánh giá. Cần 250 hợp lệ và 250 lỗi theo phân tầng đã đăng ký. Tệp BLIND_CANDIDATES.csv chỉ có 44 nháp kỹ thuật từ một corpus, không đủ cho cách chia này.

Dương tính là câu lỗi. FAR = FN/(TP+FN), FRR = FP/(FP+TN), lỗi trong tập nhận = FN/(TN+FN). Báo tử số, mẫu số và Wilson 95% cho từng tỷ lệ. Tách lỗi kỹ thuật khỏi ma trận. Báo κ người–người và AI–người riêng, mục tiêu ≥0,80. Chưa có nhãn, các tỷ lệ trên và độ khó thực nghiệm đều NOT_MEASURED. E01–E08 gồm sinh trực tiếp, RAG, RAG nâng cao, tự chấm đối chứng, kiểm định độc lập, QQAF, sửa và duyệt giảng viên.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Phân tích Khoảng trống Nghiên cứu (Research Gap)

1. **Khoảng trống 1 — Độ bao phủ toàn tài liệu (Document-Wide Coverage vs. Top-K Local Retrieval):** Các hệ thống RAG sinh câu hỏi hiện có thường lấy Top-K đoạn văn bản (như Top-8 ở AS-IS), dẫn tới phân bố câu hỏi lệch về vài đoạn đầu và không bảo đảm ràng buộc ma trận `Chương × CLO × Bloom`. V3 đề xuất tách biệt **Global Knowledge Map** (duyệt 100% block hợp lệ) với **CP-SAT Blueprint Optimization** trước khi sinh.
2. **Khoảng trống 2 — Thiên kiến tự đánh giá trong LLM-as-a-Judge cho khảo thí đại học:** Khi dùng một LLM duy nhất vừa sinh vừa chấm, mô hình dễ bỏ qua sai sót đáp án của chính mình (Zheng et al., 2023 [S22]). V3 đề xuất kiến trúc **Dual-LLM chéo họ + Blind Solver cô lập vật lý DTO**, kết hợp xác minh toán học bằng SymPy [S29] và xác minh nguồn độc lập bằng CRAG nội bộ.
3. **Khoảng trống 3 — Khoảng cách giữa chuẩn khảo thí quốc tế (NBME/Haladyna/QTI) và công cụ đánh giá tự động:** Các tiêu chuẩn đánh giá giáo dục [S01–S12] hiếm khi được mô hình hóa đầy đủ thành bộ tiêu chí có Ma trận Áp dụng theo loại câu hỏi (Applicability Matrix), xử lý `UNKNOWN != PASS` và chống phạt đúp (`dedup_cluster`). V3 đề xuất khung thực nghiệm **QQAF 71 tiêu chí**.
4. **Khoảng trống 4 — Triển khai Local Dual-LLM trên phần cứng hạn chế VRAM (6 GB):** Chạy đồng thời hai LLM + Embedding + Reranker trên GPU 6 GB gây OOM. V3 thiết kế **Sequential Stage-Based GPU Scheduling** kết hợp CPU `BAAI/bge-m3` (đã đo 0 MB VRAM) và cơ chế nhả VRAM tường minh (`keep_alive=0`).
