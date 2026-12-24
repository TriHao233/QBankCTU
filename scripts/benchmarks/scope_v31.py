"""Real demo OIDC browser roles. Run exclusively on the disposable PostgreSQL/CAS restoration."""
import json
import os
import sys
from uuid import uuid4

from playwright.sync_api import sync_playwright
from browser_v31 import BASE_URL, OUT, check_demo
from visual_v31 import ROLES

API=BASE_URL+"/api/v3"
RETEST="--ui-retest" in sys.argv
checks=[]
screens=[]
interactions=[]


def login(browser, role):
    ctx=browser.new_context(locale="vi-VN",viewport={"width":1366,"height":768})
    page=ctx.new_page()
    page.set_default_timeout(15000)
    page.goto(BASE_URL+"/dang-nhap")
    page.get_by_role("button",name="Đăng nhập qua cổng OIDC").click()
    page.wait_for_url("**/authorize**")
    assert page.locator(".auth-card").is_visible()
    if role=="admin":
        page.screenshot(path=OUT/("oidc-ui-retest.png" if RETEST else "oidc-before-input.png"))
        page.locator('[name="email"]').fill("invalid@example.invalid")
        page.locator('[name="password"]').fill("invalid-test-input")
        with page.expect_response(lambda r:r.url.endswith("/authorize") and r.request.method=="POST") as denied:
            page.locator('button[type="submit"]').click()
        assert denied.value.request.headers.get("origin")=="http://localhost:8085"
        assert denied.value.status==401
        assert page.get_by_role("alert").is_visible() and not page.locator('[name="password"]').input_value()
        assert "invalid-test-input" not in page.content()
        checks.append(dict(role="anonymous",path="/authorize",method="POST",status=401,form_restored=True))
    page.locator('[name="email"]').fill(role+"@ctu.edu.vn")
    page.locator('[name="password"]').fill(os.environ["E2E_PASSWORD"])
    page.locator('button[type="submit"]').click()
    page.wait_for_url(BASE_URL+("/tong-quan" if role=="admin" else "/trang-chu"),timeout=25000)
    token=page.evaluate("JSON.parse(sessionStorage.getItem('qbankctu_v3_oidc_session')).access_token")
    assert token
    headers={"Authorization":"Bearer "+token}

    def api(method, path, expected=200, body=None):
        response=ctx.request.fetch(API+path, method=method, headers=headers, data=body)
        checks.append(dict(role=role,path=path,method=method,expected=expected,status=response.status))
        assert response.status==expected,(method,path,response.status,expected)
        return response.json()
    return api, page


def visit(page,role):
    errors=[]
    failed=[]
    page.on("pageerror",lambda e:errors.append(e.name))
    page.on("response",lambda r:failed.append(r.status) if r.status>=400 and "/api/v3/" in r.url else None)
    for route in ROLES[role].split():
        if route=="lam-de-thi/fixture":
            route="lam-de-thi/new"
        page.goto(BASE_URL+"/"+route,wait_until="networkidle")
        h=page.locator("h1").first
        h.wait_for()
        page.keyboard.press("Tab")
        screen=dict(route=route,role=role,heading=bool(h.inner_text().strip()),
                    focus=page.evaluate("document.activeElement.tagName"),
                    overflow=page.evaluate("document.documentElement.scrollWidth-window.innerWidth"),
                    errors=list(errors),failed=list(failed))
        screens.append(screen)
        errors.clear()
        failed.clear()


