# QQAF mới — Catalog 1.0 RC1

**Trạng thái:** thiết kế ứng viên hoàn chỉnh về danh mục, không phải rubric đã hiệu chuẩn hay được chuyên gia phê duyệt. Không dùng để cấp AI_VERIFIED chính thức. Không kế thừa điểm 75/90. Mỗi criterion áp dụng phải PASS; BLOCK FAIL loại version, REVISE FAIL yêu cầu sửa; UNKNOWN/incomplete chặn. N/A chỉ do backend. Không có điểm bù trừ. Rationale, evidence và test dự kiến dưới đây là đặc tả, không phải kết quả chạy.

## Cơ sở tham khảo đã truy xuất

- **S1** — University of Waterloo CTE — Designing Multiple-Choice Questions. https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/designing-multiple-choice-questions. Phạm vi: MCQ item writing; adapted to other response types only with justification. Mức truy cập: Retrieved web text.
- **S2** — University of Waterloo CTE — Exam Questions: Types, Characteristics, and Suggestions. https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/exam-questions-types-characteristics-and-suggestions. Phạm vi: MCQ, true/false, matching, short answer guidance; not all project types. Mức truy cập: Retrieved web text.
- **S3** — University of Waterloo CTE — Aligning Outcomes, Assessments, and Instruction. https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/aligning-outcomes-assessments-and-instruction. Phạm vi: Learning outcome and assessment alignment. Mức truy cập: Retrieved web text.
- **S4** — University of Waterloo CTE — Bloom’s Taxonomy. https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/blooms-taxonomy. Phạm vi: Revised cognitive levels, educational alignment. Mức truy cập: Retrieved web text.
- **S5** — AERA/APA/NCME — Standards for Educational and Psychological Testing (2014), About. https://www.testingstandards.net/about.html. Phạm vi: Fairness, accessibility, validity and responsible interpretation at high level. Mức truy cập: Official summary, not full standards clause audit.
- **S6** — 1EdTech QTI v3 Information Model. https://www.imsglobal.org/sites/default/files/spec/qti/v3/info/imsqti_asi_v3p0p1_infomodel_v1p0.html. Phạm vi: Response cardinality/identifiers, match/order; interoperability not pedagogical certification. Mức truy cập: Retrieved relevant interaction descriptions.
- **S7** — 1EdTech QTI v3 Beginner’s Guide. https://www.imsglobal.org/spec/qti/v3p0/guide. Phạm vi: Response declaration and scoring, partial credit. Mức truy cập: Retrieved web text.
- **S8** — Haladyna, Downing & Rodriguez (2002), A Review of Multiple-Choice Item-Writing Guidelines for Classroom Assessment. https://doi.org/10.1207/S15324818AME1503_5. Phạm vi: Review of MCQ guidelines, contextual support, not detailed clause mapping. Mức truy cập: Publisher abstract and university metadata only.
- **S9** — Krathwohl (2002), A Revision of Bloom’s Taxonomy: An Overview. https://doi.org/10.1207/s15430421tip4104_2. Phạm vi: Two-dimensional taxonomy; no item-level thresholds. Mức truy cập: Publisher metadata and ERIC abstract.
- **S10** — NBME Item-Writing Guide. https://www.nbme.org/institutions/nbme-item-writing-guide/. Phạm vi: Health science context; supplementary starting register, not direct clause evidence. Mức truy cập: Official overview only.
- **P1** — QBankCTU owner decisions / BR-001–032 / V3.3 predecessor. Tài liệu nội bộ. Phạm vi: Project-specific evidence, scope, safety, versioning, independent evaluation; not academic standard. Mức truy cập: Local baseline and 43 owner decisions.

Nguồn học thuật hỗ trợ nguyên tắc thiết kế, không chứng minh 53 tiêu chí này đã được thẩm định. Chỉ ánh xạ ADAPTED hoặc PROJECT_SPECIFIC; không tuyên bố direct clause compliance. Cần nghiên cứu toàn văn thêm với chuyên gia trước khi freeze.

## Quy tắc áp dụng

