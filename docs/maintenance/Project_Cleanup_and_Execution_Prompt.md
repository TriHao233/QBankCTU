# OWNER TASK — QBANKCTU V1 CLEANUP, VERSION RESET AND IMPLEMENTATION HANDOFF

Use the delivered `QBankCTU_V1_Package` as the current prospective specification. The owner requests a clean, understandable project layout and V1 naming. Do the work in a safe isolated workspace; do not merely produce an inventory if safe cleanup can be performed. This task does not authorize deletion of irreplaceable data, alteration of historical receipts, fabrication of approval, or unapproved experimental budgets. Use the owner's confirmed flexible governance; do not develop a new complex trusted launcher.

## 0. Read and verify inputs
- Read `docs/baseline/QBankCTU_V1_BASELINE.md` (all 43 owner decisions), `docs/quality/QQAF_Catalog.json`, `docs/quality/Calibration_Protocol.md`, `docs/experiments/AI_Performance_Protocol.json`, `docs/governance/Governance_Policy.md`, `reports/Repository_Cleanup_Audit.md`.
- Verify package manifest and actual working tree. Audit source/routes/migrations/Compose/env schema/config, test entry points, scripts, imports, relative references, git status and current branch, disk and running services, PostgreSQL volumes and user-owned data. Record discrepancies; ZIP audit is a snapshot, not current host truth.
- Preserve old `D:\NCKH` and external historical trust roots. Prepare a separate V1 workspace, e.g. `D:\QBankCTU-V1`, with version-controlled source/history preserved and isolated DB/Compose project/network/volumes/ports. Do not copy `.git` blindly while git processes are active; use a safe clone/worktree/branch or verified backup per actual environment. No simultaneous full stacks on 16GB. Model caches may be shared read-only if exact digest and no runtime collision. Confirm disk and isolation before writes; if missing permissions/capacity, stop affected operations with exact blocker.
- Capture pre-clean source tree/file inventory and hashes for evidence, git head/status, runtime config (redacted), DB row/version counts and backup/restore proof for data-bearing actions. If dirty/untracked work, preserve it; no overwrite or reset. Never expose `.env` values or owner keys.

## 1. Define V1 versioning without falsifying history
- Active product and documentation baseline = `QBankCTU V1`, baseline ID `QBANKCTU-V1`, app release starting `1.0.0` only if actual package versioning permits. Update current README, UI title/footer/help, active docs, AGENTS.md, package metadata and maintained configuration after compatibility checks.
- Retain historical V3/V3.1/V3.2/V3.3 filenames, test IDs, rubric IDs, model digests, migration revision IDs, data version IDs, archived reports and exact FAIL verdicts. No global replacement in historical bytes. New QQAF identity `QQAF-NEW-1.0.0-rc1` is distinct from old rubric.
- Existing API `/api/v3`, `backend/v3_platform`, `backend/v3_alembic`, `frontend/src/v3`, Compose service names and data contracts are technical compatibility identifiers. Do not mass rename. Plan any desired `/api/v1` or package path migration explicitly: route/client compatibility, dual route or deprecation policy, import graph, OpenAPI diff, tests and owner-approved external contract change; if not required, retain and document compatibility. Never edit applied migrations; new revisions only. Do not break DB/identity/volume names.
- Identify current actual runtime source versus obsolete old instructions. Do not claim V1 deployed merely from renaming strings.

