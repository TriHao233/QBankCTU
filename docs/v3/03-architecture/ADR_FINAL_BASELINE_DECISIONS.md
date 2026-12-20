# ADR FINAL BASELINE DECISIONS · V3.1

[05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS](../review-package/05_SYSTEM_ARCHITECTURE_AND_DIAGRAMS.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image 3.0.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Final Empirical Architecture Decision Records (ADRs)

- **Repository:** `d:\NCKH` (`dev` @ `c79d946702f215bc59c95b69a2ff0ae76d33d8bf` + V3 Final Cutover)
- **Date:** `2026-12-18`
- **Status:** Accepted & Verified in Live Containerized Runtime (`qbankctu` Docker Compose stack)

---

## ADR-F01 (`EXP-01`): PostgreSQL 17 + `pgvector 1.0.0` HNSW vs Dedicated Qdrant Vector DB
- **Context:** V3 requires 1024-dim `BAAI/bge-m3` dense retrieval with strict server-side `subject_id` and `document_version_id` RBAC filtering inside a 7.651 GiB WSL2 Demo container budget.
- **Experiment (`EXP-01`):** Benchmarked `pgvector/pgvector:pg17` (`sha256:5b07d56d9dff...`, HNSW `m=16, ef_construction=64, ef_search=100, hnsw.iterative_scan=strict_order`) against `qdrant/qdrant:v1.13.4` (`sha256:318c11b72aaa...`) on 2,000 × 1024-dim vectors across 5 subjects (60 filtered queries).
- **Measured Results (`EXP01_EXP02_INFRA_RESULTS.json`):**
  - `pgvector/pgvector:pg17`: Filtered Recall@10 = **`1.0000`**, Cross-Subject Leaks = **`0`**, Latency p50 = **`1.820 ms`**, p95 = **`2.079 ms`**, Shared PG RAM = **`92.36 MiB`** (zero extra container).
  - `qdrant/qdrant:v1.13.4`: Filtered Recall@10 = `1.0000`, Cross-Subject Leaks = `0`, Latency p50 = `2.200 ms`, p95 = `3.841 ms`, Extra Container RAM = `+147.2 MiB` + dual-store eventual consistency risk.
- **Decision:** **Select `pgvector/pgvector:pg17` (HNSW + `iterative_scan=strict_order`) inside single PostgreSQL 17 database.** Eliminates ChromaDB and avoids dual-database sync drift while achieving lower latency and transactional atomicity.

## ADR-F02 (`EXP-02`): PostgreSQL `FOR UPDATE SKIP LOCKED` + Monotonic Fencing Tokens vs Redis/Celery
- **Context:** Long-running AI jobs (Docling OCR, BGE-M3 embedding, Dual-LLM generation/evaluation) must survive worker crashes/restarts without duplicate execution or split-brain commits.
- **Experiment (`EXP-02`):** 100 queued jobs × 4 concurrent workers with stale-worker fault injection and idempotency collision tests (`EXP01_EXP02_INFRA_RESULTS.json`).
- **Measured Results:** `100/100` jobs claimed cleanly, **`0` duplicate claims**, **`0` lost side effects**, `stale_worker_fenced_commit_rejected = True`, `idempotency_key_duplicate_blocked = True`, claim latency p50 = **`2.312 ms`**, p95 = **`3.292 ms`**, **`0` extra broker containers**.
- **Decision:** **Select PostgreSQL Persistent Job Queue (`v3_jobs`, `v3_job_events`, `v3_outbox_events`, `v3_gpu_leases`) + Dedicated Worker Container (`QBankCTU-worker`).** Provides atomic outbox/job transactions and SSE `Last-Event-ID` durability without Redis/RabbitMQ operational overhead.

## ADR-F03 (`EXP-05..09`): Hierarchical Hybrid Corrective RAG + Cross-Encoder Reranking
- **Context:** Earlier 16-query ablation saturated at 1.0 across dense and hybrid modes (`FIX-17`). We constructed a harder 42-query multi-stratum bilingual benchmark (`36` positive queries across `lexical_exact`, `semantic_paraphrase`, `disambiguation`, `multi_block_context` + `6` unanswerable negative queries).
- **Measured Results (`EXP05_TO_EXP12_RESEARCH_RESULTS.json`):**
  - `bm25_only`: `R@1=0.7778`, `MRR=0.7917` (semantic paraphrase MRR = `0.1667`), `p50=0.21 ms`.
  - `hybrid_rrf` (no reranker): `R@1=0.8611`, `MRR=0.9028` (semantic paraphrase MRR = `0.6111`), `p50=404.29 ms`.
  - `dense_only` (`BAAI/bge-m3`): `R@1=0.9722`, `MRR=0.9861` (semantic paraphrase MRR = `0.9444`), `p50=283.80 ms`.
  - **`hierarchical_hybrid` (`BGE-M3 + Okapi BM25 + RRF k=60 + BAAI/bge-reranker-v2-m3 + Parent expansion`)**: **`R@1=1.0000`, `R@3=1.0000`, `MRR=1.0000`, `NDCG@3=0.9978` (`1.0000` across all 4 strata!), `p50=2623.09 ms`, `p95=2752.93 ms`**.
  - CRAG Unanswerable Abstention: **`5/6` (`83.33%`)** correctly abstained (`INSUFFICIENT`/`UNRESOLVED`); 1 high-lexical-overlap false sufficiency (`N04`, `coverage=0.769`) documented as a known limitation motivating future LLM NLI entailment.
- **Decision:** **Keep `hierarchical_hybrid` with mandatory `BAAI/bge-reranker-v2-m3` cross-encoder reranking.** Empirical evidence proves RRF alone degrades semantic paraphrase precision (`0.6111`) unless followed by cross-encoder reranking (`1.0000`).

## ADR-F04 (`EXP-12`): Triple-Layer Deduplication Calibration (`SHA-256` + `RapidFuzz 86.0` + `BGE-M3 0.88`)
- **Context:** Deduplication must catch exact, near-lexical, and semantic paraphrase duplicates without false-merging distinct questions on the same topic testing different cognitive tasks.
- **Measured Results (`EXP05_TO_EXP12_RESEARCH_RESULTS.json`):** `TP=4/4`, **`FP (false merges)=0/4`**, `TN=4/4`, `FN=0/4`, `Precision=1.0`, `Recall=1.0`, `F1=1.0`.
- **Decision:** Retain triple-layer `SemanticQuestionDeduplicator` (`RapidFuzz >= 86.0`, `BGE-M3 cosine >= 0.88`) in active generation worker.

## ADR-F05 (`EXP-14`): Stage-Based CPU Model Unloading & Sequential Distributed GPU Lease (Demo 6GB VRAM / 7.651 GiB WSL2)
- **Context:** Demo host runs RTX 3060 Laptop 6GB VRAM and Docker Desktop WSL2 capped at `7.651 GiB` RAM. Keeping BGE-M3 + BGE-Reranker + 2 LLMs resident simultaneously causes RAM/VRAM exhaustion.
- **Decision:** Run `BAAI/bge-m3` and `BAAI/bge-reranker-v2-m3` strictly on CPU (`local_files_only=True`, `HF_HUB_OFFLINE=1`), release via `del` + `gc.collect()` + Linux glibc `malloc_trim(0)` after each stage; coordinate Ollama GPU access via PostgreSQL distributed lease (`v3_gpu_leases`) with batch-staged Model A (`qwen3.5:4b`) -> `unload_ollama_model_verified()` -> Model B (`gemma3:4b`) -> `unload_ollama_model_verified()`.
- **Measured Proof:** Full 7-service stack runs at **`~1.69 GiB / 7.651 GiB` steady-state RAM**, idle GPU VRAM **`882 / 6144 MiB`**, **`0` `OOMKilled`**, **`0` unexpected restarts** across 14 live generation/evaluation/refinement cycles (`CHK-09`, `CHK-15`).

## ADR-F06 (`EXP-15`): Lightweight Standalone OIDC Core 1.0 + PKCE `S256` Container (`QBankCTU-auth`) vs Keycloak JVM for Demo
- **Context:** Demo environment requires real OpenID Connect Core 1.0 + Authorization Code + PKCE `S256` + RS256 JWKS + key rotation + JTI revocation inside a `7.651 GiB` WSL2 memory envelope. Keycloak JVM consumes `~550–800 MiB` RAM and 30–60s cold boot.
- **Decision:** Implement dedicated `QBankCTU-auth` (`qbankctu/auth:3.0.0`, `280 MB` image, **`29.3–52.4 MiB` live RAM**, ~1s boot) backed by isolated PostgreSQL schema `auth_oidc`, exposing standard `/.well-known/openid-configuration`, `/jwks.json`, `/authorize`, `/token`, `/userinfo`, `/revoke`. Production deployments (`compose.prod.yaml`) can swap `OIDC_PUBLIC_ISSUER` / `OIDC_INTERNAL_URL` to any external institutional OIDC provider (Keycloak/Auth0/Entra ID) with zero backend code changes.

## ADR-F07: Strict `/api/v3/*` Cutover & Decommissioning Legacy V2 Stack
- **Decision:** Cut over `backend/main.py` and `frontend/src/v3/` completely to `/api/v3/*` (`31` OpenAPI paths, `0` legacy `/api/v1` routes), decommissioning MongoDB, ChromaDB, GridFS, Firebase Web Auth, and JSX/legacy services from active runtime while preserving legacy `nckh_*` volumes untouched and providing verified quarantine migration (`migrate_legacy_to_v3.py`, `54/54` legacy questions quarantined as `LEGACY_REQUIRES_V3_REVALIDATION`, `auto_promoted_to_complete = 0`).