def interactions_check(page):
    page.goto(BASE_URL+"/sinh-cau-hoi",wait_until="networkidle")
    page.get_by_role("button",name="Mẫu cấu hình sinh câu hỏi").click()
    save=page.get_by_role("button",name="Lưu mẫu hiện tại")
    save.focus()
    page.keyboard.press("Enter")
    dialog=page.get_by_role("dialog")
    dialog.wait_for()
    assert dialog.evaluate("element=>element.contains(document.activeElement)")
    page.keyboard.press("Escape")
    assert save.evaluate("element=>element===document.activeElement")
    interactions.append("dialog.keyboard.cancel_restore_focus")
    save.click()
    dialog.get_by_label("Tên mẫu").fill("Mẫu thử")
    dialog.get_by_role("button",name="Lưu mẫu").click()
    page.reload(wait_until="networkidle")
    page.get_by_role("button",name="Mẫu cấu hình sinh câu hỏi").click()
    page.locator("#language").select_option("en")
    page.locator("#saved-config").select_option("Mẫu thử")
    assert page.locator("#language").input_value()=="vi"
    page.get_by_role("button",name="Xóa mẫu",exact=True).click()
    dialog.get_by_role("button",name="Xác nhận xóa").click()
    assert page.locator("#saved-config").is_disabled()
    interactions.append("preset.local.save_restore_delete")
    page.goto(BASE_URL+"/quan-ly",wait_until="networkidle")
    page.get_by_role("button",name="Độ phủ ngân hàng").click()
    page.locator(".coverage-grid").wait_for()
    page.get_by_role("button",name="Bộ lọc").click()
    page.get_by_role("combobox",name="Ngôn ngữ").select_option("en")
    page.get_by_role("button",name="Xóa lọc").click()
    assert page.get_by_role("combobox",name="Ngôn ngữ").input_value()==""
    page.get_by_role("link",name="Đề xuất môn học").click()
    assert page.get_by_label("Loại yêu cầu").input_value()=="Đề xuất học phần"
    interactions.append("questions.filters_and_support_form")
    page.goto(BASE_URL+"/quan-ly-nguoi-dung",wait_until="networkidle")
    assert "không có quyền" in page.get_by_role("alert").inner_text()
    interactions.append("teacher.denied_admin_route")


def check_mobile_filters(admin,lead):
    for page in (admin,lead):
        page.set_viewport_size({"width":390,"height":844})
    admin.goto(BASE_URL+"/quan-ly-nguoi-dung",wait_until="networkidle")
    roles=admin.locator(".jobs-toolbar select")
    rect=roles.bounding_box()
    assert rect and 0<=rect["x"]<rect["x"]+rect["width"]<=390
    roles.select_option("TEACHER")
    assert admin.locator(".users-table tbody tr").count()
    assert all(cell.inner_text()=="TEACHER" for cell in admin.locator(".users-table tbody tr td:nth-child(2)").all())
    admin.goto(BASE_URL+"/duyet-ai",wait_until="networkidle")
    admin.locator(".ai-review-actions").get_by_role("link",name="Câu hỏi",exact=True).click()
    admin.wait_for_url(BASE_URL+"/quan-ly")
    interactions.append("mobile.admin.role_filter_and_questions")
    lead.goto(BASE_URL+"/kiem-duyet",wait_until="networkidle")
    panel=lead.locator(".review-list-panel")
    cards=panel.locator("button.w-full")
    initial=cards.count()
    assert initial>0
    advanced=panel.get_by_role("button",name="Bộ lọc nâng cao")
    advanced.focus()
    lead.keyboard.press("Enter")
    panel.get_by_label("Ngôn ngữ").select_option("en")
    panel.get_by_label("Mức Bloom").select_option("3")
    panel.get_by_label("Dạng câu hỏi").select_option("TYPE-05")
    panel.get_by_label("Câu của tôi").check()
    panel.locator('input[type="date"]').last.fill("1990-01-01")
    assert not cards.count()
    panel.get_by_role("button",name="Xóa bộ lọc").click()
    assert cards.count()==initial and not panel.get_by_label("Câu của tôi").is_checked()
    assert all(not field.input_value() for field in panel.locator("select,input[type=date]").all())
    interactions.append("mobile.review.filter_date_type_language_bloom_author_and_reset")


