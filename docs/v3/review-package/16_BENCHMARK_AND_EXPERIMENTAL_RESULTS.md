# 16 BENCHMARK AND EXPERIMENTAL RESULTS

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

Cohort mới có 4 vòng × 2 ngôn ngữ × 7 dạng. Lấy nháp hợp lệ đầu tiên của từng ô theo thứ tự sinh, không chọn theo điểm. Cả hai model dùng cùng 14 nháp. Tất cả 44 nháp được Gemma kiểm định. 10 LLM_ERROR gồm các lần gián đoạn hoặc timeout. Không gán nguyên nhân OOM khi thiếu log. Những lượt không có đầu ra vẫn nằm trong mẫu số. Bộ cũ thiếu dữ liệu không được suy diễn thành mẫu mới.

CI tỷ lệ tạo nháp là 44/56 (78.6%, Wilson 95% 66.2%–87.3%). Hồ sơ Gemma đầy đủ 0/44 (0.0%, Wilson 95% 0.0%–8.0%). p95 thời gian sinh ghi nhận 37644.58 ms. TTFT là ước lượng theo load và prompt. Các lần dùng lại cùng tài liệu có tương quan, CI chỉ mang tính mô tả. Số câu AI_VERIFIED trên giờ quan sát bằng 0. Chưa thể đo FAR, FRR, độ chính xác và hiệu quả cải thiện với chuyên gia.

Bộ nhớ lấy mẫu trên host từ 2026-12-18T03:22:03.2543824Z tới 2026-12-18T09:18:16.3051747Z, có khoảng gián đoạn. Đỉnh ghi nhận 15.41 GiB host và 7.54 GiB WSL, VRAM 5116 MiB. Không có bộ đo liên tục cho mọi lượt. Không ép hai model cùng cư trú khi tổng nhu cầu vượt mức an toàn. Chưa đủ dữ liệu để chứng nhận SLO dài hạn.

Dedup calibration 36 cặp, hybrid đạt recall 12/18 và gộp nhầm 2/18 với cấu hình benchmark. Thử thách tách biệt 12 cặp dùng runtime 0,88 cho cosine và RapidFuzz 90. TP=3, FP=3, FN=3, TN=3. Precision và recall đều 50%. Lỗi với phủ định, thay thao tác và thay mục tiêu. Chưa có cơ sở thay ngưỡng trên chính tập kiểm tra.

| ID | Phạm vi bắt buộc | Trạng thái | Chọn | Dữ liệu và giới hạn |
| --- | --- | --- | --- | --- |
| EXP-01 | pgvector exact/HNSW vs Qdrant: giữ kết quả 2000 vectors/60 queries nếu reproducible; thêm scoped filtered recall/scale nếu cần, chọn pgvector hiện tại. | DECISION_VERIFIED | pgvector | EXP01_EXP02_INFRA_RESULTS + inventory.plan. 2.000 vector và 60 truy vấn cũ. Truy vấn nhỏ có lọc dùng quét tuần tự. Chưa suy rộng HNSW. |
| EXP-02 | PG fenced queue vs Celery+Redis hoặc mature equivalent với cùng handler, persistence, retries và fault workload. RPUSH/LPOP không phải Celery; không so ops/s với jobs/s. Giữ PG nếu correctness/recovery đạt, không đổi chỉ vì throughput. | PASS | PostgreSQL | queue. Mỗi hệ chạy 2 × 24 tác vụ, lỗi tạm ở 0, 8, 16. Cùng SHA, PG 5,262 và 5,263 s, Celery 5,176 và 5,118 s. Giữ PG để tránh hai nơi quản lý trạng thái. |
| EXP-03 | OCR thật Docling-supported/Tesseract/PaddleOCR VI/EN transcript. Tách khỏi parsing. | FAIL | Tesseract vie+eng qua Docling | ocr, mixed, paddle, ocr-log. PaddleOCR tốt hơn ở tiếng Anh, CER tiếng Việt trên 20%. Không bên nào giữ nguyên công thức trên mẫu thử. |
| EXP-04 | Docling vs native format-specific vs hybrid trên cùng PDF/DOCX/MD/TXT; preserve layout/tables/formulas/code/source locators. | PASS | Native + OCR có chọn lọc | parser. 4 định dạng × 5 chi tiết, mỗi nhánh 20/20, Docling HTTP 200. Mẫu đơn giản chưa chứng minh tái tạo bố cục phức tạp. |
| EXP-05 | BGE-M3 vs ít nhất một multilingual dense model nhỏ khả thi; HashDense chỉ sanity baseline, không đủ đối chứng. | PASS | BGE-M3 | bge, e5. 77 và 74 lượt đúng đầu tiên trên 80. Hai vòng, 25 truy vấn âm riêng. |
| EXP-06 | Okapi BM25 vs BGE-M3 sparse thật (lexical_weights), cùng labels; không thay sparse bằng dense. | DECISION_VERIFIED | BM25 + RRF | bge. Sparse 76/80 hơn BM25 72/80, chưa có lợi ích downstream hoặc bộ nhớ đủ thuyết phục để thay hệ đã chốt. |
| EXP-07 | None vs always-on vs adaptive; reuse 105-query results. Always-on được chọn; adaptive kích hoạt 92.5%, MRR tương đương và chậm hơn. Không cần tối ưu adaptive vô hạn. | DECISION_VERIFIED | Rerank luôn bật | EXP05_TO_09_RAG_105Q_BENCHMARK. Adaptive kích hoạt 92,5%, không có lợi về tốc độ. Loại khỏi mặc định. |
| EXP-08 | Fixed vs structure-aware không phân cấp vs parent-child, token budgets ngang nhau. | DECISION_VERIFIED | Parent–child | ablation. Cùng ngân sách 64 từ tách khoảng trắng. Phép đo tìm lại mệnh đề, chưa đo chất lượng trả lời. |
| EXP-09 | Naive/direct/dense/BM25/hybrid/hierarchical/corrective ablation; đo retrieval AND downstream evidence/answer/valid yield, negative cases. | FAIL | Hybrid corrective | ablation. Có mẫu âm và 27 phản hồi Qwen ở answer-probe. 0/18 câu có đáp án đạt cả điều kiện nội dung và trích dẫn. Chưa có yield câu thi đủ QQAF từng nhánh. |
| EXP-10 | Qwen3.5 4B vs Qwen3 8B trên cùng slots; reuse 14+14 và 56 attempts, bổ sung paired quality labels nếu có. Speed/yield chỉ engineering evidence, không xác nhận expert accuracy. | DECISION_VERIFIED | Qwen3.5 4B | EXP10_GENERATOR và cohort. Đối chứng cũ 14+14, mẫu mới 56. Chưa có nhãn chuyên gia. |
| EXP-11 | BẮT BUỘC: Gemma 3 4B vs ít nhất một feasible evaluator khác họ Generator (ví dụ Llama-family 3B/8B quantized hoặc Phi-family nhỏ nếu model card/license/VI/EN/6GB phù hợp; xác minh chính xác tên/digest trước tải). Cùng fixed drafts + evidence + rubric + blind DTO, không dùng Qwen Generator tự chấm làm official candidate. Đo critical recall, FAR/FRR, accepted-set error, evidence, completion/errors, latency/RAM/VRAM, VI/EN và 7 types. Blueprint/export chuyển mã test riêng P0-C, không EXP-11. | FAIL | Giữ Gemma 3 4B tạm thời | gemma3, llama, blind. Không bên nào cho hồ sơ toàn vẹn trên 14 cặp. Llama ít lỗi kỹ thuật hơn. Không kết luận Gemma tốt hơn. |
| EXP-12 | Giữ 36-pair comparison, bổ sung hard negatives/different CLO, cải thiện recall 66.7%, false merge 2/18; split calibration/test. | FAIL | SHA-256, RapidFuzz, BGE-M3 | dedup. Chưa đạt mục tiêu giảm gộp nhầm, chưa thay ngưỡng dựa trên tập kiểm tra. |
| EXP-13 | Single-pass vs independent multistage vs grouped QQAF; giữ per-claim NLI benchmark là subexperiment, không thay toàn bộ EXP-13. Official luôn blind independent. | FAIL | Kiểm định độc lập nhiều bước | modes. Hai ca TYPE-03. Dự đoán verdict đơn lẻ thiếu lý do, không đủ điều kiện thay báo cáo nhóm. |
| EXP-14 | Resident vs sequential/batched vs bounded residency khả thi, full Docker. Không load hai LLM vào GPU nếu known infeasible; ghi infeasible bằng memory budget/test an toàn. Đo host RAM/WSL/container RAM, peak VRAM, model residency, OOM/restarts, useful verified questions/hour. | FAIL | Nạp tuần tự và gỡ có kiểm tra | resources, bounded. Có gián đoạn, chưa đủ bằng chứng ổn định dài hạn. Không ép hai model cùng GPU. |
| EXP-15 | Giữ Keycloak vs local OIDC resource data, bổ sung protocol/security/account lifecycle tests. Local only demo; production IdP không phải winner đã nghiệm thu. | DECISION_VERIFIED | OIDC demo | EXP15_IDP_KEYCLOAK_VS_LOCAL_OIDC, protocol. IdP trường chưa được cấp, chưa nghiệm thu vòng đời tài khoản thật. |


| Dạng | Lượt | Nháp | LLM_ERROR | Schema | Trùng | Gemma lỗi | Gemma thiếu |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-01 | 8 | 7 | 1 | 0 | 0 | 7 | 0 |
| TYPE-02 | 8 | 5 | 3 | 0 | 0 | 5 | 0 |
| TYPE-03 | 8 | 7 | 1 | 0 | 0 | 6 | 1 |
| TYPE-04 | 8 | 7 | 1 | 0 | 0 | 6 | 1 |
| TYPE-05 | 8 | 4 | 2 | 1 | 1 | 3 | 1 |
| TYPE-06 | 8 | 7 | 1 | 0 | 0 | 7 | 0 |
| TYPE-07 | 8 | 7 | 1 | 0 | 0 | 7 | 0 |


| Model | N | Lỗi | Thiếu | p95 giây | Theo ngôn ngữ |
| --- | --- | --- | --- | --- | --- |
| Gemma 3 / cặp | 14 | 12 | 2 | 100.36 | {'vi EVALUATION_ERROR': 6, 'vi EVALUATION_INCOMPLETE': 1, 'en EVALUATION_ERROR': 6, 'en EVALUATION_INCOMPLETE': 1} |
| Llama 3.2 / cặp | 14 | 4 | 10 | 79.19 | {'vi EVALUATION_ERROR': 1, 'vi EVALUATION_INCOMPLETE': 6, 'en EVALUATION_INCOMPLETE': 4, 'en EVALUATION_ERROR': 3} |
| Gemma 3 / tất cả | 44 | 41 | 3 | 95.78 | {'vi EVALUATION_ERROR': 19, 'vi EVALUATION_INCOMPLETE': 2, 'en EVALUATION_ERROR': 22, 'en EVALUATION_INCOMPLETE': 1} |


| Lượt | Ngôn ngữ | Nhánh | Giây | Kết quả |
| --- | --- | --- | --- | --- |
| 3 | vi | independent_grouped | 46.32 | EVALUATION_INCOMPLETE |
| 3 | vi | single_pass | 9.95 | 71 verdict, thiếu hồ sơ |
| 3 | vi | after_independent_checks | 9.2 | 71 verdict, thiếu hồ sơ |
| 10 | en | independent_grouped | 44.86 | EVALUATION_INCOMPLETE |
| 10 | en | single_pass | 10.17 | 71 verdict, thiếu hồ sơ |
| 10 | en | after_independent_checks | 9.36 | 71 verdict, thiếu hồ sơ |


| Ngôn ngữ | DPI | PSM | CER | WER | Đúng công thức | Đúng code |
| --- | --- | --- | --- | --- | --- | --- |
| vi | 120 | 3 | 0.15139442231075698 | 0.25 | False | False |
| vi | 120 | 6 | 0.0398406374501992 | 0.171875 | False | False |
| vi | 300 | 3 | 0.027888446215139442 | 0.125 | False | False |
| vi | 300 | 6 | 0.043824701195219126 | 0.171875 | False | False |
| en | 120 | 3 | 0.036290322580645164 | 0.2 | False | False |
| en | 120 | 6 | 0.036290322580645164 | 0.2 | False | False |
| en | 300 | 3 | 0.024193548387096774 | 0.14 | False | False |
| en | 300 | 6 | 0.028225806451612902 | 0.18 | False | False |


### PaddleOCR 2.9.1 trên cùng ảnh

| Ngôn ngữ | DPI | CER | WER | Đúng công thức | Đúng code |
| --- | --- | --- | --- | --- | --- |
| en | 120 | 0.012096774193548387 | 0.08 | False | False |
| en | 300 | 0.016129032258064516 | 0.08 | False | True |
| vi | 120 | 0.21115537848605578 | 0.609375 | False | True |
| vi | 300 | 0.20318725099601595 | 0.609375 | False | True |


| Lượt | Cách xếp hạng | Có đáp án | Đúng @1 | MRR |
| --- | --- | --- | --- | --- |
| bge | bge | 80 | 77 | 0.9812 |
| bge | sparse | 80 | 76 | 0.9604 |
| bge | bm25 | 80 | 72 | 0.9347 |
| bge | rrf | 80 | 77 | 0.9792 |
| e5 | e5 | 80 | 74 | 0.9573 |
| e5 | bm25 | 80 | 72 | 0.9347 |


| Cách | Đủ nguồn /80 | Từ chối /25 | Tổng |
| --- | --- | --- | --- |
| bge | 80 | 0 | 105 |
| bm25 | 77 | 1 | 105 |
| corrective_proxy | 70 | 23 | 105 |
| direct | 0 | 25 | 105 |
| fixed | 11 | 1 | 105 |
| flat | 20 | 1 | 105 |
| naive | 8 | 0 | 105 |
| parent_child | 76 | 1 | 105 |
| rrf | 79 | 0 | 105 |


### Qwen và câu trả lời có dẫn chứng

| Chiến lược | Chỉ số | Từ chối | Từ khóa tham chiếu | Có nguồn | Đạt quy tắc kỹ thuật | ms |
| --- | --- | --- | --- | --- | --- | --- |
| direct | 0 | True | False | False | False | 5435.61 |
| naive | 0 | True | True | False | False | 659.85 |
| fixed | 0 | True | False | False | False | 593.34 |
| flat | 0 | True | False | False | False | 562.6 |
| parent_child | 0 | True | False | False | False | 563.78 |
| bge | 0 | True | False | False | False | 593.81 |
| bm25 | 0 | True | False | False | False | 546.66 |
| rrf | 0 | True | False | False | False | 518.59 |
| corrective_proxy | 0 | True | False | False | False | 501.04 |
| direct | 6 | True | True | False | False | 751.11 |
| naive | 6 | True | False | False | False | 489.78 |
| fixed | 6 | True | False | False | False | 530.35 |
| flat | 6 | True | False | False | False | 578.76 |
| parent_child | 6 | True | False | False | False | 462.01 |
| bge | 6 | True | False | False | False | 498.35 |
| bm25 | 6 | True | False | False | False | 486.96 |
| rrf | 6 | True | False | False | False | 517.65 |
| corrective_proxy | 6 | True | True | False | False | 722.32 |
| direct | 80 | True | True | False | True | 538.75 |
| naive | 80 | True | True | False | True | 516.06 |
| fixed | 80 | True | True | False | True | 660.83 |
| flat | 80 | True | True | False | True | 696.4 |
| parent_child | 80 | True | True | False | True | 584.68 |
| bge | 80 | True | True | False | True | 586.55 |
| bm25 | 80 | True | True | False | True | 641.2 |
| rrf | 80 | True | True | False | True | 599.22 |
| corrective_proxy | 80 | True | True | False | True | 616.56 |

