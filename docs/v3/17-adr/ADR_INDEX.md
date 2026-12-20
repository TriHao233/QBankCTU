# ADR INDEX · V3.1

[04_TECHNOLOGY_STACK_AND_ADR](../review-package/04_TECHNOLOGY_STACK_AND_ADR.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| ADR | Sujet | Choix |
| --- | --- | --- |
| 1 | Architecture | Modular Monolith + dedicated persistent workers; Clean/Hexagonal boundaries |
| 2 | Database | PostgreSQL 17 |
| 3 | Vector | pgvector + HNSW (exact cho corpus nhỏ nếu phù hợp) |
| 4 | Database | PostgreSQL 17 |
| 5 | Queue | PostgreSQL persistent queue |
| 6 | Deployment | Existing Docker Compose, qbankctu names, GPU Ollama |
| 7 | Generator | Qwen3.5-4B Q4_K_M |
| 8 | Evaluator | Gemma 3 4B IT Q4_K_M |
| 9 | Deployment | Existing Docker Compose, qbankctu names, GPU Ollama |
| 10 | Document | Docling + canonical format-specific parser |
| 11 | OCR | Docling CPU/Tesseract baseline; PaddleOCR đối chứng |
| 12 | Embedding | BGE-M3 CPU, 1024d baseline |
| 13 | Reranker | BGE-Reranker-v2-M3 always-on |
| 14 | RAG | Hierarchical Hybrid Corrective RAG |
| 15 | Lexical | Okapi BM25 baseline |
| 16 | Blueprint | OR-Tools CP-SAT |
| 17 | Generator | Qwen3.5-4B Q4_K_M |
| 18 | Blind Solver | Independent evidence-grounded, answer-free |
| 19 | QQAF | V1.1 canonical 71 |
| 20 | Human review | Mandatory lecturer, correct version |
| 21 | Human review | Mandatory lecturer, correct version |
| 22 | Export | ReportLab + python-docx + compatible Moodle XML/GIFT |
| 23 | Storage | SHA-256 CAS, persistent volume |
| 24 | Auth | Local OIDC localhost DEMO only; mature institutional IdP production |
| 25 | Deployment | Existing Docker Compose, qbankctu names, GPU Ollama |
