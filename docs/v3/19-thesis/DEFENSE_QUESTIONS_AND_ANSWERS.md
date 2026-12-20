# DEFENSE QUESTIONS AND ANSWERS · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# CÂU HỎI PHẢN BIỆN HỘI ĐỒNG & PHƯƠNG ÁN TRẢ LỜI DỰA TRÊN BẰNG CHỨNG (15 Q&A)

### Q1. Tại sao dùng hai mô hình LLM (Dual-LLM) thay vì một mô hình lớn hơn?
**Trả lời:** Theo nghiên cứu của Zheng et al. (2023) [S22], LLM-as-a-Judge mắc thiên kiến tự ưu ái (*self-preference bias*) khi tự đánh giá văn bản do chính mình sinh ra. Tách Model A (Generator: `Qwen3.5-4B`) và Model B (Evaluator khác họ: `Gemma-3-4B-IT`), kết hợp cô lập vật lý `BlindSolverInput` (cắt sạch đáp án) và khóa kiểm tra `assert_dual_llm_independence()`, giúp phát hiện độc lập các lỗi đáp án và mơ hồ đề bài.

### Q2. Laptop RTX 3060 chỉ có 6 GB VRAM làm sao chạy được hai LLM cùng Embedding và Reranker mà không bị OOM?
**Trả lời:** Nhờ hai quyết định kiến trúc (ADR-009 & ADR-012): (1) Chạy `BAAI/bge-m3` và Reranker hoàn toàn trên **CPU** — đã đo thật trên i7-12700H chỉ tốn `100.31 ms/query`, `304 MB` Python RAM và **0 MB GPU VRAM**; (2) Dùng `SequentialStageGPUScheduler` chạy toàn bộ lô Model A ở Stage A (`~3.3–3.8 GB VRAM @ Q4_K_M, num_ctx=4096`), gọi tường minh Ollama `keep_alive=0` nhả sạch VRAM trước khi nạp Model B ở Stage B.

### Q3. Tại sao không dùng PostgreSQL `ts_rank` có sẵn mà lại tự cài đặt Okapi BM25?
**Trả lời:** `ts_rank` của PostgreSQL không cài đặt công thức bão hòa tần suất từ ($k_1$) và chuẩn hóa độ dài tài liệu ($b$) theo Robertson–Zaragoza (2009) [S19], đồng thời thiếu cấu hình từ điển tiếng Việt chuẩn. `OkapiBM25Index` (`bm25.py`) cài đúng công thức Okapi BM25 (`k1=1.5, b=0.75`) với lập chỉ mục kép NFC + bỏ dấu (`đ->d`), đo thực tế chỉ `0.81 ms/query`.

### Q4. Vì sao dùng RRF ($k=60$) thay vì cộng tuyến tính `0.7 * cosine + 0.3 * BM25`?
**Trả lời:** Điểm cosine nằm trong $[-1, 1]$ còn điểm BM25 không bị chặn trên và biến thiên theo độ dài truy vấn; trộn tuyến tính với trọng số tùy ý thiếu cơ sở hiệu chỉnh. RRF (`1/(60 + rank)`) theo Cormack et al. (2009) [S18] bất biến thang đo và ổn định giữa các miền học liệu.

### Q5. Khung 71 tiêu chí QQAF có phải chuẩn quốc tế không? Ngưỡng 90/75 và trọng số 25/20/15/... lấy từ đâu?
**Trả lời:** Chúng tôi tuyên bố minh bạch: **QQAF V1.0 là khung đánh giá do nhóm đề tài đề xuất**, tổng hợp có truy vết từ chuẩn quốc tế [S01–S12, S27–S28] (`QQAF_CRITERIA_SOURCE_MAPPING.csv` gắn rõ từng tiêu chí là `DIRECTLY_SUPPORTED`, `ADAPTED`, `PROJECT_SPECIFIC` hay `EXPERIMENTAL`). Các trọng số và ngưỡng 90/75 là *cấu hình thực nghiệm khởi điểm* (`baseline_v1_uncalibrated`), cần hiệu chỉnh trên Calibration Set (200 câu) của Gold Dataset 500 câu.

### Q6. Nếu một câu hỏi điền khuyết tự nhập (`constructed_response`) không có phương án nhiễu thì 71 tiêu chí có chấm oan không?
**Trả lời:** Không. `applicable_criteria_for_question()` áp dụng **Applicability Matrix**, tự động gắn `NOT_APPLICABLE` cho các tiêu chí nhiễu (như `D05`, `D06`, `D09`) và loại khỏi mẫu số nhóm điểm. Nếu cả một nhóm không áp dụng, trọng số các nhóm còn lại được chuẩn hóa lại minh bạch sao cho tổng trọng số bằng 1.

### Q7. Làm sao tránh tình trạng một lỗi bị trừ điểm hai lần ở nhiều nhóm tiêu chí và tránh `UNKNOWN` bị lách thành `PASS`?
**Trả lời:** Mỗi tiêu chí thuộc một `dedup_cluster`; trong `compute_qqaf_score()`, khi nhiều tiêu chí cùng cụm đều `FAIL`/`UNKNOWN`, chỉ tiêu chí đầu tiên khấu trừ điểm tổng. Đồng thời, mọi tiêu chí áp dụng chưa có kết quả đều gán `UNKNOWN`, nhận điểm 0 và **giữ nguyên trong mẫu số** (nếu là `CRITICAL UNKNOWN` sẽ chặn ngay Hard Quality Gate).

