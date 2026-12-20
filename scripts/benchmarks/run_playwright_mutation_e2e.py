"""QBankCTU V3 Live Browser Mutation Playwright E2E Verification (Post-P0-A/B/C & Post-Cleanup).

Proves REAL browser flows through http://localhost:8080 (Nginx -> FastAPI /api/v3/* -> PostgreSQL 17 -> Worker):
1. Pure OIDC Authorization Code + PKCE S256 login (zero ROPC password grant!) as lead.cs@ctu.edu.vn.
2. Upload real Markdown document via /documents UI -> observe live HTTP 202 + SSE COMPLETED -> inspect Knowledge Map.
3. Open /review -> inspect question detail + 71-criterion QQAF breakdown + semantic evidence panel.
4. Open /bank -> select Variant 101 -> trigger real binary PDF & DOCX downloads -> verify %PDF- and PK\x03\x04 magic bytes!
5. Verify ZERO /api/v1/* calls, ZERO console errors, ZERO uncaught page errors.
"""
from __future__ import annotations

import json
import os
import hashlib
import sys
import tempfile
from urllib.parse import urlsplit
import browser_v31 as probe
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("E2E_BASE_URL", "http://localhost:8080")
EMAIL = os.environ.get("E2E_EMAIL", "lead.cs@ctu.edu.vn")
PASSWORD = os.environ.get("E2E_PASSWORD", "")
OUT = probe.OUT
LIVE = "--live" in sys.argv or "--release" in sys.argv
OUT_JSON = OUT / ("accept-browser.json" if "--accept" in sys.argv else "order-check.json" if "--order" in sys.argv else "postfix-check.json" if "--postfix" in sys.argv else "release-browser.json" if "--release" in sys.argv else "final-browser.json" if "--final" in sys.argv else "recheck.json" if "--recheck" in sys.argv else "revision.json" if "--revision" in sys.argv else "retry-live.json" if "--type02" in sys.argv else "live.json" if LIVE else "browser.json")


