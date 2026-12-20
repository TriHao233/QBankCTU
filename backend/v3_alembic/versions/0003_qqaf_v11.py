"""Activate QQAF V1.1 without rewriting historical decisions or exam snapshots."""
from alembic import op
import sqlalchemy as sa

revision = "0003_qqaf_v11"
down_revision = "0002_v3_fencing_exports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE v3_rubric_versions ADD COLUMN IF NOT EXISTS rubric_hash varchar(64)")
    op.execute("""CREATE TABLE IF NOT EXISTS v3_blind_attempts (
        evaluation_id varchar(64) PRIMARY KEY,
        version_id varchar(64) NOT NULL REFERENCES v3_question_versions(id),
        job_id varchar(64) NOT NULL REFERENCES v3_jobs(id),
        input_json jsonb NOT NULL, result_json jsonb NOT NULL, created_at timestamptz NOT NULL
    )""")
    op.execute("UPDATE v3_rubric_versions SET is_active=false WHERE rubric_code='QQAF' AND is_active")
    op.get_bind().execute(sa.text("""
        INSERT INTO v3_rubric_versions
            (id, rubric_code, version_tag, weights_json, thresholds_json, criteria_count, is_active, created_at, rubric_hash)
        VALUES ('rubric-qqaf-v1.1.0', 'QQAF', '1.1.0', CAST(:weights AS jsonb),
                CAST(:thresholds AS jsonb), 71, true, clock_timestamp(), :hash)
        ON CONFLICT (id) DO UPDATE SET is_active=true WHERE v3_rubric_versions.rubric_hash=excluded.rubric_hash
    """), {"weights": '{"A": 0.25, "B": 0.2, "C": 0.15, "D": 0.15, "E": 0.15, "F": 0.05, "G": 0.05}', "thresholds": '{"ai_verified_min":90,"needs_revision_min":75}', "hash": "86e67000b2b5fda96dcc46157f8c4310489d1f1e291d8289d9c54a4d56a7b8e9"})
    op.execute("""CREATE UNIQUE INDEX IF NOT EXISTS uq_active_rubric
                  ON v3_rubric_versions(rubric_code) WHERE is_active""")
    op.execute("""CREATE OR REPLACE FUNCTION v31_protect_history() RETURNS trigger AS $$
                  BEGIN RAISE EXCEPTION 'Immutable history'; END; $$ LANGUAGE plpgsql""")
    for table in ("v3_blind_attempts", "v3_evaluation_runs", "v3_criterion_results", "v3_human_reviews"):
        op.execute(f"""CREATE OR REPLACE TRIGGER v31_history BEFORE UPDATE OR DELETE ON {table}
                       FOR EACH ROW EXECUTE FUNCTION v31_protect_history()""")


def downgrade() -> None:
    raise RuntimeError("Restore a verified pre-upgrade backup to retain historical evaluations.")
