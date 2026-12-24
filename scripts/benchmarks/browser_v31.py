"""Local-only live browser probes. Tokens stay in memory and a child-process environment."""
import ast
import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

BASE_URL = "http://localhost:8080"
OUT = Path(__file__).resolve().parents[2] / "docs/v3/14-benchmark/v31"
if os.environ.get("QB_REPAIR") == "1":
    OUT = OUT.parent / "repair" / "live"
    OUT.mkdir(exist_ok=True, parents=True)


def corpus():
    tree = ast.parse(Path(__file__).with_name("run_exp10_and_50plus.py").read_text("utf8"))
    rows = ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.AnnAssign)
                                 and n.target.id == "CORPUS_SECTIONS"))
    return "\n\n".join("## " + r["concept"] + "\n\n" + r["text"] for r in rows)


def check_demo(url):
    if url != BASE_URL:
        raise RuntimeError("This script targets the isolated loopback demo only")
    subprocess.run(["docker","exec","QBankCTU-backend","python","-c",
                    "import os; assert os.environ['POSTGRES_DSN'].endswith('/qbankctu_v31_e2e')"], check=True)


def load_test(token, identities=None):
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "load"
        cmd = [sys.executable, "-m", "locust", "-f", str(Path(__file__).with_name("locustfile_v3.py")),
               "--headless", "-u", "12", "-r", "3", "-t", "30s", "-H", BASE_URL, "--csv", str(prefix)]
        run = subprocess.run(cmd, env={**os.environ, "QBANK_LOCUST_TOKEN": token, "QBANK_IDENTITIES":json.dumps(identities or [])}, capture_output=True, timeout=90)
        stats = list(csv.DictReader(Path(str(prefix) + "_stats.csv").open(encoding="utf8")))
        (OUT/("accept-locust.json" if "--accept" in sys.argv else "release-locust.json" if "--release" in sys.argv else "final-locust.json" if "--final" in sys.argv else "locust.json")).write_text(json.dumps({"users":12,"identities":len(identities or []) or 1,"duration_s":30,"exit":run.returncode,
                                                    "stats":stats},indent=2), "utf8")
        return bool(stats and int(stats[-1]["Request Count"]) and run.returncode == 0)


def verify_auth(context, session, authorize_url):
    api, issuer = BASE_URL + "/api/v3", "http://localhost:8085"
    req = context.request
    args = {k:v[0] for k,v in parse_qs(urlsplit(authorize_url).query).items()}
    client = args["client_id"]
    bad = {}
    for key, value in [("redirect_uri",BASE_URL+"/unlisted"),("state",""),("nonce",""),
                       ("code_challenge_method","plain"),("code_challenge","bad")]:
        bad[key] = req.get(issuer+"/authorize", params={**args,key:value}).status
    bad["no_bearer"] = req.get(api+"/subjects").status
    bad["id_token"] = req.get(api+"/subjects", headers={"Authorization":"Bearer "+session["id_token"]}).status
    bad["malformed"] = req.get(api+"/subjects", headers={"Authorization":"Bearer invalid"}).status
    bad["ropc"] = req.post(issuer+"/token", form={"grant_type":"password","client_id":client}).status
    bad["foreign_origin"] = req.post(issuer+"/token", headers={"Origin":"https://example.invalid"},
                                     form={"grant_type":"authorization_code","client_id":client}).status
    headers={"Authorization":"Bearer "+session["access_token"]}
    bad["wrong_scope"] = req.get(api+"/documents?subject_id=invalid-scope", headers=headers).status
    bad["bad_pdf"] = req.post(api+"/documents", headers=headers, multipart={
        "subject_id":"subj-ct177", "file":{"name":"invalid.pdf","mimeType":"application/pdf","buffer":b"bad"}}).status
    def refresh(rt):
        return req.post(issuer+"/token", form={"grant_type":"refresh_token","client_id":client,"refresh_token":rt})
    rotated = refresh(session["refresh_token"])
    if rotated.ok:
        bad["refresh_reuse"] = refresh(session["refresh_token"]).status
        bad["reused_family"] = refresh(rotated.json()["refresh_token"]).status
        req.post(issuer+"/revoke", form={"token":rotated.json()["access_token"]})
    revoked = req.post(issuer+"/revoke", form={"token":session["access_token"]})
    bad["revoked_access"] = req.get(api+"/subjects", headers=headers).status
    data = dict(rotation=rotated.status, revoke=revoked.status, negative=bad)
    (OUT/("accept-protocol.json" if "--accept" in sys.argv else "release-protocol.json" if "--release" in sys.argv else "final-protocol.json" if "--final" in sys.argv else "protocol.json")).write_text(json.dumps(data,indent=2), "utf8")
    return rotated.ok and revoked.ok and all(v in (400,401,403,422) for v in bad.values())


