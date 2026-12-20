# 05 SYSTEM ARCHITECTURE AND DIAGRAMS

V3.1 · 2026-12-19T05:52:47.022543+00:00 · HEAD c79d946702f215bc59c95b69a2ff0ae76d33d8bf · dirty=True

Diff theo dõi 43dde440532df5212ea9e01a0e2d7e809ddc3cbaf8eda4bc1e68ffc4f8ce1bd2 · nguồn gồm file mới 60303e3fa2d0efe3e2e4bd0e6bf9105bcfe459daedeeb4a6501944a832bb2624

Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM · PostgreSQL 17 · QQAF 86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

Worker nhận job qua FOR UPDATE SKIP LOCKED. Hạn thuê theo đồng hồ PostgreSQL, mỗi lần nhận tăng fencing_token. Khi renewal thất bại, hủy hoặc mất quyền ghi, giao dịch hiệu ứng phải dừng. Không giữ giao dịch nghiệp vụ khi chờ suy luận. Các ca QF kiểm tra reclaim, hủy, thu hồi tài liệu, crash sau commit, tranh chấp, heartbeat và phát lại sự kiện. Kiểm tra trước commit không thay cho HA hay mô phỏng mất điện toàn máy.

## architecture


~~~~mermaid
flowchart LR
  UI[React + Vite] --> N[Nginx localhost 8080]
  UI -->|PKCE| ID[OIDC localhost 8085]
  N -->|REST + SSE| A[FastAPI]
  A --> ID
  A --> PG[(PostgreSQL 17 + pgvector)]
  A --> CAS[(SHA-256 volume)]
  W[Worker] -->|lease + fence| PG
  W --> CAS
  W --> DOC[Docling CPU + Tesseract]
  W --> CPU[BGE-M3 + reranker]
  W --> GPU[Ollama Qwen / Gemma sequential]
~~~~



## jobs


~~~~mermaid
stateDiagram-v2
  [*] --> QUEUED
  QUEUED --> RUNNING
  RUNNING --> RETRYING
  RETRYING --> RUNNING
  RETRYING --> CANCELLED
  RUNNING --> RUNNING: expired lease, new fence
  RUNNING --> DEAD_LETTER
  RUNNING --> COMPLETED
  RUNNING --> FAILED
  RUNNING --> CANCEL_REQUESTED
  CANCEL_REQUESTED --> CANCELLED
  QUEUED --> CANCELLED
~~~~



## evaluation


~~~~mermaid
sequenceDiagram
  participant U as Teacher
  participant A as API
  participant P as PG
  participant W as Worker
  participant L as Ollama
  U->>A: POST generation-jobs
  A->>P: scope, plan and job
  A-->>U: 202 + status_url + events_url
  W->>P: lease, token
  W->>L: evidence, Qwen
  W->>P: DRAFT v1
  W->>L: independent context, no answer key
  W->>P: persist blind attempt
  W->>L: atomic claims, then grouped rubric
  W->>P: 71 rows, decision, gate
  U->>A: GET SSE + Last-Event-ID
  A-->>U: ordered events
~~~~



## lifecycle


~~~~mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> AI_EVALUATING
  AI_EVALUATING --> AI_FAILED
  AI_EVALUATING --> AI_VERIFIED
  AI_EVALUATING --> DRAFT
  AI_EVALUATING --> NEEDS_REVISION
  NEEDS_REVISION --> DRAFT
  AI_FAILED --> DRAFT
  AI_VERIFIED --> HUMAN_REVIEWING
  HUMAN_REVIEWING --> AI_VERIFIED
  HUMAN_REVIEWING --> COMPLETE
  HUMAN_REVIEWING --> NEEDS_REVISION
  HUMAN_REVIEWING --> REJECTED
  COMPLETE --> ARCHIVED
  REJECTED --> ARCHIVED
~~~~
