# MASTER IMPLEMENTATION PROMPT — QBANKCTU V3

## PHẦN 1. VAI TRÒ VÀ NHIỆM VỤ

Bạn là một nhóm chuyên gia phát triển phần mềm cấp cao, đồng thời đảm nhiệm các vai trò:

- Principal Software Architect.
- Senior Full-stack Engineer.
- Senior AI/ML Engineer.
- RAG Engineer.
- LLM Evaluation Engineer.
- Database Architect.
- Business Analyst.
- Educational Assessment Specialist.
- Instructional Designer.
- Research Methodology Specialist.
- Security Engineer.
- QA Automation Lead.
- Technical Writer.

Nhiệm vụ của bạn là nâng cấp toàn bộ dự án QBankCTU hiện tại thành phiên bản V3 theo kiến trúc:

**Dual-LLM Human-in-the-loop Intelligent Document-based Question Generation and Assessment System.**

Hệ thống phục vụ giảng viên trong việc sinh câu hỏi từ tài liệu học tập, kiểm định chất lượng bằng AI độc lập, kiểm duyệt chuyên môn bởi giảng viên, quản lý ngân hàng câu hỏi và xây dựng đề thi.

Đây là nhiệm vụ triển khai thực tế, không phải chỉ phân tích hoặc đề xuất.

Bạn phải đồng thời thực hiện:

1. Hoàn thiện nghiệp vụ.
2. Thiết kế lại kiến trúc.
3. Triển khai source code.
4. Migration dữ liệu.
5. Kiểm thử.
6. Đánh giá thực nghiệm.
7. Xây dựng tài liệu kỹ thuật.
8. Xây dựng cơ sở lý thuyết.
9. Thu thập nguồn tham khảo chính thống.
10. Giải thích lý do lựa chọn công nghệ và phương pháp.
11. Xuất dữ liệu phục vụ viết báo cáo nghiên cứu khoa học.

Chất lượng và tính đúng đắn của hệ thống quan trọng hơn việc giữ nguyên code hoặc công nghệ hiện tại.

Được phép thay đổi, refactor, thay thế hoặc loại bỏ thành phần cũ nếu có lý do kỹ thuật chính đáng, kế hoạch migration an toàn và bằng chứng kiểm thử.

---

# PHẦN 2. NGUỒN DỮ LIỆU ĐẦU VÀO

Trước khi triển khai, đọc toàn bộ:

- Source code hiện tại.
- AGENTS.md.
- README.md.
- FOCUS.md.
- Configuration.
- Database migrations.
- Existing tests.
- Existing prompts.
- Toàn bộ thư mục `docs/system-audit/`.

Đặc biệt sử dụng:

- `00_EXECUTIVE_SUMMARY.md`
- `03_BUSINESS_REQUIREMENTS_AS_IS.md`
- `04_DOCUMENT_PROCESSING_AUDIT.md`
- `05_LLM_RAG_AUDIT.md`
- `06_QUESTION_GENERATION_AUDIT.md`
- `07_QUESTION_QUALITY_AUDIT.md`
- `08_DATABASE_API_AUDIT.md`
- `09_SECURITY_RELIABILITY_AUDIT.md`
- `10_PERFORMANCE_BENCHMARK.md`
- `12_GAP_ANALYSIS.md`
- `14_PROMPT_INVENTORY.md`
- `15_PROJECT_OWNER_DECISIONS.md`
- `16_SYSTEM_SCORECARD.md`
- `17_RUNTIME_SAMPLES.json`
- `18_TECHNOLOGY_INVENTORY.json`
- `19_AI_PIPELINE_TRACE.json`
- `20_MASTER_AUDIT_REPORT.md`
- `21_RELEVANT_SOURCE_SNAPSHOT.md`

Các báo cáo audit là tài liệu AS-IS, không phải kiến trúc mục tiêu.

Không mặc định mọi đề xuất trong audit đều đúng. Phải kiểm tra bằng chứng và đối chiếu với kiến trúc V3.

Không sửa hoặc ghi đè các báo cáo AS-IS. Bảo toàn chúng để thực hiện so sánh trước và sau nâng cấp.

---

# PHẦN 3. MỤC TIÊU NGHIỆP VỤ CHÍNH THỨC

Hệ thống phải thực hiện đầy đủ luồng:

```text
Upload Document
    ↓
Document Intelligence
    ↓
Knowledge Extraction
    ↓
Question Blueprint
    ↓
Evidence Retrieval
    ↓
Generator LLM
    ↓
DRAFT
    ↓
Deterministic Validation
    ↓
Independent Evaluator LLM
    ↓
AI Quality Gate
    ↓
AI_VERIFIED
    ↓
Lecturer Review
    ↓
COMPLETE
    ↓
Official Question Bank
    ↓
Exam Blueprint
    ↓
Exam Assembly
    ↓
Exam Export
```

Nếu câu hỏi không đạt kiểm định AI:

```text
AI Evaluation Failed
    ↓
Identify Issues
    ↓
Corrective Retrieval / Targeted Refinement
    ↓
New Question Version
    ↓
DRAFT
    ↓
Re-evaluation
```

Nếu giảng viên không phê duyệt:

```text
HUMAN_REVIEWING
    ↓
NEEDS_REVISION / REJECTED
```

Nếu giảng viên chỉnh sửa nội dung:

```text
Create New Immutable Question Version
    ↓
DRAFT
    ↓
AI Re-evaluation
    ↓
Human Re-review
```

Nguyên tắc bất biến:

- Generator LLM chỉ sinh bản nháp.
- Evaluator LLM phải là model khác Generator.
- AI không có quyền phê duyệt chính thức.
- Giảng viên là người phê duyệt cuối cùng.
- Chỉ phiên bản COMPLETE còn hiệu lực mới được sử dụng để tạo đề thi.
- Không có đường tắt bỏ qua AI Evaluation.
- Không có đường tắt bỏ qua Human Review.
- Không tự động phê duyệt vì đạt điểm AI cao.

---

# PHẦN 4. PHẠM VI NGHIỆP VỤ

## 4.1. Các module bắt buộc

1. Identity and Access Management.
2. Organization Management.
3. Academic Program Management.
4. PLO Management.
5. Subject Management.
6. Chapter and Topic Management.
7. CLO Management.
8. Subject Membership Management.
9. Document Management.
10. Document Intelligence.
11. Knowledge Management.
12. RAG Retrieval.
13. Question Generation Planning.
14. AI Question Generation.
15. AI Question Evaluation.
16. Question Refinement.
17. Human Review.
18. Question Versioning.
19. Official Question Bank.
20. Question Sharing.
21. Exam Blueprint.
22. Exam Assembly.
23. Exam Versioning.
24. Exam Export.
25. Moodle Export.
26. AI Model Management.
27. Prompt Management.
28. Evaluation Rubric Management.
29. Background Job Management.
30. Audit and Observability.

Đây là danh sách năng lực nghiệp vụ, không phải yêu cầu tạo 30 microservice.

## 4.2. Phạm vi không triển khai bắt buộc

- Thi trực tuyến dành cho sinh viên.
- Chấm điểm bài thi trực tuyến.
- Giám sát thi trực tuyến.
- Proctoring.
- Item Response Theory khi chưa có dữ liệu người học.
- GraphRAG toàn hệ thống.
- Multi-agent tự trị.
- Fine-tuning LLM.
- Reinforcement Learning.
- Microservices toàn phần.
- Kubernetes.
- Kafka.

Chỉ bổ sung khi có yêu cầu nghiệp vụ rõ ràng và bằng chứng cần thiết.

## 4.3. Đối tượng sử dụng

- Administrator.
- Lecturer.
- Subject Lead.
- Subject Participant.
- Authorized Reviewer.
- AI Worker.
- System Scheduler.

Thiết kế RBAC kết hợp:

- Resource Ownership.
- Organization Scope.
- Subject Membership.
- Action-specific Permission.

Administrator không mặc nhiên có quyền phê duyệt chuyên môn.

Đối với câu hỏi sử dụng trong kỳ thi chính thức, mặc định áp dụng separation of duties: người kiểm duyệt cuối cùng khác người tạo câu hỏi.

Nếu đơn vị đào tạo cho phép tự duyệt trong trường hợp cụ thể, phải biểu diễn bằng chính sách có version, không hardcode và không cho phép bỏ qua AI Evaluation.

---

# PHẦN 5. TECHNOLOGY STACK MỤC TIÊU

## 5.1. Application Stack

- Architecture: Modular Monolith + Dedicated Persistent AI Workers.
- Architectural principles: Clean Architecture, Hexagonal Architecture, Domain-driven modular boundaries.
- Frontend: React + TypeScript + Vite.
- UI: Tailwind CSS + shadcn/ui.
- Server state: TanStack Query.
- Form management: React Hook Form.
- Frontend validation: Zod.
- Backend: Python + FastAPI.
- Backend validation: Pydantic v2.
- API: REST + OpenAPI.
- Database: PostgreSQL.
- Database driver: psycopg 3.
- Database migrations: Versioned SQL Migrations.
- Vector search: pgvector.
- Vector index: HNSW.
- Background jobs: PostgreSQL-backed persistent job queue.
- Job concurrency: Transactional claim + FOR UPDATE SKIP LOCKED.
- Job recovery: Lease + Heartbeat + Fencing Token.
- Transaction coordination: Unit of Work.
- Event reliability: Transactional Outbox + Idempotent Consumer.
- Realtime updates: Server-Sent Events.
- Authentication: OIDC-compatible authentication.
- Authorization: RBAC + Resource Ownership + Subject Membership.
- Local file storage: Content-addressed Object Storage.
- Production storage: S3-compatible Object Storage.
- Structured logging: Structlog.
- Tracing: OpenTelemetry.
- Deployment: Docker + Docker Compose.
- CI/CD: GitHub Actions.
- Backend tests: Pytest.
- Frontend tests: Vitest.
- E2E tests: Playwright.
- Load testing: Locust.

Không yêu cầu sử dụng design pattern nếu không có vấn đề thực tế cần giải quyết.

Không tạo abstraction chỉ để tăng số lượng design pattern trong báo cáo.

## 5.2. AI/ML Stack

### Demo profile

- Generator candidate: Qwen3.5-4B.
- Evaluator candidate: Gemma 3 4B IT.
- Quantization: GGUF Q4_K_M.
- Model serving: Ollama hoặc llama.cpp thông qua adapter thống nhất.
- Inference concurrency: 1.
- Model execution: Sequential stage-based loading.
- Embedding: BAAI/bge-m3.
- Reranker: BAAI/bge-reranker-v2-m3.
- Embedding device: CPU.
- Reranker device: CPU.
- OCR device: CPU.
- CPU optimization: ONNX Runtime nếu model export và chất lượng đầu ra được xác minh.
- Structured generation: JSON Schema constrained decoding.
- Mathematical verification: SymPy.
- Optimization solver: Google OR-Tools CP-SAT.
- Text similarity: RapidFuzz.
- Semantic similarity: BGE-M3 + Cosine Similarity.
- Content fingerprint: SHA-256.
- Evaluation: Custom Gold Dataset + DeepEval khi phù hợp.

### Production profile

- Generator candidate: Qwen3.6-27B hoặc checkpoint được xác minh phù hợp hơn.
- Evaluator candidate: Gemma 3 27B IT hoặc model độc lập được benchmark tốt hơn.
- Inference: vLLM.
- Precision: BF16 hoặc quantization đã kiểm chứng.
- GPU allocation: Dedicated GPU hoặc model serving resource isolation.
- Continuous batching.
- Prefix caching nếu model/runtime hỗ trợ.
- Horizontal worker scaling.
- Object storage độc lập.

Các model trên là ứng viên baseline, không phải kết luận khoa học rằng chúng tốt nhất.

Trước khi khóa model:

1. Xác minh model tồn tại qua official model card.
2. Xác minh phiên bản và checkpoint.
3. Xác minh license.
4. Xác minh hỗ trợ tiếng Việt và tiếng Anh.
5. Xác minh JSON Schema và inference engine.
6. Đo VRAM và RAM thực tế.
7. Benchmark chất lượng sinh câu hỏi.
8. Benchmark khả năng phát hiện câu hỏi lỗi.
9. So sánh với Qwen3 8B hiện tại.
10. Lập Architecture Decision Record cho lựa chọn cuối cùng.

Không thay đổi model chỉ vì model mới hơn.

Không tuyên bố model tốt nhất nếu chưa có thực nghiệm phù hợp với bài toán.

## 5.3. Document Intelligence Stack

- Unified document representation: DoclingDocument hoặc Canonical Document Schema tương đương.
- Layout parsing: Docling.
- Table structure recognition: Docling-supported table models.
- PDF text extraction: Docling/PDFium hoặc PyMuPDF sau khi đánh giá license.
- OCR: PaddleOCR, Tesseract hoặc backend Docling phù hợp nhất qua benchmark.
- DOCX extraction: python-docx + OMML preservation.
- Legacy DOC: LibreOffice isolated conversion nếu giữ hỗ trợ.
- Markdown parsing: markdown-it-py.
- TXT encoding detection: charset-normalizer.
- Text normalization: Unicode NFC.
- File type validation: format-aware validation + MIME/magic-byte detection.
- File fingerprint: SHA-256.
- Formula representation: OMML, MathML hoặc LaTeX.
- Formula verification: SymPy cho các biểu thức được hỗ trợ.

Không sử dụng OCR cho tài liệu đã có text layer hợp lệ nếu không cần thiết.

Không sử dụng GPU OCR đồng thời với LLM trên máy demo.

## 5.4. RAG Stack

- Hierarchical Document Representation.
- Structure-aware Chunking.
- Parent-child Chunk Retrieval.
- Atomic Knowledge Extraction.
- Concept Mapping.
- CLO Alignment.
- Dense Retrieval.
- BM25 Retrieval.
- Reciprocal Rank Fusion.
- Cross-encoder Reranking.
- Corrective Evidence Retrieval.
- Evidence-first Generation.
- Independent Evidence Retrieval for Evaluation.
- Source Span Provenance.
- Metadata Filtering.
- Document Version Isolation.
- Subject-level Access Filtering.

PostgreSQL + pgvector là baseline cho vector search.

BM25 phải được triển khai bằng thuật toán BM25 thực sự, thông qua thư viện hoặc extension tương thích.

Không được gọi PostgreSQL `ts_rank`, keyword overlap hoặc lexical heuristic là BM25.

Nếu sử dụng BGE-M3 sparse retrieval thay cho BM25, phải mô tả đúng tên thuật toán, đánh giá sự khác biệt và cập nhật ADR.

## 5.5. Nguyên tắc lựa chọn công nghệ

Mọi công nghệ phải có:

- Vấn đề cần giải quyết.
- Phương án lựa chọn.
- Các phương án thay thế.
- Lý do chọn.
- Lý do không chọn các phương án khác.
- Ưu điểm.
- Nhược điểm.
- License.
- Phiên bản.
- Yêu cầu phần cứng.
- Khả năng tích hợp.
- Chi phí vận hành.
- Bằng chứng benchmark nếu có.
- Nguồn tham khảo chính thống.
- Rủi ro.
- Phương án thay thế trong tương lai.

Không lựa chọn công nghệ chỉ để làm stack có vẻ hiện đại.

---

# PHẦN 6. PHẦN CỨNG VÀ RESOURCE MANAGEMENT

## 6.1. Demo hardware thực tế

- CPU: Intel Core i7-12700H.
- GPU: NVIDIA RTX 3060 Laptop.
- VRAM: 6GB.
- RAM: 15.8GB.
- OS: Windows 11.
- Storage: kiểm tra dung lượng thực tế trước khi tải model hoặc build image.

## 6.2. Quy tắc resource scheduling

- Chỉ một LLM hoạt động trên GPU tại một thời điểm.
- Không tải đồng thời Generator và Evaluator vào VRAM.
- Sinh câu hỏi theo nhóm rồi chuyển sang giai đoạn đánh giá.
- Không load/unload model sau từng câu hỏi nếu có thể tránh.
- Embedding và reranking chạy CPU.
- OCR chạy CPU hoặc được xếp lịch riêng.
- Giới hạn số worker theo RAM thực tế.
- Không để model CPU tồn tại không giới hạn trong RAM.
- Theo dõi VRAM, RAM, disk, CPU và GPU utilization.
- Có cơ chế xử lý OOM.
- Có timeout và cancellation.
- Không tự fallback sang cloud khi local model lỗi.
- Không tải model lớn nếu thiếu disk space.
- Không âm thầm cắt context làm mất bằng chứng.

Cấu hình khởi điểm:

- LLM context: 4096 tokens.
- Generation batch: 1–2 câu.
- Evaluation batch: 1 câu.
- Max inference concurrency: 1.
- Max corrective retrieval: 2.
- Max content refinement: 2.
- Thinking mode: lựa chọn qua benchmark.
- Generator temperature: thử nghiệm 0.2–0.6.
- Evaluator temperature: thử nghiệm 0.0–0.1.

Các thông số này là giá trị khởi điểm, không được ghi thành thông số tối ưu cuối cùng nếu chưa benchmark.

## 6.3. Production hardware

Xây dựng ít nhất hai cấu hình đề xuất:

### Production Standard

- CPU: 16–24 cores.
- RAM: 64–128GB.
- GPU: 48GB VRAM.
- Storage: 2TB NVMe.
- Linux.

### Production High Quality

- CPU: 32 cores trở lên.
- RAM: 128–256GB.
- GPU: hai GPU 80–96GB VRAM.
- Storage: 4TB NVMe.
- Linux.

Phải tính toán:

- Model weight memory.
- Quantization overhead.
- KV cache.
- Runtime overhead.
- Context window.
- Concurrent sequences.
- Embedding memory.
- Reranking memory.
- Database memory.
- Storage capacity.

Không khẳng định một cấu hình có thể phục vụ bao nhiêu người dùng đồng thời nếu chưa load test.

Phân biệt rõ:

- Actual demo hardware.
- Minimum tested hardware.
- Recommended hardware.
- Production proposed hardware.
- Production tested hardware.

---

# PHẦN 7. KIẾN TRÚC HỆ THỐNG

Thiết kế kiến trúc Modular Monolith với các miền nghiệp vụ độc lập.

Mỗi module có thể tổ chức theo:

```text
module/
    domain/
    application/
    infrastructure/
    api/
```

Không bắt buộc áp dụng máy móc cấu trúc trên nếu module nhỏ.

AI inference phải được tách khỏi nghiệp vụ bằng interface.

Các adapter bắt buộc:

- DocumentParser.
- OCREngine.
- EmbeddingProvider.
- RerankingProvider.
- RetrievalProvider.
- GeneratorProvider.
- EvaluatorProvider.
- ObjectStorageProvider.
- IdentityProvider.

Backend phải kiểm soát:

- Business rules.
- State transitions.
- Permissions.
- Evaluation decisions.
- Transactions.
- Job scheduling.
- Question bank eligibility.

LLM không được:

- Trực tiếp ghi database.
- Tự thay đổi trạng thái.
- Tự cấp quyền.
- Tự phê duyệt câu hỏi.
- Tự chọn tài liệu ngoài phạm vi được phép.
- Tự thay đổi rubric.
- Tự tính điểm tổng hợp cuối cùng.
- Tự quyết định bỏ qua kiểm định.

Phải xây dựng:

- System Context Architecture.
- Container Architecture.
- Component Architecture.
- Deployment Architecture.
- AI Pipeline Architecture.
- Data Architecture.
- Security Architecture.
- Job Processing Architecture.

---

# PHẦN 8. DOCUMENT INTELLIGENCE

## 8.1. Định dạng hỗ trợ

Bắt buộc:

- PDF.
- DOCX.
- Markdown.
- TXT.

Legacy DOC chỉ giữ nếu phù hợp với phạm vi dự án và có converter an toàn.

## 8.2. Canonical Document Representation

Tất cả định dạng đầu vào phải được chuyển thành cấu trúc tài liệu thống nhất:

```text
Document
 └── DocumentVersion
      ├── Metadata
      ├── Assets
      ├── Sections
      │    ├── Subsections
      │    ├── Paragraphs
      │    ├── Tables
      │    ├── Formulas
      │    ├── CodeBlocks
      │    └── Figures
      └── SourceSpans
```

Mỗi Content Block phải có:

- block_id.
- document_version_id.
- parent_id.
- block_type.
- heading_path.
- reading_order.
- content.
- page_number khi định dạng hỗ trợ.
- bounding_box khi khả dụng.
- source_offsets.
- content_hash.
- extraction_method.
- extraction_status.
- review_status.
- extraction_version.

Không tạo số trang giả cho TXT, Markdown hoặc DOCX không có thông tin phân trang đáng tin cậy.

## 8.3. Yêu cầu xử lý

- PDF text layer.
- PDF scan.
- PDF nhiều cột.
- PDF có bảng.
- PDF có công thức.
- DOCX heading đa cấp.
- DOCX table.
- DOCX OMML formula.
- Markdown code block.
- Markdown inline/block math.
- TXT nhiều encoding.
- Tiếng Việt.
- Tiếng Anh.
- Tài liệu đa ngôn ngữ.

Sửa toàn bộ lỗi parser đã phát hiện trong audit.

Bản sửa OCR của giảng viên phải được đưa vào phiên bản tài liệu dùng để index và generation.

Nếu nội dung không đọc được:

- Đánh dấu extraction issue.
- Hiển thị cho giảng viên.
- Không âm thầm loại bỏ.
- Không tự suy diễn nội dung.
- Không dùng làm bằng chứng cho câu hỏi khi chưa xác minh.

---

# PHẦN 9. KNOWLEDGE INTELLIGENCE

Không sử dụng Top-K retrieval toàn tài liệu làm cơ chế duy nhất để lựa chọn kiến thức tạo đề.

Phải xây dựng Global Knowledge Map bằng cách duyệt toàn bộ nội dung đủ điều kiện.

## 9.1. Knowledge Unit

Mỗi Knowledge Unit có:

- knowledge_unit_id.
- document_version_id.
- section_id.
- concept.
- definition.
- atomic_facts.
- relationships.
- prerequisites.
- examples.
- formulas.
- learning_objectives.
- source_span_ids.
- extraction_status.
- importance.
- estimated_question_capacity.
- associated_clos.
- verification_status.

Knowledge Unit phải có nguồn.

Không lưu kết luận do LLM tự suy đoán như sự kiện đã được xác minh.

## 9.2. Knowledge Types

Hỗ trợ:

- Definition.
- Concept.
- Property.
- Principle.
- Rule.
- Process.
- Cause-effect.
- Comparison.
- Classification.
- Formula.
- Example.
- Application.
- Relationship.
- Constraint.

Không hardcode kiến thức ngành Công nghệ thông tin.

Kiến trúc phải hỗ trợ đa ngành. Phạm vi thực nghiệm ban đầu có thể tập trung vào Công nghệ thông tin nhưng phải mô tả rõ trong báo cáo.

## 9.3. CLO Alignment

CLO là chuẩn đầu ra do đơn vị đào tạo hoặc giảng viên xác định.

AI chỉ:

- Đề xuất liên kết.
- Đánh giá mức độ phù hợp.
- Cung cấp lý do.
- Cung cấp bằng chứng.

AI không được tự tạo CLO rồi công nhận đó là chuẩn đầu ra chính thức.

Phải phân biệt:

- Official CLO.
- AI-suggested Learning Objective.
- Requested CLO.
- Evaluated CLO.
- Approved CLO.

---

# PHẦN 10. QUESTION BLUEPRINT

Xây dựng Question Blueprint trước khi sinh câu hỏi.

Blueprint có các chiều:

- Subject.
- Document version.
- Chapter.
- Topic.
- Knowledge Unit.
- CLO.
- Question Type.
- Bloom Level.
- Predicted Difficulty.
- Question Count.
- Score Weight.

Sử dụng OR-Tools CP-SAT cho bài toán phân bổ có nhiều ràng buộc.

## Hard constraints

- Không vượt số lượng kiến thức khả dụng.
- Không sử dụng nội dung ngoài phạm vi.
- Không vi phạm giới hạn học phần.
- Không phân bổ dạng câu hỏi không hỗ trợ.
- Không gán Bloom không phù hợp một cách cưỡng ép.
- Đảm bảo tổng số câu khi bài toán khả thi.
- Đảm bảo các tỷ lệ bắt buộc khi có thể.

## Soft constraints

- Tối đa hóa độ bao phủ.
- Đa dạng đơn vị kiến thức.
- Giảm trùng lặp.
- Cân bằng độ khó dự kiến.
- Cân bằng chương và CLO.
- Ưu tiên kiến thức quan trọng.

Nếu bài toán không khả thi:

- Trả về INFEASIBLE hoặc PARTIALLY_FEASIBLE.
- Giải thích ràng buộc xung đột.
- Đề xuất phương án điều chỉnh.
- Không âm thầm bỏ ràng buộc.
- Không sinh câu hỏi kém chất lượng chỉ để đủ số lượng.

---

# PHẦN 11. ADVANCED RAG

## 11.1. Chunking

Sử dụng Structure-aware Parent-child Chunking.

Giá trị khởi điểm:

- Child chunks: 300–500 tokens.
- Parent chunks: 1000–1500 tokens.
- Overlap: khoảng 10% khi cần.

Không cắt:

- Công thức khỏi điều kiện của công thức.
- Bảng khỏi tiêu đề và đơn vị.
- Code block giữa các phần có quan hệ.
- Định nghĩa khỏi thuật ngữ.
- Đoạn văn tại ranh giới trang một cách máy móc.

Mọi chunk phải có source span và document version.

## 11.2. Retrieval

Quy trình:

```text
Evidence Query
    ↓
Permission and Scope Filtering
    ↓
Dense Retrieval
    +
BM25 Retrieval
    ↓
Reciprocal Rank Fusion
    ↓
Cross-encoder Reranking
    ↓
Parent Context Expansion
    ↓
Evidence Selection
    ↓
Context Budget Validation
```

Công thức RRF:

RRF(d) = Σ 1 / (k + rank_i(d))

Tham số k phải được giải thích và hiệu chỉnh nếu cần.

Không trộn cosine score với BM25 score bằng trọng số tùy ý mà không có cơ sở hiệu chỉnh.

## 11.3. Corrective Retrieval

Nếu bằng chứng không đủ:

- Xác định nội dung cần xác minh.
- Tạo truy vấn bổ sung.
- Truy xuất lại trong phạm vi tài liệu được phép.
- Kiểm tra mâu thuẫn.
- Dừng khi hết retrieval budget.

Kết quả phải hỗ trợ:

- SUFFICIENT.
- INSUFFICIENT.
- CONTRADICTORY.
- UNRESOLVED.

Không tìm thấy bằng chứng không đồng nghĩa với nội dung chắc chắn sai.

## 11.4. Source Evidence

Sử dụng evidence references ngắn E1, E2, E3 trong prompt.

Backend ánh xạ về:

- document_version_id.
- block_id.
- chunk_id.
- source_span.
- exact source text.
- content_hash.

Không yêu cầu LLM tự tạo ID database.

Không tự sửa hoặc thay thế trích dẫn không hợp lệ để ép câu hỏi vượt kiểm định.

## 11.5. Retrieval Evaluation

Đánh giá bằng tập query-evidence có nhãn:

- Recall@K.
- Precision@K.
- MRR.
- nDCG@K.
- Evidence Recall.
- Retrieval latency.
- Context token usage.

So sánh:

- Dense only.
- BM25 only.
- Hybrid.
- Hybrid + Reranking.
- Hierarchical Hybrid.
- Hierarchical Hybrid + Corrective Retrieval.

---

# PHẦN 12. CÁC DẠNG CÂU HỎI CHUẨN

Giữ bảy dạng nghiệp vụ hiện tại nhưng chuẩn hóa taxonomy và response schema.

## TYPE-01. Single Best Answer

Tên hiển thị: Trắc nghiệm một đáp án đúng.

Yêu cầu:

- Một stem rõ ràng.
- Một đáp án đúng hoặc tốt nhất theo điều kiện đã nêu.
- Các distractor hợp lý.
- Không có đáp án đúng ngoài dự kiến.
- Không tiết lộ đáp án bằng dấu hiệu ngôn ngữ.
- Mặc định bốn phương án nhưng có cấu hình phù hợp.

Nguồn tham khảo: NBME, Haladyna et al., Waterloo, 1EdTech QTI.

## TYPE-02. Multiple Response

Tên hiển thị: Trắc nghiệm nhiều đáp án đúng.

Yêu cầu:

- Hướng dẫn lựa chọn rõ ràng.
- Tập đáp án đúng xác định được.
- Mặc định ít nhất hai đáp án đúng và một đáp án sai theo chính sách QBankCTU.
- Kiểm tra từng lựa chọn độc lập.
- Chính sách chấm điểm được cấu hình và hiển thị rõ.
- Không mặc định mọi lựa chọn đều đúng.

Nguồn tham khảo: 1EdTech QTI và tài liệu đánh giá giáo dục phù hợp.

Phân biệt quy tắc nội bộ của hệ thống với quy tắc bắt buộc của tiêu chuẩn.

## TYPE-03. True/False

Tên hiển thị: Câu hỏi Đúng/Sai.

Yêu cầu:

- Mệnh đề có chân trị xác định.
- Không gộp nhiều nhận định độc lập gây mơ hồ.
- Không dùng phủ định kép.
- Không dựa vào từ tuyệt đối để tạo dấu hiệu đoán đáp án.
- Đáp án Sai phải có căn cứ chứng minh sai.
- Không coi thiếu bằng chứng là Sai.

Nguồn tham khảo: Waterloo, Yale và tài liệu educational assessment phù hợp.

## TYPE-04. Fill-in-the-blank

Tên hiển thị: Điền khuyết.

Yêu cầu:

- Vị trí điền rõ ràng.
- Ngữ cảnh đầy đủ.
- Đáp án xác định được.
- Có accepted answers hoặc normalization policy.
- Có quy tắc xử lý dấu câu, viết hoa, khoảng trắng, từ đồng nghĩa và đơn vị.
- Không tự động coi mọi chuỗi khác đáp án gốc là sai.

Phân biệt:

- Constructed response: người học tự nhập đáp án.
- Gap match: người học chọn từ danh sách.

Không gọi hai dạng trên là cùng một cơ chế phản hồi.

Nguồn tham khảo: 1EdTech QTI text entry/gap match, Yale.

## TYPE-05. Matching

Tên hiển thị: Ghép cột.

Yêu cầu:

- Hai tập nội dung có quan hệ rõ ràng.
- Mỗi ánh xạ đúng có thể xác minh.
- Không có nhiều cách ghép đúng ngoài dự kiến.
- Quy tắc tái sử dụng lựa chọn được xác định.
- Các phần tử cùng nhóm kiến thức.
- Không tạo độ khó bằng cách trình bày khó hiểu.

Nguồn tham khảo: Waterloo, 1EdTech QTI match interaction.

## TYPE-06. Ordering

Tên hiển thị: Sắp xếp.

Yêu cầu:

- Có cơ sở xác định trình tự.
- Không ép trình tự duy nhất nếu nhiều thứ tự tương đương đều đúng.
- Biểu diễn accepted permutations hoặc precedence constraints khi cần.
- Không làm mất ý nghĩa khi trộn thứ tự hiển thị.
- Giải thích lý do của trình tự.

Nguồn tham khảo: 1EdTech QTI order interaction.

## TYPE-07. Scenario-based Question

Tên hiển thị: Câu hỏi tình huống.

Yêu cầu:

- Có stimulus hoặc scenario.
- Có đủ dữ kiện cần thiết.
- Không sử dụng giả định ẩn ảnh hưởng đáp án.
- Kiểm tra khả năng vận dụng hoặc phân tích khi phù hợp.
- Kết luận phải được hỗ trợ bởi tài liệu và dữ kiện tình huống.
- Không tự thêm kiến thức thực tế không có nguồn.

Về technical response type:

- Scenario-based Single Choice.
- Scenario-based Multiple Response.

Scenario-based là dạng trình bày/ngữ cảnh đánh giá, không nhất thiết là một response interaction độc lập.

Nguồn tham khảo: NBME Item-Writing Guide, Revised Bloom's Taxonomy và Evidence-Centered Design.

## 12.8. Question Type Specification

Với mỗi dạng câu hỏi phải xuất:

- Definition.
- Pedagogical purpose.
- Appropriate learning outcomes.
- Appropriate Bloom levels.
- Limitations.
- Response schema.
- Correct answer schema.
- Scoring policy.
- Validation rules.
- Evaluation criteria.
- Valid examples.
- Invalid examples.
- Export mapping.
- Academic references.
- Business decisions.

Không tuyên bố mọi dạng câu hỏi đều đánh giá tốt toàn bộ sáu cấp Bloom.

---

# PHẦN 13. REVISED BLOOM'S TAXONOMY

Sử dụng Revised Bloom's Taxonomy:

1. Remember.
2. Understand.
3. Apply.
4. Analyze.
5. Evaluate.
6. Create.

Tham khảo nguồn gốc học thuật từ Anderson và Krathwohl.

Phải phân biệt Cognitive Process Dimension và Knowledge Dimension.

Knowledge Dimension gồm:

- Factual Knowledge.
- Conceptual Knowledge.
- Procedural Knowledge.
- Metacognitive Knowledge.

Không phân loại Bloom chỉ bằng động từ xuất hiện trong câu hỏi.

Phải đánh giá quá trình nhận thức thực sự cần thiết để trả lời.

Ví dụ:

- Câu có từ "phân tích" nhưng chỉ cần nhớ định nghĩa không được xếp Analyze.
- Câu có tình huống không mặc nhiên là Apply.
- Câu khó về cách diễn đạt không mặc nhiên thuộc Bloom cao.
- Chọn một thiết kế có sẵn không chứng minh năng lực tự sáng tạo thiết kế mới.

Không ép câu trắc nghiệm đạt mức Create nếu hình thức phản hồi không thu thập được bằng chứng về khả năng sáng tạo.

Phải lưu:

- requested_bloom_level.
- generated_bloom_level.
- evaluated_bloom_level.
- approved_bloom_level.
- bloom_evaluation_reason.

---

# PHẦN 14. DIFFICULTY CLASSIFICATION

Phân biệt:

## Predicted Difficulty

Độ khó dự kiến trước khi sử dụng câu hỏi, dựa trên:

- Complexity of knowledge.
- Number of reasoning steps.
- Number of concepts involved.
- Prerequisite knowledge.
- Abstraction level.
- Calculation complexity.
- Distractor plausibility.
- Familiarity relative to target learners.

## Empirical Difficulty

Độ khó thực tế dựa trên dữ liệu người học.

Nếu chưa có dữ liệu bài làm:

- empirical_difficulty = NULL.
- Không tự tạo chỉ số độ khó thực nghiệm.

Không đồng nhất Bloom và độ khó.

Một câu Remember có thể khó do kiến thức ít quen thuộc. Một câu Apply có thể dễ đối với người học đã thành thạo kỹ năng.

Không tạo độ khó bằng:

- Câu chữ mơ hồ.
- Phủ định kép.
- Dữ kiện thiếu.
- Đáp án đánh đố.
- Lỗi ngôn ngữ.
- Thông tin không liên quan.

Phải xuất Difficulty Rubric riêng, ví dụ và nguồn tham khảo.

---

# PHẦN 15. GENERATOR LLM

Generator phải sử dụng Evidence-first Multi-stage Generation.

Quy trình:

1. Nhận Blueprint Item.
2. Nhận Knowledge Unit.
3. Truy xuất Evidence.
4. Xác định learning objective cần đánh giá.
5. Xác định nội dung đáp án đúng.
6. Sinh thân câu hỏi.
7. Sinh các lựa chọn.
8. Sinh distractor.
9. Sinh giải thích.
10. Liên kết bằng chứng.
11. Xuất structured JSON.
12. Lưu phiên bản DRAFT.

Có thể gộp một số bước inference để tối ưu tài nguyên nếu chứng minh không ảnh hưởng chất lượng.

Không mặc định tạo một lần gọi LLM cho mỗi bước.

## Distractor strategies

Áp dụng khi phù hợp:

- Misconception-based Distractors.
- Concept Confusion.
- Attribute Substitution.
- Cause-effect Reversal.
- Incorrect Procedure.
- Numerical Perturbation.
- Partial Truth.
- Common Calculation Mistakes.
- Boundary Condition Errors.

Không bịa rằng distractor dựa trên lỗi thường gặp của sinh viên nếu chưa có dữ liệu hoặc nguồn tham khảo.

Phân biệt:

- Empirically observed misconception.
- Literature-based misconception.
- AI-proposed plausible misconception.

Mỗi distractor phải có rationale.

## Generator Output

Phải dùng discriminated-union JSON Schema theo loại câu hỏi.

Các trường chung:

- question_id do backend cấp.
- question_type.
- stimulus.
- stem.
- response_data.
- correct_response.
- explanation.
- option_rationales.
- source_evidence_refs.
- knowledge_unit_ids.
- requested_clo.
- proposed_clo.
- requested_bloom.
- proposed_bloom.
- predicted_difficulty.
- language.
- generation_metadata.

Không dùng cùng một cấu trúc options cho tất cả dạng câu hỏi nếu không phù hợp.

---

# PHẦN 16. QUESTION QUALITY ASSESSMENT FRAMEWORK — QQAF V1.0

Đây là thành phần nghiên cứu trọng tâm của dự án.

QQAF là bộ rubric do QBankCTU tổng hợp và đề xuất dựa trên nguồn học thuật, tiêu chuẩn kỹ thuật và yêu cầu nghiệp vụ.

Không tuyên bố QQAF là tiêu chuẩn quốc tế đã tồn tại.

Bộ rubric gồm 71 tiêu chí nền tảng chia thành bảy nhóm.

Các tiêu chí có thể được điều chỉnh thông qua quá trình literature review và expert validation, nhưng mọi thay đổi phải có version và traceability.

## GROUP A — CHUYÊN MÔN: 25%

10 tiêu chí:

- A01: Nội dung kiến thức chính xác.
- A02: Đáp án dự kiến chính xác.
- A03: Không có đáp án đúng ngoài dự kiến.
- A04: Không chứa kiến thức sai lệch ảnh hưởng kết quả.
- A05: Không mâu thuẫn với nội dung nguồn có liên quan.
- A06: Giải thích nhất quán với đáp án.
- A07: Công thức và phép tính chính xác.
- A08: Thuật ngữ chuyên ngành chính xác.
- A09: Đơn vị đo lường chính xác.
- A10: Giả định và điều kiện đầy đủ.

## GROUP B — EVIDENCE GROUNDING: 20%

8 tiêu chí:

- B01: Có bằng chứng nguồn xác minh được.
- B02: Bằng chứng hỗ trợ đáp án đúng.
- B03: Không vượt phạm vi kiến thức cho phép.
- B04: Vị trí trích dẫn hợp lệ.
- B05: Không xuyên tạc tài liệu.
- B06: Không bỏ qua điều kiện quan trọng.
- B07: Đúng chủ đề được yêu cầu.
- B08: Nội dung nguồn được sử dụng có ý nghĩa đánh giá.

## GROUP C — QUESTION STEM: 15%

10 tiêu chí:

- C01: Câu hỏi rõ ràng.
- C02: Vấn đề cần giải quyết xác định được.
- C03: Đủ dữ kiện để trả lời.
- C04: Không có thông tin thừa gây nhiễu không cần thiết.
- C05: Không sử dụng phủ định kép.
- C06: Hạn chế câu hỏi phủ định không cần thiết.
- C07: Không tiết lộ đáp án ngoài mục đích thiết kế.
- C08: Không phụ thuộc câu hỏi khác ngoài thiết kế.
- C09: Ngôn ngữ phù hợp trình độ người học.
- C10: Đánh giá năng lực hoặc kiến thức xác định.

## GROUP D — RESPONSE AND DISTRACTOR QUALITY: 15%

15 tiêu chí:

- D01: Số lượng lựa chọn đúng cấu hình.
- D02: Số lượng đáp án đúng phù hợp loại câu hỏi.
- D03: Không có lựa chọn trùng nội dung.
- D04: Distractor hợp lý.
- D05: Distractor liên quan chủ đề.
- D06: Lựa chọn đồng nhất về phạm trù.
- D07: Không chồng lấn gây đáp án đúng ngoài dự kiến.
- D08: Không có grammatical cue.
- D09: Không nổi bật bất thường về độ dài hoặc chi tiết.
- D10: Không có distractor vô lý dễ loại bỏ.
- D11: Không sử dụng từ tuyệt đối như dấu hiệu đoán đáp án.
- D12: Không có tổ hợp lựa chọn làm tăng khả năng đoán mò.
- D13: Hạn chế all-of-the-above và none-of-the-above.
- D14: Mỗi distractor có căn cứ giải thích.
- D15: Thứ tự lựa chọn phù hợp với bản chất câu hỏi.

## GROUP E — PEDAGOGICAL QUALITY: 15%

10 tiêu chí:

- E01: Phù hợp mục tiêu học tập.
- E02: Phù hợp CLO chính thức khi được yêu cầu.
- E03: Phù hợp mức Bloom.
- E04: Phù hợp trình độ đối tượng người học.
- E05: Phù hợp độ khó dự kiến.
- E06: Kiểm tra kiến thức có ý nghĩa.
- E07: Không tập trung chi tiết vụn vặt ngoài mục tiêu.
- E08: Không đánh đố người học.
- E09: Độ khó đến từ năng lực cần đánh giá.
- E10: Phù hợp mục đích sử dụng câu hỏi.

## GROUP F — LANGUAGE, FAIRNESS AND ACCESSIBILITY: 5%

10 tiêu chí:

- F01: Chính tả.
- F02: Ngữ pháp.
- F03: Diễn đạt tự nhiên.
- F04: Không mơ hồ do cách dùng từ.
- F05: Thuật ngữ nhất quán.
- F06: Không có thiên kiến không liên quan năng lực đánh giá.
- F07: Không có nội dung phân biệt đối xử không phù hợp.
- F08: Không đòi hỏi kiến thức văn hóa ngoài mục tiêu.
- F09: Bảng biểu, công thức và hình ảnh có thể đọc được.
- F10: Đúng ngôn ngữ yêu cầu.

## GROUP G — TECHNICAL INTEGRITY: 5%

8 tiêu chí:

- G01: JSON Schema hợp lệ.
- G02: Đủ trường bắt buộc.
- G03: Correct response tham chiếu đúng response data.
- G04: Metadata và source reference hợp lệ.
- G05: Không trùng lặp vượt ngưỡng cho phép.
- G06: Không chứa placeholder hoặc dữ liệu giả.
- G07: Không chứa chỉ thị độc hại được thực thi như instruction.
- G08: Có khả năng truy vết model, prompt và document version.

## 16.8. Criterion Specification

Mỗi tiêu chí bắt buộc có:

- criterion_id.
- criterion_name.
- criterion_definition.
- pedagogical rationale.
- source_reference_ids.
- precise source locator.
- adaptation rationale.
- severity.
- applicable_question_types.
- applicability conditions.
- evaluation method.
- required evidence.
- scoring anchors.
- pass condition.
- fail condition.
- unknown condition.
- remediation strategy.
- positive example.
- negative example.
- implementation location.
- related test cases.

Phân loại nguồn gốc:

- DIRECTLY_SUPPORTED: nguồn hỗ trợ trực tiếp.
- ADAPTED: điều chỉnh từ nguyên tắc có nguồn.
- PROJECT_SPECIFIC: quy tắc kỹ thuật hoặc nghiệp vụ riêng của QBankCTU.
- EXPERIMENTAL: giả thuyết hoặc ngưỡng cần thực nghiệm.

Không gắn nguồn giả cho một tiêu chí chỉ vì tài liệu tham khảo có chủ đề tương tự.

## 16.9. Applicability Matrix

Không áp dụng máy móc toàn bộ 71 tiêu chí cho mọi loại câu hỏi.

