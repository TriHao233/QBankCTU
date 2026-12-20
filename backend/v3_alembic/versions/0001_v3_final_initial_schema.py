"""QBankCTU V3 Final Initial Schema (pgvector + HNSW + Composite FKs + Immutability Triggers).

Revision ID: 0001_v3_final
Revises: None
Create Date: 2026-12-17
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from v3_platform.db import Base
import v3_platform.models  # noqa: F401

revision = "0001_v3_final"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector;"))
    Base.metadata.create_all(bind=bind)

    # Database-level Immutability Trigger on v3_question_versions (FIX-06, BR-014, BR-025):
    # Physically forbids mutating immutable content fields on existing version rows.
    # Only lifecycle_status, evaluated/approved metadata pointers, claimed_by_user_id, and latest_evaluation_run_id may update.
    bind.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION fn_v3_question_version_immutable_content()
            RETURNS TRIGGER AS $$
            BEGIN
                IF NEW.question_id IS DISTINCT FROM OLD.question_id
                   OR NEW.version_number IS DISTINCT FROM OLD.version_number
                   OR NEW.question_type IS DISTINCT FROM OLD.question_type
                   OR NEW.language IS DISTINCT FROM OLD.language
                   OR NEW.stem IS DISTINCT FROM OLD.stem
                   OR NEW.stimulus IS DISTINCT FROM OLD.stimulus
                   OR NEW.response_payload IS DISTINCT FROM OLD.response_payload
                   OR NEW.explanation IS DISTINCT FROM OLD.explanation
                   OR NEW.content_sha256 IS DISTINCT FROM OLD.content_sha256
                THEN
                    RAISE EXCEPTION 'BR-014 violation: v3_question_versions content is immutable; INSERT a new version instead.';
                END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    bind.execute(sa.text("DROP TRIGGER IF EXISTS trg_v3_qv_immutable_content ON v3_question_versions;"))
    bind.execute(
        sa.text(
            """
            CREATE TRIGGER trg_v3_qv_immutable_content
            BEFORE UPDATE ON v3_question_versions
            FOR EACH ROW
            EXECUTE FUNCTION fn_v3_question_version_immutable_content();
            """
        )
    )

    # Database-level Immutability Trigger on v3_evaluation_runs (BR-015): forbid overwriting persisted reports.
    bind.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION fn_v3_evaluation_run_immutable()
            RETURNS TRIGGER AS $$
            BEGIN
                RAISE EXCEPTION 'BR-015 violation: v3_evaluation_runs records are immutable.';
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    bind.execute(sa.text("DROP TRIGGER IF EXISTS trg_v3_eval_immutable ON v3_evaluation_runs;"))
    bind.execute(
        sa.text(
            """
            CREATE TRIGGER trg_v3_eval_immutable
            BEFORE UPDATE OR DELETE ON v3_evaluation_runs
            FOR EACH ROW
            EXECUTE FUNCTION fn_v3_evaluation_run_immutable();
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DROP TRIGGER IF EXISTS trg_v3_eval_immutable ON v3_evaluation_runs;"))
    bind.execute(sa.text("DROP FUNCTION IF EXISTS fn_v3_evaluation_run_immutable();"))
    bind.execute(sa.text("DROP TRIGGER IF EXISTS trg_v3_qv_immutable_content ON v3_question_versions;"))
    bind.execute(sa.text("DROP FUNCTION IF EXISTS fn_v3_question_version_immutable_content();"))
    Base.metadata.drop_all(bind=bind)
