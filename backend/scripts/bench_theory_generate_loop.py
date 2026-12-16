"""Loop generation until accepted questions are format-valid and pedagogically theoretical."""

from __future__ import annotations

import json
import re
import sys
import time
from typing import Any

import requests

from modules.generation.postprocessing import validate_pedagogical_value

API = "http://127.0.0.1:8000/api/v1"
SUBJECT_ID = "6aea0f1803182667211d0be7"
DOCUMENT_ID = "6aea2e30c4e4a38de4c84283"  # cau_truc_du_lieu.pdf
MAX_ATTEMPTS = 4
REQUESTED = 4

OBJECTIVE_STEM = re.compile(
    r"(?i)sau\s+khi\s+học\s+xong|mục\s*tiêu|phần\s+chính\s+của\s+chương|"
    r"sinh\s+viên\s+(?:cần|phải)\s+(?:đạt|nắm)|nắm\s+vững\s+vấn\s+đề"
)


def login() -> str:
    response = requests.post(
        f"{API}/auth/demo-login",
        json={"username": "reviewer", "password": "reviewer"},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["demo_token"]


def clo_by_code(token: str, code: str) -> dict[str, Any]:
    response = requests.get(
        f"{API}/catalog/subjects",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    response.raise_for_status()
    subject = next(item for item in response.json() if item.get("id") == SUBJECT_ID)
    return next(item for item in subject.get("learning_outcomes") or [] if item.get("clo_code") == code)


def wait_job(token: str, job_id: str, timeout_s: float = 1800) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    deadline = time.time() + timeout_s
    last: dict[str, Any] = {}
    while time.time() < deadline:
        response = requests.get(f"{API}/generate/status/{job_id}", headers=headers, timeout=30)
        if response.status_code == 404:
            response = requests.get(f"{API}/generate/jobs/{job_id}", headers=headers, timeout=30)
        response.raise_for_status()
        last = response.json()
        status = str(last.get("status") or (last.get("job") or {}).get("status") or "").lower()
        if status in {"completed", "failed", "cancelled", "dead_letter"}:
            return last
        time.sleep(1.5)
    raise TimeoutError(f"job {job_id} timed out; last={last}")


def enqueue(token: str, clo_id: str) -> str:
    payload = {
        "document_id": DOCUMENT_ID,
        "bloom_level": "2_hieu",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": REQUESTED,
        "primary_clo_id": clo_id,
        "run_mode": "NOW",
        "target_heading": "Ngăn xếp",
        "instruction": (
            "Chỉ sinh câu hỏi lý thuyết về khái niệm, đặc điểm, nguyên tắc (LIFO) hoặc phép toán "
            "của ngăn xếp/ADT trong CONTEXT. Cấm hỏi mục tiêu chương, tổng kết yêu cầu học, "
            "hoặc bố cục tài liệu. Không dùng cụm 'sinh viên cần nắm vững'. "
            "Evidence-first từ đoạn định nghĩa/phép toán, không lấy đoạn Mục tiêu."
        ),
        "question_plan": [
            {
                "question_type": "trac_nghiem",
                "bloom_level": "2_hieu",
                "difficulty": "trung_binh",
                "num_questions": REQUESTED,
                "primary_clo_id": clo_id,
                "content_mode": "general",
            }
        ],
    }
    response = requests.post(
        f"{API}/generate/questions",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"{response.status_code}: {response.text[:800]}")
    body = response.json()
    return str(body.get("job_id") or body.get("id"))


def evaluate(questions: list[dict[str, Any]]) -> dict[str, Any]:
    accepted = []
    rejected = []
    for item in questions:
        question = str(item.get("question") or "")
        ped_errors = validate_pedagogical_value(item, candidate_index=1)
        stem_bad = bool(OBJECTIVE_STEM.search(question))
        if ped_errors or stem_bad:
            rejected.append(
                {
                    "question": question[:160],
                    "codes": [error.code for error in ped_errors]
                    + (["STEM_OBJECTIVE"] if stem_bad else []),
                }
            )
            continue
        # Minimal structure checks for MCQ preview payloads.
        options = item.get("options") or {}
        if not isinstance(options, dict) or len(options) < 2:
            rejected.append({"question": question[:160], "codes": ["BAD_OPTIONS"]})
            continue
        if not str(item.get("correct_answer") or "").strip():
            rejected.append({"question": question[:160], "codes": ["NO_ANSWER"]})
            continue
        if not str(item.get("source_context") or "").strip():
            rejected.append({"question": question[:160], "codes": ["NO_EVIDENCE"]})
            continue
        accepted.append(
            {
                "question": question[:180],
                "bloom_level": item.get("bloom_level"),
                "correct_answer": item.get("correct_answer"),
                "source_context": str(item.get("source_context") or "")[:140],
            }
        )
    produced = len(accepted) + len(rejected)
    return {
        "accepted": accepted,
        "rejected": rejected,
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "fail_rate": round((len(rejected) / produced) if produced else 1.0, 3),
        "ok": len(accepted) >= max(3, int(0.75 * REQUESTED)) and len(rejected) == 0,
    }


def main() -> int:
    token = login()
    clo2 = clo_by_code(token, "CLO2")
    print(json.dumps({"clo2": {"id": clo2.get("id"), "description": clo2.get("description")}}, ensure_ascii=False), flush=True)

    history = []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"=== attempt {attempt}/{MAX_ATTEMPTS} ===", flush=True)
        started = time.perf_counter()
        job_id = enqueue(token, clo2["id"])
        result = wait_job(token, job_id)
        wall = time.perf_counter() - started
        questions = result.get("data") or []
        if not isinstance(questions, list):
            questions = []
        verdict = evaluate(questions)
        record = {
            "attempt": attempt,
            "job_id": job_id,
            "status": result.get("status"),
            "wall_s": round(wall, 2),
            "returned": len(questions),
            "accepted_count": verdict["accepted_count"],
            "rejected_count": verdict["rejected_count"],
            "fail_rate": verdict["fail_rate"],
            "ok": verdict["ok"],
            "accepted_samples": verdict["accepted"][:4],
            "rejected_samples": verdict["rejected"][:4],
            "summary": result.get("summary"),
        }
        history.append(record)
        print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
        if verdict["ok"]:
            print(json.dumps({"success": True, "attempts": attempt, "history": history}, ensure_ascii=False, indent=2), flush=True)
            return 0

    print(json.dumps({"success": False, "attempts": MAX_ATTEMPTS, "history": history}, ensure_ascii=False, indent=2), flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
