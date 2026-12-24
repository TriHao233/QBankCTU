# QBankCTU V1 — Intelligent Question Bank

Ngân hàng câu hỏi thông minh đa học phần, hỗ trợ tiếng Việt/Anh, AI local, sinh câu hỏi và kiểm định bằng hai model độc lập, giảng viên phê duyệt, ngân hàng câu hỏi, tạo đề và xuất đề.

**Baseline:** V1.0 (target specification). **Implementation:** imported historical V3.1-compatible runtime; V1 integration and live acceptance are NOT_TESTED. This distribution is source-only, not a database backup or a validated release.

## Start here
- [Baseline V1](docs/baseline/QBankCTU_V1_BASELINE.md)
- [Governance](docs/governance/Governance_Policy.md) — policy/reference only; live activation pending.
- [QQAF candidate](docs/quality/QQAF_Catalog.md) — candidate; expert calibration and owner approval required.
- [AI performance protocol](docs/experiments/AI_Performance_Protocol.md)
- [Agent instructions](AGENTS.md)
- [Cleanup and compatibility report](docs/maintenance/Cleanup_Report.md)
- [Historical source / evidence index](archive/README.md)

## Source layout
`backend/` FastAPI, domain modules, persistent worker, Alembic; `frontend/` React/TypeScript/Vite; `auth_service/` local OIDC; `scripts/` operations and historical benchmarks; `tools/` and `tests/` V1 reference contracts; `docs/` active V1 specifications and limited legacy compatibility snapshots.

## Local setup (Windows, PowerShell)
1. Preserve the original NCKH.zip, DB/volume backups, model cache and owner trust namespace separately. Do not overwrite D:\NCKH or run both stacks against the same Docker resources.
2. Install Docker Desktop with WSL2 and NVIDIA support. Node 20.19.0 and Python 3.12 are the original CI toolchain.
3. `Copy-Item .env.example .env`; fill unique strong URL-safe hex values for POSTGRES_PASSWORD, OIDC_ADMIN_SECRET, OIDC_SEED_PASSWORD. Root .env is ignored by Git.
4. Use a verified isolated Docker daemon/context or otherwise provision distinct resources. Existing service/container names are intentionally unchanged for compatibility; `-p` alone does not isolate fixed container names. The legacy stack must not be affected.
5. Prepare the exact pinned Docling image `nckh-docling-vie:dev-pinned` and model caches from the verified historical assets or reproduce them following the existing build/model-init procedures. Model weights and Docker images are not in this source ZIP; the backend uses offline model caches.
6. Run `docker compose config --quiet`, then `docker compose build` and `docker compose up -d` only after verifying the target context, volumes and credentials. Check `docker compose ps -a`, gateway and OIDC health. Never run `down -v` on data you need. Production override is proposed only.
7. Gateway defaults to http://localhost:8080. OIDC defaults to http://localhost:8085. The authoritative API remains `/api/v3` until an explicit compatible API migration.

## Tests
From the repository root: `python -m unittest discover -s tests -p test_reference_contracts.py -v`.
Backend: `cd backend`, install `requirements.v3.txt` in an isolated Python 3.12 environment; run the CI commands from `.github/workflows/p0-tests.yml` against disposable databases. Frontend: `cd frontend`, `npm ci`, `npm run lint`, `npm test`, `npm run build`. The old Windows node executable distribution was intentionally excluded.
Historical benchmark scripts are not V1 authorization. Do not run old official R2/R3, cleanup or promotion scripts.

## Git migration
This ZIP intentionally omits `.git` and all live credentials. Use a new empty private remote. In the extracted root run `git init -b main`, `git add .`, inspect `git status --short` and `git diff --cached --stat`, commit, then `git remote add origin <YOUR_NEW_REMOTE_URL>` and `git push -u origin main`. Do not force-push or copy the old .git directory into this clean export. If you need old commit history, keep the original repository separately and audit history for secrets before any separate migration.