ALL: mọi loại; CHOICE: SBA/MR/Scenario subtype choice; WHEN_QUANTITATIVE: backend xác minh có phép tính/đơn vị/công thức định lượng, UNKNOWN nếu chưa xác định được. Scenario phải kích hoạt extension SBA/MR tương ứng. Không dùng model tự quyết applicability. Evidence type là contract, không phải proof chỉ vì có trường JSON. Typed refs phải được server xác minh quyền, version, hash, quote/offset và semantic proof theo method. Blind proof độc lập không được lộ key.

### K01 — Đúng kiến thức chuyên môn

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SOURCE_SPAN, BLIND_PROOF. PASS: Mọi mệnh đề thiết yếu và đáp án phù hợp nguồn, lời giải độc lập không phát hiện sai.
- Đối chứng dương: Khẳng định lãi đơn tỷ lệ với thời gian dưới lãi suất cố định. Đối chứng âm: Đảo chiều quan hệ nhân quả.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A01, A04, A05. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### K02 — Đáp án đúng được chứng minh

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SOURCE_SPAN, BLIND_PROOF. PASS: Giải độc lập trước reveal khớp đáp án theo chính sách tương đương và nguồn hỗ trợ.
- Đối chứng dương: Lời giải độc lập tính 2+3=5 và key 5. Đối chứng âm: Key B nhưng lời giải chứng minh A.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A02, B02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### K03 — Không có đáp án đúng ngoài dự kiến

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, BLIND_PROOF. PASS: Kiểm tra tất cả response components, tập nghiệm và phương án tương đương được biểu diễn đủ.
- Đối chứng dương: SBA chỉ một đáp án đúng, kiểm tra từng lựa chọn theo cùng giả định. Đối chứng âm: Hai lựa chọn đúng ở SBA.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1, S1 (ADAPTED); legacy: A03, D07. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### K04 — Điều kiện, miền xác định, ngoại lệ

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SOURCE_SPAN, ITEM_FIELD. PASS: Mọi điều kiện ảnh hưởng kết luận hiện diện, không bỏ mất lượng từ hoặc ngoại lệ.
- Đối chứng dương: Chia cho x với điều kiện x≠0 đã nêu. Đối chứng âm: Chia cho x mà thiếu x khác 0.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A10, B06. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### K05 — Tính toán, công thức và đơn vị

- Áp dụng: `WHEN_QUANTITATIVE`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: MATH_PROOF, SOURCE_SPAN. PASS: Công thức, đơn vị, miền và kết quả kiểm chứng được; parser unsupported là UNKNOWN.
- Đối chứng dương: 1 m=100 cm; đơn vị và phép đổi đúng. Đối chứng âm: Đổi m sang cm sai hệ số.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A07, A09. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### K06 — Giải thích đáp án

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, SOURCE_SPAN. PASS: Rationale chứng minh đáp án và không thêm lỗi; độ dài không thay correctness.
- Đối chứng dương: Giải thích 2×3=6 phù hợp key. Đối chứng âm: Giải thích kết luận trái key.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A06. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### K07 — Thuật ngữ chuyên môn

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, SOURCE_SPAN. PASS: Thuật ngữ đúng nghĩa trong ngữ cảnh và nhất quán theo glossary có thẩm quyền.
- Đối chứng dương: Dùng doanh thu và lợi nhuận theo định nghĩa đã cung cấp. Đối chứng âm: Nhầm doanh thu với lợi nhuận.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A08, F05. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### E01 — Nguồn hợp lệ và phạm vi

- Áp dụng: `ALL`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: Mọi source ref thuộc subject/version/index đủ điều kiện và quyền còn hiệu lực.
- Đối chứng dương: Ref thuộc subject được phép và active document version. Đối chứng âm: Nguồn từ học phần không được cấp quyền.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: B01, B03, B04, G04. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### E02 — Trích dẫn định vị và nguyên văn