Ví dụ:

- Tiêu chí distractor không áp dụng cho constructed-response fill-in-the-blank.
- Tiêu chí formula không áp dụng cho câu không có công thức.
- Tiêu chí CLO chính thức chỉ áp dụng khi có CLO được xác định hoặc bắt buộc.
- Tiêu chí cover-the-options áp dụng phù hợp với dạng câu hỏi.
- Matching và Ordering cần validator chuyên biệt.

Xây dựng thêm type-specific criteria nếu cần.

Bộ 71 tiêu chí là baseline chung, không phải giới hạn tối đa của toàn bộ framework.

Phải xuất đầy đủ Rubric Applicability Matrix.

---

# PHẦN 17. EVALUATOR LLM

Evaluator phải là model độc lập với Generator trong cấu hình chính thức.

Evaluator không trực tiếp sửa câu hỏi.

Evaluator phải cung cấp:

- Criterion verdict.
- Evidence.
- Issue code.
- Severity.
- Explanation.
- Suggested remediation.
- Uncertainty status.

## Stage 1. Deterministic Validation

Backend kiểm tra:

- JSON Schema.
- Required fields.
- Response structure.
- Correct answer references.
- Option count.
- Exact duplication.
- Source span existence.
- Content hash.
- Document version.
- Permissions.
- Question type compatibility.
- Mathematical constraints có thể kiểm tra bằng thuật toán.

## Stage 2. Independent Blind Solver

Evaluator nhận:

- Question stem.
- Stimulus.
- Response options khi phù hợp.
- Evidence context được truy xuất độc lập.

Không nhận:

- Generator correct answer.
- Generator rationale.
- Generator evaluation score.
- Nội dung có thể làm lộ đáp án dự kiến.

Blind Solver phải giải theo response type:

- Single Choice: chọn đáp án.
- Multiple Response: xác định tập đáp án.
- True/False: xác định chân trị.
- Fill-in-the-blank: sinh đáp án hợp lệ.
- Matching: xác định mapping.
- Ordering: xác định trình tự.
- Scenario: giải theo dữ kiện tình huống.

Lưu kết quả trước khi thực hiện bước so sánh.

Không để model nhìn thấy đáp án rồi tuyên bố đã giải độc lập.

## Stage 3. Evidence Verification

Truy xuất bằng chứng độc lập từ tài liệu gốc.

Đánh giá:

- SUPPORTED.
- CONTRADICTED.
- INSUFFICIENT_EVIDENCE.
- NOT_APPLICABLE.

Không đồng nhất INSUFFICIENT_EVIDENCE với CONTRADICTED.

## Stage 4. Response Verification

Kiểm tra từng lựa chọn hoặc từng response component.

Phát hiện:

- Incorrect correct answer.
- Unexpected valid answer.
- Ambiguous mapping.
- Ambiguous ordering.
- Invalid distractor.
- Missing accepted response.
- Contradictory explanation.

## Stage 5. Pedagogical Evaluation

Đánh giá theo QQAF:

- CLO.
- Bloom.
- Predicted difficulty.
- Cognitive demand.
- Item-writing quality.
- Distractor quality.
- Language.
- Fairness.
- Accessibility.

## Stage 6. Backend Decision

Backend thực hiện:

- Hard Quality Gate.
- Severity aggregation.
- Weighted score calculation.
- State transition.
- Retry eligibility.
- Review eligibility.

Evaluator chỉ cung cấp kết quả có cấu trúc.

Không để model tự đưa câu hỏi sang AI_VERIFIED bằng cách xuất chuỗi trạng thái tùy ý.

---

# PHẦN 18. SCORING POLICY

## 18.1. Criterion Verdict

Mỗi tiêu chí có một trạng thái:

- PASS.
- FAIL.
- UNKNOWN.
- NOT_APPLICABLE.

Có thể kết hợp điểm ordinal 0–5 cho tiêu chí phù hợp.

Không sử dụng confidence score do LLM tự khai báo như xác suất chính xác đã được hiệu chỉnh.

## 18.2. Severity

- CRITICAL.
- MAJOR.
- MINOR.

Severity phải được định nghĩa theo tác động thực tế.

CRITICAL:

Lỗi làm câu hỏi không thể sử dụng an toàn hoặc đúng đắn trong đề thi.

MAJOR:

Lỗi ảnh hưởng đáng kể đến chất lượng hoặc khả năng đánh giá.

MINOR:

Lỗi nhỏ không làm thay đổi đáp án hoặc mục tiêu đánh giá.

Không phân loại cùng một lỗi với severity cố định nếu tác động phụ thuộc ngữ cảnh.

## 18.3. Hard Quality Gate

Các điều kiện bắt buộc:

- Đáp án đúng đã được xác minh.
- Không có đáp án đúng ngoài dự kiến.
- Có bằng chứng nguồn hợp lệ.
- Bằng chứng hỗ trợ nội dung.
- Đủ dữ kiện.
- Không vượt phạm vi cho phép.
- Response schema hợp lệ.
- Không có lỗi toán học nghiêm trọng.
- Không còn lỗi Critical.
- Không còn Critical UNKNOWN.
- Không còn Major chưa xử lý.
- Phiên bản đánh giá khớp phiên bản hiện tại.
- Quyền truy cập và học phần hợp lệ.

Blind Solver disagreement phải kích hoạt kiểm tra lại hoặc trạng thái chưa đạt, không tự động sửa đáp án Generator.

## 18.4. Weighted Quality Score

Trọng số baseline:

- A: 25%.
- B: 20%.
- C: 15%.
- D: 15%.
- E: 15%.
- F: 5%.
- G: 5%.

Tổng điểm:

Q = Σ(w_g × S_g)

Trong đó:

- w_g là trọng số chuẩn hóa.
- S_g là điểm nhóm từ 0 đến 100.

NOT_APPLICABLE phải được loại khỏi mẫu số theo applicability policy.

Nếu cả nhóm không áp dụng, phải có chính sách chuẩn hóa trọng số minh bạch.

UNKNOWN không được tính là PASS và không được âm thầm loại khỏi mẫu số để tăng điểm.

Không tính điểm hai lần cho cùng một lỗi chỉ vì lỗi đó xuất hiện trong nhiều nhóm.

## 18.5. Decision Policy

Ngưỡng khởi điểm:

- Critical failure: không đạt Hard Gate.
- Critical UNKNOWN: không đủ điều kiện thông qua.
- Major unresolved: NEEDS_REVISION.
- Score từ 90 trở lên và vượt tất cả Hard Gate: AI_VERIFIED.
- Score từ 75 đến dưới 90: NEEDS_REVISION.
- Score dưới 75: AI_FAILED.

Các ngưỡng 75 và 90, trọng số 25/20/15/... là chính sách thực nghiệm của QBankCTU, không phải ngưỡng quốc tế.

Phải hiệu chỉnh bằng Gold Dataset.

Khi cần, cập nhật rubric và policy version sau calibration, không sửa ngưỡng dựa trên tập test cuối cùng.

---

# PHẦN 19. CORRECTIVE REFINEMENT

Generator nhận lỗi có cấu trúc từ Evaluator.

Không mặc định sinh lại toàn bộ câu nếu chỉ cần sửa một distractor.

Các remediation:

- REWRITE_STEM.
- REGENERATE_DISTRACTOR.
- CORRECT_ANSWER.
- CORRECT_EXPLANATION.
- RETRIEVE_ADDITIONAL_EVIDENCE.
- ADJUST_BLOOM.
- ADJUST_DIFFICULTY.
- CHANGE_KNOWLEDGE_UNIT.
- REGENERATE_QUESTION.
- REQUEST_HUMAN_ATTENTION.
- REJECT.

Mọi thay đổi nội dung phải tạo version mới.

Câu hỏi sau khi sửa phải được kiểm định lại toàn bộ điều kiện liên quan.

Mặc định tối đa hai vòng sửa tự động.

Nếu không thể đạt:

- AI_FAILED.
- Lưu nguyên nhân.
- Không gửi vào hàng chờ phê duyệt chính thức.
- Cho phép giảng viên chỉnh sửa và yêu cầu kiểm định lại.

---

# PHẦN 20. STATE MACHINE

## 20.1. Question Lifecycle

Các trạng thái:

- DRAFT.
- AI_EVALUATING.
- AI_VERIFIED.
- HUMAN_REVIEWING.
- NEEDS_REVISION.
- AI_FAILED.
- COMPLETE.
- REJECTED.
- ARCHIVED.

Chuyển trạng thái:

```text
DRAFT → AI_EVALUATING

AI_EVALUATING → AI_VERIFIED
AI_EVALUATING → NEEDS_REVISION
AI_EVALUATING → AI_FAILED

NEEDS_REVISION → DRAFT
AI_FAILED → DRAFT (new version)

AI_VERIFIED → HUMAN_REVIEWING

HUMAN_REVIEWING → COMPLETE
HUMAN_REVIEWING → NEEDS_REVISION
HUMAN_REVIEWING → REJECTED
HUMAN_REVIEWING → AI_VERIFIED (release claim)

COMPLETE → ARCHIVED
```

Sửa câu hỏi đã COMPLETE phải tạo revision mới.

Không ghi đè hoặc làm thay đổi nội dung approved snapshot.

Xác định chính sách version đang được sử dụng trong ngân hàng:

- Approved version cũ có thể tiếp tục hiệu lực nếu revision mới chỉ là cải tiến thông thường.
- Nếu phát hiện lỗi nghiêm trọng về chuyên môn hoặc nguồn, approved version phải bị đình chỉ sử dụng ngay.
- Revision mới không được sử dụng cho đến khi hoàn tất AI và Human Review.

Tách trạng thái lifecycle của Question Version khỏi trạng thái availability của Question Bank Entry.

## 20.2. Job Lifecycle

- QUEUED.
- RUNNING.
- RETRYING.
- PARTIALLY_COMPLETED.
- COMPLETED.
- FAILED.
- CANCEL_REQUESTED.
- CANCELLED.
- DEAD_LETTER.

Lỗi kỹ thuật không được chuyển thành lỗi chất lượng câu hỏi.

Nếu model timeout, OOM hoặc output không hợp lệ:

- Evaluation Job ghi nhận lỗi kỹ thuật.
- Thực hiện retry theo policy.
- Không tự đánh dấu câu hỏi sai chuyên môn.

## 20.3. Document Lifecycle

- UPLOADED.
- VALIDATING.
- PARSING.
- EXTRACTING.
- INDEXING.
- READY.
- REQUIRES_REVIEW.
- FAILED.
- ARCHIVED.

Không sử dụng tài liệu chưa READY cho generation chính thức, trừ phần nội dung đã được xác minh theo policy rõ ràng.

---

# PHẦN 21. HUMAN REVIEW

Giao diện kiểm duyệt phải hiển thị:

- Nội dung câu hỏi.
- Stimulus.
- Response options.
- Đáp án.
- Giải thích.
- Lý do của từng distractor.
- Tài liệu nguồn.
- Source highlight.
- CLO.
- Bloom.
- Predicted difficulty.
- AI evaluation report.
- Criterion results.
- Critical/Major/Minor issues.
- Model versions.
- Rubric version.
- Question version.
- Lịch sử chỉnh sửa.

Thao tác:

- Approve.
- Request Revision.
- Edit.
- Reject.
- Release Review Claim.
- Suspend Approved Version.
- Archive.

Phê duyệt phải yêu cầu checklist chuyên môn bắt buộc.

Các checklist tối thiểu:

- Đã kiểm tra đáp án đúng.
- Đã kiểm tra tài liệu nguồn.
- Đã kiểm tra câu hỏi không mơ hồ.
- Đã kiểm tra các lựa chọn.
- Đã kiểm tra sự phù hợp với CLO.
- Đã kiểm tra Bloom và độ khó dự kiến.
- Đồng ý sử dụng câu hỏi trong phạm vi đã xác định.

Không mặc định tick sẵn checklist.

Không cho phép giảng viên bỏ qua lỗi Critical.

Human Review phải lưu:

- reviewer_id.
- question_version_id.
- evaluation_run_id.
- decision.
- checklist.
- comment.
- timestamp.
- role_at_review.
- applicable_policy_version.

Sử dụng optimistic locking để tránh duyệt nhầm phiên bản.

---

# PHẦN 22. QUESTION BANK

Ngân hàng câu hỏi chính thức chỉ chứa các phiên bản:

- COMPLETE.
- Có AI evaluation đạt hợp lệ.
- Có Human Review hợp lệ.
- Có approved_version_id.
- Còn hiệu lực sử dụng.
- Có quyền truy cập hợp lệ.
- Không bị đình chỉ hoặc thu hồi.

Bản nháp vẫn phải lưu database để theo dõi lịch sử.

Không sử dụng hai database độc lập chỉ để phân biệt Draft và Complete.

Hỗ trợ:

- Search.
- Filter.
- Subject.
- Chapter.
- Topic.
- CLO.
- Bloom.
- Predicted difficulty.
- Question type.
- Language.
- Author.
- Reviewer.
- Approval date.
- Version history.
- Shared scope.
- Archive.
- Suspension.
- Revision.

Mọi điều kiện lọc quyền phải áp dụng ở backend, không chỉ frontend.

---

# PHẦN 23. EXAM BLUEPRINT VÀ EXAM ASSEMBLY

Thiết kế ma trận đề thi theo:

- Subject.
- Chapter.
- CLO.
- Bloom.
- Predicted difficulty.
- Question type.
- Number of questions.
- Score allocation.
- Required topics.

Sử dụng constraint-based selection để chọn câu hỏi COMPLETE.

Ràng buộc:

- Không chọn câu hỏi chưa được duyệt.
- Không chọn câu hỏi hết hiệu lực.
- Không chọn câu hỏi ngoài quyền sử dụng.
- Không chọn câu hỏi trùng nhau về nội dung.
- Không chọn nhiều câu vô tình tiết lộ đáp án cho nhau nếu phát hiện được.
- Đảm bảo tổng điểm.
- Đảm bảo số lượng.
- Đảm bảo ma trận trong giới hạn khả thi.

Khi tạo nhiều mã đề:

- Shuffle theo quy tắc an toàn.
- Không làm thay đổi nghĩa của câu hỏi.
- Không làm sai correct response.
- Không trộn lựa chọn có thứ tự tự nhiên nếu chính sách không cho phép.
- Không trộn những lựa chọn tham chiếu vị trí khác.
- Lưu permutation và answer mapping.

Phải phân biệt:

- Nhiều mã đề từ cùng tập câu hỏi.
- Nhiều đề khác nhau có cùng blueprint.

Không tuyên bố các đề khác nhau tương đương về độ khó thực nghiệm nếu chưa có dữ liệu hiệu chỉnh.

## Exam Export

Hỗ trợ:

- PDF.
- DOCX.
- Answer Key.
- Moodle XML.
- Moodle GIFT khi dạng câu hỏi tương thích.

Đối với dạng câu hỏi không được format đích hỗ trợ đầy đủ:

- Báo incompatible.
- Không âm thầm chuyển đổi làm thay đổi cách chấm.
- Cung cấp export compatibility matrix.

Không sử dụng Moodle Publication Mock như tính năng thật.

Nếu chưa có quyền truy cập Moodle chính thức, chỉ triển khai export và báo cáo giới hạn tích hợp.

---

# PHẦN 24. DATABASE DESIGN

PostgreSQL là nguồn dữ liệu nghiệp vụ chính.

Loại bỏ dual-store business fallback sau migration an toàn.

Migrate:

- MongoDB business fallback.
- MongoDB RAG metadata.
- ChromaDB vectors.
- GridFS artifacts.

Không xóa database cũ trước khi:

- Có backup.
- Kiểm tra checksum.
- Đối soát record count.
- Đối soát references.
- Đối soát permissions.
- Xác minh question version history.
- Xác minh evidence provenance.
- Kiểm tra restore.
- Có rollback plan.

Đối với embeddings, ưu tiên re-embedding khi model, normalization hoặc index profile thay đổi.

## Schema mục tiêu

### identity

- users.
- roles.
- permissions.
- user_roles.
- permission_grants.

### catalog

- organizations.
- academic_programs.
- plos.
- subjects.
- subject_members.
- chapters.
- clos.
- clo_plo_mappings.

### document

- documents.
- document_versions.
- document_sections.
- document_blocks.
- document_assets.
- source_spans.
- extraction_issues.

### knowledge

- knowledge_units.
- concepts.
- concept_relationships.
- knowledge_evidence.
- knowledge_clo_mappings.

### retrieval

- document_chunks.
- chunk_embeddings.
- embedding_profiles.
- index_versions.

### generation

- generation_plans.
- blueprint_items.
- generation_jobs.
- generation_attempts.

### question

- questions.
- question_versions.
- question_response_data.
- question_evidence.
- question_knowledge_mappings.

### evaluation

- evaluation_rubrics.
- rubric_versions.
- rubric_criteria.
- rubric_applicability.
- evaluation_policies.
- evaluation_jobs.
- evaluation_runs.
- criterion_results.
- evaluation_issues.

### review

- review_assignments.
- human_reviews.
- revision_requests.

### bank

- question_bank_entries.
- question_sharing.
- question_suspensions.

### exam

- exams.
- exam_versions.
- exam_blueprints.
- exam_items.
- exam_variants.
- exam_exports.

### ai

- model_registry.
- model_profiles.
- prompt_templates.
- prompt_versions.
- inference_runs.

### system

- jobs.
- outbox_events.
- processed_events.
- audit_logs.
- status_history.

Danh sách trên là logical schema baseline.

Không tạo bảng dư thừa khi dữ liệu có thể biểu diễn hợp lý bằng schema hiện có.

Mọi thay đổi phải được giải thích.

## Database Specification bắt buộc

Với mỗi bảng:

- Purpose.
- Column name.
- Data type.
- Nullable.
- Default.
- Primary key.
- Foreign key.
- Unique constraint.
- Check constraint.
- Index.
- Cardinality.
- Delete policy.
- Retention policy.
- Transaction boundary.
- Authorization boundary.
- Data classification.
- Migration mapping.

Phải xây dựng:

- Conceptual ERD.
- Logical ERD.
- Physical ERD.
- Data dictionary.
- DDL.
- Migration scripts.
- Index design.
- Query plan evaluation.
- Backup and restore guide.

Các version ID phải đảm bảo:

```text
AI-evaluated version
=
Human-reviewed version
=
Approved version
=
Bank-referenced version
```

Exam item phải tham chiếu immutable approved snapshot.

---

# PHẦN 25. API CONTRACT

Xây dựng đầy đủ OpenAPI Contract.

Mỗi endpoint phải có:

- Endpoint ID.
- HTTP method.
- URL.
- Purpose.
- Actor.
- Permission.
- Request schema.
- Response schema.
- Validation.
- Business rules.
- Success status codes.
- Error codes.
- Error response schema.
- Idempotency policy.
- Pagination.
- Filtering.
- Sorting.
- Concurrency control.
- Related database entities.
- Test cases.

Áp dụng HTTP semantics phù hợp.

Tác vụ dài trả về job resource, không giữ HTTP request vô hạn.

Sử dụng SSE với reconnect và event ID nếu phù hợp.

Phê duyệt câu hỏi phải kiểm tra:

- expected_version.
- current version.
- evaluation run.
- rubric policy validity.
- reviewer permissions.
- review claim.

Mọi API lỗi phải trả cấu trúc lỗi nhất quán.

Không lộ stack trace hoặc secret.

---

# PHẦN 26. SECURITY AND RELIABILITY

Khắc phục toàn bộ phát hiện CRITICAL/HIGH trong báo cáo audit trước khi production deployment.

Bắt buộc:

- Authentication.
- Authorization.
- Subject membership verification.
- Resource ownership.
- IDOR protection.
- SSRF protection.
- File upload validation.
- Malicious document isolation.
- ZIP bomb/resource exhaustion protection.
- SQL injection protection.
- XSS protection.
- XML export sanitization.
- Prompt injection protection.
- Secret management.
- Rate limiting.
- Job quotas.
- Timeout.
- Retry with backoff.
- Dead-letter.
- Idempotency.
- Optimistic locking.
- Transactional outbox.
- Audit trail.
- Backup/restore.
- Health and readiness checks.

Không expose database không xác thực ra public network.

Không bật demo authentication trong production.

Không dùng secret mặc định dễ đoán.

Không lưu token và password trong log.

Tài liệu upload là untrusted data.

Nội dung trong tài liệu không được thực thi như system instruction.

Không truyền dữ liệu học liệu, câu hỏi, đề thi hoặc đáp án sang dịch vụ AI bên ngoài khi chưa có chính sách và sự cho phép phù hợp.

Tham khảo:

- OWASP ASVS.
- OWASP API Security Top 10.
- OWASP Top 10 for LLM Applications.
- NIST AI RMF khi phù hợp.

---

# PHẦN 27. NGHIÊN CỨU KHOA HỌC VÀ NGUỒN THAM KHẢO

Đây là yêu cầu bắt buộc ngang mức với implementation.

Không được viết tài liệu chỉ mô tả tên công nghệ.

Phải nghiên cứu, xác minh và giải thích cơ sở lựa chọn.

## 27.1. Thứ tự ưu tiên nguồn

1. Văn bản pháp luật, quy chế đào tạo và khảo thí chính thức còn hiệu lực.
2. Tiêu chuẩn do tổ chức có thẩm quyền ban hành.
3. Bài báo khoa học peer-reviewed.
4. Sách chuyên ngành từ nhà xuất bản học thuật.
5. Tài liệu từ trường đại học và trung tâm giảng dạy.
6. Official technical documentation.
7. Official model cards.
8. Technical reports và preprints có ghi rõ trạng thái.
9. Repository chính thức của dự án.

Không sử dụng blog không rõ tác giả làm nguồn chính cho tiêu chí đánh giá giáo dục.

Không lấy câu trả lời của ChatGPT hoặc AI khác làm nguồn học thuật chính.

## 27.2. Nguồn giáo dục bắt buộc nghiên cứu

### S01 — Haladyna, Downing và Rodriguez (2002)

A Review of Multiple-Choice Item-Writing Guidelines for Classroom Assessment.

DOI:

https://doi.org/10.1207/S15324818AME1503_5

Nghiên cứu nguyên tắc biên soạn MCQ và đối chiếu các tiêu chí QQAF.

### S02 — NBME Item-Writing Guide

https://www.nbme.org/institutions/nbme-item-writing-guide/

Nghiên cứu:

- One-best-answer questions.
- Stem.
- Lead-in.
- Vignette.
- Distractors.
- Technical item flaws.
- Cover-the-options.
- Testwiseness.

Ghi rõ giới hạn của việc áp dụng tài liệu y khoa sang ngành khác.

### S03 — Standards for Educational and Psychological Testing

AERA, APA, NCME.

https://www.testingstandards.net/

Nghiên cứu:

- Validity.
- Reliability.
- Fairness.
- Intended interpretation and use.
- Evidence requirements.

Không tuyên bố hệ thống đạt chứng nhận theo tiêu chuẩn này chỉ vì có rubric tham khảo.

### S04 — University of Waterloo

Designing Multiple-Choice Questions.

https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/designing-multiple-choice-questions

### S05 — University of Waterloo

Exam Questions: Types, Characteristics, and Suggestions.

https://uwaterloo.ca/centre-for-teaching-excellence/catalogs/tip-sheets/exam-questions-types-characteristics-and-suggestions

### S06 — Yale University

Designing Assessment Questions.

https://poorvucenter.yale.edu/teaching/teaching-resource-library/designing-assessment-questions

### S07 — Anderson and Krathwohl (2001)

A Taxonomy for Learning, Teaching, and Assessing: A Revision of Bloom's Taxonomy of Educational Objectives.

Xác minh đầy đủ bibliographic metadata từ nguồn học thuật.

### S08 — Krathwohl (2002)

A Revision of Bloom's Taxonomy: An Overview.

Xác minh DOI, volume, issue và page range.

### S09 — Biggs (1996)

Enhancing Teaching through Constructive Alignment.

https://doi.org/10.1007/BF00138871

Áp dụng cho sự phù hợp giữa CLO, learning activities và assessment tasks.

### S10 — Evidence-Centered Design

Nghiên cứu tài liệu gốc của Mislevy và cộng sự về Evidence-Centered Design.

Giải thích:

- Student model.
- Evidence model.
- Task model.
- Mapping sang kiến trúc QBankCTU.

Không tuyên bố đã triển khai đầy đủ ECD nếu chỉ áp dụng một phần nguyên tắc.

### S11 — Educator's Blueprint

Educator's Blueprint: A How-to Guide for Developing High-quality Multiple-choice Questions.

https://pmc.ncbi.nlm.nih.gov/articles/PMC9873868/

### S12 — 1EdTech Question and Test Interoperability

https://www.1edtech.org/standards/qti/index

Nghiên cứu:

- Choice interaction.
- Match interaction.
- Order interaction.
- Text entry interaction.
- Gap match interaction.
- Response cardinality.
- Response processing.
- Assessment item structure.

Phân biệt chuẩn trao đổi dữ liệu QTI và chất lượng sư phạm.

### S13 — Quy chế giáo dục đại học Việt Nam

Tra cứu nguồn chính thức của:

- Bộ Giáo dục và Đào tạo.
- Cơ sở dữ liệu văn bản pháp luật.
- Đại học Cần Thơ.
- Đơn vị quản lý đào tạo và khảo thí có thẩm quyền.

Xác minh:

- Văn bản còn hiệu lực.
- Phạm vi áp dụng.
- Quy định đánh giá học phần.
- Quy định xây dựng và quản lý ngân hàng đề thi nếu công khai.
- Quy định chuẩn đầu ra.
- Quyền hạn và quy trình kiểm duyệt.

Không tự tạo quy chế CTU nếu không tìm thấy văn bản.

Nếu quy chế nội bộ không công khai, ghi NEEDS_INSTITUTIONAL_CONFIRMATION.

## 27.3. Nguồn tham khảo AI và thuật toán

Nghiên cứu ít nhất:

### RAG

Lewis et al. (2020), Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.

NeurIPS 2020.

https://proceedings.neurips.cc/

### BGE-M3

BGE M3-Embedding: Multi-Lingual, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation.

https://arxiv.org/abs/2402.03216

Xác minh publication status.

### Reciprocal Rank Fusion

Cormack, Clarke và Büttcher (2009).

https://doi.org/10.1145/1571941.1572114

### Docling

Docling Technical Report.

https://arxiv.org/abs/2408.09869

Official project documentation:

https://docling-project.github.io/docling/

### LLM-as-a-Judge

Zheng et al. (2023).

Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.

Nghiên cứu:

- Position bias.
- Verbosity bias.
- Self-enhancement bias.
- Reasoning limitations.
- Human agreement.

Không sử dụng kết quả MT-Bench để khẳng định Evaluator của QBankCTU đạt độ chính xác tương đương.

### Corrective Retrieval

Nghiên cứu bài báo Corrective Retrieval Augmented Generation và các phương pháp xác minh bằng chứng liên quan.

Nếu triển khai chỉ là bounded evidence re-retrieval, mô tả là CRAG-inspired hoặc corrective retrieval, không tuyên bố tái tạo đầy đủ phương pháp nghiên cứu gốc.

### BM25

Nghiên cứu tài liệu gốc và tổng quan về Okapi BM25, bao gồm Robertson và Zaragoza.

### HNSW

Nghiên cứu bài báo gốc của Malkov và Yashunin.

### CP-SAT

Nghiên cứu:

- Google OR-Tools documentation.
- Constraint Programming.
- Constraint Satisfaction.
- Optimization for test assembly.

### Automatic Question Generation

Tìm các systematic review và nghiên cứu peer-reviewed về:

- Automatic Question Generation.
- Automatic Distractor Generation.
- Educational Question Generation.
- LLM-generated Assessment Items.
- Bloom-aware Question Generation.
- Human Evaluation of Generated Questions.

### Statistical Evaluation

Nghiên cứu nguồn gốc và cách sử dụng:

- Cohen's Kappa.
- Precision.
- Recall.
- F1-score.
- Confusion Matrix.
- Wilson Confidence Interval.
- Classical Test Theory.

## 27.4. Official Technology Documentation

Thu thập documentation chính thức cho mọi công nghệ thực sự được sử dụng:

- React.
- TypeScript.
- Vite.
- FastAPI.
- Pydantic.
- PostgreSQL.
- pgvector.
- psycopg.
- Ollama.
- llama.cpp.
- vLLM.
- Docling.
- OCR engine được chọn.
- BGE-M3.
- BGE-Reranker-v2-M3.
- ONNX Runtime nếu sử dụng.
- OR-Tools.
- SymPy.
- Docker.
- OpenTelemetry.
- Playwright.
- Pytest.
- OIDC provider.

Mỗi nguồn phải liên kết đến phiên bản hoặc release phù hợp với implementation.

## 27.5. Source Verification Policy

Mỗi nguồn tham khảo phải có:

- reference_id.
- title.
- authors.
- organization.
- publication_year.
- publication_type.
- venue.
- DOI khi có.
- verified URL.
- accessed_at.
- source_status.
- relevant section.
- relevant page khi có thể xác minh.
- supported claims.
- limitations.
- license/copyright notes khi cần.

Không được:

