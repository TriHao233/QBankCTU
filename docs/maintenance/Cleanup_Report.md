# QBankCTU V1 clean-source distribution — actual cleanup report

Status: CLEAN_SOURCE_EXPORTED / V1_LIVE_NOT_TESTED. This is the cleaned source tree for a new Git remote, not an installed or accepted V1 application.

## Source and preservation
- Original source: NCKH.zip, 524,500,070 bytes, SHA-256 `32ca5d61e3c9cf6acd696eb6804cb6d85e4f0daedb4ecac99180ebe6a72f9364`.
- Original archive was read only. No historical verdict, original Git history, evidence, database backup or migration was deleted from the original archive.
- Original regular files: 21,986. The complete disposition is in `Cleanup_Manifest.csv`; omitted files remain in the original archive. The original archive is required for historical replay.
- New V1 reference package was imported and its 19 payload hashes checked. See `v1_package_MANIFEST.json`; original package README moved to `v1_package_README.md`, original `reports/` moved to `docs/reports/`. Original package files kept byte-identical.
- Original files retained unchanged: 290. Original files updated for packaging: 7. Root documents replaced: 3. All 5 original Alembic files in the export were checked byte-for-byte.
- Omitted from distribution: 16,075 dependency/cache/build/toolchain files; 3,800 old Git files; 1,753 historical documentation/evidence files; 37 data/backup files; 4 credential files; 15 legacy agent instructions; 2 obsolete notes/manifests. These are omissions, not destructive deletion.

## Changes
- Root README, AGENTS.md, VERSION=1.0.0, Git ignore and docs index. V1 is the target specification; compatibility API `/api/v3`, old model identifiers, migration IDs, runtime labels and package versions are retained to avoid inventing a new implemented release.
- Added root .env.example, replaced backend/frontend environment samples to match current architecture; actual .env and Firebase service account omitted.
- Compose now requires explicitly supplied POSTGRES_PASSWORD, OIDC_ADMIN_SECRET, OIDC_SEED_PASSWORD; Docker ignore excludes credential files. Fixed container names and runtime image versions intentionally unchanged; a different Compose project name alone is not sufficient isolation.
- CI retains legacy tests and adds V1 reference-contract job. Stack helper backup path is workspace-relative and uses Compose service and container-provided database/user. PowerShell and Compose changes require live verification.
- Kept active application source, historical test scripts, dependency lockfile, migrations and limited legacy schema/API/evaluation snapshots. Do not execute old official benchmark, promotion or destructive scripts against the new workspace.
- Historical raw evidence, actual uploaded documents, legacy data, credentials and Git history are not copied into a new Git remote. The original workspace/ZIP and external owner trust directories must be kept separately.

## Actual verification
| Check | Result |
|---|---|
| Python AST parse | 150 files, 0 syntax errors |
| Compose and CI YAML parse | 3 files parsed; not Docker runtime validation |
| Selected JSON parse | PASS |
| Reference contracts | 29/29 PASS, see `../reports/Clean_Source_Reference_Test_Log.txt` |
| Git staging simulation | 326 files staged before report/manifest, no ignored payload |
| Windows case-insensitive file collisions | 0 |
| Known private-key/token pattern scan | 0 matches; not a comprehensive secrets audit |
| Original migration files | 5/5 unchanged |
| Docker, real PG17, GPU inference, frontend install/build, backend integration tests | NOT_TESTED in this environment |
| QQAF expert calibration, governance live activation, V1 acceptance | NOT_TESTED |

No Git remote was contacted. No live application data was migrated. No commit or push was performed. Before a release, run live tests on a verified isolated Docker context and calibrate/approve the new QQAF. A fresh Git history is a deliberate packaging decision to avoid forwarding old sensitive history. Use a separate audited migration if old commits are needed.
