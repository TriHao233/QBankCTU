# Historical archives — keep outside the new Git repository

The unmodified `NCKH.zip` uploaded by the owner is the original workspace backup. It contains historical Git history, historical V3 documentation and staged review, legacy Agent skills, backups, private application data, and local toolchain/cache files. The clean distribution does not embed these bytes; it records their exact archive paths, sizes and CRCs in `docs/maintenance/Cleanup_Manifest.csv` and records the original archive SHA-256 in the cleanup report. Keep the original ZIP and any separate G03 R1/R2 closure packages, original external trust anchors and DB/volume backup in private storage. No historical verdict changes.

The legacy snapshots retained under `docs/v3/04-database`, `05-api` and `09-evaluation` are for compatibility/reference only. Do not use the old QQAF as a new V1 approval policy or repin historical control hashes. Old scripts retained in their original paths may require additional original evidence inputs; restore those privately in a separate historical workspace, not as V1 official controls.

No model weights, PostgreSQL volumes, actual uploaded documents or owner credentials are included in this clean-source export. It is not a complete backup.