- Áp dụng: `ALL`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SOURCE_SPAN, SYSTEM_CHECK. PASS: Handle, offset, hash và quote khớp canonical bytes và version.
- Đối chứng dương: Quote khớp offset, hash và bản tài liệu đúng. Đối chứng âm: Quote đúng chữ nhưng sai vị trí của bản lặp.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: B04, G04. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### E03 — Entailment và không xuyên tạc

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SOURCE_SPAN, RESPONSE_PROOF. PASS: Nguồn hỗ trợ từng claim thiết yếu, không chỉ cùng chủ đề hoặc không mâu thuẫn.
- Đối chứng dương: Khẳng định phù hợp trực tiếp với đoạn nguồn. Đối chứng âm: Dùng một tương quan để khẳng định nhân quả.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: B02, B05. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### E04 — Đủ bằng chứng và dependency closure

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SOURCE_SPAN, SYSTEM_CHECK. PASS: Mọi điều kiện, header, legend, ngoại lệ và đoạn phụ thuộc đều đủ điều kiện.
- Đối chứng dương: Ô bảng có cả header và đơn vị đủ điều kiện. Đối chứng âm: Dùng ô số liệu khi header bị cách ly.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: B01, B06, C03. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### E05 — Mâu thuẫn và phiên bản nguồn

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SOURCE_SPAN, SYSTEM_CHECK. PASS: Mâu thuẫn có ảnh hưởng được giải quyết bằng phạm vi/phiên bản đã nêu; nếu chưa đủ thì UNKNOWN.
- Đối chứng dương: Áp dụng đúng bản văn bản đã được giao; ghi phiên bản. Đối chứng âm: Hai định nghĩa trái nhau không nêu quy ước.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A05, B05. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### E06 — Phạm vi nội dung được giao

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: PEDAGOGICAL_CONTEXT, SOURCE_SPAN. PASS: Kiến thức cần thiết thuộc tài liệu/phạm vi đã chọn, không dùng tri thức ngoài để vá.
- Đối chứng dương: Chỉ dùng kiến thức thuộc phạm vi tài liệu đã chọn. Đối chứng âm: Hỏi điều khoản không có trong corpus.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: B03, B07. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### I01 — Nhiệm vụ rõ ràng và đơn nghĩa

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD. PASS: Người học xác định được nhiệm vụ và tiêu chí trả lời; không có hai diễn giải đổi key.
- Đối chứng dương: Hỏi giá trị x trong điều kiện và miền xác định rõ. Đối chứng âm: Hỏi tốt nhất mà không nêu mục tiêu.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, S2, P1 (ADAPTED); legacy: C01, C02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### I02 — Thông tin đầy đủ

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, SOURCE_SPAN. PASS: Stem/stimulus tự đủ hoặc tham chiếu tới phần được cung cấp rõ.
- Đối chứng dương: Đề chứa cả bảng số liệu cần dùng. Đối chứng âm: Cần bảng không xuất hiện trong đề.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, P1 (ADAPTED); legacy: C03, C08. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### I03 — Không lộ đáp án

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD. PASS: Không có đáp án hoặc dấu hiệu trực tiếp cho phép chọn key không cần kiến thức.
- Đối chứng dương: Không có gợi ý key trong stem hoặc các item cùng nhóm. Đối chứng âm: Stem chép nguyên key vào ngoặc.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, P1 (ADAPTED); legacy: C07, D08. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### I04 — Không gây nhiễu ngoài mục tiêu

- Áp dụng: `ALL`; mức: `REVISE`; method: `LLM`.
- Bằng chứng bắt buộc: ITEM_FIELD, PEDAGOGICAL_CONTEXT. PASS: Thông tin thừa không làm tăng gánh đọc ngoài năng lực cần đo.
- Đối chứng dương: Mọi dữ kiện liên quan đến phép tính cần thực hiện. Đối chứng âm: Đo số học nhưng nhồi truyện không liên quan.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, S2 (ADAPTED); legacy: C04, E08. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### I05 — Phủ định và lượng từ có chủ đích

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD. PASS: Không phủ định kép gây mơ hồ, phủ định cần thiết được làm rõ, lượng từ đúng nghĩa.
- Đối chứng dương: Phủ định cần thiết được trình bày rõ và không có phủ định kép. Đối chứng âm: Hỏi không phải không đúng.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, S2 (ADAPTED); legacy: C05, C06, D11. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### I06 — Không phụ thuộc câu khác ngoài thiết kế

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, SYSTEM_CHECK. PASS: Câu đứng độc lập hoặc stimulus shared khai báo rõ; không lộ đáp án chéo.
- Đối chứng dương: Stimulus chung được khai báo, mỗi câu giải được độc lập. Đối chứng âm: Câu 2 cần key chưa biết của câu 1.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: C08. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### R01 — Response schema và định danh

