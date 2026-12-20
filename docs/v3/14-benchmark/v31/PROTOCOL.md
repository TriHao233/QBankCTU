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
