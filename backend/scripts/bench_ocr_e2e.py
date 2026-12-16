"""Upload golden PDFs as reviewer and report OCR (+ chunk/index) seconds/page."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

API = "http://127.0.0.1:8000/api/v1"
SUBJECT_ID = "6aea0f1803182667211d0be7"
INPUT_DIR = Path("/app/data/inputs/golden-corpus/pdf-born-digital")
TARGETS = {
    "test_ocr_picture.pdf": 2.0,  # scan first (fast feedback)
    "cau_truc_du_lieu.pdf": 1.0,  # born-digital text
}


def login() -> str:
    response = requests.post(
        f"{API}/auth/demo-login",
        json={"username": "reviewer", "password": "reviewer"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["demo_token"]


def upload(token: str, path: Path) -> tuple[str, str]:
    with path.open("rb") as handle:
        response = requests.post(
            f"{API}/documents/upload",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": (path.name, handle, "application/pdf")},
            data={"subject_id": SUBJECT_ID},
            timeout=120,
        )
    response.raise_for_status()
    payload = response.json()
    return payload["document_id"], payload["job_id"]


def wait_ocr(token: str, job_id: str, timeout_s: float = 1800) -> dict:
    deadline = time.time() + timeout_s
    headers = {"Authorization": f"Bearer {token}"}
    last = {}
    while time.time() < deadline:
        response = requests.get(f"{API}/ocr/status/{job_id}", headers=headers, timeout=30)
        if response.status_code == 404:
            raise RuntimeError(f"OCR job {job_id} not found")
        response.raise_for_status()
        last = response.json()
        # Flat payload from /ocr/status/{job_id}
        status = str(last.get("status") or "").lower()
        if status in {"completed", "failed", "cancelled"}:
            return last
        time.sleep(1.0)
    raise TimeoutError(f"OCR job {job_id} timed out; last={last}")


def start_chunk(token: str, document_id: str) -> dict:
    response = requests.post(
        f"{API}/chunk/document",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"document_id": document_id},
        timeout=1800,
    )
    response.raise_for_status()
    return response.json()


def main() -> int:
    token = login()
    report = []
    for name, target in TARGETS.items():
        path = INPUT_DIR / name
        print(f"=== {name} ===", flush=True)
        started = time.perf_counter()
        document_id, job_id = upload(token, path)
        print(f"uploaded document_id={document_id} job_id={job_id}", flush=True)
        ocr_payload = wait_ocr(token, job_id)
        ocr_elapsed = time.perf_counter() - started
        stats = ocr_payload.get("stats") or {}
        pages = int(stats.get("page_count") or stats.get("total_pages") or stats.get("total_units") or 0)
        processing_time = float(stats.get("processing_time") or ocr_elapsed)
        per_page = processing_time / max(pages, 1)
        status = str(ocr_payload.get("status") or "").lower()

        chunk_info = None
        chunk_elapsed = None
        chunk_error = None
        if status == "completed":
            try:
                chunk_started = time.perf_counter()
                chunk_info = start_chunk(token, document_id)
                chunk_elapsed = time.perf_counter() - chunk_started
            except Exception as exc:
                chunk_error = str(exc)

        item = {
            "file": name,
            "document_id": document_id,
            "job_id": job_id,
            "ocr_status": status,
            "pages": pages,
            "ocr_pages": stats.get("ocr_page_count"),
            "easyocr_pages": stats.get("easyocr_page_count"),
            "docling_pages": stats.get("docling_page_count"),
            "hard_ocr_engine": stats.get("hard_ocr_engine"),
            "ocr_wall_s": round(ocr_elapsed, 2),
            "ocr_processing_time_s": processing_time,
            "ocr_sec_per_page": round(per_page, 3),
            "target_sec_per_page": target,
            "ocr_pass": bool(pages) and per_page <= target and status == "completed",
            "chunk_total_chunks": None if not isinstance(chunk_info, dict) else chunk_info.get("total_chunks"),
            "chunk_index_wall_s": None if chunk_elapsed is None else round(chunk_elapsed, 2),
            "chunk_error": chunk_error,
            "timings_ms": stats.get("timings_ms") or {},
            "error": ocr_payload.get("error_message"),
        }
        report.append(item)
        print(json.dumps(item, ensure_ascii=False, indent=2), flush=True)
    failed = [item for item in report if not item["ocr_pass"]]
    print(json.dumps({"ok": not failed, "failed": [item["file"] for item in failed]}, ensure_ascii=False), flush=True)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
