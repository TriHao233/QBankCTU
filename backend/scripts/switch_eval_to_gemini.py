"""Retarget queued/processing evaluation jobs to Gemini and requeue failed drafts."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from typing import Any

import requests
from psycopg.types.json import Jsonb

from core.postgres import postgres_connection
from modules.generation.llm.model_registry import resolve_direct_model_snapshot

API = "http://127.0.0.1:8000/api/v1"


def gemini_snapshot() -> dict[str, Any]:
    # GEMINI snapshots are unchanged by evaluation output limits.
    return resolve_direct_model_snapshot("gemini", "QUESTION_EVALUATION")


def dedupe_key(version_id: str, content_hash: str | None, model_code: str) -> str:
    material = "|".join([str(version_id), str(content_hash or ""), model_code.strip().lower()])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def switch_active_jobs() -> dict[str, Any]:
    snapshot = gemini_snapshot()
    with postgres_connection() as conn:
        rows = conn.execute(
            """
            SELECT j.id, j.status, j.question_version_id, j.payload,
                   v.content_hash
            FROM evaluation_jobs j
            JOIN question_versions v ON v.id = j.question_version_id
            WHERE j.status IN ('QUEUED', 'PROCESSING')
              AND j.evaluator_model_code = 'qwen3-8b'
            FOR UPDATE OF j
            """
        ).fetchall()
        updated = 0
        for row in rows:
            payload = dict(row["payload"] or {})
            payload["dedupe_key"] = dedupe_key(
                row["question_version_id"], row["content_hash"], "gemini"
            )
            # Reset processing lease so worker picks a clean Gemini attempt.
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
                    updated_at = NOW()
                WHERE id = %s
                """,
                (Jsonb(snapshot), Jsonb(payload), row["id"]),
            )
            conn.execute(
                """
                UPDATE questions
                SET evaluation_status = 'QUEUED', updated_at = NOW()
                WHERE id = (
                    SELECT question_id FROM evaluation_jobs WHERE id = %s
                )
                """,
                (row["id"],),
            )
            updated += 1
    return {"switched_jobs": updated, "model": snapshot.get("model_name")}


def login(username: str = "reviewer") -> str:
    response = requests.post(
        f"{API}/auth/demo-login",
        json={"username": username, "password": username},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["demo_token"]


def resubmit_error_drafts(token: str) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    with postgres_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, current_version, review_status, evaluation_status
            FROM questions
            WHERE review_status = 'DRAFT' AND evaluation_status = 'ERROR'
            """
        ).fetchall()
    results = []
    for row in rows:
        qid = row["id"]
        # Clear AI-error label path by submitting again (without_ai_result not needed for fresh submit from DRAFT after create).
        response = requests.post(
            f"{API}/questions/{qid}/submit-review",
            headers=headers,
            json={},
            timeout=60,
        )
        item = {
            "id": qid,
            "status_code": response.status_code,
            "body": response.json() if response.content else None,
        }
        results.append(item)
        print(json.dumps(item, ensure_ascii=False), flush=True)
        time.sleep(0.2)
    return {"resubmitted": len(results), "results": results}


def main() -> int:
    switched = switch_active_jobs()
    print(json.dumps(switched, ensure_ascii=False), flush=True)
    # Wait briefly for demo rate-limit window if needed.
    token = None
    for attempt in range(6):
        try:
            token = login("reviewer")
            break
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"login_retry": attempt, "error": str(exc)[:200]}), flush=True)
            time.sleep(12)
    if not token:
        print(json.dumps({"warning": "could not login to resubmit drafts"}), flush=True)
        return 0
    resubmit = resubmit_error_drafts(token)
    print(json.dumps({"resubmit": resubmit}, ensure_ascii=False), flush=True)
    with postgres_connection() as conn:
        counts = conn.execute(
            """
            SELECT status, evaluator_model_code, COUNT(*) AS n
            FROM evaluation_jobs
            WHERE status IN ('QUEUED','PROCESSING','ERROR','COMPLETED')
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
                "jobs": [dict(row) for row in counts],
                "questions": [dict(row) for row in qcounts],
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
