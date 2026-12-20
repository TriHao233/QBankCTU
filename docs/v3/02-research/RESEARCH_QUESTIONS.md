# RESEARCH QUESTIONS · V3.1

[14_ACADEMIC_FOUNDATION_AND_REFERENCES](../review-package/14_ACADEMIC_FOUNDATION_AND_REFERENCES.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Hai giảng viên độc lập chấm ẩn danh trên tài liệu nguồn, không xem dự đoán của AI. Lưu nhãn riêng kèm lý do và ID, chuyển bất đồng cho người phân xử. Đóng băng theo cụm tài liệu, tách 200 hiệu chuẩn và 300 giữ lại trước khi đánh giá. Cần 250 hợp lệ và 250 lỗi theo phân tầng đã đăng ký. Tệp BLIND_CANDIDATES.csv chỉ có 44 nháp kỹ thuật từ một corpus, không đủ cho cách chia này.

Dương tính là câu lỗi. FAR = FN/(TP+FN), FRR = FP/(FP+TN), lỗi trong tập nhận = FN/(TN+FN). Báo tử số, mẫu số và Wilson 95% cho từng tỷ lệ. Tách lỗi kỹ thuật khỏi ma trận. Báo κ người–người và AI–người riêng, mục tiêu ≥0,80. Chưa có nhãn, các tỷ lệ trên và độ khó thực nghiệm đều NOT_MEASURED. E01–E08 gồm sinh trực tiếp, RAG, RAG nâng cao, tự chấm đối chứng, kiểm định độc lập, QQAF, sửa và duyệt giảng viên.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Hệ thống Câu hỏi Nghiên cứu (RQ1 – RQ9)

| Mã RQ | Câu hỏi Nghiên cứu | Phương pháp kiểm chứng | Trạng thái bằng chứng hiện tại |
|---|---|---|---|
| **RQ1** | Document Intelligence (Canonical Schema + sửa lỗi parser OMML/MD/CP1252/PDF) có cải thiện chất lượng nội dung đầu vào không? | So sánh trực tiếp AS-IS vs V3 trên bộ kiểm thử parser hồi quy (7 test + benchmark 3 định dạng) | `VERIFIED_CODE_AND_BENCHMARK` (OMML, `$$`, bảng `|---|`, CP1252/UTF-16, pypdf retention đều PASS) |
| **RQ2** | Hierarchical Hybrid RAG (Parent-Child + Okapi BM25 + RRF + Rerank + CRAG) có cải thiện khả năng truy xuất bằng chứng không? | Ablation 6 chế độ trên 16 truy vấn song ngữ Việt–Anh chạy thật `BAAI/bge-m3` CPU | `MEASURED_LOCAL_CORPUS` (Recall@3=1.0, BM25 0.81ms, Hybrid 105.66ms, CRAG 121.40ms; cần mở rộng tập câu khó quy mô lớn) |
| **RQ3** | Global Knowledge Map và CP-SAT Blueprint có cải thiện độ bao phủ kiến thức toàn tài liệu không? | Benchmark 12 chương đa ngành (so với giới hạn Top-8 AS-IS) & kiểm tra tính khả thi ràng buộc | `VERIFIED_LOCAL_BENCHMARK` (Độ phủ 12/12 chương = 100%, phát hiện chính xác xung đột Bloom 6/quá sức chứa) |
| **RQ4** | Evidence-first Generation + Answer Balancing + Semantic Dedup có cải thiện chất lượng câu hỏi đầu ra không? | Kiểm thử chặn trích dẫn giả, chặn trùng lặp và cân bằng phân bố A/B/C/D (khắc phục 58.3% B-bias) + đánh giá LLM thực tế | `VERIFIED_MECHANISM` / Đánh giá sinh thực tế bằng Qwen3.5-4B `NOT_MEASURED_ENV` |
| **RQ5** | Independent Dual-LLM Evaluator (Model B + Blind Solver) có phát hiện lỗi tốt hơn self-evaluation không? | So sánh E08 (Same-model) vs E09 (Cross-family) trên Gold Dataset 500 câu | `MECHANISM_VERIFIED` / So sánh thực nghiệm LLM `NOT_MEASURED_ENV` & `PENDING_EXPERT_ANNOTATION` |
| **RQ6** | Khung 71 tiêu chí QQAF có cải thiện khả năng phát hiện lỗi chuyên môn và sư phạm không? | Kiểm thử trên 24 mẫu synthetic defect-injection + Gold Dataset 500 câu | `MEASURED_SYNTHETIC: P=1.0, R=1.0, F1=1.0` (phát hiện & sửa lỗi lệch ID `G04/G07/E03`); Gold Dataset `PENDING` |
| **RQ7** | Corrective Refinement có mục tiêu (<= 2 vòng) có cải thiện tỷ lệ đạt mà không phá hỏng phần đúng không? | Kiểm thử vòng sửa `REGENERATE_DISTRACTOR` (1 vòng đạt `AI_VERIFIED`) và chặn dừng tại vòng 2 (`AI_FAILED`) | `VERIFIED_UNIT_AND_LOOP` / Tỷ lệ thực tế trên Model A+B `NOT_MEASURED_ENV` |
| **RQ8** | Human Review bắt buộc (7 checklist + SoD) có phát hiện và chặn các lỗi còn sót sau AI không? | Kiểm thử state machine + khảo sát thực nghiệm cùng giảng viên ĐHCT | `WORKFLOW_VERIFIED` / Khảo sát giảng viên `PENDING_EXPERT_ANNOTATION` |
| **RQ9** | Kiến trúc Sequential GPU Scheduling + CPU Embeddings có vận hành ổn định trên RTX 3060 6GB và RAM 16GB không? | Đo thực tế CPU `BAAI/bge-m3` (304 MB Python RAM, 0 MB VRAM) + kiểm thử mutual-exclusion scheduler + đo live Ollama | `PARTIALLY_MEASURED` (CPU RAG & Parser đo thật; Live Ollama Dual-LLM `NOT_MEASURED_ENV`) |