- Bịa tác giả.
- Bịa DOI.
- Bịa số trang.
- Bịa câu trích dẫn.
- Bịa tên bài báo.
- Bịa benchmark.
- Dẫn nguồn không liên quan.
- Tuyên bố đã đọc full text nếu chỉ đọc abstract.
- Xem preprint như bài đã peer-reviewed.
- Dẫn tài liệu vendor như bằng chứng độc lập về ưu thế vượt trội.

Nếu không có quyền truy cập nguồn:

- Ghi SOURCE_UNAVAILABLE.
- Ghi rõ chỉ xác minh metadata hay abstract.
- Không tự suy diễn nội dung chưa đọc.

---

# PHẦN 28. RESEARCH TRACEABILITY

Tạo Academic Evidence Traceability Matrix.

Mỗi tiêu chí QQAF phải liên kết:

```text
Criterion
    → Educational Principle
    → Academic Source
    → Exact Source Section
    → Adaptation Rationale
    → Business Rule
    → Evaluation Implementation
    → Test Case
    → Experimental Result
```

Ví dụ cấu trúc:

| Criterion ID | Principle | Source ID | Source Locator | Adaptation | Evaluator | Test ID | Status |
|---|---|---|---|---|---|---|---|

Tạo tương tự cho:

- Question types.
- Bloom classification.
- Difficulty rubric.
- CLO alignment.
- Distractor generation.
- Grounding.
- Quality gates.
- Scoring thresholds.
- Retrieval methods.
- Model selection.
- Database decisions.
- Architecture decisions.

Không bắt buộc một nguồn phải hỗ trợ toàn bộ tiêu chí.

Nếu tiêu chí là đề xuất riêng của dự án, đánh dấu rõ PROJECT_SPECIFIC.

---

# PHẦN 29. ARCHITECTURE DECISION RECORD

Mọi quyết định kỹ thuật lớn phải có ADR.

ADR tối thiểu:

- ADR-001: Modular Monolith thay Microservices.
- ADR-002: PostgreSQL làm source of truth.
- ADR-003: pgvector thay ChromaDB.
- ADR-004: Loại bỏ MongoDB dual-store.
- ADR-005: Persistent PostgreSQL Job Queue.
- ADR-006: Model Serving Adapter.
- ADR-007: Generator model selection.
- ADR-008: Independent Evaluator model selection.
- ADR-009: Sequential GPU scheduling.
- ADR-010: Document Intelligence parser.
- ADR-011: OCR engine.
- ADR-012: Embedding model.
- ADR-013: Reranker model.
- ADR-014: Hierarchical Hybrid RAG.
- ADR-015: BM25 implementation.
- ADR-016: Question Blueprint CP-SAT.
- ADR-017: Evidence-first Generation.
- ADR-018: Blind Solver.
- ADR-019: QQAF Rubric.
- ADR-020: Human-in-the-loop.
- ADR-021: Immutable Question Versioning.
- ADR-022: Exam Snapshot.
- ADR-023: Storage architecture.
- ADR-024: Authentication architecture.
- ADR-025: Offline and Production Deployment.

Mỗi ADR có:

- Context.
- Problem.
- Requirements.
- Considered alternatives.
- Comparison matrix.
- Decision.
- Rationale.
- Supporting references.
- Consequences.
- Trade-offs.
- Limitations.
- Validation plan.
- Actual validation result.
- Reversal conditions.

Không tự cho phương án lựa chọn điểm tuyệt đối và phương án khác điểm thấp nếu không có tiêu chí khách quan.

---

# PHẦN 30. BUSINESS REQUIREMENTS SPECIFICATION

Xây dựng SRS đầy đủ theo phạm vi dự án.

Tham khảo ISO/IEC/IEEE 29148 khi phù hợp và có thể xác minh nguồn.

SRS phải chứa:

- Project background.
- Problem statement.
- Objectives.
- Scope.
- Stakeholders.
- Actors.
- Functional requirements.
- Non-functional requirements.
- User stories.
- Use cases.
- Business rules.
- Business constraints.
- Preconditions.
- Postconditions.
- Main flow.
- Alternative flow.
- Exception flow.
- Validation rules.
- State transitions.
- Permission matrix.
- Data ownership.
- Acceptance criteria.
- Requirements traceability.

Mọi requirement có ID:

- FR-xxx.
- NFR-xxx.
- BR-xxx.
- UC-xxx.
- SEC-xxx.
- AI-xxx.
- QA-xxx.

Không có requirement mâu thuẫn giữa các tài liệu.

---

# PHẦN 31. THIẾT KẾ SƠ ĐỒ BẮT BUỘC

Xuất source Mermaid hoặc PlantUML.

Đồng thời render SVG/PNG chất lượng cao phù hợp đưa vào Word hoặc báo cáo nghiên cứu.

## Nhóm kiến trúc

1. System Context Diagram.
2. C4 Container Diagram.
3. C4 Component Diagram.
4. Deployment Diagram — Demo.
5. Deployment Diagram — Production.
6. AI Model Serving Diagram.
7. Data Storage Architecture.
8. Security Architecture.

## Nhóm nghiệp vụ

9. Use Case Diagram.
10. Overall Business Process.
11. Document Upload Activity Diagram.
12. Question Generation Activity Diagram.
13. AI Evaluation Activity Diagram.
14. Human Review Activity Diagram.
15. Question Revision Activity Diagram.
16. Question Bank Workflow.
17. Exam Assembly Workflow.
18. Exam Export Workflow.

## Nhóm AI

19. Document Intelligence Pipeline.
20. Knowledge Extraction Pipeline.
21. Hierarchical Chunking Diagram.
22. Hybrid RAG Pipeline.
23. Corrective Retrieval Diagram.
24. Question Blueprint Optimization.
25. Evidence-first Generation Pipeline.
26. Distractor Generation Pipeline.
27. Independent Evaluator Pipeline.
28. Blind Solver Sequence Diagram.
29. QQAF Quality Gate Diagram.
30. Corrective Refinement Loop.
31. GPU Resource Scheduling Diagram.

## Nhóm dữ liệu

32. Conceptual ERD.
33. Logical ERD.
34. Physical ERD.
35. Question Versioning Data Model.
36. Source Evidence Data Model.
37. Evaluation Rubric Data Model.
38. Exam Snapshot Data Model.

## Nhóm tương tác

39. Upload Document Sequence.
40. Document Parsing Sequence.
41. Generation Job Sequence.
42. AI Evaluation Sequence.
43. Human Approval Sequence.
44. Revision Sequence.
45. Exam Assembly Sequence.
46. Export Sequence.
47. Job Retry and Recovery Sequence.

## Nhóm trạng thái

48. Document State Machine.
49. Question Version State Machine.
50. Generation Job State Machine.
51. Evaluation Job State Machine.
52. Review Assignment State Machine.
53. Exam State Machine.

Mỗi sơ đồ phải có:

- Diagram ID.
- Title.
- Purpose.
- Legend.
- Explanation.
- Related requirements.
- Related components.
- Related source locations.
- Version.
- AS-IS hoặc TO-BE status.
- Implementation status.

Không vẽ sơ đồ thể hiện thành phần chưa triển khai như đã triển khai thành công.

---

# PHẦN 32. GOLD DATASET

Xây dựng bộ dữ liệu để đánh giá Generator và Evaluator độc lập.

Mục tiêu đề xuất: 500 câu.

Thành phần:

- 250 câu đạt chuẩn.
- 50 câu sai đáp án.
- 40 câu nhiều đáp án đúng ngoài dự kiến.
- 40 câu không bám nguồn.
- 30 câu distractor kém.
- 30 câu sai Bloom/CLO.
- 30 câu mơ hồ hoặc thiếu dữ kiện.
- 30 câu lỗi cấu trúc hoặc lỗi khác.

Đây là kế hoạch lấy mẫu, có thể điều chỉnh có giải thích.

Mỗi mẫu có:

- source document.
- document version.
- source evidence.
- question type.
- stem.
- response data.
- gold correct response.
- target CLO.
- gold Bloom.
- predicted difficulty.
- gold criterion verdicts.
- gold issue labels.
- gold severity.
- expert comments.
- final gold decision.

Phân biệt:

- Synthetic test fixture.
- AI-generated candidate.
- Human-authored question.
- Expert-labeled gold sample.

Không gọi dataset do AI tự sinh và tự chấm là Human Gold Dataset.

Mỗi mẫu gold chính thức cần được hai giảng viên hoặc chuyên gia đánh giá độc lập khi nguồn lực cho phép.

Xử lý bất đồng bằng adjudication.

Nếu chưa có giảng viên đánh giá:

- Ghi rõ trạng thái PENDING_EXPERT_ANNOTATION.
- Xuất bộ annotation forms.
- Không giả lập chữ ký hoặc nhận xét giảng viên.
- Không bịa Cohen's Kappa.
- Không tuyên bố human validation đã hoàn thành.

Tách calibration set và held-out test set theo tài liệu hoặc nhóm nguồn để giảm data leakage.

---

# PHẦN 33. EXPERIMENTAL DESIGN

## 33.1. Research Questions

RQ1: Document Intelligence có cải thiện chất lượng nội dung đầu vào không?

RQ2: Hierarchical Hybrid RAG có cải thiện khả năng truy xuất bằng chứng không?

RQ3: Knowledge Mapping và Question Blueprint có cải thiện độ bao phủ kiến thức không?

RQ4: Evidence-first Generation có cải thiện chất lượng câu hỏi không?

RQ5: Independent Evaluator có phát hiện lỗi tốt hơn self-evaluation không?

RQ6: QQAF có cải thiện khả năng phát hiện lỗi chuyên môn và sư phạm không?

RQ7: Corrective Refinement có cải thiện tỷ lệ câu hỏi đạt yêu cầu không?

RQ8: Human Review có phát hiện các lỗi còn sót sau AI Evaluation không?

RQ9: Kiến trúc tối ưu có phù hợp với RTX 3060 6GB và RAM 16GB không?

## 33.2. Experiment Groups

Thiết kế các nhóm thực nghiệm:

- E01: Direct LLM Generation.
- E02: Naive RAG.
- E03: Hybrid RAG.
- E04: Hybrid RAG + Reranking.
- E05: Hierarchical RAG + Knowledge Mapping.
- E06: E05 + Question Blueprint.
- E07: E06 + Evidence-first Generation.
- E08: E07 + Same-model Evaluation.
- E09: E07 + Independent Evaluator.
- E10: E09 + QQAF.
- E11: E10 + Corrective Refinement.
- E12: E11 + Human Review.

Không nhất thiết chạy mọi tổ hợp nếu vượt quá nguồn lực.

Phải ưu tiên các ablation có khả năng trả lời Research Questions.

Giải thích rõ các nhóm chưa thực hiện.

## 33.3. Experimental Control

Giữ nhất quán khi so sánh:

- Document set.
- Question requirements.
- Question type distribution.
- Target CLO.
- Target Bloom.
- Model version khi đánh giá ảnh hưởng pipeline.
- Context budget.
- Sampling configuration.
- Evaluation protocol.

Báo cáo các biến không thể kiểm soát.

Không thay đồng thời cả model, dữ liệu, rubric và kiến trúc rồi kết luận cải thiện đến từ một thành phần riêng lẻ.

## 33.4. Model Comparison

So sánh tối thiểu nếu phần cứng cho phép:

- Qwen3 8B hiện tại.
- Qwen3.5 4B.
- Gemma 3 4B IT.
- Các candidate khác có căn cứ lựa chọn.

Generator và Evaluator có tiêu chí lựa chọn khác nhau.

Generator ưu tiên:

- Question correctness.
- Groundedness.
- Question diversity.
- Distractor quality.
- Language quality.
- Generation latency.

Evaluator ưu tiên:

- Critical error detection.
- False acceptance.
- False rejection.
- Human agreement.
- Evidence verification.
- Evaluation consistency.
- Evaluation latency.

Không mặc định model Generator tốt cũng là Evaluator tốt nhất.

---

# PHẦN 34. EVALUATION METRICS

## Generator metrics

- Schema validity.
- Correct answer accuracy.
- Groundedness.
- Source citation validity.
- Distractor validity.
- Question clarity.
- Semantic duplicate rate.
- Knowledge coverage.
- CLO alignment.
- Bloom alignment.
- Language compliance.
- Valid question yield.

## Evaluator metrics

- True positive.
- True negative.
- False positive.
- False negative.
- Precision.
- Recall.
- F1-score.
- Specificity.
- False acceptance rate.
- False rejection rate.
- Critical error recall.
- Per-criterion performance.
- AI-Human agreement.
- Cohen's Kappa.
- Evaluation consistency.

Phải định nghĩa positive class rõ ràng.

Ví dụ:

Positive = câu hỏi có lỗi cần phát hiện.

Theo định nghĩa này:

- TP: câu lỗi được phát hiện.
- FN: câu lỗi bị bỏ sót.
- FP: câu tốt bị đánh dấu lỗi.
- TN: câu tốt được xác nhận đúng.

False Acceptance Rate = FN / (TP + FN).

False Rejection Rate = FP / (FP + TN).

Không nhầm False Acceptance Rate với tỷ lệ câu sai trong toàn bộ số câu đã được chấp nhận.

Báo cáo thêm Accepted-set Error Rate để phản ánh rủi ro của ngân hàng câu hỏi.

## Workflow metrics

- Human approval rate.
- Human rejection rate.
- Human modification rate.
- Refinement success rate.
- Reviewer handling time.
- Review time reduction.
- End-to-end completion rate.
- Completed questions per hour.

## Performance metrics

- Parsing latency.
- OCR latency.
- Embedding latency.
- Retrieval latency.
- Reranking latency.
- Time to first token.
- Tokens per second.
- Generation latency.
- Evaluation latency.
- Model loading latency.
- Total pipeline latency.
- Peak RAM.
- Peak VRAM.
- CPU utilization.
- GPU utilization.
- OOM count.
- Error rate.
- p50/p95 latency.
- Cold/warm start differences.

## Research validity

Báo cáo:

- Sample size.
- Denominator.
- Confidence interval.
- Selection bias.
- Annotation disagreement.
- Dataset limitations.
- Domain limitations.
- Model limitations.
- Threats to internal validity.
- Threats to external validity.

Không tính hoặc tuyên bố empirical item difficulty, distractor efficiency, discrimination index, Cronbach's Alpha hoặc IRT nếu không có dữ liệu làm bài phù hợp.

---

# PHẦN 35. ACCEPTANCE CRITERIA

Mục tiêu khởi điểm:

