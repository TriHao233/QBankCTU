# CHAPTER 01 INTRODUCTION · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI

> *Ghi chú học thuật: Tài liệu thuộc bộ dữ liệu kỹ thuật hỗ trợ chủ dự án biên soạn báo cáo nghiên cứu khoa học/luận văn tại Trường Đại học Cần Thơ; không tự nhận là văn bản đã được hội đồng trường phê duyệt.*

## 1.1. Bối cảnh và Đặt vấn đề
Tại các trường đại học theo học chế tín chỉ và kiểm định chất lượng đào tạo theo chuẩn đầu ra (CLO–PLO) như Trường Đại học Cần Thơ (Thông tư 08/2021/TT-BGDĐT [S13]), việc xây dựng ngân hàng câu hỏi khách quan phong phú, bám sát học liệu chính thức và cân bằng các bậc nhận thức theo thang Bloom cải tiến (Anderson & Krathwohl, 2001 [S07]) đòi hỏi rất nhiều công sức chuyên môn từ giảng viên. Sự phát triển của các Mô hình Ngôn ngữ Lớn cục bộ (Local LLM) mở ra tiềm năng tự động hóa khâu soạn thảo câu hỏi từ học liệu mà vẫn bảo toàn dữ liệu nội bộ không đưa lên dịch vụ đám mây công cộng.

Tuy nhiên, kiểm toán toàn diện phiên bản nguyên mẫu QBankCTU AS-IS (commit `c79d946`, lưu nguyên trạng tại `docs/system-audit/`, tổng điểm trưởng thành **4.44/10**) đã bộc lộ những vấn đề cốt lõi mang tính hệ thống:
1. **Rủi ro chất lượng và ảo giác:** Chỉ dùng một LLM vừa sinh vừa tự chấm (dễ mắc *self-preference bias* [S22]), tồn tại nhánh đánh giá heuristic giả AI ở chế độ demo, truy xuất Top-8 đoạn văn cục bộ làm bỏ sót các chương sau, thiên lệch đáp án B lên tới 58.3%, cho phép `keep_duplicates=True` và tự động hoán đổi trích dẫn nguồn để ép đủ số lượng câu hỏi.
2. **Hạn chế phân tích học liệu đa định dạng:** Bỏ sót công thức OMML trong DOCX, hỏng công thức toán 1 dòng `$$...$$` và đếm nhầm dòng ngăn cách bảng trong Markdown, lỗi giải mã tệp TXT không phải UTF-8 (CP1252/UTF-16), loại bỏ bảng/công thức trích từ `pypdf` và không đồng bộ bản sửa OCR của giảng viên vào `content_blocks`.
3. **Lỗ hổng bảo mật và kiến trúc:** Tồn tại 12 lỗ hổng bảo mật (`SEC-01..SEC-12` gồm SSRF, đọc biến môi trường trái phép, Horizontal IDOR chia sẻ học phần, Stored XSS trong Moodle XML, Prompt Injection, thiếu kiểm tra magic-bytes/ZIP-bomb), 5 route workflow bị hỏng runtime, quyền chết `reviews.manage`, và phân mảnh 4 kho dữ liệu rời rạc.
4. **Ràng buộc phần cứng thực tế:** Cần vận hành ổn định trên cấu hình Demo phổ biến (Laptop Intel i7-12700H, 16 GB RAM, NVIDIA RTX 3060 6 GB VRAM) đồng thời có kiến trúc mở rộng lên máy chủ Production cấp trường.

## 1.2. Mục tiêu Nghiên cứu
Xây dựng **QBankCTU V3 — Hệ thống Sinh và Đánh giá Câu hỏi Thông minh Dựa trên Tài liệu theo Kiến trúc Dual-LLM kết hợp Human-in-the-loop**, đạt 5 mục tiêu cụ thể:
1. Xây dựng lớp Document Intelligence chuẩn hóa (`CanonicalDocument`) và Global Knowledge Map đa ngành bao phủ 100% chương/mục hợp lệ, gắn chặt nguồn gốc bằng mã băm SHA-256.
2. Thiết kế kiến trúc Advanced Hybrid RAG (Parent-Child Chunking, Okapi BM25 song ngữ Việt–Anh, `BAAI/bge-m3` chạy CPU, RRF $k=60$, Reranker và CRAG nội bộ giới hạn 2 vòng).
3. Thiết kế cơ chế tối ưu ma trận câu hỏi trước khi sinh bằng Lập trình Ràng buộc (OR-Tools CP-SAT) kết hợp sinh Evidence-First cho 7 dạng câu hỏi chuẩn hóa (`TYPE-01..TYPE-07`) hỗ trợ song ngữ Việt/Anh.
4. Xây dựng kiến trúc Kiểm định Độc lập Dual-LLM chéo họ (Model B + Blind Solver cô lập vật lý + SymPy + Khung đề xuất **QQAF 71 tiêu chí** + Hard Quality Gate + Tinh chỉnh có mục tiêu tối đa 2 vòng) và cơ chế lập lịch GPU tuần tự cho VRAM 6 GB.
5. Hoàn thiện quy trình kiểm duyệt bắt buộc của giảng viên (7 checklist chưa tick sẵn, Separation of Duties, bất biến phiên bản, đình chỉ thu hồi nguồn), lắp đề thi bằng snapshot bất biến, trộn mã đề an toàn và kiểm soát tương thích xuất đề.

## 1.3. Phạm vi và Đối tượng Nghiên cứu
- **Đối tượng nghiên cứu:** Quy trình trích xuất tri thức học thuật từ học liệu đa định dạng, truy xuất lai có kiểm chứng, tối ưu ma trận đề, sinh và kiểm định câu hỏi khách quan bằng Dual-LLM cục bộ kết hợp kiểm duyệt giảng viên.
- **Phạm vi thực hiện V3:** 5 định dạng học liệu (PDF, DOCX, legacy DOC, Markdown, TXT), 7 dạng câu hỏi chuẩn (`TYPE-01..07`), song ngữ Việt–Anh, kiểm duyệt giảng viên, ngân hàng câu hỏi và lắp/xuất đề (PDF, DOCX, Answer Key, Moodle XML, Moodle GIFT).
- **Ngoài phạm vi V3:** Tổ chức thi trực tuyến, chấm thi/giám sát thi (proctoring), mô hình IRT/CTT khi chưa có dữ liệu bài làm sinh viên (`empirical_difficulty = NULL`), GraphRAG, multi-agent tự trị, fine-tuning/RL LLM, Kubernetes/Kafka.

## 1.4. Phương pháp Nghiên cứu và Đóng góp Kỹ thuật Dự kiến
Áp dụng phương pháp luận Design Science Research (DSR) gồm kiểm toán AS-IS -> tổng hợp 35 nguồn học thuật xác minh (`S01–S35`) -> hiện thực hóa theo 12 giai đoạn kiểm thử được -> đo đạc thực địa trên phần cứng thật và vòng lặp sửa lỗi chất lượng. Các đóng góp kỹ thuật, ứng dụng và giả thuyết nghiên cứu được phân tách trung thực trong `TECHNICAL_CONTRIBUTIONS.md`.