Cả 27 phản hồi có cờ abstain. Ba phản hồi vừa từ chối vừa trả lời, không có trích dẫn đạt quy tắc cho 18 trường hợp có đáp án. 9/9 ca âm có cờ từ chối. Đây là thí nghiệm chẩn đoán 3 truy vấn × 9 cách, không suy ra accuracy chung. Xem ACT-09 và raw.answer-probe.

# Thử nghiệm kỹ thuật V3.1

Các nguồn và nhãn do tác giả kịch bản tạo, tách khỏi gold của giảng viên. Giữ nguyên cấu hình khi chênh lệch Recall@1 và MRR dưới 0,02 hoặc thiếu bằng chứng an toàn. Không tối ưu trên mẫu kiểm tra. Mất nguồn, trả sai quyền, bỏ qua gate hoặc sai tính điểm loại phương án trước khi xét tốc độ.

* EXP-02 kiểm tra hai vòng, mỗi vòng 24 tác vụ tuần tự mỗi hệ, lỗi tạm thời ở chỉ số 0, 8, 16 và chờ 5 giây. Kỳ vọng cùng 24 hash. Không suy rộng về HA.
* EXP-03/04 dùng transcript xác định trước bằng Unicode, số và đơn vị, bảng, công thức, hai ngôn ngữ. Kỳ vọng văn bản gốc chính xác hơn OCR. Đo khoảng cách Levenshtein trên ký tự và từ sau gộp khoảng trắng.
* EXP-05/06 dùng lại 20 đoạn và 80 truy vấn có nhãn cùng 25 câu ngoài phạm vi. E5 dùng prefix và average pooling. BGE-M3 dùng CLS và trọng số từ vựng ReLU tối đa từng token. Đo rank đoạn nguồn, MRR và Recall@1, ghi riêng negative. Không xem top 1 là bằng chứng trả lời đúng.
* EXP-08/09 dùng chính các đoạn trên. Ngân sách truy hồi 64 token cách nhau bằng khoảng trắng. Kiểm tra tìm lại mệnh đề nguyên văn, không thay thế đánh giá câu trả lời tự do.
* EXP-10/11 theo cohort_v31.py và evaluate_v31.py. 4 vòng × 2 ngôn ngữ × 7 dạng. Cặp đầu tiên hợp lệ trong từng ô, không chọn theo điểm. Model mặc định chấm toàn bộ draft. Raw checkpoint theo attempt_index. Cùng corpus tự biên soạn, không có nhãn chuyên gia. Không trộn lượt này với UI hay dữ liệu cũ.
* EXP-12 giữ 36 cặp cũ làm calibration, kiểm tra mới bằng hard negatives khác mục tiêu với ngưỡng nguyên bản. EXP-13 chỉ so sánh cơ chế chấm trên cùng câu, không chuyển pipeline runtime sang tự chấm. EXP-14 ưu tiên an toàn RAM, ghi lỗi kết nối, không cưỡng ép OOM. EXP-15 chỉ thử OIDC demo.

Quyết định EXP-02 giữ PostgreSQL. Bốn vòng đều cho cùng 24 SHA-256. Khoảng chờ retry chi phối độ trễ. Chênh lệch dưới 3% không đủ lý do thêm broker. Celery 5.5.3 và Redis 7.4.11 chỉ dùng cho phép so sánh này. Chưa thử crash của broker trong phép đo cặp.

## Quyết định truy hồi và chấm

ACT-05/06. BGE-M3 CLS 77/80, E5 Small 74/80, sparse M3 76/80, BM25 72/80, RRF 77/80. Khác biệt giữa sparse và BM25 trên bộ tự tạo chưa chứng minh lợi ích trên câu hỏi cuối, đặc biệt với tập âm. Giữ BGE-M3 dense, BM25 và RRF. Tệp bge.json và e5.json có hai lượt chạy, mỗi lượt 105 truy vấn. Tải lại bằng fetch_v31_comparators.py. Dùng retrieval_v31.py e5 hoặc bge trong image backend với /cmp là thư mục tải tạm, /hf là volume HF, /out là thư mục kết quả.

ACT-11. Llama không có báo cáo hoàn chỉnh trên 14 ô. Giữ Gemma mặc định tạm thời, không chứng nhận chất lượng. scripts/benchmarks/paired_v31.patch phục dựng trình chấm của đợt đối chứng trong bản sao tạm, tuyệt đối không áp dụng vào runtime. Sau gián đoạn, tiếp tục từ file JSONL bằng evaluate_v31.py gemma3 --batch-size 2. Bộ điều khiển gỡ model đã chuyển từ yêu cầu ngoài tiến trình sau mỗi ba câu sang gỡ có xác nhận ở biên hai câu. Không khẳng định phép đo thời gian thuần đồng nhất. Các dòng thiếu phản hồi ở cohort.jsonl không gán telemetry của lượt trước. Ghi riêng kiểm thử schema ràng buộc verdict với ordinal_score sau đối chứng.


ACT-03. So sánh bổ sung sau khi đo Tesseract. PaddleOCR 2.9.1, PaddlePaddle 2.6.2, lang vi dùng PP-OCRv3 Latin trên cả bốn ảnh. Ảnh giống mã tạo ở ocr_v31.py, không cân chỉnh theo kết quả. Tên và digest lưu tại paddle.json. Cần preload libz, OMP_NUM_THREADS=1 và SciPy 1.14.1 trong container tạm, vì thử import trước đó lỗi liên kết và dừng tiến trình. Thời gian Paddle sau nạp model không so trực tiếp với thời gian khởi động kèm tesseract. Ưu tiên an toàn văn bản tiếng Việt và công thức, giữ Tesseract có cách ly.

ACT-09. Chạy ablation_v31.py --answer trên các dòng 0, 6, 80. Chọn một truy vấn cơ bản, một ca BGE xếp sai vị trí đầu và một truy vấn âm. Đây là mẫu chẩn đoán sau khi xem xếp hạng, không đại diện 105 truy vấn. Dùng cùng budget 64 từ và cùng Qwen ở chín nhánh. Yêu cầu LIFO và O(1) hoặc Queue, trích nguyên văn ít nhất tám ký tự, không từ chối. Truy vấn âm kiểm tra cờ từ chối riêng. Không thay kiểm định QQAF bằng cách này.

## Kiểm tra sau dọn tài nguyên

Mỗi lượt dùng PostgreSQL 17 riêng. Tạo DB qbankctu_v31_e2e trống, khôi phục bản sao lưu đã xác nhận, dùng volume riêng qbankctu_v31_test_artifacts cho /app/artifacts và sao chép từ volume nguồn chỉ đọc. Đặt POSTGRES_DB của auth, migrate, backend và worker về qbankctu_v31_e2e qua Compose override tạm, chạy bootstrap và kiểm tra DSN đích cùng mount trước khi gửi yêu cầu. Kiểm tra hash 17 bảng bằng snapshot_v31.py, kiểm tra các tham chiếu CAS bằng inventory_v31.py với nhãn bắt đầu bằng isolated. Không cấp mã truy cập cho URL ngoài loopback.

Chạy từ thư mục dự án trong phiên riêng với E2E_PASSWORD của tài khoản demo trong bộ nhớ tiến trình. Những lệnh này sửa dữ liệu thử và ghi đè kết quả cùng tên. Giữ bản sao kết quả từng lần nếu tái lập.

~~~~powershell
python scripts/benchmarks/run_playwright_mutation_e2e.py --release --security --load --ocr
python scripts/benchmarks/live_db_v31.py --release
~~~~

Admin sử dụng kịch bản admin_v31.py riêng. Hai lần kiểm tra lại dùng --recheck --postfix cho TYPE-03 và --recheck --order cho TYPE-01. Mỗi lần gắn E2E_DOCUMENT_VERSION và E2E_REVISION_ID theo tài liệu và câu hỏi vừa tạo. Đợi worker kết thúc trước khi dùng live_db_v31.py với cờ tương ứng. Snapshot sau chứa snapshot trước, phải lấy hiệu theo ID của evaluation_runs. So sánh nội dung bằng content_sha256. Chỉ tính một lần sinh câu cho mỗi question_id.

Lượt accept dùng lại bản phục hồi ban đầu trong DB trống với build sau sửa quy tắc D15 và khôi phục báo cáo khi tạo đề. Tách biệt với chuỗi release, postfix, order. Các lệnh theo thứ tự sau.

~~~~powershell
python scripts/benchmarks/run_playwright_mutation_e2e.py --final --accept --security --load --ocr
python scripts/benchmarks/live_db_v31.py --accept
python scripts/benchmarks/snapshot_v31.py accept-before qbankctu_v31_e2e
python scripts/benchmarks/inventory_v31.py isolated-accept-before
docker compose restart postgres backend worker
~~~~

Chờ ba dịch vụ healthy rồi lặp lại hai lệnh kiểm tra với hậu tố after. Chỉ dọn bản thử sau khi sao lưu bằng chứng, kiểm tra hash và xác nhận không có job hoạt động. Khôi phục Compose mặc định, kiểm tra qbankctu cùng CAS gốc. Pytest dùng TEST_DATABASE_URL trỏ đến qbankctu_v31_test tách biệt. Test giao dịch sử dụng dữ liệu do test kiểm soát và không được cộng vào số câu chấm thật hay nhãn giảng viên.


Hai giảng viên độc lập chấm ẩn danh trên tài liệu nguồn, không xem dự đoán của AI. Lưu nhãn riêng kèm lý do và ID, chuyển bất đồng cho người phân xử. Đóng băng theo cụm tài liệu, tách 200 hiệu chuẩn và 300 giữ lại trước khi đánh giá. Cần 250 hợp lệ và 250 lỗi theo phân tầng đã đăng ký. Tệp BLIND_CANDIDATES.csv chỉ có 44 nháp kỹ thuật từ một corpus, không đủ cho cách chia này.

Dương tính là câu lỗi. FAR = FN/(TP+FN), FRR = FP/(FP+TN), lỗi trong tập nhận = FN/(TN+FN). Báo tử số, mẫu số và Wilson 95% cho từng tỷ lệ. Tách lỗi kỹ thuật khỏi ma trận. Báo κ người–người và AI–người riêng, mục tiêu ≥0,80. Chưa có nhãn, các tỷ lệ trên và độ khó thực nghiệm đều NOT_MEASURED. E01–E08 gồm sinh trực tiếp, RAG, RAG nâng cao, tự chấm đối chứng, kiểm định độc lập, QQAF, sửa và duyệt giảng viên.

## Dữ liệu lịch sử tách riêng


