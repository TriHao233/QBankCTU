"""Offline Playwright comparison of git reference and V3, no authentication bypass in application."""
from pathlib import Path
import hashlib
import json
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
from reference_ui import REF,OUT

ROLES={
 "Guest":"trang-chu gioi-thieu huong-dan lien-he dang-nhap dang-ky",
 "Teacher":"ho-so quan-ly-hoc-phan quan-ly-tai-lieu sinh-cau-hoi quan-ly kiem-duyet tong-ket lam-de-thi lam-de-thi/fixture lich-cong-viec",
 "Admin":"tong-quan nhat-ky-he-thong duyet-ai danh-muc quan-ly-nguoi-dung quan-ly-moodle quan-ly-job",
}
SIZES=[(1440,900),(1366,768),(390,844)]
POLICY=dict(pixel_threshold=24,review_fraction=0.03,scope="viewport",mask=[],fixture="VISUAL_REFERENCE_FIXTURE",
            clock="2026-12-16T08:00:00+07:00",locale="vi-VN",timezone="Asia/Ho_Chi_Minh")
def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()
def capture(reference):
    phase="reference" if reference else "current"
    dist=REF/"dist" if reference else Path("frontend/dist")
    (OUT/phase).mkdir(exist_ok=True,parents=True)
    (OUT/"diff").mkdir(exist_ok=True)
    old=OUT/"reference-results.json"
    incomplete=set()
    if reference and "--fill-missing" in sys.argv:
        previous=json.loads(old.read_text("utf8"))
        incomplete={row["screenshot"] for row in previous if row["metrics"]["length"]==0}
        assert incomplete
        (OUT/"fixture-failures.json").write_text(json.dumps([row for row in previous if row["screenshot"] in incomplete]),"utf8")
    elif reference:
        assert not (OUT/"reference-results.json").exists(),"The immutable comparison is already present"
        (OUT/"protocol.json").write_text(json.dumps(POLICY,indent=2),"utf8")
    else:
        assert json.loads((OUT/"protocol.json").read_text("utf8"))==POLICY
    output=[row for row in previous if row["screenshot"] not in incomplete] if incomplete else []
    with sync_playwright() as ctx:
        browser=ctx.chromium.launch()
        for role,names in ROLES.items():
            context=browser.new_context(locale=POLICY["locale"],timezone_id=POLICY["timezone"],
                color_scheme="light",reduced_motion="reduce",service_workers="block")
            context.add_init_script("window.fixtureRole="+json.dumps(role)+"; if (window.fixtureRole!=='Guest') sessionStorage.setItem('qbankctu_v3_oidc_session',JSON.stringify({access_token:'fixture',expires_at:4102444800000}))")
            def handle(route):
                uri=urlsplit(route.request.url)
                if uri.netloc!="localhost:49172":
                    return route.abort()
                if uri.path.startswith("/api/"):
                    if not uri.path.startswith("/api/v3/"):
                        return route.abort()
                    if uri.path.endswith("/auth/me"):
                        return route.fulfill(json=dict(user_id="fixture",role=role.upper(),email="fixture@example.invalid",full_name="Giảng viên",subject_memberships={}))
                    return route.fulfill(json=dict(items=[],total=0,subjects=[],jobs=[],users=[],questions=[],variants=[],documents=[],events=[]))
                p=dist/uri.path.lstrip("/")
                if not p.resolve().is_relative_to(dist.resolve()):return route.abort()
                if route.request.resource_type=="document":p=dist/"index.html"
                if p.is_file():return route.fulfill(path=str(p))
                return route.abort()
            context.route("**/*",handle)
            for name in names.split():
                if incomplete and not any(f.startswith(name+"-") for f in incomplete):continue
                page=context.new_page()
                page.clock.set_fixed_time(POLICY["clock"])
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)[:175]))
                for w,h in SIZES:
                    if incomplete and name.replace("/","-")+f"-{w}.png" not in incomplete:continue
                    page.set_viewport_size({"width":w,"height":h})
                    page.goto("http://localhost:49172/"+name)
                    page.wait_for_timeout(330)
                    page.evaluate("()=>document.fonts.ready")
                    page.wait_for_timeout(100)
                    f=name.replace("/","-")+f"-{w}.png"
                    shot=OUT/phase/f
                    page.screenshot(path=shot,animations="disabled")
                    metrics=page.evaluate("""()=>({path:location.pathname,heading:document.querySelector('h1,h2')?.innerText,
                      length:document.body.innerText.length,overflow:document.documentElement.scrollWidth-innerWidth,
                      fields:Array.from(document.querySelectorAll('main input, main select, main textarea')).flatMap(el=>{
                        const box=el.getBoundingClientRect()
                        if (!box.width||!box.height||!el.checkVisibility({opacityProperty:true,visibilityProperty:true})) return []
                        const panel=el.closest('.jobs-toolbar,.review-filters,form')?.getBoundingClientRect()
                        const clipped=box.left<Math.max(0,panel?.left??0)-1||box.right>Math.min(innerWidth,panel?.right??innerWidth)+1
                        return [{field:el.id||el.getAttribute('aria-label')||el.type,clipped}]
                      }),
                      regions:Array.from(document.querySelectorAll('header,nav,main,footer,h1,form,table')).slice(0,20).map(el=>{
                       const {x,y,width,height}=el.getBoundingClientRect();return [el.tagName,x,y,width,height]})})""")
                    row=dict(browser=browser.version,role=role,name=name,w=w,h=h,screenshot=f,sha256=sha(shot),
                             metrics=metrics,errors=list(errors))
                    if not reference:
                        original=OUT/"reference"/f
                        if original.is_file():
                            delta=ImageChops.difference(Image.open(original).convert("RGB"),Image.open(shot).convert("RGB"))
                            red,green,blue=delta.split()
                            histogram=ImageChops.lighter(red,ImageChops.lighter(green,blue)).histogram()
                            row["changed_fraction"]=sum(histogram[POLICY['pixel_threshold']+1:])/(w*h)
                            delta.save(OUT/"diff"/f)
                            row["diff_sha256"]=sha(OUT/"diff"/f)
                            row["reference_sha256"]=sha(original)
                        if w in (1440,1366,390):
                            axe=Path("frontend/node_modules/axe-core/axe.min.js")
                            page.add_script_tag(path=str(axe if axe.exists() else REF/"node_modules/axe-core/axe.min.js"))
                            row["axe"]=page.evaluate("""async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}})).violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target)}))""")
                        page.keyboard.press("Tab")
                        row["tab"]=page.evaluate("()=>document.activeElement.tagName")
                    output.append(row)
                page.close()
                print(name,metrics["path"],metrics["length"],errors[:1],flush=True)
            context.close()
        browser.close()
    (OUT/(phase+"-results.json")).write_text(json.dumps(output,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":
    capture("--reference" in sys.argv)
