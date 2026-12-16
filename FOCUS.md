# FOCUS — Ngân hàng câu hỏi CTU

## Dự án là gì

Ứng dụng web nội bộ dành cho Đại học Cần Thơ: giảng viên tải tài liệu số (PDF, DOCX, …), hệ thống trích xuất–lập chỉ mục nội dung, rồi dùng mô hình ngôn ngữ lớn chạy local (kết hợp RAG) để sinh câu hỏi phục vụ làm đề thi cho sinh viên — ưu tiên tiết kiệm chi phí và bảo mật dữ liệu so với API thương mại.

Phạm vi thí điểm theo thuyết minh: học phần **Cấu trúc dữ liệu**, tài liệu tiếng Việt chuyên ngành.

## Mục tiêu chính

1. **Sinh câu hỏi đạt chuẩn đề thi**
   - Bám chuẩn đầu ra (CLO) của học phần
   - Phân loại mức nhận thức theo thang Bloom (nhận biết, thông hiểu, vận dụng, …)
   - Đúng định dạng câu hỏi; đa dạng dạng câu và độ khó
   - Có kiểm duyệt theo mô hình *Human-in-the-loop* (AI khởi tạo → giảng viên thẩm định/phê duyệt) trước khi dùng chính thức

2. **Tích hợp Moodle**
   - Chuyển đổi / công bố câu hỏi đã duyệt sang Moodle (đủ nội dung, đáp án, thiết lập xáo trộn)
   - Dữ liệu ổn định trên Moodle, hiển thị đúng tiếng Việt

## Mục tiêu phụ

- Chức năng quản lý và hỗ trợ (người dùng, học phần, tài liệu, đề thi, cấu hình AI, …) đúng logic nghiệp vụ và phân quyền (Admin / Giảng viên)
- Giao diện dễ nhìn, dễ thao tác; chỉnh sửa nội dung AI tạo ra không đòi hỏi thao tác kỹ thuật phức tạp

---

## Tiêu chí chấp nhận (theo thuyết minh)

### A. Chất lượng câu hỏi do AI sinh

| Tiêu chí | Yêu cầu |
| --- | --- |
| Bám nguồn | Nội dung câu hỏi suy ra được từ tài liệu đã tải; giảm ảo giác nhờ RAG |
| Chuẩn đầu ra | Gắn / phù hợp CLO của học phần |
| Bloom | Có mức Bloom rõ; phân loại được các mức cơ bản (nhận biết → vận dụng trở lên theo cấu hình) |
| Định dạng | Đúng cấu trúc từng loại câu (stem, đáp án, phương án nhiễu, …) |
| Đa dạng dạng câu | Hỗ trợ: trắc nghiệm 4 lựa chọn (MCQ), Đúng/Sai, Điền khuyết, Ghép đôi, Tình huống |
| Đa dạng độ khó | Có thể chỉ định / phân tầng độ khó khi sinh và khi quản lý |
| Độ chính xác kiến thức | Giảng viên chuyên ngành đánh giá là đúng kiến thức môn học |
| Văn phong | Tiếng Việt tự nhiên, phù hợp ngữ cảnh học thuật / đề thi |
| Không bỏ qua kiểm duyệt | Câu hỏi AI chỉ là bản nháp; phải qua chỉnh sửa/duyệt mới vào ngân hàng chính thức |

### B. Xử lý tài liệu đầu vào

| Tiêu chí | Yêu cầu |
| --- | --- |
| Định dạng | Đọc được tài liệu số (PDF, Word/DOCX; hệ thống hiện tại mở rộng thêm Markdown/TXT) |
| Tiếng Việt chuyên ngành | Trích xuất và dùng được nội dung tiếng Việt (ưu tiên CTDL theo phạm vi đề tài) |
| OCR | PDF scan / ảnh chữ được nhận dạng trước khi đưa vào pipeline |
| Pipeline | Tài liệu → làm sạch/chuẩn hóa → chunking → embedding → sinh câu hỏi |

### C. Tích hợp Moodle

| Tiêu chí | Yêu cầu |
| --- | --- |
| Chuyển đổi cấu trúc | Map đủ nội dung câu hỏi, đáp án, tùy chọn xáo trộn theo chuẩn Moodle |
| Ổn định vận hành | Câu hỏi sau đồng bộ hoạt động được trên Moodle thực tế |
| Tiếng Việt | Hiển thị đúng (không lỗi font / encoding) |
| Chỉ câu đã duyệt | Không đẩy bản nháp chưa phê duyệt lên Moodle |

### D. Nghiệp vụ & hệ thống

| Tiêu chí | Yêu cầu |
| --- | --- |
| Vòng đời câu hỏi | Soạn thảo → (phản biện/) kiểm duyệt → duyệt → xuất bản |
| Phân quyền | Tách rõ Admin và Giảng viên; thao tác theo quyền và phạm vi sở hữu/học phần |
| Quản lý tập trung | Lưu trữ, tổ chức, truy xuất và tái sử dụng ngân hàng câu hỏi có hệ thống |
| LLM local | Chạy mô hình mã nguồn mở local; kiểm chứng khả thi với chi phí thấp và an toàn dữ liệu |
| UX | Dashboard / editor thân thiện; dễ chỉnh sửa và duyệt nội dung AI |

### E. Kiểm thử cần đạt

- **Chức năng:** CRUD câu hỏi, luồng sinh đề / sinh câu hỏi, đồng bộ Moodle chạy ổn
- **AI / sư phạm:** độ chính xác kiến thức, văn phong, phân loại Bloom; phản hồi giảng viên dùng thử được dùng để tinh chỉnh prompt và hoàn thiện hệ thống
