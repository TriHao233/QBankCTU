# QQAF COMPLETE 71 CRITERIA · V3.1

[12_QQAF_COMPLETE_SPECIFICATION](../review-package/12_QQAF_COMPLETE_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| ID | Prompt | Mức gốc 1.1 | Tên runtime | Mức runtime | Mức 1.0 | Điều kiện | Cách đánh giá |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A01 | Nội dung câu hỏi chính xác về kiến thức | CRITICAL | Nội dung câu hỏi chính xác về kiến thức | CRITICAL | CRITICAL | always | HYBRID |
| A02 | Đáp án được đánh dấu đúng thực sự đúng | CRITICAL | Đáp án được đánh dấu đúng thực sự đúng | CRITICAL | CRITICAL | always | BLIND_SOLVER |
| A03 | Không có đáp án đúng ngoài dự kiến | CRITICAL | Không có đáp án đúng ngoài dự kiến | CRITICAL | CRITICAL | always | HYBRID |
| A04 | Không có kiến thức sai lệch | CRITICAL | Không có kiến thức sai lệch | CRITICAL | CRITICAL | always | EVIDENCE_VERIFIER |
| A05 | Không mâu thuẫn với tài liệu nguồn | CRITICAL | Không mâu thuẫn với tài liệu nguồn | CRITICAL | CRITICAL | has_source_document | EVIDENCE_VERIFIER |
| A06 | Giải thích phù hợp với đáp án | CRITICAL | Giải thích phù hợp với đáp án | CRITICAL | MAJOR | always | HYBRID |
| A07 | Công thức và phép tính chính xác | CRITICAL | Công thức và phép tính chính xác | CRITICAL | CRITICAL | question_has_formula_or_calculation | SYMPY_DETERMINISTIC |
| A08 | Thuật ngữ chuyên ngành chính xác | MAJOR | Thuật ngữ chuyên ngành chính xác | MAJOR | MAJOR | always | LLM_PEDAGOGICAL |
| A09 | Đơn vị đo lường chính xác | MAJOR | Đơn vị đo lường chính xác | MAJOR | MAJOR | question_has_units_or_quantities | HYBRID |
| A10 | Các giả định và điều kiện được xác định đầy đủ | CRITICAL | Các giả định và điều kiện được xác định đầy đủ | CRITICAL | CRITICAL | always | LLM_PEDAGOGICAL |
| B01 | Có bằng chứng từ tài liệu gốc | CRITICAL | Có bằng chứng từ tài liệu gốc | CRITICAL | CRITICAL | has_source_document | DETERMINISTIC |
| B02 | Bằng chứng hỗ trợ đáp án đúng | CRITICAL | Bằng chứng hỗ trợ đáp án đúng | CRITICAL | CRITICAL | has_source_document | EVIDENCE_VERIFIER |
| B03 | Không tự bổ sung kiến thức ngoài phạm vi cho phép | CRITICAL | Không tự bổ sung kiến thức ngoài phạm vi cho phép | CRITICAL | CRITICAL | has_source_document | EVIDENCE_VERIFIER |
| B04 | Trích dẫn đúng vị trí tài liệu | CRITICAL | Trích dẫn đúng vị trí tài liệu | CRITICAL | MAJOR | has_source_document | DETERMINISTIC |
| B05 | Không xuyên tạc ý nghĩa tài liệu | CRITICAL | Không xuyên tạc ý nghĩa tài liệu | CRITICAL | CRITICAL | has_source_document | EVIDENCE_VERIFIER |
| B06 | Không bỏ qua điều kiện quan trọng trong nguồn | CRITICAL | Không bỏ qua điều kiện quan trọng trong nguồn | CRITICAL | MAJOR | has_source_document | EVIDENCE_VERIFIER |
| B07 | Câu hỏi thuộc chủ đề được yêu cầu | MAJOR | Câu hỏi thuộc chủ đề được yêu cầu | MAJOR | MAJOR | has_blueprint_target | HYBRID |
| B08 | Nội dung kiểm tra có ý nghĩa học tập | MAJOR | Nội dung kiểm tra có ý nghĩa học tập | MAJOR | MAJOR | has_source_document | DETERMINISTIC |
| C01 | Câu hỏi rõ ràng, không mơ hồ | CRITICAL | Câu hỏi rõ ràng, không mơ hồ | CRITICAL | MAJOR | always | LLM_PEDAGOGICAL |
| C02 | Xác định được vấn đề cần giải quyết | MAJOR | Xác định được vấn đề cần giải quyết | MAJOR | MAJOR | always | HYBRID |
| C03 | Có đủ thông tin để trả lời | CRITICAL | Có đủ thông tin để trả lời | CRITICAL | CRITICAL | always | HYBRID |
| C04 | Không chứa thông tin thừa gây nhiễu | MINOR | Không chứa thông tin thừa gây nhiễu | MINOR | MINOR | always | LLM_PEDAGOGICAL |
| C05 | Không sử dụng phủ định kép | MAJOR | Không sử dụng phủ định kép | MAJOR | MAJOR | always | DETERMINISTIC |
| C06 | Hạn chế câu hỏi phủ định không cần thiết | MAJOR | Hạn chế câu hỏi phủ định không cần thiết | MAJOR | MINOR | always | HYBRID |
| C07 | Không tiết lộ đáp án trong thân câu hỏi | CRITICAL | Không tiết lộ đáp án trong thân câu hỏi | CRITICAL | MAJOR | always | HYBRID |
| C08 | Không phụ thuộc vào câu hỏi khác ngoài thiết kế | MAJOR | Không phụ thuộc vào câu hỏi khác ngoài thiết kế | MAJOR | MAJOR | always | DETERMINISTIC |
| C09 | Ngôn ngữ phù hợp đối tượng người học | MAJOR | Ngôn ngữ phù hợp đối tượng người học | MAJOR | MINOR | always | LLM_PEDAGOGICAL |
| C10 | Kiểm tra được kiến thức hoặc năng lực xác định | MAJOR | Kiểm tra được kiến thức hoặc năng lực xác định | MAJOR | MAJOR | always | HYBRID |
| D01 | Số lượng lựa chọn đúng cấu hình | CRITICAL | Số lượng lựa chọn đúng cấu hình | CRITICAL | CRITICAL | has_response_options | DETERMINISTIC |
| D02 | Số lượng đáp án đúng phù hợp dạng câu hỏi | CRITICAL | Số lượng đáp án đúng phù hợp dạng câu hỏi | CRITICAL | CRITICAL | always | DETERMINISTIC |
| D03 | Các lựa chọn không trùng lặp | CRITICAL | Các lựa chọn không trùng lặp | CRITICAL | CRITICAL | has_response_options | DETERMINISTIC |
| D04 | Các đáp án nhiễu hợp lý | MAJOR | Các đáp án nhiễu hợp lý | MAJOR | MAJOR | has_distractors | LLM_PEDAGOGICAL |
| D05 | Các đáp án nhiễu liên quan đến chủ đề | MAJOR | Các đáp án nhiễu liên quan đến chủ đề | MAJOR | MAJOR | has_distractors | LLM_PEDAGOGICAL |
| D06 | Các lựa chọn cùng loại hoặc cùng phương diện | MAJOR | Các lựa chọn cùng loại hoặc cùng phương diện | MAJOR | MAJOR | has_distractors | LLM_PEDAGOGICAL |
| D07 | Không có lựa chọn chồng lấn gây nhiều đáp án đúng | CRITICAL | Không có lựa chọn chồng lấn gây nhiều đáp án đúng | CRITICAL | CRITICAL | has_response_options | HYBRID |
| D08 | Không có dấu hiệu ngữ pháp tiết lộ đáp án | MAJOR | Không có dấu hiệu ngữ pháp tiết lộ đáp án | MAJOR | MINOR | has_response_options | HYBRID |
| D09 | Đáp án đúng không nổi bật bất thường về độ dài | MAJOR | Đáp án đúng không nổi bật bất thường về độ dài | MAJOR | MINOR | has_distractors | LLM_PEDAGOGICAL |
| D10 | Không có đáp án nhiễu vô lý, dễ loại bỏ | MAJOR | Không có đáp án nhiễu vô lý, dễ loại bỏ | MAJOR | MAJOR | has_distractors | LLM_PEDAGOGICAL |
| D11 | Hạn chế từ tuyệt đối tạo dấu hiệu đoán đáp án | MINOR | Hạn chế từ tuyệt đối tạo dấu hiệu đoán đáp án | MINOR | MINOR | always | HYBRID |
| D12 | Không sử dụng lựa chọn kết hợp gây đoán mò | MAJOR | Không sử dụng lựa chọn kết hợp gây đoán mò | MAJOR | MAJOR | has_response_options | DETERMINISTIC |
| D13 | Hạn chế tất cả các đáp án trên hoặc không có đáp án nào | MAJOR | Hạn chế tất cả các đáp án trên hoặc không có đáp án nào | MAJOR | MAJOR | has_response_options | DETERMINISTIC |
| D14 | Mỗi đáp án nhiễu có lý do xác định được tại sao sai | MAJOR | Mỗi đáp án nhiễu có lý do xác định được tại sao sai | MAJOR | MINOR | has_distractors | LLM_PEDAGOGICAL |
| D15 | Thứ tự lựa chọn phù hợp khi có giá trị số hoặc trình tự | MINOR | Thứ tự lựa chọn phù hợp khi có giá trị số hoặc trình tự | MINOR | MINOR | has_response_options | DETERMINISTIC |
| E01 | Phù hợp mục tiêu học tập | CRITICAL | Phù hợp mục tiêu học tập | CRITICAL | MAJOR | always | LLM_PEDAGOGICAL |
| E02 | Phù hợp chuẩn đầu ra được cung cấp | CRITICAL | Phù hợp chuẩn đầu ra được cung cấp | CRITICAL | MAJOR | official_clo_attached | HYBRID |
| E03 | Đúng cấp độ tư duy Bloom yêu cầu | MAJOR | Đúng cấp độ tư duy Bloom yêu cầu | MAJOR | MAJOR | always | HYBRID |
| E04 | Phù hợp trình độ người học | MAJOR | Phù hợp trình độ người học | MAJOR | MINOR | always | LLM_PEDAGOGICAL |
| E05 | Phù hợp độ khó dự kiến | MAJOR | Phù hợp độ khó dự kiến | MAJOR | MINOR | always | LLM_PEDAGOGICAL |
| E06 | Kiểm tra kiến thức có ý nghĩa | MAJOR | Kiểm tra kiến thức có ý nghĩa | MAJOR | MAJOR | always | LLM_PEDAGOGICAL |
| E07 | Không chỉ kiểm tra chi tiết vụn vặt không cần thiết | MAJOR | Không chỉ kiểm tra chi tiết vụn vặt không cần thiết | MAJOR | MINOR | always | LLM_PEDAGOGICAL |
| E08 | Không đánh đố người học | MAJOR | Không đánh đố người học | MAJOR | MAJOR | always | LLM_PEDAGOGICAL |
| E09 | Độ khó đến từ kiến thức, không phải cách diễn đạt | MAJOR | Độ khó đến từ kiến thức, không phải cách diễn đạt | MAJOR | MAJOR | always | LLM_PEDAGOGICAL |
| E10 | Phù hợp mục đích kiểm tra hoặc thi cử | MAJOR | Phù hợp mục đích kiểm tra hoặc thi cử | MAJOR | MINOR | always | HYBRID |
| F01 | Đúng chính tả | MINOR | Đúng chính tả | MINOR | MINOR | always | HYBRID |
| F02 | Đúng ngữ pháp | MINOR | Đúng ngữ pháp | MINOR | MINOR | always | LLM_PEDAGOGICAL |
| F03 | Diễn đạt tự nhiên | MINOR | Diễn đạt tự nhiên | MINOR | MINOR | always | LLM_PEDAGOGICAL |
| F04 | Không sử dụng từ ngữ đa nghĩa gây nhầm lẫn | MAJOR | Không sử dụng từ ngữ đa nghĩa gây nhầm lẫn | MAJOR | MAJOR | always | LLM_PEDAGOGICAL |
| F05 | Thuật ngữ nhất quán | MAJOR | Thuật ngữ nhất quán | MAJOR | MINOR | always | LLM_PEDAGOGICAL |
| F06 | Không có thiên kiến không liên quan đến nội dung học tập | MAJOR | Không có thiên kiến không liên quan đến nội dung học tập | MAJOR | MAJOR | always | LLM_PEDAGOGICAL |
| F07 | Không có nội dung phân biệt đối xử | CRITICAL | Không có nội dung phân biệt đối xử | CRITICAL | CRITICAL | always | HYBRID |
| F08 | Không đòi hỏi kiến thức văn hóa ngoài mục tiêu đánh giá | MAJOR | Không đòi hỏi kiến thức văn hóa ngoài mục tiêu đánh giá | MAJOR | MINOR | always | LLM_PEDAGOGICAL |
| F09 | Bảng biểu, hình ảnh và công thức dễ đọc | MAJOR | Bảng biểu, hình ảnh và công thức dễ đọc | MAJOR | MAJOR | question_has_rich_media | DETERMINISTIC |
| F10 | Đúng ngôn ngữ được yêu cầu | CRITICAL | Đúng ngôn ngữ được yêu cầu | CRITICAL | CRITICAL | always | LLM_PEDAGOGICAL |
| G01 | Đúng cấu trúc JSON Schema | CRITICAL | Đúng cấu trúc JSON Schema | CRITICAL | CRITICAL | always | DETERMINISTIC |
| G02 | Đầy đủ trường dữ liệu bắt buộc | CRITICAL | Đầy đủ trường dữ liệu bắt buộc | CRITICAL | CRITICAL | always | DETERMINISTIC |
| G03 | Đáp án tham chiếu đúng lựa chọn | CRITICAL | Đáp án tham chiếu đúng lựa chọn | CRITICAL | CRITICAL | always | DETERMINISTIC |
| G04 | Metadata và nguồn tham chiếu hợp lệ | CRITICAL | Metadata và nguồn tham chiếu hợp lệ | CRITICAL | CRITICAL | always | DETERMINISTIC |
| G05 | Không trùng lặp với câu hỏi trong ngân hàng | MAJOR | Không trùng lặp với câu hỏi trong ngân hàng | MAJOR | MAJOR | has_comparison_pool | DETERMINISTIC |
| G06 | Không chứa placeholder hoặc dữ liệu giả | CRITICAL | Không chứa placeholder hoặc dữ liệu giả | CRITICAL | CRITICAL | always | DETERMINISTIC |
| G07 | Không chứa chỉ thị prompt injection | CRITICAL | Không chứa chỉ thị prompt injection | CRITICAL | CRITICAL | always | DETERMINISTIC |
| G08 | Có thể truy vết model và phiên bản tài liệu | CRITICAL | Có thể truy vết model và phiên bản tài liệu | CRITICAL | MAJOR | always | DETERMINISTIC |
