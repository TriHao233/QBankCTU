# QBankCTU V1 — Baseline & execution package

This is a specification and offline reference package, not a full app source tree or live release. The existing project was inspected from NCKH.zip; no edits made to historical ZIP, repo, data or controls.

- `docs/baseline/QBankCTU_V1_BASELINE.md`: integrated baseline V1, inherited V3.3 specification with 43 owner decisions, 90 ingestion thresholds.
- `docs/quality/`: candidate 53-criterion rubric, JSON, 71-ID crosswalk, applicability matrix, expert calibration protocol.
- `docs/experiments/`: historical timing analysis-informed proposed AI performance protocol.
- `docs/governance/`: prospective lightweight governance policy.
- `tools/`, `tests/`: offline references, 29 tests run. Not an authorization or runtime.
- `docs/maintenance/`: AGENTS.md candidate and Agent cleanup/implementation prompt.
- `reports/`: test log, observed historical timings and repo inventory/audit.

Run offline reference tests from this directory: `python tests/test_reference_contracts.py`. Real V1 attempts 0. Expert validation, official gates, live governance and V1 performance not tested. No Docker/NVIDIA available in current analysis sandbox. Use existing project on owner-controlled machine for live integration after approval. Preserve historical results and secrets. Read manifest before applying; files intended to be copied into independent V1 workspace, not overwrite legacy controls.
