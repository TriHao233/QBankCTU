# Nghiệm thu bổ sung V3.1

Đăng ký trước đo. Dữ liệu dưới đây là dữ liệu kỹ thuật. Không có nhãn giảng viên.

* EXP-11 chọn trước 14 bản nháp hợp lệ đầu tiên theo cặp loại và ngôn ngữ trong v31/cohort.jsonl. So Gemma 3 4B với Llama 3.2 3B Q4_K_M. Smoke đầu tiên thuộc cặp đầu tiên, không thay bản nháp khi thất bại. Seed 31, 4096 token context, một lần, cùng nguồn và schema, đánh giá theo nhóm tối đa 6 cùng miền. Ưu tiên kiểm chứng nguồn, lỗi nghiêm trọng, tính đầy đủ và độ trễ. Không thay mặc định nếu thiếu bằng chứng. Tập 44 kiểm tra lại tính nhất quán toàn bộ wire cũ. Replay suy luận ưu tiên 14 cặp nếu giới hạn thời gian chạy GPU và RAM.
* EXP-13 dùng cùng hai ca đầu TYPE-03 mỗi ngôn ngữ, gồm một lượt trực tiếp, chấm sau giải mù và chấm nhóm. Dùng cùng assessment. Ghi lỗi và thời gian riêng.
* EXP-14 ghi RAM host, WSL, Docker và VRAM trong lúc chạy. So nhả sau mỗi lượt và sau hai lượt. Không đồng cư trú. Không chạy khi có job AI đang dùng GPU.
* EXP-09 tái lập xếp hạng trên 105 truy vấn, đo downstream trên ba ca chẩn đoán đã công bố và ca âm tách riêng với cùng giới hạn đầu vào. Yêu cầu trả lời có trích dẫn nguyên văn từ nguồn được cấp, từ chối khi không có bằng chứng. Đo độ trễ và tỷ lệ theo nhánh.
* EXP-12 giữ nguyên các cặp cũ. Thêm đối chứng nguồn khác với điều kiện, số, phủ định, đổi thao tác, cùng nghĩa. Báo cả cặp không xác định. Không tính REVIEW là trùng.
* EXP-03 so Tesseract trên cùng tài liệu nhiều DPI với văn bản độc lập VI/EN, bảng, mã và công thức. Không tự phê chuẩn vùng nhạy cảm.
* Sau smoke và thử lỗi, giao thức sinh gồm 56 ô, 7 loại × 2 ngôn ngữ × 4 vòng, xoay chủ đề cố định. Ưu tiên kiểm định nháp đầu của từng loại/ngôn ngữ nếu không đủ tài nguyên, không thay thế mẫu lỗi. Ghi rõ phạm vi hoàn tất.

## Bổ sung trước khi bắt đầu sinh mẫu mới

Thời điểm 2026-12-19 18:20 UTC. Các lượt đo nhóm đã hoàn thành. Dùng nguyên dữ liệu đã đo, không chạy lại vì kết quả xấu. Vòng sinh tiếp theo sử dụng kiểm tra NLI v2.3 yêu cầu giải thích có nội dung. Lý do là phát hiện 23 phán quyết thiếu giải thích và một sai chỉ mục trích dẫn ở đợt phát lại. Không thay anchors, trọng số, threshold hay cho phép điền hộ phán quyết.

Giữ nguyên 56 ô ban đầu, khớp từng đoạn đúng theo toàn văn thay cho chỉ số xen kẽ tiêu đề và đoạn văn. Đo riêng 7 ô MEDIUM của tài liệu loan.md lưu tại scripts/benchmarks/repair_second_v31.py, thứ tự TYPE-01 đến TYPE-07 với VI/EN xen kẽ, số lẻ dùng VI. Không xem các ô mới là nhãn chuẩn. Không gộp tài liệu thứ hai với tập RAG giữ lại. Chạy một bản nháp mỗi ô loại/ngôn ngữ trước, sau đó kiểm tra phần còn lại theo chỉ số trên cùng cấu hình nếu máy đủ khả năng. Không thay thế thất bại.

Tất cả lượt không có nguồn hoặc không có đáp án ở bộ probe vẫn được giữ nguyên. Dùng kết quả tách biệt để kiểm tra khả năng từ chối. Không tính đối chứng một lượt như một phán quyết toàn bộ 71 tiêu chí. Hệ thống chỉ dùng bộ kiểm định độc lập. Các tài liệu thí nghiệm không tự gán CLO chính thức thay dữ liệu PostgreSQL.

Trước khi chạy cohort mới, bổ sung văn bản required_evidence riêng theo ID và các anchor 2, 3, 4 dùng chung lấy nguyên từ catalog. Anchor 0 dùng mẫu chung theo ID và anchor 1. Kiểm tra tổng token đầu vào và đầu ra với giới hạn 4096. Sử dụng seed 31 và cùng mã ánh xạ assessment. Vì thay điều kiện hướng dẫn, so sánh hai model và số trước/sau 38/44 vẫn dùng bản phát lại cố định, không suy diễn hiệu quả nhân quả từ cohort mới.