def generate(page, context, upload, headers, record, type02=False, final=False):
    page.goto(BASE_URL+"/generate", wait_until="networkidle")
    page.get_by_role("button",name="Chọn tài liệu đã xử lý").click()
    page.locator('[name="document_version_id"]').select_option(upload["document_version_id"])
    for n in ((1,2,3,4) if type02 else (2,5,6,7)):
        page.get_by_role("button",name=f"TYPE-0{n}",exact=True).click()
    if type02:
        page.locator('[name="language"]').select_option("en")
    page.get_by_label("Mỗi dạng đã chọn một câu").check()
    with page.expect_response(lambda r: r.url.endswith("/generation-jobs"),timeout=30000) as generation:
        page.get_by_role("button",name="Giải CP-SAT").click()
    assert generation.value.status==202
    task = generation.value.json()
    record("enqueue_generation",True,{"job":task,"trace_id":generation.value.headers.get("x-trace-id")})
    (OUT/("accept-queued.json" if "--accept" in sys.argv else "release-queued.json" if "--release" in sys.argv else "final-queued.json" if final else "retry-queued.json" if type02 else "queued.json")).write_text(json.dumps(task), "utf8")
    page.wait_for_function(r"() => /\b(COMPLETED|FAILED|DEAD_LETTER|PARTIALLY_COMPLETED)\b/.test(document.body.innerText)",
                           timeout=2400000)
    job = context.request.get(BASE_URL+task["status_url"],headers=headers).json()
    record("generation_terminal",job["status"] in {"COMPLETED","PARTIALLY_COMPLETED"},job)
    result=job.get("result") or {}
    requested=1 if type02 else 7
    record("all_slots_completed",job["status"]=="COMPLETED" and result.get("generated_count")==requested,
           {"status":job["status"],"generated":result.get("generated_count"),"requested":requested})


def verify_replay(context, upload, headers):
    job = context.request.get(BASE_URL+upload["status_url"], headers=headers).json()
    assert job["status"] == "COMPLETED"
    replay = context.request.get(BASE_URL + upload["events_url"],headers={**headers,"Last-Event-ID":"0"})
    ids = [int(line[4:]) for line in replay.text().splitlines() if line.startswith("id: ")]
    assert len(ids)>1 and ids == sorted(set(ids))
    tail = context.request.get(BASE_URL + upload["events_url"],headers={**headers,"Last-Event-ID":str(ids[-2])}).text()
    assert [int(line[4:]) for line in tail.splitlines() if line.startswith("id: ")] == ids[-1:]
    assert job["last_event"]["job_id"]==upload["job_id"]
    assert job["last_event"]["event_id"]==ids[-1] and job["last_event"]["is_terminal"]
    return ids

