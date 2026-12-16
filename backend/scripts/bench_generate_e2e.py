"""Generate questions from indexed docs as reviewer; report timing and fail rate."""

from __future__ import annotations

import json
import sys
import time
from typing import Any

import requests

API = "http://127.0.0.1:8000/api/v1"
SUBJECT_ID = "6aea0f1803182667211d0be7"
DOCS = {
    "cau_truc_du_lieu.pdf": "6aea2e30c4e4a38de4c84283",
    "test_ocr_picture.pdf": "6aea2ee1c4e4a38de4c84668",
}


def login() -> str:
    response = requests.post(
        f"{API}/auth/demo-login",
        json={"username": "reviewer", "password": "reviewer"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["demo_token"]


def subject_clos(token: str) -> list[dict[str, Any]]:
    response = requests.get(f"{API}/catalog/subjects", headers={"Authorization": f"Bearer {token}"}, timeout=30)
    response.raise_for_status()
    subjects = response.json()
    subject = next(item for item in subjects if item.get("id") == SUBJECT_ID)
    return list(subject.get("learning_outcomes") or [])


def wait_job(token: str, job_id: str, timeout_s: float = 1800) -> dict[str, Any]:
    deadline = time.time() + timeout_s
    headers = {"Authorization": f"Bearer {token}"}
    last: dict[str, Any] = {}
    while time.time() < deadline:
        response = requests.get(f"{API}/generate/status/{job_id}", headers=headers, timeout=30)
        if response.status_code == 404:
            # Compatibility path used by some clients.
            response = requests.get(f"{API}/generate/jobs/{job_id}", headers=headers, timeout=30)
        response.raise_for_status()
        last = response.json()
        status = str(last.get("status") or (last.get("job") or {}).get("status") or "").lower()
        if status in {"completed", "failed", "cancelled", "dead_letter"}:
            return last
        time.sleep(1.5)
    raise TimeoutError(f"generation job {job_id} timed out; last={last}")


def enqueue(token: str, payload: dict[str, Any]) -> str:
    response = requests.post(
        f"{API}/generate/questions",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"{response.status_code}: {response.text[:800]}")
    body = response.json()
    return str(body.get("job_id") or body.get("id") or body.get("generation_job_id"))


def summarize(name: str, requested: int, result: dict[str, Any], wall_s: float) -> dict[str, Any]:
    metrics = result.get("metrics") or {}
    questions = result.get("data") or []
    plan_summary = result.get("summary") or []
    accepted = len(questions) if isinstance(questions, list) else 0
    rejected = 0
    for item in plan_summary if isinstance(plan_summary, list) else []:
        rejected += int(item.get("format_rejected_count") or 0)
        rejected += int(item.get("grounding_rejected_count") or 0)
        rejected += int(item.get("clarity_rejected_count") or 0)
        rejected += int(item.get("duplicate_rejected_count") or 0)
    if not rejected:
        rejected = int(metrics.get("rejected_count") or 0)
    produced = accepted + rejected
    fail_rate = (rejected / produced) if produced else (1.0 if str(result.get("status") or "").lower() != "completed" else 0.0)
    shortfall = max(requested - accepted, 0)
    sec_per = wall_s / max(accepted, 1)
    return {
        "file": name,
        "status": result.get("status"),
        "requested": requested,
        "accepted": accepted,
        "rejected": rejected,
        "shortfall": shortfall,
        "fail_rate": round(fail_rate, 3),
        "wall_s": round(wall_s, 2),
        "sec_per_accepted": round(sec_per, 3),
        "metrics": metrics,
        "plan_summary": plan_summary,
        "progress": result.get("progress"),
        "error": result.get("error_message"),
        "sample_questions": [
            {
                "question": (q.get("question") or "")[:180],
                "clo_codes": q.get("clo_codes"),
                "bloom_level": q.get("bloom_level"),
                "question_type": q.get("question_type"),
                "difficulty": q.get("difficulty"),
            }
            for q in (questions[:3] if isinstance(questions, list) else [])
        ],
    }


def main() -> int:
    # Warm Ollama
    print("warming ollama...", flush=True)
    warm = requests.post(
        "http://host.docker.internal:11434/api/generate",
        json={
            "model": "qwen3:8b",
            "prompt": "Return only JSON: {\"ok\":true}",
            "stream": False,
            "think": False,
            "options": {"num_predict": 32, "temperature": 0},
            "keep_alive": "30m",
        },
        timeout=180,
    )
    print({"warm_status": warm.status_code, "warm_chars": len((warm.json() or {}).get("response") or "")}, flush=True)

    token = login()
    clos = subject_clos(token)
    clo1 = next(item for item in clos if item.get("clo_code") == "CLO1")
    clo2 = next(item for item in clos if item.get("clo_code") == "CLO2")
    print(
        json.dumps(
            {
                "clo1": {"id": clo1.get("id"), "bloom_target": clo1.get("bloom_target"), "description": clo1.get("description")},
                "clo2": {"id": clo2.get("id"), "bloom_target": clo2.get("bloom_target"), "description": clo2.get("description")},
            },
            ensure_ascii=False,
        ),
        flush=True,
    )

    plans = [
        (
            "cau_truc_du_lieu.pdf",
            {
                "document_id": DOCS["cau_truc_du_lieu.pdf"],
                "bloom_level": "2_hieu",
                "difficulty": "trung_binh",
                "question_type": "trac_nghiem",
                "num_questions": 6,
                "primary_clo_id": clo1["id"],
                "run_mode": "NOW",
                "instruction": (
                    "Ưu tiên CLO được chỉ định. Evidence-first: copy nguyên văn một câu "
                    "từ Nội dung rồi mới viết câu hỏi. Không mở đầu bằng 'Theo nội dung'."
                ),
                "question_plan": [
                    {
                        "question_type": "trac_nghiem",
                        "bloom_level": "2_hieu",
                        "difficulty": "trung_binh",
                        "num_questions": 3,
                        "primary_clo_id": clo1["id"],
                        "content_mode": "general",
                    },
                    {
                        "question_type": "dung_sai",
                        "bloom_level": "2_hieu",
                        "difficulty": "de",
                        "num_questions": 2,
                        "primary_clo_id": clo2["id"],
                        "content_mode": "general",
                    },
                    {
                        "question_type": "trac_nghiem",
                        "bloom_level": "2_hieu",
                        "difficulty": "de",
                        "num_questions": 1,
                        "primary_clo_id": clo2["id"],
                        "content_mode": "general",
                    },
                ],
            },
        ),
        (
            "test_ocr_picture.pdf",
            {
                "document_id": DOCS["test_ocr_picture.pdf"],
                "bloom_level": "2_hieu",
                "difficulty": "de",
                "question_type": "trac_nghiem",
                "num_questions": 3,
                "primary_clo_id": clo2["id"],
                "run_mode": "NOW",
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
                "instruction": (
                    "CONTEXT có thể có lỗi OCR. Chỉ dùng đoạn Nội dung còn đọc được, "
                    "chép nguyên văn ngắn vào source_context; nếu không có đoạn đủ rõ thì "
                    "không bịa kiến thức ngoài."
                ),
            },
        ),
    ]

    report = []
    for name, payload in plans:
        requested = sum(item["num_questions"] for item in payload.get("question_plan") or [{"num_questions": payload["num_questions"]}])
        print(f"=== generate {name} x{requested} ===", flush=True)
        started = time.perf_counter()
        job_id = enqueue(token, payload)
        print(f"job_id={job_id}", flush=True)
        result = wait_job(token, job_id)
        wall = time.perf_counter() - started
        item = summarize(name, requested, result, wall)
        item["job_id"] = job_id
        report.append(item)
        print(json.dumps(item, ensure_ascii=False, indent=2), flush=True)

    total_req = sum(item["requested"] for item in report)
    total_acc = sum(item["accepted"] for item in report)
    total_rej = sum(item["rejected"] for item in report)
    total_wall = sum(item["wall_s"] for item in report)
    produced = total_acc + total_rej
    summary = {
        "ok": all(item["status"] and str(item["status"]).lower() == "completed" for item in report)
        and (total_rej / produced if produced else 1.0) <= 0.10
        and total_acc >= int(0.9 * total_req),
        "requested": total_req,
        "accepted": total_acc,
        "rejected": total_rej,
        "fail_rate": round((total_rej / produced) if produced else 1.0, 3),
        "sec_per_accepted": round(total_wall / max(total_acc, 1), 3),
        "target_sec_per_q": [2, 3],
        "target_fail_rate": 0.10,
    }
    print(json.dumps({"summary": summary, "runs": report}, ensure_ascii=False, indent=2), flush=True)
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
