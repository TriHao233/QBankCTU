"""Regenerate the local V3.1 release package from the frozen inputs and measured runs."""
import ast
import metrics_v31 as measurements
import notes_v31 as notes
import report_ui_v31 as visual
import yaml
import json
import re
import hashlib
import math
import csv
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

V=Path("docs/v3")
B=V/"14-benchmark"
R=B/"v31"
P=V/"review-package"
D=V/"00-project"
E=V/"09-evaluation"
def read(p):return Path(p).read_text("utf-8-sig")
def write(p,value):Path(p).write_text(value.rstrip()+"\n","utf8")
def js(value):return json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)
def data(p):return json.loads(read(p))
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(path):return sha(Path(path).read_bytes())
def table(headers,rows):
    def line(row):return "| "+" | ".join(str(s).replace("|","\\|").replace("\n"," ") for s in row)+" |\n"
    return line(headers)+line(["---"]*len(headers))+"".join(map(line,rows))
def csvfile(p,header,rows):
    with Path(p).open("w",encoding="utf8",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
def block(s,lang=""):
    return "\n\n~~~~"+lang+"\n"+s.rstrip()+"\n~~~~\n\n"
def dump(x):return block(js(x),"json")
def section(text,a,b):return text.split("\n## "+a,1)[1].split("\n## "+b,1)[0].split("\n",1)[1].strip()
def lines(text,pattern):return [[cell.strip() for cell in l[1:-1].split("|")] for l in text.splitlines() if re.match(pattern,l)]
prompt=next(D.glob("*FROZEN*.md"))
design=D/"QBankCTU_V3_FINAL_DESIGN.md"
spec=read(prompt)
base=read(design)
files=sorted(P.glob("*"))
assert len(files)==20 and [p.name for p in files]==re.findall(r"^- \x60(\d\d_.*?\.(?:md|json))\x60",spec,re.M)
raw={}
for f in sorted(R.iterdir()):
    if f.suffix==".json":raw[f.stem]=data(f)
    if f.suffix==".jsonl":raw[f.stem]=[json.loads(s) for s in read(f).splitlines()]
    if f.suffix==".txt" and f.stem!="ddl-check":raw[f.stem]=read(f)
res=list(csv.DictReader(read(R/"resources.csv").splitlines()))
raw["resources"]=res
raw["release-resources"]=list(csv.DictReader(read(R/"release-resources.csv").splitlines()))
legacy={f.stem:data(f) for f in B.glob("EXP*.json")}
current=measurements.measured()
uim=visual.render()
ui=notes.ui_summary(uim)
ui_matrix=notes.matrix(uim)
now=notes.text(current)
livepath=measurements.LIVE
run={path.stem:data(path) for path in livepath.glob("*.json")}
v=current["verification"]
db=run["accept-db"]
inv=raw["inventory"]
api=data(V/"05-api/openapi.json")
catalog=data(E/"QQAF_CRITERIA_CATALOG.json")
c=catalog["criteria"]
prev=data(D/"QQAF_V1_BASELINE.json")
sys.path.insert(0,"backend/modules/evaluation")
import qqaf_catalog as qq
rubric_hash=sha(json.dumps(catalog,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode())
assert qq.RUBRIC_HASH==rubric_hash
expected=lines(spec,r"^\| [A-G]\d\d ")
check=[(a,b,s,r["criterion_name"],r["severity"],prev[a][1],r["applicability_conditions"],r["evaluation_method"])
       for (a,b,s),r in zip(expected,c) if r["criterion_id"]==a]
mismatches=[r for r in check if r[1:3]!=r[3:5]]
assert not mismatches
assert len(check)==len(c)==len(expected)==71 and len(set(r[0] for r in check))==71
changes=[(r[0],r[5],r[2]) for r in check if r[5]!=r[2]]
def flat(v):return ", ".join(map(str,v)) if isinstance(v,list) else str(v)
keys="criterion_id group_id criterion_name source_origin_type source_reference_ids precise_source_locator adaptation_rationale severity evaluation_method dedup_cluster implementation_location related_test_cases".split()
csvfile(E/"QQAF_CRITERIA_SOURCE_MAPPING.csv",keys,[[flat(r[k]) for k in keys] for r in c])
types=[f"TYPE-0{i}" for i in range(1,8)]
csvfile(E/"QQAF_QUESTION_TYPE_APPLICABILITY.csv",["criterion_id","conditions",*types],
    [[r.criterion_id,r.applicability_conditions,*[str(qq.is_criterion_applicable(r,question_type=t)[0]) for t in types]] for r in qq.QQAF_CRITERIA])
suite=ET.parse(R/"tests.xml").getroot().find("testsuite")
tests=[dict(x.attrib) for x in suite.iter("testcase")]
assert all(int(suite.get(k))==0 for k in ("failures","errors","skipped"))
raw["pytest"]={"suite":suite.attrib,"cases":tests}
raw["commands"]=["docker compose config -q","docker compose build backend auth frontend",
    "docker compose up -d --force-recreate","python -m v3_platform.bootstrap",
    "python -m pytest tests -p no:cacheprovider -q --tb=short --junitxml=/out/tests.xml",
    "npm run lint","npm run test","npm run build","npm audit",
    *["python scripts/benchmarks/run_playwright_mutation_e2e.py "+s for s in ("--live","--type02","--revision","--recheck","--security --load --ocr")],
    "docker compose restart postgres backend worker","python scripts/benchmarks/snapshot_v31.py after qbankctu",
    "python scripts/benchmarks/inventory_v31.py after"]
def count(rows,key):return dict(Counter(key(r) for r in rows))
def p95(seq):
    a=sorted(v for v in seq if v is not None)
    return round(a[math.ceil(len(a)*.95)-1],2) if a else None
def ci(k,n):
    if n==0:return "NOT_MEASURED"
    z=1.959964
    p=k/n
    m=(p+z*z/(2*n))/(1+z*z/n)
    d=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return f"{k}/{n} ({p:.1%}, Wilson 95% {max(0,m-d):.1%}–{min(1,m+d):.1%})"
g=raw["cohort"]
model=raw["gemma3"]
alt=raw["llama"]
status=lambda r:r["report"]["decision"]
pair=[r for r in model if r["attempt"] in {a["attempt"] for a in alt}]
assert len(pair)==len(alt)==14 and len(model)==sum(r["status"]=="GENERATED_DRAFT" for r in g)==44
assert all(len(r["report"]["criterion_results"])==71 for r in model+alt)
loc=v["load"]
assert all(not raw["frontend-"+k]["exitCode"] for k in ["test","lint","build","audit"])
assert not any(k["remaining"] for k in data(measurements.ROOT/"cleanup.json")["temporary"])
ab=[]
for k in sorted(set(a["name"] for a in raw["ablation"])):
    rows=[a for a in raw["ablation"] if a["name"]==k and a["repeat"]==0]
    ab.append([k,sum(r["full_source"] for r in rows if r["target"]),sum(r["abstain"] for r in rows if not r["target"]),len(rows)])
dedup=Counter(("T" if r["truth"]==r["pred"] else "F")+("P" if r["pred"] else "N") for r in raw["dedup"]["test"])
peaks={k:max(int(r[k]) for r in res if r[k].isdigit()) for k in ("used_kib","wsl_bytes","gpu_mib")}
answerable=[]
for key in ["bge","e5"]:
    for name in raw[key]["results"][0]["ranks"]:
        rows=[r for r in raw[key]["results"] if r["repeat"]==0 and r["pid"]]
        if len(rows)!=80:rows=[r for r in rows if str(r["pid"]).startswith("p")]
        answerable.append([key,name,len(rows),sum(r["ranks"][name][:1]==[r["pid"]] for r in rows),
            round(sum(1/(r["ranks"][name].index(r["pid"])+1) for r in rows if r["pid"] in r["ranks"][name])/len(rows),4)])
live=count(db["evaluation_runs"],lambda r:r["decision"])
vitest=int(re.search(r"Tests\s+(\d+) passed", " ".join(raw["frontend-test"]["logs"])).group(1))
stats=dict(pytest=len(tests),vitest=vitest,browser=v["browser"],load=loc,live=live,
           mismatches=mismatches,severity_changes=changes,measured=current)
print("Severity changes, mismatches, live",len(changes),len(mismatches),live)

# Independent link to each experimental decision
exper=lines(spec,r"^\| EXP-\d\d ")
assert len(exper)==15
decisions=[
("DECISION_VERIFIED","pgvector","EXP01_EXP02_INFRA_RESULTS + inventory.plan. 2.000 vector và 60 truy vấn cũ. Truy vấn nhỏ có lọc dùng quét tuần tự. Chưa suy rộng HNSW."),
("PASS","PostgreSQL","queue. Mỗi hệ chạy 2 × 24 tác vụ, lỗi tạm ở 0, 8, 16. Cùng SHA, PG 5,262 và 5,263 s, Celery 5,176 và 5,118 s. Giữ PG để tránh hai nơi quản lý trạng thái."),
("FAIL","Tesseract vie+eng qua Docling","ocr, mixed, paddle, ocr-log. PaddleOCR tốt hơn ở tiếng Anh, CER tiếng Việt trên 20%. Không bên nào giữ nguyên công thức trên mẫu thử."),
("PASS","Native + OCR có chọn lọc","parser. 4 định dạng × 5 chi tiết, mỗi nhánh 20/20, Docling HTTP 200. Mẫu đơn giản chưa chứng minh tái tạo bố cục phức tạp."),
("PASS","BGE-M3","bge, e5. 77 và 74 lượt đúng đầu tiên trên 80. Hai vòng, 25 truy vấn âm riêng."),
("DECISION_VERIFIED","BM25 + RRF","bge. Sparse 76/80 hơn BM25 72/80, chưa có lợi ích downstream hoặc bộ nhớ đủ thuyết phục để thay hệ đã chốt."),
("DECISION_VERIFIED","Rerank luôn bật","EXP05_TO_09_RAG_105Q_BENCHMARK. Adaptive kích hoạt 92,5%, không có lợi về tốc độ. Loại khỏi mặc định."),
("DECISION_VERIFIED","Parent–child","ablation. Cùng ngân sách 64 từ tách khoảng trắng. Phép đo tìm lại mệnh đề, chưa đo chất lượng trả lời."),
("FAIL","Hybrid corrective","ablation. Có mẫu âm và 27 phản hồi Qwen ở answer-probe. 0/18 câu có đáp án đạt cả điều kiện nội dung và trích dẫn. Chưa có yield câu thi đủ QQAF từng nhánh."),
("DECISION_VERIFIED","Qwen3.5 4B","EXP10_GENERATOR và cohort. Đối chứng cũ 14+14, mẫu mới 56. Chưa có nhãn chuyên gia."),
("FAIL","Giữ Gemma 3 4B tạm thời","gemma3, llama, blind. Không bên nào cho hồ sơ toàn vẹn trên 14 cặp. Llama ít lỗi kỹ thuật hơn. Không kết luận Gemma tốt hơn."),
("FAIL","SHA-256, RapidFuzz, BGE-M3","dedup. Chưa đạt mục tiêu giảm gộp nhầm, chưa thay ngưỡng dựa trên tập kiểm tra."),
("FAIL","Kiểm định độc lập nhiều bước","modes. Hai ca TYPE-03. Dự đoán verdict đơn lẻ thiếu lý do, không đủ điều kiện thay báo cáo nhóm."),
("FAIL","Nạp tuần tự và gỡ có kiểm tra","resources, bounded. Có gián đoạn, chưa đủ bằng chứng ổn định dài hạn. Không ép hai model cùng GPU."),
("DECISION_VERIFIED","OIDC demo","EXP15_IDP_KEYCLOAK_VS_LOCAL_OIDC, protocol. IdP trường chưa được cấp, chưa nghiệm thu vòng đời tài khoản thật.")]
decisions[2]=("FAIL","Docling + Tesseract vie+eng CPU","repair/ocr.json · 32 lượt. Chưa khôi phục nguyên vẹn mã và công thức. Giữ cách ly và xác minh.")
decisions[8]=("FAIL","Hierarchical Hybrid Corrective RAG","repair/*-retrieval và answer-probe. Tìm đủ 85/85 nguồn đích nhưng câu trả lời và dẫn nguồn chưa ổn định. Chưa có yield QQAF từng nhánh.")
decisions[10]=("FAIL","Gemma 3 4B tạm thời","repair/gemma3 và llama, cùng 14 mẫu. 1/14 và 0/14 đủ đánh giá. Thiếu gold, chưa có winner chứng minh chất lượng.")
decisions[11]=("FAIL","SHA-256, RapidFuzz, BGE-M3, xác minh cặp","repair/dedup. 36 + 12 + 12. Còn cặp lọt và REVIEW. Không thay ngưỡng.")
decisions[12]=("FAIL","Giải mù, NLI và chấm nhóm độc lập","repair/modes, cùng hai ca TYPE-03. Chưa có nhánh đạt gate.")
decisions[13]=("FAIL","Tuần tự, một LLM trên GPU","repair/resume.csv và modes. Không đủ khoảng trống RAM, có khoảng gián đoạn. Không xác nhận SLO dài hạn.")
exp_rows=[[a,b,*decision] for (a,b),decision in zip(exper,decisions)]
exptable=table(["ID","Phạm vi bắt buộc","Trạng thái","Chọn","Dữ liệu và giới hạn"],exp_rows)
checks=v["db"]
stable=all([checks[k] for k in ("preserved","restored","restart","cas","cas_restart","ui_restart","ui_cas")]+[v["image_parity"],v["recovery"]])
smoke_results=raw["smoke"]
stack_evidence=[s for label in ("isolated-updated","isolated-final","isolated-restarted","before-mobile-demo","isolated-ui","isolated-ui-restarted","demo")
                for s in run[label+"-health"]["services"]]
stable = stable and all((
    run["build"]["exit"]==0,run["ddl"]["restored"],len(stack_evidence)==63,
    run["db-final-demo"]["tables"]==run["db-after"]["tables"],
    run["cas-demo-recheck"]==run["cas-demo-final"],
    run["build-ui"]["exit"]==0, v["ui_regression"]["roles"], v["ui_regression"]["routes"]==17,
    all(run[name][k] for k in ("db_removed","cas_removed","override_removed") for name in ("cleanup-test","cleanup-ui")),
    all(s["exit"]==0 and not s["oom"] and s["restarts"]==0 for s in stack_evidence),
    all(smoke_results[k]["verified_unload"] and smoke_results[k]["tokens"]>0 for k in ("qwen3.5:4b","gemma3:4b")),
    smoke_results["bge"]["dim"]==1024, bool(smoke_results["reranker"]["ranking"]),
    set(r["name"] for r in inv["models"])=={"qwen3.5:4b","gemma3:4b"},
    v["roles"],v["catalog"],v["scope_assertions"]>=59,
    not int(v["load"]["Failure Count"]),int(v["load"]["Request Count"])>0,
    v["negative"]["revoke"]==v["negative"]["rotation"]==200,
    len(v["negative"]["negative"])>=15 and all(n in (400,401,403,404,409,422) for n in v["negative"]["negative"].values()),
))
gates=[
["IMPLEMENTATION_COMPLETE","FAIL","Thiếu bằng chứng chất lượng RAG, OCR, suy luận, trùng nghĩa và khôi phục giao diện. Xem 02 và 16."],
["INTEGRATION_COMPLETE","FAIL","Chưa có chuỗi đủ cả 7 dạng tới COMPLETE, đề và xuất mới. Xem 19."],
["DOCKER_READY","PASS" if stable else "FAIL","Demo cục bộ sau build, health, test, smoke, kiểm tra phiên bản, SHA-256 PostgreSQL và CAS, xem 19."],
["DEMO_READY","FAIL","Thiếu hai gate đầu và UI_PARITY_GATE."],
["RESEARCH_VALIDATED","BLOCKED","Thiếu hai giảng viên độc lập, đối soát nhãn và kiểm định giữ lại theo tài liệu."],
["PRODUCTION_READY","BLOCKED","Thiếu hạ tầng được duyệt, IdP trường, TLS, S3, vLLM, HA, SLO, kiểm thử tải và bảo mật production."]]
gate_table=table(["Gate","Trạng thái","Căn cứ"],gates)
stack=lines(section(spec,"02","03"),r"^\| ")[1:]
technologies=lines(base,r"^\| T\d\d ")
br=lines(spec,r"^\| BR-\d\d\d ")
assert (len(stack),len(technologies),len(br))==(38,52,32)
evidence=["active-code","browser, frontend-build","browser, thiếu audit accessibility","frontend-test, frontend-lint",
"inventory, 07","pytest, live-db","db-restore, tests","db-after, cas-after","EXP-01","EXP-02, pytest QF01–08",
"cas-after, mixed","EXP-04","EXP-03","live-db, thiếu đối soát độ phủ toàn văn","EXP-05","EXP-06","bge, pytest phase5",
"EXP-07","EXP-07","EXP-08/09","live-db, pytest phase6","EXP-10","EXP-11","EXP-12","live-db.blind_attempts",
"live-db.claim_verdicts, pytest P0A","20, catalog","pytest phase_a, 20","recheck, live-db v3 chưa qua",
"pytest QF, thiếu phê duyệt mới","protocol, EXP-15","protocol, admin, pytest security, thiếu ma trận org đầy đủ",
"live, browser, 07","browser, pytest P0C, thiếu roundtrip LMS thật","live-db.worker_trace, thiếu backend thu thập",
"pytest, browser, locust","inventory","gate production"]
def label(i,fail,decision=(),opt=(),blocked=()):
    return "FAIL" if i in fail else "DECISION_VERIFIED" if i in decision else "NOT_REQUIRED" if i in opt else "BLOCKED" if i in blocked else "PASS"
evidence[1:4]=["App.tsx, frontend-build, scope, ui-parity","report_ui_v31, visual_v31, axe và 23 tuyến còn kiểm tra","api.ts, Vitest, thiếu một số chức năng cũ"]
evidence[13]="extractor.py, repair/knowledge.json · 24 đoạn có kiểm tra, chưa đánh giá chuyên gia"
evidence[19]="hybrid_v3.py, repair/*-retrieval, answer-probe"
evidence[22:24]=["ollama_v3_clients.py, repair/gemma3, llama","pair_verification.py, repair/dedup"]
evidence[31]="router.py, services.py, scope, PostgreSQL, access revocation"
evidence[34]="telemetry.py, traces, test_v31_telemetry"
evidence[35]="pytest, accept-browser, accept-locust"
evidence[36]="release_v31, demo-health, active-code, model_init"
evidence=[x.replace("live-db","accept-db").replace("browser,","accept-browser,") for x in evidence]
protected=v["roles"] and v["catalog"] and v["scope_assertions"]>0
trace_seen=bool(v["http_to_worker"] and v["worker_to_ai"])
errors=[2,3,4,13,14,20,23,24,26,29,30,34]+([] if protected else [32])+([] if trace_seen else [35])
stack_rows=[r+[label(i,errors,[9,16,18,19,22,31],[],[38]),evidence[i-1]] for i,r in enumerate(stack,1)]
tref=[1,1,2,3,4,5,6,7,8,9,10,10,10,11,10,12,12,13,14,20,15,16,17,18,20,21,22,23,25,37,38,22,26,25,26,24,27,27,26,29,30,37,31,32,33,35,35,36,36,37,38,11]
issues=[3,4,5,18,19,25,28,32,33,34,35,36,37,39,40,41,42,48]+([] if protected else [44])+([] if trace_seen else [46])+([] if stable else [50,51,52])
tref[50]=37
trows=[r+[label(i,issues,[10,20,22,24,27,43],[15,47],[31]),evidence[tref[i-1]-1]] for i,r in enumerate(technologies,1)]
trows[50][-1]+=" · phạm vi demo, không xác nhận production"
s_table=table(["Thành phần","Chốt V3.1","Bằng chứng yêu cầu","Kết luận","ID"],stack_rows)
t_table=table(["ID","Chức năng","Thiết kế","Quyết định gốc","Lý do gốc","Kết luận","ID"],trows)
def trace(i):
    if i==16:return "evidence_verifier.py, ai_pipeline.py","test_p0a, repair/knowledge, trích dẫn chưa luôn đủ"
    if i==17:return "hybrid_v3.py, generator_v3.py","repair/answer-probe, chưa đủ chứng minh ngữ nghĩa"
    if i==19:return "pair_verification.py, services.py","repair/dedup, vẫn sót cặp"
    if i==30:return "router.py, services.py, worker.py","test_p0b, scope và access revocation"
    if i<=2 or 16<=i<=20:return "ai_pipeline.py, generator_v3.py","phase6, live-db"
    if i<=9 or i in (15,29):return "scoring_engine.py, 0003_qqaf_v11.py","phase7, phase_a, live-db"
    if i in (23,25):return "services.py, models.py","test_db_gate_claim_concurrency_review_and_revocation, fk_v3_exam_item_qv_composite"
    if i in (24,26,27):return "services.py, blueprint_v3.py","phase8_9, P0C"
    return "router.py, services.py, state_machine_v3.py","phase8_9, QF, security_guards"
assert any(row["name"]=="test_db_gate_claim_concurrency_review_and_revocation" for row in tests)
brrows=[r+[*[entry.replace("live-db","accept-db") for entry in trace(i)],label(i,[16,17,19]+([] if protected else [30]))] for i,r in enumerate(br,1)]
brtable=table(["BR","Quy tắc","Mã","Kiểm tra","Kết luận trong phạm vi kiểm thử"],brrows)
csvfile(V/"IMPLEMENTATION_TRACEABILITY.csv",["BR","rule","source","evidence","status"],brrows)
csvfile(D/"REQUIREMENTS_TRACEABILITY_MATRIX.csv",["id","topic","choice","design","reason","status","evidence"],trows)
csvfile(V/"13-testing/REQUIREMENT_TEST_MAPPING.csv",["BR","suite","result"],[(r[0],r[-2],r[-1]) for r in brrows])
csvfile(V/"13-testing/TEST_CASE_CATALOG.csv",["suite","case","seconds","status"],[(t["classname"],t["name"],t["time"],"PASS") for t in tests])
csvfile(V/"04-database/DATA_DICTIONARY.csv",list(inv["columns"][0]),[list(r.values()) for r in inv["columns"]])
csvfile(B/"CONFUSION_MATRIX.csv",["population","TP","FP","TN","FN","review_positive","review_negative","status"],
        [["expert-heldout","","","","","","","NOT_MEASURED"]]+[[k,*[r[col] for col in ("tp","fp","tn","fn","review_pos","review_neg")],"synthetic"] for k,r in current["dedup"].items()])
csvfile(B/"RAG_ABLATION_RESULTS.csv",["split","method","positive","full_source","negative","abstain","p95_s"],current["retrieval"])
latest_samples=[row for window in ("resource","resume","release")
                for row in csv.DictReader(read(measurements.ROOT/(window+".csv")).splitlines())]
latest_samples.sort(key=lambda row: row["utc"])
csvfile(B/"RESOURCE_UTILIZATION.csv",list(latest_samples[0]),[list(r.values()) for r in latest_samples])
csvfile(B/"GOLD_DATASET_ANNOTATION_TEMPLATE.csv","blind_id document_cluster anonymous_reader frozen_hash key_valid evidence_valid unique distractor_valid bloom clo critical defect_ids decision rationale adjudication".split(),[])
csvfile(B/"BLIND_CANDIDATES.csv",["blind_id","source_cluster","question","reference"],[
    [sha(js(r["draft"]).encode())[:20],r["section_id"],json.dumps({k:v for k,v in r["draft"].items() if k not in ["generation_metadata","resolved_evidences","question_id"]},ensure_ascii=False),json.dumps(r["draft"]["resolved_evidences"],ensure_ascii=False)] for r in g if r["status"]=="GENERATED_DRAFT"])
mixed=raw["mixed"]
new_cohorts=[current[key] for key in ("primary","second")]
requests_new=sum(c["attempts"] for c in new_cohorts)
drafts_new=sum(c["status"]["GENERATED_DRAFT"] for c in new_cohorts)
judged_new=sum(c["evaluations"]["n"] for c in new_cohorts)
complete_new=sum(c["evaluations"]["complete"] for c in new_cohorts)
summary=f"""**V3.1 · Trạng thái theo bằng chứng mới.** Đã đối chiếu trực tiếp 71 ID, tên và severity với Master V3.1. Giữ nguyên QQAF V1.1, kiến trúc, PostgreSQL và hai họ model. Có {sum(r[-1]=="PASS" for r in brrows)}/32 BR đạt trong phạm vi kiểm tra và 9/15 quyết định kỹ thuật trước đây có bằng chứng theo phạm vi cũ. Sáu EXP bổ sung đã đo, chưa đủ điều kiện đóng. Có {len(tests)} kiểm thử pytest và {vitest} Vitest đạt, lint và build đã hoàn tất.

Cùng 44 bản nháp, số hồ sơ có mã lỗi verdict/score giảm từ 38 xuống 0. Kiểm tra độc lập bao gồm cả PASS thiếu điểm cho kết quả 39 xuống 0. Có 6 quyết định đủ, 37 thiếu, một lỗi kỹ thuật và 0 AI_VERIFIED. Không hợp thức hóa điểm cao khi có điều kiện chặn.

Trong {requests_new} yêu cầu trên hai bộ nguồn mới, có {drafts_new} câu nháp hợp lệ. Đã chấm {judged_new}/{drafts_new} bản nháp. Có {complete_new} lượt chấm đủ căn cứ. Xem báo cáo 16.

Trên Docker, ba tác vụ tạo {sum(r["actual"] for r in v["generation"])}/{sum(r["requested"] for r in v["generation"])} câu. Tác vụ đầu chỉ tạo 6/7. Các tác vụ bổ sung TYPE-05 được tính riêng. Có {sum(live.values())} lượt chấm gồm một lần chấm lại và không có dạng nào đạt AI_VERIFIED. Xem báo cáo 19. Khóa evaluation_audit trong file 17 lưu kết quả từng tiêu chí theo thứ tự criterion_order, lý do chặn khi chạy tích hợp và một mẫu phản hồi thô cho từng bộ dữ liệu. Phép thử quy trình tự động không thay đánh giá của giảng viên.

{ui}"""
# Actual diagrams and schema
H=V/"18-diagrams"
arch="""flowchart LR
  UI[React + Vite] --> N[Nginx localhost 8080]
  UI -->|PKCE| ID[OIDC localhost 8085]
  N -->|REST + SSE| A[FastAPI]
  A --> ID
  A --> PG[(PostgreSQL 17 + pgvector)]
  A --> CAS[(SHA-256 volume)]
  W[Worker] -->|lease + fence| PG
  W --> CAS
  W --> DOC[Docling CPU + Tesseract]
  W --> CPU[BGE-M3 + reranker]
  W --> GPU[Ollama Qwen / Gemma sequential]
"""
job="""stateDiagram-v2
  [*] --> QUEUED
  QUEUED --> RUNNING
  RUNNING --> RETRYING
  RETRYING --> RUNNING
  RETRYING --> CANCELLED
  RUNNING --> RUNNING: expired lease, new fence
  RUNNING --> DEAD_LETTER
  RUNNING --> COMPLETED
  RUNNING --> PARTIALLY_COMPLETED
  RUNNING --> FAILED
  RUNNING --> CANCEL_REQUESTED
  CANCEL_REQUESTED --> CANCELLED
  QUEUED --> CANCELLED
"""
seq="""sequenceDiagram
  participant U as Teacher
  participant A as API
  participant P as PG
  participant W as Worker
  participant L as Ollama
  U->>A: POST generation-jobs
  A->>P: scope, plan and job
  A-->>U: 202 + status_url + events_url
  W->>P: lease, token
  W->>L: evidence, Qwen
  W->>P: DRAFT v1
  W->>L: independent context, no answer key
  W->>P: persist blind attempt
  W->>L: atomic claims, then grouped rubric
  W->>P: immutable group checkpoints\n  W->>P: 71 rows, decision, gate
  U->>A: GET SSE + Last-Event-ID
  A-->>U: ordered events
"""
transition_src=ast.parse(read("backend/modules/questions/state_machine_v3.py"))
allowed=next(n.value for n in transition_src.body if isinstance(n,ast.AnnAssign) and getattr(n.target,"id","")=="ALLOWED_TRANSITIONS")
life="stateDiagram-v2\n  [*] --> DRAFT\n"
for source,dests in zip(allowed.keys,allowed.values):
    for dest in sorted(ast.literal_eval(dests.args[0]) if dests.args else []):
        life+=f"  {source.value} --> {dest}\n"
erd="erDiagram\n"+"".join("  "+r["parent"]+(" ||--" if r["required"] else " |o--")+("o| " if r["single"] else "o{ ")+r["child"]+" : "+r["field"]+"\n" for r in inv["fk"])
uml="@startuml\nhide circle\n"+"".join(f"""entity {t}\n""" for t in sorted(set(r["table_name"] for r in inv["columns"])))
for r in inv["fk"]:
    uml+=r["parent"]+(' "1"' if r["required"] else ' "0..1"')+' -- '+('"0..1" ' if r["single"] else '"0..*" ')+r["child"]+' : '+r["field"]+'\n'
uml+="@enduml"
diagrams={"architecture":arch,"jobs":job,"evaluation":seq,"lifecycle":life,"erd":erd}
for k,diagram in diagrams.items():write(H/f"mermaid/v31_{k}.mmd",diagram)
write(H/"plantuml/v31_erd.puml",uml)
write(H/"plantuml/v31_runtime.puml","""@startuml
actor Teacher
Teacher -> Nginx
Teacher -> OIDC : PKCE
Nginx -> FastAPI : /api/v3
FastAPI --> OIDC
FastAPI -> PostgreSQL : transaction
Worker -> PostgreSQL : claim and renew
Worker -> Docling : scan
Worker -> Ollama : Qwen then Gemma
Worker -> CAS
FastAPI -> CAS
@enduml""")
write(H/"DIAGRAM_INDEX.md","# V3.1\n\n"+'\n'.join(f"- [{k}](mermaid/v31_{k}.mmd)" for k in diagrams)+
    "\n- [PlantUML ERD](plantuml/v31_erd.puml)\n- [PlantUML runtime](plantuml/v31_runtime.puml)\n\nCác sơ đồ không có tiền tố v31_ và ảnh cũ là tư liệu thiết kế lịch sử. Năm sơ đồ V3.1 có cả hai bản xuất.\n\n"+"\n".join(f"- {k} · [SVG](svg/v31_{k}.svg) · [PNG](png/v31_{k}.png)" for k in diagrams))
routes={}
for path,ops in api["paths"].items():
    for method,entry in ops.items():
        if isinstance(entry,dict):routes[(method.upper(),path)]=entry.get("operationId","")
def guards(path,method):
    key=path.removeprefix("/api/v3")
    for tree in [ast.parse(read("backend/v3_platform/router.py")),ast.parse(read("backend/main.py"))]:
        for node in tree.body:
            if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
            for deco in node.decorator_list:
                if not isinstance(deco,ast.Call) or not deco.args:continue
                if getattr(deco.args[0],"value",None)!=key or getattr(deco.func,"attr","").upper()!=method:continue
                calls=sorted({n.func.attr for n in ast.walk(node) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr.startswith("require_")})
                calls+=sorted({n.func.id for n in ast.walk(node) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id.startswith("require_")})
                auth="get_current_actor" in ast.unparse(node)
                return [node.name,node.lineno,(("Bearer " if auth else "")+", ".join(calls)).strip() or "Xem dependency và service"]
    return ["main.py","—","Xem handler"]
perms=[[method,path,*guards(path,method)] for method,path in routes]
csvfile(V/"05-api/API_PERMISSION_MATRIX.csv",["method","path","handler","line","direct_checks"],perms)
write(V/"05-api/API_EXAMPLES.json",js({"upload":raw["live"]["steps"][1]["detail"]["upload"],"queued":raw["queued"],"revision":raw["revision"]["steps"][-1]["detail"]}))
# Existing historical exporters reference this filename. Keep one authoritative local contract.
write(V/"05-api/openapi_v3.json",js(api))
write(V/"05-api/openapi.yaml",yaml.safe_dump(api,allow_unicode=True,sort_keys=False))
assert yaml.safe_load(read(V/"05-api/openapi.yaml"))==api
roles={"Administration":"Org, chương trình, học phần và giám sát. Quyền quản trị không thay vai trò giảng viên.",
"Giảng viên":"Truy cập trong phạm vi học phần. Sửa và kiểm định lại yêu cầu tác giả hoặc phụ trách. Phê duyệt cần claim và checklist.",
"Worker":"Chạy với job có chủ thể và phạm vi, kiểm tra fencing_token và hạn thuê khi ghi.",
"AI":"Sinh đề xuất, tìm bằng chứng và chấm. Không được chuyển sang COMPLETE."}
subjects=table(["Chủ thể","Trách nhiệm"],roles.items())
testtable=table(["Suite","Số ca"],Counter(t["classname"] for t in tests).items())
trace=table(["ID","Rủi ro và sửa đổi","Bằng chứng","Còn thiếu"],[
["P1","Khóa học phần trước gỡ hoặc hạ vai trò phụ trách, kiểm tra active TEACHER. Form chương trình, PLO, CLO, phân công.","AdminAuditPage, CurriculumPanel, pytest competing_admin","Phạm vi thử ở một đơn vị, chưa có liên thông danh tính trường."],
["P0-A","Sai severity, thiếu Minor, sai thang, UNKNOWN. Catalog 1.1, kiểm tra tính đủ trước khi chấm.","phase_a, 20","Chưa xác nhận giá trị sư phạm."],
["P0-A","Lộ key và dẫn sai nguồn. Tách DTO, lưu blind trước đối chiếu, bắt buộc câu trích có span.","P0A, repair/live/accept-db","Có ca mô hình thiếu hoặc sai trích dẫn."],
["P0-B","Worker hết lease. Đồng hồ DB, khóa bản ghi, fencing trước commit, hủy khi mất heartbeat.","QF01–08, expiry","Chưa thử HA đa máy."],
["P0-C","Mất điểm khi đổi dạng. Chặn tương tác không tương đương, kiểm tra tập đáp án, tách mã đề.","P0C, browser","Chưa import LMS thật."],
["P1","Cách ly trang quét, tải bản gốc, xác minh và lưu bản mới.","mixed, ocr-log","Đã so sánh PaddleOCR trên mẫu nhân tạo. Cần tập thực nhiều môn."],
["P1","Tái sử dụng token, quyền, replay sự kiện, lịch sử sau revision.","protocol, revision, recheck","Chưa có IdP trường và pentest."],
["P1","Sai ngôn ngữ và trùng câu. Chặn sai ngôn ngữ rõ ràng, tách chuỗi trong ngoặc kép.","phase6, dedup","Heuristic không bảo đảm văn phong, FP và FN vẫn cao."],
["P1","Sinh, chấm và sửa bảy dạng.","cohort, gemma3, llama, repair/live/accept-db","Chưa có chuỗi hoàn chỉnh đến ngân hàng cho từng dạng."]])
diagram_doc="\n\n".join("## "+name+"\n"+block(body,"mermaid") for name,body in diagrams.items() if name!="erd")
e2edoc=table(["Công việc","Loại","Trạng thái","Lượt","Mã hàng rào"],[(j["id"],j["job_type"],j["status"],j["attempt_count"],j["fencing_token"]) for j in sorted(db["jobs"],key=lambda x:x["created_at"])])
def evaluations(records):
    items=[]
    for ev in sorted(records["evaluation_runs"],key=lambda e:e["created_at"]):
        version=next(v for v in records["question_versions"] if v["id"]==ev["question_version_id"])
        items.append([version["question_type"],version["language"],version["id"],version["origin_type"],ev["decision"],ev["weighted_score"],ev["evidence_report_json"].get("entailment"),ev["hard_gate_blockers"]])
    return table(["Dạng","Yêu cầu","Version","Nguồn","Quyết định","Điểm","Suy diễn","Chặn"],items)
quality=evaluations(db)
experiment_note=f"""## Lượt sinh chính, lượt bổ sung và kiểm tra lại

Docker lượt đầu lưu {v["generation"][0]["actual"]}/7 nháp. TYPE-05 bị từ chối khi nhiều phần tử trái ánh xạ vào cùng phần tử phải. Worker đã ghi COMPLETED mặc dù thiếu một câu. Các bước trình duyệt đã chạy thành công, nhưng bộ kiểm tra cũ chỉ xét trạng thái công việc. Điểm kiểm tra đủ 7 câu của lượt này là FAIL. Bản sửa bổ sung phép so generated_count với requested_count, trạng thái PARTIALLY_COMPLETED và thông báo lý do loại trên giao diện. Kiểm thử PostgreSQL test_generation_shortfall_has_matching_persisted_terminal_event kiểm tra cả sự kiện cuối.

Lượt tiếng Anh bổ sung TYPE-05 trên cùng tài liệu tạo {v["generation"][1]["actual"]}/1 nháp. Có 7 nháp trong 8 yêu cầu, 7 kết quả EVALUATION_INCOMPLETE ở lần chấm đầu, 0 AI_VERIFIED, 0 COMPLETE. Chấm lại TYPE-03 trên cùng phiên bản là phép kiểm tra prompt riêng. B07 thôi lặp ví dụ chương học và chuyển sang nhận xét về cung cầu. F10 vẫn trả UNKNOWN dù lý do nhận diện đúng ngôn ngữ. UNKNOWN tăng từ 7 lên 13. Kết quả vẫn thiếu, chưa có bằng chứng cải thiện chất lượng tổng thể. Yêu cầu chấm trùng bị chặn 409 và bản ghi gốc không đổi. Không cộng thêm nháp. PDF và DOCX đến từ đề mẫu đã tồn tại. Việc mở hai tệp không xác nhận quy trình xuất đề từ câu vừa sinh.

Phép kiểm tra riêng sau sửa trạng thái trên bản backend cuối yêu cầu một câu TYPE-05 tiếng Việt. Kết quả {v["generation"][2]["actual"]}/1, trạng thái {v["generation"][2]["stored"]}. Mẫu này kiểm tra số liệu đầu cuối, không thay thế thất bại ban đầu. Tổng {sum(r["actual"] for r in v["generation"])}/9 câu trong ba tác vụ. Bảng theo dạng bao gồm cả lần chấm lại, tổng số lượt chấm có thể lớn hơn số câu.

{dump(v["generation"])}
{dump(run["anchor-recheck"])}
"""
quality=experiment_note+"\n"+quality
persist=table(["Mốc","Alembic","Hàm băm dữ liệu 17 bảng theo ID"],[[k,d["schema"],d["snapshot_sha256"]] for k,d in raw.items() if k.startswith("db-")])
tally=table(["Dạng","Lượt","Nháp","LLM_ERROR","Schema","Trùng","Gemma lỗi","Gemma thiếu"],[
    [t,len(part:= [r for r in g if r["question_type"]==t]),*[sum(r["status"]==s for r in part) for s in ["GENERATED_DRAFT","LLM_ERROR","REJECTED_SCHEMA","REJECTED_DUPLICATE"]],
     *[sum(r["type"]==t and status(r)==s for r in model) for s in ["EVALUATION_ERROR","EVALUATION_INCOMPLETE"]]] for t in types])
comparison=table(["Model","N","Lỗi","Thiếu","p95 giây","Theo ngôn ngữ"],[
    [name,len(rows),sum(status(r)=="EVALUATION_ERROR" for r in rows),sum(status(r)=="EVALUATION_INCOMPLETE" for r in rows),p95(r["seconds"] for r in rows),
     count(rows,lambda r:r["lang"]+" "+status(r))] for name,rows in [("Gemma 3 / cặp",pair),("Llama 3.2 / cặp",alt),("Gemma 3 / tất cả",model)]])
rr=table(["Lượt","Cách xếp hạng","Có đáp án","Đúng @1","MRR"],answerable)
ab_table=table(["Cách","Đủ nguồn /80","Từ chối /25","Tổng"],ab)
ocr=table(["Ngôn ngữ","DPI","PSM","CER","WER","Đúng công thức","Đúng code"],[[r[k] for k in ["lang","dpi","psm","cer","wer","formula_exact","code_exact"]] for r in raw["ocr"]["results"]])
ocr+="\n\n### PaddleOCR 2.9.1 trên cùng ảnh\n\n"+table(["Ngôn ngữ","DPI","CER","WER","Đúng công thức","Đúng code"],
    [[r[k] for k in ["lang","dpi","cer","wer","formula_exact","code_exact"]] for r in raw["paddle"]["results"]])
probes=raw["answer-probe"]
assert len(probes)==27
probe_table=table(["Chiến lược","Chỉ số","Từ chối","Từ khóa tham chiếu","Có nguồn","Đạt quy tắc kỹ thuật","ms"],
   [[r["name"],r["index"],r["response"]["abstain"],r["reference_term_hit"],r["exact_quote"],r["engineering_valid"],r["telemetry"]["wall_ms"]] for r in probes])
probe_table+="\nCả 27 phản hồi có cờ abstain. Ba phản hồi vừa từ chối vừa trả lời, không có trích dẫn đạt quy tắc cho 18 trường hợp có đáp án. 9/9 ca âm có cờ từ chối. Đây là thí nghiệm chẩn đoán 3 truy vấn × 9 cách, không suy ra accuracy chung. Xem ACT-09 và raw.answer-probe."
ab_table+="\n\n### Qwen và câu trả lời có dẫn chứng\n\n"+probe_table
mode_table=table(["Lượt","Ngôn ngữ","Nhánh","Giây","Kết quả"],[[r["attempt"],r["lang"],r["mode"],round(r["seconds"],2),r["report"]["decision"] if "report" in r else str(r.get("coverage",0))+" verdict, thiếu hồ sơ"] for r in raw["modes"]])
refs=list(csv.DictReader(read(V/"02-research/ACADEMIC_SOURCE_REGISTER.csv").splitlines()))
assert len(refs)==35
source_table=table(["ID","Tài liệu","Vị trí","Tình trạng","Phạm vi","Giới hạn"],[[r["reference_id"],"["+r["title"]+"]("+r["verified_url"]+")",r["relevant_section"],r["source_status"],r["supported_claims"],r["limitations"]] for r in refs])
theory=section(base,"11.","12.")
blind_notes="""Hai giảng viên độc lập chấm ẩn danh trên tài liệu nguồn, không xem dự đoán của AI. Lưu nhãn riêng kèm lý do và ID, chuyển bất đồng cho người phân xử. Đóng băng theo cụm tài liệu, tách 200 hiệu chuẩn và 300 giữ lại trước khi đánh giá. Cần 250 hợp lệ và 250 lỗi theo phân tầng đã đăng ký. Tệp BLIND_CANDIDATES.csv chỉ có 44 nháp kỹ thuật từ một corpus, không đủ cho cách chia này.

Dương tính là câu lỗi. FAR = FN/(TP+FN), FRR = FP/(FP+TN), lỗi trong tập nhận = FN/(TN+FN). Báo tử số, mẫu số và Wilson 95% cho từng tỷ lệ. Tách lỗi kỹ thuật khỏi ma trận. Báo κ người–người và AI–người riêng, mục tiêu ≥0,80. Chưa có nhãn, các tỷ lệ trên và độ khó thực nghiệm đều NOT_MEASURED. E01–E08 gồm sinh trực tiếp, RAG, RAG nâng cao, tự chấm đối chứng, kiểm định độc lập, QQAF, sửa và duyệt giảng viên."""

repo="backend/v3_platform/"
exam_path=V/"08-generation/QUESTION_TYPE_EXPORT_MATRIX.csv"
mx=ast.parse(read("backend/modules/exams/blueprint_v3.py"))
matrix=ast.literal_eval(next(n.value for n in mx.body if isinstance(n,ast.AnnAssign) and getattr(n.target,"id","")=="EXPORT_COMPATIBILITY_MATRIX"))
limits={"TYPE-02":"ALL_OR_NOTHING bị chặn","TYPE-04":"Chặn gap_match, tolerance, đổi đơn vị, wildcard và chuẩn hóa không hỗ trợ.",
"TYPE-05":"Không tái dùng, ít nhất ba cặp và hai phía cân bằng.","TYPE-06":"Không chuyển đổi thứ tự.","TYPE-07":"Chỉ lựa chọn đơn."}
mxrows=[[q,k,*value,limits.get(q,"")] if k.startswith("MOODLE") else [q,k,*value,""] for q,entries in matrix.items() for k,value in entries.items()]
csvfile(exam_path,["question_type","export_format","base_level","note","runtime_override"],mxrows)
compat=table(["Dạng","Đầu ra","Mức cơ sở","Ghi chú định dạng","Điều kiện ưu tiên"],mxrows)
srcmap=table(["ID","Phân loại khai báo","Tài liệu","Vị trí đề xuất","Cách áp dụng"],
    [[r["criterion_id"],r["source_origin_type"],flat(r["source_reference_ids"]),r["precise_source_locator"],r["adaptation_rationale"]] for r in c])
catalog_table=table(["ID","Prompt","Mức gốc 1.1","Tên runtime","Mức runtime","Mức 1.0","Điều kiện","Cách đánh giá"],check)
runtime_models=table(["Model","Digest","Byte","Định lượng"],[[r["name"],r["digest"],r["size"],r["details"]["quantization_level"]] for r in inv["models"]])
compose=table(["Dịch vụ","Image","Nhãn","Trạng thái","Health","Exit","Restart","OOM"],[[s[k] for k in ("name","image","component","status","health","exit","restarts","oom")] for s in inv["compose"]])
case=table(["Ca","Kỳ vọng"],[
["99 điểm và có CRITICAL hoặc MAJOR","Chặn AI_VERIFIED, không lấy trung bình bù."],
["Thiếu một MINOR áp dụng, UNKNOWN, trống bằng chứng, sai cặp verdict–score","Không phát hành điểm hợp lệ. Báo thiếu hoặc lỗi theo giai đoạn."],
["NOT_APPLICABLE do backend xác định","Loại khỏi mẫu số. Không tin N/A do LLM tự tuyên bố."],
["Phiên bản cũ, nguồn bị thu hồi, khác rubric_hash","Chặn dùng kết quả cũ, cần kiểm định lại."],
["Hồ sơ đủ và đạt hard gate, điểm ≥90","Chỉ AI_VERIFIED, tiếp theo là claim và duyệt thủ công."]])
scope="""Giữ Modular Monolith và worker riêng. React và TypeScript strict dùng TanStack Query, React Hook Form và Zod. FastAPI nhận yêu cầu, dịch vụ kiểm tra quyền, SQLAlchemy 2 và psycopg 3 giao dịch với PostgreSQL 17. Alembic quản lý schema. Hàng đợi, pgvector, CAS theo SHA-256 và Ollama hoạt động trong Compose. Chỉ giao diện và OIDC demo mở cổng loopback. Phiên bản image ứng dụng 3.1.0 là nhãn đóng gói, định danh rubric là 1.1.0.

Đọc các ID ngắn trong bảng theo khóa của file 17. Tên bắt đầu EXP không có dấu gạch là số liệu lịch sử. Tên phase, QF và P0 là các nhóm test trong pytest.cases. File 18 chứa mã đầy đủ, file 20 tập trung vào đường quyết định. PASS của một phép thử chỉ áp dụng cho dữ liệu và điều kiện đã ghi."""
queue="""Worker nhận job qua FOR UPDATE SKIP LOCKED. Hạn thuê theo đồng hồ PostgreSQL, mỗi lần nhận tăng fencing_token. Khi renewal thất bại, hủy hoặc mất quyền ghi, giao dịch hiệu ứng phải dừng. Không giữ giao dịch nghiệp vụ khi chờ suy luận. Các ca QF kiểm tra reclaim, hủy, thu hồi tài liệu, crash sau commit, tranh chấp, heartbeat và phát lại sự kiện. Kiểm tra trước commit không thay cho HA hay mô phỏng mất điện toàn máy."""
flow="""Nhận tệp có kiểm tra định dạng, kích thước và gói nén. CAS lưu bytes theo SHA-256. Parser cục bộ tạo block, span, vị trí và đơn vị tri thức. PDF hỗn hợp giữ nguyên lớp chữ tốt, chỉ gửi trang yếu qua Docling. Bản gốc NEEDS_REVIEW không được dùng để sinh câu. Việc gửi transcript yêu cầu quyền, SHA-256 hiện tại, lý do và xác nhận. Bản đã kiểm tra là một document_version riêng. Việc điền form bằng kịch bản chỉ kiểm tra workflow.

Số lượng đơn vị, span và chunk trên tệp thử nằm ở accept-db. Tỷ lệ section_coverage_ratio chỉ đo section có đại diện. Cần chuyên gia xác nhận không bỏ sót kiến thức, bảng và công thức."""
rag="""Kho truy vấn được giới hạn theo subject và document_version. Tách parent và child, embedding BGE-M3 1024 chiều. Xếp hạng BM25 và dense được hợp nhất theo tổng nghịch đảo thứ hạng rồi rerank bằng BGE-Reranker-v2-M3. Tìm kiếm hiệu chỉnh không được dùng độ trùng từ làm phán quyết đúng. Khi thiếu nguồn, abstain hoặc chặn đánh giá. Xem mã hybrid_v3, pgvector_store và corrective trong 18. Kế hoạch EXPLAIN dưới đây là truy vấn chẩn đoán cùng phạm vi trên tập nhỏ, không chứng minh mỗi lượt runtime dùng HNSW."""
generation="""CP-SAT phân bổ chỉ tiêu theo mục tiêu CLO, dạng, Bloom và độ khó. Không chuyển một kế hoạch khả thi thành cam kết đủ số câu. Generator chỉ lưu DRAFT sau kiểm tra cấu trúc, ngôn ngữ, nguồn và trùng. Ghi riêng lỗi, lý do từ chối và chỉ tiêu thiếu, không dùng câu chèn sẵn. Hai bộ sinh thành phần sử dụng retriever tài liệu mẫu của EXP-10. Chỉ luồng Docker dùng đầy đủ BGE và PostgreSQL. Không có CLO chính thức trong bộ mẫu độc lập."""
evaldoc="""Tách câu hỏi và dữ kiện được phép khỏi đáp án, giải thích, định danh nội bộ. Truy hồi độc lập, lưu v3_blind_attempts trước khi so key. Đối chiếu theo tương tác, tách mệnh đề đúng, lựa chọn nhiễu, từng cặp hoặc thứ tự. NLI đánh giá từng mệnh đề mà không tiết lộ vai trò đáp án. Tham chiếu phải trỏ về đoạn được cấp và nội dung trùng nguyên văn. Trích dẫn đúng là điều kiện cần. Chỉ số lexical overlap là chẩn đoán.

Phân biệt EVALUATION_ERROR và EVALUATION_INCOMPLETE. Bản REFINED giữ bản cha, giới hạn hai vòng. Chỉ giảng viên có quyền mới được nhận và duyệt đúng phiên bản AI_VERIFIED với khóa lạc quan và checklist. Chưa có xác nhận chuyên gia trên bộ sinh mới."""
storage=f"""Migration 0003_qqaf_v11 giữ lịch sử 1.0. Migration 0004_evaluation_batches thêm bảng các nhóm đã xác minh, khóa ngoại tới blind_attempts và trigger bảo vệ UPDATE/DELETE. Lưu request hash ràng buộc job, version, dữ liệu, model, prompt và rubric. Kiểm tra lại hash và nội dung khi khôi phục. Không tái sử dụng kết quả khác phiên bản, không sửa báo cáo cũ.

Sao lưu pg_dump dạng custom rồi khôi phục DB tách riêng. Kiểm tra {checks['common']} bảng v3 trước nâng cấp và {checks['count']} bảng khi restart, sắp theo biểu diễn JSONB của cả hàng, giữ ID, FK và nội dung. Không bao gồm schema phiên đăng nhập auth_oidc. So khớp {checks['blobs']} đối tượng CAS demo và {checks['test_blobs']} đối tượng bản thử theo khóa tham chiếu tài liệu và tệp xuất. Xem trạng thái chi tiết ở bảng hash và tệp 17."""
security="""Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng."""
security+=""" Kiểm thử biểu mẫu OIDC lần đầu gặp HTTP 400 do Origin rỗng. Trình xác thực chuyển sang strict-origin, giữ điều kiện Origin trùng issuer. Ca nhập sai trả lại form rỗng và 401. Không đưa thông tin tài khoản vào URL. Quyền lấy từ DB. Phạm vi chương trình và PLO đi theo các học phần được giao, không phải danh bạ công khai. Demo chỉ có Admin toàn cục. Thành viên không tự động được xem đề của đồng nghiệp. Áp dụng mặc định tối thiểu, chỉ chủ đề thi còn phân công hoặc giảng viên phụ trách được mở snapshot, đọc, xuất và tải tệp. Admin xem thông tin liệt kê. Không suy ra quy chế hay vai trò quản trị đơn vị của trường. Kiểm tra lại quyền worker trước ghi và SSE trong phiên."""
protocol=read(measurements.ROOT/"PROTOCOL.md")
experdoc="\n\n".join([protocol,now["wire"],now["comp"],now["cohort"],now["rag"],now["dedup"],now["mode"],now["resources"],now["ocr"]])
comparison=now["comp"]
tally=now["cohort"]
ocr=now["ocr"]
ab_table=now["rag"]
persist=table(["Mốc","Alembic","Số bảng","SHA-256"],[[k,r["schema"],len(r["tables"]),r["snapshot_sha256"]] for k,r in run.items() if k.startswith("db-")])+dump(checks)
report12=section(spec,"03","04")+"\n\n## Đối chiếu độc lập\n\n"+catalog_table+"\n\n## Thay đổi mức độ\n\n"+table(["ID","V1.0","V1.1"],changes)+"\n\n"+srcmap
research=blind_notes+"\n\n## Mục tiêu giữ nguyên từ thiết kế\n\n"+theory+"\n\n12 nguồn có mục công khai được đối chiếu, 23 nguồn mới xác minh chỉ mục hoặc tóm tắt. Phân loại nguồn do dự án khai báo, chưa xác nhận từng locator trả phí. Không suy ra ngưỡng QQAF từ tiêu chuẩn bên ngoài.\n\n"+source_table
release_status=table(["Kết luận","Số gate"],Counter(r[1] for r in gates).items())+"\n\n"+gate_table

def git(*cmd):
    return subprocess.check_output(["git",*cmd],stderr=subprocess.DEVNULL)
def mask(text):
    text=re.sub(r"postgres(?:ql)?(?:\+psycopg)?://[^\s\"'@]*@", "postgresql://[redacted]@",text)
    text=re.sub(r"(?m)^(\s*(?:AUTH_POSTGRES_DSN|POSTGRES_DSN|POSTGRES_PASSWORD|OIDC_SEED_PASSWORD|OIDC_ADMIN_SECRET):)\s+.*$",r"\1 [redacted]",text)
    text=re.sub(r'((?:get|getenv)\("(?:OIDC_SEED_PASSWORD|OIDC_ADMIN_SECRET|POSTGRES_PASSWORD|DEMO_PASSWORD)",\s*)".*?"',r'\1"[redacted]"',text)
    text=re.sub(r"(?i)Bearer\s+eyJ\S+", "Bearer [redacted]",text)
    return "\n".join(line.rstrip() for line in text.split("\n"))
def all_paths():
    paths={Path(p.decode("utf8")) for p in git("ls-files","-co","--exclude-standard","-z").split(b"\0") if p}
    paths.update(V.rglob("*"))
    paths.update(Path(".agents/skills/Update_Arch").glob("*.md"))
    paths.update([Path("AGENTS.md"),Path("PROJECT_FILE_MANIFEST.md")])
    return sorted(p.as_posix() for p in paths if p.is_file() and "__pycache__" not in p.parts and p.name not in (".env","firebase-service-account.json"))
def classify(s):
    if s.startswith("docs/v3/review-package/"):return "Release", "Hồ sơ nghiệm thu "+s.split("/")[-1].split("_")[0],"Hội đồng và QA"
    if s.startswith("docs/v3/14-benchmark/repair/"):return "Evidence",Path(s).stem+" · đợt sửa baseline","metrics_v31.py, 15–19"
    if s.startswith("docs/v3/13-testing/ui-parity/"):return "Visual",Path(s).stem+" · "+Path(s).parent.name,"Playwright, đối chiếu giao diện"
    if s.startswith("frontend/public/"):return "Client",Path(s).name+" · giao diện lịch sử","Layout, OIDC và Vite"
    if s.startswith("docs/v3/14-benchmark/v31/"):return "Evidence",Path(s).stem+" · dữ liệu và giao thức V3.1","report_v31.py, 16–17"
    if s.startswith("docs/v3/18-diagrams/") and "v31_" not in s:return "Historical","Tư liệu sơ đồ thiết kế trước khi chốt","Đối chiếu lịch sử"
    if s.startswith("docs/v3/14-benchmark/") and Path(s).suffix in [".json",".jsonl",".pdf",".docx",".xml",".gift"]:return "Historical","Tư liệu thực nghiệm trước V3.1","Đối chiếu hoặc tái lập"
    if s.startswith("docs/"):return "Documentation",Path(s).stem.replace("_"," "),"Đối chiếu "+Path(s).parent.name
    if s.startswith(".agents/") or s=="AGENTS.md":return "Policy","Đặc tả và giới hạn thay đổi","Triển khai và thẩm định"
    if s.startswith("backend/v3_alembic"):return "Migration","Alembic "+Path(s).stem,"bootstrap, nâng cấp DB"
    if "/tests/" in s or ".test." in s:return "Test","Kiểm tra "+Path(s).stem,"pytest hoặc Vitest"
    if "scripts/" in s:return "Operations","Kịch bản "+Path(s).stem,"Tái lập, đối chứng, migration hoặc QA"
    if s.startswith("frontend/src"):return "Client","Màn hình hoặc hàm "+Path(s).stem,"Vite, App.tsx"
    if s.startswith("backend/modules/"):return "Domain",Path(s).stem+" · "+s.split("/")[2],"Dịch vụ V3, parser động hoặc kiểm thử"
    if s.startswith("backend/v3_platform/"):return "Runtime","Dịch vụ "+Path(s).stem,"API, worker, bootstrap"
    if s.startswith("auth_service"):return "Identity","Local OIDC "+Path(s).name,"Auth container"
    if s.startswith("backend/core"):return "Support","Hạ tầng "+Path(s).stem,"Cấu hình và tiện ích tương thích"
    if s.startswith(".github/"):return "CI",Path(s).stem,"Kiểm tra thay đổi"
    if s=="PROJECT_FILE_MANIFEST.md":return "Inventory","Danh mục bảo trì theo đường dẫn","Kiểm toán đối chiếu 01, 18, 19"
    if s.startswith("compose"):return "Deployment","Cấu hình "+("dự kiến production" if "prod" in s else "demo"),"Docker Compose"
    return "Project",Path(s).name,"Cấu hình, build hoặc hướng dẫn dự án"
src=[s for s in all_paths() if s.startswith(("backend/","frontend/","auth_service/","scripts/benchmarks/")) or s in ("compose.yaml","compose.prod.yaml")]
src=[s for s in src if Path(s).suffix in {".py",".toml",".ts",".tsx",".js",".css",".conf",".txt",".json",".ini",".html",".yaml",".example",".patch",".ps1",".v3"} or "Dockerfile" in s]
src_hashes={s:digest(s) for s in src}
assert all(digest(("auth_service/" if who=="auth" else "backend/")+f)==h for who,items in raw["active-code"].items() for f,h in items.items())
def snapshot(s):
    text=read(s)
    return f"\n### {s} · L1–{len(text.splitlines())} · {src_hashes[s]}\n"+block(mask(text),Path(s).suffix[1:])
files18=[s for s in src if not s.startswith(("scripts/benchmarks/","backend/scripts/")) or s.endswith(("v31.py","v31.ps1","run_playwright_mutation_e2e.py","locustfile_v3.py","reference_ui.py"))]
files20=[s for s in src if s.endswith(".py") and s.startswith(("backend/modules/evaluation/","backend/modules/exams/","backend/v3_alembic/","backend/v3_platform/","backend/tests/"))]
info=dict(utc=datetime.now(timezone.utc).isoformat(),base=git("rev-parse","HEAD").decode().strip(),
          dirty=bool(git("status","--porcelain")),branch=git("branch","--show-current").decode().strip(),
          tracked_diff_sha256=sha(git("diff","--binary","HEAD","--","backend","auth_service","frontend","scripts","compose.yaml","compose.prod.yaml",".github")),
          source_sha256=sha(js(src_hashes).encode()),rubric_sha256=rubric_hash,
          acceptance_prompt=digest(prompt),final_design=digest(design),
          repair_prompt=digest(".agents/skills/Update_Arch/QBankCTU_V3_1_BASELINE_REPAIR_AND_LEGACY_UI_RESTORATION_PROMPT.md"),
          environment="Windows, WSL2, Docker Desktop, i7-12700H, RTX 3060 Laptop 6 GB, ~16 GB RAM")
header=(f"V3.1 · {info['utc']} · {info['branch']} · HEAD {info['base']} · dirty={info['dirty']}\n\n"
        f"Diff mã nguồn tracked {info['tracked_diff_sha256']} · nguồn gồm file mới {info['source_sha256']}\n\n"
        f"{info['environment']} · PostgreSQL 17 · QQAF {rubric_hash}\n\n")
visual.document(uim,info["utc"])
def report(n,text):
    if n in {1,2,3,4,15,18,19}:
        text+="\n\n"+ui_matrix
    write(files[n-1],"# "+files[n-1].stem.replace("_"," ")+"\n\n"+header+text)
def link(n):
    p=files[n-1]
    return f"[{p.stem}](../review-package/{p.name})"
manifestlink="[PROJECT_FILE_MANIFEST.md](../../../PROJECT_FILE_MANIFEST.md)"
pinned=table(["Thư viện","Phiên bản"],[(k,v) for k,v in sorted(inv["backend"]["installed"].items()) if k.lower() in "fastapi pydantic numpy ortools sqlalchemy psycopg torch transformers sentence-transformers pgvector reportlab python-docx alembic rapidfuzz".split()])
lock=data("frontend/package-lock.json")["packages"]
frontversions={k:lock["node_modules/"+k]["version"] for k in {**lock[""]["dependencies"],**lock[""]["devDependencies"]} if "node_modules/"+k in lock}
write(V/"20-releases/V3_TECHNOLOGY_INVENTORY.json",js(dict(snapshot=info,frontend=frontversions,docker=inv["compose"],models=inv["models"],backend=inv["backend"],stack=stack_rows)))
write(V/"20-releases/V3_AI_PIPELINE_TRACE.json",js(dict(snapshot=info,source="17_RUNTIME_EVIDENCE.json",
    snapshots={key:dict(jobs=[j["id"] for j in raw[key]["jobs"]],decisions=count(raw[key]["evaluation_runs"],lambda r:r["decision"]))
        for key in ("live-db","recovery-db","final-db","release-db","postfix-db","order-db","accept-db")},
    current=v, note="snapshots are historical. Live values from repair/live are in current. Do not sum snapshots.")))
milestones=table(["Hoạt động","Lệnh hoặc bằng chứng"],[
["Kiểm tra cấu hình","docker compose config -q"],
["Sao lưu","pg_dump -Fc trước migration, kiểm tra SHA-256, phục hồi DB riêng bằng pg_restore --exit-on-error."],
["Dựng demo","docker compose build backend auth frontend và docker compose up -d --force-recreate. Chỉ chạy sau khi định danh đúng DB demo và backup."],
["Kiểm tra","docker compose ps -a, GET /health/ready tại backend, inventory_v31.py after, snapshot_v31.py after qbankctu."],
["Khôi phục","Giữ bản dump và bản sao CAS. So sánh hash trên bản phục hồi. Không chạy downgrade ghi đè hay xóa volume."],
["Production","Chưa triển khai. Phải có hạ tầng, IdP trường, TLS, backup, kiểm soát tải và phê duyệt."]])
sample_entries=[]
for name in ("new","second"):
    new_attempts=measurements.rows(measurements.ROOT/name/"cohort.jsonl")
    decisions_by_id={r["attempt"]:r["report"] for r in measurements.rows(measurements.ROOT/name/"gemma3.jsonl")}
    shown=set()
    for trial in new_attempts:
        label=trial["question_type"],trial["status"]
        if label in shown and trial["status"]=="GENERATED_DRAFT":
            continue
        shown.add(label)
        record=decisions_by_id.get(trial["attempt_index"],{})
        payload=trial.get("draft") or {}
        sample_entries.append(dict(dataset=name,attempt=trial["attempt_index"],question_type=label[0],status=label[1],
           rejection_reason=trial.get("rejection_reason"),draft={k:v for k,v in payload.items() if k not in
            {"generation_metadata","resolved_evidences"}},evidence=payload.get("resolved_evidences"),
           solver=record.get("blind_comparison"),decision=record.get("decision"),blockers=record.get("hard_gate_blockers")))
samples="## Bản nháp và lỗi thực tế\\n\\nMỗi nguồn và dạng lấy bản nháp hợp lệ đầu tiên theo thứ tự sinh, kèm toàn bộ lượt sinh bị loại. Hợp lệ ở đây chỉ xác nhận qua bộ sinh. Xem kết luận QQAF và điều kiện chặn ở cuối từng bản ghi.\\n"+dump(sample_entries)
examples="## Đầu ra thô và chuẩn hóa\\n\\nMỗi giá trị lấy lần xuất hiện có đối chiếu đầu tiên trên Gemma và Llama. Mẫu có điểm đạt chỉ đại diện cho một tiêu chí. File 17 kèm kết quả đối chiếu theo từng dạng.\\n"+dump({
   name:r["normalization"]["first_examples"] for name,r in [("replay",current["comparison"]["replay"]),
   ("llama",current["comparison"]["control"]),("new",current["primary"]["evaluations"])]})
fresh=now["table_v"]+"\n\n"+now["comp"]
matrix="\n\n".join([release_status,brtable,s_table,t_table,exptable])
report(2,"\n\n".join([summary,trace,fresh,matrix]))
report(3,"\n\n".join([subjects,ui,matrix,block(life,"mermaid"),evaldoc]))
report(4,"\n\n".join([scope,ui,matrix,runtime_models,pinned,dump(frontversions),compose,dump({k:inv[k] for k in ("pg","vector","ollama","docker","composer")})]))
report(5,scope+"\n\n"+queue+"\n\n"+diagram_doc)
report(6,storage+"\n\n"+persist+"\n\n"+queue+"\n\nMỗi cạnh dưới đây lấy từ FK trong pg_constraint. Đầu con dựa vào unique đơn cột, đầu cha dựa vào NOT NULL. Các trường chỉ liên kết ở tầng ứng dụng không được vẽ như FK.\n"+block(erd,"mermaid")+block(uml,"plantuml")+dump(inv["fk"])+block(read(V/"04-database/DATABASE_SCHEMA.sql"),"sql"))
report(7,"REST /api/v3 qua http://localhost:8080. OIDC http://localhost:8085. Các endpoint health ở gốc phục vụ probe nội bộ. Mã 202 trả URL trạng thái và sự kiện. SSE dùng Authorization và Last-Event-ID, không đặt token trong URL. 401 sai danh tính, 403 sai quyền, 404 thiếu tài nguyên, 409 xung đột, 422 sai dữ liệu hoặc không tương thích. Bảng ghi kiểm tra trực tiếp trong handler. Quyền tài nguyên còn được kiểm tra trong dịch vụ.\n\n"+table(["HTTP","Đường dẫn","Hàm","Dòng","Kiểm tra"],perms)+dump(api))
report(8,now["provenance"]+"\n\n"+flow+"\n\n"+ocr+dump(mixed)+dump(raw["parser"])+dump([{k:r.get(k) for k in ("id","parse_status","parser_engine","section_coverage_ratio","sha256_hash")} for r in db["document_versions"]])+dump(db["knowledge_units"][:8]))
report(9,rag+"\n\n"+rr+"\n\n"+ab_table+block(inv["plan"])+dump(db["generation_plans"]))
report(10,samples+"\n\n"+generation+"\n\n"+now["dedup"]+"\n\n"+tally+"\n\n"+e2edoc+dump([j["result_json"] for j in db["jobs"] if j["job_type"]=="QUESTION_GENERATE"]))
report(11,section(base,"5.","6.")+"\n\n## Tương thích thực tế\n\nĐiều kiện theo payload được kiểm tra sau ma trận cơ sở. Không cho phép mất quy tắc chấm một cách im lặng. Kiểm thử P0C xét mọi tập con của đáp án mẫu. Chưa xác nhận trên Moodle thật.\n\n"+compat+dump(data(V/"08-generation/QUESTION_TYPE_RESPONSE_SCHEMAS.json")))
report(12,now["wire"]+"\n\n"+examples+"\n\n"+report12+"\n\nBảng trên kiểm tra tên và mức độ độc lập. Điều kiện áp dụng là triển khai của dự án. Tham chiếu tài liệu là ánh xạ cần đọc cùng giới hạn ở file 14. Các mã case thiết kế trong catalog không được tính như test đã chạy. Xem mục pytest của file 17.\n\n"+case+dump(catalog))
report(13,now["wire"]+"\n\n"+evaldoc+"\n\n"+case+"\n\n"+quality+dump(data(E/"AI_EVALUATION_REPORT_SCHEMA.json")))
report(14,research+"\n\n"+srcmap+"\n\n"+block(read(V/"02-research/ACADEMIC_SOURCE_REGISTER.csv"),"csv"))
followup=f"""## Kiểm tra lại sau điều chỉnh giao diện di động

Đợt cuối chỉ thay đổi frontend, giữ nguyên mã API, worker và OIDC. Sau khi căn chỉnh thẻ thống kê, khôi phục bộ lọc kiểm duyệt và sửa ô chọn vai trò trên màn hình hẹp, đã build lại frontend. Có {uim['within']}/69 ảnh trong ngưỡng 3% trên {23-uim['over_review']}/23 tuyến đủ cả ba kích thước. Lần trước có {sum(r['changed_fraction']<=uim['protocol']['review_fraction'] for r in run['before-mobile-results'])}/69 ảnh trong ngưỡng. Thay đổi từng tuyến xem bảng ảnh. Đã đo chiều ngang của {uim['fields_checked']} ô nhập và danh sách chọn hiển thị, phát hiện {uim['clipped']} lượt bị cắt. Kết quả áp dụng cho dữ liệu cố định trong ảnh đối chiếu.

Sau khi khôi phục lại bản sao riêng, kiểm thử scope-ui ghi {v['ui_regression']['assertions']} phép kiểm tra HTTP và {v['ui_regression']['routes']} màn hình cần xác thực. Ở khung 390×844 đã lọc vai trò, đi từ giám sát AI sang danh sách câu hỏi, mở bộ lọc bằng bàn phím, kiểm tra điều kiện ngày tạo và xóa các bộ lọc. Ngày tạo lấy từ created_at. Chưa có trường ngày gửi duyệt tương đương trong danh sách. Sau khi khởi động lại PostgreSQL, API và worker, đã so sánh {checks['ui_count']} bảng và {checks['ui_blobs']} tệp. Đối chiếu SHA-256 riêng cho từng phiên bản web trong môi trường thử và demo. Các phép đo so sánh mô hình, Locust và sinh câu thuộc đợt trước chỉnh giao diện. Sau lần dọn cuối, thử lại BGE-M3, reranker, Qwen và Gemma trên dữ liệu tổng hợp. So sánh lại toàn bộ 35 bảng và 10 tệp CAS với bản demo sau migration. Không phát hiện thay đổi. File 17 lưu cả lần suy luận trước đó tại live.before-mobile-smoke và lần cuối tại raw.smoke."""

checks_live="\n\n".join([testtable,security,experiment_note,followup,dump(run["scope-ui"]),dump(v),dump(run["accept-browser"]),dump(run["scope"]),dump(run["admin"]),
                          dump(run["accept-locust"]),dump(run["prior-traces"]["links"]+run["traces"]["links"])])
report(15,"\n\n".join([summary,checks_live,trace,case,now["resources"],gate_table]))
report(16,"\n\n".join([summary,exptable,experiment_note,experdoc,now["provenance"],now["table_v"],gate_table]))
cleanup="""Đã kiểm tra digest trước khi gỡ Llama đối chứng. Chỉ giữ Gemma và Qwen trong volume Ollama của qbankctu. Dọn frontend tham chiếu đã dựng, trình đọc XLSX tạm, dữ liệu cô lập và volume CAS thử sau khi đối soát. Giữ Git, bản trước sửa, bản sao lưu DB, dữ liệu cũ của người dùng, các ảnh, bộ dữ liệu, scripts và log đo. Không xóa cache HF dùng chung, không prune."""
audit=data(measurements.ROOT/"cleanup.json")
cleanup+=dump(audit)+dump(run["cleanup-test"])+dump(run["cleanup-ui"])
api_trace=table(["Yêu cầu","Endpoint"],[(a["method"],a["url"]) for a in run["accept-browser"]["requests"]])
smoke=raw["smoke"]
manifest_path=Path("PROJECT_FILE_MANIFEST.md")
addendum=D/"ADDENDUM_V3_1_QQAF.md"
write(addendum,"# Phụ lục V3.1 của thiết kế đóng băng\n\n"+header+"Giữ nguyên văn bản thiết kế và lịch sử. Khi có khác biệt về rubric, phần 03 trong prompt V3.1 có hiệu lực. Bản 1.0 chỉ dùng đối chiếu. Trạng thái phê duyệt cũ không thay đổi dữ liệu nguồn của bản mới.\n\n"+table(["ID","V1.0","V1.1"],changes)+"\n\n"+link(12)+" · "+link(20))
csvfile(V/"02-research/ACADEMIC_EVIDENCE_TRACEABILITY.csv",["id","name","origin","source","locator","limit"],[
    [r["criterion_id"],r["criterion_name"],r["source_origin_type"].replace("DIRECTLY_SUPPORTED","DIRECT"),flat(r["source_reference_ids"]),r["precise_source_locator"],"Project mapping, source register controls availability"] for r in c])
adr_map=[1,8,9,8,10,37,22,23,37,12,13,15,18,20,16,21,22,25,27,30,30,34,11,31,37]
for i,k in enumerate(adr_map,1):
    fn=V/f"17-adr/ADR-{i:03d}.md"
    row=stack_rows[k-1]
    why={3:1,5:2,7:10,8:11,9:14,10:4,11:3,12:5,13:7,14:9,15:6,17:10,18:13,24:15}
    case_text=decisions[why[i]-1][2] if i in why else trows[tref.index(k)][4] if k in tref else row[2]
    write(fn,f"# ADR-{i:03d} · {row[0]} · V3.1\n\n{row[1]}\n\n{case_text}\n\nĐiều kiện kiểm tra gồm {row[2]}. Kết luận trong phạm vi này là {row[3]} ({row[4]}).\n\n"+link(4))
write(V/"17-adr/ADR-026.md","# ADR-026 · Khôi phục giao diện\n\n"+header+ui+
    "\n\n[Ma trận đối chiếu](../03-architecture/UI_RESTORATION_AND_FEATURE_PARITY.md)")
write(V/"17-adr/ADR-027.md","# ADR-027 · Bộ kiểm định tạm thời\n\n"+header+now["wire"]+"\n\n"+now["comp"]+"\n\n"+link(16))
# Preserve distinct historical material as historical only. Replace superseded release reports and tables in place.
release={
"V3_AI_PIPELINE_TRACE":(13,quality),"V3_BUSINESS_RULE_CATALOG":(3,brtable),"V3_DATABASE_SCHEMA":(6,storage+"\n"+block(erd,"mermaid")),
"V3_EXECUTIVE_SUMMARY":(1,summary+"\n\n"+fresh),"V3_MASTER_SYSTEM_REPORT":(1,release_status+"\n\n"+fresh),"V3_PERFORMANCE_BENCHMARK":(16,experdoc+"\n\n"+comparison+"\n\n"+fresh),
"V3_QUESTION_QUALITY_REPORT":(12,quality+"\n\n"+fresh),"V3_RESEARCH_SOURCE_AUDIT":(14,source_table),
"V3_SECURITY_AUDIT":(15,security+dump(run["accept-protocol"])+dump(run["admin"])),"V3_SYSTEM_SCORECARD":(15,release_status+"\n\n"+trace),
"V3_TEST_EXECUTION_REPORT":(15,testtable+"\n\n"+fresh)}
guides={0:(1,summary),1:(3,subjects),2:(14,blind_notes),3:(5,scope),4:(6,storage),5:(7,security),
6:(8,flow),7:(9,rag),8:(10,generation),9:(12,case),10:(13,evaldoc),11:(11,compat),12:(15,security),
13:(15,testtable),14:(16,experdoc),15:(19,milestones),16:(19,cleanup),17:(4,exptable),19:(1,summary)}
special={"REPORT":(15,summary),"GATE":(20,case),"COMPARISON":(16,exptable),"ISSUES":(2,trace),
"CLEANUP":(19,cleanup),"EXECUTION":(15,testtable),"TECHNOLOGY":(4,t_table),"RAG_":(9,rr+"\n\n"+ab_table),
"OCR_":(8,ocr),"BLUEPRINT":(10,generation),"BANK_":(13,evaldoc),"MIGRATION":(6,storage),"DATABASE":(6,persist),
"CHECKLIST":(13,evaldoc),"HARDWARE":(16,experdoc),"AI_PIPELINE":(13,quality),"THREATS":(16,experdoc),
"RUBRIC":(12,case),"EVALUATOR":(13,comparison),"QUESTION_TYPE":(11,section(base,"5.","6.")),
"GENERATOR":(10,tally),"TEST":(15,testtable),"VALIDATION":(14,blind_notes),"SECURITY":(15,security),
"ACTOR":(3,subjects),"BUSINESS_RULE":(3,brtable),"CLAIM":(13,evaldoc),"GOLD":(14,blind_notes),
"REFERENCE":(14,source_table),"SOURCE_VERIFICATION":(14,source_table),"API_CONTRACT":(7,table(["HTTP","Đường dẫn","Fonction","Ligne","Contrôles"],perms)),
"QQAF_COMPLETE":(12,catalog_table),"SEVERITY":(12,table(["Tiêu chí","Trước","Sau"],changes)),
"SCORE":(20,case),"ADR_INDEX":(4,table(["ADR","Chủ đề","Quyết định"],[(i,stack_rows[n-1][0],stack_rows[n-1][1]) for i,n in enumerate(adr_map,1)]+[(26,"Giao diện","Khôi phục theo Git"),(27,"Evaluator","Gemma 3 4B tạm thời")]))}
# Distinguish original design notes from measurements. Remove stale executable claims from the release view.
for folder in sorted(V.glob("[0-9][0-9]-*")):
    group=int(folder.name[:2])
    if group==18:continue
    for path in sorted(folder.glob("*.md")):
        if path==visual.DOC or path.name.startswith(("QBankCTU","ADR-","ADDENDUM")):continue
        stem=path.stem
        if group==20:
            ref,body=release[stem]
        else:
            ref,body=guides[group]
            for key,choice in special.items():
                if key in stem:
                    ref,body=choice
            if group==14 and "BENCHMARK" in stem and stem.startswith("END"):ref,body=16,summary+"\n\n"+tally
            if group==9 and stem.startswith("QQAF_"):
                anchor={"QQAF_SCORING_ANCHORS":"scoring_anchors","QQAF_TYPE_SPECIFIC_CRITERIA":"applicability_conditions",
                    "QQAF_VALID_AND_INVALID_EXAMPLES":"positive_example","QQAF_THEORETICAL_FOUNDATION":"pedagogical_rationale",
                    "QQAF_HARD_QUALITY_GATE":"fail_condition","QQAF_WEIGHTED_SCORING_POLICY":"group_weight"}.get(stem)
                if anchor:body=table(["ID",anchor,"Điều kiện không đạt"],[[r["criterion_id"],flat(r[anchor]),r["negative_example"]] for r in c])
        old=read(path)
        original=old.split("<!-- design-only -->\n")[-1]
        historical=""
        if group in {1,2,3,4,6,7,8,9,10,11,12,15,16,19} and not re.search("REPORT|BENCHMARK|RESULT|VALIDATION|IMPLEMENTATION|AUDIT|COMPARISON|SEVERITY|QQAF_|MASTER|INVENTORY|LIMITATIONS|SPECIFICATION|TEST|STATUS|GUIDE|POLICY|SELECTION|DEPLOYMENT|RUNTIME|REFERENCES_APA",stem):
            historical="\n\n---\n\n## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu\n\n<!-- design-only -->\n"+original
        write(path,"# "+stem.replace("_"," ")+" · V3.1\n\n"+link(ref)+" · "+link(17)+"\n\n"+body+historical)
write(V/"DOCUMENTATION_INDEX.md","# QBankCTU V3.1\n\n"+header+summary+"\n\n"+gate_table+"\n\n## Hồ sơ chính thức\n\n"+"\n".join("- ["+s.stem+"](review-package/"+s.name+")" for s in files)+
      "\n\n[Phụ lục thiết kế](00-project/ADDENDUM_V3_1_QQAF.md) · [Manifest](../../PROJECT_FILE_MANIFEST.md) · [Sơ đồ](18-diagrams/DIAGRAM_INDEX.md)\n\nKết quả mới nằm trong 14-benchmark/repair và phép thử sau dọn. [Đối chiếu UI](03-architecture/UI_RESTORATION_AND_FEATURE_PARITY.md). Tệp kết quả trực tiếp dưới 14-benchmark và hình không có tiền tố v31_ là dữ liệu lịch sử. Dữ liệu chương trình nghiên cứu chưa có nhãn độc lập.")

paths=all_paths()
assert len(set(paths))==len(paths) and "PROJECT_FILE_MANIFEST.md" in paths
manifest="# PROJECT_FILE_MANIFEST · QBankCTU V3.1\n\n"+header+f"""Có {len(paths)} đường dẫn duy nhất trên đĩa. Kiểm kê lấy git ls-files --cached --others --exclude-standard, bỏ tệp đã xóa, bổ sung docs/v3, các đầu vào Update_Arch và quy định AGENTS cục bộ. Các báo cáo và ảnh fixture được phép quản lý bằng Git. Dữ liệu đo thô tại 14-benchmark chỉ kiểm kê tại máy. Phần thuần thiết kế và kết quả có trước được giữ để đối chiếu, không phải bằng chứng PASS hiện tại.

Nhóm loại trừ gồm node_modules, dist, __pycache__, .pytest_cache, .ruff_cache, .tools, backend/data, tệp môi trường riêng và thông tin xác thực. Không xuất các giá trị này. .phase0-backups/repair-ui và .phase0-backups/v31-before giữ dump, ZIP lịch sử và mã gốc để tái lập so sánh. Moodle, docs ngoài v3, tài nguyên nckh_* và dữ liệu dùng chung nằm ngoài phạm vi dọn. Docker quản lý volume PostgreSQL, CAS, Ollama, Docling và HF. Chỉ giữ model demo Qwen và Gemma trong Ollama của dự án.

"""+table(["Đường dẫn","Phân loại","Mục đích","Bên dùng hoặc lý do giữ"],[[s,*classify(s)] for s in paths])
write(manifest_path,manifest)
assert paths==all_paths()
mref=f"{manifestlink} · {len(paths)} đường dẫn duy nhất · SHA-256 {digest(manifest_path)}. File 18 nhúng toàn bộ danh mục. Không có commit mới."
provenance=f"""Danh mục chuẩn trích trực tiếp phần 03 bằng regex độc lập. Khớp theo thứ tự ID, tên nguyên văn và severity. Kết quả {len(check)} dòng, {len(mismatches)} sai khác ba trường, {len(changes)} thay đổi severity so với V1.0. Không diễn giải thành xác nhận tương đương ngữ nghĩa, điều kiện áp dụng hoặc tính chính xác của 71 phán quyết. Cột nguồn DIRECTLY_SUPPORTED được xếp nhóm DIRECT theo khai báo, còn ADAPTED, PROJECT_SPECIFIC và EXPERIMENTAL tách riêng. Mức xác minh thực tế do sổ nguồn quyết định. Nguồn ngoài không quy định trọng số dự án.

Hash JSON chuẩn dùng UTF-8, sắp khóa, bỏ khoảng trắng phân cách. So sánh độc lập với module và kiểm tra bản đang hoạt động trong PostgreSQL. Ma trận CSV dùng cờ mặc định, điều kiện có thể thay đổi theo công thức, đơn vị, nguồn, CLO và tập so sánh. Mỗi ca bị chặn giữ lý do ở file 17."""
report(1,"\n\n".join([summary,fresh,scope,matrix,mref,provenance,trace]))
# The compact evidence object indexes the complete raw records by path and SHA.
current_commands=[
    "python scripts/benchmarks/backup_v31.py",
    "scripts/benchmarks/repair_resources_v31.ps1",
    "scripts/benchmarks/repair_sequence_v31.ps1 (stages and actual times in sequence.jsonl)",
    "python scripts/benchmarks/ocr_v31.py --repair",
    "scripts/benchmarks/cleanup_repair_v31.ps1",
    "docker compose config -q",
    "docker compose --progress plain build backend auth frontend",
    "POSTGRES_DB=qbankctu_v31_e2e docker compose -f compose.yaml -f .phase0-backups/repair-ui/isolated.yaml up -d --force-recreate",
    "python scripts/benchmarks/scope_v31.py",
    "python scripts/benchmarks/admin_v31.py",
    "python scripts/benchmarks/run_playwright_mutation_e2e.py --final --accept --security --load --ocr --all-types",
    "python scripts/benchmarks/live_db_v31.py --accept",
    "docker compose -f compose.yaml -f .phase0-backups/repair-ui/isolated.yaml restart postgres backend worker",
    "docker compose up -d --force-recreate",
    "python scripts/benchmarks/release_v31.py health demo",
    "python scripts/benchmarks/release_v31.py source demo",
    "python scripts/benchmarks/release_v31.py ddl",
    "python scripts/benchmarks/inventory_v31.py after",
    "python scripts/benchmarks/smoke_v31.py",
    "python -m pytest tests -p no:cacheprovider -q --tb=short --junitxml=/out/tests.xml",
    "npm run lint, npm test, npm run build, npm audit",
    "python scripts/benchmarks/visual_v31.py",
]
current_commands.extend(["python scripts/benchmarks/repair_type05_v31.py",
    "python scripts/benchmarks/recheck_anchor_v31.py",
    "python scripts/benchmarks/repair_type05_v31.py --verify-shortfall",
    "scripts/benchmarks/cleanup_isolated_v31.ps1",
    "python scripts/benchmarks/backup_v31.py --ui-retest",
    "docker compose build frontend",
    "python scripts/benchmarks/release_v31.py source isolated-ui",
    "python scripts/benchmarks/scope_v31.py --ui-retest",
    "scripts/benchmarks/cleanup_isolated_v31.ps1 -UiRetest",
    "python scripts/benchmarks/smoke_v31.py",
    "python scripts/benchmarks/release_v31.py health demo",
    "QB_REPAIR=1 python scripts/benchmarks/snapshot_v31.py final-demo qbankctu",
    "QB_REPAIR=1 python scripts/benchmarks/inventory_v31.py demo-recheck"])
current["commands"]=current_commands
current["cohort_git_revision"]="7153343f42e5a8147981af5bd5ccaa932648996d"
current["cohort_policy"]="v3.1-evidence-anchors"
current["integrated_policy"]=["v3.1-scoped-topics-1","v3.1-scoped-topics-2"]
current["final_cohort_exit"]=None
evidence=dict(snapshot=info,manifest=dict(path=manifest_path.name,count=len(paths),sha256=digest(manifest_path)),source=src_hashes,
    status=gates,stack=stack_rows,design=trows,business=brrows,rubric_comparison=check,experiments=exp_rows,summary=stats,
    evaluation_audit=measurements.evaluation_audit([r[0] for r in check],rubric_hash),
    lecturer_labels=None,production="NOT_RUN",raw={key:raw[key] for key in
        ("pytest","frontend-test","frontend-lint","frontend-build","frontend-audit","inventory","smoke","active-code")},
    ui=uim,live={k:r for k,r in run.items() if k!="accept-db" and not k.endswith(("-active","-web"))},
    live_counts={k:len(r) for k,r in db.items() if isinstance(r,list)},cleanup=audit,
    archived_sha256={p.as_posix():digest(p) for p in sorted(R.iterdir()) if p.is_file()},
    old_experiments=sorted(legacy),case_scope="Legacy evidence applies only to pre-repair runs. Inspect 14-benchmark/repair for current measurements.")
write(files[16],js(evidence))
assert data(files[16])["snapshot"]==info
report(18,mref+"\n\n"+manifest+"\n\n"+ui+"\n\n"+cleanup+"\n\n## Mã nguồn đầy đủ\n\nSHA-256 tính trên byte nguồn trước khi ẩn thông tin đăng nhập và bỏ khoảng trắng cuối dòng trong phần hiển thị. Tệp không chứa credential cục bộ.\n\n"+"".join(snapshot(s) for s in files18))
report(19,"\n\n".join([summary,mref,fresh,release_status,compose,runtime_models,storage,persist,queue,e2edoc,api_trace,quality,
    milestones,cleanup,dump(smoke),checks_live,now["resources"],dump(run["ddl"])]))
report(20,"\n\n".join([summary,provenance,now["wire"],examples,case,catalog_table,fresh,quality,testtable,dump(src_hashes),
    "".join(snapshot(s) for s in files20)]))
assert len(list(P.iterdir()))==20 and all(info["utc"] in read(p) for p in files)
print("Review package", len(files), "manifest", len(paths), "SHA",digest(manifest_path),info["utc"])
