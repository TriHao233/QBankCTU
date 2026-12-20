# USE CASE CATALOG · V3.1

[03_BUSINESS_SPECIFICATION](../review-package/03_BUSINESS_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Chủ thể | Trách nhiệm |
| --- | --- |
| Administration | Org, chương trình, học phần và giám sát. Quyền quản trị không thay vai trò giảng viên. |
| Giảng viên | Truy cập trong phạm vi học phần. Sửa và kiểm định lại yêu cầu tác giả hoặc phụ trách. Phê duyệt cần claim và checklist. |
| Worker | Chạy với job có chủ thể và phạm vi, kiểm tra fencing_token và hạn thuê khi ghi. |
| AI | Sinh đề xuất, tìm bằng chứng và chấm. Không được chuyển sang COMPLETE. |


---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Danh mục Use Case (UC-01 đến UC-12)

| UC ID | Tên Use Case | Tác nhân chính | Tiền điều kiện | Luồng chính tóm tắt | Hậu điều kiện | Mã nguồn triển khai |
|---|---|---|---|---|---|---|
| `UC-01` | Đăng nhập & Đồng bộ phiên | Teacher, Admin | Tài khoản Firebase hợp lệ & Active | Xác thực ID Token (`check_revoked=True`), đồng bộ hồ sơ ứng dụng | Phiên hợp lệ kèm tập quyền thực tế | `backend/application/authentication.py` |
| `UC-02` | Tải lên & Kiểm tra học liệu | Teacher | Học phần `HOAT_DONG`, tệp <= 50MB | Kiểm tra magic-bytes & ZIP-bomb -> lưu SHA-256 blob -> tạo job | Job `QUEUED` trong `v3_jobs` | `backend/core/security.py`, `modules/ocr/ocr.py` |
| `UC-03` | Phân tích tài liệu & Xem Extraction Issues | Teacher, System | Tài liệu đã `UPLOADED` | Parser chuyên biệt -> `CanonicalDocument` -> báo lỗi block hỏng | `READY` hoặc `REQUIRES_REVIEW` | `backend/modules/documents/ingest/canonical.py` |
| `UC-04` | Hiệu chỉnh OCR bởi Giảng viên | Teacher | Tài liệu có trang/block cần sửa | Sửa văn bản -> tạo `document_version` mới bất biến -> đồng bộ `content_blocks` | Phiên bản mới `EDITED_BY_LECTURER`, xóa issue đã sửa | `canonical.py:apply_lecturer_ocr_edit` |
| `UC-05` | Xây dựng Global Knowledge Map & Gợi ý CLO | System, Teacher | Tài liệu `READY` | Duyệt 100% chương/mục -> trích `KnowledgeUnit` -> đề xuất `PROPOSED_CLO` | `GlobalKnowledgeMap` phủ toàn tài liệu | `backend/modules/knowledge/extractor.py` |
| `UC-06` | Tối ưu Question Blueprint (CP-SAT) | Teacher | Có `GlobalKnowledgeMap` & `OfficialCLO` | Giải bài toán ràng buộc cứng/mềm -> trả `FEASIBLE`/`INFEASIBLE` kèm giải thích | Danh sách `BlueprintItem` hợp lệ | `backend/modules/generation/blueprint.py` |
| `UC-07` | Sinh câu hỏi Evidence-First (Model A) | Teacher, Worker | `BlueprintSolution` khả thi | Truy xuất Hybrid RAG cấp `E1..En` -> sinh JSON 7 dạng -> kiểm citation -> dedup -> cân bằng A/B/C/D | Câu hỏi lưu `DRAFT` v1 (`empirical_difficulty=NULL`) | `backend/modules/generation/generator_v3.py` |
| `UC-08` | Kiểm định độc lập 6 giai đoạn (Model B + QQAF 71) | Worker | Câu hỏi ở `DRAFT`, Model B khác họ Model A | Deterministic/SymPy -> Blind Solver -> CRAG Evidence -> Response -> Pedagogical -> Hard Gate | `AI_VERIFIED`, `NEEDS_REVISION` hoặc `AI_FAILED` | `backend/modules/evaluation/scoring_engine.py` |
| `UC-09` | Tinh chỉnh sửa lỗi có mục tiêu (<= 2 vòng) | Worker | Kết quả `NEEDS_REVISION` | Chọn hành động sửa trong 11 remediation -> sinh version mới -> đánh giá lại | Đạt `AI_VERIFIED` hoặc dừng `AI_FAILED` | `backend/modules/evaluation/refinement.py` |
| `UC-10` | Kiểm duyệt chuyên môn bởi Giảng viên | Teacher / Lead | Câu hỏi `AI_VERIFIED`, thỏa SoD | Claim (optimistic lock) -> xem bằng chứng + 71 tiêu chí -> tick đủ 7 checklist -> duyệt | `COMPLETE` + Bank Entry `ACTIVE` | `backend/modules/questions/state_machine_v3.py` |
| `UC-11` | Sửa phiên bản câu đã duyệt / Thu hồi nguồn | Teacher / Lead / Admin | Câu hỏi có `approved_version_id` | Tạo revision v+1 bất biến hoặc đình chỉ Bank Entry `SUSPENDED` | Snapshot cũ bảo toàn; câu lỗi bị chặn khỏi đề thi mới | `state_machine_v3.py:create_revision` |
| `UC-12` | Lập ma trận đề, trộn mã đề & Xuất đề | Teacher | Đủ câu `COMPLETE` + `ACTIVE` | Chọn tối ưu + anti-clueing -> đóng băng snapshot -> Safe Shuffle -> kiểm `EXPORT_COMPATIBILITY_MATRIX` | `AssembledExam` + `ExportArtifact` an toàn XSS | `backend/modules/exams/blueprint_v3.py` |
