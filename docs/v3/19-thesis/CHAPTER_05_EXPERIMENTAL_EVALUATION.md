# CHAPTER 05 EXPERIMENTAL EVALUATION · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# CHƯƠNG 5. THỰC NGHIỆM VÀ ĐÁNH GIÁ

> **Cam kết trung thực khoa học (Section 40):** Toàn bộ số liệu dưới đây được trích xuất trực tiếp từ các tệp raw tái lập (`docs/v3/14-benchmark/RAW_EXPERIMENT_RESULTS.jsonl`, `RAG_ABLATION_RESULTS.csv`, `CONFUSION_MATRIX.csv`, `RESOURCE_UTILIZATION.csv`) sinh bởi `backend/scripts/benchmark_v3_pipeline.py` vào ngày `2026-12-17`. Không có bất kỳ số liệu mô phỏng, giả lập hay bịa đặt nào.

## 5.1. Thiết lập Thực nghiệm & Dữ liệu
- **Tập học liệu đa ngành 12 chương song ngữ (Việt–Anh):** Bao gồm CNTT, Kinh tế vi mô, Vật lý nhiệt động, Nông nghiệp bền vững ĐBSCL, Pháp luật dân sự Việt Nam, Xác suất thống kê, Truy xuất thông tin, Tâm trắc học, Đạo đức y sinh và Đồng thời cơ sở dữ liệu — kèm 16 truy vấn song ngữ có nhãn span nguồn.
- **Tập kiểm thử chèn lỗi tổng hợp 24 mẫu (`SYNTHETIC_DEFECT_INJECTION_NOT_LECTURER_GOLD`):** 12 câu chuẩn đủ 7 dạng `TYPE-01..07` + 12 câu chèn 12 dạng lỗi trọng yếu.
- **Tập dữ liệu chuẩn vàng 500 câu (`GOLD_DATASET_ANNOTATION_TEMPLATE.csv`):** Đã thiết kế phân tầng (200 Calibration / 300 Held-out Test), trạng thái **`PENDING_EXPERT_ANNOTATION`**.

## 5.2. Kết quả Thực nghiệm 1 — Document Intelligence & Knowledge Coverage (RQ1, RQ3)
- **Parsing đa định dạng:** MD 12 chương + DOCX OMML (`E = mc^2`) + TXT CP1252 xử lý trong **101.94 ms** (CPU, đỉnh RAM 3.03 MB). Khắc phục 100% lỗi AS-IS (mất OMML, hỏng `$$` 1 dòng, crash CP1252, bỏ bảng/công thức `pypdf`).
- **Độ bao phủ tri thức toàn tài liệu:** Global Knowledge Map duyệt đủ **12/12 chương (100% section coverage)** và giải Blueprint 16 câu (7 dạng, Bloom 1–4) chỉ trong **17.53 ms**, xóa bỏ triệt để điểm mù Top-8 chunk của AS-IS.

## 5.3. Kết quả Thực nghiệm 2 — Ablation 6 Chế độ RAG với `BAAI/bge-m3` CPU Thật (RQ2, RQ9)
| Chế độ (Mode) | Recall@3 | Precision@3 | MRR | nDCG@3 | Evidence Recall | Độ trễ TB (ms) | GPU VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|
| `dense_only` (`BAAI/bge-m3` CPU) | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 1.0000 | 100.31 | **0 MB** |
| `bm25_only` (Okapi BM25 Việt–Anh) | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 1.0000 | **0.81** | **0 MB** |
| `hybrid_rrf` (`k=60`) | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 1.0000 | 105.66 | **0 MB** |
| `hybrid_rerank` (lexical fallback) | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 1.0000 | 124.19 | **0 MB** |
| `hierarchical_hybrid` | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 1.0000 | 114.99 | **0 MB** |
| `hierarchical_hybrid_crag` | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 1.0000 | 121.40 | **0 MB** |

## 5.4. Kết quả Thực nghiệm 3 — Phân tích Lỗi & Vòng lặp Chất lượng QQAF 71 (RQ6)
- **Lần chạy đầu tiên trên 24 mẫu tổng hợp:** `TP = 10, FP = 0, TN = 12, FN = 2` (`Recall = 83.33%, F1 = 90.91%`). Phân tích tệp `CONFUSION_MATRIX.csv` cho thấy 2 ca `FN` (`def_07` giả mạo `empirical_difficulty` và `def_10` Bloom 6 trên MCQ) bị bỏ lọt do mã tiêu chí trong `deterministic_validator.py` (`G05`, `E02`, `G03`) chưa đồng nhất với định nghĩa điều kiện áp dụng của `qqaf_catalog.py` (`G04`, `E03`, `G07`).
- **Sau khi sửa đồng bộ trong Quality Review Loop:** **`TP = 12, FP = 0, TN = 12, FN = 0` (`Precision = 100.0%, Recall = 100.0%, F1 = 100.0%`, Wilson 95% CI cho Recall: `[75.75%, 100.0%]`)**, thời gian chạy **190.24 ms** cho 24 câu (~7.9 ms/câu).

## 5.5. Phân tích Phần Chưa Thực nghiệm Được & Threats to Validity
- **Live Ollama Dual-LLM (`Qwen3.5-4B` vs `Gemma-3-4B-IT`) & Live Docker PostgreSQL/pgvector:** Ghi nhận `NOT_MEASURED_ENV` do dịch vụ Docker Desktop và Ollama daemon tắt trên máy kiểm thử và chưa kéo 2 trọng số 4B.
- **Đánh giá của Giảng viên (Human Evaluation & Cohen's Kappa):** Ghi nhận `PENDING_EXPERT_ANNOTATION`.
- **Không tính chỉ số tâm trắc thực nghiệm (IRT/CTT/Cronbach's Alpha):** Do chưa có dữ liệu bài làm sinh viên thực tế.
- Chi tiết 4 nhóm đe dọa tính hợp lệ xem tại `docs/v3/14-benchmark/THREATS_TO_VALIDITY.md`.