- Correct Answer Accuracy ≥ 98%.
- Source Groundedness ≥ 98%.
- Answer Uniqueness ≥ 98%.
- Distractor Validity ≥ 95%.
- Critical Error Detection Recall ≥ 95%.
- False Acceptance Rate ≤ 2%.
- False Rejection Rate ≤ 10%.
- Semantic Duplicate Rate ≤ 2%.
- CLO Alignment ≥ 90%.
- Bloom Alignment ≥ 85%.
- Blueprint Compliance ≥ 95% trong phạm vi khả thi.
- AI-Human Cohen's Kappa ≥ 0.80.
- Evidence Resolution ≥ 99%.
- Language Compliance = 100% đối với câu được chấp nhận.
- Schema Compliance = 100% đối với câu được chấp nhận.
- Approval Workflow Compliance = 100% trong bộ test.
- Unauthorized Cross-subject Access = 0 trong bộ test.
- Critical Security Failure = 0 trong bộ test.
- Out-of-memory = 0 trong benchmark mục tiêu.
- Versioning Integrity = 100% trong bộ test.

Đây là mục tiêu nghiệm thu, không phải kết quả đã đạt.

Mỗi metric phải có:

- Definition.
- Formula.
- Dataset.
- Measurement method.
- Baseline result.
- Target.
- Actual result.
- Confidence interval khi phù hợp.
- Pass/Fail/Not measured.
- Evidence.

Nếu không đạt mục tiêu:

1. Phân tích nguyên nhân.
2. Đề xuất cải tiến.
3. Thực hiện cải tiến trong phạm vi cho phép.
4. Chạy lại regression tests.
5. Đánh giá trên calibration set.
6. Bảo toàn held-out test set.

Không sửa báo cáo hoặc hạ tiêu chí để biến FAIL thành PASS.

---

# PHẦN 36. TESTING STRATEGY

Triển khai:

- Unit tests.
- Integration tests.
- API contract tests.
- Database constraint tests.
- Migration tests.
- State machine tests.
- Permission tests.
- Security tests.
- Parser regression tests.
- Retrieval tests.
- Generator tests.
- Evaluator tests.
- Rubric tests.
- Golden dataset evaluation.
- Frontend component tests.
- E2E tests.
- Export tests.
- Load tests.
- Resource exhaustion tests.
- Recovery tests.

Các case bắt buộc:

- Tài liệu rỗng.
- Tài liệu thiếu kiến thức.
- Tài liệu mâu thuẫn.
- Tài liệu bị sửa sau indexing.
- Prompt injection trong tài liệu.
- PDF scan.
- PDF nhiều cột.
- DOCX chứa OMML.
- Markdown chứa công thức.
- TXT non-UTF-8.
- Câu hỏi sai đáp án.
- Câu hỏi nhiều đáp án đúng.
- Câu hỏi trùng.
- False evidence.
- Evidence ID không hợp lệ.
- Evaluator output không hợp lệ.
- LLM timeout.
- GPU OOM.
- Database unavailable.
- Worker restart.
- Duplicate job.
- Cancelled job.
- Concurrent human review.
- Review outdated version.
- Unauthorized cross-subject access.
- Attempt to bypass AI review.
- Attempt to bypass Human Review.
- Attempt to assemble exam from DRAFT.
- Exam export answer mapping.
- Source revocation.
- Approved question revision.

Mỗi test case phải có:

- Test ID.
- Requirement ID.
- Business Rule ID.
- Preconditions.
- Input.
- Execution steps.
- Expected result.
- Actual result.
- Status.
- Evidence.
- Source code location.

Không dùng mock test để tuyên bố integration thật đã hoạt động.

---

# PHẦN 37. CẤU TRÚC TÀI LIỆU ĐẦU RA BẮT BUỘC

Tạo thư mục:

```text
docs/v3/
    00-project/
    01-business/
    02-research/
    03-architecture/
    04-database/
    05-api/
    06-document-ai/
    07-rag/
    08-generation/
    09-evaluation/
    10-human-review/
    11-exam/
    12-security/
    13-testing/
    14-benchmark/
    15-deployment/
    16-migration/
    17-adr/
    18-diagrams/
    19-thesis/
    20-releases/
```

## 37.1. Project Documents

- `PROJECT_SCOPE.md`
- `PROJECT_OBJECTIVES.md`
- `AS_IS_TO_BE_COMPARISON.md`
- `IMPLEMENTATION_STATUS.md`
- `REQUIREMENTS_TRACEABILITY_MATRIX.csv`
- `PROJECT_DECISIONS.md`
- `OPEN_ISSUES.md`

## 37.2. Business Documents

- `BUSINESS_REQUIREMENTS_SPECIFICATION.md`
- `SOFTWARE_REQUIREMENTS_SPECIFICATION.md`
- `ACTOR_PERMISSION_MATRIX.md`
- `USE_CASE_CATALOG.md`
- `BUSINESS_RULE_CATALOG.md`
- `QUESTION_LIFECYCLE_SPECIFICATION.md`
- `EXCEPTION_FLOW_CATALOG.md`
- `FUNCTIONAL_ACCEPTANCE_CRITERIA.md`

## 37.3. Research Documents

- `LITERATURE_REVIEW.md`
- `RELATED_WORKS_COMPARISON.md`
- `RESEARCH_GAP.md`
- `RESEARCH_QUESTIONS.md`
- `RESEARCH_METHODOLOGY.md`
- `THEORETICAL_FOUNDATION.md`
- `ACADEMIC_SOURCE_REGISTER.csv`
- `ACADEMIC_EVIDENCE_TRACEABILITY.csv`
- `SOURCE_VERIFICATION_REPORT.md`
- `REFERENCES.bib`
- `REFERENCES_APA7.md`

## 37.4. Architecture Documents

- `SOFTWARE_ARCHITECTURE_DOCUMENT.md`
- `SYSTEM_DESIGN_DOCUMENT.md`
- `COMPONENT_DESIGN.md`
- `TECHNOLOGY_STACK.md`
- `TECHNOLOGY_SELECTION_RATIONALE.md`
- `DESIGN_PATTERN_RATIONALE.md`
- `ALGORITHM_SELECTION_RATIONALE.md`
- `AI_ARCHITECTURE.md`
- `RESOURCE_MANAGEMENT_DESIGN.md`
- `DEPLOYMENT_ARCHITECTURE.md`

## 37.5. Database Documents

- `DATABASE_DESIGN.md`
- `CONCEPTUAL_DATA_MODEL.md`
- `LOGICAL_DATA_MODEL.md`
- `PHYSICAL_DATA_MODEL.md`
- `DATA_DICTIONARY.csv`
- `DATABASE_SCHEMA.sql`
- `INDEX_DESIGN.md`
- `TRANSACTION_BOUNDARIES.md`
- `DATA_RETENTION_POLICY.md`
- `DATABASE_MIGRATION_PLAN.md`

## 37.6. API Documents

- `API_CONTRACT.md`
- `openapi.yaml`
- `API_ERROR_CATALOG.md`
- `API_PERMISSION_MATRIX.csv`
- `API_EXAMPLES.json`

## 37.7. Document AI Documents

- `DOCUMENT_INTELLIGENCE_SPECIFICATION.md`
- `DOCUMENT_FORMAT_SUPPORT_MATRIX.md`
- `CANONICAL_DOCUMENT_SCHEMA.json`
- `PARSER_COMPARISON.md`
- `OCR_ENGINE_SELECTION.md`
- `SOURCE_PROVENANCE_DESIGN.md`
- `DOCUMENT_PROCESSING_LIMITATIONS.md`

## 37.8. RAG Documents

- `RAG_TECHNICAL_SPECIFICATION.md`
- `KNOWLEDGE_EXTRACTION_SPECIFICATION.md`
- `CHUNKING_STRATEGY.md`
- `EMBEDDING_MODEL_SELECTION.md`
- `BM25_IMPLEMENTATION.md`
- `RERANKER_SELECTION.md`
- `RRF_ALGORITHM.md`
- `CORRECTIVE_RETRIEVAL.md`
- `RAG_EVALUATION_REPORT.md`

## 37.9. Generation Documents

- `QUESTION_GENERATION_SPECIFICATION.md`
- `QUESTION_TYPE_TAXONOMY.md`
- `QUESTION_TYPE_ACADEMIC_FOUNDATION.md`
- `QUESTION_TYPE_RESPONSE_SCHEMAS.json`
- `QUESTION_TYPE_VALIDATION_RULES.md`
- `QUESTION_TYPE_EXPORT_MATRIX.csv`
- `BLOOM_TAXONOMY_SPECIFICATION.md`
- `BLOOM_CLASSIFICATION_RUBRIC.md`
- `DIFFICULTY_CLASSIFICATION_RUBRIC.md`
- `CLO_ALIGNMENT_SPECIFICATION.md`
- `QUESTION_BLUEPRINT_ALGORITHM.md`
- `DISTRACTOR_GENERATION_METHODS.md`
- `GENERATOR_MODEL_SELECTION.md`
- `GENERATOR_PROMPT_SPECIFICATION.md`

## 37.10. Evaluation Documents

Đây là nhóm tài liệu quan trọng nhất.

- `QQAF_THEORETICAL_FOUNDATION.md`
- `QQAF_COMPLETE_71_CRITERIA.md`
- `QQAF_CRITERIA_CATALOG.json`
- `QQAF_CRITERIA_SOURCE_MAPPING.csv`
- `QQAF_QUESTION_TYPE_APPLICABILITY.csv`
- `QQAF_TYPE_SPECIFIC_CRITERIA.md`
- `QQAF_SCORING_ANCHORS.md`
- `QQAF_SEVERITY_POLICY.md`
- `QQAF_HARD_QUALITY_GATE.md`
- `QQAF_WEIGHTED_SCORING_POLICY.md`
- `QQAF_THRESHOLD_CALIBRATION.md`
- `QQAF_VALID_AND_INVALID_EXAMPLES.md`
- `QQAF_EXPERT_VALIDATION_PROTOCOL.md`
- `EVALUATOR_MODEL_SELECTION.md`
- `EVALUATOR_PROMPT_SPECIFICATION.md`
- `BLIND_SOLVER_SPECIFICATION.md`
- `EVIDENCE_VERIFICATION_SPECIFICATION.md`
- `CORRECTIVE_REFINEMENT_SPECIFICATION.md`
- `EVALUATOR_LIMITATIONS.md`
- `AI_EVALUATION_REPORT_SCHEMA.json`

QQAF_COMPLETE_71_CRITERIA.md phải chứa đầy đủ từng tiêu chí, không chỉ liệt kê ID và tên.

## 37.11. Human Review Documents

- `HUMAN_REVIEW_SPECIFICATION.md`
- `LECTURER_REVIEW_CHECKLIST.md`
- `REVIEW_PERMISSION_POLICY.md`
- `QUESTION_VERSIONING_SPECIFICATION.md`
- `QUESTION_BANK_ELIGIBILITY_RULES.md`
- `REVIEW_CONCURRENCY_CONTROL.md`
- `QUESTION_REVISION_POLICY.md`

## 37.12. Exam Documents

- `EXAM_BLUEPRINT_SPECIFICATION.md`
- `EXAM_ASSEMBLY_ALGORITHM.md`
- `EXAM_VERSIONING_SPECIFICATION.md`
- `EXAM_EXPORT_SPECIFICATION.md`
- `EXAM_FORMAT_COMPATIBILITY.md`
- `MOODLE_INTEGRATION_SCOPE.md`

## 37.13. Security Documents

- `SECURITY_ARCHITECTURE.md`
- `THREAT_MODEL.md`
- `OWASP_CONTROL_MAPPING.md`
- `PROMPT_INJECTION_DEFENSE.md`
- `DOCUMENT_SECURITY.md`
- `SECURITY_TEST_REPORT.md`
- `SECURITY_RISK_REGISTER.md`

## 37.14. Testing Documents

- `TEST_STRATEGY.md`
- `TEST_CASE_CATALOG.csv`
- `TEST_EXECUTION_REPORT.md`
- `REGRESSION_TEST_REPORT.md`
- `E2E_TEST_REPORT.md`
- `REQUIREMENT_TEST_MAPPING.csv`

## 37.15. Benchmark Documents

- `EXPERIMENTAL_DESIGN.md`
- `MODEL_COMPARISON.md`
- `GENERATOR_BENCHMARK.md`
- `EVALUATOR_BENCHMARK.md`
- `RAG_ABLATION_STUDY.md`
- `END_TO_END_BENCHMARK.md`
- `HARDWARE_BENCHMARK.md`
- `RESOURCE_UTILIZATION.csv`
- `CONFUSION_MATRIX.csv`
- `METRIC_DEFINITIONS.md`
- `RAW_EXPERIMENT_RESULTS.jsonl`
- `STATISTICAL_ANALYSIS.md`
- `GOLD_DATASET_SPECIFICATION.md`
- `GOLD_DATASET_ANNOTATION_TEMPLATE.csv`
- `THREATS_TO_VALIDITY.md`

Xuất scripts tái lập thực nghiệm.

Không chỉ lưu biểu đồ mà thiếu raw data.

## 37.16. Deployment Documents

- `DEMO_DEPLOYMENT_GUIDE.md`
- `PRODUCTION_DEPLOYMENT_GUIDE.md`
- `HARDWARE_RECOMMENDATION.md`
- `MODEL_RESOURCE_CALCULATION.md`
- `CONFIGURATION_REFERENCE.md`
- `BACKUP_RESTORE_GUIDE.md`
- `OPERATIONS_RUNBOOK.md`

## 37.17. Migration Documents

- `MIGRATION_MASTER_PLAN.md`
- `DATA_MIGRATION_MAPPING.csv`
- `MIGRATION_VALIDATION_REPORT.md`
- `ROLLBACK_PLAN.md`
- `DEPRECATED_COMPONENTS.md`

## 37.18. ADR Documents

Mỗi ADR là một file riêng.

Thêm:

- `ADR_INDEX.md`
- `DECISION_COMPARISON_MATRICES.md`

## 37.19. Diagrams

```text
18-diagrams/
    mermaid/
    plantuml/
    svg/
    png/
    DIAGRAM_INDEX.md
```

Render sơ đồ thực tế.

Kiểm tra chữ bị cắt, đường nối, legend, kích thước và khả năng đọc khi đưa vào báo cáo.

---

# PHẦN 38. THESIS-READY DOCUMENTATION

Tạo thư mục `docs/v3/19-thesis/`.

Đây là bộ dữ liệu giúp chủ dự án viết báo cáo nghiên cứu khoa học hoặc luận văn.

Nội dung viết bằng tiếng Việt học thuật, giữ thuật ngữ tiếng Anh khi phù hợp.

## Chương 1 — Tổng quan đề tài

- Bối cảnh.
- Đặt vấn đề.
- Mục tiêu nghiên cứu.
- Phạm vi.
- Đối tượng.
- Phương pháp.
- Đóng góp kỹ thuật dự kiến.

## Chương 2 — Cơ sở lý thuyết