def mixed_pdf(page, context, headers):
    import hashlib
    import time
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import ImageReader

    def wait_for(task):
        for _ in range(180):
            job = context.request.get(BASE_URL+"/api/v3/jobs/"+task["job_id"], headers=headers).json()
            if job["status"] not in ("QUEUED","RUNNING","RETRY_WAIT"):
                return job
            page.wait_for_timeout(1500)
        raise TimeoutError(task["job_id"])

    text = ["Arrays store elements of the same type in contiguous memory.",
            "Direct access by index costs constant time for an array.",
            "A linear search inspects each element in the worst case.",
            "Bounds checking prevents out of range access."]
    scan = "Hàng đợi hoạt động theo nguyên tắc vào trước ra trước."
    image = Image.new("RGB", (1680, 1000), "white")
    ImageDraw.Draw(image).text((36, 160),scan, font=ImageFont.truetype("arial.ttf",48),fill="black")
    buf = BytesIO()
    canvas = Canvas(buf)
    for i,line in enumerate(text):
        canvas.drawString(52,720-i*23,line)
    canvas.showPage()
    canvas.drawImage(ImageReader(image),20,250,width=550,height=340)
    canvas.save()
    file = f"mixed_{time.time_ns()}.pdf"
    page.goto(BASE_URL+"/documents",wait_until="networkidle")
    page.get_by_role("button",name="Tải tài liệu mới").click()
    page.set_input_files('input[type="file"]', dict(name=file,mimeType="application/pdf",buffer=buf.getvalue()))
    with page.expect_response(lambda r: r.url.endswith("/documents") and r.request.method=="POST") as event:
        page.get_by_role("button",name="Tải lên & Xử lý (HTTP 202 + SSE)").click()
    original = event.value.json()
    first = wait_for(original)
    page.reload(wait_until="networkidle")
    with page.expect_response(lambda r:r.url.endswith("/transcript")) as review:
        page.locator("tr",has_text=file).get_by_role("button",name="Kiểm tra bản trích xuất").click()
    preview = review.value.json()
    with page.expect_download() as blob:
        page.get_by_role("button",name="Tải bản gốc").click()
    digest = hashlib.sha256(Path(blob.value.path()).read_bytes()).hexdigest()
    assert digest == preview["sha256"] == hashlib.sha256(buf.getvalue()).hexdigest()
    assert preview["pages"] == [2] and text[0] in preview["transcript"]
    page.locator("textarea").fill("\n\n".join(text+[scan]))
    page.locator('[name="reason"]').fill("AUTOMATED_WORKFLOW_TEST synthetic PDF and reference transcript")
    page.locator('form input[type="checkbox"]').check()
    with page.expect_response(lambda r:r.url.endswith("/transcript") and r.request.method=="POST") as res:
        page.get_by_role("button", name="Lưu phiên bản đã kiểm tra").click()
    assert res.value.status==202
    new = res.value.json()
    final = wait_for(new)
    data = dict(kind="AUTOMATED_WORKFLOW_TEST",original=original,first=first,preview=preview,
                new=new,terminal=final,hash=digest,truth=scan,ocr_exact=scan in preview["transcript"])
    (OUT/("accept-mixed.json" if "--accept" in sys.argv else "release-mixed.json" if "--release" in sys.argv else "final-mixed.json" if "--final" in sys.argv else "mixed.json")).write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
    return new["document_version_id"]!=original["document_version_id"] and final["status"]=="COMPLETED"

def revision(page, context, headers):
    # Restrict the mutation to our synthetic upload and the specified draft.
    qid = os.environ["E2E_REVISION_ID"]
    api = BASE_URL+"/api/v3/questions/"+qid
    current = context.request.get(api,headers=headers).json()
    payload = current["current_payload"]
    assert payload["document_version_id"] == os.environ["E2E_DOCUMENT_VERSION"]
    assert payload["question_type"] == "TYPE-03" and payload["version_number"] in (1,2)
    page.goto(BASE_URL+"/review", wait_until="networkidle")
    page.locator("button",has_text=payload["stem"]).click()
    page.get_by_text(qid,exact=True).wait_for()
    if payload["version_number"] == 2:
        version = next(v for v in current["versions"] if v["version_number"]==2)
        assert version["lifecycle_status"]=="DRAFT" and version["parent_version_id"]
    else:
        page.get_by_role("button",name="Chỉnh sửa (tạo v+1 DRAFT)").click()
        page.locator("textarea").first.fill("Trong hàng đợi công việc trên PostgreSQL, FOR UPDATE SKIP LOCKED cho phép nhiều worker lấy các job đang rảnh mà không chặn khóa lẫn nhau.")
        with page.expect_response(lambda r:r.url==api+"/versions") as save:
            page.get_by_role("button",name="Lưu phiên bản v+1 DRAFT").click()
        assert save.value.status==201
        version=save.value.json()
        assert version["lifecycle_status"]=="DRAFT" and version["version_number"]==2
    page.get_by_text("Kiểm định lịch sử",exact=False).first.wait_for()
    page.get_by_role("button",name="Xem chi tiết 71 tiêu chí QQAF").wait_for(state="detached",timeout=6000)
    with page.expect_response(lambda r:r.url==api+"/evaluations") as again:
        page.get_by_role("button",name="Chạy lại Model B + Sửa").click()
    assert again.value.status==202
    return dict(kind="AUTOMATED_WORKFLOW_TEST",version=version,recheck=again.value.json())
