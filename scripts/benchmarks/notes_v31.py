"""V3.1 evidence notes. Use final captured runs rather than hand-entered gate totals."""
from __future__ import annotations

from collections import Counter

from metrics_v31 import ROOT, LIVE, data, rows


def table(head,records):
    def line(cells):
        return "| "+" | ".join(str(x).replace("|","&#124;").replace("\n"," ") for x in cells)+" |\n"
    return line(head)+line(["---"]*len(head))+"".join(line(r) for r in records)


def ui_summary(ui):
    return f"""## Khôi phục giao diện

Có đủ 23 màn hình từ Git, 23 tuyến tương ứng đã được nối lại và không có màn hình thiếu mốc. Đã khôi phục 27 stylesheet và 7 ảnh nhận diện. VISUAL_REFERENCE_FIXTURE dùng 3 khung nhìn, không che vùng động. Có {ui['within']}/69 cặp ảnh trong ngưỡng kỹ thuật, {ui['over_review']}/23 tuyến vượt 3% ở ít nhất một kích thước. Không quy đổi số ảnh này thành số màn hình đã nghiệm thu. Axe ghi {ui['axe']} vi phạm trong {ui['axe_runs']} lượt, {ui['overflow']} khung bị tràn, {ui['errors']} lỗi JavaScript. Kiểm tra thêm {ui['fields_checked']} ô biểu mẫu hiển thị phát hiện {ui['clipped']} trường hợp vượt chiều ngang. Kiểm tra Tab đầu tiên và các luồng đã chạy không bao phủ mọi tổ hợp phím và trạng thái.

UI_PARITY_GATE còn PARTIAL. Tài khoản do OIDC quản lý, đăng ký chuyển sang yêu cầu qua email, lịch cá nhân lưu theo trình duyệt, Moodle sử dụng trao đổi tệp. Còn khác biệt về các thao tác hàng loạt, mẫu cấu hình, quản trị danh tính, thao tác lập đề và trạng thái có dữ liệu. Cần sửa tiếp trước xác nhận thị giác độc lập. Không đưa backend Firebase cũ trở lại.
"""


def matrix(ui):
    base="../13-testing/ui-parity/"
    return ("[Đối chiếu 23 màn hình, chức năng, SHA-256 và 207 ảnh](../03-architecture/UI_RESTORATION_AND_FEATURE_PARITY.md)\\n\\n".replace("\\n","\n")+
            table(["Tuyến","Vai trò","Vị trí V3 và API","Sai khác theo 1440, 1366, 390","Kết luận","Bằng chứng"],[
                [r[0],r[2],r[5],r[11],r[12]," · ".join("["+caption+"]("+base+side+"/"+
                    r[0][1:].replace(":examId","fixture").replace("/","-")+"-1440.png)" for caption,side in
                    (("Trước","reference"),("Sau","current"),("Sai khác","diff")))] for r in ui["rows"]]))