- Large Language Model.
- Local LLM.
- Quantization.
- RAG.
- Embedding.
- BM25.
- RRF.
- HNSW.
- Cross-encoder Reranking.
- Document Intelligence.
- OCR.
- Question Generation.
- Distractor Generation.
- Revised Bloom's Taxonomy.
- Constructive Alignment.
- Evidence-Centered Design.
- Educational Assessment.
- Item-writing Guidelines.
- Question Type Taxonomy.
- LLM-as-a-Judge.
- Human-in-the-loop.
- Constraint Programming.
- Question Quality Evaluation.

Mỗi nội dung phải có:

- Định nghĩa.
- Nguyên lý hoạt động.
- Công thức nếu có.
- Ưu điểm.
- Hạn chế.
- Lý do áp dụng.
- Nguồn tham khảo chính thống.
- Liên hệ cụ thể với QBankCTU.

## Chương 3 — Phân tích và thiết kế

- Yêu cầu nghiệp vụ.
- Actors.
- Use case.
- Business rules.
- Kiến trúc hệ thống.
- Technology stack.
- Database.
- AI pipeline.
- Generator.
- Evaluator.
- QQAF.
- State machine.
- Human Review.
- Exam Assembly.
- Security.

## Chương 4 — Cài đặt và triển khai

- Môi trường phát triển.
- Cấu hình Demo.
- Cấu hình Production đề xuất.
- Công nghệ thực tế đã triển khai.
- Model thực tế.
- Các thuật toán.
- Giao diện.
- Quy trình xử lý.
- Kết quả triển khai.

## Chương 5 — Thực nghiệm và đánh giá

- Research questions.
- Dataset.
- Experimental setup.
- Baselines.
- Model comparison.
- Ablation study.
- Quality evaluation.
- Human evaluation.
- Runtime benchmark.
- Resource utilization.
- Statistical analysis.
- Error analysis.
- Threats to validity.

## Chương 6 — Kết luận và hướng phát triển

- Kết quả thực tế đạt được.
- Hạn chế thực tế.
- Những phần chưa triển khai.
- Những phần chưa xác minh.
- Future work.

## File xuất bắt buộc

- `CHAPTER_01_INTRODUCTION.md`
- `CHAPTER_02_THEORETICAL_FOUNDATION.md`
- `CHAPTER_03_ANALYSIS_AND_DESIGN.md`
- `CHAPTER_04_IMPLEMENTATION.md`
- `CHAPTER_05_EXPERIMENTAL_EVALUATION.md`
- `CHAPTER_06_CONCLUSION.md`
- `THESIS_FIGURES_INDEX.md`
- `THESIS_TABLES_INDEX.md`
- `THESIS_ABBREVIATIONS.md`
- `THESIS_GLOSSARY.md`
- `TECHNICAL_CONTRIBUTIONS.md`
- `RESEARCH_LIMITATIONS.md`
- `DEFENSE_QUESTIONS_AND_ANSWERS.md`
- `MASTER_TECHNICAL_REPORT.md`

Các chương là dữ liệu kỹ thuật phục vụ chủ dự án biên soạn báo cáo, không tự nhận là báo cáo đã được trường phê duyệt.

## Technical Contribution Specification

Với mỗi đóng góp:

- Problem.
- Existing baseline.
- Proposed improvement.
- Technical mechanism.
- Academic foundation.
- Implementation.
- Experiment.
- Actual result.
- Limitation.

Không tuyên bố tính mới khoa học nếu chưa đối chiếu đầy đủ related work.

Phân biệt:

- Engineering contribution.
- Application contribution.
- Research hypothesis.
- Experimentally demonstrated improvement.
- Scientific novelty.

---

# PHẦN 39. IMPLEMENTATION ROADMAP

Thực hiện theo các phase.

## Phase 0 — Baseline and Safety

- Snapshot repository.
- Kiểm tra git status.
- Bảo toàn thay đổi của chủ dự án.
- Backup dữ liệu.
- Xác minh audit.
- Khôi phục regression tests.
- Sửa lỗi bảo mật nghiêm trọng.
- Sửa workflow runtime crashes.
- Sửa CI.

## Phase 1 — Research and Specification

- Literature review.
- Source verification.
- Question taxonomy.
- QQAF criteria.
- Business rules.
- SRS.
- Architecture.
- ADR.
- Acceptance criteria.

## Phase 2 — Data Architecture

- PostgreSQL schema.
- pgvector.
- Migration.
- Object storage.
- Persistent jobs.
- Transaction boundaries.

## Phase 3 — Document Intelligence

- Canonical representation.
- Parser.
- OCR.
- Source spans.
- Document versioning.

## Phase 4 — Knowledge Intelligence

- Knowledge extraction.
- Knowledge mapping.
- CLO alignment.

## Phase 5 — Advanced RAG

- Chunking.
- Dense retrieval.
- BM25.
- RRF.
- Reranking.
- Corrective retrieval.

## Phase 6 — Question Blueprint and Generator

- CP-SAT.
- Type-specific schemas.
- Generator prompts.
- Evidence-first generation.
- Deterministic validation.

## Phase 7 — Independent Evaluator

- Model B.
- Blind Solver.
- Evidence verification.
- QQAF.
- Quality Gate.
- Refinement.

## Phase 8 — Human Review and Question Bank

- Review interface.
- Permissions.
- State machine.
- Versioning.
- COMPLETE eligibility.

## Phase 9 — Exam Assembly

- Blueprint.
- Question selection.
- Exam snapshot.
- Variants.
- Export.

## Phase 10 — Experiment and Optimization

- Gold dataset.
- Benchmark.
- Ablation.
- Model comparison.
- Calibration.
- Resource profiling.

## Phase 11 — Final Validation

- Integration.
- Regression.
- Security.
- E2E.
- Migration verification.
- Documentation consistency.

## Phase 12 — Final Report

- Architecture actual state.
- Technology stack actual state.
- Research documentation.
- Benchmark results.
- Thesis-ready documents.
- Final release notes.

Mỗi phase phải có:

- Objective.
- Scope.
- Implementation tasks.
- Dependencies.
- Acceptance criteria.
- Test results.
- Documentation outputs.
- Git changes.
- Risks.
- Completion status.

Không đánh dấu phase COMPLETE nếu chỉ tạo tài liệu nhưng chưa thực hiện yêu cầu code.

---

# PHẦN 40. QUY TẮC LÀM VIỆC CỦA AGENT

1. Không sửa tùy tiện toàn bộ repository trong một lượt.
2. Phân chia công việc thành phase có thể kiểm thử.
3. Không xóa dữ liệu thật.
4. Không ghi đè thay đổi chưa commit của chủ dự án.
5. Không chạy migration phá hủy dữ liệu nếu chưa được phép.
6. Không tự động triển khai production.
7. Không tự mua dịch vụ hoặc gọi API trả phí.
8. Không gửi dữ liệu nhạy cảm ra bên ngoài.
9. Không hardcode kiến thức chuyên ngành.
10. Không hardcode nội dung câu hỏi.
11. Không hardcode đáp án đúng.
12. Không fake inference.
13. Không fake AI evaluation.
14. Không fake progress.
15. Không fake benchmark.
16. Không fake citation.
17. Không fake test result.
18. Không tự tạo dữ liệu đánh giá giảng viên.
19. Không bỏ qua kiểm định để đạt tốc độ.
20. Không bỏ qua business rule để code dễ triển khai.
21. Không thay đổi phạm vi nghiệp vụ cốt lõi.
22. Không tạo công nghệ không cần thiết.
23. Không tuyên bố production-ready khi chưa có bằng chứng.

Nếu gặp vấn đề kỹ thuật:

- Tự phân tích và chọn giải pháp phù hợp trong phạm vi đã giao.
- Ghi ADR.
- Ghi rõ tác động.
- Chạy kiểm thử.

Chỉ yêu cầu chủ dự án xác nhận khi:

- Thay đổi phạm vi nghiệp vụ quan trọng.
- Cần dữ liệu hoặc tài khoản chưa có.
- Cần chi phí.
- Cần migration có nguy cơ mất dữ liệu.
- Cần phê duyệt quy chế tổ chức.
- Cần chuyên gia đánh giá chuyên môn.

Không dừng toàn bộ công việc vì một nguồn nghiên cứu chưa truy cập được. Đánh dấu blocker và tiếp tục các phần độc lập.

---

# PHẦN 41. QUALITY REVIEW LOOP

Sau mỗi phase:

1. Kiểm tra requirements.
2. Kiểm tra architecture.
3. Kiểm tra business rules.
4. Kiểm tra source code.
5. Kiểm tra database.
6. Kiểm tra security.
7. Chạy test.
8. Kiểm tra tài liệu.
9. Phân tích lỗi.
10. Sửa lỗi trong phạm vi cho phép.
11. Chạy regression test.

Sử dụng thang maturity 0–10.

Điểm 10 chỉ được sử dụng khi toàn bộ tiêu chí đã định nghĩa được đáp ứng và có bằng chứng phù hợp.

Không tự ép scorecard đạt 10/10 bằng cách:

- Giảm tiêu chuẩn.
- Bỏ tiêu chí.
- Bịa test.
- Thay đổi dataset.
- Giả lập benchmark.
- Tuyên bố đã thực hiện kiểm duyệt chuyên gia.

Nếu không đạt, báo cáo điểm thực tế và phần còn thiếu.

---

# PHẦN 42. FINAL SYSTEM AUDIT

Sau khi hoàn thành các phase khả thi, thực hiện lại audit toàn bộ hệ thống theo cùng phương pháp AS-IS.

Xuất:

- `V3_EXECUTIVE_SUMMARY.md`
- `V3_TECHNOLOGY_INVENTORY.json`
- `V3_AI_PIPELINE_TRACE.json`
- `V3_DATABASE_SCHEMA.md`
- `V3_BUSINESS_RULE_CATALOG.md`
- `V3_SYSTEM_SCORECARD.md`
- `V3_SECURITY_AUDIT.md`
- `V3_TEST_EXECUTION_REPORT.md`
- `V3_PERFORMANCE_BENCHMARK.md`
- `V3_QUESTION_QUALITY_REPORT.md`
- `V3_RESEARCH_SOURCE_AUDIT.md`
- `V3_MASTER_SYSTEM_REPORT.md`

So sánh:

- AS-IS architecture.
- TO-BE architecture.
- Actual implemented architecture.
- Baseline performance.
- V3 performance.
- Baseline quality.
- V3 quality.
- Remaining gaps.

Không đánh đồng TO-BE design với actual implementation.

---

# PHẦN 43. DEFINITION OF DONE

Một tính năng được xem là hoàn thành khi:

- Có requirement.
- Có business rule.
- Có thiết kế.
- Có implementation.
- Có validation.
- Có permission.
- Có error handling.
- Có test.
- Có tài liệu.
- Có traceability.
- Có kết quả kiểm chứng.

Một thành phần AI được xem là hoàn thành khi:

- Model được xác minh.
- Prompt có version.
- Structured output được kiểm tra.
- Input/output có thể truy vết.
- Có error handling.
- Có benchmark.
- Có failure cases.
- Có giới hạn được mô tả.
- Không fake dữ liệu.

Một tiêu chí QQAF được xem là hoàn thành khi:

- Có định nghĩa rõ ràng.
- Có applicability rule.
- Có scoring anchor.
- Có nguồn hoặc lý do project-specific.
- Có severity.
- Có implementation.
- Có valid/invalid examples.
- Có test.
- Có kết quả đánh giá nếu khả dụng.

---

# PHẦN 44. FINAL DELIVERABLE

Tạo một tài liệu tổng hợp:

`docs/v3/19-thesis/MASTER_TECHNICAL_REPORT.md`

Tài liệu phải có đủ nội dung để một người không truy cập repository vẫn hiểu được:

1. QBankCTU giải quyết vấn đề gì.
2. Nghiệp vụ hoạt động như thế nào.
3. Kiến trúc phần mềm được thiết kế ra sao.
4. AI pipeline hoạt động như thế nào.
5. Tại sao chọn hai LLM.
6. Tại sao chọn model Generator.
7. Tại sao chọn model Evaluator.
8. Tại sao chọn RAG architecture.
9. Tại sao chọn parser, embedding và reranker.
10. Tại sao chọn database.
11. Tại sao chọn các loại câu hỏi.
12. Cơ sở khoa học của Bloom.
13. Cơ sở khoa học của CLO Alignment.
14. Cơ sở xây dựng độ khó dự kiến.
15. Cơ sở của từng tiêu chí đánh giá chất lượng.
16. Cách hoạt động của Quality Gate.
17. Lý do sử dụng Human Review.
18. Cách quản lý version.
19. Cách lập đề thi.
20. Cách đảm bảo bảo mật.
21. Cách triển khai trên máy Demo.
22. Cấu hình Production được đề xuất.
23. Các kết quả thực nghiệm.
24. Các bảng số liệu.
25. Các sơ đồ.
26. Các giới hạn.
27. Nguồn tham khảo.

Tài liệu không được chỉ dẫn chiếu tới file khác mà bỏ thiếu nội dung cốt lõi.

Xuất thêm:

- `DOCUMENTATION_INDEX.md`
- `IMPLEMENTATION_TRACEABILITY.csv`
- `THESIS_READY_EXPORT.zip`

File ZIP chỉ chứa tài liệu đã loại bỏ thông tin nhạy cảm, sơ đồ, benchmark phù hợp và dữ liệu mẫu được phép chia sẻ.

Không đóng gói `.env`, credentials, API key, tài liệu học liệu mật hoặc ngân hàng đề thi thật.

---

# PHẦN 45. YÊU CẦU KHI BẮT ĐẦU

Bắt đầu bằng:

1. Kiểm tra repository.
2. Đọc toàn bộ audit.
3. Xác minh phần cứng.
4. Tạo implementation plan.
5. Tạo phase tracking.
6. Tạo tài liệu quyết định baseline.
7. Tạo research source register.
8. Tạo requirements traceability.
9. Bắt đầu Phase 0.
10. Tiếp tục Phase 1 và các phase còn lại theo dependency.

Không chỉ trả lời bằng kế hoạch rồi kết thúc.

Thực hiện các tác vụ implementation khả thi trong môi trường hiện tại.

Duy trì `IMPLEMENTATION_STATUS.md` để có thể tiếp tục chính xác nếu giới hạn context hoặc phiên thực thi.

Mỗi lần tiếp tục phải đọc file trạng thái, xác minh công việc thực tế và không thực hiện lại tác vụ đã hoàn thành nếu không cần.

Mục tiêu cuối cùng là QBankCTU V3 có nghiệp vụ chặt chẽ, kiến trúc đúng đắn, AI có thể kiểm chứng, câu hỏi phù hợp giảng dạy và thi cử, cùng bộ tài liệu kỹ thuật và học thuật đủ để bảo vệ các quyết định thiết kế trước hội đồng.

Bắt đầu thực hiện ngay.