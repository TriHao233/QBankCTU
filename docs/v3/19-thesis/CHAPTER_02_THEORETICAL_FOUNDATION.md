# CHAPTER 02 THEORETICAL FOUNDATION · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# CHƯƠNG 2. CƠ SỞ LÝ THUYẾT

Chương này trình bày đầy đủ 23 nền tảng lý thuyết cốt lõi của QBankCTU V3. Mỗi nội dung bao gồm: *Định nghĩa, Nguyên lý hoạt động, Công thức (nếu có), Ưu điểm, Hạn chế, Lý do áp dụng, Nguồn tham khảo đã xác minh (`S01–S35`) và Liên hệ triển khai cụ thể trong QBankCTU V3*.

---

## 2.1. Large Language Model (LLM)
- **Định nghĩa:** Mô hình ngôn ngữ tự hồi quy dựa trên kiến trúc Transformer (Decoder-only) huấn luyện trên kho văn bản cực lớn, có khả năng suy luận, tóm tắt và sinh đầu ra có cấu trúc JSON.
- **Nguyên lý & Công thức:** Tối ưu xác suất chuỗi token $P(w_1, \dots, w_T) = \prod_{t=1}^T P(w_t \mid w_{<t}; \theta)$ dựa trên cơ chế Multi-Head Self-Attention $\text{Attention}(Q,K,V) = \text{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right)V$.
- **Ưu điểm / Hạn chế:** Linh hoạt đa ngành, hỗ trợ tiếng Việt–Anh; nhưng dễ ảo giác (*hallucination*), nhạy cảm với prompt injection và thiếu bảo đảm chính xác toán học.
- **Lý do áp dụng & Liên hệ QBankCTU V3:** Dùng để sinh câu hỏi (Model A) và kiểm định sư phạm/giải độc lập (Model B), luôn đặt trong vòng kiểm soát RAG + SymPy + Pydantic + Human Review. **Nguồn:** [S15], [S22], [S32], [S33].

## 2.2. Local LLM (Mô hình Ngôn ngữ Cục bộ)
- **Định nghĩa:** Triển khai trọng số LLM mở trực tiếp trên hạ tầng nội bộ (Ollama / llama.cpp / vLLM) thay vì gửi dữ liệu qua Cloud API bên thứ ba.
- **Nguyên lý:** Phục vụ mô hình qua HTTP cục bộ với kiểm soát chặt `num_ctx`, `temperature` và giải phóng bộ nhớ `keep_alive=0`.
- **Ưu điểm / Hạn chế:** Bảo mật tuyệt đối học liệu và đề thi mật của trường, chi phí biên bằng 0; hạn chế là giới hạn kích thước mô hình bởi VRAM phần cứng.
- **Liên hệ QBankCTU V3:** Demo chạy tuần tự `Qwen3.5-4B` [S32] và `Gemma-3-4B-IT` [S33] trên RTX 3060 6GB qua `SequentialStageGPUScheduler` (`gpu_scheduler.py`). **Nguồn:** [S32], [S33], [S28].

## 2.3. Quantization (Lượng tử hóa Mô hình)
- **Định nghĩa:** Kỹ thuật giảm độ chính xác biểu diễn trọng số mạng nơ-ron từ FP16/BF16 xuống 4-bit (`Q4_K_M`, AWQ, GPTQ) nhằm cắt giảm bộ nhớ VRAM và tăng băng thông suy luận.
- **Nguyên lý:** Ánh xạ khối trọng số thực $W$ sang số nguyên $q = \text{round}(W/s) + z$ kèm hệ số tỷ lệ $s$ theo từng nhóm (group-wise quantization), giảm kích thước mô hình 4B từ ~8 GB (FP16) xuống ~2.6–2.8 GB (4-bit).
- **Ưu điểm / Hạn chế:** Cho phép chạy mô hình 4B mượt trên GPU 6 GB VRAM; có thể suy giảm nhẹ độ chính xác suy luận sâu ở mức lượng tử quá thấp (<4-bit).
- **Liên hệ QBankCTU V3:** Sử dụng `Q4_K_M` với `num_ctx=4096` để mỗi giai đoạn LLM chiếm ~3.3–3.8 GB VRAM <= 6,144 MiB. **Nguồn:** [S32], [S33].

