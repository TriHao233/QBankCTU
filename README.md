# QBankCTU V3.1 — Hệ thống Web Quản lý Ngân hàng Câu hỏi tích hợp Dual-LLM, Hierarchical Hybrid RAG & QQAF

> Đề tài NCKH cấp cơ sở, Trường Công nghệ Thông tin & Truyền thông (CICT) — Đại học Cần Thơ (CTU)
>
> Thời gian thực hiện: 03/2026 – 08/2026
>
> Chủ nhiệm đề tài: Trương Trí Hào (B2203553) — GVHD: TS. Phan Phương Lan, KS. Trương Phúc Vĩnh

---

## 1. Kiến trúc và phạm vi nghiệm thu V3.1

[Phiếu nghiệm thu](docs/v3/review-package/01_MASTER_SYSTEM_REPORT.md) ghi kết quả theo từng điều kiện. Docker đã chạy được tại máy demo. Chưa đủ bằng chứng cho toàn bộ quy trình duyệt, sử dụng đề thi thật hoặc triển khai production. Kết quả đánh giá cũ vẫn thuộc phiên bản rubric cũ.

QBankCTU V3 là hệ thống quản lý ngân hàng câu hỏi, sinh câu hỏi bám nguồn tài liệu, kiểm định độc lập bằng Dual-LLM theo khung **QQAF V1.1 (71 tiêu chí)**, kiểm duyệt bắt buộc bởi giảng viên (**Human-in-the-loop**), lập đề thi bằng lập trình ràng buộc **OR-Tools CP-SAT**, và xuất tệp đề thi thực (**PDF**, **DOCX**, **Moodle XML**, **Moodle GIFT**, **Answer Key**) với snapshot bất biến.

### Stack chính thức (Cấu hình demo — RTX 3060 6GB / 16GB RAM)

| Thành phần | Công nghệ chính thức | Ghi chú |
|---|---|---|
| **Frontend** | React 18 + TypeScript 5.8 (`strict`) + Vite 8 + Tailwind CSS 4 + TanStack Query + React Hook Form + Zod | Duy nhất namespace `/api/v3/*` |
| **Backend API** | FastAPI + Pydantic v2 + SQLAlchemy 2 + psycopg 3 + Alembic (`0001`–`0003_qqaf_v11`) | Modular Monolith, Unit of Work |
| **Database & Vector** | PostgreSQL 17 + `pgvector` (HNSW, `1024`-dim `BAAI/bge-m3`) | Nguồn dữ liệu duy nhất (Single Source of Truth) |
| **Persistent Job Queue** | PostgreSQL `FOR UPDATE SKIP LOCKED` + Lease + Heartbeat + Fencing Token + Outbox | Không dùng Redis/Celery trong Demo (`EXP-02`) |
| **Identity Provider** | OIDC Core 1.0 + RFC 7636 PKCE S256 (`QBankCTU-auth`, RS256 JWKS, zero ROPC) | `DEMO_LOCAL_OIDC_ONLY`; Production: Keycloak 26.x / CTU SSO (`EXP-15`) |
| **Document Intelligence** | Multi-format Canonical Parser (PDF/DOCX/MD/TXT) + Docling Serve (`QBankCTU-docling`, CPU) | Bảo toàn `source_spans` + `content_hash` |
| **RAG & Reranking** | Parent-Child Chunking + Okapi BM25 + `pgvector` (`BAAI/bge-m3`) + RRF (`k=60`) + `BAAI/bge-reranker-v2-m3` + CRAG | CPU, giới hạn phạm vi theo học phần và phiên bản |
| **Dual-LLM Serving** | Ollama `0.40.6` (pinned digest): **Model A Generator** `qwen3.5:4b` + **Model B Evaluator/Blind Solver/NLI** `gemma3:4b` | Sequential GPU scheduling (`OLLAMA_MAX_LOADED_MODELS=1`) |
| **Blueprint & Exam** | Google OR-Tools CP-SAT + ReportLab PDF + `python-docx` DOCX + Spec Moodle XML/GIFT | Per-variant immutable snapshots (`101`, `102`) |

---

## 2. Khởi động nhanh bằng Docker Compose

Yêu cầu tiên quyết trên máy host: Docker Desktop (WSL2), NVIDIA Container Toolkit (cho GPU RTX 3060). Không yêu cầu cài đặt Python/Node/PostgreSQL/Ollama trên máy host để chạy ứng dụng.

```powershell
# Kiểm tra cấu hình Compose
.\scripts\qbankctu-stack.ps1 -Action config

# Build & khởi động toàn bộ stack QBankCTU V3 (tự động migrate Alembic & bootstrap model)
docker compose -p qbankctu -f compose.yaml up -d --build

# Kiểm tra trạng thái container, tài nguyên & health endpoints
.\scripts\qbankctu-stack.ps1 -Action status
.\scripts\qbankctu-stack.ps1 -Action health
```

- **Giao diện người dùng (Nginx Gateway):** `http://localhost:8080`
- **Cổng OIDC Local (Demo):** `http://localhost:8085/.well-known/openid-configuration`
- **Sao lưu PostgreSQL an toàn:** `.\scripts\qbankctu-stack.ps1 -Action backup`
- **Dừng hệ thống an toàn (giữ nguyên volumes):** `.\scripts\qbankctu-stack.ps1 -Action down`

---

## 3. Kiểm thử và tái lập thực nghiệm

Kiểm thử ghi dữ liệu cần một DB riêng trống, đã chạy bootstrap và xác nhận tên DB. Không trỏ các biến kết nối test vào dữ liệu demo hoặc dữ liệu dùng chung. Bài kiểm tra trình duyệt yêu cầu DB phục hồi tách biệt. Xem [chi tiết câu lệnh và bằng chứng](docs/v3/review-package/15_SECURITY_TESTING_AND_SCORECARD.md).

```powershell
# Backend unit, semantic entailment (P0-A), real exports (P0-C), QQAF & security tests
cd backend
python -m pytest tests -q --ignore=tests/test_p0b_worker_fencing_faults.py

# Backend real PostgreSQL 17 fencing fault-injection tests (QF-01..QF-08)
$env:TEST_POSTGRES_DSN = "postgresql+psycopg://qbankctu:...@127.0.0.1:5432/qbankctu_fault_test"
python -m pytest tests/test_p0b_worker_fencing_faults.py -q

# Frontend strict TypeScript, ESLint, Vitest & production build
cd ../frontend
npm run lint
npm test
npm run build
```

Các kịch bản benchmark đối chứng (`EXP-01`..`EXP-15`), Playwright Mutation E2E và Locust local contention nằm tại `scripts/benchmarks/`.

---

## 4. Tài liệu chính thức & Danh mục tệp

- **Danh mục tệp duy nhất toàn repository:** [`PROJECT_FILE_MANIFEST.md`](PROJECT_FILE_MANIFEST.md)
- **Chỉ mục tài liệu V3:** [`docs/v3/DOCUMENTATION_INDEX.md`](docs/v3/DOCUMENTATION_INDEX.md)
- **Bộ hồ sơ kiểm toán độc lập (đúng 20 tệp):** [`docs/v3/review-package/`](docs/v3/review-package/01_MASTER_SYSTEM_REPORT.md)
- **Báo cáo dọn dẹp tài nguyên & repository:** [`docs/v3/16-migration/RESOURCE_CLEANUP_REPORT.md`](docs/v3/16-migration/RESOURCE_CLEANUP_REPORT.md)
- **Bằng chứng thực nghiệm thô (`EXP-01`..`EXP-15`):** [`docs/v3/14-benchmark/`](docs/v3/14-benchmark/)
