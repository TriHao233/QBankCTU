# RESOURCE MANAGEMENT DESIGN · V3.1

[05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](../review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thiết kế Quản trị Tài nguyên (6GB VRAM / 16GB RAM)

## 1. Phần cứng Mục tiêu Đã Xác minh
- **CPU:** Intel Core i7-12700H (14 nhân / 20 luồng)
- **GPU:** NVIDIA GeForce RTX 3060 Laptop GPU — **6,144 MiB VRAM** (Driver 610.47, CUDA 12.4)
- **RAM:** 15.80 GiB khả dụng | **Ổ cứng trống:** `C: 36.6 GB`, `D: 35.66 GB`

## 2. Phân bổ Ngân sách Tài nguyên
| Thành phần | Thiết bị chạy | Ngân sách RAM/VRAM | Cơ chế kiểm soát thực thi |
|---|---|---|---|
| `BAAI/bge-m3` Embeddings | **CPU** (`EMBEDDING_DEVICE=cpu`) | ~304 MB Python RAM / **0 MB VRAM** (đã đo thật) | Không tranh chấp VRAM với LLM |
| Okapi BM25 + Reranker | **CPU** (`RERANKER_DEVICE=cpu`) | < 200 MB RAM / **0 MB VRAM** | Lexical fallback minh bạch khi chưa tải trọng số neural |
| Generator Model A (`Qwen3.5-4B` Q4_K_M) | **GPU Stage A** | ~3.0–3.5 GB VRAM (num_ctx=4096) | `SequentialStageGPUScheduler` giải phóng bằng `keep_alive=0` |
| Evaluator Model B (`Gemma-3-4B-IT` Q4_K_M) | **GPU Stage B** | ~3.0–3.5 GB VRAM (num_ctx=4096) | Chỉ nạp sau khi Model A nhả sạch VRAM |
| Playwright PDF Export | CPU | Giới hạn đồng thời 2 tiến trình | `asyncio.Semaphore(2)` + timeout 60s (`pdf_service.py`) |
| PostgreSQL 17 + Nginx + FastAPI | CPU / System RAM | ~1.5–2.5 GB RAM | Chạy nội bộ qua `127.0.0.1` trong `docker-compose.yml` |
