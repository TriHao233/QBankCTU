"""Re-upload scan PDF with higher OCR quality, chunk/index, then generate questions."""

from __future__ import annotations

import json
import time
from pathlib import Path

import requests

API = "http://127.0.0.1:8000/api/v1"
SUBJECT_ID = "6aea0f1803182667211d0be7"
SCAN = Path("/app/data/inputs/golden-corpus/pdf-born-digital/test_ocr_picture.pdf")


def login() -> str:
    response = requests.post(
        f"{API}/auth/demo-login",
        json={"username": "reviewer", "password": "reviewer"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["demo_token"]


def wait_ocr(token: str, job_id: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    while True:
        payload = requests.get(f"{API}/ocr/status/{job_id}", headers=headers, timeout=30).json()
        status = str(payload.get("status") or "").lower()
        if status in {"completed", "failed", "cancelled"}:
            return payload
        time.sleep(1)


def main() -> int:
    token = login()
    headers = {"Authorization": f"Bearer {token}"}
    with SCAN.open("rb") as handle:
        upload = requests.post(
            f"{API}/documents/upload",
            headers=headers,
            files={"file": (SCAN.name, handle, "application/pdf")},
            data={"subject_id": SUBJECT_ID},
            timeout=120,
        )
    upload.raise_for_status()
    document_id = upload.json()["document_id"]
    job_id = upload.json()["job_id"]
    print({"document_id": document_id, "job_id": job_id}, flush=True)
    ocr = wait_ocr(token, job_id)
    print({"ocr_status": ocr.get("status"), "stats": ocr.get("stats")}, flush=True)
    if str(ocr.get("status") or "").lower() != "completed":
        return 1
    chunk = requests.post(
        f"{API}/chunk/document",
        headers={**headers, "Content-Type": "application/json"},
        json={"document_id": document_id},
        timeout=1800,
    )
    chunk.raise_for_status()
    print({"chunk_total": chunk.json().get("total_chunks")}, flush=True)

    subjects = requests.get(f"{API}/catalog/subjects", headers=headers, timeout=30).json()
    subject = next(item for item in subjects if item["id"] == SUBJECT_ID)
    clo2 = next(item for item in subject["learning_outcomes"] if item.get("clo_code") == "CLO2")
    started = time.perf_counter()
    gen = requests.post(
        f"{API}/generate/questions",
        headers={**headers, "Content-Type": "application/json"},
        json={
            "document_id": document_id,
            "bloom_level": "2_hieu",
            "difficulty": "de",
            "question_type": "trac_nghiem",
            "num_questions": 3,
            "primary_clo_id": clo2["id"],
            "run_mode": "NOW",
            "instruction": "Sinh câu hỏi khái niệm ADT/ngăn xếp/hàng đợi từ đoạn Nội dung rõ ràng.",
            "question_plan": [
                {
                    "question_type": "trac_nghiem",
                    "bloom_level": "2_hieu",
                    "difficulty": "de",
                    "num_questions": 3,
                    "primary_clo_id": clo2["id"],
                    "content_mode": "general",
                }
            ],
        },
        timeout=60,
    )
    gen.raise_for_status()
    gen_job = gen.json()["job_id"]
    print({"gen_job": gen_job}, flush=True)
    while True:
        status = requests.get(f"{API}/generate/status/{gen_job}", headers=headers, timeout=30).json()
        state = str(status.get("status") or "").lower()
        if state in {"completed", "failed", "cancelled"}:
            wall = time.perf_counter() - started
            data = status.get("data") or []
            summary = status.get("summary") or []
            rejected = 0
            for item in summary:
                rejected += int(item.get("format_rejected_count") or 0)
                rejected += int(item.get("grounding_rejected_count") or 0)
                rejected += int(item.get("clarity_rejected_count") or 0)
            print(
                json.dumps(
                    {
                        "status": state,
                        "accepted": len(data),
                        "rejected": rejected,
                        "fail_rate": round(rejected / max(len(data) + rejected, 1), 3),
                        "wall_s": round(wall, 2),
                        "sec_per_accepted": round(wall / max(len(data), 1), 3),
                        "samples": [
                            {
                                "question": (q.get("question") or "")[:160],
                                "clo_codes": q.get("clo_codes"),
                            }
                            for q in data[:3]
                        ],
                        "error": status.get("error_message"),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                flush=True,
            )
            return 0 if state == "completed" and len(data) >= 3 and rejected / max(len(data) + rejected, 1) <= 0.1 else 1
        time.sleep(1.5)


if __name__ == "__main__":
    raise SystemExit(main())