## 2. Organize project pragmatically
Target layout (map existing modules; no unnecessary moving of runtime packages):
```
QBankCTU-V1/
  AGENTS.md
  README.md
  .gitignore
  .env.example
  compose.yaml
  compose.prod.yaml
  backend/                 # existing API, core, modules, migrations, tests
  frontend/                # source, public, configs, lockfile
  auth_service/
  scripts/
    benchmarks/            # active experiments
    maintenance/           # active data-safe utilities
  docs/
    baseline/              # one authoritative V1 baseline
    architecture/          # diagrams, ADR index
    business/              # business rules, workflows
    api/                   # current contract, compatibility map
    database/              # schema and migration policy
    quality/               # QQAF candidate, catalog, source register, calibration
    experiments/           # prereg protocols, dataset manifests
    governance/            # evidence policy, ADR, stage status
    maintenance/           # runbooks, cleanup policy
    reports/               # current implementation and test reports
  tools/                   # maintained reference helpers, no vendored cache
  tests/                   # cross-layer contract tests as appropriate
  evidence/                # generated run receipts, manifest, append-only
  archive/                 # small pointers/manifests; bulky historical data external
```
- Keep original frozen `docs/v3/staged-review` trees and historical artifacts intact at original paths in legacy workspace, or verified archival copy with path index and original bytes. Do not change relative paths inside signed/hashed archives. Do not move historical approvals into active registry. Archive superseded design docs with source/version, not modify them. Dedup only byte-identical copies after verifying all references and keeping an index; never dedup unrelated evidence by filename.
- Consolidate active baseline into `docs/baseline/QBankCTU_V1_BASELINE.md`, copy the new quality/experiments/governance docs and reference code/tests using no overwrite of active source. Merge with existing current architecture/business/API/database specs, not discard useful detail. Maintain a requirements traceability matrix and current status per gate. Preserve 32 BR, 52 T, 7 types, 23 routes, 131 inherited obligations and 43 decisions. Every moved source/doc needs link/import fix. Keep `README.md` concise with actual startup/test commands and honest status.
- Write root `AGENTS.md` (plural canonical filename for Agent instructions) from `docs/maintenance/AGENTS.md.candidate` after matching actual code. Do not create contradictory `AGENT.md` unless a specific tool needs alias; if needed point to canonical AGENTS.md. Update active `.agents/skills/Update_Arch` instructions to V1 authority; archive old stage prompts without changing their historical content; keep other skills if actually referenced.

## 3. Controlled cleanup — execute only safe categories
- Classify every candidate: KEEP_ACTIVE, ARCHIVE_HISTORY, REGENERABLE_REMOVE, QUARANTINE_REVIEW, MOVE_RENAME, SENSITIVE_LOCAL. Provide source path, reason, reference scan, tracked/untracked status, size, hash when applicable, destination, rollback. Execute safe untracked regenerable removal in V1 after checking processes and dependencies.
- Observed `frontend/node_modules` (13,946 files), `frontend/dist` (17 files), `.ruff_cache`, `.pytest_cache`, `backend/__pycache__`, other `__pycache__`, `*.pyc` are candidate regenerable artifacts. Retain lockfiles and proof/logs; verify `npm ci` or existing lockfile commands, build and tests. Do not delete dependency caches offline if required to rebuild.
- `.tools` 1,949 files: inspect whether pinned tools/scripts/CI use them; no blanket delete. `.phase0-backups` 20 files and `.git` 3,800 files are NOT cleanup trash.
- `backend/data/chroma_data`, uploaded files, metadata, artifact blobs, golden corpus, DB dumps and Docker volumes: preserve and verify ownership/references/backup and restore. Legacy runtime no longer active is not proof data is useless. Only archive obsolete data after reconciliation and explicit owner authorization for destructive action.
- `.env` present in uploaded ZIP: treat sensitive, do not print/read unnecessarily, no copy into deliverable; create `.env.example` with placeholders from config schema, verify gitignore and secret scan (redacted). If actual secrets exposed, advise rotate. No credential disclosure.
- Remove stale docs only after archived exact bytes and link map. No `git clean -fdx`, `git reset --hard`, `docker compose down -v`, prune, force push, broad wildcard removal, deletion outside V1 workspace or symbolic links escaping workspace. No deleting historic FAIL closures, lock registries, external trust, model caches, holdout labels or datasets. No commit/push without permission.
- Produce before/after inventory, actual deleted/moved records, disk saving (actual bytes), archive manifest and rollback instructions. If no safe removal in a category, report it instead of forcing deletion.

## 4. Activate V1 lightweight governance
- Historical guard 2.2.0 remains binding in old workspace, but new V1 needs independent owner-approved policy/namespace, not a bypass or fake promotion. Use actual owner-controlled activation and separated owner decisions. Avoid another tooling-development loop. Provide minimal manifest and dependency map, integrate reference helpers as appropriate, and test evidence staleness, transitive invalidation, actor permissions, replay/concurrency and atomic history. Do not treat a matching hash as approval. Agent may decide technical changes in approved scope, save ADR, mark stale, targeted reverify. Owner approves business/gates/budgets/official rubric/release. If live activation is not authorized or feasible, do not open official stages; report blocker with exact minimal owner action.
- Reference scripts and 29 offline tests in package are not integrated application proof. Run them and extend actual integration tests. Update requirement -> artifact -> test -> evidence -> stage dependency registry. Preserve historical lock status separately, do not transplant PASS.

