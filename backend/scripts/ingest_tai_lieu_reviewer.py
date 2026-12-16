"""Upload + OCR + chunk/index all files under docs/tài liệu for reviewer demo account."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

API = "http://127.0.0.1:8000/api/v1"
SUBJECT_ID = "6aea0f1803182667211d0be7"
SOURCE_DIR = Path(r"d:\NCKH\docs\tài liệu")
SKIP_NAMES = {"README_nguon.md"}
EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".markdown", ".txt"}


def login() -> str:
    response = requests.post(
        f"{API}/auth/demo-login",
        json={"username": "reviewer", "password": "reviewer"},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["demo_token"]


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def wait_ocr(token: str, job_id: str, timeout_s: float = 7200) -> dict:
    deadline = time.time() + timeout_s
    last: dict = {}
    while time.time() < deadline:
        response = requests.get(
            f"{API}/ocr/status/{job_id}",
            headers=headers(token),
            timeout=60,
        )
        response.raise_for_status()
        last = response.json()
        status = str(last.get("status") or "").lower()
        progress = last.get("progress")
        print(f"  ocr status={status} progress={progress}", flush=True)
        if status in {"completed", "failed", "cancelled", "quality_failed"}:
            return last
        time.sleep(5)
    raise TimeoutError(f"OCR job {job_id} timed out; last={last}")


def chunk_document(token: str, document_id: str, timeout_s: float = 3600) -> dict:
    response = requests.post(
        f"{API}/chunk/document",
        headers={**headers(token), "Content-Type": "application/json"},
        json={"document_id": document_id},
        timeout=timeout_s,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"chunk failed {response.status_code}: {response.text[:800]}")
    return response.json() if response.content else {"ok": True}


def document_ready(token: str, document_id: str) -> dict:
    response = requests.get(
        f"{API}/documents/{document_id}",
        headers=headers(token),
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def upload_file(token: str, path: Path) -> dict:
    with path.open("rb") as handle:
        response = requests.post(
            f"{API}/documents/upload",
            headers=headers(token),
            files={"file": (path.name, handle, "application/octet-stream")},
            data={"subject_id": SUBJECT_ID},
            timeout=300,
        )
    if response.status_code >= 400:
        raise RuntimeError(f"upload failed {response.status_code}: {response.text[:800]}")
    return response.json()


def main() -> int:
    if not SOURCE_DIR.is_dir():
        print(f"missing source dir: {SOURCE_DIR}", flush=True)
        return 1
    files = sorted(
        path
        for path in SOURCE_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() in EXTENSIONS
        and path.name not in SKIP_NAMES
    )
    print(json.dumps({"file_count": len(files), "files": [p.name for p in files]}, ensure_ascii=False), flush=True)
    token = login()
    report = []
    for index, path in enumerate(files, start=1):
        started = time.perf_counter()
        item = {"file": path.name, "size_bytes": path.stat().st_size}
        print(f"=== [{index}/{len(files)}] upload {path.name} ({item['size_bytes']} bytes) ===", flush=True)
        try:
            uploaded = upload_file(token, path)
            document_id = str(uploaded.get("document_id") or "")
            job_id = str(uploaded.get("job_id") or "")
            item.update({"document_id": document_id, "job_id": job_id, "upload": uploaded})
            print(f"  uploaded document_id={document_id} job_id={job_id}", flush=True)
            ocr = wait_ocr(token, job_id)
            item["ocr_status"] = ocr.get("status")
            item["ocr_error"] = ocr.get("error_message")
            if str(ocr.get("status") or "").lower() != "completed":
                item["ok"] = False
                item["wall_s"] = round(time.perf_counter() - started, 2)
                report.append(item)
                print(json.dumps(item, ensure_ascii=False), flush=True)
                continue
            print("  chunk/index...", flush=True)
            chunk_result = chunk_document(token, document_id)
            item["chunk"] = chunk_result
            doc = document_ready(token, document_id)
            processing = doc.get("current_processing") or {}
            item["document_status"] = doc.get("status")
            item["chunk_status"] = processing.get("chunk_status")
            item["index_status"] = processing.get("index_status")
            item["total_chunks"] = processing.get("total_chunks")
            item["ok"] = (
                str(item.get("ocr_status") or "").lower() == "completed"
                and str(item.get("chunk_status") or "").upper() in {"COMPLETED", "DONE", "SUCCESS"}
            ) or bool(processing.get("chunk_set_id") and processing.get("vector_collection_id"))
            item["wall_s"] = round(time.perf_counter() - started, 2)
        except Exception as exc:
            item["ok"] = False
            item["error"] = str(exc)
            item["wall_s"] = round(time.perf_counter() - started, 2)
        report.append(item)
        print(json.dumps(item, ensure_ascii=False, indent=2), flush=True)

    summary = {
        "ok": all(item.get("ok") for item in report) and bool(report),
        "total": len(report),
        "succeeded": sum(1 for item in report if item.get("ok")),
        "failed": sum(1 for item in report if not item.get("ok")),
        "items": report,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
