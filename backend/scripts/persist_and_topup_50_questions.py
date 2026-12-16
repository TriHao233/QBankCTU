"""Top up missing generation batches, then persist NOW-mode results into reviewer question bank."""

from __future__ import annotations

import json
import sys
import time
from typing import Any

import requests

API = "http://127.0.0.1:8000/api/v1"
SUBJECT_ID = "6aea0f1803182667211d0be7"

INSTRUCTION = (
    "Chỉ sinh câu hỏi lý thuyết/kỹ thuật bám CONTEXT: khái niệm, đặc điểm, nguyên tắc, "
    "phép toán, độ phức tạp hoặc ứng dụng đúng nội dung. Cấm hỏi mục tiêu chương, "
    "yêu cầu học, bố cục tài liệu hay cụm 'sinh viên cần nắm vững'. Evidence-first."
)

# Already completed successfully in the prior run.
EXISTING_JOBS = [
    "6aea649b6019c9cb02e2e289",  # CTU_01 6
    "6aea68a27a7d6db2a726d41e",  # CTU_02 6
    "6aea696f7a7d6db2a726d41f",  # CTU_03 5
    "6aea6d087a7d6db2a726d421",  # CTU_05 6
    "6aea6e907a7d6db2a726d422",  # CTU_06 5
    "6aea702a7a7d6db2a726d423",  # CTU_08 5
    "6aea70d97a7d6db2a726d424",  # GiaoTrinh 6
]

TOPUP_BATCHES: list[dict[str, Any]] = [
    {
        "document_id": "6aea630e6019c9cb02e2df44",
        "name": "CTU_04_DoPhucTapGiaiThuat.pdf",
        "clo_code": "CLO1",
        "bloom_level": "2_hieu",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 6,
        "target_heading": "Độ phức tạp",
    },
    {
        "document_id": "6aea626d6019c9cb02e2db20",
        "name": "CTDL_TomTat_OnTap.docx",
        "clo_code": "CLO4",
        "bloom_level": "2_hieu",
        "difficulty": "de",
        "question_type": "dung_sai",
        "num_questions": 5,
        "target_heading": None,
    },
]


class Auth:
    def __init__(self) -> None:
        self.token = self.login()

    @staticmethod
    def login() -> str:
        response = requests.post(
            f"{API}/auth/demo-login",
            json={"username": "reviewer", "password": "reviewer"},
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["demo_token"]

    def refresh(self) -> None:
        self.token = self.login()

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}

    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        timeout = kwargs.pop("timeout", 120)
        url = f"{API}{path}"
        response = requests.request(method, url, headers=self.headers(), timeout=timeout, **kwargs)
        if response.status_code == 401:
            self.refresh()
            response = requests.request(method, url, headers=self.headers(), timeout=timeout, **kwargs)
        return response


def clo_map(auth: Auth) -> dict[str, dict[str, Any]]:
    response = auth.request("GET", "/catalog/subjects", timeout=60)
    response.raise_for_status()
    subject = next(item for item in response.json() if item.get("id") == SUBJECT_ID)
    return {
        str(item.get("clo_code")): item
        for item in (subject.get("learning_outcomes") or [])
        if item.get("clo_code")
    }


def wait_job(auth: Auth, job_id: str, timeout_s: float = 7200) -> dict[str, Any]:
    deadline = time.time() + timeout_s
    last: dict[str, Any] = {}
    while time.time() < deadline:
        try:
            response = auth.request("GET", f"/generate/status/{job_id}", timeout=120)
            if response.status_code == 404:
                response = auth.request("GET", f"/generate/jobs/{job_id}", timeout=120)
            response.raise_for_status()
            last = response.json()
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as exc:
            print(f"  job={job_id} poll_retry={type(exc).__name__}", flush=True)
            time.sleep(8)
            continue
        status = str(last.get("status") or "").lower()
        progress = last.get("progress") or {}
        print(
            f"  job={job_id} status={status} done={progress.get('completed')}/{progress.get('total')}",
            flush=True,
        )
        if status in {"completed", "failed", "cancelled", "dead_letter"}:
            return last
        time.sleep(6)
    raise TimeoutError(f"job {job_id} timed out; last={last}")


def enqueue(auth: Auth, batch: dict[str, Any], clo_id: str) -> str:
    n = int(batch["num_questions"])
    payload: dict[str, Any] = {
        "document_id": batch["document_id"],
        "bloom_level": batch["bloom_level"],
        "difficulty": batch["difficulty"],
        "question_type": batch["question_type"],
        "num_questions": n,
        "primary_clo_id": clo_id,
        "run_mode": "NOW",
        "instruction": INSTRUCTION,
        "question_plan": [
            {
                "question_type": batch["question_type"],
                "bloom_level": batch["bloom_level"],
                "difficulty": batch["difficulty"],
                "num_questions": n,
                "primary_clo_id": clo_id,
                "content_mode": "general",
            }
        ],
    }
    if batch.get("target_heading"):
        payload["target_heading"] = batch["target_heading"]
    response = auth.request("POST", "/generate/questions", json=payload, timeout=60)
    if response.status_code >= 400:
        raise RuntimeError(f"enqueue {batch['name']}: {response.status_code} {response.text[:800]}")
    body = response.json()
    return str(body.get("job_id") or body.get("id"))