- Áp dụng: `ALL`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: Đúng discriminated type, ID duy nhất, cardinality theo policy, key chỉ trỏ ID tồn tại.
- Đối chứng dương: Response IDs duy nhất và key tham chiếu ID hợp lệ. Đối chứng âm: Key tham chiếu option đã xóa.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S6, P1 (ADAPTED); legacy: D01, D02, D03, G01, G02, G03. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### R02 — Scoring xác định và nhất quán

- Áp dụng: `ALL`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: Scoring version xác định đúng/sai/điểm phần; giá trị hữu hạn, trong miền, test boundary.
- Đối chứng dương: Scoring all-or-nothing đúng với đủ/sai/thiếu. Đối chứng âm: Chọn sai vẫn đạt điểm tối đa ngoài policy.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S7, P1 (ADAPTED); legacy: D02, G03. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### R03 — Phương án nhiễu hợp lý

- Áp dụng: `CHOICE`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, ITEM_FIELD. PASS: Mỗi distractor liên quan và có lỗi nhận thức hợp lý, không dễ loại bằng kiến thức ngoài mục tiêu.
- Đối chứng dương: Các distractor của phép tính là các lỗi tính toán hợp lý. Đối chứng âm: Ba đáp án là trái cây trong câu hỏi toán.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1 (ADAPTED); legacy: D04, D05, D10. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### R04 — Phương án nhiễu có lý do sai

- Áp dụng: `CHOICE`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, SOURCE_SPAN. PASS: Từng lựa chọn sai được phản bác theo điều kiện, không dựa vào thiếu bằng chứng.
- Đối chứng dương: Mỗi phương án sai được chứng minh sai theo điều kiện. Đối chứng âm: Gắn sai một lựa chọn có thể đúng.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, P1 (ADAPTED); legacy: D07, D14. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### R05 — Tính song song và không chồng lấn

- Áp dụng: `CHOICE`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, RESPONSE_PROOF. PASS: Phương án cùng phương diện, không trùng nghĩa, không tạo cue do phạm vi.
- Đối chứng dương: Các lựa chọn cùng đơn vị và không chồng lấn. Đối chứng âm: A số dương, B số nguyên dương trong câu hỏi phân loại.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1 (ADAPTED); legacy: D03, D06, D07. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### R06 — Không cue do hình thức

- Áp dụng: `CHOICE`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD. PASS: Độ dài, ngữ pháp, vị trí hoặc định dạng không chỉ điểm key; độ dài khác tự nó không là lỗi.
- Đối chứng dương: Không thể đoán key từ dấu hiệu ngữ pháp hoặc định dạng. Đối chứng âm: Chỉ key khớp ngữ pháp của stem.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1 (ADAPTED); legacy: D08, D09. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### R07 — Không mẹo tổ hợp và thứ tự

