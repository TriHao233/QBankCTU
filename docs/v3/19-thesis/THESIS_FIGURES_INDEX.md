# THESIS FIGURES INDEX · V3.1

[01_MASTER_SYSTEM_REPORT](../review-package/01_MASTER_SYSTEM_REPORT.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Đợt hồi quy cục bộ có **104 kiểm thử Pytest, 7 Vitest**, lint, build và audit npm thành công. Ca truyền sai kiểu chuỗi false thay vì boolean kiểm tra cả cảnh báo Pydantic và ba kết quả bị chặn. Playwright mở đủ 71 ID. Đợt Locust đầu tiên với 12 người dùng trong 30 giây có 1060 yêu cầu, 0 lỗi, p95 110 ms, p99 2000 ms. Phép đo này dùng chung một tài khoản thử. Lượt release và accept được trình bày riêng trong báo cáo 01, 15 và 16.

Qwen sinh 44/56 (78.6%, Wilson 95% 66.2%–87.3%) bản nháp trong cohort nghiên cứu. Gemma trả 41 lỗi kỹ thuật và 3 báo cáo thiếu, 0 AI_VERIFIED. Ở luồng trình duyệt riêng có 6/7 bản nháp ở lượt đầu, 1/1 ở lượt bổ sung. Trong 10 báo cáo có 8 EVALUATION_INCOMPLETE, 1 EVALUATION_ERROR và 1 NEEDS_REVISION. Không có phê duyệt giả lập cho câu mới. PDF và DOCX được tải từ đề demo có sẵn.

Ba gate chưa đạt, hai gate cần đầu vào bên ngoài. Docker hoạt động trên localhost. Khuyến nghị giữ phạm vi thử nghiệm kỹ thuật có kiểm soát.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# DANH MỤC HÌNH VẼ VÀ SƠ ĐỒ (THESIS FIGURES INDEX — 53 HÌNH)

| Hình | Mã sơ đồ | Nhóm | Tên sơ đồ | Trạng thái | Tệp SVG | Tệp PNG |
|---|---|---|---|---|---|---|
| Hình 01 | `D01` | Kiến trúc | System Context Diagram (C4 Level 1) | IMPLEMENTED (Local Ollama/Docker ENV_BLOCKED in current test host) | `../18-diagrams/svg/D01.svg` | `../18-diagrams/png/D01.png` |
| Hình 02 | `D02` | Kiến trúc | C4 Container Diagram (C4 Level 2) | IMPLEMENTED (Docker Compose hardened; PG migrations 0026-0029 ready) | `../18-diagrams/svg/D02.svg` | `../18-diagrams/png/D02.png` |
| Hình 03 | `D03` | Kiến trúc | C4 Component Diagram — Backend Modular Monolith | IMPLEMENTED & VERIFIED (69 pytest pass) | `../18-diagrams/svg/D03.svg` | `../18-diagrams/png/D03.png` |
| Hình 04 | `D04` | Kiến trúc | Deployment Diagram — Demo Profile (RTX 3060 6GB / 16GB RAM) | IMPLEMENTED (CPU BGE-M3 measured; Live Ollama Dual-LLM NOT_MEASURED_ENV) | `../18-diagrams/svg/D04.svg` | `../18-diagrams/png/D04.png` |
| Hình 05 | `D05` | Kiến trúc | Deployment Diagram — Production Profile Đề Xuất (CTU Server) | SPECIFIED_ONLY (Production deployment out of local laptop scope) | `../18-diagrams/svg/D05.svg` | `../18-diagrams/png/D05.png` |
| Hình 06 | `D06` | Kiến trúc | AI Model Serving & Dual-LLM Adapter Architecture | IMPLEMENTED & VERIFIED | `../18-diagrams/svg/D06.svg` | `../18-diagrams/png/D06.png` |
| Hình 07 | `D07` | Kiến trúc | Data Storage Architecture (Consolidation to PostgreSQL + pgvector) | IMPLEMENTED (DDL + Store Code ready; Live PG migration requires owner approval) | `../18-diagrams/svg/D07.svg` | `../18-diagrams/png/D07.png` |
| Hình 08 | `D08` | Kiến trúc | Security Architecture & Defense-in-Depth Controls | IMPLEMENTED & VERIFIED (13 security tests pass) | `../18-diagrams/svg/D08.svg` | `../18-diagrams/png/D08.png` |
| Hình 09 | `D09` | Nghiệp vụ | Use Case Diagram | IMPLEMENTED | `../18-diagrams/svg/D09.svg` | `../18-diagrams/png/D09.png` |
| Hình 10 | `D10` | Nghiệp vụ | Overall End-to-End Business Process | IMPLEMENTED & TESTED | `../18-diagrams/svg/D10.svg` | `../18-diagrams/png/D10.png` |
| Hình 11 | `D11` | Nghiệp vụ | Document Upload & Quality Gate Activity Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D11.svg` | `../18-diagrams/png/D11.png` |
| Hình 12 | `D12` | Nghiệp vụ | Question Generation Activity Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D12.svg` | `../18-diagrams/png/D12.png` |
| Hình 13 | `D13` | Nghiệp vụ | AI Evaluation Activity Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D13.svg` | `../18-diagrams/png/D13.png` |
| Hình 14 | `D14` | Nghiệp vụ | Human Review Activity Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D14.svg` | `../18-diagrams/png/D14.png` |
| Hình 15 | `D15` | Nghiệp vụ | Question Revision & Suspension Activity Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D15.svg` | `../18-diagrams/png/D15.png` |
| Hình 16 | `D16` | Nghiệp vụ | Official Question Bank Eligibility & Query Workflow | IMPLEMENTED & TESTED | `../18-diagrams/svg/D16.svg` | `../18-diagrams/png/D16.png` |
| Hình 17 | `D17` | Nghiệp vụ | Exam Blueprint & Constraint-Based Assembly Workflow | IMPLEMENTED & TESTED | `../18-diagrams/svg/D17.svg` | `../18-diagrams/png/D17.png` |
| Hình 18 | `D18` | Nghiệp vụ | Exam Export & Format Compatibility Workflow | IMPLEMENTED & TESTED | `../18-diagrams/svg/D18.svg` | `../18-diagrams/png/D18.png` |
| Hình 19 | `D19` | AI Pipeline | Document Intelligence Pipeline | IMPLEMENTED & TESTED (7 tests) | `../18-diagrams/svg/D19.svg` | `../18-diagrams/png/D19.png` |
| Hình 20 | `D20` | AI Pipeline | Global Knowledge Extraction & Advisory CLO Alignment Pipeline | IMPLEMENTED & TESTED (3 tests, 100% coverage on 12ch benchmark) | `../18-diagrams/svg/D20.svg` | `../18-diagrams/png/D20.png` |
| Hình 21 | `D21` | AI Pipeline | Structure-Aware Parent-Child Chunking Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D21.svg` | `../18-diagrams/png/D21.png` |
| Hình 22 | `D22` | AI Pipeline | Advanced Hybrid RAG Pipeline (Dense + Okapi BM25 + RRF + Rerank) | IMPLEMENTED & MEASURED (Real BGE-M3 CPU) | `../18-diagrams/svg/D22.svg` | `../18-diagrams/png/D22.png` |
| Hình 23 | `D23` | AI Pipeline | Bounded Corrective Evidence Retrieval (CRAG) Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D23.svg` | `../18-diagrams/png/D23.png` |
| Hình 24 | `D24` | AI Pipeline | Question Blueprint Optimization (CP-SAT + Exact Fallback) | IMPLEMENTED & TESTED | `../18-diagrams/svg/D24.svg` | `../18-diagrams/png/D24.png` |
| Hình 25 | `D25` | AI Pipeline | Evidence-First Multi-Stage Question Generation Pipeline | IMPLEMENTED & TESTED | `../18-diagrams/svg/D25.svg` | `../18-diagrams/png/D25.png` |
| Hình 26 | `D26` | AI Pipeline | Pedagogical Distractor Generation & Validation Pipeline | IMPLEMENTED & TESTED | `../18-diagrams/svg/D26.svg` | `../18-diagrams/png/D26.png` |
| Hình 27 | `D27` | AI Pipeline | 6-Stage Independent Evaluator Pipeline (Model B) | IMPLEMENTED & TESTED (7 tests) | `../18-diagrams/svg/D27.svg` | `../18-diagrams/png/D27.png` |
| Hình 28 | `D28` | AI Pipeline | Blind Solver Structural Isolation Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D28.svg` | `../18-diagrams/png/D28.png` |
| Hình 29 | `D29` | AI Pipeline | QQAF 71-Criteria Scoring & Hard Quality Gate Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D29.svg` | `../18-diagrams/png/D29.png` |
| Hình 30 | `D30` | AI Pipeline | Targeted Corrective Refinement Loop (Max 2 Rounds) | IMPLEMENTED & TESTED | `../18-diagrams/svg/D30.svg` | `../18-diagrams/png/D30.png` |
| Hình 31 | `D31` | AI Pipeline | Sequential Stage-Based GPU Resource Scheduling (6GB VRAM) | IMPLEMENTED & UNIT-TESTED (Live Ollama NOT_MEASURED_ENV) | `../18-diagrams/svg/D31.svg` | `../18-diagrams/png/D31.png` |
| Hình 32 | `D32` | Dữ liệu | Conceptual ERD | IMPLEMENTED IN SQL MIGRATIONS | `../18-diagrams/svg/D32.svg` | `../18-diagrams/png/D32.png` |
| Hình 33 | `D33` | Dữ liệu | Logical ERD (Domain Tables & Key Relationships) | IMPLEMENTED IN SQL MIGRATIONS | `../18-diagrams/svg/D33.svg` | `../18-diagrams/png/D33.png` |
| Hình 34 | `D34` | Dữ liệu | Physical ERD (PostgreSQL 17 + pgvector HNSW Indexes) | IMPLEMENTED IN SQL (Live PG ENV_BLOCKED) | `../18-diagrams/svg/D34.svg` | `../18-diagrams/png/D34.png` |
| Hình 35 | `D35` | Dữ liệu | Question Versioning & Bank Availability Data Model | IMPLEMENTED & TESTED | `../18-diagrams/svg/D35.svg` | `../18-diagrams/png/D35.png` |
| Hình 36 | `D36` | Dữ liệu | Source Evidence Provenance Chain Data Model | IMPLEMENTED & TESTED | `../18-diagrams/svg/D36.svg` | `../18-diagrams/png/D36.png` |
| Hình 37 | `D37` | Dữ liệu | QQAF Evaluation Rubric & Criterion Result Data Model | IMPLEMENTED | `../18-diagrams/svg/D37.svg` | `../18-diagrams/png/D37.png` |
| Hình 38 | `D38` | Dữ liệu | Exam Snapshot, Variant Permutation & Export Data Model | IMPLEMENTED & TESTED | `../18-diagrams/svg/D38.svg` | `../18-diagrams/png/D38.png` |
| Hình 39 | `D39` | Tương tác | Upload Document Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D39.svg` | `../18-diagrams/png/D39.png` |
| Hình 40 | `D40` | Tương tác | Document Parsing, Canonicalization & Indexing Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D40.svg` | `../18-diagrams/png/D40.png` |
| Hình 41 | `D41` | Tương tác | Generation Job Execution Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D41.svg` | `../18-diagrams/png/D41.png` |
| Hình 42 | `D42` | Tương tác | AI Evaluation & Corrective Refinement Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D42.svg` | `../18-diagrams/png/D42.png` |
| Hình 43 | `D43` | Tương tác | Human Review Approval Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D43.svg` | `../18-diagrams/png/D43.png` |
| Hình 44 | `D44` | Tương tác | Approved Question Revision & Source Revocation Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D44.svg` | `../18-diagrams/png/D44.png` |
| Hình 45 | `D45` | Tương tác | Exam Assembly & Multi-Code Variant Generation Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D45.svg` | `../18-diagrams/png/D45.png` |
| Hình 46 | `D46` | Tương tác | Exam Export Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D46.svg` | `../18-diagrams/png/D46.png` |
| Hình 47 | `D47` | Tương tác | Persistent Job Retry, Fencing Token & Crash Recovery Sequence Diagram | IMPLEMENTED & TESTED | `../18-diagrams/svg/D47.svg` | `../18-diagrams/png/D47.png` |
| Hình 48 | `D48` | Trạng thái | Document Lifecycle State Machine | IMPLEMENTED | `../18-diagrams/svg/D48.svg` | `../18-diagrams/png/D48.png` |
| Hình 49 | `D49` | Trạng thái | Question Version & Bank Availability Dual State Machine | IMPLEMENTED & TESTED | `../18-diagrams/svg/D49.svg` | `../18-diagrams/png/D49.png` |
| Hình 50 | `D50` | Trạng thái | Generation Job State Machine | IMPLEMENTED & TESTED | `../18-diagrams/svg/D50.svg` | `../18-diagrams/png/D50.png` |
| Hình 51 | `D51` | Trạng thái | Evaluation Job State Machine | IMPLEMENTED & TESTED | `../18-diagrams/svg/D51.svg` | `../18-diagrams/png/D51.png` |
| Hình 52 | `D52` | Trạng thái | Review Assignment & Claim State Machine | IMPLEMENTED & TESTED | `../18-diagrams/svg/D52.svg` | `../18-diagrams/png/D52.png` |
| Hình 53 | `D53` | Trạng thái | Exam Assembly & Export Lifecycle State Machine | IMPLEMENTED & TESTED | `../18-diagrams/svg/D53.svg` | `../18-diagrams/png/D53.png` |
