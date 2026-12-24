"""One diagnostic of rubric/case separation on the same isolated TYPE-03 version."""
from collections import Counter
import json
import time

from playwright.sync_api import sync_playwright
from browser_v31 import BASE_URL, OUT, check_demo
from scope_v31 import login


def compact(run: dict) -> dict:
    fields = ["question_version_id","evaluation_run_id","rubric_hash","decision","weighted_score","blind_agrees"]
    criteria=run["criteria"]
    assert len(criteria)==len({r["criterion_id"] for r in criteria})==71
    return {**{k:run.get(k) for k in fields}, "verdicts":Counter(r["verdict"] for r in criteria),
            "selected":[[r["criterion_id"],r["verdict"],r["reason"]] for r in criteria
                        if r["criterion_id"] in ("B07","F06","F10")]}


def check() -> None:
    check_demo(BASE_URL)
    path=OUT/"anchor-recheck.json"
    assert OUT.name=="live" and not path.exists()
    original=json.loads((OUT/"accept-db.json").read_text("utf8"))
    q,=[r for r in original["question_versions"] if r["question_type"]=="TYPE-03" and r["version_number"]==1]
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        api,page=login(browser,"lead.cs")
        target="/questions/"+q["question_id"]
        previous=api("GET",target)
        assert previous["current_version_id"]==q["id"]
        before,=[r for r in previous["evaluations"] if r["question_version_id"]==q["id"]]
        info=dict(question=q["question_id"],before=compact(before),scope="paired diagnostic on unchanged first version")
        page.goto(BASE_URL+"/kiem-duyet?q="+q["question_id"],wait_until="networkidle")
        page.get_by_role("button",name="Xem chi tiết 71 tiêu chí QQAF").wait_for()
        with page.expect_response(lambda r:r.url.endswith(target+"/evaluations")) as submitted:
            page.get_by_role("button",name="Chạy lại Model B + Sửa").click()
        assert submitted.value.status==202
        job=submitted.value.json()
        info.update(job=job["job_id"],trace=submitted.value.headers.get("x-trace-id"))
        path.write_text(json.dumps(info,ensure_ascii=False,indent=2),"utf8")
        api("POST",target+"/evaluations",409,dict(enable_refinement=True))
        print("recheck queued, parallel evaluation rejected",flush=True)
        deadline=time.monotonic()+1200
        while time.monotonic()<deadline:
            status=api("GET","/jobs/"+job["job_id"])
            if status["status"] not in ("QUEUED","RETRYING","RUNNING","CANCEL_REQUESTED"):
                break
            time.sleep(5)
        assert status["status"]=="COMPLETED"
        runs=api("GET",target)["evaluations"]
        original_run,=[r for r in runs if r["evaluation_run_id"]==before["evaluation_run_id"]]
        assert compact(original_run)==info["before"]
        updated,=[r for r in runs if r["question_version_id"]==q["id"] and r["evaluation_run_id"]!=before["evaluation_run_id"]]
        assert updated["rubric_hash"]==before["rubric_hash"]
        info.update(after=compact(updated),concurrent=409,previous_preserved=True)
        path.write_text(json.dumps(info,ensure_ascii=False,indent=2),"utf8")
        page.reload(wait_until="networkidle")
        page.get_by_role("button",name="Xem chi tiết 71 tiêu chí QQAF").click()
        assert len(page.locator("tbody tr td:first-child").all_inner_texts())==71
        browser.close()
        print(before["decision"],updated["decision"])


if __name__=="__main__":
    check()