## 2.4. Retrieval-Augmented Generation (RAG)
- **Định nghĩa:** Khung kết hợp truy xuất tài liệu phi tham số (non-parametric memory) với sinh ngôn ngữ tham số (parametric LLM) để neo câu trả lời vào nguồn xác thực (Lewis et al., 2020 [S16]).
- **Nguyên lý & Công thức:** $P(y \mid x) \approx \sum_{z \in \text{Top-}K(x)} P_\eta(z \mid x) \cdot P_\theta(y \mid x, z)$.
- **Ưu điểm / Hạn chế:** Giảm ảo giác và cập nhật tri thức mà không cần fine-tuning; nhưng Vanilla RAG dễ bỏ sót nội dung xa khi chỉ lấy Top-K.
- **Liên hệ QBankCTU V3:** Kết hợp Global Knowledge Map + Hybrid RAG + CRAG nội bộ (`backend/modules/rag/`). **Nguồn:** [S16], [S23].

## 2.5. Dense Embedding (Biểu diễn Vector Ngữ nghĩa)
- **Định nghĩa:** Ánh xạ đoạn văn bản sang vector thực đậm đặc $v \in \mathbb{R}^d$ sao cho các văn bản đồng nghĩa nằm gần nhau theo độ tương đồng cosin $\cos(u, v) = \frac{u \cdot v}{\|u\| \|v\|}$.
- **Ưu điểm / Hạn chế:** Bắt tốt đồng nghĩa và diễn đạt lại song ngữ Việt–Anh; nhưng kém nhạy với ký hiệu mã hiệu, thuật ngữ hiếm hoặc số chính xác so với từ khóa.
- **Liên hệ QBankCTU V3:** Dùng `BAAI/bge-m3` (1024 chiều, Chen et al., 2024 [S17]) chạy thật trên CPU (`BgeM3CPUProvider`, 0 MB VRAM, 100.31 ms/query). **Nguồn:** [S17].

## 2.6. Okapi BM25 (Truy xuất Từ vựng Xác suất)
- **Định nghĩa:** Hàm xếp hạng từ vựng kinh điển thuộc mô hình xác suất BM25 (Robertson & Zaragoza, 2009 [S19]).
- **Công thức:** $\text{score}(D, Q) = \sum_{q \in Q} \text{IDF}(q) \cdot \frac{f(q, D)(k_1 + 1)}{f(q, D) + k_1(1 - b + b\frac{|D|}{\text{avgdl}})}$, với $k_1=1.5, b=0.75$.
- **Ưu điểm / Hạn chế:** Cực nhanh (`0.81 ms/query`), bắt chính xác thuật ngữ/mã số/công thức; nhưng không hiểu từ đồng nghĩa thuần ngữ nghĩa.
- **Liên hệ QBankCTU V3:** Cài đặt chính xác tại `backend/modules/rag/bm25.py` với dual tokenization tiếng Việt NFC + bỏ dấu (`đ -> d`), thay thế hoàn toàn `ts_rank`. **Nguồn:** [S19].

## 2.7. Reciprocal Rank Fusion (RRF)
- **Định nghĩa:** Phương pháp hợp nhất nhiều danh sách xếp hạng không đồng nhất dựa thuần túy trên vị trí thứ hạng (Cormack, Clarke & Buettcher, 2009 [S18]).
- **Công thức:** $\text{RRF}(d) = \sum_{i} \frac{1}{k + \text{rank}_i(d)}$, mặc định $k = 60$.
- **Ưu điểm / Hạn chế:** Không phụ thuộc thang điểm giữa cosine $[-1, 1]$ và BM25 $[0, \infty)$, không cần bộ dữ liệu huấn luyện trọng số trộn; chỉ mất thông tin biên độ chênh lệch điểm thô.
- **Liên hệ QBankCTU V3:** `reciprocal_rank_fusion()` trong `backend/modules/rag/hybrid_v3.py`. **Nguồn:** [S18].

