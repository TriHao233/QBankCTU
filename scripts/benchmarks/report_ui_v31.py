"""Trace each historic path to its runtime screen and immutable fixtures."""
import hashlib
import json
from pathlib import Path
import subprocess

BASE="c79d946702f215bc59c95b69a2ff0ae76d33d8bf"
V=Path("docs/v3")
P=V/"13-testing/ui-parity"
DOC=V/"03-architecture/UI_RESTORATION_AND_FEATURE_PARITY.md"
ROUTES="""trang-chu|HomePage|HomePage|Hero, khung minh họa và thẻ|Giới thiệu quy trình|Công khai|Khôi phục trang gốc. Minh họa tĩnh theo Git, không tính là câu đã qua AI.
gioi-thieu|AboutPage|AboutPage|Khối giới thiệu nhóm, thẻ nội dung|Tra cứu dự án|Công khai|Giữ nội dung lịch sử. Thông tin định hướng không thay thế số liệu đo.
huong-dan|GuidePage|GuidePage|Tabs theo vai trò|Đọc hướng dẫn|Công khai|Giữ bố cục trợ giúp. Ví dụ lịch sử về vai trò không cấp quyền.
lien-he|ContactPage|ContactPage|Hai cột thông tin và hỗ trợ|Liên hệ|mailto|Khôi phục thẻ liên hệ, đăng nhập và biểu mẫu soạn thư. V3.1 chưa có API quản lý phiếu hỗ trợ. Người dùng tự gửi và nhận phản hồi qua email.
dang-nhap|LoginPage|LoginPage|Thẻ hai cột, khối nhận diện|Đăng nhập|authorize, auth/me|Chuyển nhập mật khẩu sang OIDC ở cổng 8085. Không có nút Google hoặc đăng nhập demo bỏ qua OIDC.
dang-ky|RegisterPage|RegisterPage|Lợi ích và biểu mẫu|Đăng ký giảng viên|mailto|Chuyển sang yêu cầu cấp tài khoản. Không thu mật khẩu và không tự cấp vai trò.
ho-so|UserProfile|WorkspacePage|Avatar, tab hồ sơ và bảo mật|Xem, sửa thông tin|auth/me|Đọc hồ sơ OIDC. Chưa đồng bộ đổi ảnh, đổi mật khẩu lên IdP.
quan-ly-hoc-phan|SubjectManage|WorkspacePage|Danh sách cạnh panel chi tiết|Xem học phần, CLO, thành viên|subjects, clos, members|Phân công chính thức qua danh mục quản trị. Chưa khôi phục đầy đủ đề xuất và chỉnh sửa.
quan-ly-tai-lieu|DocumentManagePage|DocumentsPage|Danh sách, bộ lọc và vùng tải|Tải và quản lý tài liệu|documents, jobs, events|Bổ sung truy vết nguồn, trạng thái OCR và kiểm tra bản trích xuất. Chỉ nhận định dạng backend hỗ trợ.
sinh-cau-hoi|GeneratePage|GeneratePage|Ba bước, nguồn bên trái, nháp bên phải|Cấu hình và sinh|documents, generation-plans, generation-jobs|Giữ kéo thả và chọn lại. Thêm CP-SAT, bảy loại, SSE. Mô hình do cấu hình máy chủ quyết định. Mẫu cá nhân lưu trên trình duyệt. Tải lại theo mã tác vụ. Chưa đồng bộ mẫu giữa thiết bị.
quan-ly|ManagePage|QuestionWorkspace|Thống kê, bảng câu, cột tài liệu|Lọc, xem, chia sẻ, sửa|questions, share-scope|Chuyển chỉnh phiên bản sang kiểm duyệt. Không duyệt hàng loạt bỏ qua AI. Khôi phục lọc, bảng độ phủ và CSV/XLSX không đáp án. Chưa có API nhập lô.
kiem-duyet|ReviewQueuePage|ReviewPage|Hàng đợi và phiếu nhận xét|Kiểm duyệt phiên bản|questions, evaluations, reviews|Khôi phục bộ lọc theo mã, nội dung, người tạo, ngôn ngữ, Bloom và dạng câu. Dùng ngày tạo do API chưa trả ngày gửi duyệt. Bổ sung tiêu chí, chứng cứ và kết quả giải mù. Chặn duyệt thiếu kiểm định, xung đột phiên bản và Admin.
tong-ket|QuestionSummaryPage|QuestionWorkspace|Bộ lọc ngày, bảng CLO và Bloom|Thống kê và xuất XLSX|questions, subjects|Thống kê dữ liệu được phép xem theo trạng thái V3.1. Không suy diễn tỷ lệ duyệt lần đầu.
lam-de-thi|ExamListPage|BankAndExamsPage|Danh sách đề, công cụ tạo|Quản lý đề|exams|Liên kết snapshot, mã đề và tệp. Trạng thái phiên bản không sửa ngược đề cũ.
lam-de-thi/fixture|ExamBuilderPage|BankAndExamsPage|Điều hướng bước cạnh phiếu đề|Tạo đề, chọn câu, mã đề và xuất|question-bank, exams, exports|Gộp bước theo API snapshot. Chỉ dùng câu hợp lệ. Không chuyển tương tác Moodle không tương đương.
lich-cong-viec|TaskCalendarPage|WorkspacePage|Bộ chuyển lịch và danh sách việc|Theo dõi công việc|jobs|Dùng tác vụ thật và việc cá nhân theo tài khoản trên trình duyệt. Chưa đồng bộ giữa thiết bị.
tong-quan|AdminOverviewPage|DashboardPage|Các chỉ số, panel quản trị|Theo dõi hệ thống|admin/system, jobs|Số liệu theo API thực. Thay nội dung về Mongo và Firebase.
nhat-ky-he-thong|AdminAuditPage|AdminWorkspace|Lọc theo hành động, bảng và chi tiết|Kiểm toán, xuất|audit-logs|Khôi phục tra cứu, phân trang và CSV, XLSX trên 100 bản ghi mới nhất. Không xuất trường ẩn.
duyet-ai|AdminAiReviewPage|QuestionWorkspace|Chỉ số, danh sách, panel AI|Giám sát|questions|Chỉ đọc. Quản trị viên không thay người duyệt, không phê chuẩn.
danh-muc|CatalogAdminPage|AdminAuditPage|Cấu hình và biểu mẫu danh mục|Đơn vị, chương trình và phân công|organizations, programs, plos, subjects|Thêm PLO và CLO chính thức. Không chỉnh rubric hoặc chọn model trái cấu hình đóng băng.
quan-ly-nguoi-dung|UsersAdminPage|AdminWorkspace|Chỉ số, tìm kiếm, bảng tài khoản|Tra cứu người dùng, quyền|users|Vai trò đọc từ hệ thống. Phân công qua danh mục. Chưa tái lập mời, thêm và nhập tài khoản OIDC hàng loạt.
quan-ly-moodle|AdminMoodlePage|AdminWorkspace|Danh sách bên trái, hướng dẫn bên phải|Quản trị Moodle|exams, exports|Chỉ trao đổi tệp tương thích. Chưa có dịch vụ quản trị đích REST trong V3.1.
quan-ly-job|AdminJobsPage|AdminWorkspace|Chỉ số, bộ lọc, bảng và chi tiết|Theo dõi và hủy|jobs, cancel|Lọc, phân trang, xuất trên 50 bản ghi mới nhất. Quá hạn dựa trên lease PostgreSQL. Không tạo lại tác vụ tùy ý."""


