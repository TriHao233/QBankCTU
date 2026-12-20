# TECHNICAL CONTRIBUTIONS · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# TỔNG HỢP CÁC ĐÓNG GÓP KỸ THUẬT VÀ NGHIÊN CỨU (TECHNICAL CONTRIBUTIONS)

> **Nguyên tắc phân loại trung thực (Section 38):** Tách bạch rạch ròi giữa *Engineering Contribution*, *Application Contribution*, *Experimentally Demonstrated Improvement*, và *Research Hypothesis*. Không tuyên bố tính mới khoa học (*Scientific Novelty*) khi chưa đối chiếu toàn diện mọi công trình liên quan và chưa hoàn tất Gold Dataset giảng viên.

## Đóng góp 1 — Kiến trúc Hybrid Document Intelligence & Global Knowledge Map Đa ngành
- **Loại đóng góp:** *Engineering & Application Contribution* + *Experimentally Demonstrated Improvement (Local)*.
- **Problem:** AS-IS chỉ truy xuất Top-8 chunk cục bộ, hardcode ngữ cảnh CNTT và mất công thức OMML/MD/CP1252.
- **Existing Baseline:** `modules/documents/ingest/` & `question.py` AS-IS (audit 4.5/10 & 3.8/10).
- **Proposed Improvement:** `CanonicalDocument` (không tạo số trang giả, đồng bộ sửa OCR thành version mới) + `GlobalKnowledgeMap` duyệt 100% block hợp lệ + Advisory CLO tách bạch Official CLO.
- **Technical Mechanism:** `local-name()` OMML XPath, `charset-normalizer` NFC, `canonical.py`, `extractor.py`.
- **Academic Foundation:** Auer et al. (2024) [S21], Biggs (1996) [S09].
- **Implementation:** `backend/modules/documents/ingest/canonical.py`, `backend/modules/knowledge/extractor.py`.
- **Experiment & Actual Result:** 7/7 test Document Intelligence + 3/3 test Knowledge PASS; đo thật 101.94 ms parsing 3 định dạng và độ phủ **12/12 chương = 100%** đa ngành (6 lĩnh vực).
- **Limitation:** Công thức OMML ma trận 2D phức tạp chưa chuyển sang LaTeX đầy đủ; live Docling OCR `ENV_BLOCKED`.

## Đóng góp 2 — Hierarchical Hybrid RAG Việt–Anh tối ưu 0 MB VRAM kết hợp CRAG Nội bộ
- **Loại đóng góp:** *Engineering Contribution* + *Experimentally Demonstrated Improvement (Resource Efficiency)*.
- **Problem:** AS-IS không có Okapi BM25, không có RRF, lỗi bỏ dấu `đ->d`, cắt ngang trang PDF làm đứt công thức và tranh chấp VRAM trên GPU 6 GB.
- **Existing Baseline:** Dense-only ChromaDB (crash trên NumPy 2.4.6) và cắt chunk cứng tại ranh giới trang.
- **Proposed Improvement:** Structure-aware Parent-Child Chunking + Exact Okapi BM25 (`NFC + ~folded đ->d`) + `BAAI/bge-m3` trên CPU + RRF `k=60` + Bounded CRAG (<=2 vòng, phân tách `INSUFFICIENT != CONTRADICTED`).
- **Academic Foundation:** Lewis et al. (2020) [S16], Chen et al. (2024) [S17], Cormack et al. (2009) [S18], Robertson & Zaragoza (2009) [S19], Yan et al. (2024) [S23].
- **Implementation:** `backend/modules/rag/{parent_child,bm25,reranker,hybrid_v3,corrective,eval_metrics}.py`.
- **Experiment & Actual Result:** Đo thật `BAAI/bge-m3` CPU trên 16 truy vấn song ngữ: Recall@3=1.0, BM25 `0.81 ms`, Hybrid RRF `105.66 ms`, CRAG `121.40 ms`, **0 MB GPU VRAM** (304 MB Python RAM).
- **Limitation:** Tập 16 truy vấn có hiệu ứng trần; chưa tải trọng số neural `BAAI/bge-reranker-v2-m3`.

