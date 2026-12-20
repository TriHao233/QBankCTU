# DESIGN PATTERN RATIONALE · V3.1

[05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](../review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Cơ sở Áp dụng các Mẫu Thiết kế (Design Patterns)

1. **Hexagonal Architecture (Ports & Adapters — `backend/core/interfaces.py`):** Cô lập nghiệp vụ khỏi hạ tầng (PostgreSQL/InMemory, Ollama/vLLM, BGE-M3/Hash, Local/S3), cho phép kiểm thử toàn trình nhanh, tất định mà không phụ thuộc dịch vụ ngoài.
2. **Aggregate Root & Immutable Snapshot (`QuestionBankAggregate`, `ExamSnapshotItem`):** Bảo vệ bất biến trạng thái giữa phiên bản đang biên tập và phiên bản đã duyệt; ngăn lịch sử đề thi bị thay đổi bởi các chỉnh sửa câu hỏi về sau.
3. **Discriminated Union (`QuestionV3` với `Field(discriminator="question_type")`):** Thay thế cấu trúc dictionary lỏng lẻo AS-IS bằng 7 lớp Pydantic v2 tường minh, cưỡng chế ràng buộc ngay tại lớp schema.
4. **Transactional Outbox + Fencing Token Lease (`outbox.py`, `pg_queue.py`):** Chống mất sự kiện và chống ghi đè split-brain khi worker gặp sự cố mạng hoặc khởi động lại.
5. **Strategy & Pipeline Pattern (`IndependentEvaluatorPipeline`, `DocumentParser` Registry):** Cho phép mở rộng định dạng học liệu và bộ tiêu chí đánh giá mà không phá vỡ luồng lõi.