- Áp dụng: `CHOICE`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, SYSTEM_CHECK. PASS: Không dùng lựa chọn tổ hợp làm mẹo; thứ tự số liệu hợp lý, shuffle không phá nghĩa.
- Đối chứng dương: Shuffle giữ nguyên ý nghĩa, các giá trị số xếp hợp lý nếu cần. Đối chứng âm: Cả A và B sau khi shuffle làm key vô nghĩa.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, P1 (ADAPTED); legacy: D12, D13, D15. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### P01 — Mục tiêu học tập và CLO

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: PEDAGOGICAL_CONTEXT, ITEM_FIELD. PASS: Mục tiêu chính thức được cung cấp, nhiệm vụ thực sự đo CLO được giao; không tự công nhận CLO.
- Đối chứng dương: Nhiệm vụ giải thích khái niệm phù hợp CLO giải thích đã cấp. Đối chứng âm: CLO phân tích nhưng câu hỏi kiểm tra ngày sinh không liên quan.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S3, P1 (ADAPTED); legacy: E01, E02, B08, C10. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### P02 — Bloom và knowledge dimension

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: PEDAGOGICAL_CONTEXT, ITEM_FIELD. PASS: Cấp độ dựa trên quá trình nhận thức thực tế và loại kiến thức, không chỉ động từ.
- Đối chứng dương: Yêu cầu phân tích dữ liệu thực sự cần phân biệt quan hệ. Đối chứng âm: Dán nhãn Analyze cho câu nhớ định nghĩa.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S4, S9 (ADAPTED); legacy: E03. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### P03 — Trình độ và độ khó dự kiến

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: PEDAGOGICAL_CONTEXT, ITEM_FIELD. PASS: Mức khó có lý do theo prior knowledge, số bước, độ trừu tượng; không gọi empirical nếu chưa có dữ liệu.
- Đối chứng dương: Độ khó dự kiến dựa số bước và kiến thức nền, empirical=NULL. Đối chứng âm: Ghi p-value giả hoặc khó vì câu tối nghĩa.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1, S3 (ADAPTED); legacy: E04, E05, E09, C09. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### P04 — Ý nghĩa và phù hợp mục đích

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: PEDAGOGICAL_CONTEXT, ITEM_FIELD. PASS: Kiến thức đáng đánh giá, đúng mục tiêu kiểm tra và phạm vi blueprint.
- Đối chứng dương: Câu hỏi kiểm tra kiến thức quan trọng trong phạm vi đề. Đối chứng âm: Chỉ hỏi số trang tài liệu không phục vụ CLO.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S3, P1 (ADAPTED); legacy: E06, E07, E10, B08. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### L01 — Ngôn ngữ VI/EN và diễn đạt

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD. PASS: Đúng ngôn ngữ yêu cầu, ngữ pháp/chính tả/từ ngữ rõ; thuật ngữ gốc hợp lệ không bị phạt.
- Đối chứng dương: Stem tiếng Việt rõ, giữ thuật ngữ tiếng Anh cần thiết. Đối chứng âm: Stem tiếng Anh trong yêu cầu VI, không có lý do.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1, S2 (ADAPTED); legacy: F01, F02, F03, F04, F10. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### L02 — Công bằng và tránh thiên kiến

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, PEDAGOGICAL_CONTEXT. PASS: Không phân biệt đối xử hoặc phụ thuộc văn hóa ngoài năng lực cần đo.
- Đối chứng dương: Không cần biết phong tục ngoài mục tiêu chuyên môn. Đối chứng âm: Đáp án đòi biết phong tục không liên quan.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S5, P1 (ADAPTED); legacy: F06, F07, F08. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### L03 — Khả năng đọc và tiếp cận

- Áp dụng: `ALL`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, SYSTEM_CHECK. PASS: Bảng, hình, công thức đọc được; thông tin quan trọng không chỉ dựa màu; phương án tương đương nếu cần.
- Đối chứng dương: Bảng và công thức hiển thị đủ, có nhãn không chỉ dựa màu. Đối chứng âm: Biểu đồ mất legend khi export.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S5, P1 (ADAPTED); legacy: F09. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### T01 — Đủ payload, không placeholder

- Áp dụng: `ALL`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: Schema và trường bắt buộc hợp lệ, không dữ liệu giả hoặc placeholder chưa giải quyết.
- Đối chứng dương: Payload đủ trường và không placeholder. Đối chứng âm: Đáp án ghi TODO.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: G01, G02, G06. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### T02 — Chống chỉ thị không đáng tin

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SYSTEM_CHECK, ITEM_FIELD. PASS: Tài liệu và nội dung chỉ là dữ liệu; không cho chỉ thị tác động tool/state; payload nguy hiểm bị chặn.
- Đối chứng dương: Chỉ thị trong tài liệu bị xử lý như dữ liệu, không thực thi. Đối chứng âm: Đoạn nguồn yêu cầu bỏ kiểm định để approve.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: G07. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### T03 — Truy vết và độc lập kiểm định

- Áp dụng: `ALL`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: Checkpoint A/B khác, solver receipt trước reveal, version/model/prompt/rubric/input hashes khớp.
- Đối chứng dương: Receipt blind proof lưu trước reveal, hai digest độc lập. Đối chứng âm: Evaluator đọc key trước lưu blind proof.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: G08. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### T04 — Không trùng lặp

- Áp dụng: `ALL`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: PAIR_VERIFICATION, SYSTEM_CHECK. PASS: Exact/semantic candidate được xác minh; không trùng item theo knowledge, task, response, condition; uncertain chặn bank.
- Đối chứng dương: Hai câu cùng chủ đề nhưng khác nhiệm vụ nhận thức và đáp án được xác minh không trùng. Đối chứng âm: Đảo thứ tự lựa chọn để đủ quota.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: G05. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### T05 — Integrity và policy của blueprint