def main() -> None:
    if not PASSWORD:
        raise RuntimeError("Set E2E_PASSWORD environment variable before running live Playwright E2E.")

    probe.check_demo(BASE_URL)
    console_errors: list[str] = []
    page_errors: list[str] = []
    api_requests: list[dict[str, str]] = []
    legacy_v1_calls: list[str] = []
    steps: list[dict] = []
    tmp_md = None
    completed = False

    def record(name: str, ok: bool, detail: dict) -> None:
        steps.append({"step": name, "ok": ok, "detail": detail})
        print(name, ok, flush=True)
        # Details are recorded below only in the isolated evidence directory.
        if not ok and name not in {"all_slots_completed","review_page_qqaf_71_inspection"}:
            raise AssertionError(f"E2E step failed: {name}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.type) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(err.name))

        def _on_req(req) -> None:
            u = req.url
            if "/api/v1/" in u:
                legacy_v1_calls.append(u)
            if "/api/v3/" in u:
                api_requests.append({"method": req.method, "url": urlsplit(u).path})

        page.on("request", _on_req)

        try:
            # 1. Pure OIDC Authorization Code + PKCE S256 Browser Login
            page.goto(f"{BASE_URL}/login", wait_until="networkidle")
            body_login = page.inner_text("body")
            # Confirm zero ROPC direct password form on LoginPage!
            has_no_ropc_form = page.locator('input[type="password"]').count() == 0
            page.get_by_role("button", name="Đăng nhập qua cổng OIDC (Authorization Code + PKCE S256)").click()
            page.wait_for_url("**/authorize**", timeout=15000)
            authorize_url = page.url
            page.fill('input[name="email"]', EMAIL)
            page.fill('input[name="password"]', PASSWORD)
            page.click('button[type="submit"]')
            page.wait_for_url(f"{BASE_URL}/trang-chu", timeout=20000)
            page.wait_for_load_state("networkidle")
            dash_text = page.inner_text("body")
            record(
                "oidc_pkce_login_zero_ropc",
                has_no_ropc_form and "QBankCTU" in dash_text and "Ngân hàng" in dash_text and "Đăng nhập" not in dash_text,
                {"url": page.url, "test_role": "lead", "login_page_has_zero_ropc_password_input": has_no_ropc_form, "login_heading_present": "OIDC" in body_login},
            )

            session = json.loads(page.evaluate("sessionStorage.getItem('qbankctu_v3_oidc_session')"))
            headers = {"Authorization": "Bearer " + session["access_token"]}
            if "--recheck" in sys.argv:
                qid = os.environ["E2E_REVISION_ID"]
                url = BASE_URL+"/api/v3/questions/"+qid
                current = context.request.get(url,headers=headers).json()
                assert current["document_version_id"]==os.environ["E2E_DOCUMENT_VERSION"]
                page.goto(BASE_URL+"/review",wait_until="networkidle")
                page.locator("button",has_text=current["current_payload"]["stem"]).click()
                page.get_by_text(qid,exact=True).wait_for()
                with page.expect_response(lambda r:r.url==url+"/evaluations") as again:
                    page.get_by_role("button",name="Chạy lại Model B + Sửa").click()
                record("recheck_same_version",again.value.status==202,again.value.json())
                completed=True
                return
            if "--revision" in sys.argv:
                record("revision_and_evaluation", True, probe.revision(page,context,headers))
                completed = True
                return
            if "--type02" in sys.argv:
                # A different slot and language for the missing multiple-response case, same source.
                probe.generate(page,context,dict(document_version_id=os.environ["E2E_DOCUMENT_VERSION"]),
                               headers,record,type02=True)
                completed = True
                return
            # 2. Document Upload Mutation + Live SSE Progress -> COMPLETED + Knowledge Map
            page.goto(f"{BASE_URL}/documents", wait_until="networkidle")
            tmp_md = Path(tempfile.gettempdir()) / f"e2e_mutation_{int(time.time())}.md"
            tmp_md.write_text(probe.corpus(), encoding="utf8")
            page.get_by_role("button", name="Tải tài liệu mới").click()
            page.set_input_files('input[type="file"]', str(tmp_md))
            with page.expect_response(lambda r: r.url.endswith("/api/v3/documents") and r.request.method=="POST") as event:
                page.get_by_role("button", name="Tải lên & Xử lý (HTTP 202 + SSE)").click()
            upload = event.value.json()
            assert event.value.status == 202
            page.wait_for_selector("text=COMPLETED", timeout=240000)
            ids = probe.verify_replay(context, upload, headers)
            page.locator("tr",has_text=tmp_md.name).get_by_role("button", name="Knowledge Map").click(timeout=15000)
            page.wait_for_selector("text=Global Knowledge Map", timeout=15000)
            record("document_upload_sse_and_knowledge_map",True,{"upload":upload, "replay_ids":ids,
                   "trace_id":event.value.headers.get("x-trace-id"),"source_sha256":hashlib.sha256(tmp_md.read_bytes()).hexdigest()})
            if "--final" in sys.argv:
                probe.generate(page, context, upload, headers, record, type02="--all-types" not in sys.argv, final=True)
            elif LIVE:
                probe.generate(page, context, upload, headers, record)
            # 3. Review Page Inspection (71-criterion QQAF breakdown & semantic evidence panel)
            page.goto(f"{BASE_URL}/review", wait_until="networkidle")
            page.wait_for_timeout(1200)
            q_btns = page.locator('button:has-text("TYPE-")')
            q_count = q_btns.count()
            ids = set()
            qqaf_expanded = False
            if q_count > 0:
                qqaf_btn = page.get_by_role("button",name="Xem chi tiết 71 tiêu chí QQAF",exact=True)
                for idx in range(q_count):
                    q_btns.nth(idx).click()
                    page.wait_for_timeout(800)
                    if qqaf_btn.count():
                        break
                if qqaf_btn.count() > 0:
                    qqaf_btn.first.click()
                    page.wait_for_timeout(400)
                    cells = page.locator("tbody tr td:first-child").all_inner_texts()
                    import re
                    ids = {item[:3] for item in cells if re.match(r"^[A-G][0-9]{2}",item)}
                    qqaf_expanded = len(ids)==71
            record(
                "review_page_qqaf_71_inspection",
                q_count > 0 and qqaf_expanded,
                {"visible_questions": q_count, "criterion_count":len(ids), "qqaf_71_breakdown_expanded": qqaf_expanded},
            )

            # 4. Bank & Exams Page -> Per-Variant Real Binary PDF & DOCX Downloads!
            page.goto(f"{BASE_URL}/bank-exams", wait_until="networkidle")
            page.wait_for_timeout(1200)
            pdf_btns = page.get_by_role("button", name="Tải PDF")
            docx_btns = page.get_by_role("button", name="Tải DOCX")
            if pdf_btns.count() == 0:
                # Assemble an exam directly from UI if none exists yet
                page.get_by_role("button", name="Tạo đề thi mới").click()
                page.locator('dialog select[name="subject"]').select_option(index=1)
                page.get_by_role("button", name="Tiếp tục").click()
                page.get_by_role("button", name="Lập đề thi bất biến").click()
                page.wait_for_url(BASE_URL+"/lam-de-thi")
                page.wait_for_timeout(1500)

            pdf_verified = False
            docx_verified = False
            pdf_bytes = 0
            docx_bytes = 0

            if pdf_btns.count() > 0:
                selector = page.get_by_role("combobox",name="Chọn mã đề").first
                if selector.locator('option[value="101"]').count():
                    selector.select_option("101")
                pdf_variant = selector.input_value()
                with page.expect_download(timeout=20000) as dl_pdf_info:
                    pdf_btns.first.click()
                p_path = dl_pdf_info.value.path()
                p_buf = Path(p_path).read_bytes()
                pdf_bytes = len(p_buf)
                pdf_verified = p_buf[:5] == b"%PDF-" and pdf_bytes > 1000

                if selector.locator('option[value="102"]').count():
                    selector.select_option("102")
                docx_variant = selector.input_value()
                with page.expect_download(timeout=20000) as dl_docx_info:
                    docx_btns.first.click()
                d_path = dl_docx_info.value.path()
                d_buf = Path(d_path).read_bytes()
                docx_bytes = len(d_buf)
                docx_verified = d_buf[:4] == b"PK\x03\x04" and docx_bytes > 2000

            sheets = {}
            if pdf_verified and docx_verified:
                import io
                import re
                from pypdf import PdfReader
                from docx import Document

                pdf = PdfReader(io.BytesIO(p_buf))
                docx = Document(io.BytesIO(d_buf))
                for fmt, code, text in (
                    ("PDF", pdf_variant, " ".join(p.extract_text() for p in pdf.pages)),
                    ("DOCX", docx_variant, " ".join(p.text for p in docx.paragraphs)),
                ):
                    normalized = " ".join(text.split())
                    count = len(re.findall(r"Câu [0-9]+ [(]", normalized))
                    sheets[fmt] = dict(variant=code, positions=count, text_length=len(normalized),
                        vietnamese=f"Mã đề: {code}" in normalized and "Học phần:" in normalized,
                        key_marker=any(m in normalized.casefold() for m in
                                       ("# answer key","correct_option_id","correct_response","đáp án đúng:","explanation:")))
                record("parse_student_sheets",all(s["vietnamese"] and s["positions"] and not s["key_marker"]
                                                 for s in sheets.values()),sheets)
            record(
                "exam_per_variant_real_binary_pdf_and_docx_download",
                pdf_verified and docx_verified,
                {
                    "pdf_verified_magic_bytes": pdf_verified,
                    "pdf_bytes": pdf_bytes, "pdf_sha256": hashlib.sha256(p_buf).hexdigest() if pdf_bytes else None,
                    "docx_verified_magic_bytes": docx_verified,
                    "docx_bytes": docx_bytes, "docx_sha256": hashlib.sha256(d_buf).hexdigest() if docx_bytes else None,
                },
            )

            # 5. Zero /api/v1/* calls & zero console/page errors
            record(
                "zero_legacy_v1_calls_and_zero_console_errors",
                len(legacy_v1_calls) == 0 and len(console_errors) == 0 and len(page_errors) == 0,
                {
                    "v3_api_requests_count": len(api_requests),
                    "legacy_v1_calls": legacy_v1_calls,
                    "console_errors": console_errors,
                    "page_errors": page_errors,
                },
            )

            if "--ocr" in sys.argv:
                record("mixed_pdf_transcript",probe.mixed_pdf(page, context, headers),{})
            if "--load" in sys.argv:
                from scope_v31 import login
                identities=[dict(access=session["access_token"],subject="subj-ct177",job=upload["job_id"])]
                for role in ["admin","teacher.econ"]:
                    actor, actor_page=login(browser,role)
                    access=actor_page.evaluate("JSON.parse(sessionStorage.getItem('qbankctu_v3_oidc_session')).access_token")
                    subjects=actor("GET","/subjects")["items"]
                    own=next(s["id"] for s in subjects if s["status"]=="HOAT_DONG")
                    identities.append(dict(access=access,subject=own))
                record("locust12", probe.load_test(session["access_token"],identities), {"identities":len(identities)})
            if "--security" in sys.argv:
                record("security",probe.verify_auth(context, session, authorize_url),{})
            completed = True
        finally:
            report = dict(suite="PLAYWRIGHT_ISOLATED_DEMO", utc=datetime.now(timezone.utc).isoformat(),
                          passed=completed and all(step["ok"] for step in steps), steps=steps, requests=api_requests, console_errors=console_errors,
                          page_errors=page_errors)
            OUT_JSON.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
            if tmp_md:
                tmp_md.unlink(missing_ok=True)
            browser.close()


if __name__ == "__main__":
    main()