## 2.8. Hierarchical Navigable Small World (HNSW)
- **Định nghĩa:** Thuật toán chỉ mục đồ thị phân tầng tìm kiếm láng giềng gần xấp xỉ (ANN) có độ phức tạp tìm kiếm tiệm cận $O(\log N)$ (Malkov & Yashunin, 2020 [S20]).
- **Nguyên lý:** Xây dựng nhiều tầng đồ thị thưa dần; tìm kiếm đi từ tầng đỉnh nhảy xa rồi tinh chỉnh cục bộ ở tầng đáy (`m=16`, `ef_construction=64`).
- **Ưu điểm / Hạn chế:** Tốc độ tìm kiếm và recall rất cao; tốn bộ nhớ RAM hơn chỉ mục phẳng nhưng hoàn toàn phù hợp quy mô học liệu đại học trên PostgreSQL `pgvector`.
- **Liên hệ QBankCTU V3:** Chỉ mục `USING hnsw (embedding vector_cosine_ops)` trong `0026_v3_pgvector_and_document_intelligence.sql`. **Nguồn:** [S20].

## 2.9. Cross-Encoder Reranking
- **Định nghĩa:** Mô hình mã hóa đồng thời cặp `(query, passage)` qua toàn bộ các tầng Self-Attention để dự đoán trực tiếp điểm liên quan $s(q, d) \in \mathbb{R}$.
- **Ưu điểm / Hạn chế:** Chính xác hơn Bi-Encoder vì tương tác sâu giữa mọi token câu hỏi và văn bản; nhưng chi phí $O(K)$ nên chỉ chạy trên Top-K ứng viên sau RRF.
- **Liên hệ QBankCTU V3:** `BgeRerankerV2M3Provider` (`BAAI/bge-reranker-v2-m3` [S34] CPU) kèm fallback `LexicalOverlapReranker` ghi nhãn minh bạch khi chưa tải trọng số. **Nguồn:** [S34].

## 2.10. Document Intelligence (Phân tích Tài liệu Có Cấu trúc)
- **Định nghĩa:** Quá trình chuyển đổi tệp tài liệu phi cấu trúc/bán cấu trúc thành biểu diễn phân cấp bảo toàn thứ tự đọc, bảng biểu, công thức toán học, hình ảnh và tọa độ nguồn.
- **Ưu điểm / Hạn chế:** Giữ nguyên cấu trúc học thuật thay vì chuỗi văn bản phẳng; đòi hỏi xử lý đặc thù từng định dạng (OMML, `$$`, encoding cũ).
- **Liên hệ QBankCTU V3:** `CanonicalDocument` (`canonical.py`) tích hợp Docling (Auer et al., 2024 [S21]) và các parser đã sửa lỗi. **Nguồn:** [S21].

## 2.11. Optical Character Recognition (OCR)
- **Định nghĩa:** Công nghệ nhận dạng ký tự và bố cục từ ảnh trang tài liệu scan sang văn bản máy đọc được.
- **Ưu điểm / Hạn chế:** Khai thác được giáo trình PDF scan; nhưng dễ sai dấu tiếng Việt và hỏng ký hiệu toán khi ảnh mờ.
- **Liên hệ QBankCTU V3:** Hybrid routing (`pypdf` fast-path -> chọn lọc Docling/Tesseract `vie` cho trang scan), tự động gắn `ExtractionIssue` và cho phép giảng viên sửa OCR tạo phiên bản mới bất biến. **Nguồn:** [S21].

## 2.12. Automatic Question Generation (AQG)
- **Định nghĩa:** Bài toán tự động tạo câu hỏi kiểm tra đánh giá có ý nghĩa sư phạm từ tài liệu học thuật (Kurdi et al., 2020 [S15]).
- **Ưu điểm / Hạn chế:** Giảm thời gian biên soạn nháp cho giảng viên; nhưng dễ sinh câu hỏi tầm thường (nhớ máy móc), sai đáp án hoặc không bám mục tiêu bài học nếu thiếu khung ràng buộc.
- **Liên hệ QBankCTU V3:** Evidence-First Generation có ràng buộc Blueprint CP-SAT và kiểm định 6 giai đoạn (`generator_v3.py`). **Nguồn:** [S15].

