"""Retry OCR+chunk for previously failed tài liệu PDFs."""

from __future__ import annotations

import time
from pathlib import Path

import requests

API = "http://127.0.0.1:8000/api/v1"
SUBJECT = "6aea0f1803182667211d0be7"
FILES = [
    Path(r"d:\NCKH\docs\tài liệu\CTDL_GT_PTIT_BaiGiang_2016.pdf"),
    Path(r"d:\NCKH\docs\tài liệu\CTU_07_ThietKeGiaiThuat.pdf"),
]


def main() -> int:
    token = requests.post(
        f"{API}/auth/demo-login",
        json={"username": "reviewer", "password": "reviewer"},
        timeout=60,
    ).json()["demo_token"]
    headers = {"Authorization": f"Bearer {token}"}
    failed = 0
    for path in FILES:
        print(f"=== retry {path.name} ===", flush=True)
        with path.open("rb") as handle:
            response = requests.post(
                f"{API}/documents/upload",
                headers=headers,
                files={"file": (path.name, handle, "application/pdf")},
                data={"subject_id": SUBJECT},
                timeout=300,
            )
        print(response.status_code, response.text[:300], flush=True)
        response.raise_for_status()
        body = response.json()
        job_id = body["job_id"]
        document_id = body["document_id"]
        last: dict = {}
        status = ""
        for _ in range(900):
            last = requests.get(f"{API}/ocr/status/{job_id}", headers=headers, timeout=60).json()
            status = str(last.get("status") or "").lower()
            print(" ocr", status, last.get("progress"), last.get("error_message"), flush=True)
            if status in {"completed", "failed", "cancelled"}:
                break
            time.sleep(5)
        if status != "completed":
            print("FAIL OCR", path.name, last, flush=True)
            failed += 1
            continue
        chunk = requests.post(
            f"{API}/chunk/document",
            headers={**headers, "Content-Type": "application/json"},
            json={"document_id": document_id},
            timeout=1800,
        )
        print("chunk", chunk.status_code, chunk.text[:500], flush=True)
        if chunk.status_code >= 400:
            failed += 1
    print({"failed": failed}, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
