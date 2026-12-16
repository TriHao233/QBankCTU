"""Force open evaluation jobs onto Gemini; collapse duplicate active jobs per question."""

from __future__ import annotations

import hashlib
import json

from psycopg.types.json import Jsonb

from core.postgres import postgres_connection
from modules.generation.llm.model_registry import resolve_direct_model_snapshot


def main() -> int:
    snap = resolve_direct_model_snapshot("gemini", "QUESTION_EVALUATION")
    with postgres_connection() as conn:
        # Keep the newest active job per question; cancel older duplicates.
        dupes = conn.execute(
            """
            SELECT id
            FROM (
                SELECT id,
                       ROW_NUMBER() OVER (
                         PARTITION BY question_id
                         ORDER BY created_at DESC
                       ) AS rn
                FROM evaluation_jobs
                WHERE status IN ('QUEUED', 'PROCESSING')
            ) ranked
            WHERE rn > 1
            """
        ).fetchall()
        cancelled_dupes = 0
        for row in dupes:
            conn.execute(
                """
                UPDATE evaluation_jobs
                SET status = 'CANCELLED',
                    lease_owner = NULL,
                    lease_expires_at = NULL,
                    next_attempt_at = NULL,
                    updated_at = NOW(),
                    error = jsonb_build_object(
                      'code', 'SUPERSEDED',
                      'message', 'Superseded while switching evaluator to Gemini'
                    )
                WHERE id = %s
                """,
                (row["id"],),
            )
            cancelled_dupes += 1

        # Requeue ERROR/BLOCKED/CANCELLED/PROCESSING onto a single Gemini job path.
        rows = conn.execute(
            """
            SELECT DISTINCT ON (q.id)
                   j.id, j.question_id, j.question_version_id, v.content_hash, j.payload, j.status
            FROM questions q
            JOIN evaluation_jobs j ON j.question_id = q.id
            JOIN question_versions v ON v.id = j.question_version_id
            WHERE q.review_status IN ('AI_CHECKING', 'DRAFT')
              AND q.evaluation_status IN (
                    'QUEUED', 'PROCESSING', 'ERROR', 'BLOCKED',
                    'INSUFFICIENT_EVIDENCE', 'CANCELLED', 'NOT_STARTED'
                  )
            ORDER BY q.id, j.created_at DESC
            """
        ).fetchall()

        updated = 0
        for row in rows:
            payload = dict(row["payload"] or {})
            material = "|".join(
                [str(row["question_version_id"]), str(row["content_hash"] or ""), "gemini"]
            )
            payload["dedupe_key"] = hashlib.sha256(material.encode("utf-8")).hexdigest()
            # Worker restores model_snapshot from payload, not only the column.
            payload["model_snapshot"] = snap
            payload["evaluator_model_code"] = "gemini"
            payload["fallback_model_snapshot"] = None
            # Avoid unique conflicts with any leftover active row that already has this key.
            conn.execute(
                """
                UPDATE evaluation_jobs
                SET status = 'CANCELLED',
                    lease_owner = NULL,
                    lease_expires_at = NULL,
                    next_attempt_at = NULL,
                    updated_at = NOW()
                WHERE status IN ('QUEUED', 'PROCESSING')
                  AND payload->>'dedupe_key' = %s
                  AND id <> %s
                """,
                (payload["dedupe_key"], row["id"]),
            )
            conn.execute(
                """
                UPDATE evaluation_jobs
                SET evaluator_model_code = 'gemini',
                    model_snapshot = %s,
                    payload = %s,
                    status = 'QUEUED',
                    lease_owner = NULL,
                    lease_expires_at = NULL,
                    next_attempt_at = NOW(),
                    error = NULL,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (Jsonb(snap), Jsonb(payload), row["id"]),
            )
            conn.execute(
                """
                UPDATE questions
                SET evaluation_status = 'QUEUED',
                    review_status = 'AI_CHECKING',
                    ai_check_label = NULL,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (row["question_id"],),
            )
            updated += 1

        counts = conn.execute(
            """
            SELECT status, model_snapshot->>'runtime' AS runtime, COUNT(*) AS n
            FROM evaluation_jobs
            WHERE status IN ('QUEUED', 'PROCESSING', 'ERROR', 'COMPLETED')
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        ).fetchall()
        qcounts = conn.execute(
            """
            SELECT review_status, evaluation_status, COUNT(*) AS n
            FROM questions
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        ).fetchall()

    print(
        json.dumps(
            {
                "cancelled_dupes": cancelled_dupes,
                "updated": updated,
                "model": snap.get("model_name"),
                "jobs": [dict(row) for row in counts],
                "questions": [dict(row) for row in qcounts],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