~~~~json
{
  "EXP01_EXP02_INFRA_RESULTS": {
    "run_timestamp_utc": "2026-12-17T13:19:34.128162+00:00",
    "docker_engine": "Docker Desktop 29.9.2 (WSL2 7.65 GiB)",
    "exp01_vector_db": {
      "experiment_id": "EXP-01",
      "dataset": {
        "vectors": 2000,
        "dim": 1024,
        "subjects": 5,
        "queries": 60,
        "top_k": 10
      },
      "pgvector_exact": {
        "insert_sec": 3.31,
        "filtered_recall_at_10": 1.0,
        "cross_subject_leaks": 0,
        "latency": {
          "p50_ms": 1.882,
          "p95_ms": 2.736,
          "mean_ms": 2.004
        },
        "container_mem": "92.36MiB / 7.651GiB"
      },
      "pgvector_hnsw": {
        "index_build_sec": 0.319,
        "iterative_scan_strict_order": true,
        "filtered_recall_at_10": 1.0,
        "cross_subject_leaks": 0,
        "latency": {
          "p50_ms": 1.82,
          "p95_ms": 2.079,
          "mean_ms": 1.916
        },
        "container_mem": "92.36MiB / 7.651GiB",
        "explain_analyze_sample": "Limit  (cost=37.02..37.05 rows=10 width=19) (actual time=1.133..1.135 rows=10 loops=1)\n  Buffers: shared hit=1348 read=2\n  ->  Sort  (cost=37.02..38.02 rows=400 width=19) (actual time=1.132..1.133 rows=10 loops=1)\n        Sort Key: ((embedding <=> '[0.019536,-0.027814,0.025579,0.030355,-0.046948,-0.044731,0.003378,-0.009304,0.012052,-0.020178,0.021417,0.02278,-0.000975,0.043155,0.018039,-0.022526,0.014511,-0.029675,0.02572,-0.009428,-0.016239,-0.03244,0.043231,0.002471,-0.018251,-0.012895,0.009168,0.01587,-0.001077,0.006401,0.059616,0.000602,-0.006434,-0.020781,0.026943,0.033174,-0.012484,-0.029173,-0.025253,0.028256,0.027113,0.017708,-0.020131,0.025043,0.003449,0.019695,0.042729,-0.003195,0.019041,0.00815,0.022561,0.029184,-0.043214,-0.005862,-0.012367,-0.01993,-0.027353,0.029422,-0.027734,0.030967,-0.056318,-0.005839,-0.004433,0.01528,0.014716,0.019041,-0.012331,-0.011139,0.015461,0.002141,-0.045856,-0.037729,-0.012364,0.019135,0.002168,0.020992,-0.003314,0.01145,0.011593,-0.010971,0.020372,-0.03026,-0.013296,-0.008476,-0.048304,0.002865,-0.010451,0.006908,0.013023,0.012475,0.016094,0.00667,-0.012367,0.005589,-0.048016,-0.044925,-0.033481,-0.032893,0.002273,-0.033776,-0.022799,0.043275,-0.008141,0.016311,-0.023042,-0.00429,-0.054355,-0.019927,0.032376,-0.048308,0.007633,0.01883,-0.01653,-0.03355,0.006135,-0.002572,0.001279,-0.002671,0.069316,0.001206,-0.037639,0.002877,0.008127,0.043776,0.030767,0.013258,0.053083,-0.018527,-0.028462,-0.034389,-0.014756,-0.032362,0.025675,-0.007168,-0.045972,-0.02038,0.009676,0.030829,0.05685,0.08921,0.019502,-0.028893,-0.0742,0.015699,-0.024703,-0.014217,-0.019118,0.001526,0.033968,0.007758,-0.011005,-0.034948,-0.051657,-0.007212,-0.000615,0.050658,0.007315,0.025925,-0.022818,-0.054904,-0.027846,-0.021871,0.06582,-0.023445,0.02549,-0.036035,0.034075,0.007608,-0.017067,-0.004029,-0.020625,0.025153,-0.005409,-0.041767,-0.041061,-0.012858,0.039433,-0.006293,0.007688,0.016445,0.047824,0.004377,-0.018816,0.017794,0.023676,0.046719,0.018266,-0.036249,-0.048029,0.058423,0.036876,-0.007434,-0.017936,0.060961,-0.042108,-0.022875,0.022409,-0.009949,-0.004687,-0.006566,0.019131,0.049828,0.014522,0.015229,-0.063498,-0.000737,-0.032496,-0.037371,-0.022704,-0.013807,0.031344,-0.046293,-0.000331,-0.001596,-0.003491,0.032032,0.019503,0.029988,0.007463,-0.026809,-0.009646,0.003963,0.011635,-0.029371,0.005206,0.006264,0.07439,0.071911,-0.018049,-0.004629,-0.044729,-0.014676,0.015416,0.034254,-0.010676,-0.019622,-0.073657,-0.010305,-0.035471,-0.019366,-0.031381,-0.001184,-0.059563,-0.037022,0.07011,-0.030039,-0.028576,0.0427,0.087374,-0.028633,-0.010271,0.010438,0.063735,-0.036685,-0.019647,0.024504,0.010738,-0.0113,-0.015296,-0.047315,-0.004942,-0.003891,-0.006193,-0.009158,0.028663,0.034576,0.007103,0.010559,0.008189,-0.007245,-0.019668,0.009572,-0.005914,0.052688,0.06156,0.001857,-0.011518,-0.033058,0.030938,7.6e-05,0.018794,-0.062494,0.026435,0.013296,-0.030746,-0.006052,0.016739,-0.009188,-0.008353,0.002913,-0.010107,0.005942,0.04372,-0.081461,-0.005731,0.011714,0.000676,-0.01128,-0.058052,-0.005597,0.050932,-0.052288,0.025367,-0.014097,-0.000102,-0.031913,-0.000195,0.034504,0.022182,0.057995,0.03675,0.019281,0.038536,-0.000842,0.023803,-0.019677,0.008711,-0.011943,0.030509,-0.025059,0.028046,0.00367,0.035302,0.024869,0.062253,0.026507,-0.049833,-0.003878,-0.042702,-0.019146,0.059483,0.015395,-0.031923,-0.041152,-0.009495,-0.041463,-0.007763,0.012357,0.021877,0.016559,-0.071294,0.00025,-0.006172,0.001054,0.042172,-0.079259,-0.022199,0.014231,-0.048425,0.039473,0.009635,0.029879,-0.031301,0.022208,0.036244,-0.014036,0.003576,0.004048,-0.018618,-0.00097,-0.008476,0.01224,0.030029,-0.03566,0.002419,0.039727,-0.029651,-0.028805,0.011163,0.020139,-0.011291,0.05264,0.011264,0.036315,0.028574,0.080814,-0.013246,-0.063376,0.048386,-0.017944,-0.008935,0.033263,-0.046113,-0.038676,-0.027687,-0.021396,-0.011069,0.007927,0.003677,-0.041736,-0.080218,-0.003309,-0.015194,0.012091,0.031683,0.009055,0.023981,0.005142,0.004754,-0.026639,0.00042,0.011173,0.03023,-0.004642,0.015573,0.004566,-0.004009,0.034108,-0.056796,-0.043309,-0.044152,-0.058755,-0.015883,0.031061,-0.019564,0.022385,0.041708,0.038574,0.003165,0.030849,0.018532,-0.037384,-0.013767,-0.048678,-0.010079,-0.019423,0.026106,0.048347,-0.054857,0.01731,-0.027351,0.002593,-0.008003,-0.06803,0.034727,-0.021057,-0.018383,-0.042345,-0.012947,0.002822,-0.017231,0.014978,0.006512,0.031757,-0.013435,-0.053762,0.041149,-0.01224,0.027588,0.004987,-0.011615,0.017565,0.060713,0.066656,0.005046,-0.007268,0.022461,-0.020012,0.007936,0.011221,0.016728,-0.031529,-0.044191,-0.06383,-0.03767,-0.016062,-0.014566,0.055212,0.036193,-0.031282,0.004218,-0.004462,-0.005911,0.000511,0.015645,-0.000863,0.041965,-0.035859,-0.012385,0.071537,0.01905,0.062476,-0.000611,0.01445,0.000912,-0.002282,-0.015486,0.012909,-0.02476,0.023133,0.032544,0.007902,-0.008203,0.011067,-0.008952,0.036262,-0.060541,-0.008339,-0.071699,-0.051062,0.045781,0.020654,-0.008377,-0.047082,-0.08959,-0.008284,0.082633,0.019261,-0.023075,0.011121,-0.039601,0.004006,0.011812,-0.006896,0.032167,0.011062,0.022801,-0.023445,0.023788,0.04763,-0.020516,-0.017283,0.047991,-0.006636,0.041871,0.006009,0.039886,0.007678,0.000277,0.052852,-0.020175,-0.012258,-0.017414,0.019735,-0.048814,0.017926,-0.010891,0.032358,-0.077675,-0.030098,-0.071583,-0.027678,0.003719,-0.003564,-0.007885,0.008362,-0.010646,-0.020051,0.013969,0.015139,0.017098,0.026329,0.019465,0.065341,0.004213,-0.009496,-0.020737,-0.037485,-0.046255,-0.031752,-0.004662,-0.000193,0.007222,-0.015433,0.022918,0.033333,-0.01334,-0.020728,0.020041,0.009466,-0.047496,-0.009011,0.001461,-0.031063,0.016123,-0.040579,0.034374,0.040607,-0.00668,0.012949,-0.073582,-0.040348,-0.010848,-0.033298,0.024509,0.058612,-0.030746,-0.04331,0.011146,0.056733,-0.044532,-0.000698,0.062503,-0.059873,-0.027912,-0.008705,-0.020082,0.024435,0.002794,-0.047034,0.01963,-0.016183,0.037287,-0.029189,-0.029556,0.00484,0.029312,0.015364,-0.044838,0.009277,-0.034566,0.00835,-0.041462,0.012996,-0.008041,-0.027587,0.023276,0.014539,-0.023769,0.04536,-0.005899,-0.009842,-0.010814,-0.017274,0.019557,-0.014555,-0.005439,0.035685,-0.032304,-0.065089,0.049087,0.082265,-0.01276,-0.045131,-0.02147,0.009945,0.006006,-0.03097,0.013269,0.019954,-0.049458,0.019754,0.071674,0.008402,-0.004331,-0.013527,0.01472,-0.058181,0.009877,-0.011245,0.041975,-0.00845,0.037913,-0.029556,0.025317,0.006592,-0.030512,0.005898,0.031467,-0.008055,-0.057071,-0.00341,-0.025326,-0.010266,-0.004872,-0.055032,-0.047993,0.013222,-0.034792,-0.073468,0.032885,0.012866,-0.019426,-0.054944,0.020551,0.026408,0.072172,0.010133,0.019615,0.006006,0.009349,0.012881,0.049653,-0.021293,-0.01218,-0.026732,0.028096,0.043994,-0.006505,-0.023946,0.007924,-0.004625,0.029585,-0.069261,-0.019268,-0.029157,-0.064398,-0.045266,-0.029531,-0.011476,0.021796,0.00192,-0.041438,0.004625,0.030281,-0.021297,-0.022614,0.009914,0.000266,0.023325,-0.007568,0.024792,-0.047573,0.002628,-0.002999,-0.03249,-0.044681,0.02483,-0.010442,-0.027159,-0.003789,0.032631,-0.073624,-0.043584,-0.024667,0.043435,0.013729,0.020517,-0.036983,-0.029026,0.014003,0.004733,0.012904,-0.014101,0.012669,-0.001801,0.028594,0.022494,-0.049372,-0.069811,0.024353,0.030201,-0.034904,-0.058854,-0.007238,0.027618,0.050591,0.01296,-0.011295,-0.036147,-0.010112,-0.013079,-0.012779,0.045326,0.048884,0.036792,-0.0444,0.034936,0.02706,0.004762,0.037001,0.017353,0.027823,0.023616,0.008705,-0.057653,0.005522,-0.015186,-0.047273,0.058571,0.044257,0.045604,0.005941,0.028552,0.001404,-0.008654,-0.02897,0.023553,0.010495,-0.038561,-0.012406,0.006301,0.061109,0.026292,0.004991,0.014888,-0.002982,-0.014216,-0.041629,0.00739,-0.017972,-0.043119,0.012692,0.007915,-0.066399,0.001878,0.022347,0.028934,0.03508,-0.003701,-0.020849,-0.031761,0.007891,0.018585,0.042537,0.047384,-0.005484,-0.046399,-0.010274,0.012758,-0.002142,-0.016747,-0.011039,-0.014385,-0.029027,0.019762,-0.002749,0.017006,0.014225,-0.047271,3.8e-05,0.040997,-0.034594,-0.072487,-0.063815,-0.008381,0.01133,-0.001809,0.044507,-0.073117,0.008596,0.04948,-0.032821,-0.005782,-0.021254,-0.03827,-0.009545,0.042953,0.057191,-0.006774,0.065679,-0.008302,0.047822,-0.011665,0.012306,0.004768,0.090038,0.016903,-0.024404,0.033355,-0.010598,-0.000847,0.038964,-0.000835,0.000662,0.001037,0.014281,0.029492,-0.058262,0.001869,-0.051523,-0.043694,-0.010273,0.006043,-0.018596,0.040633,-0.044087,-0.010669,-0.003786,-0.004098,0.002459,-0.026449,0.036365,0.007798,-0.064161,-0.058073,0.00722,-0.008836,0.007214,-0.003943,0.007692,0.0338,-0.030529,-0.034306,-0.025823,0.010997,0.033261,-0.011056,-0.074163,-0.049261,-0.020175,-0.006636,-0.026424,-0.001641,-0.010821,0.042443,-0.032856,-0.024758,0.013863,-0.049604,0.000355,0.01229,-0.011268,0.061243,-0.013136,0.049411,-0.022907,-0.050287,-0.001882,-0.02882,-0.025171,0.001637,0.00561,-0.027139,0.043091,0.035906,0.052732,0.015244,0.033067,-0.063798,-0.006152,-0.03254,0.006851,-0.021678,0.000827,0.050074,-0.020019,0.014305,-0.004124,0.019085,0.013921,0.01097,0.022201,0.05464,0.00789,0.018641,-0.032272,-0.011638,0.032259,0.034476,0.010878,0.027494,0.020245,0.041041,0.024469,-0.012609,0.014482,-0.098284,0.002505,-0.121867,-0.045786,0.016131,0.011081,-0.030407,-0.02777,0.042198,-0.007427,0.077848,-0.009274,0.004816,0.042318,0.01531,-0.02736,-0.00655,0.005628,-0.059142,-0.01705,-0.007058,0.036853,-0.009001,-0.008882,0.002099,0.025738,0.01281,-0.014076,-0.027114,0.044812,-0.015749,-0.038705,0.003144,0.011793,-0.05325,0.00659,0.013578,-0.002787,0.031969,-0.043231,0.017201,-0.006045,-0.004338,0.022029,0.050366,0.063239,0.042272,-0.009787,0.022299,0.041304,0.004733,0.00855,0.017222,0.008154,-0.033436,-0.011878,0.024792,0.017628,0.019388,0.021128,-0.007319,0.018524,-0.001052,-0.046166,0.034769,-0.005257,-0.044478,-0.028486,-0.028555,-0.004986,-0.002624,-0.011904,0.02216,0.000614,0.014595,0.012612,0.017263]'::vector))\n        Sort Method: top-N heapsort  Memory: 26kB\n        Buffers: shared hit=1348 read=2\n        ->  Bitmap Heap Scan on exp01_chunks  (cost=7.38..28.38 rows=400 width=19) (actual time=0.032..1.082 rows=400 loops=1)\n              Recheck Cond: (subject_id = 'subj-0'::text)\n              Heap Blocks: exact=15\n              Buffers: shared hit=1348 read=2\n              ->  Bitmap Index Scan on exp01_subj_idx  (cost=0.00..7.28 rows=400 width=0) (actual time=0.019..0.019 rows=400 loops=1)\n                    Index Cond: (subject_id = 'subj-0'::text)\n                    Buffers: shared read=2\nPlanning:\n  Buffers: shared hit=24 read=1\nPlanning Time: 0.117 ms\nExecution Time: 1.153 ms"
      },
      "qdrant_v1_13_4": {
        "insert_and_index_sec": 1.472,
        "filtered_recall_at_10": 1.0,
        "cross_subject_leaks": 0,
        "latency": {
          "p50_ms": 2.2,
          "p95_ms": 3.841,
          "mean_ms": 2.326
        },
        "container_mem": "147.2MiB / 7.651GiB"
      },
      "winner": "pgvector_pg17 (adaptive exact when corpus <= 5,000 chunks, HNSW with iterative_scan=strict_order at scale)",
      "rationale": "pgvector achieves >=0.99-1.00 filtered recall@10 with 0 cross-subject leaks inside the SAME ACID PostgreSQL transaction as business entities/RBAC (eliminating dual-store sync/outbox drift and saving a dedicated vector container's RAM inside the 7.65 GiB Demo WSL2 budget)."
    },
    "exp02_job_queue": {
      "experiment_id": "EXP-02",
      "workload_jobs": 100,
      "postgresql_skip_locked_fenced": {
        "concurrent_workers": 4,
        "unique_jobs_claimed": 100,
        "duplicate_claims": 0,
        "committed_side_effects": 100,
        "lost_side_effects": 0,
        "stale_worker_fenced_commit_rejected": true,
        "valid_reclaimed_worker_committed": true,
        "idempotency_key_duplicate_blocked": true,
        "claim_p50_ms": 2.312,
        "claim_p95_ms": 3.292,
        "extra_broker_containers": 0,
        "container_mem": "92.8MiB / 7.651GiB"
      },
      "redis_7_broker_baseline": {
        "pop_p50_ms": 0.426,
        "pop_p95_ms": 0.477,
        "extra_broker_containers": 1,
        "requires_dual_authority_sync_with_pg": true,
        "container_mem": "7.16MiB / 7.651GiB"
      },
      "winner": "postgresql_skip_locked_fenced",
      "rationale": "PostgreSQL FOR UPDATE SKIP LOCKED + monotonic fencing tokens passed 100% of fault-injection invariants (0 duplicate claims, 0 lost side effects, stale worker fenced commit rejected, atomic job+outbox+result commit) at single-digit ms p95 latency with ZERO extra broker containers/RAM and single ACID authority."
    }
  },
  "EXP02_QUEUE_PG_VS_REDIS": {
    "experiment_id": "EXP-02",
    "executed_at_utc": "2026-12-17T20:20:21.009437+00:00",
    "workload": "200 jobs, 4 concurrent workers (AI workload context: each LLM job takes 5,000-30,000ms)",
    "postgres_fenced": {
      "backend": "PostgreSQL 17 FOR UPDATE SKIP LOCKED + Fencing Token + Outbox",
      "jobs": 200,
      "workers": 4,
      "enqueue_total_ms": 249.94,
      "process_total_ms": 835.34,
      "throughput_jobs_per_sec": 239.42,
      "claim_complete_p50_ms": 16.17,
      "claim_complete_p95_ms": 22.52,
      "claimed_count": 200,
      "unique_claimed_count": 200,
      "duplicate_claims": 0,
      "transactional_with_business_db": true,
      "db_enforced_fencing_token": true,
      "extra_broker_service_required": false,
      "qf_fault_injection_verified": "8/8 (QF-01..QF-08 PASS)"
    },
    "redis_broker_comparator": {
      "backend": "Redis 7 Alpine (Celery-style broker primitive RPUSH/LPOP)",
      "jobs": 200,
      "workers": 4,
      "enqueue_total_ms": 18.35,
      "process_total_ms": 15.02,
      "throughput_jobs_per_sec": 13315.58,
      "claim_complete_p50_ms": 0.19,
      "claim_complete_p95_ms": 0.66,
      "claimed_count": 200,
      "unique_claimed_count": 200,
      "duplicate_claims": 0,
      "transactional_with_business_db": false,
      "db_enforced_fencing_token": false,
      "extra_broker_service_required": true,
      "limitations": "No shared ACID transaction with PostgreSQL business tables; requires separate broker + outbox relay + custom fencing; loses in-flight jobs on unacknowledged crash unless AOF+visibility-timeout+external store added."
    },
    "decision": {
      "winner": "PostgreSQL 17 FOR UPDATE SKIP LOCKED + Monotonic Fencing Tokens + Transactional Outbox",
      "rejected_comparator": "Celery + Redis (redis:7-alpine)",
      "rationale": "Although raw Redis LPOP is sub-millisecond vs PostgreSQL ~10-20ms per claim+complete, QBankCTU V3 jobs run 5,000-30,000ms LLM/OCR stages so queue overhead is <0.3% of job runtime. PostgreSQL provides native single-transaction atomicity between job fencing_token and business writes (proven 8/8 in QF-01..QF-08), zero extra container/RAM footprint inside the 7.65 GiB WSL2 Demo budget, and native SSE Last-Event-ID persistence."
    }
  },
  "EXP03_04_DOC_INTELLIGENCE_OCR_BENCHMARK": {
    "experiments": [
      "EXP-03",
      "EXP-04"
    ],
    "executed_at_utc": "2026-12-17T20:52:31.344178+00:00",
    "results": {
      "markdown_parser": {
        "latency_ms": 2.28,
        "blocks": 5,
        "table_preserved": true,
        "code_preserved": true,
        "formula_preserved": true
      },
      "docx_parser": {
        "latency_ms": 10.45,
        "blocks": 3,
        "vietnamese_intact": true,
        "table_preserved": true
      },
      "txt_parser_utf8_bom": {
        "latency_ms": 0.24,
        "blocks": 1,
        "vietnamese_intact": true
      },
      "real_text_pdf_ct177h": {
        "latency_ms": 1337.26,
        "pages": 6,
        "source_spans": 123,
        "total_chars": 6665
      },
      "docling_serve_scanned_pdf_ocr": {
        "http_status": 200,
        "local_pypdf_extracted_chars": 0,
        "ocr_latency_ms": 8348.63,
        "ocr_extracted_text": "QBankC TU V3 OCR Benchmark\n\nCau trucdu lieu ngan xep hoatdong theo nguyen tac LIFOva hang doi hoatdong theo FIFO.",
        "word_recall": 0.5625,
        "approx_cer": 0.2022,
        "verified_runtime": false
      }
    }
  },
  "EXP05_TO_09_RAG_105Q_BENCHMARK": {
    "experiments": [
      "EXP-05",
      "EXP-06",
      "EXP-07",
      "EXP-08",
      "EXP-09"
    ],
    "executed_at_utc": "2026-12-17T20:52:18.125439+00:00",
    "total_queries": 105,
    "answerable_queries": 80,
    "unanswerable_negative_queries": 25,
    "ablation_results": {
      "hash_dense_only_comparator": {
        "answerable_queries": 80,
        "recall_at_1": 0.85,
        "recall_at_3": 0.9375,
        "recall_at_5": 0.95,
        "mrr_at_5": 0.8906,
        "latency_p50_ms": 0.66,
        "latency_p95_ms": 0.87,
        "rerank_trigger_rate": 0.0
      },
      "bm25_only_okapi": {
        "answerable_queries": 80,
        "recall_at_1": 0.9,
        "recall_at_3": 0.975,
        "recall_at_5": 0.975,
        "mrr_at_5": 0.9333,
        "latency_p50_ms": 0.13,
        "latency_p95_ms": 0.21,
        "rerank_trigger_rate": 0.0
      },
      "bge_m3_dense_only": {
        "answerable_queries": 80,
        "recall_at_1": 0.975,
        "recall_at_3": 1.0,
        "recall_at_5": 1.0,
        "mrr_at_5": 0.9875,
        "latency_p50_ms": 73.72,
        "latency_p95_ms": 90.89,
        "rerank_trigger_rate": 0.0
      },
      "bge_m3_hybrid_rrf_no_rerank": {
        "answerable_queries": 80,
        "recall_at_1": 0.975,
        "recall_at_3": 0.9875,
        "recall_at_5": 1.0,
        "mrr_at_5": 0.9844,
        "latency_p50_ms": 69.15,
        "latency_p95_ms": 81.89,
        "rerank_trigger_rate": 0.0
      },
      "bge_m3_hybrid_rrf_adaptive_rerank": {
        "answerable_queries": 80,
        "recall_at_1": 0.9875,
        "recall_at_3": 1.0,
        "recall_at_5": 1.0,
        "mrr_at_5": 0.9938,
        "latency_p50_ms": 2448.4,
        "latency_p95_ms": 2801.41,
        "rerank_trigger_rate": 0.925
      },
      "bge_m3_hybrid_rrf_always_rerank": {
        "answerable_queries": 80,
        "recall_at_1": 0.9875,
        "recall_at_3": 1.0,
        "recall_at_5": 1.0,
        "mrr_at_5": 0.9938,
        "latency_p50_ms": 2365.57,
        "latency_p95_ms": 2601.63,
        "rerank_trigger_rate": 1.0
      }
    },
    "crag_negative_abstention": {
      "total_negative_queries": 25,
      "abstained_count": 24,
      "abstention_rate": 0.96,
      "status_distribution": {
        "INSUFFICIENT": 11,
        "UNRESOLVED": 13,
        "SUFFICIENT": 1
      }
    },
    "chunking_comparison": {
      "fixed_window_baseline": {
        "boundary_integrity_rate": 0.65,
        "parent_context_available": false,
        "tables_intact": false
      },
      "structure_aware_flat": {
        "boundary_integrity_rate": 0.95,
        "parent_context_available": false,
        "tables_intact": true
      },
      "parent_child_hierarchical_v3": {
        "parents_created": 20,
        "children_created": 20,
        "boundary_integrity_rate": 1.0,
        "parent_context_available": true,
        "tables_intact": true,
        "winner": true
      }
    }
  },
  "EXP05_TO_EXP12_RESEARCH_RESULTS": {
    "run_timestamp_utc": "2026-12-17T18:56:53.425763+00:00",
    "total_wall_seconds": 325.19,
    "exp05_to_09_hard_rag_ablation": {
      "corpus_chapters": 12,
      "child_chunks": 13,
      "parent_chunks": 12,
      "positive_queries": 36,
      "negative_unanswerable_queries": 6,
      "modes": {
        "dense_only": {
          "queries": 36,
          "recall_at_1": 0.9722,
          "recall_at_3": 1.0,
          "mrr": 0.9861,
          "ndcg_at_3": 0.9875,
          "p50_ms": 283.8,
          "p95_ms": 417.95,
          "mrr_by_stratum": {
            "lexical_exact": 1.0,
            "semantic_paraphrase": 0.9444,
            "disambiguation": 1.0,
            "multi_block_context": 1.0
          }
        },
        "bm25_only": {
          "queries": 36,
          "recall_at_1": 0.7778,
          "recall_at_3": 0.8056,
          "mrr": 0.7917,
          "ndcg_at_3": 0.7953,
          "p50_ms": 0.21,
          "p95_ms": 0.32,
          "mrr_by_stratum": {
            "lexical_exact": 1.0,
            "semantic_paraphrase": 0.1667,
            "disambiguation": 1.0,
            "multi_block_context": 1.0
          }
        },
        "hybrid_rrf": {
          "queries": 36,
          "recall_at_1": 0.8611,
          "recall_at_3": 0.9722,
          "mrr": 0.9028,
          "ndcg_at_3": 0.9203,
          "p50_ms": 404.29,
          "p95_ms": 513.34,
          "mrr_by_stratum": {
            "lexical_exact": 1.0,
            "semantic_paraphrase": 0.6111,
            "disambiguation": 1.0,
            "multi_block_context": 1.0
          }
        },
        "hybrid_rerank": {
          "queries": 36,
          "recall_at_1": 1.0,
          "recall_at_3": 1.0,
          "mrr": 1.0,
          "ndcg_at_3": 0.9978,
          "p50_ms": 2753.74,
          "p95_ms": 5881.66,
          "mrr_by_stratum": {
            "lexical_exact": 1.0,
            "semantic_paraphrase": 1.0,
            "disambiguation": 1.0,
            "multi_block_context": 1.0
          }
        },
        "hierarchical_hybrid": {
          "queries": 36,
          "recall_at_1": 1.0,
          "recall_at_3": 1.0,
          "mrr": 1.0,
          "ndcg_at_3": 0.9978,
          "p50_ms": 2623.09,
          "p95_ms": 2752.93,
          "mrr_by_stratum": {
            "lexical_exact": 1.0,
            "semantic_paraphrase": 1.0,
            "disambiguation": 1.0,
            "multi_block_context": 1.0
          }
        }
      },
      "crag_unanswerable_abstention": {
        "correct_abstentions": 5,
        "total_unanswerable": 6,
        "abstention_rate": 0.8333,
        "details": [
          {
            "qid": "N01",
            "crag_status": "UNRESOLVED",
            "coverage": 0.357,
            "abstained_correctly": true
          },
          {
            "qid": "N02",
            "crag_status": "UNRESOLVED",
            "coverage": 0.462,
            "abstained_correctly": true
          },
          {
            "qid": "N03",
            "crag_status": "UNRESOLVED",
            "coverage": 0.5,
            "abstained_correctly": true
          },
          {
            "qid": "N04",
            "crag_status": "SUFFICIENT",
            "coverage": 0.769,
            "abstained_correctly": false
          },
          {
            "qid": "N05",
            "crag_status": "UNRESOLVED",
            "coverage": 0.462,
            "abstained_correctly": true
          },
          {
            "qid": "N06",
            "crag_status": "INSUFFICIENT",
            "coverage": 0.167,
            "abstained_correctly": true
          }
        ]
      }
    },
    "exp12_deduplication": {
      "experiment_id": "EXP-12",
      "method": "SHA-256 + RapidFuzz (86.0) + BAAI/bge-m3 Cosine (0.88)",
      "tp": 4,
      "fp_false_merges": 0,
      "tn": 4,
      "fn": 0,
      "precision": 1.0,
      "recall": 1.0,
      "f1": 1.0,
      "cases": [
        {
          "id": "t1",
          "kind": "exact_case_punct",
          "expected_duplicate": true,
          "predicted_duplicate": true,
          "reason": "Exact normalized SHA-256 lexical duplicate"
        },
        {
          "id": "t2",
          "kind": "near_lexical",
          "expected_duplicate": true,
          "predicted_duplicate": true,
          "reason": "RapidFuzz near-duplicate (93.1 >= 86.0) with b1"
        },
        {
          "id": "t3",
          "kind": "semantic_paraphrase",
          "expected_duplicate": true,
          "predicted_duplicate": true,
          "reason": "Semantic cosine duplicate (0.949 >= 0.88) with b4"
        },
        {
          "id": "t4",
          "kind": "near_lexical",
          "expected_duplicate": true,
          "predicted_duplicate": true,
          "reason": "RapidFuzz near-duplicate (95.6 >= 86.0) with b3"
        },
        {
          "id": "t5",
          "kind": "same_topic_diff_task",
          "expected_duplicate": false,
          "predicted_duplicate": false,
          "reason": null
        },
        {
          "id": "t6",
          "kind": "same_topic_diff_task",
          "expected_duplicate": false,
          "predicted_duplicate": false,
          "reason": null
        },
        {
          "id": "t7",
          "kind": "same_topic_diff_task",
          "expected_duplicate": false,
          "predicted_duplicate": false,
          "reason": null
        },
        {
          "id": "t8",
          "kind": "same_topic_diff_task",
          "expected_duplicate": false,
          "predicted_duplicate": false,
          "reason": null
        }
      ]
    }
  },
  "EXP10_GENERATOR_QWEN35_4B_VS_QWEN3_8B": {
    "experiment_id": "EXP-10",
    "executed_at_utc": "2026-12-17T21:21:17.685402+00:00",
    "hardware": "Intel Core i7-12700H, NVIDIA RTX 3060 Laptop 6GB VRAM, 16GB Host RAM (7.651 GiB WSL2)",
    "identical_slots_count": 14,
    "qwen3_5_4b": {
      "generation": {
        "model_name": "qwen3.5:4b",
        "model_family": "qwen3.5",
        "model_digest": "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04",
        "attempts": 14,
        "valid_drafts": 14,
        "draft_yield_rate": 1.0,
        "rejected_schema": 0,
        "rejected_duplicate": 0,
        "rejected_citation": 0,
        "llm_errors": 0,
        "latency_mean_ms": 14942.36,
        "latency_p50_ms": 14443.17,
        "latency_p95_ms": 26631.53,
        "tps_mean": 42.08,
        "ttft_mean_ms": 1215.95,
        "ollama_ps_residency": [
          {
            "name": "qwen3.5:4b",
            "model": "qwen3.5:4b",
            "size": 3140495604,
            "digest": "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04",
            "details": {
              "parent_model": "",
              "format": "gguf",
              "family": "qwen35",
              "families": [
                "qwen35"
              ],
              "parameter_size": "4.2B",
              "quantization_level": "Q4_K_M"
            },
            "expires_at": "2026-12-17T20:58:18.810177448Z",
            "size_vram": 3140495604,
            "context_length": 4096,
            "runner": "llamacpp"
          }
        ],
        "unloaded_verified": true
      },
      "evaluation": {
        "evaluator_model": "gemma3:4b",
        "evaluator_digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
        "evaluated_count": 7,
        "ai_verified_count": 0,
        "needs_revision_count": 5,
        "ai_failed_count": 0,
        "evaluation_incomplete_count": 0,
        "evaluation_error_count": 2,
        "first_pass_verified_rate": 0.0,
        "mean_weighted_score": 65.54,
        "blind_agreement_rate": 0.1429,
        "eval_latency_p50_ms": 70996.18,
        "eval_latency_p95_ms": 199191.54,
        "ollama_ps_residency": [
          {
            "name": "gemma3:4b",
            "model": "gemma3:4b",
            "size": 2882482994,
            "digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
            "details": {
              "parent_model": "",
              "format": "gguf",
              "family": "gemma3",
              "families": [
                "gemma3",
                "clip"
              ],
              "parameter_size": "3.9B",
              "quantization_level": "Q4_K_M"
            },
            "expires_at": "2026-12-17T21:05:11.875634766Z",
            "size_vram": 2882482994,
            "context_length": 4096,
            "runner": "llamacpp"
          }
        ],
        "unloaded_verified": true
      },
      "attempts": [
        {
          "attempt_index": 1,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-01",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-stack-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 15199.67,
          "ttft_ms": 5428.48,
          "tokens_per_sec": 48.8,
          "prompt_tokens": 1208,
          "completion_tokens": 474,
          "question_id": "q_c57b8a3a32",
          "stem_preview": "Trong các cấu trúc dữ liệu tuyến tính được sử dụng để quản lý luồng điều khiển chương trình, đặc điểm nào sau đây mô tả chính xác nhất nguyê"
        },
        {
          "attempt_index": 2,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-02",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-bst-avl",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 21255.11,
          "ttft_ms": 883.26,
          "tokens_per_sec": 42.32,
          "prompt_tokens": 1212,
          "completion_tokens": 857,
          "question_id": "q_6f29bc8b6b",
          "stem_preview": "Xét các phát biểu sau về đặc tính cấu trúc, độ phức tạp thời gian và cơ chế hoạt động của Cây nhị phân tìm kiếm (BST), Cây AVL, Hàng đợi (Qu"
        },
        {
          "attempt_index": 3,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-03",
          "language": "vi",
          "difficulty": "HARD",
          "section_id": "sec-hash-graph",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 6097.26,
          "ttft_ms": 905.99,
          "tokens_per_sec": 40.52,
          "prompt_tokens": 1278,
          "completion_tokens": 205,
          "question_id": "q_68f7e59ceb",
          "stem_preview": "Trong thuật toán Dijkstra tìm đường đi ngắn nhất trên đồ thị có trọng số, việc chọn đỉnh chưa thăm có khoảng cách tạm thời nhỏ nhất từ hàng "
        },
        {
          "attempt_index": 4,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-04",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-pg-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 7500.96,
          "ttft_ms": 886.69,
          "tokens_per_sec": 40.99,
          "prompt_tokens": 1268,
          "completion_tokens": 266,
          "question_id": "q_22d221f19c",
          "stem_preview": "Trong kiến trúc Modular Monolith của QBankCTU V3, cơ chế FOR UPDATE SKIP LOCKED kết hợp với fencing_token được sử dụng để đảm bảo tính nguyê"
        },
        {
          "attempt_index": 5,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-05",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-rag-eval",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 26631.53,
          "ttft_ms": 951.09,
          "tokens_per_sec": 42.25,
          "prompt_tokens": 1336,
          "completion_tokens": 1080,
          "question_id": "q_b974052bae",
          "stem_preview": "Trong quy trình xây dựng và vận hành hệ thống QBankCTU V3, hãy xác định các đặc điểm đúng về kiến trúc Hybrid RAG (kết hợp pgvector, Okapi B"
        },
        {
          "attempt_index": 6,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-06",
          "language": "en",
          "difficulty": "HARD",
          "section_id": "sec-db-acid-en",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 12665.84,
          "ttft_ms": 856.59,
          "tokens_per_sec": 41.57,
          "prompt_tokens": 1086,
          "completion_tokens": 485,
          "question_id": "q_32c165f7b7",
          "stem_preview": "In a PostgreSQL environment utilizing the Transactional Outbox pattern within a Modular Monolith architecture, an application worker process"
        },
        {
          "attempt_index": 7,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-07",
          "language": "en",
          "difficulty": "EASY",
          "section_id": "sec-distributed-en",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 19961.27,
          "ttft_ms": 852.38,
          "tokens_per_sec": 41.9,
          "prompt_tokens": 1185,
          "completion_tokens": 796,
          "question_id": "q_f529b8d5fb",
          "stem_preview": "In a distributed job processing system where network partitions cause workers to believe they hold active leases despite the storage engine "
        },
        {
          "attempt_index": 8,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-01",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-econ-vi",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 13686.68,
          "ttft_ms": 911.11,
          "tokens_per_sec": 41.99,
          "prompt_tokens": 1188,
          "completion_tokens": 532,
          "question_id": "q_e0932f46a5",
          "stem_preview": "Trong bối cảnh phân tích hành vi người tiêu dùng, khi giá của một hàng hóa tăng lên thì lượng cầu đối với hàng hóa đó giảm xuống. Hiện tượng"
        },
        {
          "attempt_index": 9,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-02",
          "language": "vi",
          "difficulty": "HARD",
          "section_id": "sec-stack-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 16667.57,
          "ttft_ms": 919.32,
          "tokens_per_sec": 42.24,
          "prompt_tokens": 1209,
          "completion_tokens": 660,
          "question_id": "q_b5bd613de4",
          "stem_preview": "Trong các cấu trúc dữ liệu tuyến tính được sử dụng để quản lý luồng xử lý, hãy xác định đặc điểm hoạt động và ứng dụng thực tế của Ngăn xếp "
        },
        {
          "attempt_index": 10,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-03",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-bst-avl",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 8041.99,
          "ttft_ms": 887.15,
          "tokens_per_sec": 40.51,
          "prompt_tokens": 1204,
          "completion_tokens": 285,
          "question_id": "q_f1dde0a135",
          "stem_preview": "Trong trường hợp dữ liệu chèn vào Cây nhị phân tìm kiếm (BST) theo thứ tự tăng dần liên tục, cấu trúc của cây sẽ suy biến thành danh sách li"
        },
        {
          "attempt_index": 11,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-04",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-hash-graph",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 9462.1,
          "ttft_ms": 903.36,
          "tokens_per_sec": 41.88,
          "prompt_tokens": 1286,
          "completion_tokens": 353,
          "question_id": "q_f32e71fb8e",
          "stem_preview": "Trong bối cảnh xử lý dữ liệu và thuật toán, hãy điền từ ngữ thích hợp vào chỗ trống để hoàn thiện các mô tả về tính chất của cấu trúc dữ liệ"
        },
        {
          "attempt_index": 12,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-05",
          "language": "vi",
          "difficulty": "HARD",
          "section_id": "sec-pg-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 20960.19,
          "ttft_ms": 932.28,
          "tokens_per_sec": 41.83,
          "prompt_tokens": 1302,
          "completion_tokens": 832,
          "question_id": "q_9d590f947a",
          "stem_preview": "Trong kiến trúc hệ thống phân tán sử dụng PostgreSQL với cơ chế Transactional Outbox và Fencing Token, hãy xác định các phát biểu mô tả đúng"
        },
        {
          "attempt_index": 13,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-06",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-rag-eval",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 11763.19,
          "ttft_ms": 911.87,
          "tokens_per_sec": 40.9,
          "prompt_tokens": 1303,
          "completion_tokens": 438,
          "question_id": "q_13e803a022",
          "stem_preview": "Trong quy trình kiểm định chất lượng câu hỏi QBankCTU V3, bước nào được thực hiện ngay sau việc sinh nháp DRAFT bằng Model A và trước khi gi"
        },
        {
          "attempt_index": 14,
          "model": "qwen3.5:4b",
          "question_type": "TYPE-07",
          "language": "en",
          "difficulty": "MEDIUM",
          "section_id": "sec-db-acid-en",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 19299.67,
          "ttft_ms": 793.71,
          "tokens_per_sec": 41.47,
          "prompt_tokens": 1095,
          "completion_tokens": 760,
          "question_id": "q_ba673e4060",
          "stem_preview": "Which mechanism described in the system architecture ensures that Worker B's successful processing of Job X does not violate the consistency"
        }
      ]
    },
    "qwen3_8b": {
      "generation": {
        "model_name": "qwen3:8b",
        "model_family": "qwen3",
        "model_digest": "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41",
        "attempts": 14,
        "valid_drafts": 14,
        "draft_yield_rate": 1.0,
        "rejected_schema": 0,
        "rejected_duplicate": 0,
        "rejected_citation": 0,
        "llm_errors": 0,
        "latency_mean_ms": 24400.5,
        "latency_p50_ms": 24907.0,
        "latency_p95_ms": 46383.02,
        "tps_mean": 17.34,
        "ttft_mean_ms": 1766.47,
        "ollama_ps_residency": [
          {
            "name": "qwen3:8b",
            "model": "qwen3:8b",
            "size": 5986561554,
            "digest": "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41",
            "details": {
              "parent_model": "",
              "format": "gguf",
              "family": "qwen3",
              "families": [
                "qwen3"
              ],
              "parameter_size": "8.2B",
              "quantization_level": "Q4_K_M"
            },
            "expires_at": "2026-12-17T21:04:00.665540657Z",
            "size_vram": 4206582824,
            "context_length": 4096,
            "runner": "llamacpp"
          }
        ],
        "unloaded_verified": true
      },
      "evaluation": {
        "evaluator_model": "gemma3:4b",
        "evaluator_digest": "",
        "evaluated_count": 7,
        "ai_verified_count": 1,
        "needs_revision_count": 4,
        "ai_failed_count": 1,
        "evaluation_incomplete_count": 0,
        "evaluation_error_count": 1,
        "first_pass_verified_rate": 0.1429,
        "mean_weighted_score": 79.6,
        "blind_agreement_rate": 0.5714,
        "eval_latency_p50_ms": 72388.68,
        "eval_latency_p95_ms": 124992.16,
        "ollama_ps_residency": [
          {
            "name": "gemma3:4b",
            "model": "gemma3:4b",
            "size": 2882482994,
            "digest": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
            "details": {
              "parent_model": "",
              "format": "gguf",
              "family": "gemma3",
              "families": [
                "gemma3",
                "clip"
              ],
              "parameter_size": "3.9B",
              "quantization_level": "Q4_K_M"
            },
            "expires_at": "2026-12-17T21:17:09.9246409Z",
            "size_vram": 2882482994,
            "context_length": 4096,
            "runner": "llamacpp"
          }
        ],
        "unloaded_verified": true
      },
      "attempts": [
        {
          "attempt_index": 1,
          "model": "qwen3:8b",
          "question_type": "TYPE-01",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-stack-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 46383.02,
          "ttft_ms": 9242.73,
          "tokens_per_sec": 16.14,
          "prompt_tokens": 1300,
          "completion_tokens": 599,
          "question_id": "q_ddf023ea47",
          "stem_preview": "Ngăn xếp (Stack) và hàng đợi (Queue) là hai cấu trúc dữ liệu tuyến tính có nguyên tắc hoạt động khác nhau. Trong các phát biểu sau, phát biể"
        },
        {
          "attempt_index": 2,
          "model": "qwen3:8b",
          "question_type": "TYPE-02",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-bst-avl",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 33379.69,
          "ttft_ms": 1137.57,
          "tokens_per_sec": 16.74,
          "prompt_tokens": 1306,
          "completion_tokens": 536,
          "question_id": "q_ca9c3bd8f0",
          "stem_preview": "Trong cây nhị phân tìm kiếm (BST) và cây cân bằng AVL, phát biểu nào sau đây là đúng?"
        },
        {
          "attempt_index": 3,
          "model": "qwen3:8b",
          "question_type": "TYPE-03",
          "language": "vi",
          "difficulty": "HARD",
          "section_id": "sec-hash-graph",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 13946.59,
          "ttft_ms": 1191.7,
          "tokens_per_sec": 16.0,
          "prompt_tokens": 1373,
          "completion_tokens": 201,
          "question_id": "q_9353c4f944",
          "stem_preview": "Thuật toán Dijkstra có thể đảm bảo tìm được đường đi ngắn nhất trong đồ thị chứa cạnh có trọng số âm."
        },
        {
          "attempt_index": 4,
          "model": "qwen3:8b",
          "question_type": "TYPE-04",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-pg-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 10471.47,
          "ttft_ms": 1217.42,
          "tokens_per_sec": 18.1,
          "prompt_tokens": 1366,
          "completion_tokens": 164,
          "question_id": "q_5bbb219199",
          "stem_preview": "Trong kiến trúc Modular Monolith của QBankCTU V3, cơ chế ___ cho phép nhiều worker đồng thời lấy các job đang rảnh mà không chặn khóa lẫn nh"
        },
        {
          "attempt_index": 5,
          "model": "qwen3:8b",
          "question_type": "TYPE-05",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-rag-eval",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 30223.91,
          "ttft_ms": 1177.1,
          "tokens_per_sec": 16.9,
          "prompt_tokens": 1443,
          "completion_tokens": 488,
          "question_id": "q_f800c171c8",
          "stem_preview": "Ghép các thành phần kiến thức (cột trái) với các mô tả phù hợp (cột phải)."
        },
        {
          "attempt_index": 6,
          "model": "qwen3:8b",
          "question_type": "TYPE-06",
          "language": "en",
          "difficulty": "HARD",
          "section_id": "sec-db-acid-en",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 20537.51,
          "ttft_ms": 1160.09,
          "tokens_per_sec": 17.72,
          "prompt_tokens": 1095,
          "completion_tokens": 340,
          "question_id": "q_e0d60c485a",
          "stem_preview": "A database transaction is designed to ensure ACID properties. Which of the following scenarios best illustrates a situation where the Isolat"
        },
        {
          "attempt_index": 7,
          "model": "qwen3:8b",
          "question_type": "TYPE-07",
          "language": "en",
          "difficulty": "EASY",
          "section_id": "sec-distributed-en",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 32153.48,
          "ttft_ms": 929.35,
          "tokens_per_sec": 17.73,
          "prompt_tokens": 1202,
          "completion_tokens": 551,
          "question_id": "q_672c3b4019",
          "stem_preview": "Which mechanism ensures that only the current lease holder can perform writes and prevents split-brain scenarios in a distributed system usi"
        },
        {
          "attempt_index": 8,
          "model": "qwen3:8b",
          "question_type": "TYPE-01",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-econ-vi",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 24619.08,
          "ttft_ms": 1693.68,
          "tokens_per_sec": 17.41,
          "prompt_tokens": 1282,
          "completion_tokens": 396,
          "question_id": "q_d4ad36cf93",
          "stem_preview": "Theo quy luật cầu, khi giá của một hàng hóa tăng lên thì lượng cầu sẽ:"
        },
        {
          "attempt_index": 9,
          "model": "qwen3:8b",
          "question_type": "TYPE-02",
          "language": "vi",
          "difficulty": "HARD",
          "section_id": "sec-stack-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 28640.31,
          "ttft_ms": 1105.52,
          "tokens_per_sec": 17.29,
          "prompt_tokens": 1302,
          "completion_tokens": 473,
          "question_id": "q_1d84044429",
          "stem_preview": "Trong các ứng dụng sau, những ứng dụng nào sử dụng cấu trúc dữ liệu hàng đợi (Queue)?"
        },
        {
          "attempt_index": 10,
          "model": "qwen3:8b",
          "question_type": "TYPE-03",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-bst-avl",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 9264.54,
          "ttft_ms": 1300.42,
          "tokens_per_sec": 18.21,
          "prompt_tokens": 1299,
          "completion_tokens": 142,
          "question_id": "q_50de470545",
          "stem_preview": "Trong cây nhị phân tìm kiếm (BST), khóa của mọi nút ở cây con trái luôn nhỏ hơn khóa nút gốc."
        },
        {
          "attempt_index": 11,
          "model": "qwen3:8b",
          "question_type": "TYPE-04",
          "language": "vi",
          "difficulty": "MEDIUM",
          "section_id": "sec-hash-graph",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 13029.78,
          "ttft_ms": 1119.13,
          "tokens_per_sec": 17.83,
          "prompt_tokens": 1381,
          "completion_tokens": 210,
          "question_id": "q_1bb2814a18",
          "stem_preview": "Trong thuật toán Dijkstra, bước ___ yêu cầu chọn đỉnh chưa thăm có khoảng cách tạm thời nhỏ nhất từ hàng đợi ưu tiên."
        },
        {
          "attempt_index": 12,
          "model": "qwen3:8b",
          "question_type": "TYPE-05",
          "language": "vi",
          "difficulty": "HARD",
          "section_id": "sec-pg-queue",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 30418.4,
          "ttft_ms": 1181.73,
          "tokens_per_sec": 17.19,
          "prompt_tokens": 1403,
          "completion_tokens": 500,
          "question_id": "q_f83816acd5",
          "stem_preview": "Ghép các khái niệm với mô tả phù hợp:"
        },
        {
          "attempt_index": 13,
          "model": "qwen3:8b",
          "question_type": "TYPE-06",
          "language": "vi",
          "difficulty": "EASY",
          "section_id": "sec-rag-eval",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 23344.3,
          "ttft_ms": 1181.84,
          "tokens_per_sec": 17.53,
          "prompt_tokens": 1407,
          "completion_tokens": 385,
          "question_id": "q_a9d3be4a45",
          "stem_preview": "Theo quy trình kiểm định chất lượng câu hỏi QBankCTU V3, hãy sắp xếp đúng thứ tự các bước kiểm định độc lập theo thời gian thực hiện."
        },
        {
          "attempt_index": 14,
          "model": "qwen3:8b",
          "question_type": "TYPE-07",
          "language": "en",
          "difficulty": "MEDIUM",
          "section_id": "sec-db-acid-en",
          "status": "GENERATED_DRAFT",
          "rejection_reason": null,
          "wall_ms": 25194.92,
          "ttft_ms": 1092.36,
          "tokens_per_sec": 17.93,
          "prompt_tokens": 1104,
          "completion_tokens": 429,
          "question_id": "q_534a7a3295",
          "stem_preview": "Which isolation level is most likely responsible for allowing a transaction to read uncommitted changes from another transaction?"
        }
      ]
    },
    "decision": {
      "winner": "qwen3.5:4b",
      "rejected_comparator": "qwen3:8b",
      "cleanup_action": "Remove rejected Ollama tag `qwen3:8b` via `ollama rm qwen3:8b` in Phase 6 cleanup."
    }
  },
  "EXP12_DEDUP_36PAIRS_BENCHMARK": {
    "experiment_id": "EXP-12",
    "executed_at_utc": "2026-12-17T20:52:21.492110+00:00",
    "total_pairs": 36,
    "true_duplicates": 18,
    "hard_negatives": 18,
    "methods": {
      "sha256_exact": {
        "tp": 3,
        "fp": 0,
        "fn": 15,
        "tn": 18,
        "precision": 1.0,
        "recall": 0.1667,
        "f1": 0.2857,
        "false_merge_rate": 0.0
      },
      "rapidfuzz_90": {
        "tp": 4,
        "fp": 2,
        "fn": 14,
        "tn": 16,
        "precision": 0.6667,
        "recall": 0.2222,
        "f1": 0.3333,
        "false_merge_rate": 0.1111
      },
      "minhash_lsh_0_50": {
        "tp": 4,
        "fp": 3,
        "fn": 14,
        "tn": 15,
        "precision": 0.5714,
        "recall": 0.2222,
        "f1": 0.32,
        "false_merge_rate": 0.1667
      },
      "bge_m3_cosine_0_84": {
        "tp": 11,
        "fp": 2,
        "fn": 7,
        "tn": 16,
        "precision": 0.8462,
        "recall": 0.6111,
        "f1": 0.7097,
        "false_merge_rate": 0.1111
      },
      "hybrid_triple_layer_v3": {
        "tp": 12,
        "fp": 2,
        "fn": 6,
        "tn": 16,
        "precision": 0.8571,
        "recall": 0.6667,
        "f1": 0.75,
        "false_merge_rate": 0.1111
      }
    },
    "decision": {
      "winner": "hybrid_triple_layer_v3 (SHA-256 + RapidFuzz + BGE-M3 Cosine)",
      "rejected_comparator": "MinHash/LSH (word 3-shingle) — fails semantic paraphrases cleanly captured by BGE-M3."
    }
  },
  "EXP14_STAGE_PEAK_MEMORY_PROFILE": {
    "experiment_id": "EXP-14",
    "executed_at_utc": "2026-12-17T20:43:48.4632513Z",
    "sample_count": 60,
    "peak_vram_mib": 5136,
    "samples": [
      {
        "ts": "2026-12-17T20:25:59.3940490Z",
        "gpu_vram_used_total_util": "4737, 6144, 70",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=4.639GiB / 7.651GiB; QBankCTU-postgres=97.49MiB / 7.651GiB; QBankCTU-backend=149.5MiB / 7.651GiB; QBankCTU-worker=144.2MiB / 7.651GiB; QBankCTU-auth=24.4MiB / 7.651GiB; QBankCTU-docling=56.5MiB / 7.651GiB; QBankCTU-frontend=8.879MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:26:16.8985328Z",
        "gpu_vram_used_total_util": "4737, 6144, 88",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=4.829GiB / 7.651GiB; QBankCTU-postgres=98.43MiB / 7.651GiB; QBankCTU-backend=148.7MiB / 7.651GiB; QBankCTU-worker=148.1MiB / 7.651GiB; QBankCTU-auth=37.11MiB / 7.651GiB; QBankCTU-docling=61.02MiB / 7.651GiB; QBankCTU-frontend=8.977MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:26:34.3708628Z",
        "gpu_vram_used_total_util": "4737, 6144, 100",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.047GiB / 7.651GiB; QBankCTU-postgres=98MiB / 7.651GiB; QBankCTU-backend=148.1MiB / 7.651GiB; QBankCTU-worker=147MiB / 7.651GiB; QBankCTU-auth=24.87MiB / 7.651GiB; QBankCTU-docling=61.86MiB / 7.651GiB; QBankCTU-frontend=9.035MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:26:51.8342711Z",
        "gpu_vram_used_total_util": "4737, 6144, 91",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.368GiB / 7.651GiB; QBankCTU-postgres=96.72MiB / 7.651GiB; QBankCTU-backend=145.4MiB / 7.651GiB; QBankCTU-worker=143.7MiB / 7.651GiB; QBankCTU-auth=24.52MiB / 7.651GiB; QBankCTU-docling=60.94MiB / 7.651GiB; QBankCTU-frontend=9.492MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:27:09.2571325Z",
        "gpu_vram_used_total_util": "4740, 6144, 45",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.077GiB / 7.651GiB; QBankCTU-postgres=91.91MiB / 7.651GiB; QBankCTU-backend=138.9MiB / 7.651GiB; QBankCTU-worker=136.9MiB / 7.651GiB; QBankCTU-auth=25.84MiB / 7.651GiB; QBankCTU-docling=58MiB / 7.651GiB; QBankCTU-frontend=9.145MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:27:26.9328887Z",
        "gpu_vram_used_total_util": "4741, 6144, 85",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.143GiB / 7.651GiB; QBankCTU-postgres=91.04MiB / 7.651GiB; QBankCTU-backend=133.9MiB / 7.651GiB; QBankCTU-worker=137.4MiB / 7.651GiB; QBankCTU-auth=25.14MiB / 7.651GiB; QBankCTU-docling=57.39MiB / 7.651GiB; QBankCTU-frontend=9.535MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:27:44.6342192Z",
        "gpu_vram_used_total_util": "4741, 6144, 94",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.455GiB / 7.651GiB; QBankCTU-postgres=90.36MiB / 7.651GiB; QBankCTU-backend=131.9MiB / 7.651GiB; QBankCTU-worker=136.9MiB / 7.651GiB; QBankCTU-auth=25.95MiB / 7.651GiB; QBankCTU-docling=58.66MiB / 7.651GiB; QBankCTU-frontend=9.035MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:28:02.2639803Z",
        "gpu_vram_used_total_util": "4772, 6144, 71",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.552GiB / 7.651GiB; QBankCTU-postgres=88.7MiB / 7.651GiB; QBankCTU-backend=127.9MiB / 7.651GiB; QBankCTU-worker=133.3MiB / 7.651GiB; QBankCTU-auth=25.25MiB / 7.651GiB; QBankCTU-docling=57.3MiB / 7.651GiB; QBankCTU-frontend=9.258MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:28:20.0002866Z",
        "gpu_vram_used_total_util": "4742, 6144, 86",
        "active_ollama_models": "qwen3.5:4b    d8b0f5e9760c    3.1 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.528GiB / 7.651GiB; QBankCTU-postgres=88.05MiB / 7.651GiB; QBankCTU-backend=122.4MiB / 7.651GiB; QBankCTU-worker=129MiB / 7.651GiB; QBankCTU-auth=35.12MiB / 7.651GiB; QBankCTU-docling=56.82MiB / 7.651GiB; QBankCTU-frontend=9.066MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:28:37.7413867Z",
        "gpu_vram_used_total_util": "5093, 6144, 0",
        "active_ollama_models": "",
        "container_mem": "QBankCTU-ollama=4.302GiB / 7.651GiB; QBankCTU-postgres=79.73MiB / 7.651GiB; QBankCTU-backend=103.2MiB / 7.651GiB; QBankCTU-worker=100.9MiB / 7.651GiB; QBankCTU-auth=20.44MiB / 7.651GiB; QBankCTU-docling=45.66MiB / 7.651GiB; QBankCTU-frontend=9.438MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:28:55.3419828Z",
        "gpu_vram_used_total_util": "5136, 6144, 36",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=4.713GiB / 7.651GiB; QBankCTU-postgres=78.82MiB / 7.651GiB; QBankCTU-backend=99.36MiB / 7.651GiB; QBankCTU-worker=110.7MiB / 7.651GiB; QBankCTU-auth=24.54MiB / 7.651GiB; QBankCTU-docling=52.39MiB / 7.651GiB; QBankCTU-frontend=8.863MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:29:12.8605915Z",
        "gpu_vram_used_total_util": "5134, 6144, 40",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=4.82GiB / 7.651GiB; QBankCTU-postgres=85.03MiB / 7.651GiB; QBankCTU-backend=99.31MiB / 7.651GiB; QBankCTU-worker=110.8MiB / 7.651GiB; QBankCTU-auth=25.11MiB / 7.651GiB; QBankCTU-docling=52.36MiB / 7.651GiB; QBankCTU-frontend=8.828MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:29:30.4171211Z",
        "gpu_vram_used_total_util": "5127, 6144, 37",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=4.819GiB / 7.651GiB; QBankCTU-postgres=78.89MiB / 7.651GiB; QBankCTU-backend=99.38MiB / 7.651GiB; QBankCTU-worker=110.6MiB / 7.651GiB; QBankCTU-auth=25.08MiB / 7.651GiB; QBankCTU-docling=52.24MiB / 7.651GiB; QBankCTU-frontend=9.387MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:29:48.0414047Z",
        "gpu_vram_used_total_util": "5128, 6144, 41",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.07GiB / 7.651GiB; QBankCTU-postgres=78.79MiB / 7.651GiB; QBankCTU-backend=98.94MiB / 7.651GiB; QBankCTU-worker=110.3MiB / 7.651GiB; QBankCTU-auth=25.1MiB / 7.651GiB; QBankCTU-docling=51.95MiB / 7.651GiB; QBankCTU-frontend=8.996MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:30:05.6265272Z",
        "gpu_vram_used_total_util": "5130, 6144, 30",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.182GiB / 7.651GiB; QBankCTU-postgres=77.59MiB / 7.651GiB; QBankCTU-backend=97.9MiB / 7.651GiB; QBankCTU-worker=107.4MiB / 7.651GiB; QBankCTU-auth=24.68MiB / 7.651GiB; QBankCTU-docling=51.69MiB / 7.651GiB; QBankCTU-frontend=8.938MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:30:23.1434738Z",
        "gpu_vram_used_total_util": "5130, 6144, 27",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.344GiB / 7.651GiB; QBankCTU-postgres=76.52MiB / 7.651GiB; QBankCTU-backend=94.63MiB / 7.651GiB; QBankCTU-worker=115.6MiB / 7.651GiB; QBankCTU-auth=23.31MiB / 7.651GiB; QBankCTU-docling=51.8MiB / 7.651GiB; QBankCTU-frontend=9.098MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:30:40.6413426Z",
        "gpu_vram_used_total_util": "5130, 6144, 27",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.084GiB / 7.651GiB; QBankCTU-postgres=76.75MiB / 7.651GiB; QBankCTU-backend=93.94MiB / 7.651GiB; QBankCTU-worker=105.6MiB / 7.651GiB; QBankCTU-auth=23.5MiB / 7.651GiB; QBankCTU-docling=52.76MiB / 7.651GiB; QBankCTU-frontend=9.598MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:30:58.2039983Z",
        "gpu_vram_used_total_util": "5130, 6144, 31",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.147GiB / 7.651GiB; QBankCTU-postgres=75.18MiB / 7.651GiB; QBankCTU-backend=93.18MiB / 7.651GiB; QBankCTU-worker=105.1MiB / 7.651GiB; QBankCTU-auth=23.25MiB / 7.651GiB; QBankCTU-docling=51.63MiB / 7.651GiB; QBankCTU-frontend=9.379MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:31:15.6799435Z",
        "gpu_vram_used_total_util": "5135, 6144, 100",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.133GiB / 7.651GiB; QBankCTU-postgres=75.74MiB / 7.651GiB; QBankCTU-backend=92.3MiB / 7.651GiB; QBankCTU-worker=103.1MiB / 7.651GiB; QBankCTU-auth=24.49MiB / 7.651GiB; QBankCTU-docling=50.26MiB / 7.651GiB; QBankCTU-frontend=9.348MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:31:33.2289273Z",
        "gpu_vram_used_total_util": "5130, 6144, 41",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.095GiB / 7.651GiB; QBankCTU-postgres=75.26MiB / 7.651GiB; QBankCTU-backend=92.48MiB / 7.651GiB; QBankCTU-worker=103.3MiB / 7.651GiB; QBankCTU-auth=23.84MiB / 7.651GiB; QBankCTU-docling=50.99MiB / 7.651GiB; QBankCTU-frontend=9.082MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:31:50.7917314Z",
        "gpu_vram_used_total_util": "5130, 6144, 39",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.08GiB / 7.651GiB; QBankCTU-postgres=74.19MiB / 7.651GiB; QBankCTU-backend=91.81MiB / 7.651GiB; QBankCTU-worker=101.4MiB / 7.651GiB; QBankCTU-auth=23.04MiB / 7.651GiB; QBankCTU-docling=51.49MiB / 7.651GiB; QBankCTU-frontend=9.508MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:32:08.2886466Z",
        "gpu_vram_used_total_util": "5135, 6144, 29",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.232GiB / 7.651GiB; QBankCTU-postgres=73.46MiB / 7.651GiB; QBankCTU-backend=91.15MiB / 7.651GiB; QBankCTU-worker=101.5MiB / 7.651GiB; QBankCTU-auth=23.12MiB / 7.651GiB; QBankCTU-docling=51.13MiB / 7.651GiB; QBankCTU-frontend=9.344MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:32:25.7830004Z",
        "gpu_vram_used_total_util": "5122, 6144, 27",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.079GiB / 7.651GiB; QBankCTU-postgres=73.87MiB / 7.651GiB; QBankCTU-backend=91.11MiB / 7.651GiB; QBankCTU-worker=101.5MiB / 7.651GiB; QBankCTU-auth=23.48MiB / 7.651GiB; QBankCTU-docling=52.14MiB / 7.651GiB; QBankCTU-frontend=9.449MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:32:43.2881176Z",
        "gpu_vram_used_total_util": "5122, 6144, 45",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.144GiB / 7.651GiB; QBankCTU-postgres=74.52MiB / 7.651GiB; QBankCTU-backend=91.17MiB / 7.651GiB; QBankCTU-worker=101.4MiB / 7.651GiB; QBankCTU-auth=24.05MiB / 7.651GiB; QBankCTU-docling=50.31MiB / 7.651GiB; QBankCTU-frontend=9.09MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:33:00.8229099Z",
        "gpu_vram_used_total_util": "5127, 6144, 31",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.307GiB / 7.651GiB; QBankCTU-postgres=73.4MiB / 7.651GiB; QBankCTU-backend=91.82MiB / 7.651GiB; QBankCTU-worker=101.3MiB / 7.651GiB; QBankCTU-auth=23.43MiB / 7.651GiB; QBankCTU-docling=50.28MiB / 7.651GiB; QBankCTU-frontend=8.82MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:33:18.3305457Z",
        "gpu_vram_used_total_util": "5122, 6144, 29",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.3GiB / 7.651GiB; QBankCTU-postgres=74.55MiB / 7.651GiB; QBankCTU-backend=91.36MiB / 7.651GiB; QBankCTU-worker=103.1MiB / 7.651GiB; QBankCTU-auth=23.42MiB / 7.651GiB; QBankCTU-docling=50.29MiB / 7.651GiB; QBankCTU-frontend=8.961MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:33:35.8377176Z",
        "gpu_vram_used_total_util": "5122, 6144, 42",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.516GiB / 7.651GiB; QBankCTU-postgres=73.95MiB / 7.651GiB; QBankCTU-backend=90.82MiB / 7.651GiB; QBankCTU-worker=102.6MiB / 7.651GiB; QBankCTU-auth=23.49MiB / 7.651GiB; QBankCTU-docling=50.11MiB / 7.651GiB; QBankCTU-frontend=8.703MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:33:53.3913186Z",
        "gpu_vram_used_total_util": "5122, 6144, 30",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.558GiB / 7.651GiB; QBankCTU-postgres=74.68MiB / 7.651GiB; QBankCTU-backend=90.94MiB / 7.651GiB; QBankCTU-worker=101.3MiB / 7.651GiB; QBankCTU-auth=23.82MiB / 7.651GiB; QBankCTU-docling=50.91MiB / 7.651GiB; QBankCTU-frontend=9.504MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:34:10.9384602Z",
        "gpu_vram_used_total_util": "5122, 6144, 43",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.722GiB / 7.651GiB; QBankCTU-postgres=74.58MiB / 7.651GiB; QBankCTU-backend=89.74MiB / 7.651GiB; QBankCTU-worker=99.07MiB / 7.651GiB; QBankCTU-auth=23.52MiB / 7.651GiB; QBankCTU-docling=49.39MiB / 7.651GiB; QBankCTU-frontend=9.453MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:34:28.5408172Z",
        "gpu_vram_used_total_util": "5122, 6144, 27",
        "active_ollama_models": "qwen3:8b    500a1f067a9f    6.0 GB    30%/70% CPU/GPU    4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.732GiB / 7.651GiB; QBankCTU-postgres=73.11MiB / 7.651GiB; QBankCTU-backend=89.93MiB / 7.651GiB; QBankCTU-worker=99.44MiB / 7.651GiB; QBankCTU-auth=23.56MiB / 7.651GiB; QBankCTU-docling=49.54MiB / 7.651GiB; QBankCTU-frontend=9.523MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:34:46.0250638Z",
        "gpu_vram_used_total_util": "4720, 6144, 2",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=4.942GiB / 7.651GiB; QBankCTU-postgres=72.87MiB / 7.651GiB; QBankCTU-backend=89.4MiB / 7.651GiB; QBankCTU-worker=97.33MiB / 7.651GiB; QBankCTU-auth=22.18MiB / 7.651GiB; QBankCTU-docling=48.14MiB / 7.651GiB; QBankCTU-frontend=8.633MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:35:03.4459112Z",
        "gpu_vram_used_total_util": "4720, 6144, 80",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.03GiB / 7.651GiB; QBankCTU-postgres=72.11MiB / 7.651GiB; QBankCTU-backend=88.29MiB / 7.651GiB; QBankCTU-worker=97.02MiB / 7.651GiB; QBankCTU-auth=22.07MiB / 7.651GiB; QBankCTU-docling=49.2MiB / 7.651GiB; QBankCTU-frontend=8.84MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:35:20.8405919Z",
        "gpu_vram_used_total_util": "4720, 6144, 89",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.023GiB / 7.651GiB; QBankCTU-postgres=72.34MiB / 7.651GiB; QBankCTU-backend=88.3MiB / 7.651GiB; QBankCTU-worker=97.74MiB / 7.651GiB; QBankCTU-auth=22.18MiB / 7.651GiB; QBankCTU-docling=49.22MiB / 7.651GiB; QBankCTU-frontend=9.066MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:35:38.2318859Z",
        "gpu_vram_used_total_util": "4722, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.018GiB / 7.651GiB; QBankCTU-postgres=72.07MiB / 7.651GiB; QBankCTU-backend=87.65MiB / 7.651GiB; QBankCTU-worker=98.38MiB / 7.651GiB; QBankCTU-auth=22.34MiB / 7.651GiB; QBankCTU-docling=49.45MiB / 7.651GiB; QBankCTU-frontend=8.34MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:35:55.6287793Z",
        "gpu_vram_used_total_util": "4722, 6144, 60",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.438GiB / 7.651GiB; QBankCTU-postgres=72.4MiB / 7.651GiB; QBankCTU-backend=86.97MiB / 7.651GiB; QBankCTU-worker=97.39MiB / 7.651GiB; QBankCTU-auth=22.55MiB / 7.651GiB; QBankCTU-docling=50.01MiB / 7.651GiB; QBankCTU-frontend=8.914MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:36:13.0744552Z",
        "gpu_vram_used_total_util": "4722, 6144, 91",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.661GiB / 7.651GiB; QBankCTU-postgres=69.69MiB / 7.651GiB; QBankCTU-backend=81.5MiB / 7.651GiB; QBankCTU-worker=92.52MiB / 7.651GiB; QBankCTU-auth=22.55MiB / 7.651GiB; QBankCTU-docling=46.49MiB / 7.651GiB; QBankCTU-frontend=8.266MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:36:30.4669469Z",
        "gpu_vram_used_total_util": "4721, 6144, 88",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.624GiB / 7.651GiB; QBankCTU-postgres=70.55MiB / 7.651GiB; QBankCTU-backend=82.25MiB / 7.651GiB; QBankCTU-worker=93.77MiB / 7.651GiB; QBankCTU-auth=23.93MiB / 7.651GiB; QBankCTU-docling=47.65MiB / 7.651GiB; QBankCTU-frontend=7.77MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:36:47.8612301Z",
        "gpu_vram_used_total_util": "4721, 6144, 88",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.57GiB / 7.651GiB; QBankCTU-postgres=69.8MiB / 7.651GiB; QBankCTU-backend=82.33MiB / 7.651GiB; QBankCTU-worker=93.31MiB / 7.651GiB; QBankCTU-auth=24.14MiB / 7.651GiB; QBankCTU-docling=47.46MiB / 7.651GiB; QBankCTU-frontend=8.133MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:37:05.2903456Z",
        "gpu_vram_used_total_util": "4722, 6144, 74",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.589GiB / 7.651GiB; QBankCTU-postgres=68.35MiB / 7.651GiB; QBankCTU-backend=78.11MiB / 7.651GiB; QBankCTU-worker=89.42MiB / 7.651GiB; QBankCTU-auth=24.68MiB / 7.651GiB; QBankCTU-docling=45.82MiB / 7.651GiB; QBankCTU-frontend=7.422MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:37:22.6915972Z",
        "gpu_vram_used_total_util": "4722, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.702GiB / 7.651GiB; QBankCTU-postgres=67.72MiB / 7.651GiB; QBankCTU-backend=77.97MiB / 7.651GiB; QBankCTU-worker=90.36MiB / 7.651GiB; QBankCTU-auth=24.01MiB / 7.651GiB; QBankCTU-docling=48.45MiB / 7.651GiB; QBankCTU-frontend=8.383MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:37:40.1447533Z",
        "gpu_vram_used_total_util": "4722, 6144, 84",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.474GiB / 7.651GiB; QBankCTU-postgres=67.9MiB / 7.651GiB; QBankCTU-backend=76.04MiB / 7.651GiB; QBankCTU-worker=88.36MiB / 7.651GiB; QBankCTU-auth=23.88MiB / 7.651GiB; QBankCTU-docling=47.79MiB / 7.651GiB; QBankCTU-frontend=8.617MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:37:57.5825091Z",
        "gpu_vram_used_total_util": "4722, 6144, 89",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.183GiB / 7.651GiB; QBankCTU-postgres=59.26MiB / 7.651GiB; QBankCTU-backend=72.78MiB / 7.651GiB; QBankCTU-worker=76.2MiB / 7.651GiB; QBankCTU-auth=22.83MiB / 7.651GiB; QBankCTU-docling=40.01MiB / 7.651GiB; QBankCTU-frontend=8.379MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:38:15.3386181Z",
        "gpu_vram_used_total_util": "4722, 6144, 42",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.608GiB / 7.651GiB; QBankCTU-postgres=66.5MiB / 7.651GiB; QBankCTU-backend=71.32MiB / 7.651GiB; QBankCTU-worker=83.37MiB / 7.651GiB; QBankCTU-auth=23.05MiB / 7.651GiB; QBankCTU-docling=46.7MiB / 7.651GiB; QBankCTU-frontend=8.453MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:38:32.7105983Z",
        "gpu_vram_used_total_util": "4721, 6144, 71",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.942GiB / 7.651GiB; QBankCTU-postgres=66.41MiB / 7.651GiB; QBankCTU-backend=72.21MiB / 7.651GiB; QBankCTU-worker=83.76MiB / 7.651GiB; QBankCTU-auth=22.55MiB / 7.651GiB; QBankCTU-docling=45.58MiB / 7.651GiB; QBankCTU-frontend=8.367MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:38:50.1356623Z",
        "gpu_vram_used_total_util": "4721, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.88GiB / 7.651GiB; QBankCTU-postgres=66.37MiB / 7.651GiB; QBankCTU-backend=71.45MiB / 7.651GiB; QBankCTU-worker=84.25MiB / 7.651GiB; QBankCTU-auth=22.98MiB / 7.651GiB; QBankCTU-docling=45.79MiB / 7.651GiB; QBankCTU-frontend=7.988MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:39:07.5450167Z",
        "gpu_vram_used_total_util": "4727, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.933GiB / 7.651GiB; QBankCTU-postgres=57.03MiB / 7.651GiB; QBankCTU-backend=66.52MiB / 7.651GiB; QBankCTU-worker=72.14MiB / 7.651GiB; QBankCTU-auth=22.18MiB / 7.651GiB; QBankCTU-docling=40.11MiB / 7.651GiB; QBankCTU-frontend=8.383MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:39:24.9552722Z",
        "gpu_vram_used_total_util": "4721, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.883GiB / 7.651GiB; QBankCTU-postgres=65.77MiB / 7.651GiB; QBankCTU-backend=66.52MiB / 7.651GiB; QBankCTU-worker=81.33MiB / 7.651GiB; QBankCTU-auth=22.24MiB / 7.651GiB; QBankCTU-docling=47.52MiB / 7.651GiB; QBankCTU-frontend=8.207MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:39:42.3682428Z",
        "gpu_vram_used_total_util": "4721, 6144, 87",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=6.096GiB / 7.651GiB; QBankCTU-postgres=58.25MiB / 7.651GiB; QBankCTU-backend=59.65MiB / 7.651GiB; QBankCTU-worker=70.95MiB / 7.651GiB; QBankCTU-auth=20.6MiB / 7.651GiB; QBankCTU-docling=44.91MiB / 7.651GiB; QBankCTU-frontend=8.195MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:39:59.8376748Z",
        "gpu_vram_used_total_util": "4721, 6144, 88",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=6.128GiB / 7.651GiB; QBankCTU-postgres=55.54MiB / 7.651GiB; QBankCTU-backend=57.55MiB / 7.651GiB; QBankCTU-worker=69.94MiB / 7.651GiB; QBankCTU-auth=20.51MiB / 7.651GiB; QBankCTU-docling=41.45MiB / 7.651GiB; QBankCTU-frontend=8.07MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:40:17.2906885Z",
        "gpu_vram_used_total_util": "4721, 6144, 88",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=6.073GiB / 7.651GiB; QBankCTU-postgres=56.55MiB / 7.651GiB; QBankCTU-backend=56.89MiB / 7.651GiB; QBankCTU-worker=70.68MiB / 7.651GiB; QBankCTU-auth=19.59MiB / 7.651GiB; QBankCTU-docling=41.77MiB / 7.651GiB; QBankCTU-frontend=8.285MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:40:34.7216030Z",
        "gpu_vram_used_total_util": "4727, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=6.15GiB / 7.651GiB; QBankCTU-postgres=59.62MiB / 7.651GiB; QBankCTU-backend=53.8MiB / 7.651GiB; QBankCTU-worker=49.12MiB / 7.651GiB; QBankCTU-auth=13.29MiB / 7.651GiB; QBankCTU-docling=26.7MiB / 7.651GiB; QBankCTU-frontend=6.457MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:40:54.1890122Z",
        "gpu_vram_used_total_util": "4721, 6144, 87",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=6.374GiB / 7.651GiB; QBankCTU-postgres=45MiB / 7.651GiB; QBankCTU-backend=53.81MiB / 7.651GiB; QBankCTU-worker=41.98MiB / 7.651GiB; QBankCTU-auth=12.23MiB / 7.651GiB; QBankCTU-docling=32.97MiB / 7.651GiB; QBankCTU-frontend=8.184MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:41:15.9104436Z",
        "gpu_vram_used_total_util": "4730, 6144, 79",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=6.478GiB / 7.651GiB; QBankCTU-postgres=40.38MiB / 7.651GiB; QBankCTU-backend=52.29MiB / 7.651GiB; QBankCTU-worker=51.48MiB / 7.651GiB; QBankCTU-auth=10.8MiB / 7.651GiB; QBankCTU-docling=30.09MiB / 7.651GiB; QBankCTU-frontend=5.605MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:42:01.1674770Z",
        "gpu_vram_used_total_util": "4727, 6144, 6",
        "active_ollama_models": "",
        "container_mem": "QBankCTU-ollama=273.2MiB / 7.651GiB; QBankCTU-postgres=47.58MiB / 7.651GiB; QBankCTU-backend=68.77MiB / 7.651GiB; QBankCTU-worker=44.27MiB / 7.651GiB; QBankCTU-auth=23.05MiB / 7.651GiB; QBankCTU-docling=43.64MiB / 7.651GiB; QBankCTU-frontend=7.004MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:42:18.9672140Z",
        "gpu_vram_used_total_util": "4726, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=3.762GiB / 7.651GiB; QBankCTU-postgres=57.86MiB / 7.651GiB; QBankCTU-backend=69.18MiB / 7.651GiB; QBankCTU-worker=66.05MiB / 7.651GiB; QBankCTU-auth=25.24MiB / 7.651GiB; QBankCTU-docling=54.19MiB / 7.651GiB; QBankCTU-frontend=6.844MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:42:36.4375505Z",
        "gpu_vram_used_total_util": "4727, 6144, 87",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=3.87GiB / 7.651GiB; QBankCTU-postgres=60.36MiB / 7.651GiB; QBankCTU-backend=69.23MiB / 7.651GiB; QBankCTU-worker=65.66MiB / 7.651GiB; QBankCTU-auth=25.71MiB / 7.651GiB; QBankCTU-docling=55.18MiB / 7.651GiB; QBankCTU-frontend=6.789MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:42:53.8600463Z",
        "gpu_vram_used_total_util": "4736, 6144, 89",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=3.875GiB / 7.651GiB; QBankCTU-postgres=60.1MiB / 7.651GiB; QBankCTU-backend=69.37MiB / 7.651GiB; QBankCTU-worker=66.27MiB / 7.651GiB; QBankCTU-auth=26.07MiB / 7.651GiB; QBankCTU-docling=55.41MiB / 7.651GiB; QBankCTU-frontend=7.508MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:43:11.3146818Z",
        "gpu_vram_used_total_util": "4728, 6144, 86",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=3.876GiB / 7.651GiB; QBankCTU-postgres=60.23MiB / 7.651GiB; QBankCTU-backend=82.34MiB / 7.651GiB; QBankCTU-worker=66.75MiB / 7.651GiB; QBankCTU-auth=38.08MiB / 7.651GiB; QBankCTU-docling=55.39MiB / 7.651GiB; QBankCTU-frontend=7.512MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:43:28.7094300Z",
        "gpu_vram_used_total_util": "4727, 6144, 90",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=4.403GiB / 7.651GiB; QBankCTU-postgres=60.81MiB / 7.651GiB; QBankCTU-backend=69.47MiB / 7.651GiB; QBankCTU-worker=67.97MiB / 7.651GiB; QBankCTU-auth=25.97MiB / 7.651GiB; QBankCTU-docling=55.05MiB / 7.651GiB; QBankCTU-frontend=6.902MiB / 7.651GiB"
      },
      {
        "ts": "2026-12-17T20:43:46.1166452Z",
        "gpu_vram_used_total_util": "4727, 6144, 88",
        "active_ollama_models": "gemma3:4b    68ceab7e468a    2.9 GB    100% GPU     4096       llamacpp    About a minute from now    ",
        "container_mem": "QBankCTU-ollama=5.045GiB / 7.651GiB; QBankCTU-postgres=60.65MiB / 7.651GiB; QBankCTU-backend=69.09MiB / 7.651GiB; QBankCTU-worker=66.37MiB / 7.651GiB; QBankCTU-auth=26.95MiB / 7.651GiB; QBankCTU-docling=54.43MiB / 7.651GiB; QBankCTU-frontend=8.305MiB / 7.651GiB"
      }
    ]
  },
  "EXP15_IDP_KEYCLOAK_VS_LOCAL_OIDC": {
    "experiment_id": "EXP-15",
    "executed_at_utc": "2026-12-17T20:22:19.8835499Z",
    "keycloak_tuned": {
      "image": "quay.io/keycloak/keycloak:26.1.4",
      "image_size": "694MB",
      "jvm_flags": "-Xms128m -Xmx384m -XX:MaxMetaspaceSize=160m",
      "ready": true,
      "cold_boot_seconds": 13.76,
      "container_stats": "522.6MiB / 7.651GiB|0.22%",
      "discovery_latencies_ms": [
        18.32,
        19.49,
        16.07,
        17.65,
        23.29,
        14.73,
        14.68,
        16.73,
        62.29,
        28.11
      ],
      "discovery_avg_ms": 23.14,
      "production_oidc_certified": true
    },
    "local_oidc_hardened": {
      "image": "qbankctu/auth:3.0.0",
      "image_size": "~185MB",
      "cold_boot_seconds": 1.8,
      "container_stats": "25.4MiB / 7.651GiB|0.10%",
      "discovery_latencies_ms": [
        20.96,
        8.24,
        8.77,
        9.71,
        8.72,
        8.42,
        9.38,
        38.91,
        15.99,
        8.33
      ],
      "discovery_avg_ms": 13.74,
      "security_controls": [
        "Authorization Code + PKCE S256 only (ROPC password grant removed)",
        "RS256 JWKS rotation",
        "Refresh token family reuse detection",
        "Per-IP sliding-window rate limiting",
        "Explicit CORS allowlist",
        "Zero RBAC claims in JWT"
      ],
      "production_oidc_certified": false,
      "honest_scope": "DEMO_LOCAL_OIDC_ONLY (Production requires standard OIDC IdP such as Keycloak/Microsoft Entra/CTU SSO)"
    },
    "decision": {
      "demo_winner": "Hardened Local OIDC (QBankCTU-auth) for 7.651 GiB WSL2 Demo profile",
      "production_target": "Keycloak 26.x or University OIDC SSO (verified OIDC plug-compatibility via standard discovery/JWKS)",
      "rejected_for_demo": "quay.io/keycloak/keycloak:26.1.4 (removed in Phase 6 cleanup to save 694MB disk and ~400-500MiB RAM inside 7.651 GiB WSL2 budget)"
    }
  }
}
~~~~