def matrix(browser):
    admin,admin_page=login(browser,"admin")
    lead,lead_page=login(browser,"lead.cs")
    other,_=login(browser,"teacher.econ")
    assert admin("GET","/auth/me")["role"]=="ADMIN"
    me=lead("GET","/auth/me")
    cross=other("GET","/auth/me")
    assert me["role"]==cross["role"]=="TEACHER"
    exams=lead("GET","/exams")["items"]
    assert any(e["can_access_content"] for e in exams)
    eid=next(e["exam_id"] for e in exams if e["can_access_content"])
    lead("GET","/exams/"+eid)
    for actor in (admin,other):
        actor("GET","/exams/"+eid,403)
        actor("GET",f"/exams/{eid}/exports",403)
        actor("POST",f"/exams/{eid}/exports",403,dict(export_format="ANSWER_KEY"))
        actor("GET",f"/exams/{eid}/exports/unknown/download",403)
    visit(admin_page,"Admin")
    visit(lead_page,"Teacher")
    interactions_check(lead_page)
    if RETEST:
        check_mobile_filters(admin_page,lead_page)
    tag=uuid4().hex[:8]
    orgs=[]
    progs=[]
    subjects=[]
    for i,owner in enumerate([me,cross]):
        code="T"+tag+str(i)
        org=admin("POST","/organizations",201,dict(code=code,name="Test "+code))["id"]
        prog=admin("POST","/programs",201,dict(code=code,name="Program "+code,org_unit_id=org))["id"]
        orgs.append(org)
        progs.append(prog)
        admin("POST",f"/programs/{prog}/plos",201,dict(code="PLO1",description="Describe an observable process"))
        subjects.append([])
        for seq in range(2):
            sid=admin("POST","/subjects",201,dict(code=code+str(seq),name="Course "+code,
                        program_id=prog,org_unit_id=org))["id"]
            subjects[i].append(sid)
            admin("POST",f"/subjects/{sid}/members",201,dict(user_id=owner["user_id"],member_role="PHU_TRACH"))
    for i,actor in enumerate([lead,other]):
        for path,ids in (("organizations",orgs),("programs",progs),("subjects",subjects[0]+subjects[1])):
            visible={r["id"] for r in actor("GET","/"+path)["items"]}
            permitted=set(subjects[i]) if path=="subjects" else {ids[i]}
            assert set(ids)&visible==permitted
        actor("GET","/programs/"+progs[i]+"/plos")
        actor("GET","/programs/"+progs[1-i]+"/plos",403)
        foreign=subjects[1-i][0]
        for path in ("/documents","/questions","/exams"):
            actor("GET",path+"?subject_id="+foreign,403)
        for path in ("/members","/clos"):
            actor("GET","/subjects/"+foreign+path,403)
        actor("GET","/users",403)
        actor("GET","/audit-logs",403)
    admin("POST","/subjects",422,dict(code="INVALID"+tag,name="Scope mismatch",program_id=progs[0],org_unit_id=orgs[1]))
    sid=subjects[0][0]
    admin("POST",f"/subjects/{sid}/members",201,dict(user_id=cross["user_id"],member_role="THAM_GIA"))
    other("GET",f"/subjects/{sid}/clos")
    admin("DELETE",f"/subjects/{sid}/members/"+cross["user_id"])
    other("GET",f"/subjects/{sid}/clos",403)
    other("GET","/programs/"+progs[0]+"/plos",403)
    admin("POST","/reviews/unknown/claim",403,dict(expected_lock_version=1))
    assert len(screens)==17
    assert all(r["heading"] and r["focus"]!="BODY" and not r["overflow"] and not r["errors"] and not r["failed"] for r in screens)


if __name__=="__main__":
    check_demo(BASE_URL)
    assert OUT.name=="live"
    success=False
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            matrix(browser)
            browser.close()
        success=True
    finally:
        (OUT/("scope-ui.json" if RETEST else "scope.json")).write_text(json.dumps(dict(passed=success,checks=checks,screens=screens,interactions=interactions),indent=2),"utf8")
    print(len(checks),"HTTP assertions,",len(screens),"live protected routes")
