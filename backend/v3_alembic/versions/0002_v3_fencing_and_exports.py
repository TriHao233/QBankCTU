"""QBankCTU V3 Migration 0002: Business Idempotency Keys (P0-B), Per-Variant Binary Exports (P0-C), & Share Scope (P1).

Revision ID: 0002_v3_fencing_exports
Revises: 0001_v3_final
Create Date: 2026-12-18
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_v3_fencing_exports"
down_revision = "0001_v3_final"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    # 1. P0-B Business Idempotency Keys & P1 Share Scope
    bind.execute(sa.text("ALTER TABLE v3_questions ADD COLUMN IF NOT EXISTS share_scope VARCHAR(32) NOT NULL DEFAULT 'SUBJECT';"))
    bind.execute(sa.text("ALTER TABLE v3_questions ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(128);"))
    bind.execute(sa.text("CREATE UNIQUE INDEX IF NOT EXISTS uq_v3_questions_idem_key ON v3_questions (idempotency_key) WHERE idempotency_key IS NOT NULL;"))

    bind.execute(sa.text("ALTER TABLE v3_question_versions ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(128);"))
    bind.execute(sa.text("CREATE UNIQUE INDEX IF NOT EXISTS uq_v3_qv_idem_key ON v3_question_versions (idempotency_key) WHERE idempotency_key IS NOT NULL;"))

    bind.execute(sa.text("ALTER TABLE v3_evaluation_runs ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(128);"))
    bind.execute(sa.text("CREATE UNIQUE INDEX IF NOT EXISTS uq_v3_eval_idem_key ON v3_evaluation_runs (idempotency_key) WHERE idempotency_key IS NOT NULL;"))

    # 2. P0-C Per-Variant Binary Export Metadata
    bind.execute(sa.text("ALTER TABLE v3_exam_exports ADD COLUMN IF NOT EXISTS variant_id VARCHAR(64);"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports ADD COLUMN IF NOT EXISTS variant_code VARCHAR(32) NOT NULL DEFAULT 'BASE';"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports ADD COLUMN IF NOT EXISTS filename VARCHAR(255);"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports ADD COLUMN IF NOT EXISTS mime_type VARCHAR(128);"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports ADD COLUMN IF NOT EXISTS byte_size BIGINT;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports ADD COLUMN IF NOT EXISTS render_version VARCHAR(64) DEFAULT 'v3.1-binary';"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(128);"))
    bind.execute(sa.text("CREATE UNIQUE INDEX IF NOT EXISTS uq_v3_exam_exports_idem_key ON v3_exam_exports (idempotency_key) WHERE idempotency_key IS NOT NULL;"))
    bind.execute(sa.text("CREATE INDEX IF NOT EXISTS ix_v3_exam_exports_variant_id ON v3_exam_exports (variant_id);"))

    # Add FK constraint safely if not already present
    bind.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint WHERE conname = 'fk_v3_exam_exports_variant_id'
                ) THEN
                    ALTER TABLE v3_exam_exports
                    ADD CONSTRAINT fk_v3_exam_exports_variant_id
                    FOREIGN KEY (variant_id) REFERENCES v3_exam_variants(id) ON DELETE RESTRICT;
                END IF;
            END $$;
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP CONSTRAINT IF EXISTS fk_v3_exam_exports_variant_id;"))
    bind.execute(sa.text("DROP INDEX IF EXISTS ix_v3_exam_exports_variant_id;"))
    bind.execute(sa.text("DROP INDEX IF EXISTS uq_v3_exam_exports_idem_key;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP COLUMN IF EXISTS idempotency_key;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP COLUMN IF EXISTS render_version;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP COLUMN IF EXISTS byte_size;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP COLUMN IF EXISTS mime_type;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP COLUMN IF EXISTS filename;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP COLUMN IF EXISTS variant_code;"))
    bind.execute(sa.text("ALTER TABLE v3_exam_exports DROP COLUMN IF EXISTS variant_id;"))

    bind.execute(sa.text("DROP INDEX IF EXISTS uq_v3_eval_idem_key;"))
    bind.execute(sa.text("ALTER TABLE v3_evaluation_runs DROP COLUMN IF EXISTS idempotency_key;"))

    bind.execute(sa.text("DROP INDEX IF EXISTS uq_v3_qv_idem_key;"))
    bind.execute(sa.text("ALTER TABLE v3_question_versions DROP COLUMN IF EXISTS idempotency_key;"))

    bind.execute(sa.text("DROP INDEX IF EXISTS uq_v3_questions_idem_key;"))
    bind.execute(sa.text("ALTER TABLE v3_questions DROP COLUMN IF EXISTS idempotency_key;"))
    bind.execute(sa.text("ALTER TABLE v3_questions DROP COLUMN IF EXISTS share_scope;"))