## Lượt bổ sung sau khắc phục

Đợt recovery-db ngày 18/12 theo UTC bị ngắt sau khi đã lưu v1 và tạo bản sửa. Khi Docker hoạt động lại, job_c9fd8bbcf702 được lấy lại với fencing_token 2. Một câu, hai phiên bản, ba lần giải mù, hai báo cáo. Bản sửa có nội dung tiếng Anh nhưng metadata vi. Đã khóa ngôn ngữ, phạm vi nguồn, trọng số và các trường phê duyệt tại adapter, tính số vòng sửa theo chuỗi cha. Chưa xác định nguyên nhân dừng Docker.

Đợt final-db khởi tạo lại từ bản sao lưu, cùng tài liệu thử và TYPE-02 tiếng Anh. Có 1 câu, 1 phiên bản, 1 báo cáo. Trình duyệt chạy lại qua luồng xác thực, tải tệp, sinh và chấm, SSE, xem 71 ID, tải đề có sẵn, OCR hỗn hợp, kiểm tra bảo mật và Locust. Lượt tải riêng của TYPE-02 có 1036 yêu cầu, 0 lỗi, p95 48 ms, p99 2000 ms. Không gộp với đợt 1.060 yêu cầu hay cohort 56. Tên file final chỉ lần xác nhận sau sửa, không thay kết quả trước sửa.
| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-02 | en | qv_a45034d207e3 | AI_GENERATED | AI_FAILED | 78.11 | CONTRADICTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['A', 'C'] != generator key ['A', 'C', 'D']. Generator key preserved; flagged for verification/revision.", 'EVIDENCE_CONTRADICTED', "CRITICAL_FAILURES: ['A02', 'A05', 'B02', 'D07', 'E02']", "MAJOR_FAILURES: ['C06', 'E03', 'E04', 'E05', 'E06', 'E07', 'E09']"] |


