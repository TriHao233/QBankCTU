"""Generate ~50 grounded questions from indexed tài liệu for reviewer@qbankctu.edu.vn."""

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

# Optional job ids already queued from a prior run (resume wait instead of re-enqueue).
RESUME_JOBS: dict[str, str] = {
    "6aea62d46019c9cb02e2dcb5": "6aea649b6019c9cb02e2e289",  # CTU_01
}

# READY docs from docs/tài liệu (skip syllabus / duplicates / failed OCR).
BATCHES: list[dict[str, Any]] = [
    {
        "document_id": "6aea62d46019c9cb02e2dcb5",
        "name": "CTU_01_CauTrucTuyenTinh.pdf",
        "clo_code": "CLO2",
        "bloom_level": "2_hieu",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 6,
        "target_heading": "Ngăn xếp",
    },
    {
        "document_id": "6aea62e16019c9cb02e2ddf0",
        "name": "CTU_02_CauTrucCay.pdf",
        "clo_code": "CLO2",
        "bloom_level": "2_hieu",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 6,
        "target_heading": "Cây nhị phân",
    },
    {
        "document_id": "6aea62f86019c9cb02e2ded0",
        "name": "CTU_03_CauTrucTapHop.pdf",
        "clo_code": "CLO2",
        "bloom_level": "2_hieu",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 5,
        "target_heading": "Tập hợp",
    },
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
        "document_id": "6aea632a6019c9cb02e2e00e",
        "name": "CTU_05_SapXep.pdf",
        "clo_code": "CLO5",
        "bloom_level": "3_van_dung",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 6,
        "target_heading": "Sắp xếp",
    },
    {
        "document_id": "6aea633b6019c9cb02e2e0e3",
        "name": "CTU_06_LuuTruNgoai.pdf",
        "clo_code": "CLO4",
        "bloom_level": "3_van_dung",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 5,
        "target_heading": "Lưu trữ ngoài",
    },
    {
        "document_id": "6aea63716019c9cb02e2e1ac",
        "name": "CTU_08_OnTap_C.pdf",
        "clo_code": "CLO3",
        "bloom_level": "3_van_dung",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 5,
        "target_heading": "Con trỏ",
    },
    {
        "document_id": "6aea62186019c9cb02e2d2d9",
        "name": "CTDL_GT_PTIT_GiaoTrinh.pdf",
        "clo_code": "CLO2",
        "bloom_level": "2_hieu",
        "difficulty": "trung_binh",
        "question_type": "trac_nghiem",
        "num_questions": 6,
        "target_heading": "Danh sách liên kết",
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


def login() -> str:
    response = requests.post(
        f"{API}/auth/demo-login",
        json={"username": "reviewer", "password": "reviewer"},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["demo_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def refresh_token(token_box: dict[str, str]) -> str:
    token_box["token"] = login()
    return token_box["token"]


def clo_map(token: str) -> dict[str, dict[str, Any]]:
    response = requests.get(
        f"{API}/catalog/subjects",
        headers={"Authorization": f"Bearer {token}"},
        timeout=60,
    )
    response.raise_for_status()
    subject = next(item for item in response.json() if item.get("id") == SUBJECT_ID)
    return {
        str(item.get("clo_code")): item
        for item in (subject.get("learning_outcomes") or [])
        if item.get("clo_code")
    }


def wait_job(token: str, job_id: str, timeout_s: float = 7200) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    deadline = time.time() + timeout_s
    last: dict[str, Any] = {}
    while time.time() < deadline:
        try:
            response = requests.get(f"{API}/generate/status/{job_id}", headers=headers, timeout=120)
            if response.status_code == 404:
                response = requests.get(f"{API}/generate/jobs/{job_id}", headers=headers, timeout=120)
            response.raise_for_status()
            last = response.json()
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as exc:
            print(f"  job={job_id} poll_retry={type(exc).__name__}", flush=True)
            time.sleep(8)
            continue
        status = str(last.get("status") or (last.get("job") or {}).get("status") or "").lower()
        progress = last.get("progress") or (last.get("job") or {}).get("progress")
        generated = last.get("generated_questions")
        if generated is None:
            data = last.get("data")
            generated = len(data) if isinstance(data, list) else None
        print(
            f"  job={job_id} status={status} progress={progress} generated={generated}",
            flush=True,
        )
        if status in {"completed", "failed", "cancelled", "dead_letter"}:
            return last
        time.sleep(6)
    raise TimeoutError(f"job {job_id} timed out; last={last}")


def enqueue(token: str, batch: dict[str, Any], clo_id: str) -> str:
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
    response = requests.post(
        f"{API}/generate/questions",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"enqueue {batch['name']}: {response.status_code} {response.text[:800]}")
    body = response.json()
    return str(body.get("job_id") or body.get("id"))


def main() -> int:
    total_planned = sum(int(b["num_questions"]) for b in BATCHES)
    print(
        json.dumps(
            {"planned_total": total_planned, "batches": len(BATCHES), "subject_id": SUBJECT_ID},
            ensure_ascii=False,
        ),
        flush=True,
    )
    token = login()
    clos = clo_map(token)
    report: list[dict[str, Any]] = []
    produced_total = 0

    for index, batch in enumerate(BATCHES, start=1):
        clo = clos.get(batch["clo_code"])
        if not clo:
            item = {"batch": index, "name": batch["name"], "ok": False, "error": f"missing {batch['clo_code']}"}
            report.append(item)
            print(json.dumps(item, ensure_ascii=False), flush=True)
            continue
        print(
            f"=== [{index}/{len(BATCHES)}] {batch['name']} "
            f"n={batch['num_questions']} {batch['clo_code']} {batch['bloom_level']} ===",
            flush=True,
        )
        started = time.perf_counter()
        item: dict[str, Any] = {
            "batch": index,
            "name": batch["name"],
            "document_id": batch["document_id"],
            "clo_code": batch["clo_code"],
            "requested": batch["num_questions"],
        }
        try:
            existing = RESUME_JOBS.get(str(batch["document_id"]))
            if existing:
                job_id = existing
                print(f"  resume existing job_id={job_id}", flush=True)
            else:
                job_id = enqueue(token, batch, str(clo["id"]))
            item["job_id"] = job_id
            result = wait_job(token, job_id)
            status = str(result.get("status") or "").lower()
            questions = result.get("data") if isinstance(result.get("data"), list) else []
            item.update(
                {
                    "status": status,
                    "returned": len(questions),
                    "wall_s": round(time.perf_counter() - started, 1),
                    "summary": result.get("summary"),
                    "ok": status == "completed" and len(questions) > 0,
                    "samples": [
                        {
                            "question": str(q.get("question") or "")[:140],
                            "bloom_level": q.get("bloom_level"),
                            "type": q.get("question_type"),
                        }
                        for q in questions[:2]
                    ],
                }
            )
            produced_total += len(questions)
        except Exception as exc:  # noqa: BLE001 — batch isolation for long run
            item.update(
                {
                    "ok": False,
                    "error": f"{type(exc).__name__}: {exc}",
                    "wall_s": round(time.perf_counter() - started, 1),
                }
            )
        report.append(item)
        print(json.dumps(item, ensure_ascii=False, indent=2), flush=True)

    final = {
        "planned_total": total_planned,
        "produced_total": produced_total,
        "ok_batches": sum(1 for row in report if row.get("ok")),
        "failed_batches": sum(1 for row in report if not row.get("ok")),
        "report": report,
    }
    print(json.dumps(final, ensure_ascii=False, indent=2), flush=True)
    return 0 if produced_total >= 40 else 1


if __name__ == "__main__":
    raise SystemExit(main())