## 2.13. Distractor Generation (Sinh Phương án Nhiễu)
- **Định nghĩa:** Tạo các lựa chọn sai nhưng hợp lý về mặt nhận thức (*plausible distractors*) nhằm phân biệt người học hiểu bản chất với người đoán mò (Haladyna et al., 2002 [S01]; NBME, 2020 [S02]).
- **Ưu điểm / Hạn chế:** Nâng cao độ tin cậy đo lường; nhưng nhiễu kém dễ tạo ra đáp án đúng ngoài dự kiến hoặc quá lộ liễu.
- **Liên hệ QBankCTU V3:** Yêu cầu `option_rationale` từng phương án, chặn AOTA/NOTA/Type-K/length-bias và hỗ trợ sửa riêng nhiễu (`REGENERATE_DISTRACTOR`). **Nguồn:** [S01], [S02], [S15].

## 2.14. Revised Bloom's Taxonomy
- **Định nghĩa:** Hệ phân loại mục tiêu giáo dục hai chiều của Anderson & Krathwohl (2001) [S07], Krathwohl (2002) [S08], gồm 6 bậc *Cognitive Process* (Remember, Understand, Apply, Analyze, Evaluate, Create) và 4 loại *Knowledge Dimension* (Factual, Conceptual, Procedural, Metacognitive).
- **Ưu điểm / Hạn chế:** Chuẩn hóa độ sâu nhận thức; thường bị hiểu sai nếu chỉ tra bảng động từ bề mặt.
- **Liên hệ QBankCTU V3:** Lưu tách 4 trường Bloom (`requested`, `generated`, `evaluated`, `approved`) + `knowledge_dimension`, chặn ép MCQ vào bậc 6 (*Create*). **Nguồn:** [S07], [S08].

## 2.15. Constructive Alignment (Liên kết Kiến tạo)
- **Định nghĩa:** Nguyên lý thiết kế chương trình của Biggs (1996) [S09] đòi hỏi sự thống nhất chặt chẽ giữa Chuẩn đầu ra (ILO/CLO), Hoạt động dạy-học và Nhiệm vụ đánh giá.
- **Liên hệ QBankCTU V3:** Gắn chặt `OfficialCLO` với `bloom_target_min..max` vào Blueprint, Kiểm định QQAF (`E02`) và Ma trận đề thi; AI chỉ đề xuất liên kết advisory, không tự tạo Official CLO. **Nguồn:** [S09], [S13], [S14].

## 2.16. Evidence-Centered Design (ECD)
- **Định nghĩa:** Khung thiết kế kiểm tra đánh giá của Mislevy, Steinberg & Almond (2003) [S10] liên kết lập luận giữa *Student Model* (năng lực cần đo), *Evidence Model* (bằng chứng quan sát được từ phản hồi) và *Task Model* (cấu trúc câu hỏi/tình huống).
- **Liên hệ QBankCTU V3:** Làm cơ sở khoa học cho câu hỏi tình huống `TYPE-07` và nguyên tắc không ép trắc nghiệm chọn sẵn đo năng lực *Create*. **Nguồn:** [S10].

## 2.17. Educational Assessment & Psychometric Validity
- **Định nghĩa:** Khoa học thiết kế và thẩm định tính giá trị (*validity*), độ tin cậy (*reliability*) và tính công bằng (*fairness*) của phép đo giáo dục (AERA/APA/NCME, 2014 [S03]).
- **Liên hệ QBankCTU V3:** Tách biệt tuyệt đối **Predicted Difficulty** với **Empirical Difficulty** (`empirical_difficulty = NULL` khi chưa có dữ liệu thi) và không tuyên bố hai đề song song tương đương độ khó thực nghiệm khi chưa hiệu chỉnh. **Nguồn:** [S03], [S06], [S11].