def load(p):
    return json.loads(p.read_text("utf-8-sig"))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*cmd):
    return subprocess.check_output(["git",*cmd])


def render():
    actual=load(P/"current-results.json")
    refs={r["screenshot"]:r for r in load(P/"reference-results.json")}
    rules=load(P/"protocol.json")
    seen=set()
    rows=[]
    pictures=[]
    assets=[]
    alerts=0
    assert len(refs)==len(actual)==69
    paths=git("ls-tree","-r","--name-only",BASE,"frontend/src/css","frontend/public/images").decode().splitlines()
    for path in paths:
        dest=Path(path.replace("frontend/src/css/","frontend/src/v3/css/"))
        if path.endswith("/LoginPage.css"):
            dest=Path("frontend/public/login.css")
        ref=hashlib.sha256(git("show",BASE+":"+path)).hexdigest()
        assets.append([path,ref,dest.as_posix(),digest(dest)])
    for line in ROUTES.splitlines():
        route,old,new,layout,task,api,note=line.split("|")
        dest=Path("frontend/src/v3/pages/"+new+".tsx")
        assert dest.is_file()
        oldpath="frontend/src/pages/"+old+".jsx"
        source=hashlib.sha256(git("show",BASE+":"+oldpath)).hexdigest()
        screens=[r for r in actual if r["name"]==route]
        assert len(screens)==3
        links={side:[] for side in ("reference","current","diff")}
        pct=[]
        okay=True
        for screen in screens:
            f=screen["screenshot"]
            assert f not in seen
            seen.add(f)
            for side in links:
                image=P/side/f
                sha=digest(image)
                if side=="reference":
                    assert sha==screen["reference_sha256"]==refs[f]["sha256"]
                else:
                    assert sha==screen["sha256" if side=="current" else "diff_sha256"]
                links[side].append(f"[{f.split('-')[-1][:-4]}](../13-testing/ui-parity/{side}/{f})")
                pictures.append(dict(path=image.as_posix(),sha256=sha,bytes=image.stat().st_size))
            pct.append(screen["changed_fraction"])
            okay &= not any(f["clipped"] for f in screen["metrics"]["fields"])
            okay &= not (screen["errors"] or screen["metrics"]["overflow"] or screen.get("axe") or screen["tab"]=="BODY")
        alerts += int(max(pct)>rules["review_fraction"])
        route="/"+route.replace("fixture",":examId")
        css=old if old!="AdminAuditPage" else "AdminJobsPage"
        status="CẦN SỬA" if not okay else "PARTIAL" if max(pct)>rules["review_fraction"] or old not in ["HomePage","AboutPage","GuidePage"] else "Khớp ảnh mẫu"
        rows.append([route,old+".jsx · "+css+".css",screens[0]["role"],layout,task,
                     route+" · "+new+".tsx · "+api,"Khôi phục" if status=="Khớp ảnh mẫu" else "Khôi phục một phần",
                     note,*[" ".join(links[k]) for k in links],"Playwright, axe · "+", ".join(f"{p*100:.2f}%" for p in pct),status])
        assets.append([oldpath,source,dest.as_posix(),digest(dest)])
    assert len(rows)==23
    return dict(rows=rows,assets=assets,images=pictures,protocol=rules,metrics=actual,reference=list(refs.values()),
                screens=len(rows),over_review=alerts,within=sum(r["changed_fraction"]<=rules["review_fraction"] for r in actual),
                axe=sum(len(r["axe"]) for r in actual if "axe" in r),axe_runs=sum("axe" in r for r in actual),
                fields_checked=sum(len(r["metrics"]["fields"]) for r in actual),
                clipped=sum(f["clipped"] for r in actual for f in r["metrics"]["fields"]),
                overflow=sum(bool(r["metrics"]["overflow"]) for r in actual),errors=sum(len(r["errors"]) for r in actual))