## Đóng góp 3 — CP-SAT Question Blueprint & Evidence-First Generator 7 Dạng Chuẩn hóa
- **Loại đóng góp:** *Application & Engineering Contribution*.
- **Problem:** AS-IS sinh câu không có ma trận tối ưu, thiên lệch 58.3% đáp án B, bật `keep_duplicates=True` và tự đổi mã trích dẫn sai.
- **Proposed Improvement:** Bộ tối ưu ràng buộc OR-Tools CP-SAT (+ exact integer fallback) báo `INFEASIBLE` minh bạch; 7 schema Pydantic discriminated-union (`TYPE-01..07`); cấm trích dẫn giả & trùng lặp; cân bằng vị trí đáp án tôn trọng `shuffle_locked`.
- **Academic Foundation:** Haladyna et al. (2002) [S01], NBME (2020) [S02], 1EdTech QTI 3.0 [S12], OR-Tools [S30].
- **Implementation:** `backend/modules/generation/{question_types_v3,blueprint,generator_v3}.py`.
- **Experiment & Actual Result:** 5/5 test PASS; giải Blueprint 16 câu trong <17.53 ms; đưa phân bố đáp án từ 100% B về cân bằng A/B/C/D; chặn 100% citation giả `E99` và duplicate.
- **Limitation:** Chất lượng sinh văn bản live từ `Qwen3.5-4B` chưa đo (`NOT_MEASURED_ENV`).

## Đóng góp 4 — Kiến trúc Dual-LLM Independent Evaluator, Blind Solver, Khung QQAF 71 Tiêu chí & Sequential GPU Scheduler
- **Loại đóng góp:** *Application Contribution* + *Research Hypothesis (về vượt trội E09 vs E08 trên Gold Dataset chờ thẩm định giảng viên)*.
- **Problem:** AS-IS tự sinh tự chấm, tồn tại nhánh Fake-AI heuristic, không có Blind Solver, không có rubric chi tiết và dễ OOM trên RTX 3060 6GB nếu nạp 2 LLM.
- **Proposed Improvement:** 6 giai đoạn kiểm định độc lập (khóa chéo họ `Model B != Model A`), Blind Solver cô lập vật lý DTO, SymPy math verifier, **QQAF V1.0 71 tiêu chí** với Applicability Matrix, `UNKNOWN != PASS`, `dedup_cluster`, Hard Quality Gate, Refinement có mục tiêu <= 2 vòng, và `SequentialStageGPUScheduler` (`keep_alive=0`).
- **Academic Foundation:** Zheng et al. (2023) [S22], Haladyna [S01], NBME [S02], AERA/APA/NCME [S03], Anderson & Krathwohl [S07], Meurer et al. SymPy [S29].
- **Implementation:** `backend/modules/evaluation/{qqaf_catalog,deterministic_validator,blind_solver,evidence_verifier,scoring_engine,refinement,gpu_scheduler}.py`.
- **Experiment & Actual Result:** 7/7 test PASS; trên 24 mẫu chèn lỗi tổng hợp đạt `TP=12/12, FP=0, F1=1.0` (~7.9 ms/câu deterministic+gate) sau khi Quality Loop sửa lỗi lệch ID `G04/G07/E03`.
- **Limitation:** Gold Dataset 500 câu đang `PENDING_EXPERT_ANNOTATION`; live Ollama Dual-LLM `NOT_MEASURED_ENV`.

## Đóng góp 5 — Quản trị An toàn Bảo mật 6 Lớp, State Machine Hai Trục & Exam Snapshot Governance
- **Loại đóng góp:** *Engineering & Application Contribution*.
- **Problem:** AS-IS đạt 2.8/10 bảo mật (`SEC-01..12`), 5 route duyệt lỗi, Admin/tác giả có thể vượt quy trình và xuất đề dễ XSS/mất ngữ nghĩa chấm.
- **Proposed Improvement:** Vá trọn bộ `SEC-01..12`, tách `QuestionLifecycleStatus` với `BankAvailabilityStatus`, bắt buộc 7 checklist mặc định `False` + SoD + optimistic lock + thu hồi nguồn tức thời, Exam Snapshot bất biến + Safe Shuffle bijection + `EXPORT_COMPATIBILITY_MATRIX`.
- **Academic Foundation:** OWASP API/LLM Top 10 [S27], NIST AI RMF [S28], ISO/IEC/IEEE 29148 [S26].
- **Implementation:** `backend/core/security.py`, `backend/core/pg_queue.py`, `backend/modules/questions/state_machine_v3.py`, `backend/modules/exams/blueprint_v3.py`.
- **Experiment & Actual Result:** 13 security/workflow tests + 4 queue/pgvector tests + 3 review/exam tests = 100% PASS; điểm bảo mật tăng từ `2.8/10` lên `8.5/10`.
- **Limitation:** Cần bổ sung DAST và live PostgreSQL integration test trên môi trường có Docker/TLS.