### Q8. Nếu AI chấm đạt 100/100 điểm thì câu hỏi có tự động vào Ngân hàng câu hỏi chính thức không?
**Trả lời:** **Tuyệt đối không.** Điểm AI >= 90 và vượt Hard Quality Gate chỉ đưa câu hỏi sang `AI_VERIFIED`. Muốn đạt `COMPLETE` và kích hoạt Bank Entry `ACTIVE`, câu hỏi **bắt buộc** qua Human Review của giảng viên thuộc học phần (không phải Admin, thỏa SoD), tick đủ 7/7 checklist mặc định `False` và không có lỗi `CRITICAL`.

### Q9. Khi giảng viên phát hiện một câu hỏi trong Ngân hàng có lỗi nghiêm trọng sau khi đã dùng lập đề thi cũ thì hệ thống xử lý thế nào?
**Trả lời:** Hệ thống tách `QuestionLifecycleStatus` khỏi `BankAvailabilityStatus`. Lệnh `suspend_approved_version()` (hoặc `revoke_source_document_version()`) ngay lập tức chuyển Bank Entry sang `SUSPENDED` để chặn đưa vào mọi đề thi mới; đồng thời các đề thi đã lập trước đó sử dụng `ExamSnapshotItem` đóng băng bất biến nên lịch sử đề thi không bị phá vỡ.

### Q10. Tại sao không cho phép xuất câu hỏi Sắp xếp (`TYPE-06`) sang Moodle GIFT?
**Trả lời:** Cú pháp Moodle GIFT không có cơ chế chấm điểm thứ tự (order interaction) nguyên bản. Thay vì âm thầm chuyển đổi sang trắc nghiệm hay ghép cột làm sai lệch cách chấm điểm, `EXPORT_COMPATIBILITY_MATRIX` trả trạng thái `BLOCKED_INCOMPATIBLE` rõ ràng và khuyến nghị xuất PDF/DOCX.

### Q11. Vì sao báo cáo chấm hệ thống V3 đạt `7.85/10` thay vì `10/10`?
**Trả lời:** Theo nguyên tắc liêm chính khoa học (Section 41), điểm 10 chỉ hợp lệ khi mọi thành phần đều đã xác minh đầy đủ trên dữ liệu và hạ tầng thực. Hiện tại 182 kiểm thử tự động và đo `BAAI/bge-m3` CPU đã đạt 100%, nhưng Live Ollama Dual-LLM, Live Docker PostgreSQL (`ENV_BLOCKED`) và thẩm định 500 câu Gold Dataset bởi giảng viên (`PENDING_EXPERT_ANNOTATION`) chưa hoàn tất — nên điểm thực tế được đánh giá trung thực là `7.85/10` (tăng +3.41 điểm so với AS-IS `4.44/10`).

### Q12. Hệ thống làm gì khi yêu cầu lập Blueprint vượt quá kiến thức có trong tài liệu hoặc yêu cầu MCQ ở mức Bloom 6 (Create)?
**Trả lời:** Bộ giải CP-SAT / nguyên chính xác (`blueprint.py`) chứng minh tính bất khả thi trước khi gọi LLM, trả ngay `INFEASIBLE` (hoặc `PARTIALLY_FEASIBLE` nếu người dùng cho phép) kèm danh sách `conflicting_constraints` và `adjustment_suggestions` — tuyệt đối không bỏ ràng buộc âm thầm hay ép sinh câu kém chất lượng.

### Q13. Tại sao không đồng nhất "không tìm thấy bằng chứng" với "mệnh đề Sai"?
**Trả lời:** Về mặt nhận thức luận, việc học liệu một học phần không đề cập một sự kiện không chứng minh sự kiện đó sai trong thực tế. Vì vậy CRAG (`corrective.py`) và Stage 3 (`evidence_verifier.py`) tách biệt `INSUFFICIENT_EVIDENCE` (`B01 UNKNOWN`, chặn Gate yêu cầu bổ sung bằng chứng/xác minh) với `CONTRADICTED` (`B02 FAIL`, có bằng chứng phủ định trực tiếp).

### Q14. Tại sao giữ lại 23 màn hình React 18 JS/JSX thay vì viết lại toàn bộ bằng TypeScript/Tailwind/shadcn?
**Trả lời:** Theo quyết định `DEC-14` / `ADR-025`, hệ thống hiện có 23 màn hình và 113 bài kiểm thử unit hoạt động ổn định. Viết lại toàn bộ ("big-bang rewrite") tiềm ẩn rủi ro hồi quy lớn mà không đóng góp trực tiếp vào các lõi khoa học (Document Intelligence, Hybrid RAG, CP-SAT, Dual-LLM QQAF 71). Chúng tôi đã đưa ESLint về 0 warning, giữ build 372 ms và đề xuất lộ trình nâng cấp tăng tiến theo từng màn hình.

### Q15. Làm sao chứng minh kết quả kiểm thử và benchmark không bị ngụy tạo?
**Trả lời:** Mọi kết quả đều có mã nguồn và script tái lập công khai (`pytest tests -v`, `npm test`, `python scripts/benchmark_v3_pipeline.py`), xuất raw JSONL/CSV kèm timestamp và ghi nhận rõ cả lần chạy đầu phát hiện 2 lỗi FN (`Recall=0.8333`) trước khi sửa đồng bộ mã tiêu chí `G04/G07/E03` lên `TP=12/12`. Mọi thành phần chưa chạy được đều dán nhãn `ENV_BLOCKED` / `PENDING_EXPERT_ANNOTATION`.
