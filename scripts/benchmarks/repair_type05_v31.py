"""One English TYPE-05 integration diagnostic after the first plan left that slot empty."""
from datetime import datetime,timezone
import json
import sys
from playwright.sync_api import sync_playwright

from browser_v31 import BASE_URL, OUT, check_demo
from scope_v31 import login
from snapshot_v31 import pg


def run() -> None:
    check_demo(BASE_URL)
    diagnostic = "--verify-shortfall" in sys.argv
    language = "vi" if diagnostic else "en"
    output = OUT/("terminal-check.json" if diagnostic else "type05.json")
    assert OUT.name=="live" and not output.exists()
    since = datetime.fromisoformat((OUT/"started.txt").read_text("ascii").strip()).isoformat()
    seed = pg("select document_version_id, subject_id from v3_generation_plans "
              f"where created_at >= '{since}' and jsonb_array_length(solution_json->'items')=7",
              "qbankctu_v31_e2e")
    assert len(seed.splitlines())==1
    doc, subject = seed.split("|")
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        api,page=login(browser,"lead.cs")
        assert any(v["document_version_id"]==doc and v["parse_status"]=="READY"
                   for v in api("GET","/documents?subject_id="+subject)["items"])
        page.goto(BASE_URL+"/sinh-cau-hoi?source="+doc+"&subject="+subject,wait_until="networkidle")
        assert page.locator("#document_version_id").input_value()==doc
        for ix in range(1,8):
            button=page.get_by_role("button",name=f"TYPE-0{ix}",exact=True)
            if (button.get_attribute("aria-pressed")=="true")!=(ix==5):
                button.click()
        page.locator("#language").select_option(language)
        page.get_by_label("Mỗi dạng đã chọn một câu").check()
        original=json.loads((OUT/"accept-queued.json").read_text())["job_id"]
        info=dict(parent_job=original,subject=subject,document=doc,requested=1,language=language,type="TYPE-05",
                  original_state=api("GET","/jobs/"+original)["status"],
                  start=datetime.now(timezone.utc).isoformat(),probe="one additional integration case, no retries")
        with page.expect_response(lambda r:r.url.endswith("/generation-jobs"),timeout=30000) as event:
            page.get_by_role("button",name="Giải CP-SAT").click()
        assert event.value.status==202
        info.update(queued=event.value.json(),trace_id=event.value.headers.get("x-trace-id"))
        output.write_text(json.dumps(info,indent=2),"utf8")
        page.wait_for_url("**/*job="+info["queued"]["job_id"])
        page.reload(wait_until="domcontentloaded")
        progress=page.locator(".gen-status-text")
        progress.wait_for()
        assert info["queued"]["job_id"] in progress.inner_text()
        print("queued and resumed",info["original_state"],flush=True)
        page.wait_for_function(r"() => /\b(COMPLETED|FAILED|DEAD_LETTER|PARTIALLY_COMPLETED)\b/.test(document.querySelector('.gen-status-text')?.innerText)",
                               timeout=2400000)
        job=api("GET","/jobs/"+info["queued"]["job_id"])
        info.update(end=datetime.now(timezone.utc).isoformat(),state=job["status"],terminal=job["last_event"]["is_terminal"],
                    resumed=True,attempts=job["attempt_count"])
        if diagnostic:
            result=job["result"]
            assert result["requested_count"]==result["allocated_count"]==1
            actual=result["generated_count"]
            assert job["status"]==("COMPLETED" if actual==1 else "PARTIALLY_COMPLETED")
            assert job["last_event"]["stage"]==job["status"]
            assert f"{actual}/1" in progress.inner_text()
            info.update(generated=actual,expected=1,display_count=True,
                        outcomes=[r["status"] for r in result["outcomes"]])
        output.write_text(json.dumps(info,indent=2),"utf8")
        print("TYPE-05",job["status"])
        browser.close()


if __name__=="__main__":
    run()