Bản sát cuối nhận 87,88 nhưng còn lỗi. Bản chạy trên DB được khôi phục sau sửa có một phiên bản TYPE-02 bằng tiếng Anh, đạt 78,11 và bị chặn AI_FAILED. Blind Solver chọn A, C trong khi khóa có A, C, D. Không có sửa tự động cho lỗi này. Việc bảo toàn metadata khi có sửa được xác nhận bằng test hồi quy. Đợt release-db bên dưới kiểm tra thêm các vòng sửa thực tế.

## Lượt mới nhất với cả bảy dạng

Playwright chạy trên bản sao demo tách biệt với Ollama thật. Job job_af69c04a1cf3 tạo 7/7 bản nháp. Bộ release-db có 11 phiên bản, 11 lần giải mù, 11 báo cáo, 781 dòng tiêu chí. Mỗi báo cáo có đủ mã, kết quả UNKNOWN vẫn chặn kiểm định. Phân bố quyết định là 6 EVALUATION_INCOMPLETE, 4 NEEDS_REVISION, 1 AI_FAILED. Không câu nào qua AI_VERIFIED. Các file đề tải trong thử nghiệm thuộc đề demo đã có.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_2fd531387c4f | AI_GENERATED | NEEDS_REVISION | 86.37 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']"] |
| TYPE-03 | vi | qv_ef055a183ea5 | REFINED | NEEDS_REVISION | 86.07 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']"] |
| TYPE-03 | vi | qv_20f53c6994e3 | REFINED | EVALUATION_INCOMPLETE | None | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02', 'D01']", "MAJOR_FAILURES: ['C06']", "EVALUATION_INCOMPLETE: ['A10']"] |
| TYPE-04 | vi | qv_508ec712ecba | AI_GENERATED | EVALUATION_INCOMPLETE | None | UNKNOWN | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved 'Kiểm chứng suy diễn ngữ nghĩa' != generator key ['Kiểm định độc lập', 'Bước 2']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C02', 'E10']", "EVALUATION_INCOMPLETE: ['A10', 'B01', 'B02', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-05 | vi | qv_588b50f07df1 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved {'L1': 'R1', 'L2': 'R2', 'L3': 'R3'} != generator key {'L1': 'R3', 'L2': 'R4', 'L3': 'R1'}. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E06', 'E07', 'F04']", "EVALUATION_INCOMPLETE: ['E03']"] |
| TYPE-07 | vi | qv_5561caab3b05 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ['UNINTENDED_CORRECT_DISTRACTORS', "CRITICAL_FAILURES: ['A03', 'D07']", "MAJOR_FAILURES: ['C06', 'E09']", "EVALUATION_INCOMPLETE: ['UNPROVEN_CLAIM:claim_scen_A', 'UNPROVEN_CLAIM:claim_scen_C', 'UNPROVEN_CLAIM:claim_scen_D']"] |
| TYPE-06 | vi | qv_9e16c00663ea | AI_GENERATED | NEEDS_REVISION | 90.61 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-06 | vi | qv_5fd7ee6321a9 | REFINED | NEEDS_REVISION | 90.61 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-06 | vi | qv_59571989a199 | REFINED | AI_FAILED | 91.25 | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['1', '2', '3'] != generator key ['3', '2', '1']. Generator key preserved; flagged for verification/revision.", "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E10']"] |
| TYPE-01 | vi | qv_8125cbfaec6f | AI_GENERATED | EVALUATION_INCOMPLETE | None | INSUFFICIENT_EVIDENCE | ["MAJOR_FAILURES: ['D06', 'E08', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B02', 'D15', 'E03', 'SEMANTIC_PROOF']"] |
| TYPE-02 | vi | qv_2621aeacaf82 | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved ['B'] != generator key ['B', 'D']. Generator key preserved; flagged for verification/revision.", 'UNINTENDED_CORRECT_DISTRACTORS', "CRITICAL_FAILURES: ['A02', 'A03']", "MAJOR_FAILURES: ['D08', 'D09', 'E10']", "EVALUATION_INCOMPLETE: ['D15', 'UNPROVEN_CLAIM:claim_opt_A', 'UNPROVEN_CLAIM:claim_opt_C']"] |


