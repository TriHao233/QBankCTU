"""QBankCTU V3 Local API / SSE / Queue Contention Load Test (Locust 2.32.10).

Measures realistic Demo-profile concurrency (10-15 concurrent browser users hitting health,
subjects, documents, questions, official bank, exams, and job status endpoints) WITHOUT
launching parallel GPU LLM inferences (strictly honoring Demo single-GPU constraint!).
"""
from __future__ import annotations

import os
import itertools
import json

from locust import HttpUser, between, task

ACCESS_TOKEN = os.environ.get("QBANK_LOCUST_TOKEN", "")
SUBJECT_ID = os.environ.get("QBANK_LOCUST_SUBJECT_ID", "subj-ct177")


IDENTITIES = itertools.cycle(json.loads(os.environ.get("QBANK_IDENTITIES", "[]")))


class QBankV3BrowserUser(HttpUser):
    wait_time = between(0.15, 0.5)

    def on_start(self) -> None:
        self.identity = next(IDENTITIES, {"access": ACCESS_TOKEN, "subject": SUBJECT_ID})

    def _headers(self) -> dict[str, str]:
        return {"Authorization": "Bearer " + self.identity["access"]} if self.identity["access"] else {}

    @task(4)
    def get_health_ready(self) -> None:
        self.client.get("/health/ready", name="GET /health/ready")

    @task(3)
    def get_me_and_subjects(self) -> None:
        self.client.get("/api/v3/auth/me", headers=self._headers(), name="GET /api/v3/auth/me")
        self.client.get("/api/v3/subjects", headers=self._headers(), name="GET /api/v3/subjects")

    @task(3)
    def list_documents(self) -> None:
        self.client.get(f"/api/v3/documents?subject_id={self.identity['subject']}", headers=self._headers(), name="GET /api/v3/documents")

    @task(3)
    def list_questions(self) -> None:
        self.client.get(f"/api/v3/questions?subject_id={self.identity['subject']}", headers=self._headers(), name="GET /api/v3/questions")

    @task(2)
    def list_official_bank(self) -> None:
        self.client.get(f"/api/v3/question-bank?subject_id={self.identity['subject']}", headers=self._headers(), name="GET /api/v3/question-bank")

    @task(2)
    def list_exams_and_jobs(self) -> None:
        self.client.get(f"/api/v3/exams?subject_id={self.identity['subject']}", headers=self._headers(), name="GET /api/v3/exams")
        self.client.get("/api/v3/jobs", headers=self._headers(), name="GET /api/v3/jobs")

    @task(1)
    def terminal_stream(self) -> None:
        job = self.identity.get("job")
        if not job:
            return
        self.client.get(f"/api/v3/jobs/{job}", headers=self._headers(), name="GET /api/v3/jobs/:id")
        with self.client.get(f"/api/v3/jobs/{job}/events", headers=self._headers(), timeout=10,
                             name="GET /api/v3/jobs/:id/events (replay)", catch_response=True) as response:
            if response.status_code != 200 or response.content is None or b'"is_terminal": true' not in response.content:
                response.failure("terminal event absent")
