"""Append-only validated evaluator groups. Leave completed reports and decisions unchanged."""
from alembic import op

revision = "0004_evaluation_batches"
down_revision = "0003_qqaf_v11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE IF NOT EXISTS v3_evaluation_batches (
        evaluation_id varchar(64) NOT NULL REFERENCES v3_blind_attempts(evaluation_id) ON DELETE RESTRICT,
        batch_index varchar(48) NOT NULL, request_sha256 varchar(64) NOT NULL,
        response_sha256 varchar(64) NOT NULL, response_json jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY (evaluation_id, batch_index)
    )""")
    op.execute("""CREATE INDEX IF NOT EXISTS ix_v3_batch_request ON v3_evaluation_batches(request_sha256)""")
    op.execute("""CREATE OR REPLACE TRIGGER v31_history BEFORE UPDATE OR DELETE ON v3_evaluation_batches
                  FOR EACH ROW EXECUTE FUNCTION v31_protect_history()""")


def downgrade() -> None:
    raise RuntimeError("Restore a verified backup to preserve evaluation history.")