def table(header,rows):
    return "\n".join("| "+" | ".join(str(x).replace("|","&#124;") for x in row)+" |"
                     for row in [header,["---"]*len(header),*rows])


def document(data,utc):
    commit=git("show","-s","--format=%ci",BASE).decode().strip()
    tree=git("rev-parse",BASE+":frontend").decode().strip()
    template=f"""# Khôi phục giao diện và đối chiếu từng màn hình

Lần kiểm tra {utc} · UI_PARITY_GATE PARTIAL. Đây là điều kiện của T03–T05, IMPLEMENTATION_COMPLETE và DEMO_READY.

## Chọn mốc đối chiếu

Đã xem nhánh, tag, reflog, lịch sử frontend, bản lưu trước chuyển đổi và App.jsx. Bản dev {BASE} ngày {commit}, cây frontend {tree} có đủ 23 trang JSX, 27 tệp CSS và tài sản nhận diện sát lần thay đổi lớn. Các bản lưu trước sửa chứa giao diện V3.1 đã thay đổi. Không dùng chúng làm chuẩn hình ảnh. Có thể đọc từng nguồn bằng git show với đường dẫn cuối trang.

scripts/benchmarks/reference_ui.py lấy frontend/src và frontend/public bằng git archive. Không checkout, không chạy backend cũ hoặc đăng nhập Firebase. Hai ảnh tuyến bị trống ban đầu được ghi riêng trong [nhật ký fixture](../13-testing/ui-parity/fixture-failures.json) trước khi chụp bù. Sau khi đủ mốc, trình chụp từ chối ghi đè reference. Git giữ nguồn có thể dựng lại. Tệp LoginPage.css gốc phục vụ từ frontend/public/login.css. Tệp frontend/src/v3/styles.css điều chỉnh tương phản, viền focus, bố cục nội dung dài và thao tác bằng bàn phím. Tài sản nhận diện giữ đường dẫn /images.

## Phương pháp và giới hạn

[Thông số cố định](../13-testing/ui-parity/protocol.json) · [DOM trước](../13-testing/ui-parity/reference-results.json) · [DOM sau](../13-testing/ui-parity/current-results.json). VISUAL_REFERENCE_FIXTURE chạy Playwright Chromium trên cùng máy với vai trò cố định, dữ liệu danh sách trống, giờ, múi giờ, locale và theme giống nhau. Tắt chuyển động, chờ phông, không che vùng ảnh. Thứ tự là 1440×900, 1366×768, 390×844. Một điểm ảnh được tính khi chênh lệch lớn nhất trên kênh RGB vượt 24. Khi quá 3% diện tích khung nhìn, cần kiểm tra trực quan. Chỉ số này không đủ nghiệm thu chức năng hoặc xác nhận tương đồng.

Có {len(data['rows'])} tuyến đối chiếu, 0 thiếu ảnh, {data['within']}/69 cặp nằm trong ngưỡng. Có {data['over_review']} màn hình vượt ngưỡng ở ít nhất một kích thước. Axe WCAG 2 A, AA và 2.1 AA ghi {data['axe']} vi phạm trên {data['axe_runs']} lần chạy. Trong {data['fields_checked']} lượt đo ô nhập, danh sách chọn và vùng soạn thảo hiển thị trong nội dung chính, có {data['clipped']} lượt bị cắt theo chiều ngang ở khung nhìn hoặc vùng biểu mẫu được kiểm tra. Có {data['overflow']} trường hợp tràn trang và {data['errors']} lỗi JavaScript. Kiểm tra Tab đầu tiên không thay cho duyệt toàn bộ bằng bàn phím, kiểm thử trình đọc màn hình hoặc mọi modal có dữ liệu. Không có kết luận chuyên gia về tương đồng. Kiểm thử tích hợp theo vai trò dùng OIDC thật ở localhost, tách khỏi ảnh fixture.

Các đường dẫn trong cột nguồn cũ tính từ frontend/src/pages và frontend/src/css. Các trang mới nằm tại frontend/src/v3/pages. Cột API dùng tiền tố /api/v3 trừ trang công khai, mailto và luồng OIDC. Header, menu di động, footer và các trạng thái tải, trống, lỗi, từ chối quyền dùng chung App.tsx, navigation.ts và Layout. Vai trò là vai trò chụp, không phải toàn bộ quyền được máy chủ cấp.

"""
    template+=table(["Tuyến gốc","Nguồn và CSS","Vai trò","Bố cục","Nghiệp vụ","Tuyến V3, trang và API",
        "Trạng thái khôi phục","Khác biệt, lý do và giới hạn","Trước","Sau","Ảnh sai khác","Kiểm thử","Đánh giá"],data["rows"])
    template+="\n\n## Đối chiếu nguồn và tài sản\n\n"+table(["Đường dẫn Git","SHA-256 cũ","Đường dẫn hiện hành","SHA-256 mới"],data["assets"])
    DOC.write_text(template+"\n","utf8")


if __name__=="__main__":
    from datetime import datetime,timezone
    document(render(),datetime.now(timezone.utc).isoformat())
