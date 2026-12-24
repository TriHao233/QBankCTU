# AGENTS.md — QBankCTU V1

## Scope and authoritative documents
Read `docs/baseline/QBankCTU_V1_BASELINE.md`, `docs/governance/Governance_Policy.md`, `docs/quality/QQAF_Catalog.json` and the experiment protocols before touching implementation. V1 is the repository target specification (implementation acceptance remains pending); historical V3/V3.1/V3.2/V3.3 evidence, IDs and verdicts must stay intact. The QQAF catalog is a candidate, not a validated approval policy; no official use until actual expert calibration and owner approval.

## Product invariants
Multi-subject VI/EN, no subject-specific source changes, seven question types, local AI only, independent checkpoints A/B, blind solver before key reveal, exact eligible source/knowledge provenance, no fake fallback or duplicates, bounded refinement, authorized lecturer approves exact version, immutable question/exam snapshots, full workflow and exports. Partial documents: dependency closure; block ineligible content and all dependent evidence. Security, quality and time gates are independent. Never lower an accepted gate after seeing results.

## Repository and runtime
Inspect actual `compose.yaml`, `backend/main.py`, `backend/v3_platform/`, `backend/modules/`, `backend/core/`, `backend/v3_alembic/`, `frontend/src/v3/`, `auth_service/` and lockfiles. Keep compatibility paths until a tested refactor is justified; current API is `/api/v3`. Verify actual routes, DB models, worker, identity and test commands rather than relying on obsolete Mongo/Firebase instructions. Do not introduce a second authoritative business DB. Demo local models, one GPU LLM, concurrency 1, ≤5600 MiB VRAM. Preserve model/cache digests.

## Agent authority
Agent may make technical decisions within approved invariants, budgets and actual isolated execution permission, recording ADR, impact and affected evidence. Invalidate stale dependent evidence and reverify affected tests. Owner decisions required for business rules, rubric activation, quality gates, new budgets, destructive/user data actions and release. Do not touch historical trust/registry/credentials. No new R2/R3 run. Do not claim owner approval from Agent-writable artifacts.

## Development
Use existing project conventions after inventory; maintain API contracts and migration history. Add new Alembic revisions rather than editing applied ones. Verify permissions server-side, preserve job fencing and transactional writes. Run format/lint/type/unit/integration/browser tests and isolated Docker live verification when available. Include actual test commands, exit codes, resource metrics and evidence digests; unavailable tests NOT_TESTED. Synthetic tests and old results are not live V1 acceptance.

## Cleanup
Only remove verified regenerable untracked artifacts, after inventory, dependency checks and safe backup where needed. Never delete `.git`, `.env`, source, migrations, actual uploaded documents, database volumes, model assets, backups, locked evidence, FAIL closures or holdout labels as generic cleanup. No `git clean -fdx`, reset, volume prune/down -v, broad recursive delete, mass search-replace of old version identifiers or forced push. Retain original legacy workspace; operate on isolated V1 workspace. Redact secrets in outputs. Report all moved/archived/deleted files and hashes, before/after verification, gaps and rollback.

## Clean repository distribution
The supplied V1 clean-source ZIP is a fresh Git working tree without .git or secrets. The original NCKH.zip and external trust/evidence archives remain the authoritative historical source. See `archive/README.md` and `docs/maintenance/Cleanup_Manifest.csv`. Do not reconstruct historic PASS from this distribution. `docs/v3/` contains a small compatibility snapshot, not the active baseline. `scripts/benchmarks/` and `backend/scripts/` include historical V3 execution tools; do not run destructive, old holdout or old promotion scripts. Inspect dependencies and use isolated V1 execution permission. The existing compose service names and API/migration identifiers remain intentionally compatible; use a separate Docker daemon/context or a stopped legacy stack with verified isolated resources.