def bloom_number(value: Any) -> int | None:
    try:
        return int(str(value or "").split("_", 1)[0])
    except ValueError:
        return None


def collect_questions(auth: Auth, job_ids: list[str]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    for job_id in job_ids:
        response = auth.request("GET", f"/generate/status/{job_id}", timeout=120)
        response.raise_for_status()
        body = response.json()
        status = str(body.get("status") or "").lower()
        data = body.get("data") if isinstance(body.get("data"), list) else []
        print(json.dumps({"job_id": job_id, "status": status, "count": len(data)}, ensure_ascii=False), flush=True)
        if status == "completed":
            collected.extend(data)
    return collected


def persist_question(auth: Auth, question: dict[str, Any], *, submit: bool) -> dict[str, Any]:
    clo_ids = [str(item) for item in (question.get("clo_ids") or []) if item]
    primary = question.get("primary_clo_id")
    if primary and str(primary) not in clo_ids:
        clo_ids = [str(primary), *clo_ids]
    payload = {
        "content": str(question.get("question") or "").strip(),
        "question_type": question.get("question_type") or "trac_nghiem",
        "bloom_level": bloom_number(question.get("bloom_level")),
        "difficulty": question.get("difficulty") or None,
        "question_data": {
            "options": question.get("options"),
            "correct_answer": question.get("correct_answer"),
            "explanation": question.get("explanation"),
            "model_source_context": question.get("source_context"),
            "source_keywords": question.get("source_keywords") or [],
            "false_mutation": question.get("false_mutation"),
            "validation_warnings": question.get("validation_warnings") or [],
        },
        "document_id": question.get("document_id"),
        "source_chunk_ids": question.get("source_chunk_ids") or [],
        "clo_ids": clo_ids,
        "generation_run_id": question.get("generation_run_id"),
    }
    create = auth.request("POST", "/questions", json=payload, timeout=60)
    if create.status_code >= 400:
        return {"ok": False, "error": f"create {create.status_code}: {create.text[:400]}", "stem": payload["content"][:120]}
    created = create.json()
    question_id = created.get("id")
    result: dict[str, Any] = {
        "ok": True,
        "id": question_id,
        "question_code": created.get("question_code"),
        "review_status": created.get("review_status"),
        "stem": payload["content"][:120],
    }
    if submit and question_id:
        submit_resp = auth.request("POST", f"/questions/{question_id}/submit-review", json={}, timeout=60)
        if submit_resp.status_code >= 400:
            result["submit_error"] = f"{submit_resp.status_code}: {submit_resp.text[:300]}"
        else:
            submitted = submit_resp.json()
            result["review_status"] = submitted.get("review_status")
    return result


def main() -> int:
    auth = Auth()
    clos = clo_map(auth)
    job_ids = list(EXISTING_JOBS)

    for index, batch in enumerate(TOPUP_BATCHES, start=1):
        clo = clos[batch["clo_code"]]
        print(
            f"=== topup [{index}/{len(TOPUP_BATCHES)}] {batch['name']} n={batch['num_questions']} ===",
            flush=True,
        )
        started = time.perf_counter()
        try:
            job_id = enqueue(auth, batch, str(clo["id"]))
            result = wait_job(auth, job_id)
            data = result.get("data") if isinstance(result.get("data"), list) else []
            print(
                json.dumps(
                    {
                        "job_id": job_id,
                        "status": result.get("status"),
                        "returned": len(data),
                        "wall_s": round(time.perf_counter() - started, 1),
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            if str(result.get("status") or "").lower() == "completed":
                job_ids.append(job_id)
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), flush=True)

    print("=== collect generated candidates ===", flush=True)
    questions = collect_questions(auth, job_ids)
    print(json.dumps({"candidates": len(questions)}, ensure_ascii=False), flush=True)

    # Cap around 50 if more were produced.
    target = questions[:50]
    print(f"=== persist {len(target)} questions (create + submit-review) ===", flush=True)
    persisted = []
    for index, question in enumerate(target, start=1):
        # Refresh periodically; demo tokens expire on long runs.
        if index == 1 or index % 10 == 0:
            auth.refresh()
        item = persist_question(auth, question, submit=True)
        persisted.append(item)
        print(json.dumps({"index": index, **item}, ensure_ascii=False), flush=True)
        time.sleep(0.2)

    ok = sum(1 for item in persisted if item.get("ok"))
    submitted = sum(1 for item in persisted if item.get("review_status") in {"AI_CHECKING", "PENDING", "APPROVED"})
    final = {
        "candidates": len(questions),
        "attempted_persist": len(target),
        "persisted_ok": ok,
        "submitted_or_checking": submitted,
        "failed": [item for item in persisted if not item.get("ok")][:10],
    }
    print(json.dumps(final, ensure_ascii=False, indent=2), flush=True)
    return 0 if ok >= 40 else 1


if __name__ == "__main__":
    raise SystemExit(main())