def text(m):
    pair=m["comparison"]
    v=m["verification"]
    quality=[]
    for name,r in [("Gemma trước sửa",pair["old"]),("Gemma phát lại",pair["replay"]),
                   ("Gemma cặp",pair["paired"]),("Llama cặp",pair["control"]),
                   ("Gemma nguồn A mới",m["primary"]["evaluations"]),("Gemma nguồn B mới",m["second"]["evaluations"])]:
        c=r["counts"]
        quality.append([name,r["n"],r["invalid_union"],r["complete"],r["verified"],c["NEEDS_REVISION"],c["AI_FAILED"],
                        c["EVALUATION_INCOMPLETE"],c["EVALUATION_ERROR"],r["seconds"].get("p95"),r["complete_ci"]])
    audit=[]
    issues=[]
    for name,r in [("Cũ",pair["old"]),("Phát lại",pair["replay"]),("Cặp Gemma",pair["paired"]),
                   ("Cặp Llama",pair["control"]),("A mới",m["primary"]["evaluations"]),("B mới",m["second"]["evaluations"])]:
        a=r["normalization"]
        audit.append([name,r["n"],r["invalid_union"],len(a["affected"]),len(a["invalid"]),r["malformed_nli"]])
        for typ,item in sorted(a["by_type"].items()):
            def top(key):
                return ", ".join(f"{x} × {n}" for x,n in item[key].most_common(4)) or "—"
            issues.append([name,typ,item["n"],item["blind_agrees"],item["complete"],item["verified"],top("unknown"),top("failed")])
    audit_table=table(["Bộ","N","Có mã lỗi điểm","Sai khi kiểm trực tiếp","Số cặp sai","NLI không đọc được"],audit)
    issue_table=table(["Bộ","Dạng","N","Khớp giải mù","Đủ","AI đạt","Thiếu thường gặp","Không đạt thường gặp"],issues)
    comp=table(["Phạm vi","N","Lỗi cặp điểm","Đủ","AI đạt","Sửa","AI không đạt","Thiếu","Lỗi","p95 giây","CI đủ 95%"],quality)
    before=pair["old"]
    after=pair["replay"]
    wire=f"""## QQAF V1.1 và đối chứng wire

Bản cũ để mô hình tự trả verdict và ordinal_score. Có {len(before['invalid']['INVALID_VERDICT_SCORE'])} bản nháp lỗi INVALID_VERDICT_SCORE và {len(before['invalid']['INVALID_SCORE'])} lỗi INVALID_SCORE. Hợp hai tập là {before['invalid_union']}/44. Cùng 44 bản nháp, sau sửa còn {after['invalid_union']}/44. Phát lại cho {after['complete']} quyết định đủ thông tin, {after['verified']} AI_VERIFIED. Không sửa các kết quả lịch sử.

{audit_table}

Phép đếm thứ nhất dò hai mã lỗi có sẵn trong báo cáo. Phép kiểm thứ hai duyệt trực tiếp 71 dòng mỗi báo cáo bằng quy tắc độc lập trong metrics_v31.audit_normalization. Ở dữ liệu cũ, 113 dòng sai trên 39 hồ sơ. Lượt số 3 có C06 ghi PASS nhưng điểm là null, không mang hai mã lỗi trên. Giữ mẫu số và định nghĩa ban đầu cho so sánh 38/44, tách riêng sai lệch phát hiện thêm. Các số NLI không đọc được tính theo lần gọi. Các mã thiếu và không đạt dưới đây có thể đồng thời xuất hiện trên một bản nháp.

{issue_table}

qqaf.assessment.1 dùng EXCELLENT → PASS/5, MEETS_REQUIREMENT → PASS/4, BELOW_REQUIREMENT → FAIL/3, SUBSTANTIAL_DEFECT → FAIL/2, SEVERE_DEFECT → FAIL/1, INVALID → FAIL/0, UNKNOWN → UNKNOWN/null. Backend quyết định N/A, trọng số, phân loại và điều kiện chặn. Không tự điền kết quả thiếu. Xác minh ID, giá trị enum, lý do, đoạn nguồn, phiên bản và liên kết giữa các lượt trước khi ghi. Các tiêu chí còn thiếu được thử lại một lần theo nhóm. Lỗi kỹ thuật không phải căn cứ sửa nội dung. Đạt điểm 90 chưa đủ nếu có lỗi chặn.

Phát lại có {after['nli_missing_reason']} phán quyết NLI có kết luận nhưng thiếu giải thích. Có 1 trường hợp chọn sai đoạn. Lượt 45 của tập 56 cũ dừng vì ValueError khi chấm sư phạm, chưa chứng minh chính xác trường gây lỗi. Giữ kết quả này trong mẫu số. Bản v2.3 phân biệt MISSING_RATIONALE, INCONSISTENT_RATIONALE, MISSING_QUOTE và UNBOUND_CITATION, ghi số ký tự mà bộ kiểm tra NLI nhận ở mỗi đoạn. Bộ kiểm tra nguyên tử chỉ xét câu đầy đủ trong 900 ký tự đầu mỗi đoạn. Thiếu nguồn ngoài cửa sổ này vẫn là rủi ro. Cohort mới bổ sung required_evidence, anchors dùng chung và chặn khi hết ngân sách ngữ cảnh. Không dùng chênh lệch giữa hai cohort để kết luận nhân quả.

Cấu hình hai model đối chiếu có {sum(all(r.values()) for r in pair['pair_check'].values())}/14 cặp trùng dữ liệu giải mù, nguồn độc lập và rubric. Qwen3.5 4B là Generator. Giữ Gemma 3 4B làm Evaluator tạm thời. Nhánh Llama không chứng minh ưu thế về tính đúng, khả năng phát hiện lỗi hoặc độ đầy đủ. Không có nhãn chuyên gia cho phép chọn winner về chất lượng.
"""
    counts = [m[k]["evaluations"] for k in ("primary", "second")]
    wire+=f"""
## Phân tích các lượt mới trước build

Trong {sum(r["n"] for r in counts)} nháp có {sum(r["blind_agreement"] for r in counts)} đáp án khớp giải mù. F06 thiếu {sum(r["unknown"]["F06"] for r in counts)} lượt. B07 bị đánh trượt {sum(r["failure"]["B07"] for r in counts)} lượt và F10 bị đánh trượt {sum(r["failure"]["F10"] for r in counts)} lượt. Các lỗi cùng xuất hiện. Chúng là phán quyết máy, chưa được hai giảng viên xác nhận. Ví dụ nguồn A lượt 1, phần giải thích F10 nói tiếng Việt trái với mã vi. B07 suy chương học từ mã thay vì chủ đề thật.

Mã đo của cohort lưu ở commit 7153343, chính sách v3.1-evidence-anchors. Sau khi đo, bản Docker v3.1-scoped-topics-1 ghi rõ ngôn ngữ và loại định danh nội bộ của ô kế hoạch khỏi đầu vào sư phạm. Chủ đề lấy từ đơn vị kiến thức cùng học phần, cùng phiên bản và span đủ điều kiện. Thiếu chủ đề giữ B07 ở UNKNOWN. Không hạ chuẩn về bằng chứng, không đổi rubric hoặc ghi lại kết quả cũ. E2E đầu tiên dùng chính sách này. Kết quả TYPE-03 vẫn lặp cặp chương ví dụ trong B07, có lý do F10 vừa nhận diện tiếng Việt vừa coi là trái yêu cầu tiếng Việt. Chính sách v3.1-scoped-topics-2 giữ nguyên các neo điểm, đặt riêng trước dữ liệu và yêu cầu lý do trích đặc điểm quan sát trên câu hỏi. Chấm lại một lần phiên bản TYPE-03 ban đầu trên Docker. Không thay kết quả cũ. Bản vá scoped_topics_v31.patch tái lập bản E2E đầu. Hai bộ không dùng để suy ra quan hệ nhân quả.
"""
    table_v=table(["Dạng","Câu mới","Lượt đánh giá","Đủ","AI đạt","Bản sửa","COMPLETE hiện hành"],v["types"])
    cohort_text=""
    for name,title in [("primary","A · bộ song ngữ cũ, sinh mới"),("second","B · tài liệu quy trình mượn thiết bị")]:
        c=m[name]
        cohort_text+=f"\n\n### {title}\n\nYêu cầu {c['attempts']}. Trạng thái {dict(c['status'])}. Khoảng tin cậy Wilson 95% cho tỷ lệ nháp {c['draft_ci']}. Thời gian p95 mỗi lượt sinh {c['time_ms']['p95']} ms. Refined 0, duyệt 0 vì đây là nhánh đo thành phần tách khỏi workflow. Đã đối soát ID của từng nháp hợp lệ với đúng một báo cáo.\n\n"
        cohort_text+=table(["Loại","Ngôn ngữ","Yêu cầu","Nháp","Lỗi LLM","Trùng","Khác","Đã chấm","Đủ","AI đạt"],c["cells"])
    provenance=f"""## Kiến thức và nguồn

Trong {m['knowledge']['n']} đoạn kiểm tra, {m['knowledge']['exact']} có đúng một span khớp hash và {m['knowledge']['verbatim']} có văn bản sự kiện ghép lại đúng sau chuẩn hóa khoảng trắng. Xem knowledge.json để đối chiếu offset, loại và heading. Không suy ra độ phủ tất cả khái niệm, quan hệ, ví dụ hay ngoại lệ từ tỷ lệ này. Phát lại có source_integrity {dict(after['integrity'])}, citation_validity {dict(after['citations'])} và entailment {dict(after['entailment'])}. Có {after['bound_claims']}/{after['claims']} mệnh đề gắn trích dẫn và span. Đây là kiểm tra tự động, chưa có nhãn cho độ chính xác học thuật.
"""
    ocr=table(["Ngôn ngữ","DPI","PSM","N","CER","WER","Đọc đúng thứ tự","Bảng","Công thức","Mã","Tổng giây"],m["ocr"])
    ocr+="\n\nMỗi ô gồm hai bố cục và hai lựa chọn ngôn ngữ OCR. Dùng 32 lượt Tesseract thật trong image Docling, tách khỏi kiểm tra PDF hỗn hợp qua dịch vụ. CER và WER là trung bình theo ảnh. Kiểm tra thứ tự yêu cầu bốn dòng đầu đúng nguyên văn theo thứ tự. Công thức và mã đều 0/32 khi so chính xác sau chuẩn hóa khoảng trắng. Chưa có cơ sở thay OCR mặc định. Tài liệu NEEDS_REVIEW bị cách ly cho đến khi người có quyền xác minh đúng bản và SHA-256. Kiểm thử tự động xác minh luồng, không cấp nhãn học thuật."
    rag=table(["Nguồn","Nhánh","Có nguồn","Đủ đích @5","Âm","Từ chối","p95 giây"],m["retrieval"])
    rag+="\n\nĐủ đích đo ID thật của đoạn được lấy, kể cả truy vấn cần hai đoạn. Từ chối đo SUFFICIENT ở nhánh hiệu chỉnh và danh sách rỗng ở các nhánh khác. Năm nhánh dùng cùng 105 truy vấn lịch sử và 7 câu riêng. BGE-M3 và reranker chạy CPU. Mẫu số 80+25 và 5+2 không phải mẫu số phép đo trả lời.\n\n"
    rag+=table(["Nguồn","Nhánh","Dương","Đúng mốc nội dung","Trích dẫn chính xác","Đạt cả hai và ANSWER","Âm","Từ chối theo cờ","Lỗi","p95 giây"],m["answers"])
    rag+="\n\n70 lượt Qwen, ba mẫu chẩn đoán và bảy mẫu nguồn khác qua bảy nhánh. Ngân sách 64 từ, giữ cả đoạn. Bài cũ 0/18 kết hợp điều kiện nội dung và dẫn nguồn, chưa đủ bằng chứng mọi thất bại là do truy hồi. Bài này giải mã handle theo đúng đoạn được cấp và so với đáp án kỹ thuật. Kiểm tra từ hoặc số không chứng minh suy diễn. Có trường hợp trả số thiếu đơn vị hoặc vừa trả lời vừa báo INSUFFICIENT. Từ chối theo cờ chỉ đếm INSUFFICIENT không có trích dẫn, còn có thể chứa câu trả lời. Xem số nghiêm ngặt ở 17. Không suy ra yield đề thi từng nhánh từ phép đo này."
    dedup=table(["Bộ","N","TP","FP","TN","FN","Chờ (+)","Chờ (−)","Precision","Recall","F1","Gộp sai","Lọt","Độ phủ","Giây"],
        [[name,*[r[k] for k in "n tp fp tn fn review_pos review_neg precision recall f1 false_merge escape coverage seconds".split()]]
          for name,r in m["dedup"].items()])
    dedup+="\n\nSHA-256 ràng buộc nội dung và phản hồi. RapidFuzz 90 và cosine 0,88 chỉ tìm ứng viên. Quy tắc so cặp thận trọng giữ REVIEW nếu chưa đủ căn cứ, không coi khác CLO là đủ phân biệt. TP và FP là nhãn DUPLICATE, FN và TN là nhãn DISTINCT. Recall chia cho toàn bộ cặp dương kể cả chờ. F1 dùng recall này. Tỷ lệ lọt là FN trên toàn bộ dương. Tỷ lệ gộp sai là FP trên toàn bộ âm. Bộ 36 hiệu chỉnh, 12 lịch sử, 12 giữ lại dùng stem tổng hợp. Chưa xác minh chất lượng trên toàn bộ payload thực, chưa đo tỷ lệ trùng của ngân hàng được phê duyệt."
    mode=table(["Nhánh","Lượt","Ngôn ngữ","Tiêu chí","Có dẫn nguồn","Thiếu","Kết quả","Giây"],m["modes"])
    mode+="\n\nHai ca TYPE-03, một lần mỗi nhánh. Nhánh một lượt và sau kiểm tra độc lập chỉ đo giao thức sư phạm. Nhánh thứ hai tái sử dụng dữ liệu kiểm tra độc lập, không tính chi phí tạo chúng. Nhóm 3 và 6 thực hiện pipeline đầy đủ, gồm tiêu chí tất định. Nhánh nhả sau hai dùng lại cùng ID ở lần phát lại. Không so trực tiếp các mẫu số khác nhau. Chưa có bằng chứng thay nhánh độc lập hoặc giữ hai LLM cùng GPU."
    resources=table(["Cửa sổ","Bắt đầu UTC","Kết thúc UTC","Mẫu","Đỉnh host GiB","Trống tối thiểu GiB","Đỉnh WSL GiB","VRAM MiB","Khoảng hở lớn nhất (s)"],
       [[k,r["start"],r["end"],r["samples"],r["host_gib"],r["minimum_free_gib"],r["wsl_gib"],r["gpu_mib"],r["gaps"]["maximum"]]
        for k,r in m["resources"].items()])
    resources+="\n\nĐỉnh toàn máy gồm cả chương trình ngoài dự án. Có gián đoạn giữa các phiên. Nhật ký sequence.jsonl dừng sau bộ B. Bộ A có đủ 52 bản ghi kết quả, đối chiếu bằng ID, nhưng thiếu mã thoát của tiến trình chấm cuối. Không suy diễn kết quả thoát hay thời điểm nhả model từ số dòng. Khoảng trống mẫu không chứng minh ổn định. Sử dụng một LLM trên GPU, giải phóng BGE và reranker CPU sau giai đoạn. Không đạt mục tiêu giữ khoảng 2 GiB trống. TTFT ước tính từ thời gian nạp và xử lý prompt. File 17 ghi tách p95, TPS, thời gian nạp, nhóm thử lại và bộ nhớ từng container. Không kết luận OOM từ RAM cao."
    return dict(comp=comp,wire=wire,table_v=table_v,cohort=cohort_text,provenance=provenance,ocr=ocr,
                rag=rag,dedup=dedup,mode=mode,resources=resources)