## 2.18. Item-Writing Guidelines (Chuẩn Viết Câu hỏi)
- **Định nghĩa:** Tập hợp quy tắc thực chứng viết thân câu hỏi và phương án chọn từ Haladyna et al. (2002) [S01], NBME Item-Writing Guide (2020) [S02], Waterloo CTE [S04] và Yale Poorvu Center [S05].
- **Liên hệ QBankCTU V3:** Mã hóa trực tiếp thành các tiêu chí nhóm C và nhóm D của QQAF V1.0 (`C01–C10`, `D01–D15`), chặn phủ định kép, từ tuyệt đối, AOTA/NOTA, Type-K và thiên lệch độ dài. **Nguồn:** [S01], [S02], [S04], [S05].

## 2.19. Question Type Taxonomy & 1EdTech QTI 3.0
- **Định nghĩa:** Chuẩn tương tác câu hỏi quốc tế QTI 3.0 [S12] phân biệt rõ cơ chế phản hồi (`choiceInteraction`, `textEntryInteraction`, `gapMatchInteraction`, `matchInteraction`, `orderInteraction`) với ngữ cảnh trình bày (`stimulus`).
- **Liên hệ QBankCTU V3:** Chuẩn hóa 7 schema Pydantic discriminated-union (`TYPE-01..07`), tách `constructed_response` vs `gap_match` ở `TYPE-04`, và xây dựng `EXPORT_COMPATIBILITY_MATRIX` chặn chuyển đổi mất dữ liệu. **Nguồn:** [S12].

## 2.20. LLM-as-a-Judge & Cross-Family Bias Mitigation
- **Định nghĩa:** Sử dụng LLM để đánh giá đầu ra ngôn ngữ có cấu trúc; nghiên cứu của Zheng et al. (2023) [S22] chỉ ra các thiên kiến hệ thống gồm *self-preference bias*, *position bias* và *verbosity bias*.
- **Liên hệ QBankCTU V3:** Khắc phục bằng Dual-LLM chéo họ (`Qwen3.5` vs `Gemma-3`), Blind Solver cắt sạch đáp án, SymPy kiểm chứng toán học và giao quyền quyết định cuối cho Backend + Giảng viên. **Nguồn:** [S22], [S29].

## 2.21. Human-in-the-loop (HITL) Governance
- **Định nghĩa:** Mô hình phối hợp người–máy trong các miền rủi ro cao (giáo dục, y tế) nơi AI đóng vai trò hỗ trợ sàng lọc còn con người giữ trách nhiệm phê duyệt cuối cùng (NIST AI RMF [S28]).
- **Liên hệ QBankCTU V3:** Bắt buộc Human Review với 7 checklist chưa tick sẵn, Separation of Duties, khóa lạc quan và cấm AI tự chuyển câu hỏi sang `COMPLETE`. **Nguồn:** [S28], [S03].

## 2.22. Constraint Programming (OR-Tools CP-SAT)
- **Định nghĩa:** Phương pháp giải bài toán tối ưu tổ hợp rời rạc bằng truyền ràng buộc kết hợp bộ giải SAT/Clause Learning (Google OR-Tools [S30]).
- **Nguyên lý:** Xác định đồng thời tính khả thi của ràng buộc cứng (Hard Constraints) và tối ưu hóa hàm mục tiêu tuyến tính nguyên (Soft Constraints), chứng minh chặt chẽ trạng thái `INFEASIBLE` khi xung đột.
- **Liên hệ QBankCTU V3:** Tối ưu phân bổ `Question Blueprint` (`blueprint.py`) và chọn câu `Exam Assembly` (`blueprint_v3.py`). **Nguồn:** [S30].

## 2.23. Question Quality Evaluation & Corrective RAG (CRAG)
- **Định nghĩa:** Đánh giá chất lượng đa chiều kết hợp kiểm chứng bằng chứng truy xuất sửa lỗi (Yan et al., 2024 [S23]) và thống kê đồng thuận (Cohen, 1960 [S24]; Wilson, 1927 [S25]).
- **Liên hệ QBankCTU V3:** Hiện thực hóa trọn vẹn thành Khung đề xuất **QQAF V1.0 (71 tiêu chí)**, CRAG nội bộ giới hạn 2 vòng và kế hoạch thẩm định Gold Dataset 500 câu. **Nguồn:** [S23], [S24], [S25].
