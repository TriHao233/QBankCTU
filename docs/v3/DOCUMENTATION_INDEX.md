# QBankCTU V3.1

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

| Gate | Trạng thái | Căn cứ |
| --- | --- | --- |
| IMPLEMENTATION_COMPLETE | FAIL | EXP-03/09/11/12/13/14 và kiểm định nội dung chưa đạt. Xem 02, 16. |
| INTEGRATION_COMPLETE | FAIL | live-db có 7 dạng, 0 AI_VERIFIED. Thiếu đường đi từ chính các câu mới tới phê duyệt và đề. |
| DOCKER_READY | PASS | inventory, active-code, db-after, cas-after, pytest, live-db, smoke, ddl-check. Phạm vi demo cục bộ tại thời điểm tạo lại. |
| DEMO_READY | FAIL | Hai gate đầu chưa đạt. Chưa đủ căn cứ dùng cho thi thật. |
| RESEARCH_VALIDATED | BLOCKED | Thiếu hai giảng viên độc lập, đối soát nhãn và kiểm định giữ lại theo tài liệu. |
| PRODUCTION_READY | BLOCKED | Thiếu hạ tầng được duyệt, IdP, TLS, S3, vLLM, HA, SLO, kiểm thử tải và bảo mật production. |


## Hồ sơ chính thức

- [01_MASTER_SYSTEM_REPORT](review-package/01_MASTER_SYSTEM_REPORT.md)
- [02_IMPLEMENTATION_STATUS](review-package/02_IMPLEMENTATION_STATUS.md)
- [03_BUSINESS_SPECIFICATION](review-package/03_BUSINESS_SPECIFICATION.md)
- [04_TECHNOLOGY_STACK_AND_ADR](review-package/04_TECHNOLOGY_STACK_AND_ADR.md)
- [05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md)
- [06_DATABASE_DESIGN](review-package/06_DATABASE_DESIGN.md)
- [07_API_CONTRACT](review-package/07_API_CONTRACT.md)
- [08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE](review-package/08_DOCUMENT_INTELLIGENCE_AND_KNOWLEDGE.md)
- [09_RAG_TECHNICAL_SPECIFICATION](review-package/09_RAG_TECHNICAL_SPECIFICATION.md)
- [10_QUESTION_GENERATION_SPECIFICATION](review-package/10_QUESTION_GENERATION_SPECIFICATION.md)
- [11_QUESTION_TYPES_AND_PEDAGOGY](review-package/11_QUESTION_TYPES_AND_PEDAGOGY.md)
- [12_QQAF_COMPLETE_SPECIFICATION](review-package/12_QQAF_COMPLETE_SPECIFICATION.md)
- [13_AI_EVALUATION_AND_HUMAN_REVIEW](review-package/13_AI_EVALUATION_AND_HUMAN_REVIEW.md)
- [14_ACADEMIC_FOUNDATION_AND_REFERENCES](review-package/14_ACADEMIC_FOUNDATION_AND_REFERENCES.md)
- [15_SECURITY_TESTING_AND_SCORECARD](review-package/15_SECURITY_TESTING_AND_SCORECARD.md)
- [16_BENCHMARK_AND_EXPERIMENTAL_RESULTS](review-package/16_BENCHMARK_AND_EXPERIMENTAL_RESULTS.md)
- [17_RUNTIME_EVIDENCE](review-package/17_RUNTIME_EVIDENCE.json)
- [18_RELEVANT_SOURCE_SNAPSHOT](review-package/18_RELEVANT_SOURCE_SNAPSHOT.md)
- [19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION](review-package/19_LIVE_RUNTIME_AND_INTEGRATION_VERIFICATION.md)
- [20_QQAF_CONSISTENCY_AND_CRITICAL_SOURCE_EVIDENCE](review-package/20_QQAF_CONSISTENCY_AND_CRITICAL_SOURCE_EVIDENCE.md)

[Phụ lục thiết kế](00-project/ADDENDUM_V3_1_QQAF.md) · [Manifest](../../PROJECT_FILE_MANIFEST.md) · [Sơ đồ](18-diagrams/DIAGRAM_INDEX.md)

Kết quả mới nằm trong 14-benchmark/v31. Tệp kết quả trực tiếp dưới 14-benchmark và hình không có tiền tố v31_ là dữ liệu lịch sử. Dữ liệu chương trình nghiên cứu chưa có nhãn độc lập.