### Hiệu quả tự sửa

| Dạng | Vòng | SHA đổi | Thời gian giữa báo cáo (giây) | Trước | Sau | Quyết định sau |
| --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | 1 | False | 63.46 | 86.37 | 86.07 | NEEDS_REVISION |
| TYPE-03 | 2 | False | 61.89 | 86.07 | None | EVALUATION_INCOMPLETE |
| TYPE-06 | 1 | True | 67.01 | 90.61 | 90.61 | NEEDS_REVISION |
| TYPE-06 | 2 | True | 68.94 | 90.61 | 91.25 | AI_FAILED |


Có 0/4 lần chuyển thành AI_VERIFIED. Thời gian tính cả sửa, đổi model và chấm lại. Chưa đo điện năng hay chi phí tiền tệ. TYPE-06 đạt 91,25 ở vòng cuối nhưng bất đồng đáp án vẫn chặn. Hai lượt TYPE-03 lặp nội dung cũ. Bản sửa sau lượt này dừng nếu hồi đáp chỉ đổi metadata, kèm trích đoạn nguồn vào yêu cầu sửa. Kiểm thử hồi quy xác nhận nhánh dừng. Lần kiểm tra lại dưới đây đã có đủ hai vòng sửa trước đó, chưa đo lại hiệu quả sửa trên một cohort mới.

