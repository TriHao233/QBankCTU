# SOFTWARE ARCHITECTURE DOCUMENT · V3.1

[05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](../review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Software Architecture Document (SAD)

## 1. Architectural Style & Modular Monolith Boundaries

QBankCTU V3 adopts a **Modular Monolith + Dedicated Persistent AI Workers** architecture grounded in Clean/Hexagonal Architecture boundaries:
- **API & Web Layer (`backend/main.py`, `modules/*/router.py`):** Thin HTTP/SSE boundary performing authentication, RBAC dependency checks, Pydantic v2 validation, and HTTP error mapping.
- **Domain & Application Layer (`modules/*/service.py`, `modules/evaluation/*`, `modules/knowledge/*`, `modules/generation/*`, `modules/questions/state_machine_v3.py`):** Owns **100% of business rules, state transitions, permissions, QQAF scoring decisions, transaction boundaries, job scheduling, and Question Bank eligibility**.
- **Hexagonal Adapter Ports (`backend/core/interfaces.py`):** Decouples AI inference and infrastructure from domain logic via 9 explicit Protocols:
  1. `DocumentParser`
  2. `OCREngine`
  3. `EmbeddingProvider`
  4. `RerankingProvider`
  5. `RetrievalProvider`
  6. `GeneratorProvider`
  7. `EvaluatorProvider`
  8. `ObjectStorageProvider`
  9. `IdentityProvider`
- **Strictly Prohibited LLM Agency (OWASP LLM06):** LLMs never write to databases, mutate lifecycle statuses, grant permissions, self-approve items, select out-of-scope documents, modify rubrics, compute final aggregate scores, or bypass evaluation gates.

## 2. Unified Data & Persistent Job Architecture

- **Primary Source of Truth:** PostgreSQL 17 with `pgvector` HNSW cosine indexing (`pgvector/pgvector:pg17`), versioned additive SQL migrations (`0001–0025` V2 preserved intact + `0026–0029` V3 additive tables for canonical sections/spans, knowledge units, pgvector chunk embeddings, blueprints, QQAF runs/criteria/issues, bank suspensions, and outbox DLQ).
- **Persistent Job Queue:** PostgreSQL-backed transactional queue using `SELECT ... FOR UPDATE SKIP LOCKED`, time-bounded leases, worker heartbeats, monotonic **fencing tokens** (preventing stale workers from committing after lease loss), exponential backoff retries, and `DEAD_LETTER` isolation.
- **Transactional Outbox:** Event emission commits atomically with domain writes; idempotent consumers track `processed_events`, dead-lettering poison messages after `OUTBOX_MAX_ATTEMPTS = 5`.
- **Object Storage:** Content-addressed SHA-256 blob storage (`ObjectStorageProvider`) supporting Local FS (Demo) and S3-compatible storage (Production), migrating cleanly off legacy MongoDB GridFS after verified backup & checksum cutover.

## 3. Dual-LLM Sequential GPU Resource Management (Demo RTX 3060 6GB)

### Actual Verified Demo Hardware
- **CPU:** Intel Core i7-12700H (14 cores / 20 logical threads)
- **GPU:** NVIDIA GeForce RTX 3060 Laptop GPU — **6,144 MiB VRAM** (~4.8 GiB usable after Windows DWM)
- **RAM:** **15.80 GiB**
- **OS / Disk:** Windows 11 (`C: 36.6 GB free`, `D: 35.66 GB free`)

### Sequential Stage-Based Scheduling Policy (`ADR-009`)
1. **Stage A (Ingest / Index — CPU Only):** Document parsing, Docling CPU OCR, Parent-Child Chunking, `BAAI/bge-m3` CPU embedding, Okapi BM25 indexing, and Cross-Encoder CPU reranking execute exclusively on CPU (i7-12700H 20T) — **0 MiB GPU contention**.
2. **Stage B (Batch Generation — GPU Exclusive, Model A):** Load Generator LLM (e.g., `Qwen3.5-4B Q4_K_M`, ~2.8–3.2 GB weights + ~0.6 GB KV @ `num_ctx=4096` ≈ **3.5–3.9 GB VRAM**, 100% GPU resident) with `concurrency = 1`. Generate all blueprint items in the job batch into `DRAFT`.
3. **Stage Handoff:** Explicitly release Model A (`keep_alive=0`) and verify VRAM release before loading Model B. Never co-load Generator + Evaluator in 6 GB VRAM.
4. **Stage C (Batch Independent Evaluation — GPU Exclusive, Model B):** Load Evaluator LLM (e.g., `Gemma 3 4B IT Q4_K_M`, ~3.1–3.5 GB weights + ~0.5 GB KV @ `num_ctx=4096` ≈ **3.7–4.1 GB VRAM**, 100% GPU resident) with `concurrency = 1`, `temperature = 0.0–0.1`. Execute Blind Solver + Evidence/Response/QQAF evaluation across the entire batch.
5. **Stage D (Targeted Refinement — Bounded ≤2 Loops):** Only failed/needs-revision items return to Model A in batch, creating immutable new versions, then hand back to Model B.

## 4. Proposed Production Hardware Profiles (Unbenchmarked Reference Tiers)

> **Disclosure:** These profiles are **Production Proposed Hardware** derived from memory calculations—NOT *Production Tested Hardware* (no load test has been executed on these servers).

| Component | Production Standard (Proposed) | Production High Quality (Proposed) |
|---|---|---|
| **CPU / RAM / OS** | 16–24 cores, 64–128 GB RAM, Linux | ≥32 cores, 128–256 GB RAM, Linux |
| **GPU** | 1× 48 GB VRAM (e.g., L40S / RTX 6000 Ada) | 2× 80–96 GB VRAM (e.g., H100 / H200 / A100-80GB) |
| **Storage** | 2 TB NVMe + Dedicated S3/MinIO | 4 TB NVMe + Redundant S3 Object Storage |
| **Serving Runtime** | vLLM (AWQ/FP8/INT4 quantized 27B or sequential dual-serve) | Dedicated GPU per role: GPU 0 = Generator (`Qwen3.6-27B` BF16 ~54 GB + ~18 GB KV), GPU 1 = Evaluator (`Gemma 3 27B IT` BF16 ~54 GB + ~18 GB KV) via vLLM with continuous batching + prefix caching |
| **CPU Services** | BGE-M3 (~2.3 GB FP32 / ~0.7 GB INT8), BGE-Reranker-v2-M3 (~2.2 GB FP32 / ~0.6 GB INT8), PostgreSQL+pgvector (~16–32 GB shared_buffers + HNSW index RAM) | Dedicated CPU pool for Docling/OCR + embedding/reranker + PostgreSQL 17 HA |

*Detailed VRAM/KV-cache math is documented in `docs/v3/15-deployment/MODEL_RESOURCE_CALCULATION.md`.*