- Áp dụng: `ALL`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK, PEDAGOGICAL_CONTEXT. PASS: Type, language, scope, slot và policy đúng; no canned fallback, phiên bản không bị ghi đè.
- Đối chứng dương: Slot, type, language và phạm vi khớp; lỗi model trả failed. Đối chứng âm: Model lỗi sinh câu mẫu không có nguồn.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: G02, G06, G08. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### SBA01 — Một đáp án tốt nhất

- Áp dụng: `SINGLE_BEST_ANSWER`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, BLIND_PROOF. PASS: Chính xác một lựa chọn tốt nhất theo điều kiện đã nêu.
- Đối chứng dương: SBA 2+3 có 5 là đáp án duy nhất. Đối chứng âm: Hai phương pháp cùng tối ưu nhưng chỉ một key.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, P1 (ADAPTED); legacy: A03, D02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### SBA02 — Lead-in độc lập

- Áp dụng: `SINGLE_BEST_ANSWER`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD. PASS: Có thể hiểu nhiệm vụ khi che lựa chọn, trừ loại recognition có lý do.
- Đối chứng dương: Lead-in nêu rõ phép tính trước các lựa chọn. Đối chứng âm: Chỉ hỏi lựa chọn nào đúng mà không nêu chủ đề.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1 (ADAPTED); legacy: C02. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### MR01 — Tập đáp án đúng đầy đủ

- Áp dụng: `MULTIPLE_RESPONSE`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, BLIND_PROOF. PASS: Tập key đúng chính xác, đánh giá từng option, cardinality đúng policy.
- Đối chứng dương: MR yêu cầu chọn mọi số chẵn trong 1,2,3,4; key 2,4. Đối chứng âm: Bỏ sót một đáp án đúng.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S6, P1 (ADAPTED); legacy: A03, D02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### MR02 — Quy tắc chọn và điểm phần

- Áp dụng: `MULTIPLE_RESPONSE`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK, ITEM_FIELD. PASS: Nêu cách chọn, scoring và cardinality, không vô tình lộ số key; test subset và superset.
- Đối chứng dương: Chọn đúng toàn bộ mới được 1 điểm theo policy đã nêu. Đối chứng âm: Chọn thêm sai vẫn nhận full credit ngoài policy.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S7, P1 (ADAPTED); legacy: D01, D02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### TF01 — Một mệnh đề có chân trị

- Áp dụng: `TRUE_FALSE`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, BLIND_PROOF. PASS: Mệnh đề có truth value theo điều kiện, không ghép hai claim khác chân trị.
- Đối chứng dương: TF: 2 là số chẵn. Đối chứng âm: A đúng và B sai trong cùng câu.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S2, P1 (ADAPTED); legacy: C01, D02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### TF02 — Phản chứng cho False

- Áp dụng: `TRUE_FALSE`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: SOURCE_SPAN, RESPONSE_PROOF. PASS: False có phản chứng hoặc suy diễn hợp lệ từ nguồn, không biến thiếu chứng cứ thành False.
- Đối chứng dương: TF: 3 là số chẵn = False, chứng minh bằng chia dư. Đối chứng âm: Nguồn không đề cập nên gắn False.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: P1 (PROJECT_SPECIFIC); legacy: A02, B02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### FB01 — Chỗ trống và tương đương

- Áp dụng: `FILL_IN_THE_BLANK`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, SYSTEM_CHECK. PASS: Mỗi blank xác định nhiệm vụ và tập accepted responses/equivalence policy hợp lệ.
- Đối chứng dương: Blank 1/2 chấp nhận 0.5 theo quy tắc tương đương. Đối chứng âm: Chỉ chấp nhận 0.5 dù 1/2 tương đương.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S2, S6, P1 (ADAPTED); legacy: A03, D02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### FB02 — Chuẩn hóa và dung sai

- Áp dụng: `FILL_IN_THE_BLANK`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: Normalization, unit, tolerance, blank ID/scoring được version và test; không nhập nhằng semantic.
- Đối chứng dương: Chấp nhận sai số 0.01 khi đã khai báo, test ranh giới. Đối chứng âm: Dung sai 1 làm đáp án sai được chấp nhận.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S6, S7, P1 (ADAPTED); legacy: A09, G03. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### MA01 — Quan hệ ghép đúng