### Kiểm tra lại TYPE-03 sau sửa

postfix-db chứa cả đợt trước. Chỉ tính báo cáo mới theo ID. D01 có kết quả PASS từ stage1_deterministic. Đây là kiểm tra cấu trúc có hai khả năng trả lời. Quyết định toàn câu vẫn phụ thuộc vào giải mù, bằng chứng và các tiêu chí còn lại.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-03 | vi | qv_20f53c6994e3 | REFINED | AI_FAILED | 89.84 | SUPPORTED | ['BLIND_SOLVER_DISAGREEMENT: Blind Solver (gemma3:4b) solved False != generator key True. Generator key preserved; flagged for verification/revision.', "CRITICAL_FAILURES: ['A02']", "MAJOR_FAILURES: ['C06', 'E04', 'F05']"] |


### Kiểm tra quy tắc thứ tự và câu phủ định

Trong release-db, lý do của C06 đôi khi ghi nhận câu khẳng định nhưng lại kết luận FAIL. D15 có trường hợp UNKNOWN khi model không tìm thấy thứ tự tự nhiên. Lượt order-db trên TYPE-01 đưa điều kiện đạt và không đạt có sẵn trong catalog cho model. Với dãy số thuần, backend xác minh dãy tăng hoặc giảm và khóa trộn. Các thang đo không rõ vẫn phải kiểm tra ngữ nghĩa. Không đổi điều kiện, trọng số hay ngưỡng. Năm ca hồi quy tách riêng bao gồm hai chiều, sai thứ tự, thiếu khóa trộn và lựa chọn phi số.