## 5. Continue V1 implementation and experiments after legitimate activation
- Reuse verified invariant evidence from G01/G02 only, reverify affected components. Implement partial eligibility + dependency closure, correction/reindex and cross-platform canonical identity. Keep actual PG17 source/version/ACL/worker integrity.
- G03-PERF-01: preserve all 90 registered thresholds, 22 configs, 88 max attempts (66 warm,22 cold), 7962s including setup/cleanup, zero real LLM/GPU/retries. Register expected partial/quarantine outcomes before run, owner approval for changed denominators, validate actual 22 fixtures and caps. Exercise actual API/worker/Postgres, no bypass. Deferred 73 cells NOT_TESTED. No old R2/R3. Candidate RAG test with at most three representative configs, independent source labels, no domain hardcoding, direct lookup when eligible, paired quality/latency/question yield; no winner without evidence. Keep DS main and small Math, Economics/Accounting, Law, Biology VI/EN slices; report per-domain. Preregister separate budgets before live inference.
- G04: inspect candidate 53 criteria and 71 crosswalk, research/verify full sources as necessary, implement type-specific routing, typed evidence and independent blind solver; no score compensation, no unknown/NA bypass. Actual expert review/calibration and owner policy activation required before official AI_VERIFIED. Candidate gate tests allowed; do not invent expert identities. Goal 500 gold (200cal/300holdout, source separated), two qualified independent ratings, preserve research targets.
- GEN-EVAL-PERF-01: historical timing is not V1 calibration. Proposed 14 calibration slots and 56 official slots, caps and thresholds from protocol. Before inference freeze exact commands, data, model/prompt hashes, call/token/timeouts, resource budget and owner authorization. Both checkpoints local, one GPU model, concurrency 1, ≤5600MiB VRAM. Compute mean/P50/P95/max, throughput/yield on all slots and failures; no threshold change after official observations. If no expert availability, mark official rubric/research BLOCKED while implementing/testing safe candidate code. Do not use fabricated answers/labels.
- Finish G05 dedup, G06 seven types, G07 real lecturer/version/bank/exam exports, G08 23 routes, G09 audit. Separate IMPLEMENTATION_COMPLETE, INTEGRATION_COMPLETE, DOCKER_READY, DEMO_READY, RESEARCH_VALIDATED, PRODUCTION_READY. No pass without actual evidence. Stop at budget/blocker; don't run unapproved experiments.

## 6. Verify and hand off
- Run actual available lint, typecheck, unit, integration and UI builds/tests, isolated Docker startup/migration/health, real DB persistence/permission tests where authorized; record exact commands/return codes and logs. Check old API compatibility and no data loss. Validate references, imports and docs; compare routes and required functions. No silently skipped checks. Rebuild generated artifacts locally, don't package node_modules/dist/cache.
- Produce `docs/reports/PROJECT_CLEANUP_REPORT.md`, `FILE_MOVEMENT_MANIFEST.csv`, `DELETION_MANIFEST.csv`, `HISTORICAL_EVIDENCE_INDEX.json`, `VERSION_COMPATIBILITY_MAP.md`, `CURRENT_REQUIREMENT_STATUS.csv`, `EVIDENCE_DEPENDENCIES.json`, `TEST_EXECUTION_REPORT.md`, `NEXT_ACTIONS.md`. Include checksums, actual status and rollback. Report new live experiments separately from reference tests. Do not claim the whole product is green from file cleanup or spec completion.
- Return a source-only reviewed V1 delivery package excluding secrets, private trust, generated deps/cache, backup blobs, database files and duplicated history; include manifest references to verified archive. If archive/data required for reproduction, package separately with authorization. Preserve original ZIP and historical workspace.

Complete safe cleanup and V1 document updates now. Carry out implementation steps only within established permissions and registered budgets. If any owner-only action is needed, provide one concise exact request, not a new lengthy governance proposal. 
