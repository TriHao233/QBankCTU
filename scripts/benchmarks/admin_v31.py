"""Only mutate synthetic curricula in the explicitly named restored E2E database."""
from datetime import datetime, timezone
import json
import os
from uuid import uuid4

from playwright.sync_api import sync_playwright

from browser_v31 import BASE_URL, OUT, check_demo


def verify():
    check_demo(BASE_URL)
    suffix = uuid4().hex[:8].upper()
    log = dict(kind="AUTOMATED_WORKFLOW_TEST", subject=suffix, passed=False,
               utc=datetime.now(timezone.utc).isoformat(), actions=[])
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(12000)
        try:
            page.goto(BASE_URL+"/login",wait_until="networkidle")
            page.get_by_role("button",name="Đăng nhập qua cổng OIDC (Authorization Code + PKCE S256)").click()
            page.fill('[name="email"]',"admin@ctu.edu.vn")
            page.fill('[name="password"]',os.environ["E2E_PASSWORD"])
            page.click('button[type="submit"]')
            page.wait_for_url(BASE_URL+"/tong-quan")
            page.goto(BASE_URL+"/admin",wait_until="networkidle")
            page.get_by_text("Chương trình, chuẩn đầu ra và phân công",exact=True).wait_for()

            def field(label):
                if label in {"Học phần cho CLO và phân công", "Giảng viên", "Vai trò học phần"}:
                    return page.get_by_role("combobox", name=label, exact=True)
                return page.get_by_label(label,exact=True)

            def clicked(title,url,expected=201):
                button=page.get_by_role("button",name=title,exact=True)
                from playwright.sync_api import expect
                expect(button).to_be_enabled()
                button.focus()
                assert button.evaluate("(el)=>document.activeElement===el")
                with page.expect_response(lambda r:r.request.method in {"POST","DELETE"} and r.url.endswith(url)) as result:
                    button.press("Enter")
                log["actions"].append(dict(control=title,code=result.value.status,path=url))
                assert result.value.status==expected
                return result.value.json()

            session=json.loads(page.evaluate("sessionStorage.getItem('qbankctu_v3_oidc_session')"))
            headers={"Authorization":"Bearer "+session["access_token"]}
            denied=context.request.post(BASE_URL+"/api/v3/reviews/unknown/claim",headers=headers,
                                        data={"expected_lock_version":1})
            log["admin_claim"]=denied.status
            assert denied.status==403
            field("Mã bộ môn").fill("BM"+suffix)
            field("Tên bộ môn").fill("Bộ môn thử nghiệm "+suffix)
            org=clicked("Thêm bộ môn","/organizations")
            page.wait_for_function("id=>Array.from(document.querySelectorAll('select')).some(x=>x.value===id)",arg=org["id"])
            field("Mã chương trình").fill("CT"+suffix)
            field("Tên chương trình").fill("Chương trình thử nghiệm "+suffix)
            prog=clicked("Thêm chương trình","/programs")
            assert prog["org_unit_id"]==org["id"]
            field("Mã PLO").fill("PLO1")
            field("Mô tả PLO").fill("Vận dụng quy tắc xử lý dữ liệu.")
            clicked("Thêm PLO","/programs/"+prog["id"]+"/plos")
            field("Mã học phần").fill(suffix)
            field("Tên học phần mới").fill("Học phần thử nghiệm "+suffix)
            field("Chương trình của học phần").select_option(prog["id"])
            subj=clicked("Thêm học phần","/subjects")
            sid="/subjects/"+subj["id"]
            field("Học phần cho CLO và phân công").select_option(subj["id"])
            field("Mã CLO").fill("CLO1")
            field("Mô tả CLO").fill("Phân tích cấu trúc hàng đợi theo FIFO.")
            field("Bloom tối thiểu").fill("5")
            page.get_by_role("button",name="Thêm CLO").click()
            page.get_by_role("alert").filter(has_text="Bloom tối đa").wait_for()
            log["invalid_range_blocked"]=True
            field("Bloom tối thiểu").fill("2")
            clicked("Thêm CLO",sid+"/clos")
            field("Giảng viên").select_option(index=1)
            field("Vai trò học phần").select_option("PHU_TRACH")
            lead=clicked("Lưu phân công",sid+"/members")
            field("Vai trò học phần").select_option("THAM_GIA")
            clicked("Lưu phân công",sid+"/members",409)
            page.get_by_role("button",name="Gỡ phân công").click()
            clicked("Xác nhận gỡ",sid+"/members/"+lead["user_id"],409)
            page.get_by_role("button",name="Hủy",exact=True).click()
            members=context.request.get(BASE_URL+"/api/v3"+sid+"/members",headers=headers).json()["items"]
            assert len(members)==1 and members[0]["member_role"]=="PHU_TRACH"
            log["last_lead_retained"]=True
            log["passed"]=True
        finally:
            (OUT/"admin.json").write_text(json.dumps(log,ensure_ascii=False,indent=2),"utf8")
            browser.close()
    print(len(log["actions"]),"actions. Admin claim",log["admin_claim"])


if __name__=="__main__":
    verify()