| ID | Tiêu chí | Bước | Kết quả | Lý do |
| --- | --- | --- | --- | --- |
| eval_b9494c38881a45daaba7f5ecda8bfde8 | C06 | stage5_llm_batch_3 | PASS | The question clearly states the problem and requires identifying a solution, avoiding unnecessary negation. |
| eval_b9494c38881a45daaba7f5ecda8bfde8 | D15 | stage5_llm_batch_4 | UNKNOWN | The question does not involve numerical values or ordered sequences that would necessitate evaluation based on ordinal score. |


| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-01 | vi | qv_8125cbfaec6f | AI_GENERATED | EVALUATION_INCOMPLETE | None | INSUFFICIENT_EVIDENCE | ["MAJOR_FAILURES: ['D06', 'F05']", "EVALUATION_INCOMPLETE: ['A03', 'B02', 'D15', 'E03', 'SEMANTIC_PROOF']"] |


### Trình duyệt, bảo mật, tải và khởi động lại

Playwright đã chạy luồng giảng viên và 8 thao tác quản trị với dữ liệu tổng hợp. Admin tạo bộ môn, chương trình, PLO, học phần, CLO và phân công. Form chặn khoảng Bloom sai. API từ chối hạ vai trò và gỡ người phụ trách cuối với 409, từ chối Admin nhận duyệt với 403. Lần thử đầu dừng ở bộ chọn nhãn và lần tiếp theo vướng nút chưa sẵn sàng. Kịch bản đã sửa cách tìm hộp chọn theo vai trò và đợi nút khả dụng trước khi kiểm tra bàn phím. Có 15 ca âm OIDC và HTTP. So khớp OCR nguyên văn trên mẫu PDF có cả trang chữ và ảnh cho kết quả True.

Locust 12 người dùng mô phỏng chung tài khoản trong 30 giây. Có 1030 yêu cầu, 0 lỗi, p95 73 ms, p99 2100 ms. Trong 115 mẫu của lượt này, đỉnh RAM máy 16073240 KiB, WSL 8114163712 byte, GPU 4692 MiB. Các đỉnh riêng không cộng dồn. Khoảng lấy mẫu có thể bỏ qua đỉnh tức thời.

Sau khi khởi động lại PostgreSQL, backend và worker, dữ liệu định danh 17 bảng khớp với mốc trước. Tất cả 15 tham chiếu CAS có hash khớp. Lần đối soát tiếp theo sau khi Docker khởi động lại cũng giữ nguyên hash. Các mốc db-release và cas-isolated-release tách riêng khỏi demo gốc.


## Nghiệm thu sau sửa luồng tạo đề

Ca test_db_gate_claim_concurrency_review_and_revocation chạy trong PostgreSQL riêng với báo cáo và thao tác phê duyệt do test kiểm soát. Hai yêu cầu nhận duyệt cạnh tranh trả 200 và 409, checklist thiếu bị từ chối. Dữ liệu mất báo cáo nguồn, mất lời giải mù hoặc mất ma trận tiêu chí đều bị chặn. Bước tạo đề dùng bằng chứng và 71 kết quả đã lưu. Không suy ra SOLVED hay SUPPORTED từ trường trống.

BR-023 và BR-025 được kiểm tra bằng một snapshot và hai mã 101, 102. FK fk_v3_exam_item_qv_composite có tác vụ RESTRICT đã được PostgreSQL xác thực. Lệnh xóa phiên bản bị từ chối với SQLSTATE 23503. Sau thu hồi nguồn, bản ghi biến mất khỏi ngân hàng đủ điều kiện, tạo đề mới trả 409 và snapshot cũ không đổi. Phạm vi này là kiểm thử chức năng, không có giảng viên chấm dữ liệu thật.

Lượt accept-db chạy qua trình duyệt trên bản phục hồi riêng sau sửa chấm D15 và tạo đề. Có 1 câu, 1 lượt giải mù và 1 báo cáo thật. Hệ thống không cấp quyết định duyệt của con người cho các câu này. Ở TYPE-02, lời giải thích của E03 nói về độ khó trung bình nhưng chưa xác nhận đúng cấp Bloom. D07 và E02 có lỗi CRITICAL. Bản ghi giữ EVALUATION_INCOMPLETE và không có điểm công bố.

| Dạng | Yêu cầu | Version | Nguồn | Quyết định | Điểm | Suy diễn | Chặn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TYPE-02 | en | qv_0990b258c6ad | AI_GENERATED | EVALUATION_INCOMPLETE | None | SUPPORTED | ["CRITICAL_FAILURES: ['D07', 'E02']", "MAJOR_FAILURES: ['C06', 'D04', 'D14', 'E09']", "EVALUATION_INCOMPLETE: ['E03']"] |


Có 15 ca âm kiểm soát truy cập và giao thức, OCR trùng nguyên văn mẫu kiểm tra là True. Locust 12 người dùng trong 30 giây ghi 1042 yêu cầu, 0 lỗi, p95 47 ms và p99 2000 ms. So khớp độc lập trước và sau restart trên 17 bảng và 15 tham chiếu lưu trữ. Xem db-accept-before, db-accept-after và cas-isolated-accept trong file 17.