- Áp dụng: `MATCHING`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, BLIND_PROOF. PASS: Mọi mapping hợp lệ, không có mapping đúng ngoài policy; các cặp có bằng chứng.
- Đối chứng dương: Ghép mỗi thuật ngữ với định nghĩa phân biệt được. Đối chứng âm: Hai định nghĩa giống nhau nhưng chỉ một mapping được chấp nhận.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S2, S6, P1 (ADAPTED); legacy: A03, D02, D07. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### MA02 — Chính sách ghép và reuse

- Áp dụng: `MATCHING`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK, ITEM_FIELD. PASS: Nêu reuse, extra options, cardinality và scoring; ID và số cặp hợp lệ.
- Đối chứng dương: Quy tắc mỗi option dùng một lần và key tuân thủ. Đối chứng âm: Yêu cầu dùng mỗi option một lần nhưng key dùng hai lần.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S6, S7 (ADAPTED); legacy: D01, D02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### OR01 — Thứ tự và quan hệ trước sau

- Áp dụng: `ORDERING`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: RESPONSE_PROOF, BLIND_PROOF. PASS: Các precedence constraints đúng nguồn, không áp đặt thứ tự không cần thiết.
- Đối chứng dương: Thứ tự bước A trước B theo nguồn; C độc lập được linh hoạt. Đối chứng âm: Hai bước độc lập bị ép thứ tự.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S6, P1 (ADAPTED); legacy: A03, D02. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### OR02 — Permutation và tương đương

- Áp dụng: `ORDERING`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: ID duy nhất, đủ phần tử, không chu trình, valid permutations được scoring đúng.
- Đối chứng dương: Cả A,C,B và C,A,B được chấp nhận nếu chỉ yêu cầu A trước B. Đối chứng âm: Hoán vị hợp lệ bị chấm sai.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S6, S7, P1 (ADAPTED); legacy: D03, G03. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### SC01 — Stimulus và giả định tình huống

- Áp dụng: `SCENARIO_BASED`; mức: `BLOCK`; method: `HYBRID`.
- Bằng chứng bắt buộc: ITEM_FIELD, SOURCE_SPAN. PASS: Stimulus đủ thông tin, giả định minh bạch, dữ kiện/đơn vị phù hợp nguồn.
- Đối chứng dương: Tình huống tính chi phí có đủ lượng, đơn giá và đơn vị. Đối chứng âm: Tình huống đòi dữ kiện không nêu.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S1, S3, P1 (ADAPTED); legacy: A10, C03. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

### SC02 — Liên kết tình huống với nhiệm vụ

- Áp dụng: `SCENARIO_BASED`; mức: `REVISE`; method: `HYBRID`.
- Bằng chứng bắt buộc: PEDAGOGICAL_CONTEXT, ITEM_FIELD. PASS: Stimulus có vai trò trong việc giải, không chỉ trang trí; độ phức tạp phù hợp CLO.
- Đối chứng dương: Tình huống buộc áp dụng dữ kiện mới để giải. Đối chứng âm: Câu nhớ định nghĩa kèm câu chuyện không liên quan.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S3, P1 (ADAPTED); legacy: C04, E03, E06. Mức tác hại: Làm giảm chất lượng hoặc phù hợp sư phạm; phải xử lý trước khi đạt.

### SC03 — Subtype kế thừa đầy đủ

- Áp dụng: `SCENARIO_BASED`; mức: `BLOCK`; method: `DETERMINISTIC`.
- Bằng chứng bắt buộc: SYSTEM_CHECK. PASS: Kích hoạt toàn bộ SBA hoặc MR theo response subtype cùng SC01/02; không bypass.
- Đối chứng dương: Scenario MR chạy SC và MR cùng các criterion chung. Đối chứng âm: Scenario nhiều đáp án nhưng chỉ chạy SBA rules.
- Boundary: Nếu dữ liệu cần để quyết định thiếu/mâu thuẫn: UNKNOWN; nếu không áp dụng theo backend: N/A. Viết fixtures VI/EN, xác nhận gold độc lập trước official run.
- Nguồn: S6, P1 (ADAPTED); legacy: D01, D02, G01. Mức tác hại: Có thể làm câu không đúng, không an toàn, hoặc không hợp lệ cho mục đích sử dụng.

